"""Tests de las features de monitorización: ventanas, bordes y ausencia de leakage."""

import numpy as np
import pandas as pd
import pytest

from src.features.monitoring_features import (
    BASELINE_MIN_REPORTS,
    FEATURE_COLUMNS,
    build_features,
)
from tests.conftest import make_days


def test_load_windows_use_exact_days_and_need_enough_known_days():
    load = [100.0] * 28 + [800.0]
    features = build_features(make_days({"daily_load": load}))
    # Carga registrada: se publica con >= 4 días conocidos; comparaciones con >= 6.
    assert features["load_7d_sum"].iloc[:3].isna().all()
    assert features["load_7d_sum"].iloc[3] == 400
    assert pd.isna(features["atl_7d"].iloc[4])
    assert features["load_7d_sum"].iloc[6] == 700
    assert features["load_7d_sum"].iloc[28] == 6 * 100 + 800
    assert pd.isna(features["ctl_28d"].iloc[19])
    assert features["ctl_28d"].iloc[27] == pytest.approx(100)
    assert features["acwr"].iloc[27] == pytest.approx(1.0)
    assert features["acwr"].iloc[28] == pytest.approx((1400 / 7) / (3500 / 28))


def test_acwr_and_monotony_are_null_instead_of_infinite():
    features = build_features(make_days({"daily_load": [0.0] * 30}))
    assert features["acwr"].isna().all()
    assert features["monotony_7d"].isna().all()
    assert not np.isinf(features.select_dtypes("number")).any().any()


def test_usual_value_excludes_today():
    fatigue = [3.0] * 20 + [1.0]
    features = build_features(make_days({"fatigue": fatigue}))
    # El valor de hoy (1) no puede formar parte de su propia referencia (3).
    assert features["fatigue_usual"].iloc[20] == pytest.approx(3.0)
    assert features["fatigue_z"].iloc[20] == pytest.approx((1 - 3) / 0.5)


def test_no_reference_with_few_reports():
    fatigue = [3.0] * (BASELINE_MIN_REPORTS - 1) + [1.0]
    features = build_features(make_days({"fatigue": fatigue}))
    assert features["fatigue_usual"].isna().all()
    assert features["fatigue_z"].isna().all()


def test_missing_wellness_days_do_not_count_as_values():
    fatigue = [3.0, np.nan] * 12 + [3.0]
    features = build_features(make_days({"fatigue": fatigue}))
    assert features["fatigue_usual"].iloc[-1] == pytest.approx(3.0)


def test_injury_history_only_counts_the_past():
    onset = [False] * 5 + [True] + [False] * 10
    episode = [False] * 5 + [True, True, True] + [False] * 8
    features = build_features(make_days({"injury_onset": onset, "in_injury_episode": episode}))
    assert features["past_injury_count"].iloc[5] == 0  # el día del inicio aún no cuenta
    assert features["past_injury_count"].iloc[6] == 1
    assert pd.isna(features["days_since_last_injury"].iloc[5])
    assert features["days_since_last_injury"].iloc[8] == 1
    assert features["days_since_last_injury"].iloc[10] == 3


def test_features_do_not_depend_on_future_rows(tables):
    """Leakage: cambiar datos posteriores a t no altera ninguna feature en días <= t."""
    days = tables["player_days"]
    cut = days["date"].quantile(0.6)
    original = build_features(days)

    altered = days.copy()
    future = altered["date"] > cut
    rng = np.random.default_rng(0)
    altered.loc[future, "daily_load"] = rng.uniform(0, 3000, future.sum())
    for column in ("fatigue", "readiness", "soreness", "sleep_duration_h"):
        altered.loc[future, column] = rng.integers(1, 5, future.sum()).astype(float)
    altered.loc[future, ["injury_onset", "in_injury_episode"]] = True
    changed = build_features(altered)

    past = original["date"] <= cut
    pd.testing.assert_frame_equal(
        original.loc[past, FEATURE_COLUMNS], changed.loc[past, FEATURE_COLUMNS]
    )


def test_features_match_truncated_history(tables):
    """Leakage: calcular con el histórico cortado en t da lo mismo que con todo."""
    days = tables["player_days"]
    cut = days["date"].quantile(0.5)
    full = build_features(days)
    truncated = build_features(days[days["date"] <= cut])
    expected = full[full["date"] <= cut].reset_index(drop=True)
    pd.testing.assert_frame_equal(expected[FEATURE_COLUMNS], truncated[FEATURE_COLUMNS])


def test_one_feature_row_per_player_day(tables):
    features, days = tables["player_features"], tables["player_days"]
    assert len(features) == len(days)
    assert not features.duplicated(["player_id", "date"]).any()


def test_questionnaire_completed_of_expected():
    """'6 de 7 días': completados en la ventana; esperados = días en el sistema (máx. 7)."""
    reported = [True, True, False, True, True, True, True, True, False]
    features = build_features(make_days({"wellness_reported": reported}))
    assert features["questionnaire_expected_7d"].tolist() == [1, 2, 3, 4, 5, 6, 7, 7, 7]
    assert features["questionnaire_completed_7d"].tolist() == [1, 2, 2, 3, 4, 5, 6, 6, 5]
    assert (features["questionnaire_completed_7d"] <= features["questionnaire_expected_7d"]).all()
