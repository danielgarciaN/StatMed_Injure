"""Features de monitorización: métricas derivadas estables por jugadora-día.

Regla de oro (anti-leakage): **la fila del día t solo usa datos de días <= t**.
- Las ventanas de carga terminan en t (incluido): al cierre del día ya se conoce.
- La referencia individual ("lo habitual") usa solo días ANTERIORES a t, para que el
  valor de hoy no se compare consigo mismo.
- Nada se calcula con el histórico completo de la jugadora.

El Gold tiene una fila por día natural y jugadora dentro de su periodo observado, así
que una ventana de N filas equivale a N días.
"""

import numpy as np
import pandas as pd

from src.demo import real_only
from src.utils.config import WELLNESS_VARS

# --- Parámetros de las ventanas (documentados en docs/methodology/features.md) -----
ACUTE_DAYS = 7
CHRONIC_DAYS = 28
CHRONIC_LONG_DAYS = 42
BASELINE_DAYS = 28  # ventana de la referencia individual de bienestar
BASELINE_MIN_REPORTS = 10  # con menos reportes no hay "referencia suficiente"
RECENT_MIN_REPORTS = 3  # mínimo para la media de los últimos 7 días
LOAD_BASELINE_DAYS = 84  # semanas previas con las que se compara la carga semanal
LOAD_BASELINE_MIN_DAYS = 28
# Suelo de la desviación personal: evita que una jugadora que siempre marca lo mismo
# dispare cambios enormes por moverse un punto.
STD_FLOOR = {
    "fatigue": 0.5,
    "mood": 0.5,
    "sleep_quality": 0.5,
    "soreness": 0.5,
    "stress": 0.5,
    "readiness": 1.0,
    "sleep_duration_h": 0.75,
}
LOAD_STD_FLOOR_SHARE = 0.15  # suelo = 15 % de su carga semanal habitual
# El equipo "registró GPS" ese día si al menos estos jugadores reales lo llevan.
TEAM_GPS_MIN_PLAYERS = 3
# Días con carga CONOCIDA necesarios (ver day_state en Gold). Un día sin dato no es 0.
LOAD_MIN_KNOWN_7D_SHOW = 4  # "carga registrada 7 días" se publica (con su cobertura)
LOAD_MIN_KNOWN_7D = 6  # comparaciones (z, ratio 7:28, × referencia, señales)
LOAD_MIN_KNOWN_28D = 21
LOAD_MIN_KNOWN_42D = 32
# Una semana entra en la referencia habitual solo si tiene >= LOAD_MIN_KNOWN_7D días con
# carga conocida y ningún día dentro de un episodio de molestias.


def _rolling(series: pd.Series, keys: pd.Series, window: int, min_periods: int, how: str):
    rolled = series.groupby(keys, sort=False).rolling(window, min_periods=min_periods)
    result = getattr(rolled, how)()
    return result.reset_index(level=0, drop=True)


def _days_since(flag: pd.Series, dates: pd.Series, keys: pd.Series) -> pd.Series:
    """Días desde la última fecha con flag verdadero estrictamente anterior a hoy."""
    last = dates.where(flag).groupby(keys, sort=False).shift(1)
    last = last.groupby(keys, sort=False).ffill()
    return (dates - last).dt.days


