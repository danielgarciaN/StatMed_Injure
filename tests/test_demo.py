"""Escenarios de validación (DEMO): separados de SoccerMon real, reproducibles y sin trampas."""

import io

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import pytest

from src.cleaning.silver import _players
from src.demo import is_demo_player
from src.demo.scenarios import DEMO_DATE, SCENARIOS, daily_plan, generate, gps_parquet, ramp
from src.ingestion.gps import aggregate_frame
from src.models.inference import OUTPUT_COLUMNS, _merge_history
from src.storage.postgres import assert_real_dataset

REAL = ["TeamA-d7299614-fa73-4f69-b5e9-f913e3154ff6", "TeamA-b58af410-da77-479e-b93c-e03617b9f36d"]


def test_demo_ids_never_collide_with_soccermon():
    assert all(is_demo_player(s.player_id) for s in SCENARIOS)
    assert not any(is_demo_player(pid) for pid in REAL)
    teams = {s.team for s in SCENARIOS}
    assert teams == {"A", "B"}  # repartidos entre equipos


def test_real_codes_do_not_change_when_demo_players_exist():
    alone = _players(REAL).set_index("player_id")["player_code"]
    mixed = _players(REAL + [s.player_id for s in SCENARIOS]).set_index("player_id")
    assert (mixed.loc[REAL, "player_code"] == alone.loc[REAL]).all()
    demo_codes = set(mixed.loc[[s.player_id for s in SCENARIOS], "player_code"])
    assert demo_codes == {"DEMO-A01", "DEMO-A02", "DEMO-B01", "DEMO-B02"}
    assert mixed["is_synthetic"].sum() == len(SCENARIOS)


def test_codes_reveal_nothing_about_the_scenario():
    for scenario in SCENARIOS:
        assert scenario.code in {"A01", "A02", "B01", "B02"}


def _calendar():
    days = pd.date_range("2021-06-01", "2021-11-18")
    rows = []
    for team in "AB":
        for day in days:
            rows.append(
                {
                    "team_id": team,
                    "date": day,
                    "team_sessions": 0 if day.dayofweek == 6 else 10,
                    "team_match_day": day.dayofweek == 5,
                }
            )
    return pd.DataFrame(rows)


def test_generation_is_reproducible_and_follows_the_team_calendar():
    calendar = _calendar()
    first = generate(SCENARIOS[0], calendar)
    second = generate(SCENARIOS[0], calendar)
    assert first["sessions"] == second["sessions"]
    assert all(pd.Timestamp(s["date"]).dayofweek != 6 for s in first["sessions"])  # descanso


def test_only_the_pre_injury_case_reports_a_complaint_and_only_after_demo_date():
    calendar = _calendar()
    for scenario in SCENARIOS:
        injuries = generate(scenario, calendar)["injuries"]
        if scenario.code == "B02":
            assert injuries and min(x["date"] for x in injuries) > DEMO_DATE
        else:
            assert injuries == []


def test_stable_case_has_no_designed_deterioration():
    stable = next(s for s in SCENARIOS if s.code == "A02")
    for t in range(-30, 1):
        assert all(v >= 0 for v in daily_plan(stable, t)["wellness"].values())
    assert ramp(-30, -21, 0) == 0 and ramp(0, -21, 0) == 1


def test_synthetic_gps_goes_through_the_real_aggregation():
    raw = pq.read_table(io.BytesIO(gps_parquet("TeamA-x", 80, 1.0, 1))).to_pandas()
    metrics = aggregate_frame(raw[["time", "speed", "heart_rate"]])
    assert 40 <= metrics["distance_per_min"] <= 80  # orden de magnitud del GPS real
    assert metrics["max_speed_kmh"] < 36


def test_demo_players_are_scored_out_of_sample_by_the_registered_model():
    demo = SCENARIOS[0].player_id
    history = pd.DataFrame(
        [
            {c: None for c in OUTPUT_COLUMNS}
            | {"player_id": REAL[0], "date": pd.Timestamp("2021-11-12")}
        ]
    )
    rows = pd.DataFrame(
        {"player_id": [REAL[0], demo], "date": pd.to_datetime(["2021-11-12", "2021-11-12"])}
    )

    class Model:
        def predict_proba(self, matrix):
            return np.column_stack([np.zeros(len(matrix)), np.full(len(matrix), 0.5)])

    import src.models.inference as inference

    original = inference._score
    inference._score = lambda data, metadata, kind, **_: pd.DataFrame(
        {"player_id": data["player_id"], "date": data["date"]}
    ).reindex(columns=OUTPUT_COLUMNS)
    try:
        merged = _merge_history(rows, {}, history, "recovery")
    finally:
        inference._score = original
    assert set(merged["player_id"]) == {REAL[0], demo}


def test_demo_dataset_can_never_be_loaded_into_supabase():
    with pytest.raises(ValueError):
        assert_real_dataset({"dataset_mode": "demo"}, pd.DataFrame({"is_synthetic": [False]}))
    with pytest.raises(ValueError):
        assert_real_dataset({"dataset_mode": "real"}, pd.DataFrame({"is_synthetic": [True]}))
    assert_real_dataset({"dataset_mode": "real"}, pd.DataFrame({"is_synthetic": [False]}))
