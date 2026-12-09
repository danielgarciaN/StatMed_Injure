"""Experimento de ML (Entrega 03): baselines + modelos, evaluados fuera de muestra.

    python -m src.models.train            (~30-40 min; LOPO y bootstrap son lo costoso)

Pregunta: con el histórico de monitorización hasta el día t, ¿podemos ORDENAR a los
jugadores según la probabilidad de que empiece un episodio de molestias en (t, t+k]?

Entrada: Gold + features (+ señales para un baseline). Salidas:
- ``models/results/summary.json``  métricas, intervalos, errores, selección y decisión
- ``models/results/predictions_*.parquet``  predicciones fuera de muestra
- ``models/trained/<versión>.joblib`` + ``models/metadata/<versión>.json``  registro
- ``docs/models/img/*.png``  figuras

Nada se escribe de vuelta en Silver/Gold. ``model_outputs`` lo escribe la inferencia
(``src/models/inference.py``) y SOLO si el modelo registrado está aprobado.
"""

import json
from datetime import UTC, datetime

import joblib
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from sklearn.metrics import precision_recall_curve  # noqa: E402
from xgboost import DMatrix  # noqa: E402

from src.demo import real_only
from src.evaluation.metrics import TOP_SHARE, bootstrap_by_player, evaluate  # noqa: E402
from src.evaluation.validation import (  # noqa: E402
    leave_one_player_out,
    rolling_origin_splits,
)
from src.models.candidates import (  # noqa: E402
    BASELINES,
    MODEL_NAMES,
    PROBABILISTIC,
    fit_model,
    fit_predict,
)
from src.models.dataset import (  # noqa: E402
    FEATURE_LABELS,
    GPS_FEATURES,
    HISTORY_FEATURES,
    HORIZONS,
    MODEL_FEATURES,
    PRIMARY_HORIZON,
    build_model_table,
    lag_wellness,
    modelling_rows,
)
from src.utils.config import DATA_DIR, ROOT  # noqa: E402

RESULTS_DIR = ROOT / "models" / "results"
TRAINED_DIR = ROOT / "models" / "trained"
METADATA_DIR = ROOT / "models" / "metadata"
FIGURES_DIR = ROOT / "docs" / "models" / "img"
CANDIDATES = [*BASELINES, *MODEL_NAMES]
SCHEMES = {
    "rolling_origin": "Temporal (origen móvil, 3 semestres) · principal",
    "leave_one_player_out": "Por jugador (leave-one-player-out) · generalización",
}
TRAIN_ONLY_UNTIL = "2020-12-31"  # análisis de features solo con el primer periodo de train
MODEL_VERSION_PREFIX = "injury7d"

# Selección multicriterio (1-4 por criterio). Rendimiento y generalización salen de las
# métricas; estabilidad de la variación entre folds; coste operativo de la matriz de
# costes; explicabilidad es un juicio fijo y razonado.
SELECTION_WEIGHTS = {
    "rendimiento": 0.30,
    "generalizacion": 0.15,
    "estabilidad": 0.10,
    "coste_operativo": 0.15,
    "explicabilidad": 0.30,
}
EXPLAINABILITY = {
    "baseline_prevalencia": 4,
    "baseline_lesion_reciente": 4,
    "baseline_regla_monitorizacion": 4,
    "baseline_carga_acwr": 4,
    "regresion_logistica": 3,
    "random_forest": 2,
    "xgboost": 2,
}


def load_table() -> pd.DataFrame:
    days = real_only(pd.read_parquet(DATA_DIR / "gold" / "player_days.parquet"))
    episodes = real_only(pd.read_parquet(DATA_DIR / "gold" / "injury_episodes.parquet"))
    features = real_only(pd.read_parquet(DATA_DIR / "monitoring" / "player_features.parquet"))
    signals = real_only(pd.read_parquet(DATA_DIR / "monitoring" / "signals.parquet"))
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


# --------------------------------------------------------------------- features
def feature_analysis(table: pd.DataFrame) -> dict:
    """Missingness y redundancia de las variables, SOLO con el periodo de entrenamiento
    inicial (nunca con test): así el análisis no puede influir con datos futuros."""
    rows = modelling_rows(table, PRIMARY_HORIZON)
    early = rows[rows["date"] <= pd.Timestamp(TRAIN_ONLY_UNTIL)]
    columns = [*MODEL_FEATURES, *[c for c in GPS_FEATURES if c in early]]
    missing = {name: round(float(early[name].isna().mean()), 3) for name in columns}
    corr = early[columns].corr(method="spearman").abs()
    pairs = [
        {"a": a, "b": b, "spearman": round(float(corr.loc[a, b]), 3)}
        for i, a in enumerate(columns)
        for b in columns[i + 1 :]
        if corr.loc[a, b] >= 0.85
    ]
    return {
        "period": f"hasta {TRAIN_ONLY_UNTIL}",
        "rows": int(len(early)),
        "missing_share": missing,
        "redundant_pairs": sorted(pairs, key=lambda item: -item["spearman"]),
    }


