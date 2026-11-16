"""Tests de señales y alertas (reglas de producto, no clínicas)."""

import pandas as pd

from src.alerts.build import explain_signal, format_number
from src.features.monitoring_features import build_features
from src.monitoring import config
from src.monitoring.signals import build_signals
from tests.conftest import make_days

GOLD_EXTRA = {
    "injury_reported": False,
    "injury_areas": None,
    "injury_max_severity": None,
    "injury_episode_id": None,
    "illness_reported": False,
    "illness_symptoms": None,
}


def _signals(values: dict) -> pd.DataFrame:
    days = make_days(values).assign(**GOLD_EXTRA)
    return build_signals(days, build_features(days))


def test_no_signal_without_enough_history():
    signals = _signals({"fatigue": [3.0] * 5 + [1.0]})
    assert signals.empty


def test_value_inside_usual_range_does_not_signal():
    signals = _signals({"fatigue": [3.0, 4.0] * 10 + [3.0]})
    assert signals.empty


def test_drop_below_usual_creates_attention_signal():
    signals = _signals({"fatigue": [4.0] * 20 + [3.0]})  # 1 punto = 2 desviaciones (suelo 0,5)
    assert len(signals) == 1
    signal = signals.iloc[0]
    assert (signal["signal_type"], signal["metric"]) == ("wellness_below_usual", "fatigue")
    assert signal["level"] == "attention"
    assert signal["value"] == 3 and signal["usual"] == 4
    assert signal["rules_version"] == config.RULES_VERSION


def test_three_reports_in_a_row_escalate_to_priority():
    signals = _signals({"fatigue": [4.0] * 25 + [2.6, 2.6, 2.6]})
    assert signals["level"].tolist() == ["attention", "attention", "priority"]
    assert signals["streak"].tolist() == [1, 2, 3]
    assert (signals["since_date"] == signals["date"].iloc[0]).all()


def test_higher_than_usual_wellness_is_not_a_signal():
    signals = _signals({"fatigue": [3.0] * 20 + [5.0]})
    assert signals.empty


def test_weekly_load_above_usual_signals():
    load = ([300.0] * 5 + [0.0] * 2) * 8 + [900.0] * 5
    signals = _signals({"daily_load": load})
    assert set(signals["signal_type"]) == {"load_above_usual"}
    assert (signals["value"] > signals["usual_high"]).all()


def test_explanation_is_written_for_staff(tables):
    signals = tables["signals"]
    wellness = signals[signals["signal_type"] == "wellness_below_usual"].iloc[0]
    text = explain_signal(wellness)
    assert "habitual" in text and "rango" in text
    for jargon in ("z-score", "desviación estándar", "baseline", "anomalía"):
        assert jargon not in text.lower()


def test_alert_level_and_text(tables):
    alerts, signals = tables["alerts"], tables["signals"]
    assert not alerts.duplicated(["player_id", "date"]).any()
    assert set(alerts["level"]) <= {"attention", "priority"}
    assert alerts["title"].str.len().gt(0).all()
    assert alerts["explanation"].str.len().gt(0).all()
    counts = signals.groupby(["player_id", "date"]).size()
    merged = alerts.set_index(["player_id", "date"])
    assert (merged["n_signals"] == counts.loc[merged.index]).all()
    many = merged[merged["n_signals"] >= config.MULTI_SIGNAL_PRIORITY]
    assert (many["level"] == "priority").all()


def test_reported_complaint_always_generates_alert(tables):
    days, alerts = tables["player_days"], tables["alerts"]
    reported = days.loc[days["injury_reported"], ["player_id", "date"]]
    merged = reported.merge(alerts, on=["player_id", "date"], how="left")
    assert merged["alert_id"].notna().all()


def test_spanish_number_format():
    assert format_number(2670, 0) == "2.670"
    assert format_number(3.4) == "3,4"
    assert format_number(float("nan")) == "s/d"
