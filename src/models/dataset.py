"""Tabla de modelado: target, conjunto en riesgo y variables de entrada.

Unidad: jugadora-día. La predicción se hace **al cierre del día t con datos <= t** y
pregunta: "¿empieza un episodio de molestias en los próximos k días, (t, t+k]?".

Controles anti-leakage aplicados aquí (cada uno tiene su test en tests/test_leakage.py):
1. Conjunto en riesgo: se excluyen los días DENTRO de un episodio (no se predice lo que
   ya está ocurriendo y sus datos son consecuencia de la lesión).
2. El target solo mira el futuro (t+1 ... t+k), nunca el propio día t.
3. Censura: si no se observan los k días siguientes, la fila se descarta (no se asume 0).
4. Solo cuentan episodios con inicio observado (la jugadora llevaba >= 14 días en el
   sistema); los primeros 28 días de cada jugadora no entran (sin ventanas completas).
5. Ninguna columna de la propia lesión (zona, severidad, id de episodio) es feature.
6. Sin variables de calendario (mes, temporada) que identifiquen el periodo.
7. Etiqueta observable: solo días dentro del periodo de actividad SUBJETIVA del jugador
   (primer a último registro de cuestionario/sRPE/molestia). Las molestias solo se
   registran en el cuestionario: los jugadores con solo GPS, o los días GPS fuera de ese
   periodo, no pueden tener un positivo y no son negativos válidos.
"""

import numpy as np
import pandas as pd

from src.demo import real_only

HORIZONS = (1, 3, 5, 7, 14)
PRIMARY_HORIZON = 7
MIN_HISTORY_DAYS = 28

WELLNESS = [
    "fatigue",
    "soreness",
    "readiness",
    "sleep_quality",
    "sleep_duration_h",
    "stress",
    "mood",
]
# Conjuntos declarados ANTES de los experimentos de la iteración 3.
# Absolutas: valores tal cual (carga, sesiones, medias de bienestar, adherencia, historial).
ABSOLUTE_FEATURES = [
    "daily_load",
    "load_7d_sum",
    "ctl_28d",
    "acwr",
    "monotony_7d",
    "sessions_7d",
    "minutes_7d",
    "rpe_mean_7d",
    "days_since_last_session",
    *[f"{name}_7d_mean" for name in WELLNESS],
    "wellness_missing_7d",
    "past_injury_count",
    "days_since_last_injury",
    "injury_days_28d",
]
# Personales: el jugador frente a sí mismo (hoy y última semana frente a su habitual).
PERSONAL_FEATURES = [
    "load_7d_z",
    *[f"{name}_z" for name in WELLNESS],
    *[f"{name}_7d_vs_usual" for name in WELLNESS],
]
# Conjunto principal de la iteración 3 (hipótesis del proyecto: absolutas + personales).
FULL_FEATURES = [*ABSOLUTE_FEATURES, *PERSONAL_FEATURES]

# Conjunto de las iteraciones 1-2 (se mantiene para comparar y para el modelo registrado).
MODEL_FEATURES = [
    # Carga
    "daily_load",
    "load_7d_sum",
    "ctl_28d",
    "acwr",
    "monotony_7d",
    "load_7d_z",
    "sessions_7d",
    "days_since_last_session",
    # Bienestar reciente (media 7 días) y cambio frente a lo habitual
    "fatigue_7d_mean",
    "soreness_7d_mean",
    "readiness_7d_mean",
    "sleep_quality_7d_mean",
    "sleep_duration_h_7d_mean",
    "stress_7d_mean",
    "mood_7d_mean",
    "fatigue_z",
    "soreness_z",
    "readiness_z",
    # Adherencia al cuestionario
    "wellness_missing_7d",
    # Historial de molestias (solo pasado)
    "past_injury_count",
    "days_since_last_injury",
    "injury_days_28d",
]
HISTORY_FEATURES = ["past_injury_count", "days_since_last_injury", "injury_days_28d"]
# Carga externa (GPS). Solo hay datos de junio a diciembre de 2020: se evalúan aparte,
# en las filas con cobertura GPS, frente al mismo modelo sin ellas.
GPS_FEATURES = [
    "distance_7d_sum",
    "hsr_7d_sum",
    "sprint_7d_sum",
    "accdec_7d_sum",
    "max_speed_28d",
    "hsr_acwr",
    "hsr_7d_z",
]
WELLNESS_FEATURES = [name for name in MODEL_FEATURES if "_7d_mean" in name or name.endswith("_z")]
WELLNESS_FEATURES = [name for name in WELLNESS_FEATURES if not name.startswith("load")]

