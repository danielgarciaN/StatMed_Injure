"""Ficha del jugador: solo datos aportados por el club; nunca inventados."""

import pandas as pd

from src.ingestion.player_attributes import ATTRIBUTE_COLUMNS, attach_player_attributes

PLAYERS = pd.DataFrame({"player_id": ["p1", "p2"], "player_code": ["A01", "A02"]})


def test_without_reference_file_everything_is_empty(tmp_path):
    out = attach_player_attributes(PLAYERS, tmp_path / "no_existe.csv")
    assert out[ATTRIBUTE_COLUMNS].isna().all().all()


def test_reference_file_is_merged_and_validated(tmp_path):
    path = tmp_path / "player_attributes.csv"
    path.write_text(
        "player_code,position,shirt_number,dominant_foot,photo_url\n"
        "A01,DC,9,left,https://club.example/a01.jpg\n"
        "A02,DELANTERO,x,zurdo,\n",
        encoding="utf-8",
    )
    out = attach_player_attributes(PLAYERS, path).set_index("player_code")
    assert out.loc["A01", "position"] == "DC" and out.loc["A01", "shirt_number"] == 9
    assert out.loc["A01", "dominant_foot"] == "left"
    # Valores no válidos -> vacío (no se adivinan).
    assert pd.isna(out.loc["A02", "position"]) and pd.isna(out.loc["A02", "shirt_number"])
    assert pd.isna(out.loc["A02", "dominant_foot"])
