"""Silver: datos limpios, tipados y en formato largo (tidy).

Entrada: ficheros originales de Bronze. Salida: un diccionario de DataFrames y un
informe de calidad. Cada regla de limpieza queda contada en el informe.

Tablas Silver
-------------
players          una fila por jugadora (id anonimizado, equipo, código legible)
sessions         una fila por sesión reportada (RPE, duración, sRPE)
wellness         una fila por jugadora-día con cuestionario de bienestar
injury_reports   una fila por jugadora-día-zona corporal reportada
illness_reports  una fila por jugadora-día con síntomas
game_performance una fila por jugadora-partido
dataset_load     métricas de carga precalculadas por el dataset (solo para contraste)
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd

from src.demo import is_demo_player
from src.utils.config import (
    DATASET_LOAD_FILES,
    TEAM_NAMES,
    VALID_RANGES,
    WELLNESS_FILES,
)

DATE_FORMAT = "%d.%m.%Y"


def _read_wide(path: Path, value_name: str) -> pd.DataFrame:
    """CSV ancho (fecha + una columna por jugadora) -> largo (player_id, date, valor)."""
    frame = pd.read_csv(path)
    frame = frame.rename(columns={frame.columns[0]: "date"})
    frame["date"] = pd.to_datetime(frame["date"], format=DATE_FORMAT)
    long = frame.melt("date", var_name="player_id", value_name=value_name)
    return long[["player_id", "date", value_name]]


def _players(player_ids: list[str]) -> pd.DataFrame:
    # Jugadores sintéticos de validación (solo en data/demo) al final: los códigos de los
    # jugadores reales no cambian nunca por su presencia.
    real = sorted(pid for pid in player_ids if not is_demo_player(pid))
    demo = sorted(pid for pid in player_ids if is_demo_player(pid))
    players = pd.DataFrame({"player_id": real + demo})
    # N equipos: el id de SoccerMon empieza por "Team<id>-". Nombre: el conocido o "Equipo <id>".
    players["team_id"] = players["player_id"].str.extract(r"^Team([^-]+)-")[0]
    players["team_name"] = [TEAM_NAMES.get(team, f"Equipo {team}") for team in players["team_id"]]
    players["is_synthetic"] = players["player_id"].map(is_demo_player)
    # Código legible y estable: orden alfabético del id dentro del equipo (A01, A02...).
    # Los sintéticos: DEMO-A01, DEMO-B01... (numeración propia).
    order = players.groupby(["team_id", "is_synthetic"]).cumcount() + 1
    code = players["team_id"] + order.astype(str).str.zfill(2)
    players["player_code"] = np.where(players["is_synthetic"], "DEMO-" + code, code)
    return players


def _sessions(path: Path, quality: dict) -> pd.DataFrame:
    raw = json.loads(path.read_text(encoding="utf-8"))
    rows = [{"player_id": player, **session} for player, items in raw.items() for session in items]
    sessions = pd.DataFrame(rows, columns=["player_id", "date", "rpe", "duration", "srpe"])
    sessions["date"] = pd.to_datetime(sessions["date"], format=DATE_FORMAT)
    sessions = sessions.rename(columns={"duration": "duration_min"})
    for column in ("rpe", "duration_min", "srpe"):
        sessions[column] = pd.to_numeric(sessions[column], errors="coerce")

    total = len(sessions)
    # Una sesión realizada no puede tener RPE 0 ni duración 0, ni RPE > 10.
    invalid = (
        sessions[["rpe", "duration_min"]].isna().any(axis=1)
        | (sessions["rpe"] <= 0)
        | (sessions["rpe"] > 10)
        | (sessions["duration_min"] <= 0)
    )
    sessions = sessions[~invalid].copy()
    # sRPE = RPE x duración. Se recalcula y se cuenta cuántas no coincidían.
    expected = sessions["rpe"] * sessions["duration_min"]
    mismatched = int((sessions["srpe"] != expected).sum())
    sessions["srpe"] = expected
    # Duplicados exactos el mismo día: se conservan (el dataset los suma en su carga
    # diaria y no se puede saber si son un doble envío o dos sesiones iguales).
    sessions["is_exact_duplicate"] = sessions.duplicated(
        ["player_id", "date", "rpe", "duration_min"], keep="first"
    )
    sessions = sessions.sort_values(["player_id", "date"], kind="stable").reset_index(drop=True)
    sessions["session_number"] = sessions.groupby(["player_id", "date"]).cumcount() + 1
    quality["sessions"] = {
        "rows_in": total,
        "rows_out": len(sessions),
        "dropped_invalid_rpe_or_duration": int(invalid.sum()),
        "srpe_recomputed_mismatches": mismatched,
        "exact_duplicates_kept": int(sessions["is_exact_duplicate"].sum()),
        "player_days_with_more_than_one_session": int(
            (sessions.groupby(["player_id", "date"]).size() > 1).sum()
        ),
    }
    return sessions[
        ["player_id", "date", "session_number", "rpe", "duration_min", "srpe", "is_exact_duplicate"]
    ]


def _wellness(folder: Path, quality: dict) -> pd.DataFrame:
    wellness: pd.DataFrame | None = None
    out_of_range: dict[str, int] = {}
    for variable, filename in WELLNESS_FILES.items():
        long = _read_wide(folder / filename, variable)
        low, high = VALID_RANGES[variable]
        bad = long[variable].notna() & ~long[variable].between(low, high)
        out_of_range[variable] = int(bad.sum())
        long.loc[bad, variable] = float("nan")
        wellness = long if wellness is None else wellness.merge(long, on=["player_id", "date"])
    assert wellness is not None
    grid_rows = len(wellness)
    variables = list(WELLNESS_FILES)
    # Solo se guardan los días con al menos una respuesta: "sin fila" = no reportó.
    wellness = wellness.dropna(subset=variables, how="all").reset_index(drop=True)
    quality["wellness"] = {
        "grid_rows_in_source": grid_rows,
        "player_days_reported": len(wellness),
        "share_of_grid_without_report": round(1 - len(wellness) / grid_rows, 4),
        "out_of_range_set_to_null": out_of_range,
        "nulls_within_reported_days": {
            variable: int(wellness[variable].isna().sum()) for variable in variables
        },
        "valid_ranges": {key: list(value) for key, value in VALID_RANGES.items()},
    }
    return wellness.sort_values(["player_id", "date"]).reset_index(drop=True)


def _injury_reports(path: Path, quality: dict) -> pd.DataFrame:
    raw = pd.read_csv(path)
    raw["date"] = pd.to_datetime(raw["timestamp"], format=DATE_FORMAT)
    rows = [
        {
            "player_id": record.player_name,
            "date": record.date,
            "body_area": area,
            "severity": severity,
        }
        for record in raw.itertuples()
        for area, severity in json.loads(record.type).items()
    ]
    reports = pd.DataFrame(rows)
    exploded = len(reports)
    # Mismo día y misma zona reportados dos veces: se queda la severidad más alta.
    reports["_rank"] = reports["severity"].map({"minor": 1, "major": 2})
    reports = (
        reports.sort_values("_rank")
        .drop_duplicates(["player_id", "date", "body_area"], keep="last")
        .drop(columns="_rank")
        .sort_values(["player_id", "date", "body_area"])
        .reset_index(drop=True)
    )
    quality["injury_reports"] = {
        "rows_in_source": len(raw),
        "exact_duplicate_rows_in_source": int(raw.duplicated().sum()),
        "area_reports_after_explode": exploded,
        "area_reports_after_dedup": len(reports),
        "player_days_with_report": int(reports[["player_id", "date"]].drop_duplicates().shape[0]),
        "players_with_report": int(reports["player_id"].nunique()),
        "severity_counts": reports["severity"].value_counts().to_dict(),
    }
    return reports


def _illness_reports(path: Path, quality: dict) -> pd.DataFrame:
    raw = pd.read_csv(path)
    raw["date"] = pd.to_datetime(raw["timestamp"], format=DATE_FORMAT)
    raw["symptoms"] = raw["problems"].map(lambda text: ";".join(sorted(json.loads(text))))
    illness = (
        raw.rename(columns={"player_name": "player_id"})[["player_id", "date", "symptoms"]]
        .drop_duplicates(["player_id", "date"])
        .sort_values(["player_id", "date"])
        .reset_index(drop=True)
    )
    quality["illness_reports"] = {"rows_in_source": len(raw), "rows_out": len(illness)}
    return illness


def _game_performance(path: Path, quality: dict) -> pd.DataFrame:
    raw = pd.read_csv(path)
    raw["date"] = pd.to_datetime(raw["timestamp"], format=DATE_FORMAT)
    columns = ["team_performance", "offensive_performance", "defensive_performance"]
    games = raw.rename(columns={"player_name": "player_id"})[["player_id", "date", *columns]]
    for column in columns:
        bad = ~games[column].between(1, 10)
        games.loc[bad, column] = float("nan")
    duplicated = int(games.duplicated(["player_id", "date"]).sum())
    games = (
        games.drop_duplicates(["player_id", "date"], keep="last")
        .sort_values(["player_id", "date"])
        .reset_index(drop=True)
    )
    quality["game_performance"] = {
        "rows_in_source": len(raw),
        "rows_out": len(games),
        "duplicate_player_day_dropped": duplicated,
    }
    return games


def _dataset_load(folder: Path) -> pd.DataFrame:
    merged: pd.DataFrame | None = None
    for name, filename in DATASET_LOAD_FILES.items():
        long = _read_wide(folder / filename, name)
        merged = long if merged is None else merged.merge(long, on=["player_id", "date"])
    assert merged is not None
    return merged.sort_values(["player_id", "date"]).reset_index(drop=True)


def build_silver(bronze_dir: Path) -> tuple[dict[str, pd.DataFrame], dict]:
    source = bronze_dir / "subjective"
    quality: dict = {}
    dataset_load = _dataset_load(source / "training-load")
    tables = {
        "players": _players(dataset_load["player_id"].unique().tolist()),
        "sessions": _sessions(source / "training-load" / "session.json", quality),
        "wellness": _wellness(source / "wellness", quality),
        "injury_reports": _injury_reports(source / "injury" / "injury.csv", quality),
        "illness_reports": _illness_reports(source / "illness" / "illness.csv", quality),
        "game_performance": _game_performance(
            source / "game-performance" / "game-performance.csv", quality
        ),
        "dataset_load": dataset_load,
    }
    known = set(tables["players"]["player_id"])
    quality["players"] = {
        "total": len(known),
        "by_team": tables["players"]["team_id"].value_counts().sort_index().to_dict(),
        "unknown_ids_in_other_tables": {
            name: int((~frame["player_id"].isin(known)).sum())
            for name, frame in tables.items()
            if name != "players"
        },
    }
    quality["date_range"] = {
        "source_grid": [
            str(dataset_load["date"].min().date()),
            str(dataset_load["date"].max().date()),
        ],
        "sessions": [
            str(tables["sessions"]["date"].min().date()),
            str(tables["sessions"]["date"].max().date()),
        ],
        "wellness": [
            str(tables["wellness"]["date"].min().date()),
            str(tables["wellness"]["date"].max().date()),
        ],
    }
    return tables, quality
