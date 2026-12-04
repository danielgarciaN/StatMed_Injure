"""Modelo de lesión · iteración FINAL (ejecuta el prerregistro, no decide nada nuevo).

    python -m src.models.injury_final        (~40 min)

Prerregistro (commit 974cbf5, anterior a cualquier resultado):
docs/models/injury_final_preregistration.md

1. Datos: recuento de eventos por EPISODIO (no por día) y comparación reproducible de la
   corrección GPS de 7 días (regla anterior "sin GPS = 0" frente a la nueva).
2. Clasificación: lista cerrada de candidatos (3 imputaciones de la regresión logística,
   RF y XGBoost) + 4 baselines. Selección por PR-AUC media de los cortes 1–2; el corte 3 no
   interviene y se informa aparte.
3. Puerta v2 SIN cambios al elegido (3 cortes temporales + LOPO, IC bootstrap por jugador).
4. Supervivencia: riesgo discreto diario, Cox penalizado (lifelines) y DeepHit (mejor
   configuración de la iteración 3), en cortes cronológicos y 5 grupos de jugadores.
5. Producto: episodios anticipados, antelación, falsas alarmas, revisiones por episodio,
   1–2 jugadores/día y top 5/10 %. Explicación y análisis de errores del elegido.
6. Decisión con la regla fijada en el prerregistro (A integrar / B retirar).

Nunca entran perfiles sintéticos (``real_only`` en cada lectura).
"""

import json
from datetime import UTC, datetime

import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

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
    FULL_FEATURES,
    HISTORY_FEATURES,
    PRIMARY_HORIZON,
    modelling_rows,
)
from src.models.injury_experiment import explain, load
from src.models.quality_gate import GateInput, evaluate_gate
from src.models.survival import (
    CONFIGS,
    brier_at_horizon,
    c_index,
    chronological_folds,
    group_folds,
    predict_cif,
    survival_table,
    train_deephit,
    window_matrix,
)
from src.utils.config import DATA_DIR, ROOT

RESULTS = ROOT / "models" / "results"
BUDGET = 0.10
SELECTION_FOLDS = ("test hasta 2020-12-31", "test hasta 2021-06-30")
HOLDOUT_FOLD = "test hasta 2021-12-31"
DEEPHIT_CONFIG = "pequena_64_32_alpha05"  # mejor configuración de la iteración 3
SIMPLE_RULE = "baseline_lesion_reciente"
# Columnas que se imputan en las variantes (el historial de molestias no es un dato
# ausente: "sin molestias previas" es información).
IMPUTED = [c for c in ABSOLUTE_FEATURES if c not in HISTORY_FEATURES]
INDICATORS = [f"{c}_missing" for c in IMPUTED]


# --------------------------------------------------------------------- 1 · datos
def event_audit(table: pd.DataFrame, episodes: pd.DataFrame, players: pd.DataFrame) -> dict:
    observed = episodes[episodes["onset_observed"]].merge(
        players[["player_id", "team_id", "player_code"]], on="player_id"
    )
    per_player = observed.groupby("player_code").size()
    rows = modelling_rows(table, PRIMARY_HORIZON)
    return {
        "episodes_total": int(len(episodes)),
        "onsets_observed": int(len(observed)),
        "players_with_onsets": int(per_player.size),
        "players_total": int(players["player_id"].nunique()),
        "onsets_per_player": {k: int(v) for k, v in per_player.sort_values().items()},
        "by_team": {k: int(v) for k, v in observed.groupby("team_id").size().items()},
        "by_year": {
            str(k): int(v)
            for k, v in observed.groupby(observed["start_date"].dt.year).size().items()
        },
        "by_severity": {k: int(v) for k, v in observed.groupby("max_severity").size().items()},
        "median_duration_days": float(observed["duration_days"].median()),
        "rows_h7": int(len(rows)),
        "positive_rows_h7": int(rows["target"].sum()),
        "onsets_with_rows_h7": int(
            sum(
                (
                    (rows["player_id"] == o.player_id)
                    & (rows["date"] < o.start_date)
                    & (rows["date"] >= o.start_date - pd.Timedelta(days=PRIMARY_HORIZON))
                ).any()
                for o in observed.itertuples()
            )
        ),
        "note": "Los positivos por día no son eventos: cada inicio marca hasta 7 filas.",
    }


