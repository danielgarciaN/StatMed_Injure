"""Contrato de acceso a datos. Los servicios no saben si detrás hay Postgres o ficheros.

Cada método devuelve filas "tal cual" (lista de diccionarios). Toda la lógica de
producto (estados, niveles, textos) vive en ``app/services``.
"""

from datetime import date
from typing import Any, Protocol

Row = dict[str, Any]


class Repository(Protocol):
    def teams(self) -> list[Row]: ...

    def players(self, team_id: str | None = None) -> list[Row]: ...

    def player(self, player_id: str) -> Row | None: ...

    def default_date(self, team_id: str) -> date | None:
        """Último día con suficientes cuestionarios respondidos en el equipo."""
        ...

    def daily(
        self,
        date_from: date,
        date_to: date,
        team_id: str | None = None,
        player_id: str | None = None,
    ) -> list[Row]:
        """Jugadora-día (Gold) unido a sus métricas derivadas (features)."""
        ...

    def alerts(
        self,
        date_from: date,
        date_to: date,
        team_id: str | None = None,
        player_id: str | None = None,
    ) -> list[Row]: ...

    def signals(
        self,
        date_from: date,
        date_to: date,
        team_id: str | None = None,
        player_id: str | None = None,
    ) -> list[Row]: ...

    def episodes(self, team_id: str | None = None, player_id: str | None = None) -> list[Row]: ...

    def sessions(self, player_id: str, date_from: date, date_to: date) -> list[Row]: ...

    def pipeline_run(self) -> Row | None:
        """Resumen de la última ejecución del pipeline (incluye reglas y vocabulario)."""
        ...

    def model_run(self) -> Row | None: ...

    def alert_reviews(self, alert_ids: list[str]) -> dict[str, Row]:
        """Estado de revisión guardado por el staff (sin fila = pendiente)."""
        ...

    def alert_actions(self, alert_ids: list[str]) -> dict[str, list[Row]]:
        """Actuaciones manuales del staff por alerta, de la más antigua a la más reciente."""
        ...

    def add_alert_action(self, row: Row) -> Row:
        """Guarda una actuación manual (solo inserción) y la devuelve con id y fecha."""
        ...

    def monitoring_profile(self, player_id: str) -> Row | None:
        """Perfil de seguimiento configurado por el staff (None = perfil por defecto)."""
        ...

    def team_model_outputs(self, team_id: str, day: date, model_type: str = "injury") -> list[Row]:
        """Salidas del modelo de los jugadores del equipo en ``day`` (vacío si no hay)."""
        ...

    def model_outputs(
        self, player_id: str, date_from: date, date_to: date, model_type: str = "injury"
    ) -> list[Row]:
        """Salidas de un tipo de modelo para un jugador en un periodo (orden por fecha)."""
        ...

    def data_dictionary(self) -> list[Row]: ...
