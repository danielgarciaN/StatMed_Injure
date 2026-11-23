"""Exporta el contrato OpenAPI de la API a frontend/openapi.json.

A partir de él se generan los tipos TypeScript del frontend:
    python scripts/export_openapi.py && cd frontend && npm run types:api
"""

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
os.environ["DATA_SOURCE"] = "files"  # no hace falta base de datos para describir la API

from app.main import create_app  # noqa: E402

target = ROOT / "frontend" / "openapi.json"
target.write_text(
    json.dumps(create_app().openapi(), indent=2, ensure_ascii=False), encoding="utf-8"
)
print(f"OpenAPI exportado a {target}")