# --------------------------------------------------------------------- errores
def confusion_at_top(predictions: pd.DataFrame, name: str) -> dict:
    """Matriz de confusión revisando el TOP_SHARE de jugador-días con mayor puntuación."""
    flagged_count = max(1, int(round(len(predictions) * TOP_SHARE)))
    order = np.argsort(-predictions[name].to_numpy(), kind="stable")
    flagged = np.zeros(len(predictions), dtype=bool)
    flagged[order[:flagged_count]] = True
    y = predictions["target"].to_numpy() == 1
    tp, fp = int((flagged & y).sum()), int((flagged & ~y).sum())
    fn, tn = int((~flagged & y).sum()), int((~flagged & ~y).sum())
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(2 * precision * recall / (precision + recall), 4) if tp else 0.0,
    }


def episode_detection(predictions: pd.DataFrame, name: str, horizon: int) -> dict:
    """Detección por episodio: ¿hubo algún día marcado (top 10 %) antes del inicio?"""
    threshold = predictions[name].quantile(1 - TOP_SHARE)
    flagged = predictions[name] > threshold
    positives = predictions[predictions["target"] == 1].copy()
    positives["flagged"] = flagged[positives.index]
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


def error_breakdown(predictions: pd.DataFrame, rows: pd.DataFrame, name: str) -> dict:
    """¿Dónde falla el modelo? Por jugador, por datos que faltan, por histórico y gravedad."""
    threshold = predictions[name].quantile(1 - TOP_SHARE)
    data = predictions.merge(
        rows[["player_id", "date", "wellness_missing_7d", "days_observed", "past_injury_count"]],
        on=["player_id", "date"],
        how="left",
    )
    data["flagged"] = data[name] > threshold

    def rates(frame: pd.DataFrame) -> dict:
        positives = frame[frame["target"] == 1]
        negatives = frame[frame["target"] == 0]
        return {
            "rows": int(len(frame)),
            "positives": int(len(positives)),
            "recall": round(float(positives["flagged"].mean()), 3) if len(positives) else None,
            "false_alarm_rate": round(float(negatives["flagged"].mean()), 3)
            if len(negatives)
            else None,
        }

    missing_band = pd.cut(
        data["wellness_missing_7d"].fillna(1.0),
        [-0.01, 0.0, 0.43, 1.0],
        labels=["cuestionario completo", "faltan 1-3 días", "faltan 4-7 días"],
    )
    history_band = pd.cut(
        data["days_observed"], [0, 90, 180, 10_000], labels=["< 3 meses", "3-6 meses", "> 6 meses"]
    )
    prior_band = np.where(
        data["past_injury_count"] > 0, "con molestias previas", "sin molestias previas"
    )
    per_player = (
        data.groupby("player_id")
        .apply(lambda frame: pd.Series(rates(frame)), include_groups=False)
        .query("positives > 0")
        .sort_values("recall")
    )
    return {
        "by_questionnaire_missingness": {
            str(band): rates(frame) for band, frame in data.groupby(missing_band, observed=True)
        },
        "by_history_length": {
            str(band): rates(frame) for band, frame in data.groupby(history_band, observed=True)
        },
        "by_prior_injury": {band: rates(frame) for band, frame in data.groupby(prior_band)},
        "players_with_positives": per_player.reset_index().to_dict("records"),
    }


def severity_recall(
    predictions: pd.DataFrame, table: pd.DataFrame, name: str, horizon: int
) -> dict:
    """Recall por gravedad del episodio que empieza (leve / importante). SoccerMon no
    distingue lesión aguda de sobrecarga: la severidad reportada es lo más cercano."""
    episodes = real_only(pd.read_parquet(DATA_DIR / "gold" / "injury_episodes.parquet"))
    threshold = predictions[name].quantile(1 - TOP_SHARE)
    out = {}
    for severity, group in episodes[episodes["onset_observed"]].groupby("max_severity"):
        hits, total = 0, 0
        for episode in group.itertuples():
            window = predictions[
                (predictions["player_id"] == episode.player_id)
                & (predictions["date"] < episode.start_date)
                & (predictions["date"] >= episode.start_date - pd.Timedelta(days=horizon))
            ]
            if window.empty:
                continue
            total += 1
            hits += int((window[name] > threshold).any())
        out[severity] = {"onsets": total, "detected": hits}
    return out