def gps_fix_comparison(days: pd.DataFrame, features: pd.DataFrame) -> dict:
    """Regla anterior (día sin GPS = 0) frente a la corregida, en los días con GPS."""
    days = days.sort_values(["player_id", "date"]).reset_index(drop=True)
    keys = days["player_id"]
    has_gps = days["has_gps"].astype(bool)
    covered = (
        has_gps.astype(float)
        .groupby(keys)
        .rolling(28, min_periods=1)
        .sum()
        .reset_index(0, drop=True)
        > 0
    )
    old = (
        days["total_distance_m"]
        .fillna(0.0)
        .groupby(keys)
        .rolling(7, min_periods=1)
        .sum()
        .reset_index(0, drop=True)
        .where(covered)
    )
    merged = days[["player_id", "date"]].assign(old=old, has_gps=has_gps)
    merged = merged.merge(
        features[["player_id", "date", "distance_7d_sum", "gps_known_days_7d"]],
        on=["player_id", "date"],
    )
    gps_days = merged[merged["has_gps"]]
    both = gps_days.dropna(subset=["old", "distance_7d_sum"])
    dropped = gps_days[gps_days["distance_7d_sum"].isna() & gps_days["old"].notna()]
    return {
        "gps_days": int(len(gps_days)),
        "share_with_7d_sum_before": round(float(gps_days["old"].notna().mean()), 3),
        "share_with_7d_sum_after": round(float(gps_days["distance_7d_sum"].notna().mean()), 3),
        "median_abs_diff_m_where_both": round(
            float((both["old"] - both["distance_7d_sum"]).abs().median()), 1
        ),
        "share_identical_where_both": round(
            float(np.isclose(both["old"], both["distance_7d_sum"]).mean()), 3
        ),
        "withdrawn_days_old_median_m": round(float(dropped["old"].median()), 0)
        if len(dropped)
        else None,
        "kept_days_old_median_m": round(float(both["old"].median()), 0),
        "rule": (
            "Antes: día sin GPS = 0. Ahora: desconocido si el equipo registró GPS (≥ 3 "
            "jugadores) y el jugador no; 0 si el equipo no registró. Suma con ≥ 6 días conocidos."
        ),
    }


# --------------------------------------------------------------------- 2 · imputación
def add_indicators(table: pd.DataFrame) -> pd.DataFrame:
    out = table.copy()
    for column in IMPUTED:
        out[f"{column}_missing"] = out[column].isna().astype(float)
    return out


def impute_locf(table: pd.DataFrame) -> pd.DataFrame:
    """Último valor observado (≤ 7 días) y después mediana personal PASADA. Causal."""
    out = add_indicators(table).sort_values(["player_id", "date"])
    grouped = out.groupby("player_id")[IMPUTED]
    out[IMPUTED] = grouped.ffill(limit=7)
    past_median = out.groupby("player_id")[IMPUTED].transform(
        lambda s: s.shift(1).expanding().median()
    )
    out[IMPUTED] = out[IMPUTED].fillna(past_median)
    return out.sort_index()


def impute_team(table: pd.DataFrame) -> pd.DataFrame:
    """Mediana de los compañeros ESE MISMO día (solo información del día t). Causal."""
    out = add_indicators(table)
    team_median = out.groupby(["team_id", "date"])[IMPUTED].transform("median")
    out[IMPUTED] = out[IMPUTED].fillna(team_median)
    return out


def candidate_specs(table: pd.DataFrame) -> dict[str, tuple[pd.DataFrame, str, list[str]]]:
    """id -> (tabla, modelo, variables). Lista CERRADA del prerregistro."""
    locf, team = impute_locf(table), impute_team(table)
    return {
        "LR-abs": (table, "regresion_logistica", ABSOLUTE_FEATURES),
        "LR-full": (table, "regresion_logistica", FULL_FEATURES),
        "LR-abs-locf": (locf, "regresion_logistica", [*ABSOLUTE_FEATURES, *INDICATORS]),
        "LR-abs-team": (team, "regresion_logistica", [*ABSOLUTE_FEATURES, *INDICATORS]),
        "RF-full": (table, "random_forest", FULL_FEATURES),
        "XGB-full": (table, "xgboost", FULL_FEATURES),
    }


def _key(frame: pd.DataFrame) -> pd.Series:
    return frame["player_id"] + "|" + frame["date"].dt.strftime("%Y-%m-%d")


