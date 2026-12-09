"""Perfiles de validación: datos longitudinales sintéticos en formato SoccerMon.

Los genera el pipeline normal (``python -m pipeline.run``), no hay modo aparte:
1. Se parte del Bronze REAL (que no se toca) y en ``data/validation`` se escribe una copia
   con cuatro perfiles añadidos: CSV anchos, ``session.json`` e ``injury.csv``.
2. Su GPS crudo sintético (velocidad a 10 Hz) va en zips con la estructura de SoccerMon y
   solo en días en los que su equipo real tiene GPS.
3. Todo pasa por el mismo camino: Silver → Gold → features → señales → alertas → modelos
   aprobados → API → app. Nada se marca a mano.

Cada perfil llega a su situación de interés en ``peak``: la fecha en la que la app abre por
defecto su equipo. Las respuestas están SOLO en docs/product/physio_validation_scenarios.md.
"""

import hashlib
import io
import json
import shutil
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from src.demo import VALIDATION_CODES
from src.utils.config import WELLNESS_FILES

# Día de interés de cada equipo = fecha con la que abre la app (A: último día con datos; B:
# último día con respuestas suficientes). El Equipo A no tiene GPS en diciembre de 2021.
PEAK = {"A": pd.Timestamp("2021-12-31"), "B": pd.Timestamp("2021-11-09")}
END = {"A": pd.Timestamp("2021-12-31"), "B": pd.Timestamp("2021-11-15")}
HISTORY_DAYS = 164
TEAM_GPS_MIN_PLAYERS = 3
DATE_FORMAT = "%d.%m.%Y"

WELLNESS_BASE = {
    "fatigue": 3.3,
    "mood": 3.6,
    "readiness": 7.0,
    "sleep_duration_h": 8.0,
    "sleep_quality": 3.5,
    "soreness": 3.3,
    "stress": 3.4,
}
NOISE = {"readiness": 0.7, "sleep_duration_h": 0.45}
BOUNDS = {"readiness": (1, 10), "sleep_duration_h": (5, 11)}


@dataclass
class Scenario:
    code: str  # código visible (src.demo.VALIDATION_CODES)
    team: str
    seed: int
    wellness: dict[str, float] = field(default_factory=dict)  # desplazamiento de la base
    minutes: float = 75.0
    rpe: float = 5.0
    gps_intensity: float = 1.0

    @property
    def player_id(self) -> str:
        return next(pid for pid, code in VALIDATION_CODES.items() if code == self.code)

    @property
    def peak(self) -> pd.Timestamp:
        return PEAK[self.team]


def ramp(t: int, start: int, end: int) -> float:
    """0 antes de ``start``, 1 desde ``end`` (días relativos a ``peak``), lineal entre medias."""
    if t <= start:
        return 0.0
    if t >= end:
        return 1.0
    return (t - start) / (end - start)


SCENARIOS = [
    Scenario("A41", "A", 101),
    Scenario(
        "A42",
        "A",
        102,
        wellness={"fatigue": 0.6, "soreness": 0.6, "sleep_quality": 0.5, "readiness": 1.4},
        minutes=95.0,
        rpe=6.4,
        gps_intensity=1.35,
    ),
    Scenario("B39", "B", 201),
    Scenario("B40", "B", 202),
]


def daily_plan(s: Scenario, t: int) -> dict:
    """Modificadores del día t (días relativos a ``peak``) para cada escenario.

    Devuelve multiplicadores de minutos, +RPE, intensidad GPS, desplazamientos de bienestar,
    si hay sesión doble y si el jugador reporta molestia ese día.
    """
    plan = {"minutes": 1.0, "rpe": 0.0, "gps": 1.0, "double": False, "wellness": {}, "injury": None}
    if s.code == "A41":
        load = ramp(t, -21, 0)
        plan.update(minutes=1 + 0.45 * load, rpe=2.2 * load, gps=1 + 0.8 * load)
        plan["double"] = t > -12 and t % 3 == 0
        plan["wellness"] = {
            "fatigue": -0.9 * ramp(t, -10, 0),
            "sleep_quality": -0.7 * ramp(t, -7, 0),
            "readiness": -0.6 * ramp(t, -7, 0),
        }
    elif s.code == "A42":
        plan.update(minutes=1 + 0.12 * ramp(t, -6, -2), gps=1 + 0.12 * ramp(t, -6, -2))
    elif s.code == "B39":
        bad = ramp(t, -12, 0)
        plan["wellness"] = {
            "fatigue": -1.4 * bad,
            "sleep_quality": -1.3 * bad,
            "sleep_duration_h": -1.3 * bad,
            "soreness": -1.6 * bad,
            "readiness": -2.8 * bad,
            "mood": -0.5 * bad,
        }
    elif s.code == "B40":
        load = ramp(t, -21, -1)
        bad = ramp(t, -10, 0)
        plan.update(minutes=1 + 0.35 * load, rpe=1.6 * load, gps=1 + 0.9 * load)
        plan["wellness"] = {
            "soreness": -1.4 * bad,
            "fatigue": -1.1 * bad,
            "sleep_quality": -0.9 * bad,
            "readiness": -2.2 * bad,
        }
        if t >= 2:
            plan["injury"] = "major" if t <= 4 else "minor"
    return plan


