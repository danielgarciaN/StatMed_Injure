"""Rutas y constantes compartidas por todo el pipeline.

Todo lo "ajustable" del tratamiento de datos está aquí para que sea fácil de encontrar
y de defender. Los umbrales de señales/alertas viven en ``src/monitoring/config.py``.
"""

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data"
RAW_ZIP = DATA_DIR / "raw" / "subjective.zip"
SAMPLE_DIR = DATA_DIR / "samples" / "subjective"

# --- Fuente -----------------------------------------------------------------
SOURCE = {
    "name": "SoccerMon (subjective)",
    "doi": "10.5281/zenodo.10033832",
    "url": "https://zenodo.org/records/10033832",
    "version": "v1",
    "license": "CC BY 4.0",
    "citation": (
        "Midoglu, C. et al. SoccerMon: A Large-Scale Multivariate Soccer Athlete Health, "
        "Performance, and Position Monitoring Dataset. Scientific Data 11, 553 (2024)."
    ),
    # md5 publicado en Zenodo para subjective.zip; se comprueba en la ingesta.
    "zip_md5": "a3e86aeca611f77c9331a535eae00bf7",
}

# Nombres conocidos; un equipo nuevo se llama "Equipo <id>" sin tocar código.
TEAM_NAMES = {"A": "Equipo A", "B": "Equipo B"}
# Organización a la que pertenecen los equipos (Organización -> Equipo -> Jugador).
ORGANIZATION = {"id": "soccermon", "name": "SoccerMon (dataset abierto)"}
# Datos objetivos (GPS STATSports) de SoccerMon: un zip por equipo y año, en data/raw/
# y, opcionalmente, en carpetas externas (SOCCERMON_OBJECTIVE_DIR, separadas por ``;`` en
# Windows) para no meter ~60 GB en una carpeta sincronizada (OneDrive) ni en Git.
OBJECTIVE_ZIP_GLOB = "objective-Team*.zip"
# MD5 publicados en Zenodo (registro 10033832). La ingesta comprueba cada zip.
OBJECTIVE_MD5 = {
    "objective-TeamA-2020.zip": "e70a71d0a2e39f939fcd13ec5c73411e",
    "objective-TeamB-2020.zip": "c68f9d77ebaf042ab3e75a0714587c3c",
    "objective-TeamA-2021.zip": "1c0de36af51c13a4fbde463fa808db0e",
    "objective-TeamB-2021.zip": "4676436c79d2d0ab3fe1c521a8fd2871",
}


def objective_zips() -> list[Path]:
    """Zips objetivos de data/raw/ y de las carpetas externas configuradas (sin duplicar)."""
    folders = [RAW_ZIP.parent]
    extra = os.getenv("SOCCERMON_OBJECTIVE_DIR", "")
    folders += [Path(item) for item in extra.split(os.pathsep) if item.strip()]
    found: dict[str, Path] = {}
    for folder in folders:
        for path in sorted(folder.glob(OBJECTIVE_ZIP_GLOB)):
            found.setdefault(path.name, path)
    return [found[name] for name in sorted(found)]


# Umbrales de agregación GPS (fútbol femenino: Park et al. 2019, Bradley & Vescovi 2015).
GPS_THRESHOLDS = {
    "max_valid_speed": 10.0,  # m/s (36 km/h): por encima es error de señal
    "moving_speed": 1.0,  # m/s: define el tramo de actividad (primer-último movimiento)
    "hsr_speed": 5.0,  # m/s = 18 km/h: alta velocidad (HSR)
    "sprint_speed": 6.25,  # m/s = 22,5 km/h: sprint
    "acc_threshold": 2.0,  # m/s²: aceleración / deceleración
    "min_effort_seconds": 0.5,  # duración mínima de un esfuerzo
    "min_valid_hr": 40,
    "max_valid_hr": 230,
    "min_samples": 6000,  # < 10 min de registro: no es una sesión
}

# Ficheros de referencia que aportaría el club (opcionales, fuera de Git).
REFERENCE_DIR = DATA_DIR / "reference"

# --- Variables --------------------------------------------------------------
# Nombre en Silver/Gold -> fichero de origen en wellness/.
WELLNESS_FILES = {
    "fatigue": "fatigue.csv",
    "mood": "mood.csv",
    "readiness": "readiness.csv",
    "sleep_duration_h": "sleep_duration.csv",
    "sleep_quality": "sleep_quality.csv",
    "soreness": "soreness.csv",
    "stress": "stress.csv",
}
WELLNESS_VARS = list(WELLNESS_FILES)

# Rango válido de cada escala. Fuera de rango -> nulo (se cuenta en el informe de calidad).
# En las escalas 1-5 y en readiness un valor MÁS ALTO es MEJOR (5 = muy fresca, sin
# dolor muscular, relajada...). Comprobado empíricamente en el EDA.
VALID_RANGES = {
    "fatigue": (1, 5),
    "mood": (1, 5),
    "readiness": (1, 10),
    "sleep_duration_h": (3, 14),  # < 3 h o > 14 h se considera error de registro
    "sleep_quality": (1, 5),
    "soreness": (1, 5),
    "stress": (1, 5),
}

# Métricas de carga que el dataset trae ya calculadas (se guardan con prefijo ds_ solo
# para contrastarlas con nuestra implementación; la app usa las nuestras).
DATASET_LOAD_FILES = {
    "ds_daily_load": "daily_load.csv",
    "ds_weekly_load": "weekly_load.csv",
    "ds_atl": "atl.csv",
    "ds_ctl28": "ctl28.csv",
    "ds_ctl42": "ctl42.csv",
    "ds_acwr": "acwr.csv",
    "ds_monotony": "monotony.csv",
    "ds_strain": "strain.csv",
}

# --- Episodios de lesión ------------------------------------------------------
# Los reportes de una misma jugadora separados por <= 7 días se consideran el mismo
# episodio (justificación en docs/data/eda_resumen.md).
EPISODE_GAP_DAYS = 7
# Un episodio que empieza en los primeros días observados de la jugadora no tiene
# "inicio observado" (pudo empezar antes de que usara la app).
ONSET_MIN_HISTORY_DAYS = 14
SEVERITY_ORDER = {"minor": 1, "major": 2}


def layer_dir(layer: str, data_dir: Path = DATA_DIR) -> Path:
    path = data_dir / layer
    path.mkdir(parents=True, exist_ok=True)
    return path