def oof_candidates(table: pd.DataFrame, scheme: str, horizon: int, names=None) -> pd.DataFrame:
    """Predicciones fuera de muestra de baselines y candidatos con las MISMAS filas."""
    base_rows = modelling_rows(table, horizon)
    preds = out_of_fold(base_rows, scheme, horizon, dict(BASELINES))
    preds["_key"] = _key(preds)
    for cid, (data, model, columns) in candidate_specs(table).items():
        if names is not None and cid not in names:
            continue
        rows = modelling_rows(data, horizon)

        def scorer(train, test, model=model, columns=columns):
            fitted, _ = fit_tuned(model, train, columns, horizon)
            return fitted.predict_proba(test[columns].to_numpy(dtype=float))[:, 1]

        part = out_of_fold(rows, scheme, horizon, {cid: scorer})
        part["_key"] = _key(part)
        preds = preds.merge(part[["_key", cid]], on="_key", how="left", validate="one_to_one")
        assert preds[cid].notna().all(), f"{cid}: filas distintas"
        print(scheme, horizon, cid, "listo", flush=True)
    return preds.drop(columns="_key")


def metrics_for(preds: pd.DataFrame, names: list[str], onsets: pd.DataFrame, horizon: int):
    y = preds["target"].to_numpy()
    out = {}
    for name in names:
        score = preds[name].to_numpy()
        flagged = np.zeros(len(preds), dtype=bool)
        flagged[np.argsort(-score, kind="stable")[: max(1, round(len(preds) * BUDGET))]] = True
        out[name] = {
            **basic_metrics(y, score),
            **ranking_metrics(y, score),
            **episode_metrics(preds, flagged, onsets, horizon),
        }
    return out


def gate_for(name: str, temporal: dict, lopo: dict) -> dict:
    """Puerta v2 tal cual (mismo cálculo que la iteración 3)."""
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
    return {**evaluate_gate(evidence), "evidence": evidence.__dict__}


# --------------------------------------------------------------------- 3 · errores
def error_analysis(
    preds: pd.DataFrame,
    name: str,
    onsets: pd.DataFrame,
    episodes: pd.DataFrame,
    table: pd.DataFrame,
    codes: dict,
) -> dict:
    flagged = np.zeros(len(preds), dtype=bool)
    flagged[np.argsort(-preds[name].to_numpy(), kind="stable")[: round(len(preds) * BUDGET)]] = True
    data = preds.assign(flag=flagged).merge(
        table[["player_id", "date", "days_since_last_injury", "wellness_missing_7d", "has_gps"]],
        on=["player_id", "date"],
        how="left",
    )
    false_pos = data[data["flag"] & (data["target"] == 0)]
    true_neg_pool = data[~data["flag"] & (data["target"] == 0)]
    episodes_detail = []
    for onset in episodes[episodes["onset_observed"]].itertuples():
        window = data[
            (data["player_id"] == onset.player_id)
            & (data["date"] < onset.start_date)
            & (data["date"] >= onset.start_date - pd.Timedelta(days=PRIMARY_HORIZON))
        ]
        if window.empty:
            continue
        previous = onsets[
            (onsets["player_id"] == onset.player_id) & (onsets["start_date"] < onset.start_date)
        ]
        episodes_detail.append(
            {
                "player": codes.get(onset.player_id, "?"),
                "start": str(onset.start_date.date()),
                "severity": onset.max_severity,
                "detected": bool(window["flag"].any()),
                "max_score_percentile": round(
                    float((preds[name] < window[name].max()).mean() * 100), 1
                ),
                "previous_onsets": int(len(previous)),
                "questionnaires_missing_last_7d": float(window["wellness_missing_7d"].iloc[-1]),
                "gps_in_window": bool(window["has_gps"].fillna(False).any()),
            }
        )
    detail = pd.DataFrame(episodes_detail)
    fp_players = false_pos["player_id"].map(codes).value_counts()
    return {
        "budget": "top 10 % (cortes temporales)",
        "false_positives": int(len(false_pos)),
        "false_positive_share_recent_complaint_28d": round(
            float((false_pos["days_since_last_injury"] <= 28).mean()), 3
        ),
        "non_flagged_negative_share_recent_complaint_28d": round(
            float((true_neg_pool["days_since_last_injury"] <= 28).mean()), 3
        ),
        "false_positive_players_top5": {k: int(v) for k, v in fp_players.head(5).items()},
        "false_positive_share_top5_players": round(
            float(fp_players.head(5).sum() / max(1, len(false_pos))), 3
        ),
        "episodes": episodes_detail,
        "missed_first_episodes": int(
            ((~detail["detected"]) & (detail["previous_onsets"] == 0)).sum()
        )
        if len(detail)
        else 0,
        "detected_first_episodes": int(
            (detail["detected"] & (detail["previous_onsets"] == 0)).sum()
        )
        if len(detail)
        else 0,
    }


