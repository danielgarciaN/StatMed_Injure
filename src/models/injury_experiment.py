"""Experimento de LESIÓN, iteración 3 (clasificación + ranking + episodios + presupuesto).

    python -m src.models.injury_experiment      (~30 min)

Pregunta: con los datos recientes de monitorización, ¿podemos PRIORIZAR a los jugadores
con mayor probabilidad relativa de que empiece un episodio de molestias en 7 días?

Protocolo (igual que v2, más riguroso):
- Conjunto principal de variables declarado antes: absolutas + personales (35).
- Hiperparámetros elegidos dentro de cada train (validación interna cronológica).
- Validación temporal (principal) y por jugador; IC 95 % por bootstrap de jugadores.
- Evaluación por jugador-día, por EPISODIO, como ranking (Recall@K) y por presupuesto.
- Puerta de calidad v2 (prerregistrada): APPROVED / EXPERIMENTAL / REJECTED.

Salidas: models/results/injury_summary.json, predicciones fuera de muestra y registro.
"""

import json
from datetime import UTC, datetime

import joblib
import numpy as np
import pandas as pd
from xgboost import DMatrix

from src.demo import real_only
from src.evaluation.experiment import (
    SCHEMES,
    alert_budget,
    basic_metrics,
    episode_metrics,
    folds_better,
    out_of_fold,
    per_fold_pr_auc,
    ranking_metrics,
)
from src.evaluation.metrics import bootstrap_by_player
from src.models.candidates import BASELINES, fit_tuned
from src.models.dataset import (
    ABSOLUTE_FEATURES,
    FEATURE_LABELS,
    FULL_FEATURES,
    PRIMARY_HORIZON,
    build_model_table,
    modelling_rows,
)
from src.models.quality_gate import GateInput, evaluate_gate
from src.utils.config import DATA_DIR, ROOT

RESULTS = ROOT / "models" / "results"
TRAINED = ROOT / "models" / "trained"
METADATA = ROOT / "models" / "metadata"
MODELS = ["regresion_logistica", "random_forest", "xgboost"]
BUDGET = 0.10


# --------------------------------------------------------------------- datos
def load() -> tuple[pd.DataFrame, pd.DataFrame]:
    days = real_only(pd.read_parquet(DATA_DIR / "gold" / "player_days.parquet"))
    features = real_only(pd.read_parquet(DATA_DIR / "monitoring" / "player_features.parquet"))
    episodes = real_only(pd.read_parquet(DATA_DIR / "gold" / "injury_episodes.parquet"))
    signals = real_only(pd.read_parquet(DATA_DIR / "monitoring" / "signals.parquet"))
    table = build_model_table(days, features, episodes, signals)
    onsets = episodes[episodes["onset_observed"]][["player_id", "start_date"]]
    return table, onsets


def model_scorer(name: str, columns: list[str], horizon: int = PRIMARY_HORIZON, log=None):
    def score(train: pd.DataFrame, test: pd.DataFrame) -> np.ndarray:
        model, params = fit_tuned(name, train, columns, horizon)
        if log is not None:
            log.append({"model": name, **{k.split("__")[-1]: v for k, v in params.items()}})
        return model.predict_proba(test[columns].to_numpy(dtype=float))[:, 1]

    return score


# --------------------------------------------------------------------- imputación
def impute(rows: pd.DataFrame, method: str, columns: list[str]) -> pd.DataFrame:
    """Variantes de imputación por jugador. Todas causales salvo ``linear`` (usa el
    futuro: se evalúa solo para cuantificar el optimismo que introduciría)."""
    out = rows.sort_values(["player_id", "date"]).copy()
    grouped = out.groupby("player_id")[columns]
    if method == "player_median":
        past_median = grouped.transform(lambda s: s.shift(1).expanding().median())
        out[columns] = out[columns].fillna(past_median)
    elif method == "locf":
        out[columns] = grouped.ffill(limit=7)
    elif method == "linear":
        out[columns] = grouped.transform(
            lambda s: s.interpolate(method="linear", limit_direction="both")
        )
    elif method == "bespoke":
        # Nuestra versión del "bespoke": arrastre corto (<= 3 días), después mediana
        # personal del pasado; la ausencia original queda como indicador (wellness_missing_7d).
        out[columns] = grouped.ffill(limit=3)
        past_median = out.groupby("player_id")[columns].transform(
            lambda s: s.shift(1).expanding().median()
        )
        out[columns] = out[columns].fillna(past_median)
    return out.sort_index()


