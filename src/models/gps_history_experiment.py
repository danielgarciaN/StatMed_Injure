"""Iteración 4: GPS en la recuperación, carga GPS antes de lesión e histórico honesto.

    python -m src.models.gps_history_experiment

Diseño prerregistrado (commit anterior a cualquier resultado):
docs/models/gps_and_history_experiment.md

1. ¿Aporta el GPS a la recuperación prevista? XGBoost con y sin GPS, mismas filas (días con
   sesión GPS), cortes temporales fijos dentro de jun-dic 2020 + LOPO, puerta v2 sin cambios
   con el modelo SIN GPS como referencia.
2. Lesión: solo descripción (14 inicios en la ventana GPS < 20 → no se entrena modelo).
3. Histórico walk-forward del modelo de producto: reentrenamiento mensual con datos
   estrictamente anteriores; esas salidas sustituyen al histórico "in-sample".
"""

import json
from datetime import UTC, datetime

import numpy as np
import pandas as pd

from src.demo import real_only
from src.evaluation.experiment import (
    basic_metrics,
    folds_better,
    per_fold_pr_auc,
    ranking_metrics,
)
from src.evaluation.metrics import bootstrap_by_player
from src.evaluation.validation import leave_one_player_out
from src.models.candidates import fit_tuned
from src.models.dataset import FEATURE_LABELS, GPS_FEATURES
from src.models.inference import _score, current_metadata
from src.models.injury_experiment import explain
from src.models.quality_gate import GateInput, evaluate_gate
from src.models.recovery_experiment import (
    HORIZON,
    LABELS,
    METADATA,
    PERSISTENCE,
    PRODUCT_TARGET,
    RECOVERY_FEATURES,
    RESULTS,
    load,
    rows_for,
)
from src.models.recovery_targets import TARGETS, add_recovery_targets
from src.utils.config import DATA_DIR

GPS_TODAY = [
    "total_distance_m",
    "distance_per_min",
    "hsr_distance_m",
    "sprint_distance_m",
    "sprint_count",
    "accelerations",
    "max_speed_kmh",
    "gps_active_min",
]
GPS_LABELS = {
    "total_distance_m": "Distancia hoy (GPS)",
    "distance_per_min": "Distancia por minuto hoy (GPS)",
    "hsr_distance_m": "Alta velocidad hoy (GPS)",
    "sprint_distance_m": "Distancia en sprint hoy (GPS)",
    "sprint_count": "Sprints hoy (GPS)",
    "accelerations": "Aceleraciones hoy (GPS)",
    "max_speed_kmh": "Velocidad máxima hoy (GPS)",
    "gps_active_min": "Minutos activos hoy (GPS)",
}
WITH_GPS = [*RECOVERY_FEATURES, *GPS_TODAY, *GPS_FEATURES]
# Cortes fijados en el prerregistro (por fecha, sin mirar resultados).
GPS_FOLDS = [
    ("2020-08-15", "2020-09-20"),
    ("2020-09-20", "2020-10-25"),
    ("2020-10-25", "2020-12-31"),
]
MIN_TRAIN_ROWS = 2000
WALK_FORWARD_FILE = "models/results/recovery_walk_forward_outputs.parquet"


# ------------------------------------------------------------------ 1. GPS → recuperación
# Adenda prerregistrada (commit 4371b85, antes de tener los datos): con GPS de 2021 los
# cortes cubren 2020 y 2021, siguen siendo 3 (C2 conserva su significado).
GPS_FOLDS_2021 = [
    ("2020-09-30", "2020-12-31"),
    ("2020-12-31", "2021-06-30"),
    ("2021-06-30", "2021-12-31"),
]


def folds_for(rows: pd.DataFrame) -> list[tuple[str, str]]:
    """Cortes 2020 (prerregistro original) o 2020–2021 (adenda) según haya GPS de 2021."""
    return GPS_FOLDS_2021 if rows["date"].max() >= pd.Timestamp("2021-01-01") else GPS_FOLDS


def gps_splits(rows: pd.DataFrame, folds: list[tuple[str, str]] | None = None):
    dates = rows["date"]
    for train_end, test_end in folds or GPS_FOLDS:
        end, stop = pd.Timestamp(train_end), pd.Timestamp(test_end)
        train = np.flatnonzero(dates <= end - pd.Timedelta(days=HORIZON))
        test = np.flatnonzero((dates > end) & (dates <= stop))
        yield f"test hasta {test_end}", train, test


