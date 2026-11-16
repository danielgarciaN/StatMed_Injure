"""Experimento de ML: baselines + modelos, evaluados fuera de muestra.

    python -m src.models.train

Entrada: Gold + features + señales (data/). Salida: ``models/results/summary.json``
(métricas, intervalos, sensibilidad, explicabilidad, decisión) y figuras en
``docs/models/img/``. No se guarda ningún binario de modelo: el entrenamiento tarda
segundos y se reproduce con este comando.

El resultado NO se escribe nunca de vuelta en Silver/Gold.
"""

import json
from datetime import UTC, datetime

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.inspection import permutation_importance
from sklearn.metrics import precision_recall_curve

from src.evaluation.metrics import TOP_SHARE, bootstrap_by_player, evaluate
from src.evaluation.validation import leave_one_player_out, rolling_origin_splits
from src.models.candidates import (
    BASELINES,
    MODEL_NAMES,
    PROBABILISTIC,
    fit_predict,
    make_models,
)
from src.models.dataset import (
    FEATURE_LABELS,
    HISTORY_FEATURES,
    HORIZONS,
    MODEL_FEATURES,
    PRIMARY_HORIZON,
    build_model_table,
    lag_wellness,
    modelling_rows,
)
from src.utils.config import DATA_DIR, ROOT

RESULTS_DIR = ROOT / "models" / "results"
FIGURES_DIR = ROOT / "docs" / "models" / "img"
CANDIDATES = [*BASELINES, *MODEL_NAMES]
SCHEMES = {
    "rolling_origin": "Temporal (origen móvil, 3 semestres)",
    "leave_one_player_out": "Por jugadora (leave-one-player-out)",
}

# Selección "casera" del profesor: puntuar 1-4 cada criterio y ponderar.
SELECTION_WEIGHTS = {
    "rendimiento": 0.40,
    "explicabilidad": 0.30,
    "coste_prediccion": 0.15,
    "coste_reentrenamiento": 0.15,
}
# Puntuaciones fijas y razonadas de los criterios que no dependen de las métricas.
FIXED_SCORES = {
    "baseline_prevalencia": {
        "explicabilidad": 4,
        "coste_prediccion": 4,
        "coste_reentrenamiento": 4,
    },
    "baseline_lesion_reciente": {
        "explicabilidad": 4,
        "coste_prediccion": 4,
        "coste_reentrenamiento": 4,
    },
    "baseline_regla_monitorizacion": {
        "explicabilidad": 4,
        "coste_prediccion": 4,
        "coste_reentrenamiento": 4,
    },
    "baseline_carga_acwr": {"explicabilidad": 4, "coste_prediccion": 4, "coste_reentrenamiento": 4},
    "regresion_logistica": {"explicabilidad": 3, "coste_prediccion": 4, "coste_reentrenamiento": 3},
    "random_forest": {"explicabilidad": 2, "coste_prediccion": 2, "coste_reentrenamiento": 2},
    "gradient_boosting": {"explicabilidad": 2, "coste_prediccion": 3, "coste_reentrenamiento": 2},
}


def load_table() -> pd.DataFrame:
    days = pd.read_parquet(DATA_DIR / "gold" / "player_days.parquet")
    episodes = pd.read_parquet(DATA_DIR / "gold" / "injury_episodes.parquet")
    features = pd.read_parquet(DATA_DIR / "monitoring" / "player_features.parquet")
    signals = pd.read_parquet(DATA_DIR / "monitoring" / "signals.parquet")
    return build_model_table(days, features, episodes, signals)


def splits(rows: pd.DataFrame, scheme: str, horizon: int):
    if scheme == "rolling_origin":
        return rolling_origin_splits(rows, horizon)
    return leave_one_player_out(rows)


def out_of_fold(
    rows: pd.DataFrame,
    scheme: str,
    horizon: int,
    candidates: list[str],
    features: list[str] | None = None,
) -> pd.DataFrame:
    """Predicciones fuera de muestra de cada candidato (una columna por candidato)."""
    parts = []
    for fold, train_index, test_index in splits(rows, scheme, horizon):
        train, test = rows.iloc[train_index], rows.iloc[test_index]
        if train["target"].sum() == 0 or len(test) == 0:
            continue
        part = test[["player_id", "team_id", "date", "target"]].copy()
        part["fold"] = fold
        for name in candidates:
            part[name] = fit_predict(name, train, test, features)
        parts.append(part)
    return pd.concat(parts, ignore_index=True)


