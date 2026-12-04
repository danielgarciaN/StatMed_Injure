"""Iteración 5 · P0: escalas, orientación, carga, referencias y estado del día."""

import math
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from src.alerts.build import explain_signal
from src.features.monitoring_features import build_features
from src.monitoring.metric_definitions import (
    DEFINITIONS,
    WELLNESS,
    interpret_change,
    state_phrase,
)
from src.transformation.gold import add_day_state
from tests.conftest import make_days

# ------------------------------------------------------------------ orientación


def test_every_wellness_scale_is_higher_is_better_with_bounds():
    for definition in WELLNESS:
        assert definition.higher_is_better is True
        assert definition.scale_min < definition.scale_max
    assert DEFINITIONS["readiness"].scale_max == 10
    assert DEFINITIONS["load_7d_sum"].higher_is_better is None


@pytest.mark.parametrize(
    ("metric", "change", "expected", "phrase"),
    [
        ("soreness", -1.3, "worsening", "más dolor muscular"),
        ("soreness", +1.0, "improving", "menos dolor muscular"),
        ("fatigue", -1.0, "worsening", "más fatiga"),
        ("stress", -1.0, "worsening", "más estrés"),
        ("sleep_quality", -1.0, "worsening", "peor calidad del sueño"),
        ("readiness", +2.0, "improving", "mayor disposición para entrenar"),
        ("load_7d_sum", +900, "higher", "más carga"),
    ],
)
def test_change_is_interpreted_as_state_not_number(metric, change, expected, phrase):
    direction = interpret_change(metric, change, outside_range=True)
    assert direction == expected
    assert state_phrase(metric, direction) == phrase


def test_within_range_or_tiny_change_is_stable():
    assert interpret_change("soreness", -1.3, outside_range=False) == "stable"
    assert interpret_change("soreness", -0.2, outside_range=True) == "stable"
    assert interpret_change("soreness", None, outside_range=True) is None


def test_readiness_is_not_availability():
    assert "NO indica disponibilidad" in DEFINITIONS["readiness"].description


def test_alert_text_describes_the_state():
    signal = SimpleNamespace(
        signal_type="wellness_below_usual",
        metric="soreness",
        value=2.0,
        usual=3.3,
        usual_low=2.8,
        usual_high=3.8,
        streak=1,
        since_date=pd.Timestamp("2021-01-01"),
        detail=None,
    )
    text = explain_signal(signal)
    assert text.startswith("Más dolor muscular de lo habitual")
    assert "por debajo" not in text


# ------------------------------------------------------------------ carga


def test_unknown_load_is_not_zero():
    load = [100.0] * 5 + [np.nan] * 2
    features = build_features(make_days({"daily_load": load}))
    last = features.iloc[-1]
    assert last["load_7d_sum"] == 500  # carga registrada (5 de 7 días)
    assert last["load_7d_known_days"] == 5
    assert math.isnan(last["atl_7d"])  # sin 6 días conocidos no se compara
    assert math.isnan(last["load_7d_z"])


def test_load_reference_ignores_unknown_and_injury_weeks():
    # 12 semanas de 1000 UA/semana, 4 semanas sin dato, 2 semanas con molestia y carga baja,
    # y una semana actual alta. La referencia debe seguir en ~1000, no hundirse.
    normal = [1000 / 7] * 84
    unknown = [np.nan] * 28
    injured = [50.0] * 14
    current = [3000 / 7] * 7
    load = normal + unknown + injured + current
    episode = [False] * 112 + [True] * 14 + [False] * 7
    features = build_features(make_days({"daily_load": load, "in_injury_episode": episode}))
    last = features.iloc[-1]
    assert last["load_7d_usual"] == pytest.approx(1000, rel=0.01)
    assert last["load_7d_vs_usual_ratio"] == pytest.approx(3.0, rel=0.01)


def _gps_squad(missing: dict[str, list[int]], team_off: list[int], length: int = 10):
    """4 jugadores con 1000 m/día de GPS; `missing` quita días a un jugador y `team_off`
    son días sin GPS para nadie (el equipo no registró)."""
    frames = []
    for i in range(4):
        player = f"TeamA-p{i}"
        has = [d not in team_off and d not in missing.get(player, []) for d in range(length)]
        frame = make_days({"daily_load": [100.0] * length}, player=player)
        frame["has_gps"] = has
        for column in ("total_distance_m", "hsr_distance_m", "sprint_distance_m"):
            frame[column] = [1000.0 if h else np.nan for h in has]
        frame["accelerations"] = [10.0 if h else np.nan for h in has]
        frame["decelerations"] = [10.0 if h else np.nan for h in has]
        frame["max_speed_kmh"] = [30.0 if h else np.nan for h in has]
        frames.append(frame)
    return build_features(pd.concat(frames, ignore_index=True)).set_index(["player_id", "date"])


def test_unknown_gps_day_is_not_zero():
    # p0 no tiene GPS los días 8 y 9 mientras el equipo sí registró → desconocidos.
    out = _gps_squad({"TeamA-p0": [8, 9]}, team_off=[])
    last = out.loc["TeamA-p0"].iloc[-1]
    assert last["gps_known_days_7d"] == 5
    assert math.isnan(last["distance_7d_sum"])  # antes: 5000 (dos ceros falsos)
    assert out.loc["TeamA-p1"].iloc[-1]["distance_7d_sum"] == 7000


