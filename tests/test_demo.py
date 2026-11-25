"""Perfiles sintéticos de validación: visibles en la app, nunca en modelos ni estadísticas."""

import io

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

import src.demo.scoring as scoring
from src.cleaning.silver import _players
from src.demo import VALIDATION_CODES, is_demo_player, real_only
from src.demo.scenarios import PEAK, SCENARIOS, daily_plan, generate, gps_parquet, ramp
from src.features.monitoring_features import team_reference_bands
from src.ingestion.gps import aggregate_frame
from src.models.inference import OUTPUT_COLUMNS, _merge_history
from src.transformation.gold import _with_gps_players, add_day_state

REAL = ["TeamA-d7299614-fa73-4f69-b5e9-f913e3154ff6", "TeamA-b58af410-da77-479e-b93c-e03617b9f36d"]
IDS = list(VALIDATION_CODES)


def test_profiles_look_like_any_other_player():
    assert len(SCENARIOS) == 4 and {s.team for s in SCENARIOS} == {"A", "B"}
    for scenario in SCENARIOS:
        uuid = scenario.player_id.split("-", 1)[1]
        assert len(uuid) == 36 and set(uuid) <= set("0123456789abcdef-")
        assert scenario.code[0] == scenario.team and scenario.code[1:].isdigit()
    assert not any(is_demo_player(pid) for pid in REAL)


def test_real_codes_do_not_change():
    alone = _players(REAL).set_index("player_id")["player_code"]
    mixed = _players(REAL + IDS).set_index("player_id")
    assert (mixed.loc[REAL, "player_code"] == alone.loc[REAL]).all()
    assert mixed.loc[IDS, "player_code"].to_dict() == VALIDATION_CODES
    assert set(mixed.index[mixed["is_synthetic"]]) == set(IDS)


def test_gps_only_players_never_take_a_reserved_code():
    players = pd.DataFrame(
        {
            "player_id": [REAL[0], IDS[0]],
            "team_id": "A",
            "team_name": "Equipo A",
            "player_code": ["A40", "A41"],
            "is_synthetic": [False, True],
        }
    )
    gps = pd.DataFrame({"player_id": ["TeamA-0a"], "date": pd.to_datetime(["2022-01-01"])})
    codes = _with_gps_players(players, gps).set_index("player_id")["player_code"]
    assert codes["TeamA-0a"] == "A43"


def test_profiles_do_not_change_the_day_state_of_real_players():
    base = {
        "team_id": "A",
        "date": pd.Timestamp("2021-06-01"),
        "daily_load": 0.0,
        "illness_reported": False,
        "in_injury_episode": False,
        "match_reported": False,
        "team_match_day": False,
    }
    rows = [{**base, "player_id": "a", "has_session": False}]
    rows += [{**base, "player_id": "b", "has_session": True}]
    rows += [{**base, "player_id": pid, "has_session": True} for pid in IDS[:2]]
    state = add_day_state(pd.DataFrame(rows)).set_index("player_id")
    assert state.loc["a", "team_sessions"] == 1  # los dos perfiles no cuentan
    assert state.loc["a", "day_state"] == "team_rest"


def test_team_references_ignore_profiles():
    features = pd.DataFrame(
        {"player_id": [REAL[0], IDS[0]], "team_id": "A", "load_7d_sum": [1000.0, 9000.0]}
    ).assign(acwr=1.0, monotony_7d=1.0)
    assert team_reference_bands(features)["A"]["load_7d_sum"]["p90"] == 1000.0


def test_models_never_see_profiles(monkeypatch):
    import src.models.dataset as dataset

    seen = {}

    def spy(player_days, episodes):
        seen["players"] = set(player_days["player_id"])
        raise StopIteration

    monkeypatch.setattr(dataset, "add_targets", spy)
    days = pd.DataFrame({"player_id": [*REAL, *IDS]})
    try:
        dataset.build_model_table(days, days, days)
    except StopIteration:
        pass
    assert seen["players"] == set(REAL)
    assert set(real_only(days)["player_id"]) == set(REAL)


