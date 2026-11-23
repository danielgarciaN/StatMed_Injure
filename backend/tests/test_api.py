"""Tests de contrato de la API sobre la salida real del pipeline (muestra versionada)."""

import os

os.environ["DATA_SOURCE"] = "files"  # antes de importar la app: no requiere base de datos

import pytest  # noqa: E402
from app.core.config import Settings  # noqa: E402
from app.main import create_app  # noqa: E402
from app.repositories.files import FilesRepository  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

TOKEN = "t" * 40


@pytest.fixture(scope="module")
def client(pipeline_output):
    repository = FilesRepository(pipeline_output["dir"])
    settings = Settings(data_source="files", api_access_token=TOKEN, _env_file=None)
    with TestClient(create_app(settings, repository)) as test_client:
        test_client.headers["Authorization"] = f"Bearer {TOKEN}"
        yield test_client


@pytest.fixture(scope="module")
def team(client):
    return client.get("/api/v1/teams").json()[0]


@pytest.fixture(scope="module")
def player_id(client, team):
    squad = client.get(f"/api/v1/teams/{team['team_id']}/squad").json()
    return squad["players"][0]["player_id"]


def test_health_is_public_and_data_needs_token(client):
    assert client.get("/health", headers={"Authorization": ""}).json() == {"status": "ok"}
    assert client.get("/api/v1/teams", headers={"Authorization": ""}).status_code == 401
    assert client.get("/api/v1/teams", headers={"Authorization": "Bearer mal"}).status_code == 401


def test_teams_are_the_real_dataset_teams(client):
    teams = client.get("/api/v1/teams").json()
    assert [item["name"] for item in teams] == ["Equipo A", "Equipo B"]
    for item in teams:
        assert item["first_date"] <= item["default_date"] <= item["last_date"]


def test_dashboard_counts_add_up(client, team):
    body = client.get(f"/api/v1/teams/{team['team_id']}/dashboard").json()
    counts = body["counts"]
    assert body["date"] == team["default_date"]
    assert counts["squad"] == sum(
        counts[key] for key in ("normal", "attention", "priority", "no_data")
    )
    assert len(body["attention_players"]) == counts["attention"] + counts["priority"]
    assert len(body["trend"]) <= 28
    assert {item["metric"] for item in body["wellness"]} >= {"fatigue", "readiness"}


def test_squad_is_sorted_by_attention_and_uses_reading_pattern(client, team):
    body = client.get(f"/api/v1/teams/{team['team_id']}/squad").json()
    order = {"priority": 0, "attention": 1, "no_data": 2, "normal": 3}
    levels = [order[item["attention_level"]] for item in body["players"]]
    assert levels == sorted(levels)
    reading = body["players"][0]["fatigue"]
    assert set(reading) >= {"value", "usual", "usual_low", "usual_high", "delta", "trend", "status"}
    assert all(item["player_name"].startswith("Jugadora ") for item in body["players"])


def test_date_parameter_is_clamped_to_observed_period(client, team):
    body = client.get(f"/api/v1/teams/{team['team_id']}/squad?date=1999-01-01").json()
    assert body["date"] == team["first_date"]


def test_alerts_explain_what_since_when_and_usual_value(client, team):
    url = f"/api/v1/teams/{team['team_id']}/alerts?days=90"
    alerts = client.get(url).json()["alerts"]
    assert alerts, "la muestra debe tener alertas en 90 días"
    for alert in alerts:
        assert alert["level"] in ("attention", "priority")
        assert alert["title"] and alert["explanation"]
        assert len(alert["signals"]) == alert["n_signals"]
        for signal in alert["signals"]:
            assert signal["explanation"] and signal["since_date"] <= alert["date"]
    only_priority = client.get(url + "&level=priority").json()["alerts"]
    assert all(alert["level"] == "priority" for alert in only_priority)


def test_player_profile_series_timeline_and_injuries(client, player_id):
    profile = client.get(f"/api/v1/players/{player_id}").json()
    assert profile["player"]["player_id"] == player_id
    assert len(profile["wellness"]) == 7
    assert profile["load"]["load_7d"]["metric"] == "load_7d_sum"

    series = client.get(f"/api/v1/players/{player_id}/series?days=60").json()
    dates = [point["date"] for point in series["points"]]
    assert dates == sorted(dates) and len(dates) <= 60
    assert set(series["points"][0]["wellness"]["fatigue"]) == {"value", "usual", "low", "high"}

    timeline = client.get(f"/api/v1/players/{player_id}/timeline?days=120").json()
    assert all(event["kind"] and event["title"] for event in timeline["events"])
    event_dates = [event["date"] for event in timeline["events"]]
    assert event_dates == sorted(event_dates, reverse=True)

    injuries = client.get(f"/api/v1/players/{player_id}/injuries").json()
    assert "No son diagnósticos" in injuries["note"]


def test_unknown_team_and_player_return_404(client):
    assert client.get("/api/v1/teams/Z/dashboard").status_code == 404
    assert client.get("/api/v1/players/nadie").status_code == 404


def test_model_insights_never_exposes_scores_without_gate(client):
    body = client.get("/api/v1/model-insights").json()
    assert body["cautions"]
    if not body["available"]:
        assert body["shown_in_product"] is False


def test_meta_documents_source_rules_and_limits(client):
    body = client.get("/api/v1/meta").json()
    assert body["source"]["license"] == "CC BY 4.0"
    assert body["rules"]["version"]
    assert body["limitations"] and body["not_available"]
    assert len(body["data_dictionary"]) == 30
