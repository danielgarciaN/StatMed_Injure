"""Genera frontend/src/mocks/fixtures.json: capturas de la API sobre la muestra versionada.

Solo para el modo demostración del frontend (NEXT_PUBLIC_USE_MOCKS=true).

    python scripts/make_frontend_fixtures.py
"""

import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))
os.environ["DATA_SOURCE"] = "files"

from app.core.config import Settings  # noqa: E402
from app.main import create_app  # noqa: E402
from app.repositories.files import FilesRepository  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from pipeline.run import run  # noqa: E402
from src.utils.config import SAMPLE_DIR  # noqa: E402


def main() -> None:
    fixtures: dict[str, object] = {}
    with tempfile.TemporaryDirectory() as folder:
        run(SAMPLE_DIR, Path(folder))
        repository = FilesRepository(
            Path(folder), ROOT / "models" / "results" / "injury_summary.json"
        )
        settings = Settings(data_source="files", api_access_token=None, _env_file=None)
        with TestClient(create_app(settings, repository)) as client:

            def capture(path: str, query: str = "") -> dict | list:
                body = client.get(f"/api/v1{path}{query}").json()
                fixtures[path] = body
                return body

            capture("/meta")
            capture("/model-insights")
            for team in capture("/teams"):
                team_id = team["team_id"]
                capture(f"/teams/{team_id}/dashboard")
                for alert in capture(f"/teams/{team_id}/alerts", "?days=30")["alerts"]:
                    capture(f"/alerts/{alert['alert_id']}")
                for player in capture(f"/teams/{team_id}/squad")["players"]:
                    player_id = player["player_id"]
                    capture(f"/players/{player_id}")
                    capture(f"/players/{player_id}/series", "?period=3m")
                    capture(f"/players/{player_id}/prediction")
                    capture(f"/players/{player_id}/timeline", "?days=45")
                    capture(f"/players/{player_id}/injuries")
    target = ROOT / "frontend" / "src" / "mocks" / "fixtures.json"
    target.write_text(json.dumps(fixtures, ensure_ascii=False), encoding="utf-8")
    print(f"{len(fixtures)} respuestas guardadas en {target} ({target.stat().st_size // 1024} kB)")


if __name__ == "__main__":
    main()
