"""Particiones de validación sin fugas temporales ni entre jugadoras.

Dos esquemas, ambos evaluados con las mismas métricas:

rolling_origin_splits   Temporal: se entrena con el pasado y se evalúa en el semestre
                        siguiente (origen móvil). Es el escenario real de uso.
leave_one_player_out    Agrupado por jugadora: se evalúa en una jugadora que el modelo
                        no ha visto nunca. Mide si generaliza a jugadoras nuevas.

No se usa nunca una partición aleatoria simple: mezclaría días del mismo episodio y de
la misma jugadora entre entrenamiento y test.
"""

from collections.abc import Iterator

import numpy as np
import pandas as pd

# Fin de cada periodo de entrenamiento y fin del periodo de test que le sigue.
ROLLING_ORIGIN_FOLDS = [
    ("2020-06-30", "2020-12-31"),
    ("2020-12-31", "2021-06-30"),
    ("2021-06-30", "2021-12-31"),
]


def rolling_origin_splits(
    rows: pd.DataFrame, horizon: int
) -> Iterator[tuple[str, np.ndarray, np.ndarray]]:
    """Devuelve (nombre, índices de train, índices de test) para cada origen.

    Purga: se eliminan de train los últimos ``horizon`` días, porque su target mira
    días que ya pertenecen al periodo de test.
    """
    dates = rows["date"]
    for train_end, test_end in ROLLING_ORIGIN_FOLDS:
        train_end_ts, test_end_ts = pd.Timestamp(train_end), pd.Timestamp(test_end)
        train = np.flatnonzero(dates <= train_end_ts - pd.Timedelta(days=horizon))
        test = np.flatnonzero((dates > train_end_ts) & (dates <= test_end_ts))
        yield f"test hasta {test_end}", train, test


def leave_one_player_out(rows: pd.DataFrame) -> Iterator[tuple[str, np.ndarray, np.ndarray]]:
    players = rows["player_id"].to_numpy()
    for player in pd.unique(players):
        test = np.flatnonzero(players == player)
        train = np.flatnonzero(players != player)
        yield player, train, test
