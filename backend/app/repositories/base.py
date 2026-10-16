from datetime import date
from typing import Any, Protocol


class Repository(Protocol):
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
    ) -> list[dict[str, Any]]: ...

    def player(self, player_id: str) -> dict[str, Any] | None: ...

    def overview_rows(self, as_of: date) -> dict[str, list[dict[str, Any]]]: ...


DATE_FIELDS = {
    "player_session_metrics": "date",
    "wellness": "date",
    "availability": "date",
    "injuries": "start_date",
    "alerts": "occurred_at",
    "physical_tests": "date",
    "derived_metrics": "date",
    "sessions": "date",
}
RESOURCES = {"players", "data_sources", *DATE_FIELDS}
