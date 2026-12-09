"""Gold: tabla jugadora-día limpia e integrada (sin features de experimento).

Tablas Gold
-----------
player_days      una fila por jugadora y día dentro de su periodo observado
player_sessions  una fila por sesión válida (para el detalle de carga)
injury_episodes  una fila por episodio (reportes de la misma jugadora agrupados)
players          jugadoras con su periodo observado

Decisión clave: el *periodo observado* de una jugadora va de su primer a su último
registro de cualquier tipo. Fuera de él no hay filas (no sabemos si estaba en el club).
Dentro de él, cada día tiene un **estado** (``day_state``) que dice qué sabemos de él:

    match       sesión registrada en un día de partido (del equipo o reportado por él)
    training    sesión registrada
    injured     sin sesión y dentro de un episodio de molestias reportado
    ill         sin sesión y con enfermedad reportada
    team_rest   sin sesión y el equipo tampoco registró sesiones (< 3 jugadores): descanso
                probable del equipo
    no_data     sin sesión mientras el equipo sí entrenaba, sin otra información

Regla: SIN DATO ≠ DESCANSO ≠ CARGA 0 ≠ LESIÓN. ``daily_load`` solo vale 0 en
``team_rest``. En ``no_data``, ``injured`` e ``ill`` la carga es **desconocida** (nula):
el jugador pudo no entrenar, entrenar sin registrarlo o hacer otro trabajo.
"""

import pandas as pd

from src.demo import VALIDATION_CODES, is_demo_player, real_only
from src.utils.config import (
    EPISODE_GAP_DAYS,
    ONSET_MIN_HISTORY_DAYS,
    SEVERITY_ORDER,
    WELLNESS_VARS,
)

# Un día es de entrenamiento del equipo si al menos estos jugadores registran sesión.
TEAM_SESSION_MIN_PLAYERS = 3
DAY_STATES = ("match", "training", "injured", "ill", "team_rest", "no_data")
# Estados en los que la carga del día es conocida (para sumas y referencias).
LOAD_KNOWN_STATES = ("match", "training", "team_rest")

GAME_COLUMNS = ["team_performance", "offensive_performance", "defensive_performance"]
# Métricas objetivas por jugador-día (Silver ``gps``). Nulas si no hubo registro GPS.
GPS_METRICS = [
    "gps_active_min",
    "total_distance_m",
    "distance_per_min",
    "avg_speed_kmh",
    "max_speed_kmh",
    "hsr_distance_m",
    "sprint_distance_m",
    "sprint_count",
    "accelerations",
    "decelerations",
    "hr_mean",
    "hr_max",
]


def _with_gps_players(players: pd.DataFrame, gps: pd.DataFrame) -> pd.DataFrame:
    """Añade los jugadores que solo tienen GPS, sin renumerar a los existentes.

    Los nuevos reciben códigos a continuación del último de su equipo, ordenados por AÑO
    de primera aparición y luego por id: añadir un año nuevo (p. ej. GPS 2021) no cambia
    los códigos de los jugadores de años anteriores.
    """
    if gps.empty:
        return players
    first_year = pd.to_datetime(gps["date"]).dt.year.groupby(gps["player_id"]).min()
    new_ids = sorted(
        set(gps["player_id"]) - set(players["player_id"]),
        key=lambda pid: (int(first_year[pid]), pid),
    )
    if not new_ids:
        return players
    new = pd.DataFrame({"player_id": new_ids})
    new["team_id"] = new["player_id"].str.extract(r"^Team([^-]+)-")[0]
    names = players.drop_duplicates("team_id").set_index("team_id")["team_name"]
    new["team_name"] = [names.get(team, f"Equipo {team}") for team in new["team_id"]]
    real = real_only(players)
    last = real["player_code"].str[len("A") :].astype(int).groupby(real["team_id"]).max()
    # Los códigos reservados a los perfiles de validación no se reutilizan.
    counters, codes = {team: int(number) for team, number in last.items()}, []
    for team in new["team_id"]:
        counters[team] = counters.get(team, 0) + 1
        while f"{team}{counters[team]:02d}" in VALIDATION_CODES.values():
            counters[team] += 1
        codes.append(f"{team}{counters[team]:02d}")
    new["player_code"] = codes
    new["is_synthetic"] = new["player_id"].map(is_demo_player)
    return pd.concat([players, new], ignore_index=True)