def score_predictions(predictions: pd.DataFrame, candidates: list[str]) -> dict:
    y_true = predictions["target"].to_numpy()
    return {
        name: evaluate(y_true, predictions[name].to_numpy(), name in PROBABILISTIC)
        for name in candidates
    }


def episode_detection(predictions: pd.DataFrame, name: str, horizon: int) -> dict:
    """Detección por episodio: ¿hubo algún día marcado (top 10 %) antes del inicio?"""
    threshold = predictions[name].quantile(1 - TOP_SHARE)
    flagged = predictions[name] > threshold
    positives = predictions[predictions["target"] == 1].copy()
    positives["flagged"] = flagged[positives.index]
    # Los días positivos consecutivos de una jugadora pertenecen al mismo inicio.
    gap = positives.groupby("player_id")["date"].diff().dt.days
    positives["onset_group"] = (gap.isna() | (gap > horizon)).cumsum()
    detected = positives.groupby("onset_group")["flagged"].any()
    false_alarms = predictions[flagged & (predictions["target"] == 0)]
    return {
        "onsets_evaluated": int(len(detected)),
        "onsets_with_previous_flag": int(detected.sum()),
        "false_alarm_days": int(len(false_alarms)),
        "false_alarm_share_top3_players": float(
            false_alarms["player_id"].value_counts(normalize=True).head(3).sum()
        )
        if len(false_alarms)
        else 0.0,
    }


def explain(rows: pd.DataFrame, horizon: int) -> dict:
    """Explicabilidad: coeficientes de la regresión logística e importancia por permutación."""
    logistic = make_models()["regresion_logistica"]
    logistic.fit(rows[MODEL_FEATURES].to_numpy(dtype=float), rows["target"].to_numpy())
    imputer = logistic.named_steps["simpleimputer"]
    labels = [FEATURE_LABELS[name] for name in MODEL_FEATURES]
    missing = [int(index) for index in imputer.indicator_.features_]
    names = list(MODEL_FEATURES) + [f"{MODEL_FEATURES[index]}_missing" for index in missing]
    labels += [f"{labels[index]}: sin dato" for index in missing]
    coefficients = logistic.named_steps["logisticregression"].coef_[0]
    order = np.argsort(-np.abs(coefficients))
    logistic_factors = [
        {
            "feature": names[index],
            "label": labels[index],
            "coefficient": round(float(coefficients[index]), 3),
            "direction": "sube la prioridad" if coefficients[index] > 0 else "baja la prioridad",
        }
        for index in order[:12]
    ]
    # Importancia por permutación en el último periodo de test (datos no vistos).
    folds = list(rolling_origin_splits(rows, horizon))
    _, train_index, test_index = folds[-1]
    train, test = rows.iloc[train_index], rows.iloc[test_index]
    forest = make_models()["random_forest"]
    forest.fit(train[MODEL_FEATURES].to_numpy(dtype=float), train["target"].to_numpy())
    importance = permutation_importance(
        forest,
        test[MODEL_FEATURES].to_numpy(dtype=float),
        test["target"].to_numpy(),
        scoring="average_precision",
        n_repeats=10,
        random_state=7,
    )
    order = np.argsort(-importance.importances_mean)
    permutation = [
        {
            "feature": MODEL_FEATURES[index],
            "label": FEATURE_LABELS[MODEL_FEATURES[index]],
            "pr_auc_drop": round(float(importance.importances_mean[index]), 4),
        }
        for index in order[:10]
    ]
    return {"logistic_coefficients": logistic_factors, "permutation_random_forest": permutation}


def selection_matrix(results: dict) -> dict:
    """Puntúa 1-4 cada candidato. Rendimiento = cuartil de su PR-AUC media entre esquemas."""
    mean_pr_auc = {
        name: float(np.mean([results[scheme]["metrics"][name]["pr_auc"] for scheme in SCHEMES]))
        for name in CANDIDATES
    }
    ranked = sorted(CANDIDATES, key=lambda name: mean_pr_auc[name])
    matrix = {}
    for name in CANDIDATES:
        performance = 1 + int(4 * ranked.index(name) / len(ranked))
        scores = {"rendimiento": performance, **FIXED_SCORES[name]}
        total = sum(SELECTION_WEIGHTS[key] * value for key, value in scores.items())
        matrix[name] = {
            **scores,
            "pr_auc_media": round(mean_pr_auc[name], 4),
            "total": round(total, 2),
        }
    return matrix


