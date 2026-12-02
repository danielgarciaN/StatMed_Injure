"""Copia en backend/snapshot SOLO los datos procesados que la API necesita (~6 MB).

    python scripts/build_deploy_snapshot.py

Nada de datos crudos (zips, GPS 10 Hz, Bronze, Silver). Son las salidas del pipeline tal cual:
Gold, monitorización (features, señales, alertas), salidas de los modelos aprobados, el
resumen de la ejecución (reglas y catálogo) y el resumen del experimento de lesión.
"""

import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
OUT = ROOT / "backend" / "snapshot"
FILES = [
    "gold/players.parquet",
    "gold/player_days.parquet",
    "gold/player_sessions.parquet",
    "gold/injury_episodes.parquet",
    "gold/data_dictionary.csv",
    "monitoring/player_features.parquet",
    "monitoring/signals.parquet",
    "monitoring/alerts.parquet",
    "models/model_outputs.parquet",
    "pipeline_run.json",
]


def main() -> None:
    if OUT.exists():
        shutil.rmtree(OUT)
    for name in FILES:
        target = OUT / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(DATA / name, target)
    shutil.copy2(ROOT / "models" / "results" / "injury_summary.json", OUT / "injury_summary.json")
    run = json.loads((OUT / "pipeline_run.json").read_text(encoding="utf-8"))
    assert "C:" not in json.dumps(run), "pipeline_run.json contiene rutas locales"
    size = sum(p.stat().st_size for p in OUT.rglob("*") if p.is_file())
    print(f"Instantánea en {OUT} ({size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
