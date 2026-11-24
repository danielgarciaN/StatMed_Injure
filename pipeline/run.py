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
    demo: dict | None = None,
) -> dict:
    started = datetime.now(UTC)
    summary: dict = {
        # "real" = solo SoccerMon. "demo" = SoccerMon + escenarios sintéticos de validación
        # (data/demo). La API y la app lo muestran como MODO VALIDACIÓN.
        "dataset_mode": "demo" if demo else "real",
        "demo": demo,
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


def run_demo(data_dir: Path = DATA_DIR) -> dict:
    """Conjunto de VALIDACIÓN separado (data/demo). Nunca modifica data/ (SoccerMon real).

    Requiere haber ejecutado antes el pipeline real (usa su Bronze subjetivo y el calendario
    de cada equipo). El GPS real ya agregado se reutiliza (mismos valores) para no volver a
    leer ~100 GB.
    """
    import shutil

    from src.demo.scenarios import build_demo_source

    real_subjective = layer_dir("bronze", data_dir) / "subjective"
    real_days = layer_dir("gold", data_dir) / "player_days.parquet"
    if not real_subjective.exists() or not real_days.exists():
        raise SystemExit("Ejecuta primero el pipeline real (python -m pipeline.run).")
    demo_dir = data_dir / "demo"
    info = build_demo_source(real_subjective, demo_dir, pd.read_parquet(real_days))
    cache, demo_cache = (
        layer_dir("silver", data_dir) / "gps_cache",
        demo_dir / "silver" / "gps_cache",
    )
    demo_cache.mkdir(parents=True, exist_ok=True)
    for path in cache.glob("*.parquet"):
        shutil.copy2(path, demo_cache / path.name)
    manifest = layer_dir("bronze", data_dir) / "objective_manifest.json"
    if manifest.exists():  # huella de los zips reales: evita recalcular su MD5
        (demo_dir / "bronze").mkdir(parents=True, exist_ok=True)
        shutil.copy2(manifest, demo_dir / "bronze" / manifest.name)
    for path in demo_cache.glob("*DEMO.parquet"):
        path.unlink()  # el GPS sintético se agrega siempre de nuevo
    zips = objective_zips() + [Path(p) for p in info["demo_zips"]]
    return run(demo_dir / "source" / "subjective", demo_dir, zips, demo=info)


def main() -> None:
    parser = argparse.ArgumentParser(description="Pipeline StatMed Injury (SoccerMon)")
    parser.add_argument("--sample", action="store_true", help="Usa la muestra de data/samples")
    parser.add_argument("--data-dir", type=Path, default=DATA_DIR)
    parser.add_argument("--load", action="store_true", help="Carga el resultado en Postgres")
    parser.add_argument("--no-gps", action="store_true", help="No procesa los zips objetivos")
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Genera data/demo: SoccerMon real + escenarios sintéticos de validación",
    )
    args = parser.parse_args()
    if args.demo:
        run_demo(args.data_dir)
        return

    source = SAMPLE_DIR if args.sample else RAW_ZIP
    if not source.exists():
        parser.error(f"No existe {source}. Consulta data/README.md para obtener los datos.")
    objective = [] if args.sample or args.no_gps else objective_zips()
    summary = run(source, args.data_dir, objective)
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