# --------------------------------------------------------------------- explicabilidad
def logistic_coefficients(model, columns: list[str]) -> list[dict]:
    imputer = model.named_steps["simpleimputer"]
    labels = [FEATURE_LABELS[name] for name in columns]
    missing = [int(index) for index in imputer.indicator_.features_]
    names = list(columns) + [f"{columns[index]}_missing" for index in missing]
    labels += [f"{labels[index]}: sin dato" for index in missing]
    coefficients = model.named_steps["logisticregression"].coef_[0]
    order = np.argsort(-np.abs(coefficients))
    return [
        {
            "feature": names[index],
            "label": labels[index],
            "coefficient": round(float(coefficients[index]), 3),
            "direction": "sube la prioridad" if coefficients[index] > 0 else "baja la prioridad",
        }
        for index in order[:12]
    ]


def xgboost_shap(model, rows: pd.DataFrame, columns: list[str]) -> list[dict]:
    """Importancia global = media del |SHAP| (TreeSHAP exacto de XGBoost)."""
    booster = model.named_steps["xgbclassifier"].get_booster()
    contributions = booster.predict(
        DMatrix(rows[columns].to_numpy(dtype=float)), pred_contribs=True
    )[:, :-1]
    mean_abs = np.abs(contributions).mean(axis=0)
    signed = contributions.mean(axis=0)
    order = np.argsort(-mean_abs)
    return [
        {
            "feature": columns[index],
            "label": FEATURE_LABELS[columns[index]],
            "mean_abs_shap": round(float(mean_abs[index]), 4),
            "mean_shap": round(float(signed[index]), 4),
        }
        for index in order[:12]
    ]


# --------------------------------------------------------------------- selección
def _rank_score(values: dict[str, float], higher_is_better: bool = True) -> dict[str, int]:
    ordered = sorted(values, key=lambda name: values[name], reverse=not higher_is_better)
    return {name: 1 + int(4 * ordered.index(name) / len(ordered)) for name in values}


def selection_matrix(results: dict) -> dict:
    temporal, lopo = results["rolling_origin"], results["leave_one_player_out"]
    performance = {name: temporal["metrics"][name]["pr_auc"] for name in CANDIDATES}
    generalization = {name: lopo["metrics"][name]["pr_auc"] for name in CANDIDATES}
    fold_std = {
        name: float(np.std([fold[name]["pr_auc"] for fold in temporal["per_fold"].values()]))
        for name in CANDIDATES
    }
    cost = {name: temporal["metrics"][name]["cost_per_1000"] for name in CANDIDATES}
    scores = {
        "rendimiento": _rank_score(performance),
        "generalizacion": _rank_score(generalization),
        "estabilidad": _rank_score(fold_std, higher_is_better=False),
        "coste_operativo": _rank_score(cost, higher_is_better=False),
        "explicabilidad": EXPLAINABILITY,
    }
    matrix = {}
    for name in CANDIDATES:
        row = {criterion: int(scores[criterion][name]) for criterion in SELECTION_WEIGHTS}
        row["total"] = round(sum(SELECTION_WEIGHTS[c] * row[c] for c in SELECTION_WEIGHTS), 2)
        row["pr_auc_temporal"] = round(performance[name], 4)
        row["pr_auc_lopo"] = round(generalization[name], 4)
        row["pr_auc_fold_std"] = round(fold_std[name], 4)
        row["cost_per_1000"] = round(cost[name], 1)
        matrix[name] = row
    return matrix


