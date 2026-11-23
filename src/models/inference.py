"""Inferencia: del modelo registrado a la tabla ``model_outputs`` que lee la API.

    Gold + features -> modelo registrado (models/metadata/current.json) -> model_outputs

Regla de producto: SOLO se escriben salidas si el modelo registrado está **aprobado**
(pasó la puerta de calidad en ``src/models/train.py``). Si no, la tabla se genera vacía
con su esquema y la aplicación muestra "Predicción del modelo: no disponible".

Cada salida:
- ``score``: puntuación del modelo (ordena; no es una probabilidad calibrada de lesión).
- ``percentile``: posición frente a las predicciones fuera de muestra del entrenamiento.
- ``level``: low / moderate / elevated con umbrales fijados en el registro (top 10 % =
  elevado, siguiente 15 % = moderado), los mismos con los que se evaluó.
- ``factors``: contribuciones reales del modelo a ESA fila (TreeSHAP de XGBoost o
  coeficiente × valor estandarizado en la regresión logística). Si el modelo no permite
  una explicación exacta (Random Forest), la lista va vacía: nunca se inventan.
"""

import json
from datetime import UTC, datetime
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from src.models.dataset import FEATURE_LABELS
from src.utils.config import ROOT

MODEL_SUMMARY = ROOT / "models" / "results" / "summary.json"
METADATA_DIR = ROOT / "models" / "metadata"
TOP_FACTORS = 4

OUTPUT_COLUMNS = [
    "player_id",
    "date",
    "model_version",
    "target",
    "horizon_days",
    "score",
    "percentile",
    "level",
    "factors",
    "created_at",
]


def current_metadata(metadata_dir: Path = METADATA_DIR) -> dict | None:
    pointer = metadata_dir / "current.json"
    if not pointer.exists():
        return None
    version = json.loads(pointer.read_text(encoding="utf-8"))["version"]
    path = metadata_dir / f"{version}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def model_status(metadata_dir: Path = METADATA_DIR) -> dict:
    """Estado del modelo para el producto (lo publica el pipeline y lo lee la API)."""
    metadata = current_metadata(metadata_dir)
    if metadata is None:
        return {"available": False, "reason": "no_experiment"}
    base = {
        "version": metadata["version"],
        "model": metadata["model"],
        "target": metadata["target"],
        "horizon_days": metadata["horizon_days"],
        "created_at": metadata["created_at"],
    }
    if not metadata["approved"]:
        return {"available": False, "reason": "quality_gate_not_passed", **base}
    if not _artifact_path(metadata).exists():
        return {"available": False, "reason": "artifact_missing", **base}
    return {"available": True, "reason": None, **base}


def _artifact_path(metadata: dict) -> Path:
    path = Path(metadata["artifact"])
    return path if path.is_absolute() else ROOT / path


def _factors(model, name: str, matrix: np.ndarray, columns: list[str]) -> list[list[dict]]:
    """Contribuciones por fila. Vacío si el modelo no tiene una explicación exacta."""
    if name == "xgboost":
        from xgboost import DMatrix

        booster = model.named_steps["xgbclassifier"].get_booster()
        contributions = booster.predict(DMatrix(matrix), pred_contribs=True)[:, :-1]
    elif name == "regresion_logistica":
        imputed = model.named_steps["simpleimputer"].transform(matrix)
        scaled = model.named_steps["standardscaler"].transform(imputed)
        coefficients = model.named_steps["logisticregression"].coef_[0]
        contributions = (scaled * coefficients)[:, : len(columns)]
    else:
        return [[] for _ in range(len(matrix))]
    out = []
    for row in contributions:
        order = np.argsort(-np.abs(row))[:TOP_FACTORS]
        out.append(
            [
                {
                    "feature": columns[i],
                    "label": FEATURE_LABELS.get(columns[i], columns[i]),
                    "contribution": round(float(row[i]), 4),
                }
                for i in order
                if abs(row[i]) > 1e-6
            ]
        )
    return out


def build_model_outputs(
    player_days: pd.DataFrame,
    features: pd.DataFrame,
    status: dict,
    metadata_dir: Path = METADATA_DIR,
) -> pd.DataFrame:
    """Puntúa cada jugador-día fuera de un episodio. Vacía si no hay modelo aprobado."""
    if not status.get("available"):
        return pd.DataFrame(columns=OUTPUT_COLUMNS)
    metadata = current_metadata(metadata_dir)
    assert metadata is not None
    model = joblib.load(_artifact_path(metadata))
    columns = metadata["features"]
    data = player_days.merge(
        features.drop(columns=["team_id"]), on=["player_id", "date"], validate="one_to_one"
    )
    # El modelo se evaluó fuera de episodios: dentro de uno no tiene sentido predecir.
    data = data[~data["in_injury_episode"].astype(bool)].reset_index(drop=True)
    matrix = data[columns].to_numpy(dtype=float)
    scores = model.predict_proba(matrix)[:, 1]
    reference = np.array(metadata["reference_scores_quantiles"])
    thresholds = metadata["level_thresholds"]
    outputs = data[["player_id", "date"]].copy()
    outputs["model_version"] = metadata["version"]
    outputs["target"] = metadata["target"]
    outputs["horizon_days"] = metadata["horizon_days"]
    outputs["score"] = scores
    outputs["percentile"] = np.searchsorted(reference, scores, side="right").clip(0, 100)
    outputs["level"] = np.where(
        scores > thresholds["elevated"],
        "elevated",
        np.where(scores > thresholds["moderate"], "moderate", "low"),
    )
    outputs["factors"] = [
        json.dumps(item, ensure_ascii=False)
        for item in _factors(model, metadata["model"], matrix, columns)
    ]
    outputs["created_at"] = datetime.now(UTC).isoformat(timespec="seconds")
    return outputs[OUTPUT_COLUMNS]
