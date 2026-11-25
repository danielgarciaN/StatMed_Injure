"""Orquestación del pipeline en un solo comando.

    python -m pipeline.run                # zip real: data/raw/subjective.zip
    python -m pipeline.run --sample       # muestra versionada en data/samples/
    python -m pipeline.run --load         # además carga el resultado en Supabase
    python -m pipeline.run --no-gps       # ignora los zips objetivos (GPS) aunque existan

Si hay ``data/raw/objective-Team*.zip`` (datos GPS de SoccerMon), se agregan por
jugador-día leyendo en streaming desde el zip (no se extraen). La primera vez tarda unos
minutos por equipo; después reutiliza la caché (``data/silver/gps_cache/``).

Pasos: bronze -> silver -> gold -> features -> signals/alerts -> model_outputs -> (load).
Cada capa se guarda en ``data/<capa>/`` como Parquet. El paso de modelado es
independiente (``python -m src.models.train``) porque es un experimento, no producto.
"""

import argparse
import json
import os
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

from src.alerts.build import build_alerts, explain_signals
from src.cleaning.silver import build_silver
from src.demo import VALIDATION_CODES
from src.features.monitoring_features import build_features, team_reference_bands
from src.ingestion.bronze import ingest, objective_manifest
from src.ingestion.gps import build_gps
from src.ingestion.player_attributes import attach_player_attributes
from src.models.inference import build_model_outputs, model_statuses
from src.models.overview import model_overview
from src.monitoring.config import RULES_VERSION, product_catalog
from src.monitoring.signals import build_signals
from src.transformation.gold import build_gold, data_dictionary
from src.utils.config import (
    DATA_DIR,
    ORGANIZATION,
    RAW_ZIP,
    REFERENCE_DIR,
    SAMPLE_DIR,
    SOURCE,
    layer_dir,
    objective_zips,
)

PIPELINE_VERSION = "1.0.0"


def _save(tables: dict[str, pd.DataFrame], folder: Path) -> dict[str, int]:
    for name, frame in tables.items():
        frame.to_parquet(folder / f"{name}.parquet", index=False)
    return {name: len(frame) for name, frame in tables.items()}


def run(
    source: Path,
    data_dir: Path = DATA_DIR,
    objective_zips: list[Path] | None = None,
    validation: bool = False,
) -> dict:
    started = datetime.now(UTC)
    summary: dict = {
        # Nº de perfiles sintéticos de validación incluidos (marcados con is_synthetic).
        "synthetic_players": len(VALIDATION_CODES) if validation else 0,
        "pipeline_version": PIPELINE_VERSION,
        "rules_version": RULES_VERSION,
        "started_at": started.isoformat(timespec="seconds"),
        "source": source.name,
    }

    manifest = ingest(source, layer_dir("bronze", data_dir))
    summary["bronze_files"] = len(manifest["files"])

    silver, quality = build_silver(layer_dir("bronze", data_dir))
    silver_dir = layer_dir("silver", data_dir)
    if objective_zips:
        # Bronze objetivo: los zips se quedan en data/raw (no se copian); se registra su huella.
        summary["bronze_objective"] = objective_manifest(
            objective_zips, layer_dir("bronze", data_dir)
        )
        silver["gps"] = build_gps(objective_zips, silver_dir)
    if validation:
        silver = add_validation_players(silver, data_dir)
    summary["silver"] = _save(silver, silver_dir)
    (silver_dir / "quality_report.json").write_text(
        json.dumps(quality, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    gold = build_gold(silver)
    # Ficha del jugador (foto, posición...): solo si el club aporta el fichero de referencia.
    gold["players"] = attach_player_attributes(
        gold["players"], REFERENCE_DIR / "player_attributes.csv"
    )
    gold_dir = layer_dir("gold", data_dir)
    summary["gold"] = _save(gold, gold_dir)
    data_dictionary().to_csv(gold_dir / "data_dictionary.csv", index=False)

    features = build_features(gold["player_days"])
    signals = explain_signals(build_signals(gold["player_days"], features))
    alerts = build_alerts(signals, gold["player_days"], features, gold["players"])
    monitoring_dir = layer_dir("monitoring", data_dir)
    summary["monitoring"] = _save(
        {"player_features": features, "signals": signals, "alerts": alerts}, monitoring_dir
    )

    # Modelo: salidas solo si un modelo aprobado existe; si no, tabla vacía con su esquema.
    statuses = model_statuses()
    outputs = build_model_outputs(gold["player_days"], features, statuses)
    summary["models"] = _save({"model_outputs": outputs}, layer_dir("models", data_dir))

    summary["catalog"] = {
        **product_catalog(),
        "team_references": team_reference_bands(features),
        "organization": ORGANIZATION,
        "model_status": statuses["injury"],
        "model_statuses": statuses,
        # Cifras ya calculadas de los experimentos, para la página "Predicciones".
        "model_overview": model_overview(),
    }
    summary["source_info"] = {**SOURCE, "bronze_manifest_ingested_at": manifest["ingested_at"]}
    summary["finished_at"] = datetime.now(UTC).isoformat(timespec="seconds")
    (data_dir / "pipeline_run.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


def add_validation_players(silver: dict, data_dir: Path) -> dict:
    """Silver real + perfiles sintéticos de validación, por el MISMO código que los reales.

    Bronze no se toca: la copia ampliada vive en data/validation. El calendario (días de
    entrenamiento, partido y GPS) es el del equipo real.
    """
    from src.demo.scenarios import build_validation_source

    folder, silver_dir = data_dir / "validation", layer_dir("silver", data_dir)
    zips = build_validation_source(
        layer_dir("bronze", data_dir) / "subjective",
        folder,
        build_gold(silver)["player_days"],
        silver_dir / "gps_cache",
    )
    extended, _ = build_silver(folder)
    if "gps" in silver:
        gps = build_gps(zips, silver_dir)
        extended["gps"] = pd.concat([silver["gps"], gps], ignore_index=True)
    return extended


def main() -> None:
    parser = argparse.ArgumentParser(description="Pipeline StatMed Injury (SoccerMon)")
    parser.add_argument("--sample", action="store_true", help="Usa la muestra de data/samples")
    parser.add_argument("--data-dir", type=Path, default=DATA_DIR)
    parser.add_argument("--load", action="store_true", help="Carga el resultado en Postgres")
    parser.add_argument("--no-gps", action="store_true", help="No procesa los zips objetivos")
    parser.add_argument(
        "--no-validation-players",
        action="store_true",
        help="Solo SoccerMon: sin los perfiles sintéticos de la prueba con el fisioterapeuta",
    )
    args = parser.parse_args()

    source = SAMPLE_DIR if args.sample else RAW_ZIP
    if not source.exists():
        parser.error(f"No existe {source}. Consulta data/README.md para obtener los datos.")
    objective = [] if args.sample or args.no_gps else objective_zips()
    validation = not (args.sample or args.no_validation_players) and args.data_dir == DATA_DIR
    summary = run(source, args.data_dir, objective, validation=validation)
    if args.load:
        from dotenv import load_dotenv

        from src.storage.postgres import load_all
        from src.utils.config import ROOT

        load_dotenv(ROOT / ".env")
        dsn = os.getenv("PIPELINE_DATABASE_URL") or os.getenv("DATABASE_URL")
        if not dsn:
            parser.error("Falta PIPELINE_DATABASE_URL (o DATABASE_URL) en .env")
        summary["loaded"] = load_all(args.data_dir, dsn, summary)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
