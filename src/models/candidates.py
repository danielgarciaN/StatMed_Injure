"""Candidatos: baselines honestos y modelos. Todos devuelven una puntuación por fila.

Entre experimentos SOLO cambia el modelo: mismas filas, mismas variables, mismas
particiones y mismas métricas. La imputación y el escalado van dentro del Pipeline de
scikit-learn, así que se ajustan únicamente con los datos de entrenamiento de cada fold.
"""

from collections.abc import Callable

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier

from src.models.dataset import MODEL_FEATURES

RANDOM_STATE = 7

# --- Baselines -------------------------------------------------------------------
# Reciben (train, test) y devuelven una puntuación para cada fila de test.


def baseline_prevalence(train: pd.DataFrame, test: pd.DataFrame) -> np.ndarray:
    """Misma probabilidad para todas: la proporción de positivos vista en train."""
    return np.full(len(test), train["target"].mean())


def baseline_recent_injury(train: pd.DataFrame, test: pd.DataFrame) -> np.ndarray:
    """ "Quien tuvo una molestia hace poco, repite": más puntuación cuanto más reciente."""
    days = test["days_since_last_injury"].to_numpy(dtype=float)
    return np.where(np.isnan(days), 0.0, 1.0 / (1.0 + days))


def baseline_monitoring_rule(train: pd.DataFrame, test: pd.DataFrame) -> np.ndarray:
    """Regla de monitorización del producto: señales de bienestar/carga en 3 días."""
    return test["signals_3d"].to_numpy(dtype=float)


def baseline_load_heuristic(train: pd.DataFrame, test: pd.DataFrame) -> np.ndarray:
    """Heurística clásica de carga: ACWR (carga reciente / carga habitual)."""
    acwr = test["acwr"].to_numpy(dtype=float)
    return np.where(np.isnan(acwr), np.nanmedian(train["acwr"]), acwr)


BASELINES: dict[str, Callable[[pd.DataFrame, pd.DataFrame], np.ndarray]] = {
    "baseline_prevalencia": baseline_prevalence,
    "baseline_lesion_reciente": baseline_recent_injury,
    "baseline_regla_monitorizacion": baseline_monitoring_rule,
    "baseline_carga_acwr": baseline_load_heuristic,
}
# Solo el de prevalencia devuelve una probabilidad; el resto son puntuaciones de orden.
PROBABILISTIC = {"baseline_prevalencia"}

# --- Modelos ---------------------------------------------------------------------


def make_models() -> dict[str, Pipeline]:
    return {
        "regresion_logistica": make_pipeline(
            SimpleImputer(strategy="median", add_indicator=True),
            StandardScaler(),
            LogisticRegression(class_weight="balanced", C=0.1, max_iter=2000),
        ),
        "random_forest": make_pipeline(
            SimpleImputer(strategy="median", add_indicator=True),
            RandomForestClassifier(
                n_estimators=300,
                min_samples_leaf=25,
                class_weight="balanced_subsample",
                n_jobs=-1,
                random_state=RANDOM_STATE,
            ),
        ),
        # XGBoost: admite nulos de forma nativa (sin imputar) y da contribuciones SHAP
        # exactas por fila (TreeSHAP, ``pred_contribs``). Árboles poco profundos y
        # regularizados: hay muy pocos positivos.
        "xgboost": make_pipeline(
            XGBClassifier(
                n_estimators=250,
                max_depth=3,
                learning_rate=0.03,
                min_child_weight=5,
                subsample=0.8,
                colsample_bytree=0.8,
                reg_lambda=5.0,
                scale_pos_weight=20.0,
                eval_metric="aucpr",
                n_jobs=4,
                random_state=RANDOM_STATE,
                verbosity=0,
            ),
        ),
    }


MODEL_NAMES = list(make_models())
PROBABILISTIC |= set(MODEL_NAMES)


def fit_predict(
    name: str, train: pd.DataFrame, test: pd.DataFrame, features: list[str] | None = None
) -> np.ndarray:
    """Ajusta el candidato ``name`` con train y puntúa test."""
    if name in BASELINES:
        return BASELINES[name](train, test)
    columns = features or MODEL_FEATURES
    model = fit_model(name, train, columns)
    return model.predict_proba(test[columns].to_numpy(dtype=float))[:, 1]


def fit_model(name: str, train: pd.DataFrame, columns: list[str]) -> Pipeline:
    """Ajusta un modelo (no baseline) con las columnas dadas."""
    model = make_models()[name]
    model.fit(train[columns].to_numpy(dtype=float), train["target"].to_numpy())
    return model


# --- Ajuste de hiperparámetros DENTRO del entrenamiento --------------------------
# Rejilla pequeña y razonada. La validación interna es cronológica: el último 25 % de
# fechas del propio train (con purga del horizonte). El test exterior NUNCA se mira.
PARAM_GRID: dict[str, list[dict]] = {
    "regresion_logistica": [{"logisticregression__C": c} for c in (0.03, 0.1, 0.3)],
    "random_forest": [{"randomforestclassifier__min_samples_leaf": m} for m in (10, 25, 50)],
    "xgboost": [
        {"xgbclassifier__max_depth": d, "xgbclassifier__learning_rate": lr}
        for d, lr in ((2, 0.05), (3, 0.03), (4, 0.03))
    ],
}


def fit_tuned(
    name: str, train: pd.DataFrame, columns: list[str], horizon: int = 7
) -> tuple[Pipeline, dict]:
    """Elige hiperparámetros con validación interna cronológica y reajusta con todo train."""
    from sklearn.metrics import average_precision_score

    dates = train["date"]
    cut = dates.quantile(0.75)
    inner_train = train[dates <= cut - pd.Timedelta(days=horizon)]
    inner_valid = train[dates > cut]
    best, best_score = PARAM_GRID[name][0], -1.0
    if inner_train["target"].sum() > 0 and inner_valid["target"].sum() > 0:
        for params in PARAM_GRID[name]:
            model = make_models()[name].set_params(**params)
            model.fit(inner_train[columns].to_numpy(dtype=float), inner_train["target"].to_numpy())
            score = average_precision_score(
                inner_valid["target"],
                model.predict_proba(inner_valid[columns].to_numpy(dtype=float))[:, 1],
            )
            if score > best_score:
                best, best_score = params, score
    model = make_models()[name].set_params(**best)
    model.fit(train[columns].to_numpy(dtype=float), train["target"].to_numpy())
    return model, best