def _oof(rows: pd.DataFrame, split_list, target: str) -> pd.DataFrame:
    parts = []
    for fold, train_index, test_index in split_list:
        train, test = rows.iloc[train_index], rows.iloc[test_index]
        if train["target"].sum() == 0 or len(test) == 0:
            continue
        part = test[["player_id", "team_id", "date", "target"]].copy()
        part["fold"] = fold
        part["baseline_persistencia"] = (-test[PERSISTENCE[target]].fillna(0)).to_numpy()
        for name, columns in (
            ("xgboost_sin_gps", RECOVERY_FEATURES),
            ("xgboost_con_gps", WITH_GPS),
        ):
            model, _ = fit_tuned("xgboost", train, columns, HORIZON)
            part[name] = model.predict_proba(test[columns].to_numpy(dtype=float))[:, 1]
        parts.append(part)
    return pd.concat(parts, ignore_index=True)


def gps_rows(table: pd.DataFrame, target: str) -> pd.DataFrame:
    rows = rows_for(table, target)
    return rows[rows["has_gps"].astype(bool)].reset_index(drop=True)


def gps_recovery(table: pd.DataFrame) -> dict:
    names = ["baseline_persistencia", "xgboost_sin_gps", "xgboost_con_gps"]
    out = {}
    for target in TARGETS:
        rows = gps_rows(table, target)
        result = {
            "folds": folds_for(rows),
            "dataset": {
                "rows": int(len(rows)),
                "positives": int(rows["target"].sum()),
                "players": int(rows["player_id"].nunique()),
                "date_range": [str(rows["date"].min().date()), str(rows["date"].max().date())],
            },
        }
        schemes = {
            "temporal_gps": list(gps_splits(rows, folds_for(rows))),
            "leave_one_player_out": list(leave_one_player_out(rows)),
        }
        for scheme, split_list in schemes.items():
            preds = _oof(rows, split_list, target)
            y = preds["target"].to_numpy()
            metrics = {
                n: {
                    **basic_metrics(y, preds[n].to_numpy()),
                    **ranking_metrics(y, preds[n].to_numpy()),
                }
                for n in names
            }
            result[scheme] = {
                "metrics": metrics,
                "test_positives": int(y.sum()),
                "bootstrap": bootstrap_by_player(preds, names, "xgboost_sin_gps", n_boot=500),
                "per_fold": per_fold_pr_auc(preds, names) if scheme == "temporal_gps" else None,
            }
            print(target, scheme, {n: round(metrics[n]["pr_auc"], 3) for n in names}, flush=True)
        temporal, lopo = result["temporal_gps"], result["leave_one_player_out"]
        tm = temporal["metrics"]
        evidence = GateInput(
            diff_ci_low_temporal=temporal["bootstrap"]["xgboost_con_gps"]["diff_vs_reference_ci95"][
                0
            ],
            diff_ci_low_lopo=lopo["bootstrap"]["xgboost_con_gps"]["diff_vs_reference_ci95"][0],
            pr_auc_temporal=tm["xgboost_con_gps"]["pr_auc"],
            pr_auc_lopo=lopo["metrics"]["xgboost_con_gps"]["pr_auc"],
            baseline_pr_auc_temporal=tm["xgboost_sin_gps"]["pr_auc"],
            baseline_pr_auc_lopo=lopo["metrics"]["xgboost_sin_gps"]["pr_auc"],
            folds_better=folds_better(temporal["per_fold"], "xgboost_con_gps", "xgboost_sin_gps"),
            reviews_per_hit=tm["xgboost_con_gps"]["reviews_per_hit_at_10"],
            baseline_reviews_per_hit=tm["xgboost_sin_gps"]["reviews_per_hit_at_10"],
            recall_at_budget=tm["xgboost_con_gps"]["recall_at_10"],
            baseline_recall_at_budget=tm["xgboost_sin_gps"]["recall_at_10"],
        )
        result["gate_gps_vs_sin_gps"] = {**evaluate_gate(evidence), "evidence": evidence.__dict__}
        if target == PRODUCT_TARGET:
            model, _ = fit_tuned("xgboost", rows, WITH_GPS, HORIZON)
            saved = dict(FEATURE_LABELS)
            FEATURE_LABELS.update({**LABELS, **GPS_LABELS})
            try:
                explanation = explain(model, "xgboost", rows, WITH_GPS)
            finally:
                FEATURE_LABELS.clear()
                FEATURE_LABELS.update(saved)
            gps_names = set(GPS_TODAY) | set(GPS_FEATURES)
            result["explainability"] = explanation
            from src.models.injury_experiment import shap_values

            values = np.abs(shap_values(model, "xgboost", rows, WITH_GPS)).mean(axis=0)
            total = values.sum()
            result["gps_share_of_mean_abs_shap"] = round(
                float(
                    sum(v for c, v in zip(WITH_GPS, values, strict=True) if c in gps_names) / total
                ),
                4,
            )
        out[target] = result
    return out


