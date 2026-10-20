import json
from pathlib import Path

import pytest

from pipeline.src.load import fixture_sql
from pipeline.src.pipeline import run
from pipeline.src.transform import transform

FIXTURE = Path(__file__).resolve().parents[2] / "data/samples/synthetic.json"


def test_bronze_preserves_bytes_and_gold_has_no_invented_features(tmp_path):
    result = run(FIXTURE, tmp_path)
    assert result["status"] == "success"
    assert result["counts"]["players"] == 25
    assert result["loaded"] is False
    assert (
        tmp_path / "bronze" / result["run_id"] / "source.json"
    ).read_bytes() == FIXTURE.read_bytes()
    gold = json.loads((tmp_path / "gold" / result["run_id"] / "canonical.json").read_text())
    assert gold["derived_metrics"] == []
    assert all(a["alert_type"] == "software_demo" for a in gold["alerts"])
    second = run(FIXTURE, tmp_path)
    assert result["run_id"] != second["run_id"]
    assert result["source_sha256"] == second["source_sha256"]


def test_duplicate_and_orphan_rejected():
    data = json.loads(FIXTURE.read_text(encoding="utf-8"))
    data["players"].append(data["players"][0])
    with pytest.raises(ValueError, match="duplicate"):
        transform(json.dumps(data).encode())
    data["players"] = []
    with pytest.raises(ValueError, match="Unknown player_id"):
        transform(json.dumps(data).encode())


def test_failed_run_preserves_bronze_and_manifest(tmp_path):
    source = tmp_path / "invalid.json"
    source.write_text("{}")
    with pytest.raises(ValueError):
        run(source, tmp_path / "layers")
    manifest = next((tmp_path / "layers/bronze").glob("*/manifest.json"))
    assert json.loads(manifest.read_text())["status"] == "failed"


def test_sql_export_refuses_non_synthetic_sources():
    data = json.loads(FIXTURE.read_text(encoding="utf-8"))
    data["data_sources"][0]["kind"] = "club"
    with pytest.raises(ValueError, match="synthetic"):
        fixture_sql(data)


def test_numeric_normalization_and_required_values():
    data = json.loads(FIXTURE.read_text(encoding="utf-8"))
    data["player_session_metrics"][0]["total_distance"] = "3200.5"
    frames = transform(json.dumps(data).encode())
    assert frames["player_session_metrics"].iloc[0]["total_distance"] == 3200.5
    data["wellness"][0]["date"] = None
    with pytest.raises(ValueError, match="Missing required"):
        transform(json.dumps(data).encode())
