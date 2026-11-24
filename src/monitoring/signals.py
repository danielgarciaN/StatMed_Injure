"""Señales: cambios relevantes respecto a lo habitual de cada jugadora.

Una señal NO es una lesión ni una predicción: es "hoy este dato se sale de lo que es
normal para ella". Cadena completa:

    datos (Gold) -> métricas derivadas (features) -> SEÑALES -> alertas

Tipos de señal
--------------
wellness_below_usual  un indicador de bienestar peor que su rango habitual
load_above_usual      carga semanal por encima de sus semanas previas
complaint_reported    la jugadora reportó dolor/molestia ese día (dato directo)
illness_reported      la jugadora reportó síntomas de enfermedad (dato directo)
recent_complaint      reportó una molestia en los últimos 14 días (ventana de más riesgo
                      de una nueva molestia en los datos; ver umbrales_fisio.md)
readiness_low         disposición para entrenar <= 5 de 10 (valor absoluto)

Sin referencia suficiente (menos de 10 reportes en los 28 días previos) no se genera
señal estadística: no se alerta sobre quien no tiene histórico.
"""

import pandas as pd

from src.monitoring import config
from src.utils.config import WELLNESS_VARS

SIGNAL_COLUMNS = [
    "player_id",
    "team_id",
    "date",
    "signal_type",
    "metric",
    "level",
    "value",
    "usual",
    "usual_low",
    "usual_high",
    "delta",
    "deviation",
    "streak",
    "since_date",
    "category",
    "direction",
    "detail",
    "rules_version",
]


def _streaks(frame: pd.DataFrame) -> pd.DataFrame:
    """Racha de reportes consecutivos fuera de rango (por jugadora).

    ``frame`` contiene solo los días con valor y referencia, con la columna ``outside``.
    La racha se rompe si el valor vuelve al rango o si pasan demasiados días sin reporte.
    """
    frame = frame.sort_values(["player_id", "date"]).copy()
    gap = frame.groupby("player_id")["date"].diff().dt.days
    breaks = (~frame["outside"]) | (gap > config.STREAK_MAX_GAP_DAYS) | gap.isna()
    # Un bloque nuevo empieza en cada ruptura o cuando el anterior no estaba fuera.
    previous_outside = frame.groupby("player_id")["outside"].shift(1).eq(True)
    new_block = breaks | ~previous_outside
    block = new_block.groupby(frame["player_id"]).cumsum()
    grouped = frame.groupby(["player_id", block])
    frame["streak"] = (grouped.cumcount() + 1).where(frame["outside"], 0)
    frame["since_date"] = grouped["date"].transform("min").where(frame["outside"])
    return frame


def _wellness_signals(data: pd.DataFrame) -> pd.DataFrame:
    signals = []
    for metric in WELLNESS_VARS:
        frame = data[["player_id", "team_id", "date"]].copy()
        frame["value"] = data[metric]
        frame["usual"] = data[f"{metric}_usual"]
        spread = data[f"{metric}_usual_std"]
        frame["deviation"] = data[f"{metric}_z"]
        frame["usual_low"] = frame["usual"] - config.RANGE_K * spread
        frame["usual_high"] = frame["usual"] + config.RANGE_K * spread
        frame = frame.dropna(subset=["value", "usual"])
        frame["outside"] = frame["deviation"] <= -config.ATTENTION_K
        frame = _streaks(frame)
        frame = frame[frame["outside"]].copy()
        priority = (frame["deviation"] <= -config.PRIORITY_K) | (
            frame["streak"] >= config.STREAK_FOR_PRIORITY
        )
        frame["level"] = priority.map({True: "priority", False: "attention"})
        frame["signal_type"] = "wellness_below_usual"
        frame["metric"] = metric
        signals.append(frame)
    return pd.concat(signals, ignore_index=True)


def _load_signals(data: pd.DataFrame) -> pd.DataFrame:
    frame = data[["player_id", "team_id", "date"]].copy()
    frame["value"] = data["load_7d_sum"]
    frame["usual"] = data["load_7d_usual"]
    spread = data["load_7d_usual_std"]
    frame["deviation"] = data["load_7d_z"]
    frame["usual_low"] = (frame["usual"] - config.RANGE_K * spread).clip(lower=0)
    frame["usual_high"] = frame["usual"] + config.RANGE_K * spread
    frame = frame.dropna(subset=["value", "usual", "deviation"])
    frame["outside"] = frame["deviation"] >= config.LOAD_ATTENTION_K
    frame = _streaks(frame)
    frame = frame[frame["outside"]].copy()
    frame["level"] = (frame["deviation"] >= config.LOAD_PRIORITY_K).map(
        {True: "priority", False: "attention"}
    )
    frame["signal_type"] = "load_above_usual"
    frame["metric"] = "load_7d_sum"
    return frame


