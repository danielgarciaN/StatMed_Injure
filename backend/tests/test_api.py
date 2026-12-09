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
    # Copy en masculino; sin ficha del club, el nombre es el código anonimizado.
    assert all(item["player_name"].startswith("Jugador ") for item in body["players"])
    # SoccerMon no tiene foto ni posición: se devuelven vacías, nunca inventadas.
    assert all(item["photo_url"] is None and item["position"] is None for item in body["players"])
    for item in body["players"]:
        if item["questionnaire"]:
            assert 0 <= item["questionnaire"]["completed"] <= item["questionnaire"]["expected"] <= 7


def test_date_parameter_is_clamped_to_observed_period(client, team):
    body = client.get(f"/api/v1/teams/{team['team_id']}/squad?date=1999-01-01").json()
    assert body["date"] == team["first_date"]


def test_alerts_explain_what_since_when_and_usual_value(client, team):
    url = f"/api/v1/teams/{team['team_id']}/alerts?days=90"
    alerts = client.get(url).json()["alerts"]
    assert alerts, "la muestra debe tener alertas en 90 días"
    for alert in alerts:
        assert alert["level"] in ("attention", "priority")
        assert alert["title"] and alert["categories"]
        assert alert["title"] == " + ".join(alert["category_labels"])
        assert alert["status"] == "pending"  # sin revisión guardada, toda alerta está pendiente
        assert len(alert["signals"]) == alert["n_signals"]
        for signal in alert["signals"]:
            assert signal["explanation"] and signal["since_date"] <= alert["date"]
            assert signal["category"] in alert["categories"]
        metrics = [s["metric"] for s in alert["signals"] if s["category"] == "wellness"]
        assert len(metrics) == len(set(metrics)), "una métrica no genera dos señales"
    only_priority = client.get(url + "&level=priority").json()["alerts"]
    assert all(alert["level"] == "priority" for alert in only_priority)


def test_alert_detail_matches_list(client, team):
    alerts = client.get(f"/api/v1/teams/{team['team_id']}/alerts?days=90").json()["alerts"]
    first = alerts[0]
    detail = client.get(f"/api/v1/alerts/{first['alert_id']}").json()
    assert detail == first
    assert client.get("/api/v1/alerts/X99-20200101").status_code == 404


def test_prediction_is_not_invented(client, player_id):
    for kind in ("recovery", "readiness"):
        body = client.get(f"/api/v1/players/{player_id}/prediction?type={kind}").json()
        if not body["available"]:
            assert body["factors"] == [] and body["level"] is None and body["reason"]


def test_series_periods(client, player_id):
    for period, size in (("7d", 7), ("28d", 28)):
        url = f"/api/v1/players/{player_id}/series?period={period}"
        assert len(client.get(url).json()["points"]) <= size
    season = client.get(f"/api/v1/players/{player_id}/series?period=season").json()
    assert season["date_from"].endswith("-01-01")


def test_player_profile_series_timeline_and_injuries(client, player_id):
    profile = client.get(f"/api/v1/players/{player_id}").json()
    assert profile["player"]["player_id"] == player_id
    assert len(profile["wellness"]) == 7
    assert profile["load"]["load_7d"]["metric"] == "load_7d_sum"
    assert profile["monitoring_profile"]["source"] == "default"
    assert profile["monitoring_profile"]["priority_metrics"]
    assert profile["player"]["age"] is None and profile["player"]["photo_url"] is None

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


def test_injury_model_is_withdrawn_from_the_api(client, team, player_id):
    """Iteración final (decisión B): el modelo de lesión no existe en la aplicación."""
    assert client.get("/api/v1/model-insights").status_code == 404
    assert client.get(f"/api/v1/players/{player_id}/prediction?type=injury").status_code == 422
    ranking = client.get(f"/api/v1/teams/{team['team_id']}/predictions?model=injury")
    assert ranking.status_code == 422
    dashboard = client.get(f"/api/v1/teams/{team['team_id']}/dashboard").json()
    assert "model" not in dashboard


def test_meta_documents_source_rules_and_limits(client):
    body = client.get("/api/v1/meta").json()
    assert body["source"]["license"] == "CC BY 4.0"
    assert body["rules"]["version"]
    assert body["limitations"] and body["not_available"]
    from src.transformation.gold import PLAYER_DAYS_DICTIONARY

    assert len(body["data_dictionary"]) == len(PLAYER_DAYS_DICTIONARY)


def test_three_layers_are_separate(client, player_id):
    """Recuperación y disposición: tipos y estados independientes."""
    readiness = client.get(f"/api/v1/players/{player_id}/prediction?type=readiness").json()
    recovery = client.get(f"/api/v1/players/{player_id}/prediction?type=recovery").json()
    assert readiness["model_type"] == "readiness" and recovery["model_type"] == "recovery"
    assert readiness["title"] != recovery["title"]
    for body in (readiness, recovery):
        assert body["status"] in ("approved", "experimental", "rejected", "none")
        if body["status"] != "approved":
            # Sin modelo aprobado nunca hay nivel, percentil ni factores.
            assert body["available"] is False and body["level"] is None and body["factors"] == []
        if body["available"]:
            assert body["level"] in ("low", "moderate", "elevated", "insufficient_data")
            assert body["data_coverage"] in ("high", "medium", "low")


def test_prediction_history_only_real_outputs(client, player_id):
    for kind in ("recovery", "readiness"):
        body = client.get(f"/api/v1/players/{player_id}/prediction-history?type={kind}").json()
        if body["status"] != "approved":
            assert body["points"] == []


def test_backtest_shows_the_week_before_an_onset(client, team):
    squad = client.get(f"/api/v1/teams/{team['team_id']}/squad?date=2021-12-31").json()
    for player in squad["players"]:
        episodes = client.get(f"/api/v1/players/{player['player_id']}/injuries").json()["episodes"]
        if episodes:
            episode = episodes[0]
            url = f"/api/v1/players/{player['player_id']}/injuries/{episode['episode_id']}/backtest"
            body = client.get(url).json()
            assert len(body["days"]) == 7
            assert all(day["date"] < body["onset_date"] for day in body["days"])
            assert client.get(url.replace(episode["episode_id"], "nada")).status_code == 404
            return


def test_history_note_is_honest_when_model_loses():
    from app.services.monitoring import MonitoringService

    worse = {"history": {"first_month": "2020-09", "pr_auc": 0.25, "baseline_pr_auc": 0.3}}
    better = {"history": {"first_month": "2020-09", "pr_auc": 0.4, "baseline_pr_auc": 0.3}}
    assert "NO ordena mejor" in MonitoringService._history_note(worse)
    assert "ordena mejor" in MonitoringService._history_note(better)
    assert MonitoringService._history_note({}) is None