def _extended_team_names(players: pd.DataFrame, gps: pd.DataFrame) -> pd.DataFrame:
    """Equipos con datos objetivos: "Equipo A · extendido (GPS 2020)"."""
    if gps.empty:
        return players
    players = players.copy()
    gps_teams = gps.merge(players[["player_id", "team_id"]], on="player_id")
    years = gps_teams.groupby("team_id")["date"].agg(lambda d: sorted(set(d.dt.year)))
    for team, team_years in years.items():
        label = (
            "–".join(str(year) for year in (team_years[0], team_years[-1]) if year)
            if len(team_years) > 1
            else str(team_years[0])
        )
        mask = players["team_id"] == team
        base = players.loc[mask, "team_name"].iloc[0]
        players.loc[mask, "team_name"] = f"{base} · extendido (GPS {label})"
    return players


def _observation_windows(silver: dict[str, pd.DataFrame]) -> pd.DataFrame:
    sources = ["sessions", "wellness", "injury_reports", "illness_reports", "game_performance"]
    if "gps" in silver:
        sources.append("gps")
    dated = pd.concat([silver[name][["player_id", "date"]] for name in sources])
    return dated.groupby("player_id")["date"].agg(first_date="min", last_date="max").reset_index()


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
    days["episode_number"] = (
        (gap.isna() | (gap > EPISODE_GAP_DAYS)).groupby(days["player_id"]).cumsum()
    )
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
    gps = silver.get("gps", pd.DataFrame(columns=["player_id", "date", *GPS_METRICS]))
    players = _extended_team_names(_with_gps_players(silver["players"], gps), gps)
    windows = _observation_windows(silver)
    # Para decidir si el inicio de un episodio se observó cuenta solo la actividad
    # subjetiva: las molestias se reportan en el cuestionario, no en el GPS.
    subjective = _observation_windows({k: v for k, v in silver.items() if k != "gps"})
    episodes = build_injury_episodes(silver["injury_reports"], players, subjective)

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
    days = days.merge(daily_reports.drop(columns="_rank"), on=["player_id", "date"], how="left")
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

    days = days.merge(
        gps[["player_id", "date", *GPS_METRICS]], on=["player_id", "date"], how="left"
    )
    days["has_gps"] = days["total_distance_m"].notna()
    days = add_day_state(days)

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
        "team_sessions",
        "day_state",
        "load_known",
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
        "has_gps",
        *GPS_METRICS,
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
            gps_days=("has_gps", "sum"),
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


def add_day_state(days: pd.DataFrame) -> pd.DataFrame:
    """Estado del día (ver docstring del módulo). Nunca inventa: sin información → no_data."""
    days = days.copy()
    # Solo jugadores reales: los perfiles de validación no cambian el estado de nadie.
    team = (
        real_only(days)
        .groupby(["team_id", "date"])["has_session"]
        .sum()
        .rename("team_sessions")
        .reset_index()
    )
    days = days.drop(columns="team_sessions", errors="ignore").merge(
        team, on=["team_id", "date"], how="left"
    )
    days["team_sessions"] = days["team_sessions"].fillna(0).astype(int)
    session = days["has_session"].astype(bool)
    state = pd.Series("no_data", index=days.index, dtype=object)
    state[~session & (days["team_sessions"] < TEAM_SESSION_MIN_PLAYERS)] = "team_rest"
    state[~session & days["illness_reported"].astype(bool)] = "ill"
    state[~session & days["in_injury_episode"].astype(bool)] = "injured"
    state[session] = "training"
    # Sesión en un día de partido del equipo o con partido reportado por el jugador.
    match = days["match_reported"].astype(bool) | days["team_match_day"].astype(bool)
    state[session & match] = "match"
    days["day_state"] = state
    days["load_known"] = state.isin(LOAD_KNOWN_STATES)
    # Carga desconocida = nula (no 0). En team_rest, 0 es un dato.
    days["daily_load"] = days["daily_load"].where(days["load_known"])
    return days


