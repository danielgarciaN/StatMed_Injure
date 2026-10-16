import json
from datetime import date
from pathlib import Path
from typing import Any

from app.repositories.base import DATE_FIELDS, RESOURCES


class MockRepository:
    def __init__(self, path: Path):
        self.data = json.loads(path.read_text(encoding="utf-8"))
        sessions = {s["id"]: s for s in self.data["sessions"]}
        for metric in self.data["player_session_metrics"]:
            metric["date"] = sessions[metric["session_id"]]["date"]

    def rows(
        self,
        resource: str,
        *,
        player_id: str | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
        status: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        if resource not in RESOURCES:
            raise ValueError("Unknown resource")
        field = DATE_FIELDS.get(resource)
        rows = self.data[resource]
        if player_id:
            rows = [r for r in rows if r.get("player_id") == player_id]
        if field:
            if date_from:
                rows = [r for r in rows if r[field][:10] >= str(date_from)]
            if date_to:
                rows = [r for r in rows if r[field][:10] <= str(date_to)]
        if status:
            rows = [r for r in rows if r.get("status") == status]
        rows = sorted(
            rows,
            key=lambda r: (r.get(field or "external_id", ""), r["id"]),
            reverse=field is not None,
        )
        return rows[offset : offset + limit]

    def player(self, player_id: str) -> dict[str, Any] | None:
        return next((r for r in self.data["players"] if r["id"] == player_id), None)

    def overview_rows(self, as_of: date) -> dict[str, list[dict[str, Any]]]:
        return {
            name: self.rows(name, date_to=as_of, limit=len(self.data[name]))
            for name in (
                "players",
                "data_sources",
                "wellness",
                "availability",
                "player_session_metrics",
                "alerts",
            )
        }
