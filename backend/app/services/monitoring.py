from datetime import date
from typing import Any

from app.repositories.base import Repository
from app.schemas.domain import TeamOverview


class PlayerNotFound(Exception):
    pass


class MonitoringService:
    def __init__(self, repository: Repository):
        self.repository = repository

    def player(self, player_id: str) -> dict[str, Any]:
        row = self.repository.player(player_id)
        if row is None:
            raise PlayerNotFound(player_id)
        return row

    def history(self, player_id: str, resource: str, **filters) -> list[dict[str, Any]]:
        self.player(player_id)
        return self.repository.rows(resource, player_id=player_id, **filters)

    def list_rows(self, resource: str, **filters) -> list[dict[str, Any]]:
        return self.repository.rows(resource, **filters)

    def overview(self, as_of: date) -> TeamOverview:
        data = self.repository.overview_rows(as_of)

        def latest(table: str, player_id: str) -> dict:
            rows = [r for r in data[table] if str(r["player_id"]) == player_id]
            return max(rows, key=lambda r: (str(r["date"]), str(r["id"]))) if rows else {}

        players = []
        for player in data["players"]:
            if not player["active"]:
                continue
            pid = str(player["id"])
            wellness = latest("wellness", pid)
            availability = latest("availability", pid)
            metrics = latest("player_session_metrics", pid)
            alerts = [
                a for a in data["alerts"] if str(a["player_id"]) == pid and a["status"] == "pending"
            ]
            levels = {"low": 1, "medium": 2, "high": 3}
            highest = max(
                (a["severity"] for a in alerts), key=lambda level: levels[level], default=None
            )
            priorities = [
                a["review_priority"] for a in alerts if a.get("review_priority") is not None
            ]
            players.append(
                {
                    "player_id": player["id"],
                    "display_name": player["display_name"],
                    "position": player.get("position"),
                    "photo_url": player.get("photo_url"),
                    "availability": availability.get("status"),
                    "availability_date": availability.get("date"),
                    "workload": metrics.get("session_rpe"),
                    "workload_date": metrics.get("date"),
                    "fatigue": wellness.get("fatigue"),
                    "wellness": wellness.get("wellness_score"),
                    "soreness": wellness.get("muscle_soreness"),
                    "wellness_date": wellness.get("date"),
                    "active_alerts": len(alerts),
                    "highest_alert_level": highest,
                    "review_priority": min(priorities) if priorities else None,
                }
            )
        return TeamOverview.model_validate(
            {"as_of": as_of, "sources": data["data_sources"], "players": players}
        )