# --------------------------------------------------------------------- 4 · supervivencia
def _risk_rule(rows: pd.DataFrame) -> np.ndarray:
    days = rows["days_since_last_injury"].to_numpy(dtype=float)
    return np.where(np.isnan(days), 0.0, 1.0 / (1.0 + days))


def survival_fold(rows, x_window, train, test, discrete_rows) -> dict:
    from lifelines import CoxPHFitter

    dur, ev = rows["duration"].to_numpy(), rows["event"].to_numpy()
    fully = rows["fully_followed"].to_numpy()[test]
    tr, te = rows.iloc[train], rows.iloc[test]
    out_c, out_b = {}, {}

    # Cox penalizado con variables absolutas de t (imputación y escalado SOLO con train).
    prep = make_pipeline(SimpleImputer(strategy="median"), StandardScaler())
    xtr = prep.fit_transform(tr[ABSOLUTE_FEATURES].to_numpy(dtype=float))
    xte = prep.transform(te[ABSOLUTE_FEATURES].to_numpy(dtype=float))
    frame = pd.DataFrame(xtr, columns=ABSOLUTE_FEATURES).assign(T=dur[train], E=ev[train])
    cox = CoxPHFitter(penalizer=0.1).fit(frame, "T", "E")
    test_frame = pd.DataFrame(xte, columns=ABSOLUTE_FEATURES)
    cox_cif7 = 1 - cox.predict_survival_function(test_frame, times=[7]).to_numpy()[0]
    out_c["cox"] = c_index(dur[test], ev[test], cox_cif7)
    out_b["cox"] = brier_at_horizon(ev[test], fully, cox_cif7)

    # Riesgo discreto diario: logística (sin reponderar) del inicio al día siguiente con las
    # variables de t; riesgo a 7 días = 1 - (1 - h)^7.
    dtrain = discrete_rows[discrete_rows["date"] <= tr["date"].max()]
    dtrain = dtrain[dtrain["player_id"].isin(tr["player_id"].unique())]
    hazard_model = make_pipeline(
        SimpleImputer(strategy="median", add_indicator=True),
        StandardScaler(),
        LogisticRegression(C=0.1, max_iter=2000),
    ).fit(dtrain[ABSOLUTE_FEATURES].to_numpy(dtype=float), dtrain["target"].to_numpy())
    hazard = hazard_model.predict_proba(te[ABSOLUTE_FEATURES].to_numpy(dtype=float))[:, 1]
    discrete_cif7 = 1 - (1 - hazard) ** 7
    out_c["riesgo_discreto"] = c_index(dur[test], ev[test], discrete_cif7)
    out_b["riesgo_discreto"] = brier_at_horizon(ev[test], fully, discrete_cif7)

    # DeepHit con la mejor configuración de la iteración 3 (early stopping cronológico).
    cut = tr["date"].quantile(0.8)
    inner = train[tr["date"].to_numpy() <= cut]
    valid = train[tr["date"].to_numpy() > cut]

    def valid_eval(cif):
        return c_index(dur[valid], ev[valid], cif[:, -1])

    net, mean, std = train_deephit(
        x_window[inner], dur[inner], ev[inner], CONFIGS[DEEPHIT_CONFIG], x_window[valid], valid_eval
    )
    deephit_cif7 = predict_cif(net, x_window[test], mean, std)[:, -1]
    out_c["deephit"] = c_index(dur[test], ev[test], deephit_cif7)
    out_b["deephit"] = brier_at_horizon(ev[test], fully, deephit_cif7)

    out_c[SIMPLE_RULE] = c_index(dur[test], ev[test], _risk_rule(te))
    out_b["prevalencia"] = brier_at_horizon(ev[test], fully, np.full(len(test), ev[train].mean()))
    return {
        "test_rows": int(len(test)),
        "test_events": int(ev[test].sum()),
        "c_index": out_c,
        "brier_7d": out_b,
    }


def survival_summary(folds: dict) -> dict:
    valid = [f for f in folds.values() if f["test_events"] > 0]
    c_keys = valid[0]["c_index"].keys()
    b_keys = valid[0]["brier_7d"].keys()
    return {
        "c_index_mean": {
            k: round(float(np.nanmean([f["c_index"][k] for f in valid])), 3) for k in c_keys
        },
        "brier_7d_mean": {
            k: round(float(np.nanmean([f["brier_7d"][k] for f in valid])), 5) for k in b_keys
        },
    }


