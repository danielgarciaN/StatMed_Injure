"""Crea la muestra versionada (data/samples/subjective) a partir de Bronze.

Misma estructura y formato que el original, pero solo con unas pocas jugadoras, para
que el pipeline y los tests se puedan ejecutar sin descargar el dataset.

    python scripts/make_sample.py
"""

import json
import shutil
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.utils.config import DATA_DIR, SAMPLE_DIR  # noqa: E402

# 3 jugadoras por equipo; incluye jugadoras con reportes de lesión y de enfermedad.
SAMPLE_PLAYERS = [
    "TeamA-5cd7a61b-88b2-46d2-94f8-5a0d4f682d93",
    "TeamA-c4ccf1a6-48c3-4a17-8d6c-eedd12e8680e",
    "TeamA-74afe68c-f348-414c-9754-6d6f9df12587",
    "TeamB-e432",
    "TeamB-afc13e53-2c77-48cb-8a78-743663bbb84f",
    "TeamB-7895",
]


def main() -> None:
    source = DATA_DIR / "bronze" / "subjective"
    if not source.exists():
        raise SystemExit("Ejecuta antes el pipeline para generar data/bronze/")
    header = pd.read_csv(source / "training-load" / "daily_load.csv", nrows=0)
    all_players = list(header.columns[1:])
    players = [
        next(player for player in all_players if player.startswith(prefix))
        for prefix in SAMPLE_PLAYERS
    ]
    if SAMPLE_DIR.exists():
        shutil.rmtree(SAMPLE_DIR)
    for path in sorted(source.rglob("*")):
        if not path.is_file():
            continue
        target = SAMPLE_DIR / path.relative_to(source)
        target.parent.mkdir(parents=True, exist_ok=True)
        if path.suffix == ".json":
            sessions = json.loads(path.read_text(encoding="utf-8"))
            target.write_text(
                json.dumps({player: sessions.get(player, []) for player in players}),
                encoding="utf-8",
            )
        elif path.parent.name in {"training-load", "wellness"}:
            frame = pd.read_csv(path, dtype=str)
            frame[[frame.columns[0], *players]].to_csv(target, index=False)
        else:
            frame = pd.read_csv(path, dtype=str)
            frame[frame["player_name"].isin(players)].to_csv(target, index=False)
    print(f"Muestra creada en {SAMPLE_DIR} con {len(players)} jugadoras")


if __name__ == "__main__":
    main()
