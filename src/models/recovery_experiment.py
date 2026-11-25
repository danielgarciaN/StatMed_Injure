"""Experimento de RECUPERACIÓN (segunda línea de ML, separada de la lesión).

    python -m src.models.recovery_experiment     (~30-40 min)

Pregunta: con los datos hasta hoy (t), ¿estará el jugador mañana (t+1) por debajo de su
rango habitual en dolor muscular, disposición, fatiga o bienestar global?

Definición de target (elegida en el perfilado, antes de entrenar): caída PERSONAL,
z(t+1) <= -1 frente a sus 28 días anteriores. Ver models/results/profiling.json.

Baselines (difíciles de batir en este problema):
- persistencia: si HOY ya está por debajo de lo suyo, mañana también (−z de hoy)
- frecuencia personal: proporción de días "bajos" del jugador en sus 28 días previos
- prevalencia
Modelos: regresión logística, Random Forest, XGBoost (ajustados dentro de train).
Puerta: v2 prerregistrada (src/models/quality_gate.py), con aciertos = días positivos.
"""

import json
from datetime import UTC, datetime

import joblib
import numpy as np
import pandas as pd

from src.demo import real_only
from src.evaluation.experiment import (
    SCHEMES,
    alert_budget,
    basic_metrics,
    folds_better,
    out_of_fold,
    per_fold_pr_auc,
    ranking_metrics,
)
from src.evaluation.metrics import bootstrap_by_player
from src.models.candidates import fit_tuned
from src.models.dataset import FEATURE_LABELS, FULL_FEATURES, build_model_table
from src.models.injury_experiment import explain
from src.models.quality_gate import GateInput, evaluate_gate
from src.models.recovery_targets import TARGETS, add_recovery_targets
from src.utils.config import DATA_DIR, ROOT

RESULTS = ROOT / "models" / "results"
TRAINED = ROOT / "models" / "trained"
METADATA = ROOT / "models" / "metadata"
MODELS = ["regresion_logistica", "random_forest", "xgboost"]
DEFINITION = "personal"
HORIZON = 1
BUDGET = 0.10

# Variables de entrada: estado de HOY + contexto de la última semana (todo <= t).
TODAY_FEATURES = [
    "fatigue",
    "soreness",
    "readiness",
    "sleep_quality",
    "sleep_duration_h",
    "stress",
    "mood",
    "wellness_index",
    "fatigue_z_today",
    "soreness_z_today",
    "readiness_z_today",
    "wellness_index_z_today",
    "daily_load",
    "rpe_mean",
    "session_minutes",
    "team_match_day",
]
RECOVERY_FEATURES = [*TODAY_FEATURES, *[c for c in FULL_FEATURES if c not in TODAY_FEATURES]]
LABELS = {
    **FEATURE_LABELS,
    "fatigue": "Fatiga hoy",
    "soreness": "Dolor muscular hoy",
    "readiness": "Disposición hoy",
    "sleep_quality": "Calidad del sueño hoy",
    "sleep_duration_h": "Horas de sueño hoy",
    "stress": "Estrés hoy",
    "mood": "Ánimo hoy",
    "wellness_index": "Bienestar medio hoy",
    "fatigue_z_today": "Fatiga hoy frente a lo habitual",
    "soreness_z_today": "Dolor muscular hoy frente a lo habitual",
    "readiness_z_today": "Disposición hoy frente a lo habitual",
    "wellness_index_z_today": "Bienestar hoy frente a lo habitual",
    "rpe_mean": "RPE de hoy",
    "session_minutes": "Minutos de sesión hoy",
    "team_match_day": "Día de partido",
}
PERSISTENCE = {
    "high_soreness_next_day": "soreness_z_today",
    "low_readiness_next_day": "readiness_z_today",
    "high_fatigue_next_day": "fatigue_z_today",
    "wellness_drop_next_day": "wellness_index_z_today",
}


def load() -> pd.DataFrame:
    days = real_only(pd.read_parquet(DATA_DIR / "gold" / "player_days.parquet"))
    features = real_only(pd.read_parquet(DATA_DIR / "monitoring" / "player_features.parquet"))
    episodes = real_only(pd.read_parquet(DATA_DIR / "gold" / "injury_episodes.parquet"))
    table = build_model_table(days, features, episodes)
    table = add_recovery_targets(table)
    table["team_match_day"] = table["team_match_day"].astype(float)
    return table


