"""Gold: tabla jugadora-día limpia e integrada (sin features de experimento).

Tablas Gold
-----------
player_days      una fila por jugadora y día dentro de su periodo observado
player_sessions  una fila por sesión válida (para el detalle de carga)
injury_episodes  una fila por episodio (reportes de la misma jugadora agrupados)
players          jugadoras con su periodo observado

Decisión clave: el *periodo observado* de una jugadora va de su primer a su último
registro de cualquier tipo. Fuera de él no hay filas (no sabemos si estaba en el club).
Dentro de él, un día sin sesión tiene carga 0 y ``has_session = False``.
"""

import pandas as pd

from src.utils.config import (
    EPISODE_GAP_DAYS,
    ONSET_MIN_HISTORY_DAYS,
    SEVERITY_ORDER,
    WELLNESS_VARS,
)

GAME_COLUMNS = ["team_performance", "offensive_performance", "defensive_performance"]


def _observation_windows(silver: dict[str, pd.DataFrame]) -> pd.DataFrame:
    dated = pd.concat(
        [
            silver[name][["player_id", "date"]]
            for name in (
                "sessions",
                "wellness",
                "injury_reports",
                "illness_reports",
                "game_performance",
            )
        ]
    )
    return (
        dated.groupby("player_id")["date"]
        .agg(first_date="min", last_date="max")
        .reset_index()
    )


def _grid(windows: pd.DataFrame) -> pd.DataFrame:
    frames = [
        pd.DataFrame(
            {"player_id": row.player_id, "date": pd.date_range(row.first_date, row.last_date)}
        )
        for row in windows.itertuples()
    ]
    return pd.concat(frames, ignore_index=True)


def _daily_load(sessions: pd.DataFrame) -> pd.DataFrame:
    daily = (
        sessions.groupby(["player_id", "date"])
        .agg(
            daily_load=("srpe", "sum"),
            n_sessions=("srpe", "size"),
            session_minutes=("duration_min", "sum"),
            rpe_max=("rpe", "max"),
        )
        .reset_index()
    )
    # RPE medio del día ponderado por duración = carga / minutos.
    daily["rpe_mean"] = daily["daily_load"] / daily["session_minutes"]
    return daily


def build_injury_episodes(
    reports: pd.DataFrame, players: pd.DataFrame, windows: pd.DataFrame
) -> pd.DataFrame:
    """Agrupa reportes diarios en episodios por jugadora (cualquier zona corporal).

    Un episodio nuevo empieza cuando pasan más de ``EPISODE_GAP_DAYS`` días desde el
    reporte anterior de la misma jugadora. ``end_date`` es el último reporte: el dataset
    no indica cuándo se resolvió realmente.
    """
    columns = [
        "episode_id",
        "player_id",
        "start_date",
        "end_date",
        "duration_days",
        "n_report_days",
        "body_areas",
        "max_severity",
        "onset_observed",
    ]
    if reports.empty:
        return pd.DataFrame(columns=columns)
    days = reports[["player_id", "date"]].drop_duplicates().sort_values(["player_id", "date"])
    gap = days.groupby("player_id")["date"].diff().dt.days
    days["episode_number"] = (gap.isna() | (gap > EPISODE_GAP_DAYS)).groupby(
        days["player_id"]
    ).cumsum()
    detail = reports.merge(days, on=["player_id", "date"])
    detail["_rank"] = detail["severity"].map(SEVERITY_ORDER)
    rank_to_severity = {rank: name for name, rank in SEVERITY_ORDER.items()}
    episodes = (
        detail.groupby(["player_id", "episode_number"])
        .agg(
            start_date=("date", "min"),
            end_date=("date", "max"),
            n_report_days=("date", "nunique"),
            body_areas=("body_area", lambda areas: ";".join(sorted(set(areas)))),
            _rank=("_rank", "max"),
        )
        .reset_index()
    )
    episodes["max_severity"] = episodes["_rank"].map(rank_to_severity)
    episodes["duration_days"] = (episodes["end_date"] - episodes["start_date"]).dt.days + 1
    episodes = episodes.merge(players[["player_id", "player_code"]], on="player_id").merge(
        windows[["player_id", "first_date"]], on="player_id"
    )
    episodes["episode_id"] = (
        episodes["player_code"] + "-E" + episodes["episode_number"].astype(str).str.zfill(2)
    )
    history_days = (episodes["start_date"] - episodes["first_date"]).dt.days
    episodes["onset_observed"] = history_days >= ONSET_MIN_HISTORY_DAYS
    return episodes.sort_values(["player_id", "start_date"]).reset_index(drop=True)[columns]