def _rng(s: Scenario) -> np.random.Generator:
    return np.random.default_rng(s.seed)


def _team_calendar(gold_days: pd.DataFrame, team: str) -> tuple[set, set, set]:
    """Días de entrenamiento, partido y GPS del equipo REAL."""
    team_days = gold_days[gold_days["team_id"] == team]
    trains = set(team_days.loc[team_days["team_sessions"] >= 3, "date"])
    matches = set(team_days.loc[team_days["team_match_day"].astype(bool), "date"])
    gps = team_days.groupby("date")["has_gps"].sum()
    return trains, matches, set(gps.index[gps >= TEAM_GPS_MIN_PLAYERS])


def generate(s: Scenario, gold_days: pd.DataFrame) -> dict:
    """Datos diarios del jugador sintético en formato SoccerMon (antes de escribirlos)."""
    rng = _rng(s)
    trains, matches, gps_dates = _team_calendar(gold_days, s.team)
    wellness_rows, sessions, injuries, gps_days = [], [], [], []
    for date in pd.date_range(s.peak - pd.Timedelta(days=HISTORY_DAYS), END[s.team]):
        t = int((date - s.peak).days)
        plan = daily_plan(s, t)
        injured = plan["injury"] is not None
        answered = rng.random() < 0.95  # adherencia al cuestionario
        if answered or -2 <= t <= 0:  # el día de la prueba y los dos previos siempre responde
            row = {"date": date}
            for name, base in WELLNESS_BASE.items():
                value = (
                    base
                    + s.wellness.get(name, 0.0)
                    + plan["wellness"].get(name, 0.0)
                    + rng.normal(0, NOISE.get(name, 0.4))
                )
                low, high = BOUNDS.get(name, (1, 5))
                if name == "sleep_duration_h":
                    row[name] = float(np.clip(round(value * 2) / 2, low, high))
                else:
                    row[name] = float(np.clip(round(value), low, high))
            wellness_rows.append(row)
        if injured:
            injuries.append({"date": date, "severity": plan["injury"]})
            continue  # con la molestia no registra sesión
        if date not in trains:
            continue
        match = date in matches
        n_sessions = 2 if plan["double"] and not match else 1
        for index in range(n_sessions):
            minutes = 90.0 if match else s.minutes * plan["minutes"] + rng.normal(0, 7)
            if index == 1:
                minutes = 40.0 + rng.normal(0, 5)
            rpe = 8 if match else s.rpe + plan["rpe"] + rng.normal(0, 0.7)
            rpe = int(np.clip(round(rpe), 1, 10))
            minutes = int(max(20, round(minutes)))
            sessions.append({"srpe": rpe * minutes, "rpe": rpe, "duration": minutes, "date": date})
        seed = int(rng.integers(0, 2**31))
        if date not in gps_dates:
            continue
        gps_days.append(
            {
                "date": date,
                "minutes": int(sum(x["duration"] for x in sessions if x["date"] == date)),
                "intensity": s.gps_intensity * plan["gps"] * (1.2 if match else 1.0),
                "seed": seed,
            }
        )
    return {"wellness": wellness_rows, "sessions": sessions, "injuries": injuries, "gps": gps_days}


# ------------------------------------------------------------------ GPS crudo (10 Hz)

# (velocidad media m/s, dispersión, duración mín. y máx. en s, peso base)
STATES = {
    "parado": (0.3, 0.15, 15, 40, 0.50),
    "andar": (1.3, 0.2, 10, 25, 0.30),
    "trote": (2.6, 0.3, 8, 20, 0.22),
    "carrera": (4.0, 0.3, 5, 12, 0.09),
    "alta": (5.6, 0.25, 3, 6, 0.04),
    "sprint": (7.0, 0.35, 2, 4, 0.01),
}


def speed_trace(minutes: int, intensity: float, seed: int) -> np.ndarray:
    """Serie de velocidad a 10 Hz con transiciones de ~1,5 s entre esfuerzos."""
    rng = np.random.default_rng(seed)
    names = list(STATES)
    weights = np.array([STATES[n][4] for n in names])
    boost = {"carrera": intensity, "alta": intensity**1.5, "sprint": intensity**2}
    weights = weights * np.array([boost.get(n, 1.0) for n in names])
    weights = weights / weights.sum()
    target = minutes * 600
    pieces, current, total = [], 0.3, 0
    while total < target:
        name = names[rng.choice(len(names), p=weights)]
        mean, spread, low, high, _ = STATES[name]
        speed = float(np.clip(rng.normal(mean, spread), 0.0, 9.0))
        length = int(rng.uniform(low, high) * 10)
        if name in ("trote", "carrera") and rng.random() < 0.35:
            length = int(length * 0.4)  # arrancadas y frenadas cortas
        ramp_len = int(rng.integers(5, 16))  # cambios de ritmo más o menos bruscos
        piece = np.concatenate(
            [np.linspace(current, speed, ramp_len), np.full(max(length - ramp_len, 1), speed)]
        )
        piece = piece + rng.normal(0, 0.05, len(piece))
        pieces.append(np.clip(piece, 0, 9.5))
        current, total = speed, total + len(piece)
    return np.concatenate(pieces)[:target]


