"""ML: agregación GPS, features GPS, partición temporal, inferencia y separación alertas/modelo."""

import json

import joblib
import numpy as np
import pandas as pd
import pytest

from src.evaluation.validation import rolling_origin_splits
from src.features.monitoring_features import build_features
from src.ingestion.gps import aggregate_frame
from src.models.candidates import fit_model
from src.models.inference import (
    OUTPUT_COLUMNS,
    POINTERS,
    _score,
    build_model_outputs,
    current_metadata,
    model_status,
)
from tests.conftest import make_days

# --------------------------------------------------------------------- GPS


def _gps_series(speeds_ms: list[float], hz: int = 10) -> pd.DataFrame:
    """Serie sintética a 10 Hz con 10 filas IMU por marca de tiempo (como SoccerMon)."""
    times = [
        f"10:00:{i / hz:04.1f}" if i < 600 else f"10:{i // 600:02d}:{(i % 600) / hz:04.1f}"
        for i in range(len(speeds_ms))
    ]
    rows = []
    for t, v in zip(times, speeds_ms, strict=True):
        rows.extend({"time": t, "speed": v, "heart_rate": 0} for _ in range(10))
    return pd.DataFrame(rows)


def test_gps_distance_and_speed_zones():
    # 10 s a 2 m/s (20 m) + 2 s a 6 m/s (12 m, alta velocidad) + 1 s a 7 m/s (7 m, sprint)
    speeds = [2.0] * 100 + [6.0] * 20 + [7.0] * 10
    out = aggregate_frame(_gps_series(speeds))
    assert out["total_distance_m"] == pytest.approx(39.0, abs=0.5)
    assert out["hsr_distance_m"] == pytest.approx(19.0, abs=0.5)
    assert out["sprint_distance_m"] == pytest.approx(7.0, abs=0.5)
    assert out["sprint_count"] == 1
    assert out["max_speed_kmh"] == pytest.approx(25.2)
    assert np.isnan(out["hr_mean"])  # sin banda: nulo, nunca 0


def test_gps_invalid_speed_is_discarded():
    out = aggregate_frame(_gps_series([2.0] * 50 + [40.0] * 5 + [2.0] * 50))
    assert out["max_speed_kmh"] == pytest.approx(7.2)
    assert out["gps_invalid_speed_share"] > 0


def test_gps_features_are_null_outside_coverage_and_past_only():
    n = 40
    days = make_days({"fatigue": [3.0] * n})
    days["has_gps"] = [False] * 10 + [True] * 20 + [False] * 10
    for col in ("total_distance_m", "hsr_distance_m", "sprint_distance_m", "max_speed_kmh"):
        days[col] = np.where(days["has_gps"], 1000.0, np.nan)
    days["accelerations"] = np.where(days["has_gps"], 10.0, np.nan)
    days["decelerations"] = np.where(days["has_gps"], 10.0, np.nan)
    features = build_features(days)
    assert features["distance_7d_sum"].iloc[:10].isna().all()  # antes de la cobertura
    assert features["distance_7d_sum"].iloc[16] == 7000.0
    # Días sin GPS dentro de la cobertura suman 0, no se rellenan con medias.
    assert features["distance_7d_sum"].iloc[32] == 4000.0
    # Cambiar el futuro no cambia el pasado.
    future = days.copy()
    future.loc[35:, "total_distance_m"] = 99999.0
    future.loc[35:, "has_gps"] = True
    changed = build_features(future)
    pd.testing.assert_series_equal(
        features["distance_7d_sum"].iloc[:35], changed["distance_7d_sum"].iloc[:35]
    )


# --------------------------------------------------------------------- validación


def test_rolling_origin_has_no_overlap_and_purges_horizon():
    dates = pd.date_range("2020-01-01", "2021-12-31")
    rows = pd.DataFrame({"date": dates})
    for _, train, test in rolling_origin_splits(rows, horizon=7):
        assert rows["date"].iloc[train].max() + pd.Timedelta(days=7) < rows["date"].iloc[test].min()
        assert not set(train) & set(test)


# --------------------------------------------------------------------- inferencia


