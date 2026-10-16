"""Deterministic SOFTWARE fixtures. Not study data or scientific evidence."""

import json
from datetime import date, timedelta
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

ROOT = Path(__file__).resolve().parents[1]
STAMP = "2026-10-01T12:00:00Z"
TABLES = (
    "data_sources",
    "players",
    "sessions",
    "player_session_metrics",
    "wellness",
    "availability",
    "injuries",
    "physical_tests",
    "alerts",
    "derived_metrics",
)


def uid(key: str) -> str:
    return str(uuid5(NAMESPACE_URL, "statmed:software-fixture:v1:" + key))


def generate() -> dict[str, list[dict]]:
    data: dict[str, list[dict]] = {name: [] for name in TABLES}
    source_id = uid("source")

    def add(table: str, key: str, **fields):
        row = {"id": uid(key), "created_at": STAMP, "updated_at": STAMP, **fields}
        if table != "data_sources":
            row["source_id"] = source_id
        data[table].append(row)
        return row["id"]

    add(
        "data_sources",
        "source",
        name="synthetic-software-v1",
        kind="synthetic",
        description="Solo pruebas de software. No datos del estudio ni evidencia científica.",
        license="Development fixture only",
    )
    for i in range(1, 13):
        add(
            "players",
            f"player-{i}",
            external_id=f"P{i:03}",
            display_name=f"P{i:03}",
            position=["GK", "DEF", "MID", "FWD"][(i - 1) % 4],
            active=True,
        )
    for day in range(14):
        when = (date(2026, 10, 1) + timedelta(days=day)).isoformat()
        session = add(
            "sessions",
            f"session-{day}",
            external_id=f"DEMO-S{day:02}",
            date=when,
            session_type="training",
            duration_minutes=60,
            team="Demo",
        )
        for i in range(1, 13):
            player = uid(f"player-{i}")
            add(
                "player_session_metrics",
                f"metric-{i}-{day}",
                player_id=player,
                session_id=session,
                minutes=60,
                total_distance=3000 + i * 80 + day * 20,
                rpe=float(3 + (i + day) % 4),
                session_rpe=float(60 * (3 + (i + day) % 4)),
            )
            add(
                "wellness",
                f"wellness-{i}-{day}",
                player_id=player,
                date=when,
                fatigue=float(1 + (i + day) % 5),
                sleep_quality=3.0,
                muscle_soreness=None if i == 12 else float(1 + i % 3),
                stress=2.0,
                recovery=3.0,
                wellness_score=None,
                scale_name="demo-1-5-no-clinical-meaning",
            )
            add(
                "availability",
                f"availability-{i}-{day}",
                player_id=player,
                date=when,
                status=["available", "modified", "partial", "unavailable", "injured"][(i - 1) % 5]
                if day == 13
                else "available",
                notes="Estado ficticio para probar la interfaz.",
            )
    for i, severity in enumerate(["low", "medium", "high", "low"], start=1):
        add(
            "alerts",
            f"alert-{i}",
            player_id=uid(f"player-{i}"),
            occurred_at="2026-10-14T12:00:00Z",
            alert_type="software_demo",
            severity=severity,
            metric=None,
            current_value=None,
            baseline_value=None,
            deviation=None,
            reason="Alerta sintética manual para probar estados de interfaz.",
            status="pending" if i < 4 else "reviewed",
            review_priority=None,
            reviewed_at=None if i < 4 else "2026-10-14T13:00:00Z",
        )
    return data


if __name__ == "__main__":
    target = ROOT / "data/samples/synthetic.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(generate(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("Generated 12 synthetic players; development only.")