def rows_for(table: pd.DataFrame, target: str) -> pd.DataFrame:
    column = f"{target}__{DEFINITION}"
    rows = table[
        table["label_observable"] & (table["subjective_days"] > 28) & table[column].notna()
    ].copy()
    rows["target"] = rows[column].astype(int)
    # Frecuencia personal: etiquetas ya conocidas en t (las de t-28..t-1, que miran <= t).
    known = rows.groupby("player_id")["target"].shift(1)
    rows["personal_rate_28d"] = (
        known.groupby(rows["player_id"])
        .rolling(28, min_periods=5)
        .mean()
        .reset_index(level=0, drop=True)
    )
    return rows.reset_index(drop=True)


def scorers_for(target: str, log: list) -> dict:
    persistence = PERSISTENCE[target]

    def model(name):
        def score(train, test):
            fitted, params = fit_tuned(name, train, RECOVERY_FEATURES, HORIZON)
            log.append(
                {
                    "target": target,
                    "model": name,
                    **{k.split("__")[-1]: v for k, v in params.items()},
                }
            )
            return fitted.predict_proba(test[RECOVERY_FEATURES].to_numpy(dtype=float))[:, 1]

        return score

    return {
        "baseline_prevalencia": lambda tr, te: np.full(len(te), tr["target"].mean()),
        "baseline_persistencia": lambda tr, te: (-te[persistence].fillna(0)).to_numpy(),
        "baseline_frecuencia_personal": lambda tr, te: (
            te["personal_rate_28d"].fillna(tr["target"].mean()).to_numpy()
        ),
        **{name: model(name) for name in MODELS},
    }


def run_target(table: pd.DataFrame, target: str, log: list) -> dict:
    rows = rows_for(table, target)
    scorers = scorers_for(target, log)
    names = list(scorers)
    baselines = [n for n in names if n.startswith("baseline")]
    result = {
        "label": TARGETS[target][2],
        "definition": "z(t+1) <= -1 frente a sus 28 días previos",
        "dataset": {
            "rows": int(len(rows)),
            "positives": int(rows["target"].sum()),
            "prevalence": round(float(rows["target"].mean()), 4),
            "players": int(rows["player_id"].nunique()),
        },
    }
    predictions = {}
    for scheme in SCHEMES:
        preds = out_of_fold(rows, scheme, HORIZON, scorers)
        predictions[scheme] = preds
        y = preds["target"].to_numpy()
        metrics = {
            n: {**basic_metrics(y, preds[n].to_numpy()), **ranking_metrics(y, preds[n].to_numpy())}
            for n in names
        }
        best_baseline = max(baselines, key=lambda n: metrics[n]["pr_auc"])
        result[scheme] = {
            "metrics": metrics,
            "best_baseline": best_baseline,
            "bootstrap": bootstrap_by_player(preds, names, best_baseline, n_boot=500),
            "per_fold": per_fold_pr_auc(preds, names) if scheme == "rolling_origin" else None,
        }
        print(target, scheme, {n: round(metrics[n]["pr_auc"], 3) for n in names}, flush=True)
    temporal, lopo = result["rolling_origin"], result["leave_one_player_out"]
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
            reviews_per_hit=tm["reviews_per_hit_at_10"],
            baseline_reviews_per_hit=bm["reviews_per_hit_at_10"],
            recall_at_budget=tm["recall_at_10"],
            baseline_recall_at_budget=bm["recall_at_10"],
        )
        gates[name] = {**evaluate_gate(evidence), "evidence": evidence.__dict__}
    order = {"approved": 0, "experimental": 1, "rejected": 2}
    best = min(MODELS, key=lambda n: (order[gates[n]["status"]], -temporal["metrics"][n]["pr_auc"]))
    result["gates"] = gates
    result["best_model"] = best
    result["alert_budget"] = {
        name: alert_budget(predictions["rolling_origin"], name, None, HORIZON)
        for name in (temporal["best_baseline"], best)
    }
    final, params = fit_tuned(best, rows, RECOVERY_FEATURES, HORIZON)
    explanation = explain_recovery(final, best, rows)
    result["explainability"] = explanation
    result["registry"] = register(
        target, best, final, params, gates[best], rows, predictions["rolling_origin"][best]
    )
    predictions["rolling_origin"].to_parquet(
        RESULTS / f"recovery_{target}_predictions.parquet", index=False
    )
    return result


def explain_recovery(model, name, rows) -> dict:
    saved = dict(FEATURE_LABELS)
    FEATURE_LABELS.update(LABELS)
    try:
        return explain(model, name, rows, RECOVERY_FEATURES)
    finally:
        FEATURE_LABELS.clear()
        FEATURE_LABELS.update(saved)


