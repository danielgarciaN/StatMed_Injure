"""Rutas y constantes compartidas por todo el pipeline.

Todo lo "ajustable" del tratamiento de datos está aquí para que sea fácil de encontrar
y de defender. Los umbrales de señales/alertas viven en ``src/monitoring/config.py``.
"""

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
