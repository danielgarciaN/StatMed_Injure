"""Perfiles sintéticos de validación (prueba con fisioterapeuta).

Aparecen en la aplicación como un jugador más (código e id corrientes), pero están
identificados por esta lista cerrada y por ``players.is_synthetic``. Reglas:

- NUNCA entran en el entrenamiento, la validación ni las métricas de los modelos
  (``real_only`` se aplica en la tabla de modelado y en cada lectura de los experimentos).
- NO cambian ningún dato real: estado del día, referencias de equipo, códigos de jugador y
  fecha por defecto se calculan sin ellos.
- Bronze sigue siendo una copia exacta de Zenodo: se añaden después, en data/validation.

Qué perfil es cada uno: docs/product/physio_validation_scenarios.md (fuera de la app).
"""

import pandas as pd

# id -> código visible. Los códigos siguen a los de los jugadores reales (A40 y B38).
VALIDATION_CODES = {
    "TeamA-3f6c1b52-8e0d-5a47-9b1e-c27d40a8e915": "A41",
    "TeamA-b81d7e04-52c9-5f36-a4d8-06e93fb17c2a": "A42",
    "TeamB-64e2a9f7-1d3b-5c80-8f25-9ab05c7d31e6": "B39",
    "TeamB-d7053c18-f94a-5e62-b7c1-48f26e90ad5b": "B40",
}


def is_demo_player(player_id: str) -> bool:
    """¿Es un perfil sintético de validación?"""
    return player_id in VALIDATION_CODES


def real_only(frame: pd.DataFrame) -> pd.DataFrame:
    """Solo jugadores reales de SoccerMon (para modelos, métricas y estadísticas)."""
    return frame[~frame["player_id"].isin(VALIDATION_CODES)].reset_index(drop=True)
