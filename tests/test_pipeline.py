"""Tests del pipeline Bronze -> Silver -> Gold sobre la muestra real versionada."""

import pandas as pd

from src.transformation.gold import PLAYER_DAYS_DICTIONARY, build_injury_episodes
from src.utils.config import EPISODE_GAP_DAYS, SAMPLE_DIR, VALID_RANGES, WELLNESS_VARS


def test_bronze_keeps_source_files_untouched(pipeline_output):
    bronze = pipeline_output["dir"] / "bronze" / "subjective"
    for original in SAMPLE_DIR.rglob("*.csv"):
        copied = bronze / original.relative_to(SAMPLE_DIR)
        assert copied.read_bytes() == original.read_bytes()
    manifest = pipeline_output["manifest"]
    assert manifest["license"] == "CC BY 4.0"
    assert len(manifest["files"]) == 19
    assert all(len(item["sha256"]) == 64 for item in manifest["files"])


def test_silver_is_tidy_and_within_valid_ranges(tables):
    wellness = tables["wellness"]
    assert not wellness.duplicated(["player_id", "date"]).any()
    for variable, (low, high) in VALID_RANGES.items():
        values = wellness[variable].dropna()
        assert values.between(low, high).all(), variable
    sessions = tables["sessions"]
    assert (sessions["rpe"].between(1, 10)).all()
    assert (sessions["duration_min"] > 0).all()
    assert (sessions["srpe"] == sessions["rpe"] * sessions["duration_min"]).all()


def test_players_have_team_and_readable_code(tables):
    players = tables["players"]
    assert set(players["team_id"]) == {"A", "B"}
    assert players["player_code"].is_unique
    assert players["player_code"].str.fullmatch(r"[AB]\d{2}").all()


def test_gold_has_one_row_per_player_day_without_gaps(tables):
    days = tables["player_days"]
    assert not days.duplicated(["player_id", "date"]).any()
    for _, group in days.groupby("player_id"):
        expected = (group["date"].max() - group["date"].min()).days + 1
        assert len(group) == expected


def test_gold_columns_match_data_dictionary(tables):
    documented = [row[0] for row in PLAYER_DAYS_DICTIONARY]
    assert list(tables["player_days"].columns) == documented


def test_gold_daily_load_is_sum_of_session_srpe(tables):
    days = tables["player_days"].set_index(["player_id", "date"])
    expected = tables["sessions"].groupby(["player_id", "date"])["srpe"].sum()
    assert (days.loc[expected.index, "daily_load"] == expected).all()
    without_session = days[~days["has_session"]]
    # Sin sesión: 0 solo en descanso del equipo; en el resto la carga es desconocida (nula).
    rest = without_session["day_state"] == "team_rest"
    assert (without_session.loc[rest, "daily_load"] == 0).all()
    assert without_session.loc[~rest, "daily_load"].isna().all()
    assert without_session["rpe_mean"].isna().all()


def test_wellness_absent_days_are_null_not_zero(tables):
    days = tables["player_days"]
    missing = days[~days["wellness_reported"]]
    assert missing[WELLNESS_VARS].isna().all().all()


def test_injury_reports_are_grouped_into_episodes():
    players = pd.DataFrame({"player_id": ["p"], "player_code": ["A01"]})
    windows = pd.DataFrame({"player_id": ["p"], "first_date": [pd.Timestamp("2020-01-01")]})
    dates = ["2020-03-01", "2020-03-02", "2020-03-02", "2020-03-09", "2020-03-20"]
    reports = pd.DataFrame(
        {
            "player_id": "p",
            "date": pd.to_datetime(dates),
            "body_area": ["right_knee", "right_knee", "left_foot", "right_knee", "right_knee"],
            "severity": ["minor", "major", "minor", "minor", "minor"],
        }
    )
    episodes = build_injury_episodes(reports, players, windows)
    # 1, 2 y 9 de marzo: huecos <= 7 días -> un episodio. El 20 (11 días después) -> otro.
    assert len(episodes) == 2
    first = episodes.iloc[0]
    assert first["start_date"] == pd.Timestamp("2020-03-01")
    assert first["end_date"] == pd.Timestamp("2020-03-09")
    assert first["n_report_days"] == 3
    assert first["max_severity"] == "major"
    assert first["body_areas"] == "left_foot;right_knee"
    assert episodes.iloc[1]["episode_id"] == "A01-E02"


def test_episode_days_are_consistent_in_gold(tables):
    days, episodes = tables["player_days"], tables["injury_episodes"]
    assert days["injury_onset"].sum() == len(episodes)
    assert days.loc[days["injury_onset"], "in_injury_episode"].all()
    assert days.loc[days["injury_reported"], "in_injury_episode"].all()
    ordered = episodes.sort_values(["player_id", "start_date"])
    previous_end = ordered.groupby("player_id")["end_date"].shift(1)
    separation = (ordered["start_date"] - previous_end).dt.days.dropna()
    assert (separation > EPISODE_GAP_DAYS).all()