def quality_gate(results: dict) -> dict:
    """Puerta de calidad: el modelo solo sale al producto si supera al mejor baseline.

    Criterio: en los DOS esquemas de validación, el IC del 95 % (bootstrap por jugadora)
    de la diferencia de PR-AUC frente al mejor baseline debe quedar por encima de 0.
    """
    verdicts = {}
    for scheme in SCHEMES:
        block = results[scheme]
        reference = block["best_baseline"]
        for name in MODEL_NAMES:
            low = block["bootstrap"][name]["diff_vs_reference_ci95"][0]
            verdicts.setdefault(name, {})[scheme] = {
                "pr_auc": block["metrics"][name]["pr_auc"],
                "best_baseline": reference,
                "best_baseline_pr_auc": block["metrics"][reference]["pr_auc"],
                "diff_ci95_low": low,
                "beats_baseline": bool(low > 0),
            }
    passed = [
        name
        for name, schemes in verdicts.items()
        if all(item["beats_baseline"] for item in schemes.values())
    ]
    return {"verdicts": verdicts, "models_passing": passed, "shown_in_product": bool(passed)}


def plot_pr_curves(predictions: pd.DataFrame, title: str, filename: str) -> None:
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    figure, axis = plt.subplots(figsize=(7.5, 5))
    y_true = predictions["target"].to_numpy()
    palette = {
        "baseline_lesion_reciente": "#6b7280",
        "baseline_regla_monitorizacion": "#9ca3af",
        "baseline_carga_acwr": "#d1d5db",
        "regresion_logistica": "#017CBF",
        "random_forest": "#0b3c5d",
        "gradient_boosting": "#d97706",
    }
    for name, color in palette.items():
        precision, recall, _ = precision_recall_curve(y_true, predictions[name].to_numpy())
        style = "--" if name.startswith("baseline") else "-"
        axis.plot(
            recall, precision, style, color=color, label=name.replace("_", " "), linewidth=1.8
        )
    axis.axhline(y_true.mean(), color="#111827", linewidth=0.8, linestyle=":")
    axis.text(0.99, y_true.mean(), " prevalencia", va="bottom", ha="right", fontsize=8)
    axis.set_xlabel("Recall (inicios capturados)")
    axis.set_ylabel("Precisión (avisos que aciertan)")
    axis.set_title(title, loc="left", fontsize=11)
    axis.set_ylim(0, min(1, max(0.25, axis.get_ylim()[1])))
    axis.legend(frameon=False, fontsize=8)
    axis.spines[["top", "right"]].set_visible(False)
    figure.tight_layout()
    figure.savefig(FIGURES_DIR / filename, dpi=150)
    plt.close(figure)


def run_horizon(table: pd.DataFrame, horizon: int, with_bootstrap: bool) -> tuple[dict, dict]:
    rows = modelling_rows(table, horizon)
    results: dict = {}
    predictions_by_scheme = {}
    for scheme in SCHEMES:
        predictions = out_of_fold(rows, scheme, horizon, CANDIDATES)
        metrics = score_predictions(predictions, CANDIDATES)
        best_baseline = max(BASELINES, key=lambda name: metrics[name]["pr_auc"])
        block = {"metrics": metrics, "best_baseline": best_baseline}
        if scheme == "rolling_origin":
            block["per_fold"] = {
                fold: {
                    name: {key: values[key] for key in ("n", "positives", "pr_auc", "roc_auc")}
                    for name, values in score_predictions(part, CANDIDATES).items()
                }
                for fold, part in predictions.groupby("fold")
                if part["target"].sum() > 0
            }
        if with_bootstrap:
            block["bootstrap"] = bootstrap_by_player(predictions, CANDIDATES, best_baseline)
        results[scheme] = block
        predictions_by_scheme[scheme] = predictions
    dataset = {
        "rows": int(len(rows)),
        "positives": int(rows["target"].sum()),
        "prevalence": float(rows["target"].mean()),
        "players": int(rows["player_id"].nunique()),
        "players_with_positives": int(rows.loc[rows["target"] == 1, "player_id"].nunique()),
        "positives_by_team": rows.loc[rows["target"] == 1, "team_id"].value_counts().to_dict(),
        "date_range": [str(rows["date"].min().date()), str(rows["date"].max().date())],
    }
    return {"dataset": dataset, **results}, predictions_by_scheme