def test_day_without_team_gps_is_a_known_zero():
    out = _gps_squad({}, team_off=[5])
    last = out.loc["TeamA-p0"].iloc[-1]
    assert last["gps_known_days_7d"] == 7
    assert last["distance_7d_sum"] == 6000
    assert last["accdec_7d_sum"] == 6 * 20


def test_weekly_mean_28d_and_ratio_are_different_metrics():
    load = [100.0] * 21 + [300.0] * 7
    last = build_features(make_days({"daily_load": load})).iloc[-1]
    assert last["load_7d_sum"] == 2100
    assert last["load_28d_weekly_mean"] == pytest.approx((2100 + 2100) / 4)
    assert last["acwr"] == pytest.approx(2100 / last["load_28d_weekly_mean"])


def test_wellness_reference_excludes_complaint_days():
    soreness = [4.0] * 20 + [1.0] * 5 + [4.0]
    episode = [False] * 20 + [True] * 5 + [False]
    features = build_features(make_days({"soreness": soreness, "in_injury_episode": episode}))
    assert features["soreness_usual"].iloc[-1] == pytest.approx(4.0)


# ------------------------------------------------------------------ estado del día


def _day(player, has_session, **extra):
    base = {
        "player_id": player,
        "team_id": "A",
        "date": pd.Timestamp("2021-03-01"),
        "has_session": has_session,
        "daily_load": 300.0 if has_session else 0.0,
        "illness_reported": False,
        "in_injury_episode": False,
        "match_reported": False,
        "team_match_day": False,
    }
    return {**base, **extra}


def test_day_state_never_invents():
    trained = [_day(f"p{i}", True) for i in range(3)]
    days = pd.DataFrame(
        [
            *trained,
            _day("silent", False),
            _day("hurt", False, in_injury_episode=True),
            _day("sick", False, illness_reported=True),
        ]
    )
    out = add_day_state(days).set_index("player_id")
    assert out.loc["p0", "day_state"] == "training"
    assert out.loc["silent", "day_state"] == "no_data"  # el equipo entrenó: no es descanso
    assert out.loc["hurt", "day_state"] == "injured"
    assert out.loc["sick", "day_state"] == "ill"
    assert out.loc[["silent", "hurt", "sick"], "daily_load"].isna().all()
    assert not out.loc["silent", "load_known"]


def test_team_rest_is_known_zero_load():
    days = pd.DataFrame([_day("a", False), _day("b", False), _day("c", True)])
    out = add_day_state(days).set_index("player_id")
    assert out.loc["a", "day_state"] == "team_rest"
    assert out.loc["a", "daily_load"] == 0
    assert out.loc["a", "load_known"]


# ------------------------------------------------------------------ alineación t → t+1


def test_recovery_label_at_t_is_the_state_of_t_plus_1():
    from src.models.recovery_targets import add_recovery_targets
    from src.utils.config import WELLNESS_VARS

    n = 40
    soreness = [4.0] * n
    soreness[30] = 1.0  # día 30: mucho más dolor de lo habitual
    days = make_days({"soreness": soreness})
    for name in WELLNESS_VARS:
        if name != "soreness":
            days[name] = 3.0
    labelled = add_recovery_targets(days)
    label = labelled["high_soreness_next_day__personal"]
    assert label.iloc[29] == 1.0  # la predicción del día 29 mira el día 30
    assert label.iloc[30] == 0.0  # el día 30 mira el 31 (vuelve a 4)
    assert label.iloc[28] == 0.0


def test_observed_outcome_matches_target_of_the_same_row():
    from src.models.inference import _score

    class Constant:
        def predict_proba(self, matrix):
            return np.column_stack([np.zeros(len(matrix)), np.full(len(matrix), 0.3)])

    data = pd.DataFrame(
        {
            "player_id": ["p", "p", "p"],
            "date": pd.date_range("2021-01-01", periods=3),
            "x": [1.0, 2.0, 3.0],
            "questionnaire_completed_7d": [7, 7, 7],
            "high_soreness_next_day__personal": [1.0, 0.0, np.nan],
        }
    )
    metadata = {
        "features": ["x"],
        "reference_scores_quantiles": list(np.linspace(0, 1, 101)),
        "level_thresholds": {"elevated": 0.9, "moderate": 0.75},
        "model": "otro",
        "version": "v",
        "target": "high_soreness_next_day",
        "horizon_days": 1,
    }
    out = _score(data, metadata, "recovery", model=Constant())
    assert out["observed_outcome"].tolist()[:2] == [True, False]
    assert pd.isna(out["observed_outcome"].iloc[2])


def test_adding_a_gps_year_does_not_renumber_previous_players():
    from src.transformation.gold import _with_gps_players

    players = pd.DataFrame(
        {
            "player_id": ["TeamA-s1"],
            "team_id": ["A"],
            "team_name": ["Equipo A"],
            "player_code": ["A01"],
        }
    )
    gps_2020 = pd.DataFrame(
        {"player_id": ["TeamA-zz", "TeamA-mm"], "date": pd.to_datetime(["2020-06-01"] * 2)}
    )
    before = _with_gps_players(players, gps_2020).set_index("player_id")["player_code"]
    gps_2021 = pd.DataFrame({"player_id": ["TeamA-aa"], "date": pd.to_datetime(["2021-03-01"])})
    after = _with_gps_players(players, pd.concat([gps_2020, gps_2021])).set_index("player_id")[
        "player_code"
    ]
    assert after["TeamA-mm"] == before["TeamA-mm"] == "A02"
    assert after["TeamA-zz"] == before["TeamA-zz"] == "A03"
    assert after["TeamA-aa"] == "A04"