def _episode_days(episodes: pd.DataFrame) -> pd.DataFrame:
    frames = [
        pd.DataFrame(
            {
                "player_id": row.player_id,
                "date": pd.date_range(row.start_date, row.end_date),
                "injury_episode_id": row.episode_id,
            }
        )
        for row in episodes.itertuples()
    ]
    if not frames:
        return pd.DataFrame(columns=["player_id", "date", "injury_episode_id"])
    return pd.concat(frames, ignore_index=True)


def build_gold(silver: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    players = silver["players"]
    windows = _observation_windows(silver)
    episodes = build_injury_episodes(silver["injury_reports"], players, windows)

    days = _grid(windows).merge(players[["player_id", "team_id"]], on="player_id")
    days = days.merge(_daily_load(silver["sessions"]), on=["player_id", "date"], how="left")
    days["has_session"] = days["n_sessions"].notna()
    for column in ("daily_load", "n_sessions", "session_minutes"):
        days[column] = days[column].fillna(0)
    days["n_sessions"] = days["n_sessions"].astype(int)

    days = days.merge(silver["wellness"], on=["player_id", "date"], how="left")
    days["wellness_reported"] = days[WELLNESS_VARS].notna().any(axis=1)

    reports = silver["injury_reports"].copy()
    reports["_rank"] = reports["severity"].map(SEVERITY_ORDER)
    daily_reports = (
        reports.groupby(["player_id", "date"])
        .agg(
            injury_areas=("body_area", lambda areas: ";".join(sorted(areas))),
            _rank=("_rank", "max"),
        )
        .reset_index()
    )
    daily_reports["injury_max_severity"] = daily_reports["_rank"].map(
        {rank: name for name, rank in SEVERITY_ORDER.items()}
    )
    days = days.merge(
        daily_reports.drop(columns="_rank"), on=["player_id", "date"], how="left"
    )
    days["injury_reported"] = days["injury_areas"].notna()

    days = days.merge(_episode_days(episodes), on=["player_id", "date"], how="left")
    days["in_injury_episode"] = days["injury_episode_id"].notna()
    onsets = episodes[["player_id", "start_date"]].rename(columns={"start_date": "date"})
    onsets["injury_onset"] = True
    days = days.merge(onsets, on=["player_id", "date"], how="left")
    days["injury_onset"] = days["injury_onset"].eq(True)

    illness = silver["illness_reports"].rename(columns={"symptoms": "illness_symptoms"})
    days = days.merge(illness, on=["player_id", "date"], how="left")
    days["illness_reported"] = days["illness_symptoms"].notna()

    days = days.merge(silver["game_performance"], on=["player_id", "date"], how="left")
    days["match_reported"] = days[GAME_COLUMNS].notna().any(axis=1)
    # Día de partido del equipo: al menos una jugadora del equipo reportó partido.
    team_matches = days.loc[days["match_reported"], ["team_id", "date"]].drop_duplicates()
    team_matches["team_match_day"] = True
    days = days.merge(team_matches, on=["team_id", "date"], how="left")
    days["team_match_day"] = days["team_match_day"].eq(True)

    ordered = [
        "player_id",
        "team_id",
        "date",
        "daily_load",
        "n_sessions",
        "session_minutes",
        "rpe_mean",
        "rpe_max",
        "has_session",
        *WELLNESS_VARS,
        "wellness_reported",
        "injury_reported",
        "injury_areas",
        "injury_max_severity",
        "injury_episode_id",
        "in_injury_episode",
        "injury_onset",
        "illness_reported",
        "illness_symptoms",
        "match_reported",
        *GAME_COLUMNS,
        "team_match_day",
    ]
    days = days[ordered].sort_values(["player_id", "date"]).reset_index(drop=True)
    if days.duplicated(["player_id", "date"]).any():
        raise ValueError("Gold player_days debe tener una única fila por jugadora y día")

    summary = (
        days.groupby("player_id")
        .agg(
            observed_days=("date", "size"),
            session_days=("has_session", "sum"),
            wellness_days=("wellness_reported", "sum"),
        )
        .reset_index()
    )
    gold_players = players.merge(windows, on="player_id").merge(summary, on="player_id")
    gold_players["wellness_adherence"] = (
        gold_players["wellness_days"] / gold_players["observed_days"]
    ).round(3)

    sessions = silver["sessions"].merge(players[["player_id", "team_id"]], on="player_id")
    return {
        "players": gold_players,
        "player_days": days,
        "player_sessions": sessions,
        "injury_episodes": episodes,
    }


# Diccionario de datos del Gold player_days: (columna, tipo, unidad/escala, descripción, nulos).
PLAYER_DAYS_DICTIONARY = [
    ("player_id", "texto", "-", "Identificador anonimizado de la jugadora (TeamX-uuid).", "No"),
    ("team_id", "texto", "A | B", "Equipo de la jugadora.", "No"),
    ("date", "fecha", "ISO", "Día natural.", "No"),
    (
        "daily_load",
        "número",
        "UA (sRPE)",
        "Carga del día = suma de RPE x minutos de sus sesiones. 0 si no hay sesión.",
        "No",
    ),
    ("n_sessions", "entero", "sesiones", "Número de sesiones reportadas ese día.", "No"),
    ("session_minutes", "número", "min", "Minutos totales de sesión del día.", "No"),
    (
        "rpe_mean",
        "número",
        "1-10",
        "RPE medio del día ponderado por duración.",
        "Sí: días sin sesión",
    ),
    ("rpe_max", "número", "1-10", "RPE más alto del día.", "Sí: días sin sesión"),
    (
        "has_session",
        "booleano",
        "-",
        "Hay al menos una sesión reportada. Falso = descanso o sesión no reportada.",
        "No",
    ),
    ("fatigue", "número", "1-5 (5 = muy fresca)", "Fatiga percibida.", "Sí: no reportó"),
    ("mood", "número", "1-5 (5 = muy buen ánimo)", "Estado de ánimo.", "Sí: no reportó"),
    (
        "readiness",
        "número",
        "1-10 (10 = lista)",
        "Disposición para entrenar.",
        "Sí: no reportó",
    ),
    (
        "sleep_duration_h",
        "número",
        "horas",
        "Horas de sueño (3-14 h; fuera de rango se anula).",
        "Sí",
    ),
    ("sleep_quality", "número", "1-5 (5 = muy buena)", "Calidad del sueño.", "Sí: no reportó"),
    (
        "soreness",
        "número",
        "1-5 (5 = sin dolor)",
        "Dolor muscular percibido.",
        "Sí: no reportó",
    ),
    ("stress", "número", "1-5 (5 = relajada)", "Estrés percibido.", "Sí: no reportó"),
    ("wellness_reported", "booleano", "-", "Respondió al cuestionario de bienestar.", "No"),
    ("injury_reported", "booleano", "-", "Reportó dolor/lesión ese día (autorreporte).", "No"),
    (
        "injury_areas",
        "texto",
        "zonas separadas por ;",
        "Zonas corporales reportadas ese día.",
        "Sí: sin reporte",
    ),
    (
        "injury_max_severity",
        "texto",
        "minor | major",
        "Mayor severidad reportada ese día (dolor leve / importante).",
        "Sí: sin reporte",
    ),
    (
        "injury_episode_id",
        "texto",
        "-",
        "Episodio al que pertenece el día (entre primer y último reporte).",
        "Sí: fuera de episodio",
    ),
    ("in_injury_episode", "booleano", "-", "El día está dentro de un episodio.", "No"),
    ("injury_onset", "booleano", "-", "Primer día de un episodio.", "No"),
    ("illness_reported", "booleano", "-", "Reportó síntomas de enfermedad.", "No"),
    (
        "illness_symptoms",
        "texto",
        "síntomas separados por ;",
        "Síntomas reportados.",
        "Sí: sin reporte",
    ),
    ("match_reported", "booleano", "-", "La jugadora valoró un partido ese día.", "No"),
    (
        "team_performance",
        "número",
        "1-10",
        "Valoración del rendimiento del equipo en el partido.",
        "Sí: sin partido",
    ),
    (
        "offensive_performance",
        "número",
        "1-10",
        "Valoración del rendimiento ofensivo propio.",
        "Sí: sin partido",
    ),
    (
        "defensive_performance",
        "número",
        "1-10",
        "Valoración del rendimiento defensivo propio.",
        "Sí: sin partido",
    ),
    (
        "team_match_day",
        "booleano",
        "-",
        "Alguna jugadora del equipo reportó partido ese día.",
        "No",
    ),
]


def data_dictionary() -> pd.DataFrame:
    return pd.DataFrame(
        PLAYER_DAYS_DICTIONARY, columns=["column", "type", "unit", "description", "nullable"]
    )
