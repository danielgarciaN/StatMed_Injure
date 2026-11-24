"""Utilidades comunes de evaluación (lesión y recuperación), sin lógica de un modelo concreto.

- ``out_of_fold``: predicciones fuera de muestra con validación temporal o por jugador.
- ``ranking_metrics``: Recall@K / Precision@K (el modelo como LISTA de prioridad).
- ``episode_metrics``: ¿cuántos episodios se anticiparon al menos una vez? ¿con cuánta
  antelación? (más interpretable que las métricas por jugador-día).
- ``alert_budget``: ¿qué pasa si el staff revisa 1-2 jugadores al día o el top 5/10 %?
"""

from collections.abc import Callable

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score

from src.evaluation.validation import leave_one_player_out, rolling_origin_splits

Scorer = Callable[[pd.DataFrame, pd.DataFrame], np.ndarray]
SCHEMES = ("rolling_origin", "leave_one_player_out")


def splits(rows: pd.DataFrame, scheme: str, horizon: int):
    if scheme == "rolling_origin":
        return rolling_origin_splits(rows, horizon)
    return leave_one_player_out(rows)


def out_of_fold(
    rows: pd.DataFrame, scheme: str, horizon: int, scorers: dict[str, Scorer]
) -> pd.DataFrame:
    parts = []
    for fold, train_index, test_index in splits(rows, scheme, horizon):
        train, test = rows.iloc[train_index], rows.iloc[test_index]
        if train["target"].sum() == 0 or len(test) == 0:
            continue
        part = test[["player_id", "team_id", "date", "target"]].copy()
        part["fold"] = fold
        for name, scorer in scorers.items():
            part[name] = scorer(train, test)
        parts.append(part)
    return pd.concat(parts, ignore_index=True)


def basic_metrics(y: np.ndarray, score: np.ndarray) -> dict:
    constant = np.all(score == score[0])
    return {
        "n": int(len(y)),
        "positives": int(y.sum()),
        "pr_auc": float(average_precision_score(y, score)),
        "roc_auc": 0.5 if constant else float(roc_auc_score(y, score)),
    }


def _flag_top(score: np.ndarray, share: float) -> np.ndarray:
    count = max(1, int(round(len(score) * share)))
    flagged = np.zeros(len(score), dtype=bool)
    flagged[np.argsort(-score, kind="stable")[:count]] = True
    return flagged


def ranking_metrics(y: np.ndarray, score: np.ndarray, shares=(0.05, 0.10)) -> dict:
    out = {}
    for share in shares:
        flagged = _flag_top(score, share)
        tp = int((flagged & (y == 1)).sum())
        label = f"{int(share * 100)}"
        out[f"precision_at_{label}"] = tp / flagged.sum()
        out[f"recall_at_{label}"] = tp / max(1, int(y.sum()))
        out[f"reviews_per_hit_at_{label}"] = float(flagged.sum() / tp) if tp else float("inf")
    return out


def episode_metrics(
    predictions: pd.DataFrame, flagged: np.ndarray, onsets: pd.DataFrame, horizon: int
) -> dict:
    """Detección por EPISODIO: un inicio se anticipa si algún día de su ventana previa
    (t en [inicio-h, inicio-1]) está marcado. Antelación = inicio - primer día marcado."""
    data = predictions.assign(_flag=flagged)
    detected, advances, evaluated = 0, [], 0
    for onset in onsets.itertuples():
        window = data[
            (data["player_id"] == onset.player_id)
            & (data["date"] < onset.start_date)
            & (data["date"] >= onset.start_date - pd.Timedelta(days=horizon))
        ]
        if window.empty:
            continue
        evaluated += 1
        hits = window[window["_flag"]]
        if len(hits):
            detected += 1
            advances.append(int((onset.start_date - hits["date"].min()).days))
    return {
        "episodes_evaluated": evaluated,
        "episodes_detected": detected,
        "episode_recall": detected / evaluated if evaluated else None,
        "median_days_of_advance": float(np.median(advances)) if advances else None,
    }


def daily_top_k(predictions: pd.DataFrame, name: str, k: int) -> np.ndarray:
    """Marca los k jugadores con mayor puntuación de cada equipo y día."""
    rank = predictions.groupby(["team_id", "date"])[name].rank(method="first", ascending=False)
    return (rank <= k).to_numpy()


def alert_budget(
    predictions: pd.DataFrame, name: str, onsets: pd.DataFrame | None, horizon: int
) -> list[dict]:
    """Tabla operativa: revisiones, aciertos, falsos avisos y revisiones por acierto."""
    score = predictions[name].to_numpy()
    y = predictions["target"].to_numpy()
    days = predictions[["team_id", "date"]].drop_duplicates().shape[0]
    budgets = {
        "1 jugador/día": daily_top_k(predictions, name, 1),
        "2 jugadores/día": daily_top_k(predictions, name, 2),
        "top 5 %": _flag_top(score, 0.05),
        "top 10 %": _flag_top(score, 0.10),
    }
    rows = []
    for label, flagged in budgets.items():
        tp = int((flagged & (y == 1)).sum())
        row = {
            "budget": label,
            "reviews": int(flagged.sum()),
            "reviews_per_team_day": round(float(flagged.sum() / days), 2),
            "positive_days_flagged": tp,
            "false_alerts": int((flagged & (y == 0)).sum()),
        }
        if onsets is not None:
            episodes = episode_metrics(predictions, flagged, onsets, horizon)
            row.update(episodes)
            row["reviews_per_episode"] = (
                round(flagged.sum() / episodes["episodes_detected"], 1)
                if episodes["episodes_detected"]
                else None
            )
        else:
            row["recall"] = round(tp / max(1, int(y.sum())), 3)
            row["reviews_per_hit"] = round(flagged.sum() / tp, 2) if tp else None
        rows.append(row)
    return rows


def per_fold_pr_auc(predictions: pd.DataFrame, names: list[str]) -> dict:
    return {
        fold: {name: float(average_precision_score(part["target"], part[name])) for name in names}
        for fold, part in predictions.groupby("fold")
        if part["target"].sum() > 0
    }


def folds_better(per_fold: dict, model: str, baseline: str) -> int:
    return sum(values[model] >= values[baseline] for values in per_fold.values())