# Diccionario de datos del Gold player_days: (columna, tipo, unidad/escala, descripción, nulos).
PLAYER_DAYS_DICTIONARY = [
    ("player_id", "texto", "-", "Identificador anonimizado de la jugadora (TeamX-uuid).", "No"),
    ("team_id", "texto", "A | B", "Equipo de la jugadora.", "No"),
    ("date", "fecha", "ISO", "Día natural.", "No"),
    (
        "daily_load",
        "número",
        "UA (sRPE)",
        "Carga del día = suma de RPE x minutos de sus sesiones. 0 solo en descanso del "
        "equipo (team_rest).",
        "Sí: carga desconocida (no_data, injured, ill)",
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
    (
        "team_sessions",
        "entero",
        "jugadores",
        "Jugadores del equipo con sesión registrada ese día.",
        "No",
    ),
    (
        "day_state",
        "texto",
        "match | training | injured | ill | team_rest | no_data",
        "Qué sabemos del día. no_data = sin sesión mientras el equipo entrenaba.",
        "No",
    ),
    (
        "load_known",
        "booleano",
        "-",
        "La carga del día es conocida (sesión registrada o descanso del equipo).",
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
    ("has_gps", "booleano", "-", "Hay registro GPS (STATSports) ese día.", "No"),
    (
        "gps_active_min",
        "número",
        "min",
        "Minutos entre el primer y el último movimiento (> 1 m/s).",
        "Sí: sin GPS",
    ),
    (
        "total_distance_m",
        "número",
        "m",
        "Distancia total (velocidad GPS × tiempo, 10 Hz).",
        "Sí: sin GPS",
    ),
    ("distance_per_min", "número", "m/min", "Distancia total / minutos activos.", "Sí: sin GPS"),
    ("avg_speed_kmh", "número", "km/h", "Velocidad media en movimiento.", "Sí: sin GPS"),
    (
        "max_speed_kmh",
        "número",
        "km/h",
        "Velocidad máxima (velocidades > 36 km/h se descartan).",
        "Sí: sin GPS",
    ),
    ("hsr_distance_m", "número", "m", "Distancia a alta velocidad (≥ 18 km/h).", "Sí: sin GPS"),
    ("sprint_distance_m", "número", "m", "Distancia en sprint (≥ 22,5 km/h).", "Sí: sin GPS"),
    ("sprint_count", "entero", "esfuerzos", "Sprints de al menos 0,5 s.", "Sí: sin GPS"),
    (
        "accelerations",
        "entero",
        "esfuerzos",
        "Aceleraciones > 2 m/s² de al menos 0,5 s.",
        "Sí: sin GPS",
    ),
    (
        "decelerations",
        "entero",
        "esfuerzos",
        "Deceleraciones < -2 m/s² de al menos 0,5 s.",
        "Sí: sin GPS",
    ),
    (
        "hr_mean",
        "número",
        "lpm",
        "Frecuencia cardiaca media (si hay banda; valores constantes = nulo).",
        "Sí",
    ),
    ("hr_max", "número", "lpm", "Frecuencia cardiaca máxima.", "Sí"),
]


def data_dictionary() -> pd.DataFrame:
    return pd.DataFrame(
        PLAYER_DAYS_DICTIONARY, columns=["column", "type", "unit", "description", "nullable"]
    )