def sensitivity(table: pd.DataFrame, horizon: int) -> dict:
    """¿Cambian las conclusiones si...? Mismas particiones y métricas."""
    without_history = [name for name in MODEL_FEATURES if name not in HISTORY_FEATURES]
    variants = {
        "bienestar_con_1_dia_de_retraso": (lag_wellness(table), None),
        "sin_historial_de_molestias": (table, without_history),
        "solo_historial_de_molestias": (table, HISTORY_FEATURES),
    }
    output = {}
    for label, (variant_table, features) in variants.items():
        rows = modelling_rows(variant_table, horizon)
        output[label] = {}
        for scheme in SCHEMES:
            predictions = out_of_fold(rows, scheme, horizon, MODEL_NAMES, features)
            output[label][scheme] = {
                name: round(values["pr_auc"], 4)
                for name, values in score_predictions(predictions, MODEL_NAMES).items()
            }
    return output


def main() -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    table = load_table()

    primary, predictions = run_horizon(table, PRIMARY_HORIZON, with_bootstrap=True)
    secondary = {}
    for horizon in HORIZONS:
        if horizon == PRIMARY_HORIZON:
            continue
        block, _ = run_horizon(table, horizon, with_bootstrap=False)
        secondary[f"k{horizon}"] = {
            "dataset": block["dataset"],
            **{
                scheme: {
                    name: {key: values[key] for key in ("pr_auc", "roc_auc", "recall_top")}
                    for name, values in block[scheme]["metrics"].items()
                }
                for scheme in SCHEMES
            },
        }

    gate = quality_gate(primary)
    matrix = selection_matrix(primary)
    selected = max(matrix, key=lambda name: (matrix[name]["total"], -CANDIDATES.index(name)))
    rows = modelling_rows(table, PRIMARY_HORIZON)
    errors = {
        scheme: {
            name: episode_detection(predictions[scheme], name, PRIMARY_HORIZON)
            for name in ("baseline_lesion_reciente", "baseline_regla_monitorizacion", *MODEL_NAMES)
        }
        for scheme in SCHEMES
    }

    for scheme, label in SCHEMES.items():
        plot_pr_curves(
            predictions[scheme],
            f"Curvas precisión-recall · k = {PRIMARY_HORIZON} días · {label}",
            f"pr_curves_{scheme}.png",
        )
        predictions[scheme].to_parquet(RESULTS_DIR / f"predictions_{scheme}.parquet", index=False)

    summary = {
        "created_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "target": f"injury_onset_next_{PRIMARY_HORIZON}",
        "horizon_days": PRIMARY_HORIZON,
        "features": [{"name": name, "label": FEATURE_LABELS[name]} for name in MODEL_FEATURES],
        "candidates": CANDIDATES,
        "schemes": SCHEMES,
        "top_share": TOP_SHARE,
        "primary": primary,
        "other_horizons": secondary,
        "sensitivity": sensitivity(table, PRIMARY_HORIZON),
        "error_analysis": errors,
        "explainability": explain(rows, PRIMARY_HORIZON),
        "selection_weights": SELECTION_WEIGHTS,
        "selection_matrix": matrix,
        "selected": selected,
        "quality_gate": gate,
        "shown_in_product": gate["shown_in_product"],
    }
    (RESULTS_DIR / "summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    print(f"Target injury_onset_next_{PRIMARY_HORIZON}: {primary['dataset']}")
    for scheme, label in SCHEMES.items():
        print(f"\n{label}  (mejor baseline: {primary[scheme]['best_baseline']})")
        for name in CANDIDATES:
            values = primary[scheme]["metrics"][name]
            interval = primary[scheme]["bootstrap"][name]
            print(
                f"  {name:32s} PR-AUC {values['pr_auc']:.4f} "
                f"[{interval['pr_auc_ci95'][0]:.4f}, {interval['pr_auc_ci95'][1]:.4f}]  "
                f"ROC {values['roc_auc']:.3f}  recall@10% {values['recall_top']:.2f}  "
                f"dif. vs baseline IC95 [{interval['diff_vs_reference_ci95'][0]:+.4f}, "
                f"{interval['diff_vs_reference_ci95'][1]:+.4f}]"
            )
    print(f"\nSeleccionado por la matriz: {selected}")
    print(f"Puerta de calidad -> se muestra en producto: {gate['shown_in_product']}")


if __name__ == "__main__":
    main()