def _fake_registry(tmp_path, approved: bool):
    rng = np.random.default_rng(0)
    features = ["load_7d_sum", "fatigue_7d_mean"]
    train = pd.DataFrame(rng.normal(size=(200, 2)), columns=features)
    train["target"] = (train["load_7d_sum"] + rng.normal(size=200) > 1.2).astype(int)
    model = fit_model("xgboost", train, features)
    artifact = tmp_path / "m.joblib"
    joblib.dump(model, artifact)
    scores = model.predict_proba(train[features].to_numpy())[:, 1]
    meta = {
        "version": "test-v1",
        "model": "xgboost",
        "approved": approved,
        "created_at": "2026-11-24T00:00:00+00:00",
        "target": "injury_onset_next_7",
        "horizon_days": 7,
        "features": features,
        "artifact": str(artifact),
        "level_thresholds": {
            "elevated": float(np.quantile(scores, 0.9)),
            "moderate": float(np.quantile(scores, 0.75)),
        },
        "reference_scores_quantiles": [
            float(q) for q in np.quantile(scores, np.linspace(0, 1, 101))
        ],
    }
    (tmp_path / "test-v1.json").write_text(json.dumps(meta))
    pointer = {"version": "test-v1", "approved": approved}
    (tmp_path / "current_recovery.json").write_text(json.dumps(pointer))
    (tmp_path / "current.json").write_text(json.dumps(pointer))  # registro de lesión (retirado)
    days = pd.DataFrame(
        {
            "player_id": ["p1", "p1", "p2"],
            "team_id": "A",
            "date": pd.to_datetime(["2021-01-01", "2021-01-02", "2021-01-01"]),
            "in_injury_episode": [False, True, False],
        }
    )
    feats = days[["player_id", "team_id", "date"]].assign(
        load_7d_sum=[2.0, 0.0, -1.0], fatigue_7d_mean=[0.0, 0.0, 0.0]
    )
    return days, feats


def test_no_outputs_without_approved_model(tmp_path):
    days, feats = _fake_registry(tmp_path, approved=False)
    status = model_status(tmp_path, "recovery")
    assert status["available"] is False and status["reason"] == "gate_rejected"
    out = build_model_outputs(days, feats, {"recovery": status}, tmp_path)
    assert out.empty and list(out.columns) == OUTPUT_COLUMNS


def test_withdrawn_injury_model_never_writes_outputs(tmp_path):
    """Iteración final: el modelo de lesión se retiró de la app. Aunque su registro dijera
    "approved", la inferencia no lo puntúa."""
    days, feats = _fake_registry(tmp_path, approved=True)
    assert "injury" not in POINTERS
    out = build_model_outputs(days, feats, {"injury": {"available": True}}, tmp_path)
    assert out.empty


def test_inference_writes_real_scores_levels_and_factors(tmp_path):
    days, feats = _fake_registry(tmp_path, approved=True)
    status = model_status(tmp_path, "recovery")
    assert status["available"] is True
    rows = days.merge(feats.drop(columns="team_id"), on=["player_id", "date"])
    out = _score(
        rows[~rows["in_injury_episode"]].reset_index(drop=True),
        current_metadata(tmp_path, "recovery"),
        "recovery",
    )
    assert len(out) == 2
    assert set(out["level"]) <= {"low", "moderate", "elevated", "insufficient_data"}
    assert set(out["data_coverage"]) <= {"high", "medium", "low"}
    assert (out["model_type"] == "recovery").all()
    assert out["percentile"].between(0, 100).all()
    high = out.set_index("player_id").loc["p1"]
    factors = json.loads(high["factors"])
    assert factors and factors[0]["feature"] == "load_7d_sum"  # sale del modelo (SHAP)
    assert high["score"] > out.set_index("player_id").loc["p2", "score"]


# --------------------------------------------------------------------- separación


def test_alerts_do_not_depend_on_model(tables):
    """Las alertas son estadística individual: ninguna columna ni regla del modelo."""
    alerts, signals = tables["alerts"], tables["signals"]
    forbidden = {"score", "percentile", "model_version", "risk_level"}
    assert not forbidden & set(alerts.columns)
    assert not forbidden & set(signals.columns)
    assert set(signals["signal_type"]) <= {
        "wellness_below_usual",
        "load_above_usual",
        "complaint_reported",
        "illness_reported",
        "recent_complaint",
        "readiness_low",
    }
