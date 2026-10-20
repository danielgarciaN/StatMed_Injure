from uuid import uuid4

import pytest
from app.core.config import Settings
from app.main import create_app
from fastapi.testclient import TestClient
from pydantic import ValidationError


@pytest.fixture
def client():
    with TestClient(create_app(Settings(_env_file=None, data_source="mock"))) as client:
        yield client


def test_players_pagination_and_missing_player(client):
    players = client.get("/api/v1/players").json()
    assert len(players) == 25
    assert players[0]["external_id"] == "P001"
    assert client.get("/api/v1/players?limit=2&offset=2").json() == players[2:4]
    assert client.get(f"/api/v1/players/{uuid4()}").status_code == 404
    assert client.get("/api/v1/players/not-a-uuid").status_code == 422
    assert client.get("/api/v1/players?limit=501").status_code == 422


@pytest.mark.parametrize("resource", ["metrics", "wellness", "availability", "injuries", "alerts"])
def test_histories_and_filters(client, resource):
    player_id = client.get("/api/v1/players").json()[0]["id"]
    path = f"/api/v1/players/{player_id}/{resource}"
    response = client.get(path)
    assert response.status_code == 200
    assert all(row["player_id"] == player_id for row in response.json())
    assert client.get(path + "?date_from=2027-01-01").json() == []
    assert client.get(path + "?date_from=2026-02-01&date_to=2026-01-01").status_code == 422
    assert client.get(f"/api/v1/players/{uuid4()}/{resource}").status_code == 404


def test_overview_uses_observations_and_pending_alerts(client):
    response = client.get("/api/v1/team/overview?as_of=2026-10-14")
    assert response.status_code == 200
    data = response.json()
    assert data["sources"][0]["kind"] == "synthetic"
    assert len(data["players"]) == 25
    assert sum(p["active_alerts"] for p in data["players"]) == 3
    assert all(
        p["workload_change"] is None and p["review_priority"] is None for p in data["players"]
    )
    before = client.get("/api/v1/team/overview?as_of=2026-04-01").json()
    assert all(p["workload"] is None and p["availability"] is None for p in before["players"])
    alerts = client.get("/api/v1/alerts?status=pending&date_to=2026-10-14").json()
    assert len(alerts) == 3  # Includes timestamps after midnight on the end date.


def test_server_token_required_when_configured():
    token = "test-only-token-with-more-than-32-characters"
    with TestClient(create_app(Settings(_env_file=None, api_access_token=token))) as client:
        assert client.get("/health").status_code == 200
        assert client.get("/api/v1/players").status_code == 401
        assert (
            client.get("/api/v1/players", headers={"Authorization": "Bearer wrong"}).status_code
            == 401
        )
        assert (
            client.get("/api/v1/players", headers={"Authorization": f"Bearer {token}"}).status_code
            == 200
        )


def test_configuration_fails_closed():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, data_source="postgres", database_url=None)
    with pytest.raises(ValidationError):
        Settings(_env_file=None, app_env="production", data_source="mock")
