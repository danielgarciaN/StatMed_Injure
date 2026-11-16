"""Fixtures compartidas: el pipeline se ejecuta una vez sobre la muestra versionada."""

import json

import pandas as pd
import pytest

from pipeline.run import run
from src.utils.config import SAMPLE_DIR, WELLNESS_VARS


@pytest.fixture(scope="session")
def pipeline_output(tmp_path_factory):
    data_dir = tmp_path_factory.mktemp("data")
    summary = run(SAMPLE_DIR, data_dir)
    tables = {
        path.stem: pd.read_parquet(path)
        for layer in ("silver", "gold", "monitoring")
        for path in (data_dir / layer).glob("*.parquet")
    }
    quality = json.loads((data_dir / "silver" / "quality_report.json").read_text("utf-8"))
    manifest = json.loads((data_dir / "bronze" / "manifest.json").read_text("utf-8"))
    return {
        "dir": data_dir,
        "summary": summary,
        "tables": tables,
        "quality": quality,
        "manifest": manifest,
    }


@pytest.fixture(scope="session")
def tables(pipeline_output):
    return pipeline_output["tables"]


def make_days(values: dict, start: str = "2021-01-01", player: str = "TeamA-test") -> pd.DataFrame:
    """Gold mínimo construido a mano SOLO para tests unitarios de ventanas y reglas."""
    length = len(next(iter(values.values())))
    frame = pd.DataFrame(
        {
            "player_id": player,
            "team_id": "A",
            "date": pd.date_range(start, periods=length),
            "daily_load": 0.0,
            "n_sessions": 0,
            "session_minutes": 0.0,
            "has_session": False,
            "wellness_reported": False,
            "injury_onset": False,
            "in_injury_episode": False,
        }
    )
    for name in WELLNESS_VARS:
        frame[name] = float("nan")
    for name, column in values.items():
        frame[name] = column
    return frame