def _reported_signals(days: pd.DataFrame) -> pd.DataFrame:
    complaints = days.loc[days["injury_reported"], ["player_id", "team_id", "date"]].copy()
    complaints["signal_type"] = "complaint_reported"
    complaints["metric"] = "injury_report"
    severity = days.loc[days["injury_reported"], "injury_max_severity"]
    complaints["level"] = severity.map({"major": "priority", "minor": "attention"})
    complaints["detail"] = days.loc[days["injury_reported"], "injury_areas"] + "|" + severity
    # "Desde cuándo": inicio del episodio al que pertenece el reporte.
    episode_start = days.groupby("injury_episode_id")["date"].transform("min")
    complaints["since_date"] = episode_start[days["injury_reported"]]
    complaints["streak"] = (complaints["date"] - complaints["since_date"]).dt.days + 1
    illness = days.loc[days["illness_reported"], ["player_id", "team_id", "date"]].copy()
    illness["signal_type"] = "illness_reported"
    illness["metric"] = "illness_report"
    illness["level"] = "attention"
    illness["detail"] = days.loc[days["illness_reported"], "illness_symptoms"]
    return pd.concat([complaints, illness], ignore_index=True)


def _threshold_signals(data: pd.DataFrame) -> pd.DataFrame:
    """Señales del semáforo de fisio: molestia reciente y disposición baja."""
    since = data["days_since_last_injury"]
    # Fuera del episodio (mientras está abierto ya lo indica su estado y complaint_reported).
    recent_mask = since.between(1, config.RECENT_COMPLAINT_DAYS) & ~data[
        "in_injury_episode"
    ].astype(bool)
    recent = data.loc[recent_mask, ["player_id", "team_id", "date"]].copy()
    recent["signal_type"] = "recent_complaint"
    recent["metric"] = "days_since_last_injury"
    recent["level"] = "priority"
    recent["value"] = since[recent_mask]
    recent["since_date"] = recent["date"] - pd.to_timedelta(recent["value"], unit="D")
    recent["streak"] = recent["value"].astype(int)

    low_mask = data["readiness"] <= config.READINESS_LOW
    low = data.loc[low_mask, ["player_id", "team_id", "date"]].copy()
    low["signal_type"] = "readiness_low"
    low["metric"] = "readiness"
    low["level"] = "attention"
    low["value"] = data.loc[low_mask, "readiness"]
    low["usual"] = data.loc[low_mask, "readiness_usual"]
    return pd.concat([recent, low], ignore_index=True)


def _merge_duplicates(signals: pd.DataFrame) -> pd.DataFrame:
    """Una misma realidad no genera dos señales.

    Si la disposición está a la vez por debajo de su rango habitual (wellness_below_usual)
    y por debajo del umbral absoluto (readiness_low), se conserva solo la primera: es más
    informativa (tiene rango y racha) y describe el mismo hecho.
    """
    individual = signals[
        (signals["signal_type"] == "wellness_below_usual") & (signals["metric"] == "readiness")
    ][["player_id", "date"]].assign(_dup=True)
    merged = signals.merge(individual, on=["player_id", "date"], how="left")
    duplicate = (merged["signal_type"] == "readiness_low") & merged["_dup"].fillna(False).astype(
        bool
    )
    return merged.loc[~duplicate].drop(columns="_dup").reset_index(drop=True)


def build_signals(player_days: pd.DataFrame, features: pd.DataFrame) -> pd.DataFrame:
    data = player_days.merge(
        features.drop(columns=["team_id"]), on=["player_id", "date"], validate="one_to_one"
    )
    signals = pd.concat(
        [
            _wellness_signals(data),
            _load_signals(data),
            _reported_signals(player_days),
            _threshold_signals(data),
        ],
        ignore_index=True,
    )
    signals = _merge_duplicates(signals)
    signals["delta"] = signals["value"] - signals["usual"]
    signals["category"] = signals["signal_type"].map(config.SIGNAL_CATEGORY)
    # Sentido del cambio respecto a lo habitual: "up" (más alto) / "down" (más bajo).
    signals["direction"] = None
    signals.loc[signals["signal_type"] == "load_above_usual", "direction"] = "up"
    signals.loc[
        signals["signal_type"].isin(["wellness_below_usual", "readiness_low"]), "direction"
    ] = "down"
    signals["rules_version"] = config.RULES_VERSION
    for column in SIGNAL_COLUMNS:
        if column not in signals:
            signals[column] = pd.NA
    signals["streak"] = signals["streak"].fillna(1).astype(int)
    signals["since_date"] = pd.to_datetime(signals["since_date"]).fillna(signals["date"])
    return (
        signals[SIGNAL_COLUMNS]
        .sort_values(["date", "player_id", "signal_type", "metric"])
        .reset_index(drop=True)
    )
