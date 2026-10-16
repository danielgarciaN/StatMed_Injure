import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.core.config import Settings  # noqa: E402
from app.main import create_app  # noqa: E402

target = ROOT / ".artifacts/openapi.json"
target.parent.mkdir(exist_ok=True)
target.write_text(
    json.dumps(create_app(Settings(_env_file=None, data_source="mock")).openapi(), indent=2),
    encoding="utf-8",
)
print("OpenAPI exported to .artifacts/openapi.json")
