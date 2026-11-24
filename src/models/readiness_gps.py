"""Modelo de producto "Disposición prevista · mañana" (con GPS).

    python -m src.models.readiness_gps

Origen: la adenda prerregistrada (commit 4371b85) aprobó, con la puerta v2 SIN cambios,
el XGBoost de "disposición baja mañana" con variables GPS frente al mismo modelo sin GPS
(datos 2020–2021). Este módulo NO vuelve a decidir nada: solo convierte ese resultado en
un modelo utilizable en la app.

- Registro: modelo final entrenado con todas las filas con GPS, umbrales de nivel a
  partir de las predicciones fuera de muestra de los 3 cortes temporales de la adenda.
- Histórico: walk-forward mensual (entrena solo con el pasado), igual que recuperación.
- Ámbito: solo días con sesión GPS ese día (sin GPS no hay estimación).
- Nunca se presenta como lesión.
"""

import json
from datetime import UTC, datetime

import joblib
import numpy as np
import pandas as pd

from src.models.candidates import fit_tuned
from src.models.gps_history_experiment import (
    GPS_FOLDS_2021,
    GPS_LABELS,
    MIN_TRAIN_ROWS,
    WITH_GPS,
    evaluate_history,
    gps_rows,
    gps_splits,
    train_rows_for_month,
)
from src.models.inference import _score
from src.models.recovery_experiment import HORIZON, LABELS, METADATA, RESULTS, TRAINED, load
from src.models.recovery_targets import add_recovery_targets

TARGET = "low_readiness_next_day"
LABEL = "Disposición baja mañana"
BUDGET = 0.10
POINTER = "current_readiness.json"
WALK_FORWARD_FILE = "models/results/readiness_walk_forward_outputs.parquet"


def _gate() -> dict:
    summary = json.loads((RESULTS / "gps_history_summary.json").read_text(encoding="utf-8"))
    return summary["gps_recovery"][TARGET]["gate_gps_vs_sin_gps"]


def validation_scores(rows: pd.DataFrame) -> np.ndarray:
    """Predicciones fuera de muestra con los 3 cortes de la adenda (solo para umbrales)."""
    parts = []
    for _, train_index, test_index in gps_splits(rows, GPS_FOLDS_2021):
        train, test = rows.iloc[train_index], rows.iloc[test_index]
        model, _ = fit_tuned("xgboost", train, WITH_GPS, HORIZON)
        parts.append(model.predict_proba(test[WITH_GPS].to_numpy(dtype=float))[:, 1])
    return np.concatenate(parts)


def register(rows: pd.DataFrame, gate: dict) -> dict:
    stamp = datetime.now(UTC)
    version = f"readiness-gps-{TARGET}-xgboost-{stamp:%Y%m%d}"
    model, params = fit_tuned("xgboost", rows, WITH_GPS, HORIZON)
    TRAINED.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, TRAINED / f"{version}.joblib")
    oof = validation_scores(rows)
    metadata = {
        "version": version,
        "model_type": "readiness",
        "target": TARGET,
        "label": LABEL,
        "model": "xgboost",
        "status": gate["status"],
        "approved": gate["status"] == "approved",
        "gate": gate,
        "gate_reference": "Adenda GPS 2021 (commit 4371b85): XGBoost con GPS frente a sin GPS",
        "created_at": stamp.isoformat(timespec="seconds"),
        "horizon_days": HORIZON,
        "requires_gps": True,
        "features": WITH_GPS,
        "feature_labels": {c: {**LABELS, **GPS_LABELS}.get(c, c) for c in WITH_GPS},
        "hyperparameters": {k.split("__")[-1]: v for k, v in params.items()},
        "training_rows": int(len(rows)),
        "training_positives": int(rows["target"].sum()),
        "level_thresholds": {
            "elevated": float(np.quantile(oof, 1 - BUDGET)),
            "moderate": float(np.quantile(oof, 1 - 2.5 * BUDGET)),
        },
        "reference_scores_quantiles": [float(q) for q in np.quantile(oof, np.linspace(0, 1, 101))],
        "artifact": f"models/trained/{version}.joblib",
    }
    return metadata


def walk_forward(table: pd.DataFrame, labelled: pd.DataFrame, metadata: dict):
    scorable = table if f"{TARGET}__personal" in table else add_recovery_targets(table)
    scorable = scorable[
        scorable["wellness_reported"].astype(bool) & scorable["has_gps"].astype(bool)
    ].copy()
    outputs, log = [], []
    for month in pd.period_range(scorable["date"].min(), scorable["date"].max(), freq="M"):
        train = train_rows_for_month(labelled, month)
        rows = scorable[scorable["date"].dt.to_period("M") == month].reset_index(drop=True)
        if len(train) < MIN_TRAIN_ROWS or rows.empty:
            log.append({"month": str(month), "train_rows": int(len(train)), "scored": 0})
            continue
        model, params = fit_tuned("xgboost", train, WITH_GPS, HORIZON)
        version = f"{metadata['version']}-wf-{month}"
        outputs.append(_score(rows, metadata, "readiness", model=model, version=version))
        log.append({"month": str(month), "train_rows": int(len(train)), "scored": int(len(rows))})
        print("walk-forward", month, len(train), len(rows), flush=True)
    history = pd.concat(outputs, ignore_index=True)
    return history, log


def main() -> None:
    table = load()
    rows = gps_rows(table, TARGET)
    gate = _gate()
    metadata = register(rows, gate)
    history, log = walk_forward(table, rows, metadata)
    evaluation = evaluate_history(history, rows, TARGET)
    from src.utils.config import ROOT

    history.to_parquet(ROOT / WALK_FORWARD_FILE, index=False)
    first = next(m["month"] for m in log if m["scored"])
    metadata["walk_forward_outputs"] = WALK_FORWARD_FILE
    metadata["walk_forward"] = {
        "rule": "Reentrenamiento mensual con filas GPS de fecha <= inicio del mes - 2 días",
        "min_train_rows": MIN_TRAIN_ROWS,
        "first_month": first,
        "pr_auc": round(evaluation["metrics"]["walk_forward"]["pr_auc"], 4),
        "baseline_pr_auc": round(evaluation["metrics"]["baseline_persistencia"]["pr_auc"], 4),
        "months_better": evaluation["months_better"],
        "months": len(evaluation["monthly"]),
        "thresholds_note": "Umbrales de nivel de la validación temporal de la adenda.",
    }
    (METADATA / f"{metadata['version']}.json").write_text(
        json.dumps(metadata, indent=2, ensure_ascii=False, default=float), encoding="utf-8"
    )
    (METADATA / POINTER).write_text(
        json.dumps(
            {"target": TARGET, "version": metadata["version"], "status": metadata["status"]},
            indent=2,
        ),
        encoding="utf-8",
    )
    summary = {
        "created_at": metadata["created_at"],
        "version": metadata["version"],
        "status": metadata["status"],
        "dataset": {
            "rows": int(len(rows)),
            "positives": int(rows["target"].sum()),
            "players": int(rows["player_id"].nunique()),
        },
        "walk_forward": {"months": log, "evaluation": evaluation},
    }
    (RESULTS / "readiness_gps_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False, default=float), encoding="utf-8"
    )
    print(metadata["version"], metadata["status"], metadata["walk_forward"])


if __name__ == "__main__":
    main()
