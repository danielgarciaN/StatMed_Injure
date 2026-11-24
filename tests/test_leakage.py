"""Tests automáticos de leakage del diseño de modelado."""

import numpy as np
import pandas as pd
from sklearn.pipeline import Pipeline

from src.evaluation.validation import (
    ROLLING_ORIGIN_FOLDS,
    leave_one_player_out,
    rolling_origin_splits,
)
from src.features.monitoring_features import build_features
from src.models.candidates import make_models
from src.models.dataset import (
    HORIZONS,
    MIN_HISTORY_DAYS,
    MODEL_FEATURES,
    add_targets,
    build_model_table,
    modelling_rows,
)
from tests.conftest import make_days

FORBIDDEN_FEATURES = {
    # Describen la propia lesión o son su consecuencia directa.
    "injury_reported",
    "injury_areas",
    "injury_max_severity",
    "injury_episode_id",
    "in_injury_episode",
    "injury_onset",
    # Identifican a la jugadora, al equipo o al momento del calendario.
    "player_id",
    "team_id",
    "date",
    "days_observed",
}


def _table(tables) -> pd.DataFrame:
    return build_model_table(
        tables["player_days"],
        tables["player_features"],
        tables["injury_episodes"],
        tables["signals"],
    )


def test_target_only_looks_at_future_days():
    onset = [False] * 10 + [True] + [False] * 9
    days = make_days({"injury_onset": onset, "in_injury_episode": onset})
    episodes = pd.DataFrame(
        {
            "player_id": ["TeamA-test"],
            "start_date": [days["date"].iloc[10]],
            "onset_observed": [True],
        }
    )
    targets = add_targets(days, episodes)
    for horizon in HORIZONS:
        positive = targets.index[targets[f"injury_onset_next_{horizon}"] == 1].tolist()
        # Solo los k días ANTERIORES al inicio son positivos; el día del inicio no.
        assert positive == list(range(max(0, 10 - horizon), 10))


def test_rows_without_full_future_window_are_censored():
    days = make_days({"daily_load": [0.0] * 20})
    episodes = pd.DataFrame(
        {"player_id": [], "start_date": pd.to_datetime([]), "onset_observed": []}
    )
    targets = add_targets(days, episodes)
    for horizon in HORIZONS:
        observed = targets[f"horizon_observed_{horizon}"]
        assert observed.sum() == len(days) - horizon
        assert not observed.iloc[-horizon:].any()


def test_risk_set_excludes_days_inside_an_episode(tables):
    table = _table(tables)
    for horizon in HORIZONS:
        rows = modelling_rows(table, horizon)
        assert not rows["in_injury_episode"].any()
        assert (rows["days_observed"] > MIN_HISTORY_DAYS).all()
        assert rows[f"horizon_observed_{horizon}"].all()


def test_episodes_without_observed_onset_are_never_positive(tables):
    table = _table(tables)
    episodes = tables["injury_episodes"]
    hidden = episodes[~episodes["onset_observed"]]
    for episode in hidden.itertuples():
        before = table[
            (table["player_id"] == episode.player_id)
            & (table["date"] < episode.start_date)
            & (table["date"] >= episode.start_date - pd.Timedelta(days=7))
        ]
        other_onsets = episodes[
            (episodes["player_id"] == episode.player_id)
            & episodes["onset_observed"]
            & (episodes["start_date"] > episode.start_date)
            & (episodes["start_date"] <= episode.start_date + pd.Timedelta(days=7))
        ]
        if other_onsets.empty:
            assert before["injury_onset_next_7"].sum() == 0


def test_model_features_do_not_describe_the_injury_itself():
    assert not FORBIDDEN_FEATURES & set(MODEL_FEATURES)
    assert not any(
        name.startswith(("injury_onset_next", "horizon_observed")) for name in MODEL_FEATURES
    )


def test_changing_the_future_does_not_change_model_inputs(tables):
    days = tables["player_days"]
    cut = days["date"].quantile(0.5)
    altered = days.copy()
    future = altered["date"] > cut
    altered.loc[future, "daily_load"] = 9999.0
    altered.loc[future, ["fatigue", "soreness", "readiness"]] = 1.0
    original = build_features(days)
    changed = build_features(altered)
    features_in_table = [name for name in MODEL_FEATURES if name in original.columns]
    past = original["date"] <= cut
    pd.testing.assert_frame_equal(
        original.loc[past, features_in_table], changed.loc[past, features_in_table]
    )


def test_rolling_origin_trains_only_on_the_past_with_purge(tables):
    rows = modelling_rows(_table(tables), 7)
    folds = list(rolling_origin_splits(rows, 7))
    assert len(folds) == len(ROLLING_ORIGIN_FOLDS)
    for (_, train, test), (train_end, _) in zip(folds, ROLLING_ORIGIN_FOLDS, strict=True):
        assert len(np.intersect1d(train, test)) == 0
        if len(train) and len(test):
            last_train = rows["date"].iloc[train].max()
            first_test = rows["date"].iloc[test].min()
            assert last_train < first_test
            # El target del último día de train (t+1..t+7) no entra en el periodo de test.
            assert last_train + pd.Timedelta(days=7) <= pd.Timestamp(train_end)


def test_leave_one_player_out_never_shares_a_player(tables):
    rows = modelling_rows(_table(tables), 7)
    seen = []
    for player, train, test in leave_one_player_out(rows):
        assert set(rows["player_id"].iloc[test]) == {player}
        assert player not in set(rows["player_id"].iloc[train])
        seen.append(player)
    assert sorted(seen) == sorted(rows["player_id"].unique())


def test_preprocessing_lives_inside_the_model_pipeline():
    """Imputación y escalado se ajustan solo con train porque van dentro del Pipeline."""
    for name, model in make_models().items():
        assert isinstance(model, Pipeline), name
    logistic = make_models()["regresion_logistica"]
    assert [step for step, _ in logistic.steps] == [
        "simpleimputer",
        "standardscaler",
        "logisticregression",
    ]


def test_days_without_subjective_activity_are_not_at_risk():
    """Sin cuestionario/sRPE no se puede observar una molestia: esos días no son negativos."""
    from src.features.monitoring_features import build_features
    from src.models.dataset import build_model_table

    n = 80
    days = make_days({"fatigue": [3.0] * n})
    for flag in ("injury_reported", "illness_reported", "match_reported"):
        days[flag] = False
    # Actividad subjetiva solo entre los días 20 y 59; antes y después, solo GPS.
    days["wellness_reported"] = [20 <= i < 60 for i in range(n)]
    table = build_model_table(
        days,
        build_features(days),
        pd.DataFrame(columns=["player_id", "start_date", "onset_observed"]),
    )
    at_risk = table.index[table["at_risk"]]
    assert at_risk.min() > 20 + 28 - 1 - 1 and at_risk.max() < 60