def survival_study(table: pd.DataFrame, days, features, episodes) -> dict:
    rows = survival_table(days, features, episodes).reset_index(drop=True)
    x_window, _ = window_matrix(days, rows)
    discrete_rows = modelling_rows(table, 1)
    chrono = {
        name: survival_fold(rows, x_window, train, test, discrete_rows)
        for name, train, test in chronological_folds(rows)
    }
    print("supervivencia cronológica", survival_summary(chrono), flush=True)
    groups = {
        name: survival_fold(rows, x_window, train, test, discrete_rows)
        for name, train, test in group_folds(rows)
    }
    print("supervivencia grupos", survival_summary(groups), flush=True)
    chrono_s, group_s = survival_summary(chrono), survival_summary(groups)
    passes = {}
    for model in ("cox", "riesgo_discreto", "deephit"):
        passes[model] = bool(
            chrono_s["c_index_mean"][model] > chrono_s["c_index_mean"][SIMPLE_RULE]
            and group_s["c_index_mean"][model] > group_s["c_index_mean"][SIMPLE_RULE]
            and chrono_s["brier_7d_mean"][model] <= chrono_s["brier_7d_mean"]["prevalencia"]
            and group_s["brier_7d_mean"][model] <= group_s["brier_7d_mean"]["prevalencia"]
        )
    return {
        "dataset": {
            "rows": int(len(rows)),
            "events": int(rows["event"].sum()),
            "censored_before_7": int(((rows["event"] == 0) & (rows["duration"] < 7)).sum()),
        },
        "chronological": {"folds": chrono, **chrono_s},
        "player_groups_5fold": {"folds": groups, **group_s},
        "passes_rule": passes,
        "random_survival_forest": (
            "no evaluado: scikit-survival no se puede instalar en este entorno "
            "(Python 3.14, sin rueda compatible)"
        ),
        "deephit_config": {DEEPHIT_CONFIG: CONFIGS[DEEPHIT_CONFIG]},
        "note": "C-index y Brier no son comparables con PR-AUC.",
    }


