"""Métricas de descanso/intensidad del análisis de umbrales (src/evaluation/thresholds.py)."""

import pandas as pd

from src.evaluation.thresholds import _extra_features, flag_rules


def _days(pattern: str) -> pd.DataFrame:
    """Una jugadora; '1' = día con sesión (carga 300), '0' = descanso."""
    dates = pd.date_range("2021-01-01", periods=len(pattern), freq="D")
    has = [c == "1" for c in pattern]
    return pd.DataFrame(
        {
            "player_id": "p1",
            "date": dates,
            "has_session": has,
            "daily_load": [300.0 if h else 0.0 for h in has],
        }
    )


def _sessions(days: pd.DataFrame, rpe: float = 5, minutes: float = 60) -> pd.DataFrame:
    rows = days[days["has_session"]]
    return pd.DataFrame(
        {"player_id": rows["player_id"], "date": rows["date"], "rpe": rpe, "duration_min": minutes}
    )


def test_consecutive_session_days_resets_on_rest_day():
    days = _days("1110111")
    out = _extra_features(days, _sessions(days))
    assert out["consecutive_session_days"].tolist() == [1, 2, 3, 0, 1, 2, 3]


def test_extra_features_only_use_past_days():
    days = _days("11111111111111")
    full = _extra_features(days, _sessions(days, rpe=9, minutes=130))
    cut = _extra_features(days.iloc[:8], _sessions(days.iloc[:8], rpe=9, minutes=130))
    cols = ["consecutive_session_days", "hard_sessions_7d", "max_minutes_7d", "load_prev_7d_sum"]
    pd.testing.assert_frame_equal(full[cols].iloc[:8], cut[cols], check_dtype=False)


def test_return_after_break_is_flagged_for_a_week():
    days = _days("1" + "0" * 10 + "1" + "0" * 8)
    out = _extra_features(days, _sessions(days))
    flags = out["return_after_break_7d"].tolist()
    assert flags[11:18] == [1] * 7 and flags[18] == 0


def test_missing_values_never_flag_a_rule():
    rows = pd.DataFrame(
        {
            "team_id": ["A", "A"],
            **{
                c: [float("nan"), float("nan")]
                for c in [
                    "acwr",
                    "load_7d_sum",
                    "load_prev_7d_sum",
                    "monotony_7d",
                    "strain_7d",
                    "load_7d_z",
                    "consecutive_session_days",
                    "sessions_7d",
                    "max_minutes_7d",
                    "hard_sessions_7d",
                    "return_after_break_7d",
                    "sleep_duration_h_7d_mean",
                    "soreness",
                    "fatigue",
                    "readiness",
                    "stress",
                    "fatigue_z",
                    "soreness_z",
                    "readiness_z",
                    "wellness_missing_7d",
                    "injury_days_28d",
                    "past_injury_count",
                ]
            },
        }
    )
    assert not flag_rules(rows).to_numpy().any()