# ------------------------------------------------------------------ 2. lesión (descriptivo)
def injury_gps_description() -> dict:
    features = real_only(pd.read_parquet(DATA_DIR / "monitoring" / "player_features.parquet"))
    episodes = real_only(pd.read_parquet(DATA_DIR / "gold" / "injury_episodes.parquet"))
    columns = ["hsr_7d_sum", "distance_7d_sum", "accdec_7d_sum", "sprint_7d_sum"]
    features = features[features["distance_7d_sum"].notna()]
    episodes = episodes[episodes["onset_observed"].astype(bool)]
    first, last = features["date"].min(), features["date"].max()
    window = episodes[(episodes["start_date"] > first) & (episodes["start_date"] <= last)]
    onsets = []
    for _, episode in window.iterrows():
        player = features[features["player_id"] == episode["player_id"]]
        before = player[player["date"] == episode["start_date"] - pd.Timedelta(days=1)]
        if before.empty or player.empty:
            onsets.append({"episode_id": episode["episode_id"], "gps_before_onset": False})
            continue
        row = {"episode_id": episode["episode_id"], "gps_before_onset": True}
        for column in columns:
            value = before[column].iloc[0]
            history = player[column].dropna()
            row[f"{column}_personal_percentile"] = (
                None if pd.isna(value) else round(float((history <= value).mean() * 100), 1)
            )
        onsets.append(row)
    with_gps = [o for o in onsets if o["gps_before_onset"]]
    medians = {
        column: (
            round(float(np.median([o[f"{column}_personal_percentile"] for o in with_gps])), 1)
            if with_gps
            else None
        )
        for column in columns
    }
    return {
        "rule": "Menos de 20 inicios en la ventana GPS: solo descripción, sin modelo ni contraste.",
        "observed_onsets_in_window": int(len(window)),
        "onsets_with_gps_day_before": len(with_gps),
        "median_personal_percentile_day_before": medians,
        "onsets": onsets,
    }


# ------------------------------------------------------------------ 3. walk-forward
def train_rows_for_month(labelled: pd.DataFrame, month: pd.Period) -> pd.DataFrame:
    """Filas con etiqueta ya conocida al empezar el mes: fila t mira t+1, así que
    t <= inicio − 2 días garantiza que t+1 <= víspera del mes."""
    return labelled[labelled["date"] <= month.start_time - pd.Timedelta(days=HORIZON + 1)]


