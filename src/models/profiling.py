"""Perfilado previo a modelar (iteración 3): datos, targets de lesión y de recuperación.

    python -m src.models.profiling    -> models/results/profiling.json

Se ejecuta ANTES de entrenar y no mira ningún resultado de modelo.
"""

import json

import pandas as pd

from src.demo import real_only
from src.models.dataset import HORIZONS, build_model_table
from src.models.recovery_targets import add_recovery_targets, profile_targets
from src.utils.config import DATA_DIR, ROOT, WELLNESS_VARS

OUT = ROOT / "models" / "results" / "profiling.json"


def load():
    days = real_only(pd.read_parquet(DATA_DIR / "gold" / "player_days.parquet"))
    features = real_only(pd.read_parquet(DATA_DIR / "monitoring" / "player_features.parquet"))
    episodes = real_only(pd.read_parquet(DATA_DIR / "gold" / "injury_episodes.parquet"))
    players = real_only(pd.read_parquet(DATA_DIR / "gold" / "players.parquet"))
    return days, features, episodes, players


def data_summary(days, episodes, players, table) -> dict:
    observable = table["label_observable"]
    return {
        "players": int(len(players)),
        "players_with_subjective_data": int((players["wellness_days"] > 0).sum()),
        "players_gps_only": int((players["wellness_days"] == 0).sum()),
        "player_days": int(len(days)),
        "player_days_with_subjective_activity": int(observable.sum()),
        "date_range": [str(days["date"].min().date()), str(days["date"].max().date())],
        "injury_report_days": int(days["injury_reported"].sum()),
        "injury_episodes": int(len(episodes)),
        "injury_onsets_observed": int(episodes["onset_observed"].sum()),
        "players_with_episodes": int(episodes["player_id"].nunique()),
        "gps_coverage": {
            "player_days_with_gps": int(days["has_gps"].sum()),
            "share_of_subjective_days": round(float(days.loc[observable, "has_gps"].mean()), 3),
            "period": [
                str(days.loc[days["has_gps"], "date"].min().date()),
                str(days.loc[days["has_gps"], "date"].max().date()),
            ],
        },
        "subjective_coverage": {
            "questionnaire_share": round(
                float(days.loc[observable, "wellness_reported"].mean()), 3
            ),
            "srpe_session_share": round(float(days.loc[observable, "has_session"].mean()), 3),
        },
        "missingness_on_questionnaire_days": {
            name: round(float(days.loc[days["wellness_reported"], name].isna().mean()), 3)
            for name in WELLNESS_VARS
        },
    }


def injury_targets(table: pd.DataFrame, episodes: pd.DataFrame) -> list[dict]:
    rows = []
    observed = episodes[episodes["onset_observed"]]
    for horizon in HORIZONS:
        mask = table["at_risk"] & table[f"horizon_observed_{horizon}"]
        rows_h = table[mask]
        positives = rows_h[rows_h[f"injury_onset_next_{horizon}"] == 1]
        # Un episodio cuenta si al menos un día de su ventana previa está en el conjunto.
        episodes_in = 0
        for episode in observed.itertuples():
            window = positives[
                (positives["player_id"] == episode.player_id)
                & (positives["date"] < episode.start_date)
                & (positives["date"] >= episode.start_date - pd.Timedelta(days=horizon))
            ]
            episodes_in += int(len(window) > 0)
        rows.append(
            {
                "target": f"injury_onset_next_{horizon}",
                "horizon_days": horizon,
                "rows": int(len(rows_h)),
                "positives": int(len(positives)),
                "prevalence": round(float(len(positives) / len(rows_h)), 4),
                "episodes": episodes_in,
                "players_affected": int(positives["player_id"].nunique()),
            }
        )
    return rows


def injury_types(episodes: pd.DataFrame) -> dict:
    """¿Permite el dataset distinguir mecanismos? Solo hay zona y gravedad autorreportadas."""
    areas = episodes["body_areas"].str.split(";").explode()
    return {
        "available_fields": ["zona corporal", "gravedad (leve / importante)"],
        "not_available": ["agudo vs sobrecarga", "contacto vs sin contacto", "diagnóstico"],
        "by_severity": episodes["max_severity"].value_counts().to_dict(),
        "by_area_top": areas.value_counts().head(10).to_dict(),
        "lower_limb_share": round(
            float(episodes["body_areas"].str.contains("thigh|knee|leg|foot|groin").mean()),
            3,
        ),
    }


def main() -> None:
    days, features, episodes, players = load()
    table = build_model_table(days, features, episodes)
    recovery_days = add_recovery_targets(table)
    recovery_at_risk = recovery_days["label_observable"] & (recovery_days["subjective_days"] > 28)
    summary = {
        "data": data_summary(days, episodes, players, table),
        "injury_targets": injury_targets(table, episodes),
        "injury_types": injury_types(episodes),
        "recovery_targets": profile_targets(recovery_days, recovery_at_risk),
    }
    OUT.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, indent=1, ensure_ascii=False)[:6000])


if __name__ == "__main__":
    main()
