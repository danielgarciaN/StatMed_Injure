"""Iteración 4: GPS en recuperación e histórico walk-forward (sin fugas)."""

import json

import pandas as pd

from src.models.gps_history_experiment import (
    GPS_FOLDS,
    WITH_GPS,
    gps_splits,
    train_rows_for_month,
)
from src.models.inference import OUTPUT_COLUMNS, _merge_history, model_status
from src.models.recovery_experiment import RECOVERY_FEATURES


def _rows(start="2020-06-01", end="2020-12-31", players=("p1", "p2")):
    dates = pd.date_range(start, end)
    return pd.DataFrame(
        [
            {"player_id": p, "date": d, "target": int(i % 7 == 0)}
            for p in players
            for i, d in enumerate(dates)
        ]
    )


def test_walk_forward_train_never_sees_the_month():
    rows = _rows("2020-01-01", "2021-12-31")
    for month in pd.period_range("2020-03", "2021-12", freq="M"):
        train = train_rows_for_month(rows, month)
        # la etiqueta de la última fila (t+1) es anterior al primer día del mes
        assert (train["date"] + pd.Timedelta(days=1)).max() < month.start_time


def test_gps_splits_are_chronological_and_purged():
    rows = _rows()
    for (train_end, _), (_, train, test) in zip(GPS_FOLDS, gps_splits(rows), strict=True):
        assert rows.iloc[train]["date"].max() <= pd.Timestamp(train_end) - pd.Timedelta(days=1)
        assert rows.iloc[test]["date"].min() > pd.Timestamp(train_end)
        assert set(train).isdisjoint(test)


def test_gps_variant_only_adds_columns():
    assert WITH_GPS[: len(RECOVERY_FEATURES)] == RECOVERY_FEATURES
    assert len(set(WITH_GPS)) == len(WITH_GPS)


def _output(player, date, version):
    return {
        "player_id": player,
        "date": pd.Timestamp(date),
        "model_type": "recovery",
        "model_name": "xgboost",
        "model_version": version,
        "target": "high_soreness_next_day",
        "horizon_days": 1,
        "score": 0.2,
        "percentile": 50,
        "level": "low",
        "data_coverage": "high",
        "factors": "[]",
        "created_at": "x",
    }


def test_merge_history_uses_walk_forward_and_skips_warmup():
    history = pd.DataFrame([_output("p1", "2021-02-01", "v-wf-2021-02")])
    rows = pd.DataFrame(
        {"player_id": ["p1", "p1"], "date": pd.to_datetime(["2020-02-01", "2021-02-01"])}
    )
    merged = _merge_history(rows, {"version": "v"}, history)
    # el día de arranque (2020-02-01) no recibe salida; el cubierto conserva su modelo mensual
    assert list(merged.columns) == OUTPUT_COLUMNS
    assert merged["model_version"].tolist() == ["v-wf-2021-02"]


def test_model_status_exposes_history(tmp_path):
    metadata = {
        "version": "v1",
        "model": "xgboost",
        "target": "high_soreness_next_day",
        "horizon_days": 1,
        "created_at": "x",
        "status": "rejected",
        "walk_forward": {"first_month": "2020-09", "pr_auc": 0.4, "baseline_pr_auc": 0.3},
    }
    (tmp_path / "v1.json").write_text(json.dumps(metadata), encoding="utf-8")
    (tmp_path / "current_recovery.json").write_text(json.dumps({"version": "v1"}), encoding="utf-8")
    status = model_status(tmp_path, "recovery")
    # sin fichero walk-forward no se anuncia un histórico honesto
    assert status["history"] is None
    assert not status["available"]
    history = tmp_path / "wf.parquet"
    pd.DataFrame([_output("p1", "2021-02-01", "v1-wf-2021-02")]).to_parquet(history)
    metadata["walk_forward_outputs"] = str(history)
    (tmp_path / "v1.json").write_text(json.dumps(metadata), encoding="utf-8")
    assert model_status(tmp_path, "recovery")["history"]["first_month"] == "2020-09"


def test_gps_folds_switch_to_preregistered_2021_addendum():
    from src.models.gps_history_experiment import GPS_FOLDS_2021, folds_for

    assert folds_for(_rows()) == GPS_FOLDS
    rows_2021 = _rows("2020-06-01", "2021-12-31")
    assert folds_for(rows_2021) == GPS_FOLDS_2021
    assert len(GPS_FOLDS_2021) == 3  # C2 (">= 2 de 3 periodos") sin cambios
