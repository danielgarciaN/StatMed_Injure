"""Atributos de ficha del jugador (foto, dorsal, posición, edad, altura, peso, pierna).

SoccerMon está anonimizado y NO contiene ninguno de estos datos. En un club real los
aportaría el staff en un fichero de referencia:

    data/reference/player_attributes.csv   (clave: player_code o player_id)

Si el fichero no existe, las columnas quedan vacías y la aplicación lo muestra como
"sin dato" (nunca se rellenan con valores inventados ni con fotos de internet).
"""

from pathlib import Path

import pandas as pd

ATTRIBUTE_COLUMNS = [
    "display_name",
    "shirt_number",
    "position",
    "birth_date",
    "height_cm",
    "weight_kg",
    "dominant_foot",
    "photo_url",
]
# Posiciones admitidas (código corto en castellano). Otra cosa -> nulo.
POSITIONS = {
    "POR": "Portero",
    "DFC": "Defensa central",
    "LD": "Lateral derecho",
    "LI": "Lateral izquierdo",
    "MCD": "Mediocentro defensivo",
    "MC": "Mediocentro",
    "MP": "Mediapunta",
    "EXT": "Extremo",
    "DC": "Delantero centro",
}
DOMINANT_FOOT = {"right": "Derecha", "left": "Izquierda", "both": "Ambas"}


def attach_player_attributes(players: pd.DataFrame, path: Path) -> pd.DataFrame:
    players = players.copy()
    for column in ATTRIBUTE_COLUMNS:
        players[column] = None
    if not path.exists():
        return players
    reference = pd.read_csv(path, dtype=str)
    key = "player_id" if "player_id" in reference.columns else "player_code"
    reference = reference[[key, *[c for c in ATTRIBUTE_COLUMNS if c in reference.columns]]]
    merged = players.drop(columns=[c for c in reference.columns if c != key]).merge(
        reference, on=key, how="left"
    )
    for column in ATTRIBUTE_COLUMNS:
        if column not in merged:
            merged[column] = None
    merged["position"] = merged["position"].where(merged["position"].isin(POSITIONS))
    merged["dominant_foot"] = merged["dominant_foot"].where(
        merged["dominant_foot"].isin(DOMINANT_FOOT)
    )
    for column in ("shirt_number", "height_cm", "weight_kg"):
        merged[column] = pd.to_numeric(merged[column], errors="coerce")
    merged["birth_date"] = pd.to_datetime(merged["birth_date"], errors="coerce").dt.date
    return merged[[*players.columns]]