FEATURE_LABELS = {
    "daily_load": "Carga del día",
    "load_7d_sum": "Carga semanal",
    "ctl_28d": "Carga media 4 semanas",
    "acwr": "Relación carga reciente/habitual",
    "monotony_7d": "Monotonía de la carga",
    "load_7d_z": "Carga semanal frente a lo habitual",
    "sessions_7d": "Sesiones en 7 días",
    "days_since_last_session": "Días desde la última sesión",
    "fatigue_7d_mean": "Fatiga (media 7 días)",
    "soreness_7d_mean": "Dolor muscular (media 7 días)",
    "readiness_7d_mean": "Disposición (media 7 días)",
    "sleep_quality_7d_mean": "Calidad del sueño (media 7 días)",
    "sleep_duration_h_7d_mean": "Horas de sueño (media 7 días)",
    "stress_7d_mean": "Estrés (media 7 días)",
    "mood_7d_mean": "Ánimo (media 7 días)",
    "fatigue_z": "Fatiga frente a lo habitual",
    "soreness_z": "Dolor muscular frente a lo habitual",
    "readiness_z": "Disposición frente a lo habitual",
    "wellness_missing_7d": "Cuestionarios sin responder (7 días)",
    "past_injury_count": "Episodios previos",
    "days_since_last_injury": "Días desde la última molestia",
    "injury_days_28d": "Días con molestia en 4 semanas",
    "distance_7d_sum": "Distancia 7 días (GPS)",
    "hsr_7d_sum": "Alta velocidad 7 días (GPS)",
    "sprint_7d_sum": "Sprint 7 días (GPS)",
    "accdec_7d_sum": "Aceleraciones y deceleraciones 7 días (GPS)",
    "max_speed_28d": "Velocidad máxima 28 días (GPS)",
    "hsr_acwr": "Alta velocidad reciente / habitual (GPS)",
    "hsr_7d_z": "Alta velocidad semanal frente a lo habitual (GPS)",
    "minutes_7d": "Minutos en 7 días",
    "rpe_mean_7d": "RPE medio 7 días",
    "sleep_quality_z": "Calidad del sueño frente a lo habitual",
    "sleep_duration_h_z": "Horas de sueño frente a lo habitual",
    "stress_z": "Estrés frente a lo habitual",
    "mood_z": "Ánimo frente a lo habitual",
    **{
        f"{name}_7d_vs_usual": f"{label} (7 días) frente a lo habitual"
        for name, label in (
            ("fatigue", "Fatiga"),
            ("soreness", "Dolor muscular"),
            ("readiness", "Disposición"),
            ("sleep_quality", "Calidad del sueño"),
            ("sleep_duration_h", "Horas de sueño"),
            ("stress", "Estrés"),
            ("mood", "Ánimo"),
        )
    },
}


def add_targets(player_days: pd.DataFrame, episodes: pd.DataFrame) -> pd.DataFrame:
    """Añade ``injury_onset_next_k`` y ``horizon_observed_k`` para cada horizonte."""
    days = player_days.sort_values(["player_id", "date"]).reset_index(drop=True)
    valid_onsets = episodes.loc[episodes["onset_observed"], ["player_id", "start_date"]]
    valid_onsets = valid_onsets.rename(columns={"start_date": "date"}).assign(_onset=1.0)
    days = days.merge(valid_onsets, on=["player_id", "date"], how="left")
    onset = days["_onset"].fillna(0.0)
    keys = days["player_id"]
    position = days.groupby("player_id").cumcount()
    size = days.groupby("player_id")["date"].transform("size")
    by_player = onset.groupby(keys, sort=False)
    for horizon in HORIZONS:
        # ¿Hay algún inicio en t+1, t+2, ..., t+k? (el propio día t no cuenta)
        next_days = sum(by_player.shift(-step).fillna(0.0) for step in range(1, horizon + 1))
        days[f"injury_onset_next_{horizon}"] = (next_days > 0).astype(int)
        days[f"horizon_observed_{horizon}"] = position + horizon < size
    return days.drop(columns="_onset")