def build_features(player_days: pd.DataFrame) -> pd.DataFrame:
    days = player_days.sort_values(["player_id", "date"]).reset_index(drop=True)
    keys = days["player_id"]
    out = days[["player_id", "team_id", "date"]].copy()
    out["days_observed"] = days.groupby("player_id", sort=False).cumcount() + 1

    # ---- Carga (ventanas que terminan hoy) --------------------------------------
    # ``daily_load`` es nula si la carga del día es desconocida (no_data / injured / ill):
    # las ventanas suman solo días conocidos y exigen una cobertura mínima.
    load = days["daily_load"]
    known = load.notna().astype(float)
    out["load_7d_known_days"] = _rolling(known, keys, ACUTE_DAYS, 1, "sum")
    out["load_28d_known_days"] = _rolling(known, keys, CHRONIC_DAYS, 1, "sum")
    out["load_7d_sum"] = _rolling(load, keys, ACUTE_DAYS, LOAD_MIN_KNOWN_7D_SHOW, "sum")
    comparable_7d = out["load_7d_known_days"] >= LOAD_MIN_KNOWN_7D
    out["load_28d_sum"] = _rolling(load, keys, CHRONIC_DAYS, LOAD_MIN_KNOWN_28D, "sum")
    out["atl_7d"] = _rolling(load, keys, ACUTE_DAYS, LOAD_MIN_KNOWN_7D, "mean")
    out["ctl_28d"] = _rolling(load, keys, CHRONIC_DAYS, LOAD_MIN_KNOWN_28D, "mean")
    out["ctl_42d"] = _rolling(load, keys, CHRONIC_LONG_DAYS, LOAD_MIN_KNOWN_42D, "mean")
    # Promedio semanal de los últimos 28 días (media diaria × 7) y ratio 7:28 (agudo:crónico).
    out["load_28d_weekly_mean"] = out["ctl_28d"] * ACUTE_DAYS
    out["acwr"] = (out["atl_7d"] / out["ctl_28d"]).where(out["ctl_28d"] > 0)
    # Desviación poblacional (ddof=0), igual que el dataset.
    std_7d = (
        load.groupby(keys, sort=False)
        .rolling(ACUTE_DAYS, min_periods=LOAD_MIN_KNOWN_7D)
        .std(ddof=0)
        .reset_index(level=0, drop=True)
    )
    out["monotony_7d"] = (out["atl_7d"] / std_7d).where(std_7d > 0)
    out["strain_7d"] = out["load_7d_sum"] * out["monotony_7d"]
    sessions = days["n_sessions"].astype(float)
    out["sessions_7d"] = _rolling(sessions, keys, ACUTE_DAYS, ACUTE_DAYS, "sum")
    out["minutes_7d"] = _rolling(days["session_minutes"], keys, ACUTE_DAYS, ACUTE_DAYS, "sum")
    out["rpe_mean_7d"] = (out["load_7d_sum"] / out["minutes_7d"]).where(out["minutes_7d"] > 0)
    has_session = days["has_session"].astype(bool)
    since_session = _days_since(has_session, days["date"], keys)
    out["days_since_last_session"] = since_session.where(~has_session, 0)

    # Referencia individual de carga semanal ("carga semanal habitual"): sus semanas
    # previas (desplazadas 7 días para no solaparse con la actual), SOLO semanas completas
    # (7 días con carga conocida) y sin días de molestia. Así una lesión, una baja o un
    # periodo sin registros no hunden la referencia.
    in_episode = days["in_injury_episode"].astype(float)
    episode_days_7d = _rolling(in_episode, keys, ACUTE_DAYS, 1, "sum")
    eligible_week = comparable_7d & (episode_days_7d == 0)
    full_weeks = out["load_7d_sum"].where(eligible_week)
    previous_weeks = full_weeks.groupby(keys, sort=False).shift(ACUTE_DAYS)
    out["load_7d_usual_weeks"] = _rolling(
        previous_weeks.notna().astype(float), keys, LOAD_BASELINE_DAYS, 1, "sum"
    )
    out["load_7d_usual"] = _rolling(
        previous_weeks, keys, LOAD_BASELINE_DAYS, LOAD_BASELINE_MIN_DAYS, "mean"
    )
    load_std = _rolling(previous_weeks, keys, LOAD_BASELINE_DAYS, LOAD_BASELINE_MIN_DAYS, "std")
    out["load_7d_usual_std"] = np.maximum(load_std, LOAD_STD_FLOOR_SHARE * out["load_7d_usual"])
    out["load_7d_z"] = (
        (out["load_7d_sum"] - out["load_7d_usual"]) / out["load_7d_usual_std"]
    ).where((out["load_7d_usual_std"] > 0) & comparable_7d)
    out["load_7d_vs_usual_ratio"] = (out["load_7d_sum"] / out["load_7d_usual"]).where(
        comparable_7d & (out["load_7d_usual"] > 0)
    )

    # ---- Bienestar ---------------------------------------------------------------
    for variable in WELLNESS_VARS:
        value = days[variable]
        # Referencia: reportes reales de días previos (los no reportados no cuentan como 0)
        # y fuera de episodios de molestias, para que "lo habitual" sea su estado normal.
        baseline_value = value.where(~days["in_injury_episode"].astype(bool))
        previous = baseline_value.groupby(keys, sort=False).shift(1)  # excluye hoy
        usual = _rolling(previous, keys, BASELINE_DAYS, BASELINE_MIN_REPORTS, "mean")
        spread = _rolling(previous, keys, BASELINE_DAYS, BASELINE_MIN_REPORTS, "std")
        spread = np.maximum(spread, STD_FLOOR[variable])
        out[f"{variable}_usual"] = usual
        out[f"{variable}_usual_std"] = spread
        out[f"{variable}_z"] = (value - usual) / spread
        out[f"{variable}_7d_mean"] = _rolling(value, keys, ACUTE_DAYS, RECENT_MIN_REPORTS, "mean")
        # Tendencia personal: media de la última semana frente a su valor habitual.
        out[f"{variable}_7d_vs_usual"] = out[f"{variable}_7d_mean"] - usual

    # ---- Carga externa (GPS) ----------------------------------------------------------
    # Misma regla que la carga interna (iteración final): un día cuenta si el jugador tiene
    # registro GPS (su valor) o si su EQUIPO no registró GPS ese día (< 3 jugadores reales:
    # no hubo sesión de campo con seguimiento → 0 de carga externa medida). Si el equipo sí
    # registró y él no, el día es DESCONOCIDO (no jugó, no llevó el dispositivo, molestia…):
    # no suma 0. Las sumas de 7 días exigen LOAD_MIN_KNOWN_7D días conocidos; fuera de
    # cobertura (sin GPS propio en 28 días) todo es nulo.
    if "has_gps" in days:
        has_gps = days["has_gps"].astype(bool)
        team_gps = (
            real_only(days[["player_id", "team_id", "date"]].assign(g=has_gps.astype(int)))
            .groupby(["team_id", "date"])["g"]
            .sum()
        )
        team_tracked = (
            days[["team_id", "date"]]
            .merge(team_gps.rename("tracked").reset_index(), on=["team_id", "date"], how="left")[
                "tracked"
            ]
            .fillna(0)
            .to_numpy()
        )
        rest = pd.Series(team_tracked < TEAM_GPS_MIN_PLAYERS, index=days.index)
        covered = _rolling(has_gps.astype(float), keys, CHRONIC_DAYS, 1, "sum") > 0
        known = (has_gps | rest).astype(float)
        out["gps_known_days_7d"] = _rolling(known, keys, ACUTE_DAYS, 1, "sum").where(covered)

        def gps_value(column: str) -> pd.Series:
            return days[column].where(has_gps, np.where(rest, 0.0, np.nan)).astype(float)

        for column, name in (
            ("total_distance_m", "distance_7d_sum"),
            ("hsr_distance_m", "hsr_7d_sum"),
            ("sprint_distance_m", "sprint_7d_sum"),
        ):
            out[name] = _rolling(
                gps_value(column), keys, ACUTE_DAYS, LOAD_MIN_KNOWN_7D, "sum"
            ).where(covered)
        accdec = (days["accelerations"].fillna(0) + days["decelerations"].fillna(0)).astype(float)
        accdec = accdec.where(has_gps, np.where(rest, 0.0, np.nan))
        out["accdec_7d_sum"] = _rolling(accdec, keys, ACUTE_DAYS, LOAD_MIN_KNOWN_7D, "sum").where(
            covered
        )
        out["max_speed_28d"] = _rolling(days["max_speed_kmh"], keys, CHRONIC_DAYS, 1, "max")
        out["gps_days_7d"] = _rolling(has_gps.astype(float), keys, ACUTE_DAYS, 1, "sum").where(
            covered
        )
        hsr_28 = _rolling(
            gps_value("hsr_distance_m"), keys, CHRONIC_DAYS, LOAD_MIN_KNOWN_28D, "sum"
        )
        # Alta velocidad reciente frente a su media semanal de las últimas 4 semanas.
        out["hsr_acwr"] = (out["hsr_7d_sum"] / (hsr_28 / 4)).where(covered & (hsr_28 > 0))
        # Alta velocidad semanal frente a SUS semanas previas completas (como load_7d_z).
        previous_hsr = out["hsr_7d_sum"].groupby(keys, sort=False).shift(ACUTE_DAYS)
        hsr_usual = _rolling(previous_hsr, keys, LOAD_BASELINE_DAYS, LOAD_BASELINE_MIN_DAYS, "mean")
        hsr_std = _rolling(previous_hsr, keys, LOAD_BASELINE_DAYS, LOAD_BASELINE_MIN_DAYS, "std")
        hsr_std = np.maximum(hsr_std, LOAD_STD_FLOOR_SHARE * hsr_usual)
        out["hsr_7d_z"] = ((out["hsr_7d_sum"] - hsr_usual) / hsr_std).where(hsr_std > 0)

    # ---- Adherencia al cuestionario ------------------------------------------------
    reported = days["wellness_reported"].astype(float)
    out["wellness_missing_7d"] = 1 - _rolling(reported, keys, ACUTE_DAYS, ACUTE_DAYS, "mean")
    out["wellness_reports_28d"] = _rolling(reported, keys, CHRONIC_DAYS, 1, "sum")
    # Registros completados / esperados en los últimos 7 días (esperados = días que lleva
    # en el sistema, máximo 7). Es lo que el staff lee como "6 de 7 días".
    out["questionnaire_completed_7d"] = _rolling(reported, keys, ACUTE_DAYS, 1, "sum")
    out["questionnaire_expected_7d"] = np.minimum(out["days_observed"], ACUTE_DAYS).astype(float)
    out["questionnaire_completion_rate_7d"] = (
        out["questionnaire_completed_7d"] / out["questionnaire_expected_7d"]
    )

    # ---- Historial de lesiones (solo lo ocurrido ANTES de hoy) -----------------------
    onset = days["injury_onset"].astype(int)
    out["past_injury_count"] = (
        onset.groupby(keys, sort=False).cumsum() - onset
    )  # episodios iniciados antes de hoy
    in_episode = days["in_injury_episode"].astype(bool)
    out["days_since_last_injury"] = _days_since(in_episode, days["date"], keys)
    previous_episode_day = in_episode.astype(float).groupby(keys, sort=False).shift(1)
    out["injury_days_28d"] = _rolling(previous_episode_day, keys, CHRONIC_DAYS, 1, "sum").fillna(0)
    return out