def quality_gate(results: dict) -> dict:
    """Puerta de calidad (fijada ANTES de ver estos resultados y sin cambios desde v1):
    un modelo solo llega al producto si, en las DOS validaciones, el IC 95 % (bootstrap
    por jugador) de su diferencia de PR-AUC frente al mejor baseline queda por encima de 0.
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


# --------------------------------------------------------------------- figuras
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
        "xgboost": "#d97706",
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


# --------------------------------------------------------------------- experimentos
def dataset_summary(rows: pd.DataFrame) -> dict:
    return {
        "rows": int(len(rows)),
        "positives": int(rows["target"].sum()),
        "prevalence": float(rows["target"].mean()),
        "players": int(rows["player_id"].nunique()),
        "players_with_positives": int(rows.loc[rows["target"] == 1, "player_id"].nunique()),
        "positives_by_team": rows.loc[rows["target"] == 1, "team_id"].value_counts().to_dict(),
        "date_range": [str(rows["date"].min().date()), str(rows["date"].max().date())],
    }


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
    return {"dataset": dataset_summary(rows), **results}, predictions_by_scheme


def gps_experiment(table: pd.DataFrame, horizon: int) -> dict:
    """¿Aporta la carga externa (GPS)? Mismas filas (con cobertura GPS), mismos modelos,
    con y sin las features GPS. Validación por jugador (LOPO) y cronológica dentro de 2020.
    """
    rows = modelling_rows(table, horizon)
    if "distance_7d_sum" not in rows or rows["distance_7d_sum"].notna().sum() == 0:
        return {"available": False}
    rows = rows[rows["distance_7d_sum"].notna()].reset_index(drop=True)
    result = {"available": True, "dataset": dataset_summary(rows), "feature_sets": {}}
    if rows["target"].sum() < 10:
        result["note"] = "Muy pocos positivos con cobertura GPS para comparar."
        return result
    cut = rows["date"].quantile(0.6)
    chronological = [
        (
            "cronologico",
            np.flatnonzero(rows["date"] <= cut - pd.Timedelta(days=horizon)),
            np.flatnonzero(rows["date"] > cut),
        )
    ]
    feature_sets = {
        "subjetivas": MODEL_FEATURES,
        "subjetivas_mas_gps": [*MODEL_FEATURES, *GPS_FEATURES],
        "solo_gps_y_carga": [
            *GPS_FEATURES,
            "daily_load",
            "load_7d_sum",
            "ctl_28d",
            "acwr",
            "monotony_7d",
        ],
    }
    for label, columns in feature_sets.items():
        block = {}
        for scheme, split_list in (
            ("leave_one_player_out", list(leave_one_player_out(rows))),
            ("cronologico", chronological),
        ):
            parts = []
            for fold, train_index, test_index in split_list:
                train, test = rows.iloc[train_index], rows.iloc[test_index]
                if train["target"].sum() == 0 or test.empty:
                    continue
                part = test[["player_id", "date", "target"]].copy()
                part["fold"] = fold
                part["baseline_lesion_reciente"] = fit_predict(
                    "baseline_lesion_reciente", train, test
                )
                for name in MODEL_NAMES:
                    part[name] = fit_predict(name, train, test, columns)
                parts.append(part)
            predictions = pd.concat(parts, ignore_index=True)
            names = ["baseline_lesion_reciente", *MODEL_NAMES]
            block[scheme] = {
                name: round(values["pr_auc"], 4)
                for name, values in score_predictions(predictions, names).items()
            } | {"positives": int(predictions["target"].sum())}
        result["feature_sets"][label] = block
    return result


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


# --------------------------------------------------------------------- registro
def register_model(
    rows: pd.DataFrame,
    name: str,
    approved: bool,
    oof: pd.DataFrame,
    metrics: dict,
) -> dict:
    """Entrena el modelo candidato con todas las filas y lo guarda con su ficha.

    Se registra aunque no esté aprobado (para reproducibilidad y análisis); la
    inferencia solo escribe ``model_outputs`` si ``approved`` es True.
    """
    TRAINED_DIR.mkdir(parents=True, exist_ok=True)
    METADATA_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC)
    version = f"{MODEL_VERSION_PREFIX}-{name}-{stamp:%Y%m%d}"
    model = fit_model(name, rows, MODEL_FEATURES)
    artifact = TRAINED_DIR / f"{version}.joblib"
    joblib.dump(model, artifact)
    # Umbrales de nivel a partir de la distribución de puntuaciones fuera de muestra:
    # "Elevado" = top 10 % (el volumen de revisión evaluado), "Moderado" = siguiente 15 %.
    scores = oof[name].to_numpy()
    metadata = {
        "version": version,
        "model": name,
        "approved": approved,
        "created_at": stamp.isoformat(timespec="seconds"),
        "target": f"injury_onset_next_{PRIMARY_HORIZON}",
        "horizon_days": PRIMARY_HORIZON,
        "features": MODEL_FEATURES,
        "training_rows": int(len(rows)),
        "training_positives": int(rows["target"].sum()),
        "training_dates": [str(rows["date"].min().date()), str(rows["date"].max().date())],
        "level_thresholds": {
            "elevated": float(np.quantile(scores, 1 - TOP_SHARE)),
            "moderate": float(np.quantile(scores, 1 - 2.5 * TOP_SHARE)),
        },
        "reference_scores_quantiles": [
            float(q) for q in np.quantile(scores, np.linspace(0, 1, 101))
        ],
        "metrics_out_of_sample": metrics,
        "artifact": str(artifact.relative_to(ROOT)).replace("\\", "/"),
    }
    (METADATA_DIR / f"{version}.json").write_text(
        json.dumps(metadata, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    (METADATA_DIR / "current.json").write_text(
        json.dumps({"version": version, "approved": approved}, indent=2), encoding="utf-8"
    )
    return metadata


# --------------------------------------------------------------------- main
def main() -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    table = load_table()
    print("Tabla de modelado:", len(table), "filas", flush=True)

    features_report = feature_analysis(table)
    primary, predictions = run_horizon(table, PRIMARY_HORIZON, with_bootstrap=True)
    print("Horizonte principal listo", flush=True)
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
    print("Otros horizontes listos", flush=True)

    gate = quality_gate(primary)
    matrix = selection_matrix(primary)
    selected = max(matrix, key=lambda name: (matrix[name]["total"], -CANDIDATES.index(name)))
    best_model = max(MODEL_NAMES, key=lambda name: matrix[name]["total"])
    rows = modelling_rows(table, PRIMARY_HORIZON)
    temporal = predictions["rolling_origin"]

    errors = {
        scheme: {
            name: episode_detection(predictions[scheme], name, PRIMARY_HORIZON)
            for name in ("baseline_lesion_reciente", "baseline_regla_monitorizacion", *MODEL_NAMES)
        }
        for scheme in SCHEMES
    }
    confusion = {
        scheme: {name: confusion_at_top(predictions[scheme], name) for name in CANDIDATES}
        for scheme in SCHEMES
    }
    breakdown = {
        name: error_breakdown(temporal, rows, name)
        for name in ("baseline_lesion_reciente", best_model)
    }
    severity = {
        name: severity_recall(temporal, table, name, PRIMARY_HORIZON)
        for name in ("baseline_lesion_reciente", best_model)
    }

    logistic = fit_model("regresion_logistica", rows, MODEL_FEATURES)
    xgb = fit_model("xgboost", rows, MODEL_FEATURES)
    explainability = {
        "logistic_coefficients": logistic_coefficients(logistic, MODEL_FEATURES),
        "xgboost_mean_abs_shap": xgboost_shap(xgb, rows, MODEL_FEATURES),
    }
    approved_name = gate["models_passing"][0] if gate["models_passing"] else None
    registry = register_model(
        rows,
        approved_name or best_model,
        approved=approved_name is not None,
        oof=temporal,
        metrics=primary["rolling_origin"]["metrics"][approved_name or best_model],
    )
    print("Registro:", registry["version"], "aprobado" if registry["approved"] else "NO aprobado")

    gps = gps_experiment(table, PRIMARY_HORIZON)
    print("Experimento GPS listo", flush=True)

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
        "gps_features": [{"name": name, "label": FEATURE_LABELS[name]} for name in GPS_FEATURES],
        "feature_analysis": features_report,
        "candidates": CANDIDATES,
        "schemes": SCHEMES,
        "principal_scheme": "rolling_origin",
        "top_share": TOP_SHARE,
        "primary": primary,
        "other_horizons": secondary,
        "confusion_top": confusion,
        "sensitivity": sensitivity(table, PRIMARY_HORIZON),
        "gps_experiment": gps,
        "error_analysis": errors,
        "error_breakdown": breakdown,
        "severity_recall": severity,
        "explainability": explainability,
        "selection_weights": SELECTION_WEIGHTS,
        "selection_matrix": matrix,
        "selected": selected,
        "best_model": best_model,
        "quality_gate": gate,
        "shown_in_product": gate["shown_in_product"],
        "registry": {key: registry[key] for key in ("version", "model", "approved", "artifact")},
    }
    (RESULTS_DIR / "summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False, default=float), encoding="utf-8"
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
    print(f"\nSeleccionado por la matriz: {selected} · mejor modelo ML: {best_model}")
    print(f"Puerta de calidad -> se muestra en producto: {gate['shown_in_product']}")


if __name__ == "__main__":
    main()