def imputation_study(rows: pd.DataFrame, onsets: pd.DataFrame) -> dict:
    columns = [c for c in FULL_FEATURES if c not in ("past_injury_count", "days_since_last_injury")]
    watch = ["fatigue_7d_mean", "soreness_z", "sleep_quality_7d_mean", "load_7d_z"]
    out = {}
    for method in ("none", "player_median", "locf", "bespoke", "linear"):
        data = rows if method == "none" else impute(rows, method, columns)
        block = {
            "remaining_missing_share": round(float(data[columns].isna().mean().mean()), 3),
            "distribution": {
                c: {"mean": round(float(data[c].mean()), 3), "std": round(float(data[c].std()), 3)}
                for c in watch
            },
        }
        for scheme in SCHEMES:
            preds = out_of_fold(
                data,
                scheme,
                PRIMARY_HORIZON,
                {"lr": model_scorer("regresion_logistica", FULL_FEATURES)},
            )
            block[scheme] = round(
                basic_metrics(preds["target"].to_numpy(), preds["lr"].to_numpy())["pr_auc"], 4
            )
        out[method] = block
        print(
            "imputación", method, block["rolling_origin"], block["leave_one_player_out"], flush=True
        )
    return out


# --------------------------------------------------------------------- explicabilidad
def shap_values(model, name: str, data: pd.DataFrame, columns: list[str]) -> np.ndarray:
    matrix = data[columns].to_numpy(dtype=float)
    if name == "xgboost":
        booster = model.named_steps["xgbclassifier"].get_booster()
        return booster.predict(DMatrix(matrix), pred_contribs=True)[:, :-1]
    if name == "regresion_logistica":
        imputed = model.named_steps["simpleimputer"].transform(matrix)
        scaled = model.named_steps["standardscaler"].transform(imputed)
        return (scaled * model.named_steps["logisticregression"].coef_[0])[:, : len(columns)]
    return np.zeros_like(matrix)


def explain(model, name: str, rows: pd.DataFrame, columns: list[str]) -> dict:
    if name not in ("xgboost", "regresion_logistica"):
        return {
            "method": "sin explicación exacta por fila para este modelo",
            "global": [],
            "individual_example": None,
        }
    values = shap_values(model, name, rows, columns)
    mean_abs = np.abs(values).mean(axis=0)
    order = np.argsort(-mean_abs)[:12]
    scores = model.predict_proba(rows[columns].to_numpy(dtype=float))[:, 1]
    top = int(np.argmax(scores))
    individual = np.argsort(-np.abs(values[top]))[:5]
    return {
        "method": "TreeSHAP exacto" if name == "xgboost" else "coeficiente × valor estandarizado",
        "global": [
            {
                "feature": columns[i],
                "label": FEATURE_LABELS[columns[i]],
                "mean_abs": round(float(mean_abs[i]), 4),
            }
            for i in order
        ],
        "individual_example": {
            "player_id": rows.iloc[top]["player_id"],
            "date": str(rows.iloc[top]["date"].date()),
            "factors": [
                {
                    "label": FEATURE_LABELS[columns[i]],
                    "contribution": round(float(values[top, i]), 4),
                }
                for i in individual
            ],
        },
    }


