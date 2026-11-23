"""Datos objetivos (STATSports APEX) de SoccerMon: del zip crudo a métricas por jugador-día.

Formato verificado de ``objective-Team<X>-<año>.zip``:
    <año>/<año-mes>/<fecha>/<fecha>-Team<X>-<uuid>.parquet   (un fichero = jugador-día)
    columnas: player_name, time (hh:mm:ss.f), lat, lon, speed (m/s), heart_rate (lpm, 0 =
    sin banda), hacc, hdop, signal_quality, num_satellites, inst_acc_impulse,
    accl_x/y/z, gyro_x/y/z
    El GPS va a 10 Hz y el IMU a ~100 Hz (10 filas por marca de tiempo).

Decisiones (documentadas en docs/data/gold-schema.md):
- **Nunca se extrae el zip** (~50 GB descomprimido por equipo; el disco no da y la carpeta
  está en OneDrive). Cada parquet se lee en memoria desde el zip, se agrega y se descarta.
- Solo se guarda **una fila por jugador-día** con métricas agregadas. El GPS crudo no
  entra en Silver/Gold ni en Supabase.
- Se usa una muestra por marca de tiempo (10 Hz): la velocidad es GPS.
- Velocidades > ``MAX_VALID_SPEED`` se tratan como error de señal (se cuentan).
- Proceso reanudable: los jugador-día ya agregados no se recalculan.
"""

import io
import re
import zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from src.utils.config import GPS_THRESHOLDS

MEMBER_RE = re.compile(r"(\d{4}-\d{2}-\d{2})-(Team[^-]+-[0-9a-f-]+)\.parquet$")
COLUMNS = ["time", "speed", "heart_rate"]
SAMPLE_SECONDS = 0.1  # 10 Hz

GPS_COLUMNS = [
    "player_id",
    "date",
    "gps_recorded_min",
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
    "gps_samples",
    "gps_invalid_speed_share",
    "gps_gap_share",
    "source_file",
]


def list_members(zip_path: Path) -> list[tuple[str, str, str]]:
    """(nombre en el zip, fecha, player_id) de cada jugador-día del zip."""
    with zipfile.ZipFile(zip_path) as archive:
        out = []
        for name in archive.namelist():
            match = MEMBER_RE.search(name)
            if match:
                out.append((name, match.group(1), match.group(2)))
        return out


def _events(series: np.ndarray, threshold: float, min_samples: int, above: bool) -> int:
    """Nº de esfuerzos: tramos seguidos por encima (o debajo) del umbral de al menos N muestras."""
    mask = series > threshold if above else series < threshold
    if not mask.any():
        return 0
    padded = np.concatenate([[False], mask, [False]])
    edges = np.flatnonzero(np.diff(padded.astype(int)))
    lengths = edges[1::2] - edges[::2]
    return int((lengths >= min_samples).sum())


def aggregate_frame(frame: pd.DataFrame) -> dict:
    """Métricas de un jugador-día a partir de su serie (columnas time, speed, heart_rate)."""
    t = GPS_THRESHOLDS
    gps = frame.drop_duplicates("time", keep="first")
    seconds = pd.to_timedelta(gps["time"]).dt.total_seconds().to_numpy()
    order = np.argsort(seconds, kind="stable")
    seconds = seconds[order]
    speed = gps["speed"].to_numpy(dtype=float)[order]
    invalid = (speed > t["max_valid_speed"]) | (speed < 0)
    speed = np.where(invalid, np.nan, speed)

    step = np.diff(seconds, prepend=seconds[0] if len(seconds) else 0.0)
    gaps = step > 0.5
    # Distancia: velocidad × tiempo de cada muestra; los huecos de señal no suman distancia.
    dt = np.where(gaps, SAMPLE_SECONDS, np.clip(step, 0, 0.5))
    dt[0] = SAMPLE_SECONDS if len(dt) else 0
    distance = np.nan_to_num(speed) * dt

    moving = np.nan_to_num(speed) >= t["moving_speed"]
    if moving.any():
        first, last = np.flatnonzero(moving)[[0, -1]]
        active_min = (seconds[last] - seconds[first]) / 60
    else:
        active_min = 0.0
    total = float(distance.sum())
    smooth = pd.Series(speed).rolling(5, min_periods=3, center=True).mean().to_numpy()
    acceleration = np.diff(smooth, prepend=np.nan) / SAMPLE_SECONDS
    acceleration = np.nan_to_num(acceleration)
    hr = frame["heart_rate"].to_numpy(dtype=float)
    hr = hr[(hr >= t["min_valid_hr"]) & (hr <= t["max_valid_hr"])]
    if len(np.unique(hr)) < 5:  # valor constante = relleno del dispositivo, no una medida
        hr = hr[:0]
    min_samples = int(round(t["min_effort_seconds"] / SAMPLE_SECONDS))

    return {
        "gps_recorded_min": float(len(seconds) * SAMPLE_SECONDS / 60),
        "gps_active_min": float(active_min),
        "total_distance_m": total,
        "distance_per_min": total / active_min if active_min > 0 else np.nan,
        "avg_speed_kmh": float(np.nanmean(speed[moving]) * 3.6) if moving.any() else np.nan,
        "max_speed_kmh": float(np.nanmax(speed) * 3.6) if np.isfinite(speed).any() else np.nan,
        "hsr_distance_m": float(distance[np.nan_to_num(speed) >= t["hsr_speed"]].sum()),
        "sprint_distance_m": float(distance[np.nan_to_num(speed) >= t["sprint_speed"]].sum()),
        "sprint_count": _events(np.nan_to_num(speed), t["sprint_speed"], min_samples, True),
        "accelerations": _events(acceleration, t["acc_threshold"], min_samples, True),
        "decelerations": _events(acceleration, -t["acc_threshold"], min_samples, False),
        "hr_mean": float(hr.mean()) if len(hr) else np.nan,
        "hr_max": float(hr.max()) if len(hr) else np.nan,
        "gps_samples": int(len(seconds)),
        "gps_invalid_speed_share": float(invalid.mean()) if len(invalid) else np.nan,
        "gps_gap_share": float(gaps.mean()) if len(gaps) else np.nan,
    }


