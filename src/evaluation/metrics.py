"""Métricas ligadas al problema: clases muy desbalanceadas y coste de revisar.

No se usa accuracy (con un 1 % de positivos, decir siempre "no" acierta el 99 %).
- PR-AUC (average precision): métrica principal. Su valor de referencia es la prevalencia.
- ROC-AUC: capacidad de ordenar.
- Brier: calidad de la probabilidad (calibración + discriminación).
- precision/recall en el top q %: "si el staff revisa el q % de jugadora-días con mayor
  puntuación, ¿cuántos inicios captura y cuánta revisión es en vano?".
"""

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score

TOP_SHARE = 0.10  # el staff revisa el 10 % de jugadora-días con mayor puntuación
# Matriz de costes razonada: no detectar un inicio (FN) cuesta 10 veces más que una
# revisión innecesaria (FP), que son unos minutos de conversación con la jugadora.
COST_FALSE_NEGATIVE = 10.0
COST_FALSE_POSITIVE = 1.0


def top_share_metrics(y_true: np.ndarray, score: np.ndarray, share: float = TOP_SHARE) -> dict:
    flagged_count = max(1, int(round(len(score) * share)))
    order = np.argsort(-score, kind="stable")
    flagged = np.zeros(len(score), dtype=bool)
    flagged[order[:flagged_count]] = True
    true_positive = int((flagged & (y_true == 1)).sum())
    positives = int((y_true == 1).sum())
    precision = true_positive / flagged_count
    recall = true_positive / positives if positives else float("nan")
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    false_negative = positives - true_positive
    false_positive = flagged_count - true_positive
    return {
        "precision_top": precision,
        "recall_top": recall,
        "f1_top": f1,
        "lift_top": precision / y_true.mean() if y_true.mean() else float("nan"),
        "cost_per_1000": 1000
        * (COST_FALSE_NEGATIVE * false_negative + COST_FALSE_POSITIVE * false_positive)
        / len(score),
    }


def evaluate(y_true: np.ndarray, score: np.ndarray, probabilistic: bool = True) -> dict:
    """Métricas de un vector de puntuaciones. ``probabilistic`` = el score es probabilidad."""
    constant = np.all(score == score[0])
    result = {
        "n": int(len(y_true)),
        "positives": int(y_true.sum()),
        "prevalence": float(y_true.mean()),
        "pr_auc": float(average_precision_score(y_true, score)),
        "roc_auc": 0.5 if constant else float(roc_auc_score(y_true, score)),
        "brier": float(brier_score_loss(y_true, score)) if probabilistic else None,
    }
    result.update(top_share_metrics(y_true, score))
    return result


def bootstrap_by_player(
    predictions: pd.DataFrame,
    models: list[str],
    reference: str,
    n_boot: int = 1000,
    seed: int = 7,
) -> dict:
    """IC del 95 % de PR-AUC remuestreando JUGADORAS (no filas).

    Las filas de una misma jugadora no son independientes; remuestrear filas daría
    intervalos falsamente estrechos. También devuelve el IC de la diferencia de cada
    modelo respecto a ``reference`` (el mejor baseline).
    """
    rng = np.random.default_rng(seed)
    groups = {player: frame for player, frame in predictions.groupby("player_id")}
    players = list(groups)
    samples: dict[str, list[float]] = {model: [] for model in models}
    for _ in range(n_boot):
        chosen = rng.choice(len(players), size=len(players), replace=True)
        sample = pd.concat([groups[players[index]] for index in chosen], ignore_index=True)
        y_true = sample["target"].to_numpy()
        if y_true.sum() == 0:
            continue
        for model in models:
            samples[model].append(average_precision_score(y_true, sample[model].to_numpy()))
    result = {}
    reference_values = np.array(samples[reference])
    for model in models:
        values = np.array(samples[model])
        difference = values - reference_values
        result[model] = {
            "pr_auc_ci95": [float(np.percentile(values, 2.5)), float(np.percentile(values, 97.5))],
            "diff_vs_reference_ci95": [
                float(np.percentile(difference, 2.5)),
                float(np.percentile(difference, 97.5)),
            ],
            "share_boot_better_than_reference": float((difference > 0).mean()),
        }
    return result
