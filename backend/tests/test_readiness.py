import socket

import pytest
from app.core.config import Settings
from app.main import create_app
from fastapi.testclient import TestClient
from psycopg.errors import InsufficientPrivilege, UndefinedTable
from pydantic import ValidationError

TOKEN = "test-only-readiness-token-with-32-characters"
HEADERS = {"Authorization": f"Bearer {TOKEN}"}


def test_readiness_requires_token_and_accepts_empty_dataset(monkeypatch):
    app = create_app(Settings(_env_file=None, data_source="mock", api_access_token=TOKEN))
    with TestClient(app) as client:
        monkeypatch.setattr(app.state.repository, "rows", lambda *args, **kwargs: [])
        assert client.get("/health").status_code == 200
        assert client.get("/api/v1/status").status_code == 401
        response = client.get("/api/v1/status", headers=HEADERS)
        assert response.status_code == 200
        assert response.json() == {"status": "ok", "data_source": "mock"}


@pytest.mark.parametrize("error", [InsufficientPrivilege, UndefinedTable])
def test_readiness_hides_database_details(monkeypatch, error):
    app = create_app(Settings(_env_file=None, data_source="mock", api_access_token=TOKEN))

    def unavailable(*args, **kwargs):
        raise error("private schema or connection details")

    with TestClient(app) as client:
        monkeypatch.setattr(app.state.repository, "rows", unavailable)
        response = client.get("/api/v1/status", headers=HEADERS)
        assert response.status_code == 503
        assert response.json() == {"detail": "Data source unavailable"}


def test_real_pool_connection_failure_preserves_liveness():
    # Reserve a local port without listening: no real database or credentials involved.
    with socket.socket() as reserved:
        reserved.bind(("127.0.0.1", 0))
        port = reserved.getsockname()[1]
        app = create_app(
            Settings(
                _env_file=None,
                data_source="postgres",
                database_url=f"postgresql://test:test@127.0.0.1:{port}/unavailable",
                api_access_token=TOKEN,
                db_pool_timeout=0.1,
                db_pool_max_size=1,
            )
        )
        with TestClient(app) as client:
            assert client.get("/health").status_code == 200
            for path in ("/api/v1/status", "/api/v1/players"):
                response = client.get(path, headers=HEADERS)
                assert response.status_code == 503
                assert response.json() == {"detail": "Data source unavailable"}


@pytest.mark.parametrize("environment", ["preview", "production"])
def test_vercel_cannot_accidentally_start_with_local_mock(environment):
    with pytest.raises(ValidationError, match="Mock data is development-only"):
        Settings(_env_file=None, data_source="mock", vercel_env=environment)


@pytest.mark.parametrize("values", [{"db_pool_max_size": 0}, {"db_pool_timeout": 8}])
def test_invalid_pool_limits_are_rejected(values):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, **values)
