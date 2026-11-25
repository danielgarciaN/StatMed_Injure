"""Inferencia: de los modelos registrados a la tabla ``model_outputs`` que lee la API.

Dos tipos de modelo, separados (y separados de la monitorización estadística):

    injury     riesgo de que empiece un episodio de molestias en 7 días
    recovery   estado previsto mañana (p. ej. dolor muscular por debajo de lo habitual)

Punteros del registro: ``models/metadata/current.json`` (lesión) y
``models/metadata/current_recovery.json`` (recuperación). Cada versión tiene un estado
de la puerta de calidad v2: approved / experimental / rejected.

Regla de producto: SOLO los modelos **approved** escriben salidas. Experimental y
rejected no generan filas (la app enseña su estado, nunca puntuaciones).

Cada salida: score (ordena; no es una probabilidad calibrada), percentil frente a las
predicciones de validación, nivel (low / moderate / elevated, o ``insufficient_data`` si
la cobertura de datos es baja), cobertura de datos (high / medium / low) y factores
reales de esa fila (TreeSHAP de XGBoost o coeficiente × valor en la regresión logística;
vacío si el modelo no permite una explicación exacta).
"""

import json
from datetime import UTC, datetime
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from src.demo import is_demo_player
from src.models.dataset import FEATURE_LABELS
from src.utils.config import ROOT

METADATA_DIR = ROOT / "models" / "metadata"
POINTERS = {
    "injury": "current.json",
    "recovery": "current_recovery.json",
    "readiness": "current_readiness.json",
}
TOP_FACTORS = 4

OUTPUT_COLUMNS = [
    "player_id",
    "date",
    "model_type",
    "model_name",
    "model_version",
    "target",
    "horizon_days",
    "score",
    "percentile",
    "level",
    "data_coverage",
    "factors",
    "observed_outcome",
    "created_at",
]


def current_metadata(metadata_dir: Path = METADATA_DIR, model_type: str = "injury") -> dict | None:
    pointer = metadata_dir / POINTERS[model_type]
    if not pointer.exists():
        return None
    version = json.loads(pointer.read_text(encoding="utf-8"))["version"]
    path = metadata_dir / f"{version}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def _status_of(metadata: dict) -> str:
    if "status" in metadata:
        return metadata["status"]
    return "approved" if metadata.get("approved") else "rejected"


def model_status(metadata_dir: Path = METADATA_DIR, model_type: str = "injury") -> dict:
    """Estado del modelo para el producto (lo publica el pipeline y lo lee la API)."""
    metadata = current_metadata(metadata_dir, model_type)
    if metadata is None:
        return {"available": False, "status": "none", "reason": "no_experiment"}
    status = _status_of(metadata)
    base = {
        "model_type": model_type,
        "status": status,
        "version": metadata["version"],
        "model": metadata["model"],
        "target": metadata["target"],
        "label": metadata.get("label"),
        "horizon_days": metadata["horizon_days"],
        "created_at": metadata["created_at"],
        # Cómo se generó el histórico (walk-forward) y cuánto acertó; None si no existe.
        # Solo si el fichero existe: sin él, la inferencia usa el modelo final y la nota
        # de "histórico honesto" sería falsa.
        "history": metadata.get("walk_forward")
        if _walk_forward_history(metadata) is not None
        else None,
    }
    if status != "approved":
        return {"available": False, "reason": f"gate_{status}", **base}
    if not _artifact_path(metadata).exists():
        return {"available": False, "reason": "artifact_missing", **base}
    return {"available": True, "reason": None, **base}


def model_statuses(metadata_dir: Path = METADATA_DIR) -> dict:
    return {kind: model_status(metadata_dir, kind) for kind in POINTERS}


def _artifact_path(metadata: dict) -> Path:
    path = Path(metadata["artifact"])
    return path if path.is_absolute() else ROOT / path


def data_coverage(data: pd.DataFrame, columns: list[str]) -> np.ndarray:
    """high / medium / low según cuestionarios de 7 días y variables del modelo presentes."""
    completed = data.get("questionnaire_completed_7d", pd.Series(0, index=data.index)).fillna(0)
    missing = data[columns].isna().mean(axis=1)
    high = (completed >= 5) & (missing <= 0.2)
    low = (completed <= 2) | (missing > 0.5)
    return np.where(high, "high", np.where(low, "low", "medium"))


def _factors(model, name, matrix, columns, labels) -> list[list[dict]]:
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
    for row, values in zip(contributions, matrix, strict=True):
        order = np.argsort(-np.abs(row))[:TOP_FACTORS]
        out.append(
            [
                {
                    "feature": columns[i],
                    "label": labels.get(columns[i], columns[i]),
                    "contribution": round(float(row[i]), 4),
                    # Valor real de la variable en esa fila (para enseñar "RPE hoy 8").
                    "value": None if np.isnan(values[i]) else round(float(values[i]), 3),
                }
                for i in order
                if abs(row[i]) > 1e-6
            ]
        )
    return out


