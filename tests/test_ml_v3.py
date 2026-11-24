"""Iteración 3: supervivencia, recuperación, features personales, puerta v2 y esquema."""

import numpy as np
import pandas as pd

from src.evaluation.experiment import alert_budget, episode_metrics
from src.evaluation.validation import leave_one_player_out
from src.features.monitoring_features import build_features
from src.models.inference import OUTPUT_COLUMNS
from src.models.quality_gate import GateInput, evaluate_gate
from src.models.recovery_targets import add_recovery_targets
from src.models.survival import c_index, survival_table
from tests.conftest import make_days


def _episode_days(n=70, onset=50, last_episode_day=52):
    days = make_days({"fatigue": [3.0] * n})
    days["wellness_reported"] = True
    for flag in ("injury_reported", "illness_reported", "match_reported"):
        days[flag] = False
    days["injury_onset"] = [i == onset for i in range(n)]
    days["in_injury_episode"] = [onset <= i <= last_episode_day for i in range(n)]
    episodes = pd.DataFrame(
        {
            "player_id": ["TeamA-test"],
            "start_date": [days["date"].iloc[onset]],
            "onset_observed": [True],
        }
    )
    return days, episodes


def test_time_to_event_and_censoring():
    days, episodes = _episode_days(n=70, onset=50)
    rows = survival_table(days, build_features(days), episodes).set_index("date")
    d = days["date"]
    assert rows.loc[d.iloc[45], "event"] == 1 and rows.loc[d.iloc[45], "duration"] == 5
    assert rows.loc[d.iloc[40], "event"] == 0 and rows.loc[d.iloc[40], "duration"] == 7
    # Últimos días: el seguimiento termina antes de 7 días -> censura en el último día.
    assert rows.loc[d.iloc[66], "event"] == 0 and rows.loc[d.iloc[66], "duration"] == 3
    assert not rows.loc[d.iloc[66], "fully_followed"]
    # Días dentro del episodio no están en riesgo.
    assert d.iloc[51] not in rows.index


def test_c_index_extremes():
    duration = np.array([1, 2, 3, 7])
    event = np.array([1, 1, 1, 0])
    assert c_index(duration, event, np.array([4, 3, 2, 1])) == 1.0
    assert c_index(duration, event, np.array([1, 2, 3, 4])) == 0.0


def test_lopo_never_mixes_players():
    rows = pd.DataFrame({"player_id": ["a", "a", "b", "c", "c"]})
    for player, train, test in leave_one_player_out(rows):
        assert set(rows.loc[test, "player_id"]) == {player}
        assert player not in set(rows.loc[train, "player_id"])


def test_personal_trend_feature_is_past_only():
    fatigue = [3.0] * 40 + [1.0] * 5
    features = build_features(make_days({"fatigue": fatigue}))
    last = features.iloc[-1]
    assert last["fatigue_7d_vs_usual"] == last["fatigue_7d_mean"] - last["fatigue_usual"]
    changed = make_days({"fatigue": fatigue[:-1] + [5.0]})
    assert (
        build_features(changed)["fatigue_7d_vs_usual"].iloc[30]
        == features["fatigue_7d_vs_usual"].iloc[30]
    )


def test_recovery_target_looks_at_next_day_only():
    soreness = [4.0] * 30 + [1.0] + [4.0] * 5
    days = make_days({"soreness": soreness, "readiness": [7.0] * 36, "fatigue": [4.0] * 36})
    for item in ("mood", "sleep_quality", "stress"):
        days[item] = 4.0
    out = add_recovery_targets(days)
    label = out["high_soreness_next_day__personal"]
    assert label.iloc[29] == 1  # mañana (día 30) cae por debajo de lo suyo
    assert label.iloc[30] == 0  # el propio día bajo no se etiqueta a sí mismo
    # Si mañana no hay cuestionario, no hay etiqueta.
    days.loc[31, "soreness"] = np.nan
    assert np.isnan(add_recovery_targets(days)["high_soreness_next_day__personal"].iloc[30])


def test_episode_metrics_and_budget():
    dates = pd.date_range("2021-01-01", periods=10)
    predictions = pd.DataFrame(
        {"player_id": "p", "team_id": "A", "date": dates, "target": [0] * 5 + [1] * 5}
    )
    predictions["m"] = np.arange(10)[::-1]  # más puntuación al principio
    onsets = pd.DataFrame({"player_id": ["p"], "start_date": [pd.Timestamp("2021-01-11")]})
    # Marcados los días 8-10 de enero: dentro de la ventana previa (4-10 de enero).
    flagged = predictions["m"].to_numpy() <= 2
    result = episode_metrics(predictions, flagged, onsets, horizon=7)
    assert result["episodes_detected"] == 1 and result["median_days_of_advance"] == 3
    # Marcados solo días fuera de la ventana: no cuenta como anticipado.
    early = predictions["m"].to_numpy() >= 7
    assert episode_metrics(predictions, early, onsets, horizon=7)["episodes_detected"] == 0
    table = alert_budget(predictions, "m", onsets, horizon=7)
    assert {row["budget"] for row in table} == {
        "1 jugador/día",
        "2 jugadores/día",
        "top 5 %",
        "top 10 %",
    }


def test_model_output_schema_separates_types_and_coverage():
    for column in ("model_type", "model_name", "data_coverage", "percentile", "factors"):
        assert column in OUTPUT_COLUMNS


def _gate(**overrides):
    base = dict(
        diff_ci_low_temporal=0.01,
        diff_ci_low_lopo=0.01,
        pr_auc_temporal=0.3,
        pr_auc_lopo=0.3,
        baseline_pr_auc_temporal=0.2,
        baseline_pr_auc_lopo=0.2,
        folds_better=3,
        reviews_per_hit=3.0,
        baseline_reviews_per_hit=4.0,
        recall_at_budget=0.5,
        baseline_recall_at_budget=0.4,
    )
    return evaluate_gate(GateInput(**{**base, **overrides}))["status"]


def test_quality_gate_states():
    assert _gate() == "approved"
    assert _gate(diff_ci_low_temporal=-0.01) == "experimental"
    assert _gate(diff_ci_low_temporal=-0.01, reviews_per_hit=5.0) == "rejected"
    assert _gate(pr_auc_lopo=0.1, diff_ci_low_lopo=-0.1) == "rejected"
