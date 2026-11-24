"""Escenarios de validación (DEMO) separados de los datos reales de SoccerMon.

Los jugadores sintéticos tienen un identificador con el mismo formato que SoccerMon
(``Team<X>-<uuid>``) pero con un prefijo de uuid reservado que nunca aparece en el dataset
real. Solo existen en el conjunto de datos de validación (``data/demo``), nunca en ``data/``.
"""

DEMO_UUID_PREFIX = "00000000-0000-4000-8000-"


def is_demo_player(player_id: str) -> bool:
    """¿Es un jugador sintético de los escenarios de validación?"""
    return player_id.split("-", 1)[-1].startswith(DEMO_UUID_PREFIX)
