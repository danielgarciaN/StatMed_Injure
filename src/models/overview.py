"""Resumen compacto de los experimentos para la página "Predicciones".

Lo publica el pipeline en el catálogo (``model_overview``). Solo copia cifras ya
calculadas en ``models/results/*.json``: aquí no se evalúa nada. Si un fichero no existe,
su bloque queda en ``None`` y la página lo indica.
"""

import json
from pathlib import Path

from src.utils.config import ROOT

RESULTS = ROOT / "models" / "results"


def _load(name: str, results: Path = RESULTS) -> dict | None:
    path = results / name
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def _round(value, digits: int = 3):
    return None if value is None else round(float(value), digits)


def _recovery(summary: dict | None, history: dict | None) -> dict | None:
    if not summary or "product" not in summary:
        return None
    target = summary["product"]["target"]
    model = summary["product"]["model"]
    result = summary["targets"][target]
    temporal, lopo = result["rolling_origin"], result["leave_one_player_out"]
    base_t, base_l = temporal["best_baseline"], lopo["best_baseline"]
    block = {
        "target": target,
        "label": result.get("label"),
        "model": model,
        "status": result["gates"][model]["status"],
        "dataset": result["dataset"],
        "pr_auc_temporal": _round(temporal["metrics"][model]["pr_auc"]),
        "pr_auc_lopo": _round(lopo["metrics"][model]["pr_auc"]),
        "baseline": base_t,
        "baseline_pr_auc_temporal": _round(temporal["metrics"][base_t]["pr_auc"]),
        "baseline_pr_auc_lopo": _round(lopo["metrics"][base_l]["pr_auc"]),
        "diff_ci_temporal": [
            _round(v) for v in temporal["bootstrap"][model]["diff_vs_reference_ci95"]
        ],
        "other_targets": {
            name: {
                "label": item.get("label"),
                "status": item["gates"][model]["status"] if model in item["gates"] else None,
            }
            for name, item in summary["targets"].items()
            if name != target
        },
        "walk_forward": None,
    }
    if history and "walk_forward" in history:
        evaluation = history["walk_forward"]["evaluation"]
        metrics = evaluation["metrics"]
        block["walk_forward"] = {
            "pr_auc": _round(metrics["walk_forward"]["pr_auc"]),
            "baseline_pr_auc": _round(metrics["baseline_persistencia"]["pr_auc"]),
            "roc_auc": _round(metrics["walk_forward"]["roc_auc"]),
            "diff_ci": [
                _round(v) for v in evaluation["bootstrap"]["walk_forward"]["diff_vs_reference_ci95"]
            ],
            "months_better": evaluation["months_better"],
            "months": len(evaluation["monthly"]),
            "rows": evaluation["rows"],
            "positives": evaluation["positives"],
            "date_range": evaluation["date_range"],
            "recall_at_10": _round(metrics["walk_forward"].get("recall_at_10")),
            "baseline_recall_at_10": _round(metrics["baseline_persistencia"].get("recall_at_10")),
        }
    return block


def _injury(summary: dict | None, survival: dict | None) -> dict | None:
    if not summary or "principal" not in summary:
        return None
    best = summary["best_model"]
    temporal = summary["principal"]["rolling_origin"]
    lopo = summary["principal"]["leave_one_player_out"]
    base = temporal["best_baseline"]
    block = {
        "model": best,
        "status": summary["gates"][best]["status"],
        "criteria": summary["gates"][best]["criteria"],
        "dataset": summary["dataset"],
        "horizon_days": summary.get("horizon_days"),
        "pr_auc_temporal": _round(temporal["metrics"][best]["pr_auc"]),
        "pr_auc_lopo": _round(lopo["metrics"][best]["pr_auc"]),
        "baseline": base,
        "baseline_pr_auc_temporal": _round(temporal["metrics"][base]["pr_auc"]),
        "baseline_pr_auc_lopo": _round(lopo["metrics"][lopo["best_baseline"]]["pr_auc"]),
        "deephit": None,
    }
    if survival and survival.get("chronological"):
        selected = survival["chronological"].get(survival.get("selected_config"), {})
        c_index = selected.get("c_index_mean", {})
        block["deephit"] = {
            "c_index": _round(c_index.get("deephit")),
            "baseline_c_index": _round(c_index.get("baseline_lesion_reciente")),
            "brier_7d": _round(selected.get("brier_7d_mean", {}).get("deephit")),
        }
    return block


def _gps(history: dict | None) -> dict | None:
    if not history or "gps_recovery" not in history:
        return None
    targets = {}
    for target, result in history["gps_recovery"].items():
        scheme = "temporal_gps" if "temporal_gps" in result else next(iter(result))
        temporal = result[scheme]["metrics"]
        lopo = result["leave_one_player_out"]["metrics"]
        targets[target] = {
            "status": result["gate_gps_vs_sin_gps"]["status"],
            "rows": result["dataset"]["rows"],
            "date_range": result["dataset"]["date_range"],
            "sin_gps": [
                _round(temporal["xgboost_sin_gps"]["pr_auc"]),
                _round(lopo["xgboost_sin_gps"]["pr_auc"]),
            ],
            "con_gps": [
                _round(temporal["xgboost_con_gps"]["pr_auc"]),
                _round(lopo["xgboost_con_gps"]["pr_auc"]),
            ],
        }
    injury = history.get("injury_gps_description") or {}
    return {
        "targets": targets,
        "injury_onsets_with_gps": injury.get("onsets_with_gps_day_before"),
        "injury_median_percentiles": injury.get("median_personal_percentile_day_before"),
    }


def _readiness(summary: dict | None, history: dict | None) -> dict | None:
    if not summary:
        return None
    evaluation = summary["walk_forward"]["evaluation"]
    metrics = evaluation["metrics"]
    gate = (history or {}).get("gps_recovery", {}).get("low_readiness_next_day", {})
    block = {
        "status": summary["status"],
        "dataset": summary["dataset"],
        "walk_forward": {
            "pr_auc": _round(metrics["walk_forward"]["pr_auc"]),
            "baseline_pr_auc": _round(metrics["baseline_persistencia"]["pr_auc"]),
            "diff_ci": [
                _round(v) for v in evaluation["bootstrap"]["walk_forward"]["diff_vs_reference_ci95"]
            ],
            "months_better": evaluation["months_better"],
            "months": len(evaluation["monthly"]),
            "rows": evaluation["rows"],
            "positives": evaluation["positives"],
        },
        "gate": None,
    }
    if gate:
        temporal = gate["temporal_gps"]["metrics"] if "temporal_gps" in gate else {}
        lopo = gate["leave_one_player_out"]["metrics"]
        block["gate"] = {
            "sin_gps": [
                _round(temporal["xgboost_sin_gps"]["pr_auc"]),
                _round(lopo["xgboost_sin_gps"]["pr_auc"]),
            ],
            "con_gps": [
                _round(temporal["xgboost_con_gps"]["pr_auc"]),
                _round(lopo["xgboost_con_gps"]["pr_auc"]),
            ],
            "diff_ci_temporal": [
                _round(v)
                for v in gate["temporal_gps"]["bootstrap"]["xgboost_con_gps"][
                    "diff_vs_reference_ci95"
                ]
            ],
        }
    return block


def model_overview(results: Path = RESULTS) -> dict:
    history = _load("gps_history_summary.json", results)
    return {
        "recovery": _recovery(_load("recovery_summary.json", results), history),
        "injury": _injury(
            _load("injury_summary.json", results), _load("survival_summary.json", results)
        ),
        "gps": _gps(history),
        "readiness": _readiness(_load("readiness_gps_summary.json", results), history),
    }