def _score(
    data: pd.DataFrame,
    metadata: dict,
    model_type: str,
    model=None,
    version: str | None = None,
) -> pd.DataFrame:
    """Puntúa filas. ``model``/``version`` permiten usar un modelo mensual del walk-forward
    (mismas variables y umbrales que el modelo registrado)."""
    model = model if model is not None else joblib.load(_artifact_path(metadata))
    columns = metadata["features"]
    matrix = data[columns].to_numpy(dtype=float)
    scores = model.predict_proba(matrix)[:, 1]
    reference = np.array(metadata["reference_scores_quantiles"])
    thresholds = metadata["level_thresholds"]
    coverage = data_coverage(data, columns)
    level = np.where(
        scores > thresholds["elevated"],
        "elevated",
        np.where(scores > thresholds["moderate"], "moderate", "low"),
    )
    labels = {**FEATURE_LABELS, **metadata.get("feature_labels", {})}
    outputs = data[["player_id", "date"]].copy()
    outputs["model_type"] = model_type
    outputs["model_name"] = metadata["model"]
    outputs["model_version"] = version or metadata["version"]
    outputs["target"] = metadata["target"]
    outputs["horizon_days"] = metadata["horizon_days"]
    outputs["score"] = scores
    outputs["percentile"] = np.searchsorted(reference, scores, side="right").clip(0, 100)
    # Sin datos suficientes no se publica un nivel que parezca fiable.
    outputs["level"] = np.where(coverage == "low", "insufficient_data", level)
    outputs["data_coverage"] = coverage
    outputs["factors"] = [
        json.dumps(item, ensure_ascii=False)
        for item in _factors(model, metadata["model"], matrix, columns, labels)
    ]
    # Resultado REAL al que se refiere la predicción de t (recuperación: estado de t+1).
    # Nulo si aún no se conoce o no hubo cuestionario al día siguiente.
    outcome = f"{metadata['target']}__personal"
    outputs["observed_outcome"] = (
        data[outcome].map({1.0: True, 0.0: False}) if outcome in data else None
    )
    outputs["created_at"] = datetime.now(UTC).isoformat(timespec="seconds")
    return outputs[OUTPUT_COLUMNS]


def build_model_outputs(
    player_days: pd.DataFrame,
    features: pd.DataFrame,
    statuses: dict,
    metadata_dir: Path = METADATA_DIR,
) -> pd.DataFrame:
    """Puntúa jugador-días con los modelos APROBADOS. Vacía si no hay ninguno."""
    parts = []
    data = player_days.merge(
        features.drop(columns=["team_id"]), on=["player_id", "date"], validate="one_to_one"
    )
    if statuses.get("injury", {}).get("available"):
        metadata = current_metadata(metadata_dir, "injury")
        # Fuera de episodios: dentro de uno no tiene sentido predecir su inicio.
        injury_rows = data[~data["in_injury_episode"].astype(bool)].reset_index(drop=True)
        parts.append(_score(injury_rows, metadata, "injury"))
    if statuses.get("recovery", {}).get("available"):
        from src.models.recovery_targets import add_recovery_targets

        metadata = current_metadata(metadata_dir, "recovery")
        recovery_rows = add_recovery_targets(data)
        recovery_rows["team_match_day"] = recovery_rows["team_match_day"].astype(float)
        recovery_rows = recovery_rows[recovery_rows["wellness_reported"].astype(bool)]
        history = _walk_forward_history(metadata)
        if history is None:
            parts.append(_score(recovery_rows.reset_index(drop=True), metadata, "recovery"))
        else:
            parts.append(_merge_history(recovery_rows, metadata, history))
    if statuses.get("readiness", {}).get("available"):
        from src.models.recovery_targets import add_recovery_targets

        metadata = current_metadata(metadata_dir, "readiness")
        rows = add_recovery_targets(data)
        rows["team_match_day"] = rows["team_match_day"].astype(float)
        # Solo días con cuestionario y con sesión GPS: sin GPS este modelo no estima.
        rows = rows[rows["wellness_reported"].astype(bool) & rows["has_gps"].astype(bool)]
        history = _walk_forward_history(metadata)
        if history is None:
            parts.append(_score(rows.reset_index(drop=True), metadata, "readiness"))
        else:
            parts.append(_merge_history(rows, metadata, history, "readiness"))
    if not parts:
        return pd.DataFrame(columns=OUTPUT_COLUMNS)
    return pd.concat(parts, ignore_index=True)


def _walk_forward_history(metadata: dict) -> pd.DataFrame | None:
    """Salidas walk-forward (cada día puntuado por un modelo que NO lo había visto)."""
    path = metadata.get("walk_forward_outputs")
    if not path:
        return None
    path = Path(path) if Path(path).is_absolute() else ROOT / path
    if not path.exists():
        return None
    history = pd.read_parquet(path)
    history["date"] = pd.to_datetime(history["date"])
    return history


def _merge_history(
    rows: pd.DataFrame, metadata: dict, history: pd.DataFrame, model_type: str = "recovery"
) -> pd.DataFrame:
    """Días cubiertos por el walk-forward → su salida. Días posteriores al último mes del
    walk-forward → modelo registrado (es "hoy"). Meses de arranque → sin salida.

    Perfiles de validación: se puntúan con modelos mensuales entrenados SOLO con datos
    reales anteriores, igual que el resto del histórico (``src.demo.scoring``)."""
    keys = rows[["player_id", "date"]].drop_duplicates()
    covered = history.merge(keys, on=["player_id", "date"], how="inner")
    for column in OUTPUT_COLUMNS:  # históricos generados antes de añadir columnas
        if column not in covered:
            covered[column] = None
    validation = rows["player_id"].map(is_demo_player).astype(bool)
    later = rows[(rows["date"] > history["date"].max()) & ~validation]
    parts = [covered[OUTPUT_COLUMNS]]
    if not later.empty:
        parts.append(_score(later.reset_index(drop=True), metadata, model_type))
    if validation.any():
        from src.demo.scoring import score_validation

        parts.append(score_validation(rows[validation], metadata, model_type))
    return pd.concat(parts, ignore_index=True)
