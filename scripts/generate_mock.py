"""Deterministic UX fixtures, not clinical evidence; no remote writes."""

import json
from datetime import date, timedelta
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

ROOT = Path(__file__).resolve().parents[1]
END = date(2026, 10, 14)
DAYS = 168
NAMES = [
    "Álex Bruma",
    "Biel Olmeda",
    "Ciro Valmar",
    "Dani Lledó",
    "Eloi Navas",
    "Ferran Cendra",
    "Guillem Arce",
    "Hugo Miral",
    "Izan Rovira",
    "Jan Soler",
    "Kai Vernet",
    "Leo Ardan",
    "Marc Bellver",
    "Nil Salvat",
    "Oriol Loma",
    "Pau Vilar",
    "Quim Serra",
    "Roc Balmes",
    "Sergi Alba",
    "Teo Prats",
    "Uri Valdés",
    "Víctor Llac",
    "Xavi Dalmau",
    "Yago Feliu",
    "Zeno Font",
]
CASES = [
    "Estable sin alertas",
    "Fatiga creciente",
    "Molestia nueva",
    "Carga progresiva",
    "Sueño y recuperación en descenso",
    "Lesión actual",
    "Readaptación",
    "Entrenamiento parcial",
    "Retorno completo reciente",
    "Lesiones recurrentes",
    "Datos faltantes",
    "GPS estable y bienestar bajo",
    "Carga alta y buena recuperación",
    "Pico HSR",
    "Fatiga tras partido",
    "Lesión antigua",
    "Molestias progresivas",
    "Reducción planificada",
    "Tests de salto",
    "Diferencia entre lados",
    "Recuperación tras descanso",
    "Sin cuestionario reciente",
    "Pico de carga",
    "Entrenamiento modificado",
    "Incorporación con pocos datos",
]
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


def team(i: int) -> str:
    return (
        "demo-a" if i <= 6 else "demo-b" if i <= 11 else "demo-first" if i <= 19 else "demo-reserve"
    )


def ds(offset: int) -> str:
    return (END + timedelta(days=offset)).isoformat()


