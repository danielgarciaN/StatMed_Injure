"""Iteración 6: Predicciones funcional, disposición prevista, lesión congelada, real ≠ demo."""

import os

os.environ["DATA_SOURCE"] = "files"

from types import SimpleNamespace  # noqa: E402

import pytest  # noqa: E402
from app.core.config import Settings  # noqa: E402
from app.main import create_app  # noqa: E402
from app.repositories.files import FilesRepository  # noqa: E402
from app.services import vocabulary  # noqa: E402
from app.services.monitoring import ranking_key  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

TOKEN = "t" * 40
FORBIDDEN = (
    "reducir carga",
    "no debe entrenar",
    "alto riesgo de lesión",
    "riesgo de lesión alto",
    "se va a lesionar",
    "debe descansar",
)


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


def test_sample_has_no_synthetic_profiles(client):
    assert {t["synthetic_players"] for t in client.get("/api/v1/teams").json()} == {0}


def test_ranking_order_is_predictive_priority():
    rows = [
        SimpleNamespace(level="low", percentile=99, player_code="A01"),
        SimpleNamespace(level="elevated", percentile=91, player_code="A03"),
        SimpleNamespace(level="insufficient_data", percentile=None, player_code="A02"),
        SimpleNamespace(level="elevated", percentile=97, player_code="A04"),
        SimpleNamespace(level="moderate", percentile=80, player_code="A05"),
    ]
    assert [r.player_code for r in sorted(rows, key=ranking_key)] == [
        "A04",
        "A03",
        "A05",
        "A01",
        "A02",
    ]


def test_recovery_ranking_contract(client, team):
    ranking = client.get(f"/api/v1/teams/{team['team_id']}/predictions?model=recovery").json()
    assert ranking["model_type"] == "recovery" and ranking["horizon_label"] == "Mañana"
    if ranking["available"]:
        levels = [row["level"] for row in ranking["rows"]]
        order = {"elevated": 0, "moderate": 1, "low": 2, "insufficient_data": 3}
        assert levels == sorted(levels, key=order.get)
        assert sum(ranking["counts"].values()) == len(ranking["rows"])
        for row in ranking["rows"]:
            assert len(row["factors"]) <= 3


def test_injury_model_never_ranks_players(client, team):
    ranking = client.get(f"/api/v1/teams/{team['team_id']}/predictions?model=injury").json()
    assert ranking["available"] is False
    assert ranking["rows"] == []
    assert ranking["reason"] == vocabulary.INJURY_MODEL_STATEMENT
    assert "no validado" in ranking["status_label"]


def test_injury_prediction_is_never_shown_for_any_player(client, team):
    squad = client.get(f"/api/v1/teams/{team['team_id']}/squad").json()["players"]
    for player in squad[:5]:
        prediction = client.get(f"/api/v1/players/{player['player_id']}/prediction?type=injury")
        body = prediction.json()
        assert body["available"] is False and body["level"] is None and body["factors"] == []


def test_predictions_page_has_four_concepts_and_frozen_injury(client):
    overview = client.get("/api/v1/predictions").json()
    keys = [card["key"] for card in overview["cards"]]
    assert keys == ["monitoring", "recovery", "readiness", "injury"]
    injury = overview["cards"][-1]
    assert injury["reason"] == vocabulary.INJURY_MODEL_STATEMENT
    assert not injury["available_for_use"]


def test_history_markers_are_aligned_with_observed_outcomes(client, team):
    squad = client.get(f"/api/v1/teams/{team['team_id']}/squad").json()["players"]
    for player in squad[:4]:
        history = client.get(
            f"/api/v1/players/{player['player_id']}/prediction-history?type=recovery&days=120"
        ).json()
        expected = [p["date"] for p in history["points"] if p["observed_outcome"] is True]
        assert history["events"] == expected
        if history["explanation"]:
            assert "día siguiente" in history["explanation"]["what"]


def test_summaries_never_give_clinical_orders(client, team):
    squad = client.get(f"/api/v1/teams/{team['team_id']}/squad").json()["players"]
    for player in squad:
        summary = client.get(f"/api/v1/players/{player['player_id']}").json()["summary"]
        texts = [i["text"] for i in summary["what"] + summary["tomorrow_items"]]
        blob = " ".join(texts + summary["checks"] + [summary["why"] or ""]).lower()
        for phrase in FORBIDDEN:
            assert phrase not in blob


def test_readiness_has_its_own_no_output_reason(client, team):
    squad = client.get(f"/api/v1/teams/{team['team_id']}/squad").json()["players"]
    body = client.get(f"/api/v1/players/{squad[0]['player_id']}/prediction?type=readiness").json()
    assert body["model_type"] == "readiness"
    if not body["available"] and body["status"] == "approved":
        assert "GPS" in body["reason"]


def test_alert_actions_can_live_outside_the_read_only_files(pipeline_output):
    """En producción (sin disco) la gestión de alertas se guarda en otro repositorio."""

    class Store:
        def __init__(self):
            self.rows = []

        def alert_actions(self, alert_ids):
            return {
                aid: [r for r in self.rows if r["alert_id"] == aid]
                for aid in alert_ids
                if any(r["alert_id"] == aid for r in self.rows)
            }

        def add_alert_action(self, row):
            from datetime import UTC, datetime

            stored = {**row, "action_id": str(len(self.rows)), "created_at": datetime.now(UTC)}
            self.rows.append(stored)
            return stored

    store = Store()
    csv = pipeline_output["dir"] / "reference" / "alert_actions.csv"
    before = csv.read_bytes() if csv.exists() else None
    repository = FilesRepository(pipeline_output["dir"], actions=store)
    settings = Settings(data_source="files", api_access_token=TOKEN, _env_file=None)
    with TestClient(create_app(settings, repository)) as client:
        client.headers["Authorization"] = f"Bearer {TOKEN}"
        team = client.get("/api/v1/teams").json()[0]["team_id"]
        alert = client.get(f"/api/v1/teams/{team}/alerts?days=60").json()["alerts"][0]
        body = {"status": "in_follow_up", "author": "Fisio", "note": "Llamada"}
        response = client.post(f"/api/v1/alerts/{alert['alert_id']}/actions", json=body)
        assert response.status_code == 200 and response.json()["status"] == "in_follow_up"
    assert len(store.rows) == 1
    assert (csv.read_bytes() if csv.exists() else None) == before  # el disco no se toca


def test_app_keeps_working_if_the_alert_action_store_is_down(pipeline_output):
    class Down:
        def alert_actions(self, alert_ids):
            raise ConnectionError("Supabase pausado")

        def add_alert_action(self, row):
            raise ConnectionError("Supabase pausado")

    repository = FilesRepository(pipeline_output["dir"], actions=Down())
    settings = Settings(data_source="files", api_access_token=TOKEN, _env_file=None)
    with TestClient(create_app(settings, repository), raise_server_exceptions=False) as client:
        client.headers["Authorization"] = f"Bearer {TOKEN}"
        team = client.get("/api/v1/teams").json()[0]["team_id"]
        assert client.get(f"/api/v1/teams/{team}/dashboard").status_code == 200
        alerts = client.get(f"/api/v1/teams/{team}/alerts?days=60")
        assert alerts.status_code == 200
        alert_id = alerts.json()["alerts"][0]["alert_id"]
        body = {"status": "resolved", "author": "Fisio"}
        assert client.post(f"/api/v1/alerts/{alert_id}/actions", json=body).status_code >= 500