# --- Lectura en paralelo desde el zip ------------------------------------------------
_ARCHIVE: zipfile.ZipFile | None = None


def _open(zip_path: str) -> None:
    global _ARCHIVE
    _ARCHIVE = zipfile.ZipFile(zip_path)


def _aggregate_member(item: tuple[str, str, str]) -> dict:
    name, day, player = item
    assert _ARCHIVE is not None
    try:
        table = pq.read_table(io.BytesIO(_ARCHIVE.read(name)), columns=COLUMNS)
        metrics = aggregate_frame(table.to_pandas())
    except Exception as error:  # fichero corrupto o vacío: se registra, no se inventa
        metrics = {"error": f"{type(error).__name__}: {error}"[:200]}
    return {"player_id": player, "date": day, "source_file": name, **metrics}


def aggregate_zip(
    zip_path: Path, output: Path, workers: int = 6, progress_every: int = 100
) -> pd.DataFrame:
    """Agrega todos los jugador-día de un zip. Reanudable: guarda cada ``progress_every``."""
    members = list_members(zip_path)
    done = pd.read_parquet(output) if output.exists() else pd.DataFrame(columns=GPS_COLUMNS)
    pending = [item for item in members if item[0] not in set(done.get("source_file", []))]
    print(f"{zip_path.name}: {len(members)} jugador-días, {len(pending)} pendientes", flush=True)
    rows: list[dict] = []

    def checkpoint() -> pd.DataFrame:
        frame = pd.concat([done, pd.DataFrame(rows)], ignore_index=True)
        frame.to_parquet(output, index=False)
        return frame

    result = done
    with ProcessPoolExecutor(workers, initializer=_open, initargs=(str(zip_path),)) as pool:
        for index, row in enumerate(pool.map(_aggregate_member, pending, chunksize=4), 1):
            rows.append(row)
            if index % progress_every == 0:
                result = checkpoint()
                print(f"  {index}/{len(pending)}", flush=True)
    if rows or not output.exists():
        result = checkpoint()
    return result


def build_gps(zip_paths: list[Path], silver_dir: Path, workers: int = 6) -> pd.DataFrame:
    """Silver ``gps_player_day``: una fila por jugador-día con datos objetivos."""
    cache_dir = silver_dir / "gps_cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    parts = [aggregate_zip(path, cache_dir / f"{path.stem}.parquet", workers) for path in zip_paths]
    gps = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=GPS_COLUMNS)
    if "error" in gps:
        gps = gps[gps["error"].isna()].drop(columns="error")
    gps["date"] = pd.to_datetime(gps["date"])
    # Un jugador-día con muy pocas muestras (dispositivo encendido unos segundos) no es sesión.
    gps = gps[gps["gps_samples"] >= GPS_THRESHOLDS["min_samples"]]
    gps = gps.drop_duplicates(["player_id", "date"], keep="first")
    return gps.sort_values(["player_id", "date"]).reset_index(drop=True)