SUBJECTIVE_FLAGS = [
    "has_session",
    "wellness_reported",
    "injury_reported",
    "illness_reported",
    "match_reported",
]


def _subjective_window(days: pd.DataFrame) -> pd.DataFrame:
    """Marca los días dentro del periodo de actividad subjetiva de cada jugador."""
    days = days.sort_values(["player_id", "date"]).copy()
    active = days[[c for c in SUBJECTIVE_FLAGS if c in days]].any(axis=1)
    dates = days["date"].where(active)
    first = dates.groupby(days["player_id"]).transform("min")
    last = dates.groupby(days["player_id"]).transform("max")
    days["label_observable"] = (days["date"] >= first) & (days["date"] <= last)
    days["subjective_days"] = (days["date"] - first).dt.days + 1
    return days


def build_model_table(
    player_days: pd.DataFrame,
    features: pd.DataFrame,
    episodes: pd.DataFrame,
    signals: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Une Gold + features + targets y marca el conjunto en riesgo (``at_risk``).

    Si se pasan las señales, añade ``signals_3d``: nº de señales de bienestar/carga en
    los días t-2..t (lo usa el baseline "regla de monitorización").
    """
    # Nunca se entrena ni se evalúa con perfiles sintéticos de validación.
    player_days = real_only(player_days)
    days = add_targets(player_days, episodes)
    days = _subjective_window(days)
    table = days.merge(
        features.drop(columns=["team_id"]), on=["player_id", "date"], validate="one_to_one"
    )
    table["at_risk"] = (
        (~table["in_injury_episode"])
        & table["label_observable"]
        & (table["subjective_days"] > MIN_HISTORY_DAYS)
    )
    table["signals_3d"] = 0.0
    if signals is not None and len(signals):
        statistical = signals[
            signals["signal_type"].isin(["wellness_below_usual", "load_above_usual"])
        ]
        counts = statistical.groupby(["player_id", "date"]).size().rename("_signals")
        table = table.merge(counts.reset_index(), on=["player_id", "date"], how="left")
        table["signals_3d"] = (
            table["_signals"]
            .fillna(0.0)
            .groupby(table["player_id"], sort=False)
            .rolling(3, min_periods=1)
            .sum()
            .reset_index(level=0, drop=True)
        )
        table = table.drop(columns="_signals")
    return table


def modelling_rows(table: pd.DataFrame, horizon: int = PRIMARY_HORIZON) -> pd.DataFrame:
    """Filas válidas para entrenar/evaluar un horizonte concreto."""
    rows = table[table["at_risk"] & table[f"horizon_observed_{horizon}"]].copy()
    rows["target"] = rows[f"injury_onset_next_{horizon}"]
    return rows.reset_index(drop=True)


def lag_wellness(table: pd.DataFrame, days: int = 1) -> pd.DataFrame:
    """Variante conservadora: las variables de bienestar se conocen con ``days`` de retraso."""
    lagged = table.sort_values(["player_id", "date"]).copy()
    lagged[WELLNESS_FEATURES + ["wellness_missing_7d"]] = lagged.groupby("player_id")[
        WELLNESS_FEATURES + ["wellness_missing_7d"]
    ].shift(days)
    return lagged


def to_matrix(rows: pd.DataFrame, columns: list[str] | None = None) -> np.ndarray:
    return rows[columns or MODEL_FEATURES].to_numpy(dtype=float)
