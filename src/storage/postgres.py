"""Carga idempotente del resultado del pipeline en Supabase (Postgres).

Idempotente = se puede ejecutar las veces que haga falta: dentro de una única
transacción se vacían las tablas y se vuelven a cargar. Si algo falla, la base
de datos queda como estaba. Solo ``pipeline_runs`` es acumulativa (historial de cargas).
"""

import json
from pathlib import Path

import pandas as pd
import psycopg
from psycopg.types.json import Jsonb

from src.transformation.gold import data_dictionary
from src.utils.config import ROOT

MODEL_SUMMARY = ROOT / "models" / "results" / "injury_summary.json"

# tabla destino -> (capa, fichero parquet). El orden respeta las claves foráneas.
SOURCES = {
    "players": ("gold", "players"),
    "player_days": ("gold", "player_days"),
    "training_sessions": ("gold", "player_sessions"),
    "player_features": ("monitoring", "player_features"),
    "injury_episodes": ("gold", "injury_episodes"),
    "signals": ("monitoring", "signals"),
    "alerts": ("monitoring", "alerts"),
    "model_outputs": ("models", "model_outputs"),
}
RELOADED = ["teams", *SOURCES, "data_dictionary", "model_runs"]


def _records(frame: pd.DataFrame) -> list[tuple]:
    """Filas listas para insertar: fechas como date y nulos como None."""
    frame = frame.copy()
    for column in frame.columns:
        if pd.api.types.is_datetime64_any_dtype(frame[column]):
            frame[column] = frame[column].dt.date
    frame = frame.astype(object).where(frame.notna(), None)
    return list(frame.itertuples(index=False, name=None))


def _insert(cursor: psycopg.Cursor, table: str, frame: pd.DataFrame) -> int:
    """INSERT por lotes (COPY no está permitido con RLS para un rol sin privilegios)."""
    columns = ", ".join(frame.columns)
    marks = ", ".join(["%s"] * len(frame.columns))
    cursor.executemany(f"insert into public.{table} ({columns}) values ({marks})", _records(frame))
    return len(frame)


def assert_real_dataset(run_summary: dict, players: pd.DataFrame) -> None:
    """Nunca se cargan escenarios de validación (DEMO) en la base de datos real."""
    if run_summary.get("dataset_mode") == "demo":
        raise ValueError("El conjunto DEMO (data/demo) no se carga en Supabase.")
    if "is_synthetic" in players and players["is_synthetic"].fillna(False).astype(bool).any():
        raise ValueError("Hay jugadores sintéticos en los datos: no se cargan en Supabase.")


def load_all(data_dir: Path, dsn: str, run_summary: dict) -> dict[str, int]:
    frames = {
        table: pd.read_parquet(data_dir / layer / f"{name}.parquet")
        for table, (layer, name) in SOURCES.items()
    }
    assert_real_dataset(run_summary, frames["players"])
    # Columnas enteras que pandas guarda como decimales por tener nulos.
    frames["signals"]["streak"] = frames["signals"]["streak"].astype(int)
    for column in ("observed_days", "session_days", "wellness_days", "gps_days"):
        if column in frames["players"]:
            frames["players"][column] = frames["players"][column].astype(int)
    outputs = frames["model_outputs"]
    if len(outputs):
        outputs["factors"] = [Jsonb(json.loads(item)) for item in outputs["factors"]]
        outputs["percentile"] = outputs["percentile"].astype(int)

    # Equipos derivados de los datos (N equipos), no de una lista fija.
    teams = (
        frames["players"][["team_id", "team_name"]]
        .drop_duplicates("team_id")
        .rename(columns={"team_name": "name"})
    )
    dictionary = data_dictionary().rename(columns={"column": "column_name"})
    dictionary.insert(0, "table_name", "player_days")

    counts: dict[str, int] = {}
    with psycopg.connect(dsn, connect_timeout=15) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "truncate table " + ", ".join(f"public.{table}" for table in RELOADED) + " cascade"
            )
            counts["teams"] = _insert(cursor, "teams", teams)
            for table, frame in frames.items():
                counts[table] = _insert(cursor, table, frame)
            counts["data_dictionary"] = _insert(cursor, "data_dictionary", dictionary)
            if MODEL_SUMMARY.exists():
                summary = json.loads(MODEL_SUMMARY.read_text(encoding="utf-8"))
                cursor.execute(
                    "insert into public.model_runs (target, shown_in_product, summary) "
                    "values (%s, %s, %s)",
                    (
                        summary["target"],
                        summary.get(
                            "shown_in_product",
                            (summary.get("registry") or {}).get("approved", False),
                        ),
                        Jsonb(summary),
                    ),
                )
                counts["model_runs"] = 1
            cursor.execute(
                "insert into public.pipeline_runs "
                "(started_at, finished_at, pipeline_version, rules_version, source, summary) "
                "values (%s, %s, %s, %s, %s, %s)",
                (
                    run_summary["started_at"],
                    run_summary["finished_at"],
                    run_summary["pipeline_version"],
                    run_summary["rules_version"],
                    run_summary["source"],
                    Jsonb(run_summary),
                ),
            )
        connection.commit()
    return counts