def walk_forward(table: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    metadata = current_metadata(METADATA, "recovery")
    assert metadata["target"] == PRODUCT_TARGET and metadata["model"] == "xgboost"
    labelled = rows_for(table, PRODUCT_TARGET)
    scorable = add_recovery_targets(table) if f"{PRODUCT_TARGET}__personal" not in table else table
    scorable = scorable[scorable["wellness_reported"].astype(bool)].copy()
    months = pd.period_range(scorable["date"].min(), scorable["date"].max(), freq="M")
    outputs, log = [], []
    for month in months:
        start = month.start_time
        train = train_rows_for_month(labelled, month)
        rows = scorable[scorable["date"].dt.to_period("M") == month].reset_index(drop=True)
        if len(train) < MIN_TRAIN_ROWS or rows.empty:
            log.append({"month": str(month), "train_rows": int(len(train)), "scored": 0})
            continue
        model, params = fit_tuned("xgboost", train, RECOVERY_FEATURES, HORIZON)
        version = f"{metadata['version']}-wf-{month}"
        outputs.append(_score(rows, metadata, "recovery", model=model, version=version))
        log.append(
            {
                "month": str(month),
                "train_rows": int(len(train)),
                "train_until": str((start - pd.Timedelta(days=HORIZON + 1)).date()),
                "scored": int(len(rows)),
                "params": {k.split("__")[-1]: v for k, v in params.items()},
            }
        )
        print("walk-forward", month, len(train), len(rows), flush=True)
    history = pd.concat(outputs, ignore_index=True)
    return history, {"months": log, "evaluation": evaluate_history(history, labelled)}


def evaluate_history(
    history: pd.DataFrame, labelled: pd.DataFrame, target: str = PRODUCT_TARGET
) -> dict:
    persistence = PERSISTENCE[target]
    merged = labelled[["player_id", "team_id", "date", "target", persistence]].merge(
        history[["player_id", "date", "score"]], on=["player_id", "date"], how="inner"
    )
    merged["walk_forward"] = merged["score"]
    merged["baseline_persistencia"] = -merged[persistence].fillna(0)
    names = ["baseline_persistencia", "walk_forward"]
    y = merged["target"].to_numpy()
    metrics = {
        n: {**basic_metrics(y, merged[n].to_numpy()), **ranking_metrics(y, merged[n].to_numpy())}
        for n in names
    }
    merged["month"] = merged["date"].dt.to_period("M").astype(str)
    monthly = []
    for month, part in merged.groupby("month"):
        if part["target"].sum() == 0:
            continue
        monthly.append(
            {
                "month": month,
                "rows": int(len(part)),
                "positives": int(part["target"].sum()),
                **{
                    n: round(
                        basic_metrics(part["target"].to_numpy(), part[n].to_numpy())["pr_auc"], 4
                    )
                    for n in names
                },
            }
        )
    return {
        "rows": int(len(merged)),
        "positives": int(y.sum()),
        "players": int(merged["player_id"].nunique()),
        "date_range": [str(merged["date"].min().date()), str(merged["date"].max().date())],
        "metrics": metrics,
        "bootstrap": bootstrap_by_player(merged, names, "baseline_persistencia", n_boot=500),
        "monthly": monthly,
        "months_better": int(sum(m["walk_forward"] > m["baseline_persistencia"] for m in monthly)),
    }


def register_history(history: pd.DataFrame, summary: dict) -> None:
    from src.utils.config import ROOT

    history.to_parquet(ROOT / WALK_FORWARD_FILE, index=False)
    metadata = current_metadata(METADATA, "recovery")
    metadata["walk_forward_outputs"] = WALK_FORWARD_FILE
    metadata["walk_forward"] = {
        "rule": "Reentrenamiento mensual con filas de fecha <= inicio del mes - 2 días",
        "min_train_rows": MIN_TRAIN_ROWS,
        "first_month": summary["months"][
            next(i for i, m in enumerate(summary["months"]) if m["scored"])
        ]["month"],
        "pr_auc": round(summary["evaluation"]["metrics"]["walk_forward"]["pr_auc"], 4),
        "baseline_pr_auc": round(
            summary["evaluation"]["metrics"]["baseline_persistencia"]["pr_auc"], 4
        ),
        "thresholds_note": (
            "Umbrales de nivel del modelo registrado (único elemento con todo el periodo)."
        ),
    }
    (METADATA / f"{metadata['version']}.json").write_text(
        json.dumps(metadata, indent=2, ensure_ascii=False, default=float), encoding="utf-8"
    )


def main() -> None:
    table = load()
    summary = {"created_at": datetime.now(UTC).isoformat(timespec="seconds")}
    summary["injury_gps_description"] = injury_gps_description()
    print(json.dumps(summary["injury_gps_description"]["median_personal_percentile_day_before"]))
    history, walk = walk_forward(table)
    summary["walk_forward"] = walk
    register_history(history, walk)
    summary["gps_recovery"] = gps_recovery(table)
    (RESULTS / "gps_history_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False, default=float), encoding="utf-8"
    )
    print({t: r["gate_gps_vs_sin_gps"]["status"] for t, r in summary["gps_recovery"].items()})


if __name__ == "__main__":
    main()