def gps_parquet(player_id: str, minutes: int, intensity: float, seed: int) -> bytes:
    speed = speed_trace(minutes, intensity, seed)
    seconds = 17 * 3600 + np.arange(len(speed)) / 10
    hours = (seconds // 3600).astype(int)
    mins = ((seconds % 3600) // 60).astype(int)
    secs = seconds % 60
    time = [f"{h:02d}:{m:02d}:{x:04.1f}" for h, m, x in zip(hours, mins, secs, strict=True)]
    table = pa.table(
        {
            "player_name": [player_id] * len(speed),
            "time": time,
            "speed": speed.astype(float),
            "heart_rate": np.zeros(len(speed), dtype=np.int64),
        }
    )
    buffer = io.BytesIO()
    pq.write_table(table, buffer)
    return buffer.getvalue()


# ------------------------------------------------------------------ escritura SoccerMon


def _append_wide(path: Path, player_id: str, values: dict) -> None:
    """Añade una columna de jugador a un CSV ancho de SoccerMon (fecha dd.mm.aaaa)."""
    frame = pd.read_csv(path, dtype={0: str})
    first = frame.columns[0]
    dates = pd.to_datetime(frame[first], format=DATE_FORMAT)
    frame[player_id] = [values.get(d, np.nan) for d in dates]
    frame.to_csv(path, index=False)


def _fingerprint(gold_days: pd.DataFrame) -> str:
    """Cambia si cambian los escenarios o el calendario real del equipo."""
    digest = hashlib.sha256(Path(__file__).read_bytes())
    for team in sorted(PEAK):
        for dates in _team_calendar(gold_days, team):
            digest.update("|".join(sorted(str(d) for d in dates)).encode())
    return digest.hexdigest()


def build_validation_source(
    real_subjective: Path, out_dir: Path, gold_days: pd.DataFrame, gps_cache: Path
) -> list[Path]:
    """Escribe ``out_dir/subjective`` (real + perfiles) y sus zips GPS. Devuelve los zips.

    El GPS solo se regenera (y se vuelve a agregar) si cambian los escenarios o el calendario.
    """
    source = out_dir / "subjective"
    if source.exists():
        shutil.rmtree(source)
    shutil.copytree(real_subjective, source)
    raw = out_dir / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    stamp, fingerprint = raw / "fingerprint.txt", _fingerprint(gold_days)
    paths = {team: raw / f"objective-Team{team}-validation.zip" for team in PEAK}
    fresh = (
        all(path.exists() for path in paths.values())
        and stamp.exists()
        and stamp.read_text(encoding="utf-8") == fingerprint
    )
    sessions = json.loads((source / "training-load" / "session.json").read_text(encoding="utf-8"))
    injury = pd.read_csv(source / "injury" / "injury.csv")
    generated = {scenario.code: generate(scenario, gold_days) for scenario in SCENARIOS}
    for scenario in SCENARIOS:
        data, pid = generated[scenario.code], scenario.player_id
        wellness = pd.DataFrame(data["wellness"]).set_index("date")
        for variable, filename in WELLNESS_FILES.items():
            _append_wide(source / "wellness" / filename, pid, wellness[variable].to_dict())
        daily = pd.DataFrame(data["sessions"]).groupby("date")["srpe"].sum().to_dict()
        for path in (source / "training-load").glob("*.csv"):
            _append_wide(path, pid, daily if path.name == "daily_load.csv" else {})
        sessions[pid] = [{**x, "date": x["date"].strftime(DATE_FORMAT)} for x in data["sessions"]]
        rows = [
            {
                "player_name": pid,
                "type": json.dumps({"right_thigh": x["severity"]}),
                "timestamp": x["date"].strftime(DATE_FORMAT),
            }
            for x in data["injuries"]
        ]
        injury = pd.concat([injury, pd.DataFrame(rows)], ignore_index=True)
    (source / "training-load" / "session.json").write_text(json.dumps(sessions), encoding="utf-8")
    injury.to_csv(source / "injury" / "injury.csv", index=False)
    if fresh:
        return list(paths.values())
    stamp.unlink(missing_ok=True)
    for team, path in paths.items():
        (gps_cache / f"{path.stem}.parquet").unlink(missing_ok=True)
        with zipfile.ZipFile(path, "w") as archive:
            for scenario in (item for item in SCENARIOS if item.team == team):
                pid = scenario.player_id
                for day in generated[scenario.code]["gps"]:
                    date = day["date"]
                    name = f"{date:%Y}/{date:%Y-%m}/{date:%Y-%m-%d}/{date:%Y-%m-%d}-{pid}.parquet"
                    archive.writestr(
                        name, gps_parquet(pid, day["minutes"], day["intensity"], day["seed"])
                    )
    stamp.write_text(fingerprint, encoding="utf-8")
    return list(paths.values())
