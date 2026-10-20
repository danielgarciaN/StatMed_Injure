"""Canonical relational contract; source-specific mapping belongs before this step."""

import json
from uuid import UUID

import pandas as pd

TABLES = (
    "data_sources",
    "players",
    "sessions",
    "player_session_metrics",
    "wellness",
    "availability",
    "injuries",
    "physical_tests",
    "alerts",
    "derived_metrics",
)
UNIQUE = {
    "data_sources": ["name"],
    "players": ["source_id", "external_id"],
    "sessions": ["source_id", "external_id"],
    "player_session_metrics": ["player_id", "session_id"],
    "wellness": ["player_id", "date"],
    "availability": ["player_id", "date"],
    "derived_metrics": ["player_id", "date", "metric", "window_days", "computation_version"],
}

NUMERIC = {
    "birth_year",
    "height_cm",
    "weight_kg",
    "duration_minutes",
    "minutes",
    "total_distance",
    "high_speed_distance",
    "sprint_distance",
    "sprint_count",
    "max_speed",
    "accelerations",
    "decelerations",
    "rpe",
    "session_rpe",
    "fatigue",
    "sleep_quality",
    "muscle_soreness",
    "stress",
    "recovery",
    "wellness_score",
    "days_lost",
    "current_value",
    "baseline_value",
    "deviation",
    "review_priority",
    "value",
    "window_days",
}
REQUIRED = {
    "data_sources": {"name", "kind", "description"},
    "players": {"source_id", "external_id", "display_name", "active"},
    "sessions": {"source_id", "external_id", "date", "session_type"},
    "player_session_metrics": {"source_id", "player_id", "session_id"},
    "wellness": {"source_id", "player_id", "date"},
    "availability": {"source_id", "player_id", "date", "status"},
    "injuries": {"source_id", "player_id", "start_date"},
    "physical_tests": {"source_id", "player_id", "date", "test_type"},
    "alerts": {
        "source_id",
        "player_id",
        "occurred_at",
        "alert_type",
        "severity",
        "reason",
        "status",
    },
    "derived_metrics": {
        "source_id",
        "player_id",
        "date",
        "metric",
        "window_days",
        "window_start",
        "window_end",
        "available_at",
        "computation_version",
        "parameters",
    },
}


def transform(raw: bytes) -> dict[str, pd.DataFrame]:
    payload = json.loads(raw)
    if not isinstance(payload, dict) or set(payload) != set(TABLES):
        raise ValueError("Input must contain exactly the canonical tables")
    frames = {}
    for table in TABLES:
        frame = pd.DataFrame(payload[table])
        if frame.empty:
            frames[table] = frame
            continue
        required = REQUIRED[table] | {"id", "created_at", "updated_at"}
        if not required.issubset(frame.columns) or frame[list(required)].isna().any().any():
            raise ValueError(f"Missing required value: {table}")
        for column in NUMERIC.intersection(frame.columns):
            frame[column] = pd.to_numeric(frame[column], errors="raise")
            if frame[column].isin([float("inf"), float("-inf")]).any():
                raise ValueError(f"Non-finite value: {table}.{column}")
        for column in ("id", "source_id", "player_id", "session_id"):
            if column in frame:
                frame[column] = frame[column].map(lambda value: str(UUID(str(value))))
        if "id" not in frame or frame["id"].duplicated().any():
            raise ValueError(f"Missing or duplicate id: {table}")
        for column in ("date", "start_date", "end_date", "window_start", "window_end"):
            if column in frame:
                frame[column] = pd.to_datetime(frame[column], errors="raise").dt.strftime(
                    "%Y-%m-%d"
                )
        for column in ("created_at", "updated_at", "occurred_at", "reviewed_at", "available_at"):
            if column in frame:
                frame[column] = pd.to_datetime(frame[column], errors="raise", utc=True).map(
                    lambda value: value.isoformat() if pd.notna(value) else None
                )
        keys = UNIQUE.get(table)
        if keys and (not set(keys).issubset(frame.columns) or frame.duplicated(keys).any()):
            raise ValueError(f"Missing or duplicate natural key: {table}")
        frames[table] = frame
    for table, frame in frames.items():
        if frame.empty:
            continue
        for column, parent in (
            ("source_id", "data_sources"),
            ("player_id", "players"),
            ("session_id", "sessions"),
        ):
            if column in frame:
                parent_ids = set(frames[parent].get("id", []))
                if not set(frame[column]).issubset(parent_ids):
                    raise ValueError(f"Unknown {column} in {table}")
    return frames


def records(frames: dict[str, pd.DataFrame]) -> dict[str, list[dict]]:
    return {table: json.loads(frame.to_json(orient="records")) for table, frame in frames.items()}