def _calendar():
    rows = []
    for team in "AB":
        for day in pd.date_range("2021-05-01", "2021-12-31"):
            rows.append(
                {
                    "team_id": team,
                    "date": day,
                    "team_sessions": 0 if day.dayofweek == 6 else 10,
                    "team_match_day": day.dayofweek == 5,
                    "has_gps": 0 if team == "A" and day.month == 12 else 5,
                }
            )
    return pd.DataFrame(rows)


def test_generation_is_reproducible_and_follows_the_real_team():
    calendar = _calendar()
    first, second = (generate(SCENARIOS[0], calendar) for _ in range(2))
    assert first["sessions"] == second["sessions"] and first["wellness"] == second["wellness"]
    assert all(x["date"].dayofweek != 6 for x in first["sessions"])  # descanso del equipo
    assert all(x["date"].month != 12 for x in first["gps"])  # sin GPS si el equipo no tiene


def test_only_one_profile_reports_a_complaint_and_after_its_peak():
    calendar = _calendar()
    with_complaint = {s.code: generate(s, calendar)["injuries"] for s in SCENARIOS}
    assert [code for code, items in with_complaint.items() if items] == ["B40"]
    assert min(x["date"] for x in with_complaint["B40"]) > PEAK["B"]


def test_control_profile_has_no_designed_deterioration():
    control = next(s for s in SCENARIOS if s.code == "A42")
    assert all(daily_plan(control, t)["wellness"] == {} for t in range(-30, 1))
    assert ramp(-30, -21, 0) == 0 and ramp(0, -21, 0) == 1


def test_synthetic_gps_goes_through_the_real_aggregation():
    raw = pq.read_table(io.BytesIO(gps_parquet("TeamA-x", 80, 1.0, 1))).to_pandas()
    metrics = aggregate_frame(raw[["time", "speed", "heart_rate"]])
    assert 40 <= metrics["distance_per_min"] <= 80 and metrics["max_speed_kmh"] < 36


def test_profiles_are_scored_by_past_only_models(monkeypatch):
    days = pd.date_range("2020-01-01", "2021-12-31")
    labelled = pd.DataFrame({"player_id": REAL[0], "date": list(days) * 4, "target": 0})
    used = {}

    def monthly(train, metadata, month):
        used[month] = train
        return "modelo"

    monkeypatch.setattr(scoring, "_labelled", lambda *_: labelled)
    monkeypatch.setattr(scoring, "_monthly_model", monthly)
    monkeypatch.setattr(
        scoring,
        "_score",
        lambda data, metadata, kind, model, version: data.assign(model_version=version),
    )
    rows = pd.DataFrame({"player_id": IDS[0], "date": pd.to_datetime(["2021-11-20", "2021-12-31"])})
    out = scoring.score_validation(rows, {"version": "v", "target": "t"}, "recovery")
    assert out["model_version"].tolist() == ["v-wf-2021-11", "v-wf-2021-12"]
    for month, train in used.items():
        assert (train["date"] + pd.Timedelta(days=1)).max() < month.start_time
        assert not train["player_id"].map(is_demo_player).any()


def test_real_history_is_untouched_by_profiles(monkeypatch):
    covered = {"player_id": REAL[0], "date": pd.Timestamp("2021-11-12"), "score": 0.42}
    history = pd.DataFrame([{c: None for c in OUTPUT_COLUMNS} | covered])
    rows = pd.DataFrame(
        {"player_id": [REAL[0], IDS[0]], "date": pd.to_datetime(["2021-11-12"] * 2)}
    )
    monkeypatch.setattr(
        scoring,
        "score_validation",
        lambda data, *_: data.reindex(columns=OUTPUT_COLUMNS),
    )
    merged = _merge_history(rows, {}, history).set_index("player_id")
    assert np.isclose(float(merged.loc[REAL[0], "score"]), 0.42)
    assert set(merged.index) == {REAL[0], IDS[0]}