# --------------------------------------------------------------------- main
def main() -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    table, onsets = load()
    rows = modelling_rows(table, PRIMARY_HORIZON)
    print("Filas", len(rows), "positivos", int(rows["target"].sum()), flush=True)

    tuning_log: list[dict] = []
    scorers = {name: (lambda f: lambda tr, te: f(tr, te))(fn) for name, fn in BASELINES.items()}
    scorers |= {name: model_scorer(name, FULL_FEATURES, log=tuning_log) for name in MODELS}
    candidates = list(scorers)

    principal, predictions = {}, {}
    for scheme in SCHEMES:
        preds = out_of_fold(rows, scheme, PRIMARY_HORIZON, scorers)
        predictions[scheme] = preds
        y = preds["target"].to_numpy()
        metrics = {}
        for name in candidates:
            flagged = np.zeros(len(preds), dtype=bool)
            flagged[
                np.argsort(-preds[name].to_numpy(), kind="stable")[
                    : max(1, round(len(preds) * BUDGET))
                ]
            ] = True
            metrics[name] = {
                **basic_metrics(y, preds[name].to_numpy()),
                **ranking_metrics(y, preds[name].to_numpy()),
                **episode_metrics(preds, flagged, onsets, PRIMARY_HORIZON),
            }
        best_baseline = max(BASELINES, key=lambda n: metrics[n]["pr_auc"])
        principal[scheme] = {
            "metrics": metrics,
            "best_baseline": best_baseline,
            "bootstrap": bootstrap_by_player(preds, candidates, best_baseline),
            "per_fold": per_fold_pr_auc(preds, candidates) if scheme == "rolling_origin" else None,
        }
        preds.to_parquet(RESULTS / f"injury_predictions_{scheme}.parquet", index=False)
        print("Esquema", scheme, "listo", flush=True)

    temporal, lopo = principal["rolling_origin"], principal["leave_one_player_out"]
    gates = {}
    for name in MODELS:
        base = temporal["best_baseline"]
        tm, bm = temporal["metrics"][name], temporal["metrics"][base]
        evidence = GateInput(
            diff_ci_low_temporal=temporal["bootstrap"][name]["diff_vs_reference_ci95"][0],
            diff_ci_low_lopo=lopo["bootstrap"][name]["diff_vs_reference_ci95"][0],
            pr_auc_temporal=tm["pr_auc"],
            pr_auc_lopo=lopo["metrics"][name]["pr_auc"],
            baseline_pr_auc_temporal=bm["pr_auc"],
            baseline_pr_auc_lopo=lopo["metrics"][lopo["best_baseline"]]["pr_auc"],
            folds_better=folds_better(temporal["per_fold"], name, base),
            reviews_per_hit=(tm["n"] * BUDGET) / max(1, tm["episodes_detected"]),
            baseline_reviews_per_hit=(bm["n"] * BUDGET) / max(1, bm["episodes_detected"]),
            recall_at_budget=tm["episode_recall"] or 0.0,
            baseline_recall_at_budget=bm["episode_recall"] or 0.0,
        )
        gates[name] = {**evaluate_gate(evidence), "evidence": evidence.__dict__}

    order = {"approved": 0, "experimental": 1, "rejected": 2}
    best = min(MODELS, key=lambda n: (order[gates[n]["status"]], -temporal["metrics"][n]["pr_auc"]))
    budget = {
        name: alert_budget(predictions["rolling_origin"], name, onsets, PRIMARY_HORIZON)
        for name in (temporal["best_baseline"], best)
    }
    print("Puerta:", {n: g["status"] for n, g in gates.items()}, "· mejor:", best, flush=True)

    # Ablaciones con la regresión logística y XGBoost (mismas filas y particiones).
    ablations = {}
    for label, columns in (
        ("solo_absolutas", ABSOLUTE_FEATURES),
        ("absolutas_mas_personales", FULL_FEATURES),
        ("sin_missingness", [c for c in FULL_FEATURES if c != "wellness_missing_7d"]),
    ):
        ablations[label] = {}
        for scheme in SCHEMES:
            preds = out_of_fold(
                rows,
                scheme,
                PRIMARY_HORIZON,
                {n: model_scorer(n, columns) for n in ("regresion_logistica", "xgboost")},
            )
            ablations[label][scheme] = {
                n: round(
                    basic_metrics(preds["target"].to_numpy(), preds[n].to_numpy())["pr_auc"], 4
                )
                for n in ("regresion_logistica", "xgboost")
            }
        print("ablación", label, ablations[label], flush=True)

    horizons = {}
    for horizon in (1, 3, 5, 7):
        rows_h = modelling_rows(table, horizon)
        horizons[horizon] = {}
        for scheme in SCHEMES:
            preds = out_of_fold(
                rows_h,
                scheme,
                horizon,
                {
                    "baseline_lesion_reciente": BASELINES["baseline_lesion_reciente"],
                    "regresion_logistica": model_scorer(
                        "regresion_logistica", FULL_FEATURES, horizon
                    ),
                },
            )
            block = {}
            for name in ("baseline_lesion_reciente", "regresion_logistica"):
                flagged = np.zeros(len(preds), dtype=bool)
                flagged[
                    np.argsort(-preds[name].to_numpy(), kind="stable")[
                        : max(1, round(len(preds) * BUDGET))
                    ]
                ] = True
                block[name] = {
                    "pr_auc": round(
                        basic_metrics(preds["target"].to_numpy(), preds[name].to_numpy())["pr_auc"],
                        4,
                    ),
                    **episode_metrics(preds, flagged, onsets, horizon),
                }
            horizons[horizon][scheme] = block
        print("horizonte", horizon, "listo", flush=True)

    imputation = imputation_study(rows, onsets)

    final, params = fit_tuned(best, rows, FULL_FEATURES)
    explanation = explain(final, best, rows, FULL_FEATURES)
    xgb_final, _ = fit_tuned("xgboost", rows, FULL_FEATURES)
    xgb_explanation = explain(xgb_final, "xgboost", rows, FULL_FEATURES)

    # Registro (aprobado solo si la puerta v2 lo dice).
    TRAINED.mkdir(parents=True, exist_ok=True)
    METADATA.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC)
    version = f"injury7d-{best}-v3-{stamp:%Y%m%d}"
    joblib.dump(final, TRAINED / f"{version}.joblib")
    oof = predictions["rolling_origin"][best].to_numpy()
    metadata = {
        "version": version,
        "model_type": "injury",
        "model": best,
        "status": gates[best]["status"],
        "approved": gates[best]["status"] == "approved",
        "gate": gates[best],
        "created_at": stamp.isoformat(timespec="seconds"),
        "target": f"injury_onset_next_{PRIMARY_HORIZON}",
        "horizon_days": PRIMARY_HORIZON,
        "features": FULL_FEATURES,
        "hyperparameters": {k.split("__")[-1]: v for k, v in params.items()},
        "training_rows": int(len(rows)),
        "training_positives": int(rows["target"].sum()),
        "training_dates": [str(rows["date"].min().date()), str(rows["date"].max().date())],
        "level_thresholds": {
            "elevated": float(np.quantile(oof, 1 - BUDGET)),
            "moderate": float(np.quantile(oof, 1 - 2.5 * BUDGET)),
        },
        "reference_scores_quantiles": [float(q) for q in np.quantile(oof, np.linspace(0, 1, 101))],
        "artifact": f"models/trained/{version}.joblib",
    }
    (METADATA / f"{version}.json").write_text(
        json.dumps(metadata, indent=2, ensure_ascii=False, default=float), encoding="utf-8"
    )
    (METADATA / "current.json").write_text(
        json.dumps(
            {"version": version, "approved": metadata["approved"], "status": metadata["status"]},
            indent=2,
        ),
        encoding="utf-8",
    )

    summary = {
        "created_at": stamp.isoformat(timespec="seconds"),
        "target": f"injury_onset_next_{PRIMARY_HORIZON}",
        "horizon_days": PRIMARY_HORIZON,
        "features_principal": FULL_FEATURES,
        "dataset": {
            "rows": int(len(rows)),
            "positives": int(rows["target"].sum()),
            "prevalence": float(rows["target"].mean()),
            "players": int(rows["player_id"].nunique()),
            "players_with_positives": int(rows.loc[rows["target"] == 1, "player_id"].nunique()),
            "onsets_observed": int(len(onsets)),
        },
        "principal": principal,
        "gates": gates,
        "best_model": best,
        "alert_budget": budget,
        "ablations": ablations,
        "horizons": horizons,
        "imputation": imputation,
        "tuning_log": tuning_log,
        "explainability": {best: explanation, "xgboost": xgb_explanation},
        "registry": {
            k: metadata[k] for k in ("version", "model", "status", "approved", "artifact")
        },
    }
    (RESULTS / "injury_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False, default=float), encoding="utf-8"
    )
    print("Registro:", version, metadata["status"])


if __name__ == "__main__":
    main()