def register(target, name, model, params, gate, rows, oof) -> dict:
    TRAINED.mkdir(parents=True, exist_ok=True)
    METADATA.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC)
    version = f"recovery-{target}-{name}-{stamp:%Y%m%d}"
    joblib.dump(model, TRAINED / f"{version}.joblib")
    oof = oof.to_numpy()
    metadata = {
        "version": version,
        "model_type": "recovery",
        "target": target,
        "label": TARGETS[target][2],
        "model": name,
        "status": gate["status"],
        "approved": gate["status"] == "approved",
        "gate": gate,
        "created_at": stamp.isoformat(timespec="seconds"),
        "horizon_days": HORIZON,
        "features": RECOVERY_FEATURES,
        "feature_labels": {c: LABELS.get(c, c) for c in RECOVERY_FEATURES},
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
    (METADATA / f"{version}.json").write_text(
        json.dumps(metadata, indent=2, ensure_ascii=False, default=float), encoding="utf-8"
    )
    return {k: metadata[k] for k in ("version", "model", "status", "approved", "artifact")}


def main() -> None:
    table = load()
    log: list = []
    results = {target: run_target(table, target, log) for target in TARGETS}
    # Modelo de recuperación "actual": el mejor estado entre targets (aprobado > experimental).
    order = {"approved": 0, "experimental": 1, "rejected": 2}
    chosen = min(
        results,
        key=lambda t: (
            order[results[t]["registry"]["status"]],
            -results[t]["rolling_origin"]["metrics"][results[t]["best_model"]]["pr_auc"],
        ),
    )
    (METADATA / "current_recovery.json").write_text(
        json.dumps({"target": chosen, **results[chosen]["registry"]}, indent=2), encoding="utf-8"
    )
    summary = {
        "created_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "definition": DEFINITION,
        "horizon_days": HORIZON,
        "features": RECOVERY_FEATURES,
        "targets": results,
        "chosen_target": chosen,
        "tuning_log": log,
    }
    (RESULTS / "recovery_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False, default=float), encoding="utf-8"
    )
    print(
        {t: (r["best_model"], r["registry"]["status"]) for t, r in results.items()},
        "elegido:",
        chosen,
    )


# Modelo de PRODUCTO: entre los modelos APROBADOS por la puerta v2, el que permite una
# explicación exacta por fila (requisito de producto: factores reales). Random Forest y
# XGBoost rinden igual dentro del ruido; XGBoost tiene TreeSHAP exacto. Esta elección se
# tomó DESPUÉS de ver los resultados y por explicabilidad, no por rendimiento.
PRODUCT_MODEL = "xgboost"
PRODUCT_TARGET = "high_soreness_next_day"


def register_product_models() -> dict:
    """Registra el modelo de producto (XGBoost) de cada target si está aprobado."""
    summary_path = RESULTS / "recovery_summary.json"
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    table = load()
    product = {}
    for target, result in summary["targets"].items():
        gate = result["gates"][PRODUCT_MODEL]
        if gate["status"] != "approved":
            continue
        rows = rows_for(table, target)
        oof = pd.read_parquet(RESULTS / f"recovery_{target}_predictions.parquet")[PRODUCT_MODEL]
        model, params = fit_tuned(PRODUCT_MODEL, rows, RECOVERY_FEATURES, HORIZON)
        registry = register(target, PRODUCT_MODEL, model, params, gate, rows, oof)
        product[target] = {
            "registry": registry,
            "explainability": explain_recovery(model, PRODUCT_MODEL, rows),
            "pr_auc_temporal": result["rolling_origin"]["metrics"][PRODUCT_MODEL]["pr_auc"],
            "pr_auc_lopo": result["leave_one_player_out"]["metrics"][PRODUCT_MODEL]["pr_auc"],
        }
        print("producto", target, registry["version"], flush=True)
    (METADATA / "current_recovery.json").write_text(
        json.dumps({"target": PRODUCT_TARGET, **product[PRODUCT_TARGET]["registry"]}, indent=2),
        encoding="utf-8",
    )
    summary["product"] = {
        "model": PRODUCT_MODEL,
        "target": PRODUCT_TARGET,
        "rule": (
            "Entre los modelos aprobados, el que tiene explicación exacta por fila (TreeSHAP). "
            "Decisión tomada tras ver resultados, por explicabilidad, no por rendimiento."
        ),
        "models": product,
    }
    summary_path.write_text(
        json.dumps(summary, indent=2, ensure_ascii=False, default=float), encoding="utf-8"
    )
    return product


if __name__ == "__main__":
    import sys

    if "--register-product" in sys.argv:
        register_product_models()
    else:
        main()
        register_product_models()