# --------------------------------------------------------------------- main
def main() -> None:
    started = datetime.now(UTC)
    table, onsets = load()
    days = real_only(pd.read_parquet(DATA_DIR / "gold" / "player_days.parquet"))
    features = real_only(pd.read_parquet(DATA_DIR / "monitoring" / "player_features.parquet"))
    episodes = real_only(pd.read_parquet(DATA_DIR / "gold" / "injury_episodes.parquet"))
    players = real_only(pd.read_parquet(DATA_DIR / "gold" / "players.parquet"))
    codes = dict(zip(players["player_id"], players["player_code"], strict=True))
    summary: dict = {"created_at": started.isoformat(timespec="seconds")}
    summary["preregistration"] = "docs/models/injury_final_preregistration.md (974cbf5)"
    summary["events"] = event_audit(table, episodes, players)
    summary["gps_fix"] = gps_fix_comparison(days, features)
    print(json.dumps(summary["events"], default=str), flush=True)
    print(json.dumps(summary["gps_fix"]), flush=True)

    candidates = list(candidate_specs(table))
    names = [*BASELINES, *candidates]
    principal, predictions = {}, {}
    for scheme in SCHEMES:
        preds = oof_candidates(table, scheme, PRIMARY_HORIZON)
        predictions[scheme] = preds
        metrics = metrics_for(preds, names, onsets, PRIMARY_HORIZON)
        best_baseline = max(BASELINES, key=lambda n: metrics[n]["pr_auc"])
        principal[scheme] = {
            "metrics": metrics,
            "best_baseline": best_baseline,
            "bootstrap": bootstrap_by_player(preds, names, best_baseline),
            "per_fold": per_fold_pr_auc(preds, names) if scheme == "rolling_origin" else None,
        }
        preds.to_parquet(RESULTS / f"injury_final_predictions_{scheme}.parquet", index=False)

    # Selección SOLO con los cortes 1–2.
    per_fold = principal["rolling_origin"]["per_fold"]
    selection = {
        cid: round(float(np.mean([per_fold[f][cid] for f in SELECTION_FOLDS])), 4)
        for cid in candidates
    }
    selected = max(selection, key=selection.get)
    temporal, lopo = principal["rolling_origin"], principal["leave_one_player_out"]
    gates = {cid: gate_for(cid, temporal, lopo) for cid in candidates}
    print("selección", selection, "->", selected, flush=True)
    print("puerta", {c: g["status"] for c, g in gates.items()}, flush=True)

    holdout = {
        name: round(per_fold[HOLDOUT_FOLD][name], 4)
        for name in [selected, temporal["best_baseline"], *BASELINES]
        if HOLDOUT_FOLD in per_fold
    }
    holdout_preds = predictions["rolling_origin"].query("fold == @HOLDOUT_FOLD")
    holdout_info = {
        "pr_auc": holdout,
        "rows": int(len(holdout_preds)),
        "positive_rows": int(holdout_preds["target"].sum()),
        "onsets": int(
            onsets[
                (onsets["start_date"] > pd.Timestamp("2021-06-30"))
                & (onsets["start_date"] <= pd.Timestamp("2022-01-07"))
            ].shape[0]
        ),
        "note": "No interviene en la selección. Muy pocos inicios: solo descriptivo.",
    }

    product = {
        name: alert_budget(predictions["rolling_origin"], name, onsets, PRIMARY_HORIZON)
        for name in (temporal["best_baseline"], selected)
    }

    horizons = {}
    for horizon in (1, 3, 5, 7):
        preds_h = (
            predictions["rolling_origin"]
            if horizon == PRIMARY_HORIZON
            else oof_candidates(table, "rolling_origin", horizon, names=[selected])
        )
        keep = [*BASELINES, selected]
        metrics_h = metrics_for(preds_h, keep, onsets, horizon)
        best_h = max(BASELINES, key=lambda n: metrics_h[n]["pr_auc"])
        horizons[horizon] = {
            "rows": int(len(preds_h)),
            "positive_rows": int(preds_h["target"].sum()),
            "prevalence": round(float(preds_h["target"].mean()), 4),
            "best_baseline": best_h,
            selected: {
                k: metrics_h[selected][k]
                for k in ("pr_auc", "roc_auc", "episode_recall", "episodes_detected")
            },
            best_h: {
                k: metrics_h[best_h][k]
                for k in ("pr_auc", "roc_auc", "episode_recall", "episodes_detected")
            },
        }
        print("horizonte", horizon, horizons[horizon], flush=True)

    data, model, columns = candidate_specs(table)[selected]
    rows = modelling_rows(data, PRIMARY_HORIZON)
    final, params = fit_tuned(model, rows, columns)
    if set(columns) <= set(FULL_FEATURES):
        explanation = explain(final, model, rows, columns)
    else:  # variantes con indicadores: coeficientes estandarizados de la logística
        coefs = final.named_steps["logisticregression"].coef_[0][: len(columns)]
        order = np.argsort(-np.abs(coefs))[:12]
        explanation = {
            "method": "coeficientes estandarizados (incluye indicadores de ausencia)",
            "global": [{"feature": columns[i], "coef": round(float(coefs[i]), 4)} for i in order],
        }
    errors = error_analysis(predictions["rolling_origin"], selected, onsets, episodes, table, codes)

    survival = survival_study(table, days, features, episodes)

    selected_gate = gates[selected]["status"]
    survival_ok = any(survival["passes_rule"].values())
    decision = "A" if selected_gate == "approved" or survival_ok else "B"
    summary |= {
        "candidates": {
            cid: {"model": m, "features": c} for cid, (_, m, c) in candidate_specs(table).items()
        },
        "principal": principal,
        "selection": {"rule": "PR-AUC media cortes 1–2", "scores": selection, "selected": selected},
        "gates": gates,
        "holdout_fold3": holdout_info,
        "product": product,
        "horizons": horizons,
        "explainability": explanation,
        "selected_hyperparameters": {k.split("__")[-1]: v for k, v in params.items()},
        "error_analysis": errors,
        "survival": survival,
        "decision": {
            "option": decision,
            "selected_gate": selected_gate,
            "survival_passes": survival["passes_rule"],
            "rule": "A solo si el elegido es APPROVED o un modelo de supervivencia cumple la "
            "regla; en otro caso B (retirar de la app y conservar la investigación).",
        },
        "finished_at": datetime.now(UTC).isoformat(timespec="seconds"),
    }
    (RESULTS / "injury_final_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False, default=float), encoding="utf-8"
    )
    print("DECISIÓN", decision, "· elegido", selected, selected_gate, flush=True)


if __name__ == "__main__":
    main()