def generate() -> dict[str, list[dict]]:
    data: dict[str, list[dict]] = {name: [] for name in TABLES}

    def add(table: str, key: str, **fields):
        when = fields.get("date", fields.get("start_date", END.isoformat()))
        stamp = f"{when}T12:00:00Z"
        row = {"id": uid(key), "created_at": stamp, "updated_at": stamp, **fields}
        if table != "data_sources":
            row["source_id"] = uid("source-v2")
        data[table].append(row)

    add(
        "data_sources",
        "source-v2",
        name="synthetic-software-v2",
        kind="synthetic",
        description="25 personajes ficticios para validar interfaz. Sin significado clínico.",
        license="Development fixture only",
    )
    for i, name in enumerate(NAMES, 1):
        add(
            "players",
            f"player-{i}",
            external_id=f"P{i:03}",
            display_name=name,
            position=["POR", "DFC", "MC", "DC", "EXT"][(i - 1) % 5],
            active=True,
            birth_date=f"{2008 if i <= 11 else 1998 + i % 6}-03-12",
            height_cm=172 + i % 17,
            weight_kg=64 + i % 20,
            dominant_foot="izquierda" if i % 3 == 0 else "derecha",
        )
    for offset in range(-(DAYS - 1), 1):
        when = ds(offset)
        match = date.fromisoformat(when).weekday() == 5
        for group in ["demo-a", "demo-b", "demo-first", "demo-reserve"]:
            add(
                "sessions",
                f"session-{group}-{when}",
                external_id=f"{group}-{when}",
                date=when,
                session_type="match" if match else "training",
                duration_minutes=90 if match else 60,
                team=group,
            )
        for i in range(1, 26):
            player = uid(f"player-{i}")
            status = "available"
            if i == 6 and offset >= -12:
                status = "injured"
            if i in (7, 8, 9) and -65 <= offset < -30:
                status = "injured"
            if i == 7 and offset >= -30:
                status = "modified"
            if i == 8 and offset >= -30:
                status = "partial" if offset >= -10 else "modified"
            if i == 9 and -30 <= offset < -7:
                status = "partial"
            if i == 10 and (-95 <= offset < -70 or offset >= -5):
                status = "injured"
            if i in (3, 17, 24) and offset >= -4:
                status = "modified"
            add(
                "availability",
                f"availability-{i}-{when}",
                player_id=player,
                date=when,
                status=status,
                notes="Situación ficticia para la demostración.",
            )
            if (i == 11 and offset % 4 != 0) or (i == 25 and offset < -2):
                continue
            stable = i in (1, 16)
            minutes = 60.0 if stable else float(90 if match else 55 + (i * 7 + offset) % 16)
            rpe = 4.0 if stable else round(4 + ((i + offset * 3) % 9) / 10, 1)
            if i == 4:
                rpe += max(0, offset + 20) * 0.12
            if i in (7, 8, 9) and offset >= -30:
                minutes = min(70, 10 + (offset + 30) * (1.2 if i == 7 else 2))
            if i == 18 and offset >= -10:
                minutes, rpe = 30, 3
            if i == 13:
                minutes, rpe = 95, 6
            if i == 23 and offset == -1:
                minutes, rpe = 100, 8
            if status == "injured" or (i == 21 and -5 <= offset <= -3):
                minutes, rpe = 0, 0
            distance = round(minutes * (80 if stable else 75 + (i * 11 + offset) % 25))
            hsr = round(distance * (0.42 if i == 14 and offset >= -2 else 0.08 + i % 4 * 0.01))
            add(
                "player_session_metrics",
                f"metric-{i}-{when}",
                player_id=player,
                session_id=uid(f"session-{team(i)}-{when}"),
                minutes=minutes,
                total_distance=distance,
                high_speed_distance=hsr,
                sprint_distance=round(distance * 0.018),
                sprint_count=0 if not minutes else 3 + i % 7,
                accelerations=0 if not minutes else 12 + i % 14,
                decelerations=0 if not minutes else 10 + i % 11,
                rpe=round(rpe, 1),
                session_rpe=round(minutes * round(rpe, 1), 1),
            )
            if i == 22 and offset > -9:
                continue
            fatigue = 2.0 if stable else round(2 + ((offset + i) % 5) * 0.1, 1)
            sleep, recovery, soreness = 4.0, 4.0, 1.0
            if i == 2 and offset >= -4:
                fatigue = 2.6 + (offset + 4) * 0.55
            if i == 5 and offset >= -6:
                sleep, recovery = 3.8 - (offset + 6) * 0.4, 3.7 - (offset + 6) * 0.35
            if i == 12 and offset >= -14:
                fatigue, sleep, recovery = 4.5, 2, 1.5
            if i == 15 and date.fromisoformat(when).weekday() == 6:
                fatigue, soreness = 4.8, 3.5
            if i == 3 and offset >= -2:
                soreness = 3
            if i == 17 and offset >= -7:
                soreness = 1.2 + (offset + 7) * 0.45
            if i == 21 and offset >= -7:
                recovery = min(4.8, 1.5 + (offset + 7) * 0.5)
            add(
                "wellness",
                f"wellness-{i}-{when}",
                player_id=player,
                date=when,
                fatigue=round(fatigue, 1),
                sleep_quality=round(sleep, 1),
                muscle_soreness=round(soreness, 1),
                stress=2.0,
                recovery=round(recovery, 1),
                wellness_score=None,
                scale_name="demo-1-5-no-clinical-meaning",
            )
    for i, start, end, recurrent in [
        (6, -12, None, False),
        (7, -65, -30, False),
        (8, -65, -30, False),
        (9, -65, -30, False),
        (10, -95, -70, False),
        (10, -5, None, True),
        (16, -140, -120, False),
    ]:
        add(
            "injuries",
            f"injury-{i}-{start}",
            player_id=uid(f"player-{i}"),
            start_date=ds(start),
            end_date=None if end is None else ds(end),
            body_area="Muslo derecho" if i % 2 else "Tobillo izquierdo",
            injury_type="Registro ficticio muscular" if i % 2 else "Registro ficticio articular",
            mechanism="Sin contacto",
            recurrence=recurrent,
            days_lost=None if end is None else end - start,
        )
    for i, severity in [(2, "low"), (3, "medium"), (6, "high"), (10, "low")]:
        add(
            "alerts",
            f"manual-{i}",
            player_id=uid(f"player-{i}"),
            occurred_at="2026-10-14T12:00:00Z",
            alert_type="software_demo",
            severity=severity,
            reason="Anotación ficticia del staff para revisar el seguimiento.",
            status="reviewed" if i == 10 else "pending",
            reviewed_at="2026-10-14T13:00:00Z" if i == 10 else None,
        )
    return data


