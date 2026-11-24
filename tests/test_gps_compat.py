"""Compatibilidad 2020/2021 de los zips GPS: no se unen años con esquema distinto."""

import os
from pathlib import Path

from src.ingestion.gps_compat import compare
from src.utils.config import OBJECTIVE_MD5, objective_zips

COLUMNS = {"time": "string", "speed": "double", "heart_rate": "int64"}


def _report(name, **extra):
    base = {
        "file": name,
        "columns": dict(COLUMNS),
        "path_depth": [3],
        "gps_step_seconds_median": 0.1,
        "player_id_format_ok": True,
        "names_matching_pattern": 10,
        "parquet_files": 10,
        "speed_p50_max_ms": [0.5, 8.4],
    }
    return {**base, **extra}


def test_identical_years_are_compatible():
    assert compare([_report("objective-TeamA-2020.zip"), _report("objective-TeamA-2021.zip")]) == []


def test_schema_sampling_and_units_differences_are_reported():
    changed = _report(
        "objective-TeamA-2021.zip",
        columns={"time": "string", "speed": "float", "hr": "int64"},
        gps_step_seconds_median=0.2,
        speed_p50_max_ms=[1.8, 30.0],
    )
    issues = " ".join(compare([_report("objective-TeamA-2020.zip"), changed]))
    assert "columnas distintas" in issues and "heart_rate" in issues
    assert "muestreo GPS distinto" in issues
    assert "¿unidades?" in issues


def test_zenodo_md5_known_for_all_four_zips():
    assert set(OBJECTIVE_MD5) == {
        f"objective-Team{team}-{year}.zip" for team in "AB" for year in (2020, 2021)
    }


def test_external_folder_is_discovered_without_duplicates(tmp_path, monkeypatch):
    (tmp_path / "objective-TeamA-2021.zip").write_bytes(b"")
    monkeypatch.setenv("SOCCERMON_OBJECTIVE_DIR", str(tmp_path))
    names = [Path(p).name for p in objective_zips()]
    assert "objective-TeamA-2021.zip" in names
    assert len(names) == len(set(names))
    monkeypatch.delenv("SOCCERMON_OBJECTIVE_DIR")
    assert os.getenv("SOCCERMON_OBJECTIVE_DIR") is None
