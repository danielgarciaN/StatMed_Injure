"""Inferencia: del modelo aprobado a la tabla ``model_outputs`` que lee la API.

Flujo completo del ML:

    Gold -> features -> partición cronológica -> entrenamiento -> evaluación
    -> explicabilidad -> artefacto -> INFERENCIA -> model_outputs -> API -> frontend

Regla de producto: solo se escriben salidas si un modelo ha pasado la puerta de calidad
(``shown_in_product`` en models/results/summary.json) y existe su artefacto. Hoy ninguno
la pasa, así que la tabla se genera VACÍA con su esquema, y la aplicación muestra
"Análisis predictivo: no disponible todavía". Nunca se rellenan puntuaciones ficticias.

Los factores de cada salida deben venir de una explicación real del modelo (p. ej. SHAP
o coeficientes de la regresión logística aplicados a esa fila), nunca escritos a mano.
"""

import json
from pathlib import Path

import pandas as pd

from src.utils.config import ROOT

MODEL_SUMMARY = ROOT / "models" / "results" / "summary.json"
MODEL_ARTIFACT_DIR = ROOT / "models" / "artifacts"

OUTPUT_COLUMNS = [
    "player_id",
    "date",
    "model_version",
    "target",
    "horizon_days",
    "score",  # puntuación de ordenación (no es una probabilidad de lesión)
    "level",  # "elevated" / "usual" según el umbral de revisión del modelo
    "factors",  # JSON: [{feature, label, contribution}] de la explicación real
]


def model_status(summary_path: Path = MODEL_SUMMARY) -> dict:
    """Estado del modelo para el producto (lo publica el pipeline y lo lee la API)."""
    if not summary_path.exists():
        return {"available": False, "reason": "no_experiment"}
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    if not summary.get("shown_in_product"):
        return {
            "available": False,
            "reason": "quality_gate_not_passed",
            "target": summary.get("target"),
            "horizon_days": summary.get("horizon_days"),
            "selected": summary.get("selected"),
            "created_at": summary.get("created_at"),
        }
    artifact = MODEL_ARTIFACT_DIR / f"{summary['selected']}.joblib"
    if not artifact.exists():
        return {"available": False, "reason": "artifact_missing"}
    return {"available": True, "reason": None, "selected": summary["selected"]}


def build_model_outputs(features: pd.DataFrame, status: dict) -> pd.DataFrame:
    """Salidas del modelo por jugador y día. Vacías mientras no haya modelo aprobado."""
    if not status.get("available"):
        return pd.DataFrame(columns=OUTPUT_COLUMNS)
    raise NotImplementedError(
        "Cargar el artefacto aprobado, puntuar `features` y explicar cada fila "
        "(ver docs/models/ml_pipeline.md)."
    )