FEATURE_GROUPS = {
    "carga": [
        "load_7d_sum",
        "load_28d_sum",
        "atl_7d",
        "ctl_28d",
        "ctl_42d",
        "acwr",
        "monotony_7d",
        "strain_7d",
        "sessions_7d",
        "minutes_7d",
        "rpe_mean_7d",
        "days_since_last_session",
        "load_7d_usual",
        "load_7d_usual_std",
        "load_7d_usual_weeks",
        "load_7d_known_days",
        "load_28d_known_days",
        "load_28d_weekly_mean",
        "load_7d_vs_usual_ratio",
        "load_7d_z",
    ],
    "bienestar": [
        f"{variable}_{suffix}"
        for variable in WELLNESS_VARS
        for suffix in ("usual", "usual_std", "z", "7d_mean", "7d_vs_usual")
    ],
    "gps": [
        "distance_7d_sum",
        "hsr_7d_sum",
        "sprint_7d_sum",
        "accdec_7d_sum",
        "max_speed_28d",
        "gps_days_7d",
        "gps_known_days_7d",
        "hsr_acwr",
        "hsr_7d_z",
    ],
    "adherencia": [
        "wellness_missing_7d",
        "wellness_reports_28d",
        "questionnaire_completed_7d",
        "questionnaire_expected_7d",
        "questionnaire_completion_rate_7d",
    ],
    "historial": ["past_injury_count", "days_since_last_injury", "injury_days_28d"],
}
FEATURE_COLUMNS = [name for group in FEATURE_GROUPS.values() for name in group]


def team_reference_bands(features: pd.DataFrame) -> dict:
    """Zonas de referencia de carga de cada equipo: P75 ("alta") y P90 ("muy alta").

    Son contexto para planificar la carga, NO un umbral de riesgo: en SoccerMon la carga
    alta no se asocia a más molestias (docs/methodology/umbrales_fisio.md). Se calculan
    con toda la temporada observada del equipo, como haría un club con su histórico.
    """
    out: dict = {}
    for team, group in real_only(features).groupby("team_id"):
        out[str(team)] = {
            metric: {
                "p75": round(float(group[metric].quantile(0.75)), 2),
                "p90": round(float(group[metric].quantile(0.90)), 2),
            }
            for metric in ("load_7d_sum", "acwr", "monotony_7d")
            if group[metric].notna().any()
        }
    return out
