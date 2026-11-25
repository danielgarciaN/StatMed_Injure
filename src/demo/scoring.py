"""Predicciones de los perfiles de validación: fuera de muestra, mes a mes.

Mismo procedimiento que el histórico de los jugadores reales: para cada mes se entrena solo
con filas REALES anteriores (``train_rows_for_month``) y se puntúa ese mes. Los perfiles
sintéticos nunca entran en el entrenamiento. Los modelos mensuales se guardan en
``models/trained/monthly`` (fuera de Git) para no reentrenarlos en cada ejecución.
"""

import hashlib

import joblib
import pandas as pd

from src.models.inference import OUTPUT_COLUMNS, _score
from src.utils.config import ROOT

CACHE = ROOT / "models" / "trained" / "monthly"


def _labelled(model_type: str, target: str) -> pd.DataFrame:
    from src.models.gps_history_experiment import gps_rows
    from src.models.recovery_experiment import load, rows_for

    table = load()  # solo jugadores reales
    return gps_rows(table, target) if model_type == "readiness" else rows_for(table, target)


def _monthly_model(train: pd.DataFrame, metadata: dict, month: pd.Period):
    from src.models.candidates import fit_tuned

    columns = metadata["features"]
    digest = hashlib.sha256(train[[*columns, "target"]].to_numpy(dtype=float).tobytes())
    path = CACHE / f"{metadata['version']}-{month}-{digest.hexdigest()[:12]}.joblib"
    if path.exists():
        return joblib.load(path)
    model, _ = fit_tuned(metadata["model"], train, columns, metadata["horizon_days"])
    CACHE.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, path)
    return model


def score_validation(rows: pd.DataFrame, metadata: dict, model_type: str) -> pd.DataFrame:
    from src.models.gps_history_experiment import MIN_TRAIN_ROWS, train_rows_for_month

    labelled = _labelled(model_type, metadata["target"])
    parts = []
    for month, part in rows.groupby(rows["date"].dt.to_period("M")):
        train = train_rows_for_month(labelled, month)
        if len(train) < MIN_TRAIN_ROWS:
            continue
        model = _monthly_model(train, metadata, month)
        parts.append(
            _score(
                part.reset_index(drop=True),
                metadata,
                model_type,
                model=model,
                version=f"{metadata['version']}-wf-{month}",
            )
        )
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=OUTPUT_COLUMNS)