def catalog() -> dict:
    players = {}
    for i, name in enumerate(NAMES, 1):
        player = uid(f"player-{i}")
        extras: dict = {"events": []}
        if i in (3, 17):
            extras["complaints"] = [
                {
                    "id": f"complaint-{i}",
                    "player_id": player,
                    "body_area": "Isquiotibiales" if i == 3 else "Gemelo",
                    "laterality": "derecho",
                    "intensity": 4 if i == 3 else 5,
                    "scale": "0–10 (demo)",
                    "since": ds(-2 if i == 3 else -7),
                    "trend": "Nueva" if i == 3 else "En aumento",
                }
            ]
            extras["events"].append(
                {
                    "id": f"complaint-event-{i}",
                    "date": ds(-2),
                    "kind": "soreness",
                    "title": "Molestia registrada",
                    "detail": "Registro manual ficticio del staff.",
                    "tone": "attention",
                }
            )
        if i in (7, 8, 9):
            extras["rtp"] = {
                "stage": {7: "rehab", 8: "partial", 9: "available"}[i],
                "updated_at": ds(-1),
                "recorded_by": "Staff demo",
            }
            extras["events"].append(
                {
                    "id": f"rtp-{i}",
                    "date": ds(-20),
                    "kind": "rtp_start",
                    "title": "Inicio de readaptación",
                    "detail": "Plan ficticio de seguimiento.",
                    "tone": "neutral",
                }
            )
        if i in (7, 8, 18, 24):
            extras["restrictions"] = [
                {
                    "id": f"restriction-{i}",
                    "player_id": player,
                    "description": "Trabajo individual sin contacto"
                    if i in (7, 24)
                    else "Minutos adaptados por el staff",
                    "recorded_at": ds(-2),
                    "recorded_by": "Staff demo",
                }
            ]
        if i in (19, 20):
            extras["physicalTests"] = []
            for index, offset in enumerate([-80, -60, -40, -20, -5]):
                for side in ["bilateral"] if i == 19 else ["left", "right"]:
                    value = (
                        32 + index * 1.5
                        if i == 19
                        else (220 + index * 6 if side == "left" else 270 + index * 2)
                    )
                    extras["physicalTests"].append(
                        {
                            "id": f"test-{i}-{index}-{side}",
                            "player_id": player,
                            "team_id": team(i),
                            "date": ds(offset),
                            "recorded_at": ds(offset) + "T12:00:00Z",
                            "side": side,
                            "protocol": "CMJ manos en cadera"
                            if i == 19
                            else "Dinamometría isométrica demo",
                            "metric": "Altura de salto" if i == 19 else "Fuerza",
                            "unit": "cm" if i == 19 else "N",
                            "value": value,
                        }
                    )
                    extras["events"].append(
                        {
                            "id": f"test-event-{i}-{index}-{side}",
                            "date": ds(offset),
                            "kind": "test",
                            "title": "Test físico",
                            "detail": f"Resultado ficticio: {value} {'cm' if i == 19 else 'N'}.",
                            "tone": "neutral",
                        }
                    )
        if i in (15, 4, 13):
            extras["events"].append(
                {
                    "id": f"match-{i}",
                    "date": "2026-10-10",
                    "kind": "match",
                    "title": "Partido",
                    "detail": "Partido de demostración.",
                    "tone": "neutral",
                }
            )
        players[f"P{i:03}"] = {
            "id": player,
            "name": name,
            "team": team(i),
            "scenario": CASES[i - 1],
            "extras": extras,
        }
    return {
        "source": "synthetic-software-v2",
        "sourceId": uid("source-v2"),
        "asOf": END.isoformat(),
        "players": players,
    }


if __name__ == "__main__":
    target = ROOT / "data/samples/synthetic.json"
    target.write_text(
        json.dumps(generate(), ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8"
    )
    target = ROOT / "frontend/mocks/catalog.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(catalog(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("Generated 25 fictional players, 4 squads, 168 days. No database writes.")
