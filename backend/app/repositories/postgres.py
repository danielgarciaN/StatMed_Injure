"""Repositorio Postgres (Supabase). SQL parametrizado; nunca se interpola texto del usuario."""

from datetime import date

from psycopg import errors
from psycopg_pool import ConnectionPool

from app.repositories.base import Row

# Mínimo de cuestionarios respondidos para considerar que un día "tiene datos".
MIN_REPORTS_FOR_DEFAULT_DATE = 10


class PostgresRepository:
    def __init__(self, pool: ConnectionPool):
        self.pool = pool

    def _query(self, sql: str, params: dict | None = None) -> list[Row]:
        with self.pool.connection() as connection:
            return connection.execute(sql, params or {}).fetchall()

    def _optional_query(self, sql: str, params: dict) -> list[Row]:
        """Tablas añadidas en la migración v3: si aún no existen, se tratan como vacías."""
        try:
            return self._query(sql, params)
        except errors.UndefinedTable:
            return []

    @staticmethod
    def _scope(team_id: str | None, player_id: str | None, alias: str = "") -> str:
        prefix = f"{alias}." if alias else ""
        clauses = []
        if team_id is not None:
            clauses.append(f"{prefix}team_id = %(team_id)s")
        if player_id is not None:
            clauses.append(f"{prefix}player_id = %(player_id)s")
        return "".join(f" and {clause}" for clause in clauses)

    def teams(self) -> list[Row]:
        return self._query(
            """
            select t.team_id, t.name, count(p.player_id) as players,
                   min(p.first_date) as first_date, max(p.last_date) as last_date
            from public.teams t join public.players p using (team_id)
            group by t.team_id, t.name order by t.team_id
            """
        )

    def players(self, team_id: str | None = None) -> list[Row]:
        return self._query(
            "select * from public.players where true"
            + self._scope(team_id, None)
            + " order by player_code",
            {"team_id": team_id},
        )

    def player(self, player_id: str) -> Row | None:
        rows = self._query(
            "select * from public.players where player_id = %(player_id)s",
            {"player_id": player_id},
        )
        return rows[0] if rows else None

    def default_date(self, team_id: str) -> date | None:
        rows = self._query(
            """
            select max(date) as date from (
              select d.date from public.player_days d
              join public.players p using (player_id)
              where d.team_id = %(team_id)s
                and not coalesce((to_jsonb(p) ->> 'is_synthetic')::boolean, false)
              group by d.date
              having count(*) filter (where d.wellness_reported) >= %(minimum)s
            ) days
            """,
            {"team_id": team_id, "minimum": MIN_REPORTS_FOR_DEFAULT_DATE},
        )
        return rows[0]["date"] if rows else None

    def daily(
        self,
        date_from: date,
        date_to: date,
        team_id: str | None = None,
        player_id: str | None = None,
    ) -> list[Row]:
        return self._query(
            """
            select d.*, f.*
            from public.player_days d
            join public.player_features f using (player_id, date)
            where d.date between %(date_from)s and %(date_to)s
            """
            + self._scope(team_id, player_id, "d")
            + " order by d.player_id, d.date",
            {
                "date_from": date_from,
                "date_to": date_to,
                "team_id": team_id,
                "player_id": player_id,
            },
        )

    def _dated(
        self, table: str, date_from: date, date_to: date, team_id: str | None, player_id: str | None
    ) -> list[Row]:
        return self._query(
            f"select * from public.{table} where date between %(date_from)s and %(date_to)s"
            + self._scope(team_id, player_id)
            + " order by date desc, player_id",
            {
                "date_from": date_from,
                "date_to": date_to,
                "team_id": team_id,
                "player_id": player_id,
            },
        )

    def alerts(self, date_from, date_to, team_id=None, player_id=None) -> list[Row]:
        return self._dated("alerts", date_from, date_to, team_id, player_id)

    def signals(self, date_from, date_to, team_id=None, player_id=None) -> list[Row]:
        return self._dated("signals", date_from, date_to, team_id, player_id)

    def episodes(self, team_id: str | None = None, player_id: str | None = None) -> list[Row]:
        return self._query(
            """
            select e.*, p.team_id from public.injury_episodes e
            join public.players p using (player_id) where true
            """
            + self._scope(team_id, None, "p")
            + self._scope(None, player_id, "e")
            + " order by e.start_date desc",
            {"team_id": team_id, "player_id": player_id},
        )

    def sessions(self, player_id: str, date_from: date, date_to: date) -> list[Row]:
        return self._query(
            """
            select * from public.training_sessions
            where player_id = %(player_id)s and date between %(date_from)s and %(date_to)s
            order by date, session_number
            """,
            {"player_id": player_id, "date_from": date_from, "date_to": date_to},
        )

    def alert_reviews(self, alert_ids: list[str]) -> dict[str, Row]:
        if not alert_ids:
            return {}
        rows = self._optional_query(
            "select * from public.alert_reviews where alert_id = any(%(ids)s)", {"ids": alert_ids}
        )
        return {row["alert_id"]: row for row in rows}

    def alert_actions(self, alert_ids: list[str]) -> dict[str, list[Row]]:
        if not alert_ids:
            return {}
        rows = self._optional_query(
            "select * from public.alert_actions where alert_id = any(%(ids)s) order by created_at",
            {"ids": alert_ids},
        )
        result: dict[str, list[Row]] = {}
        for row in rows:
            row["action_id"] = str(row["action_id"])
            result.setdefault(row["alert_id"], []).append(row)
        return result

    def add_alert_action(self, row: Row) -> Row:
        stored = self._query(
            "insert into public.alert_actions (alert_id, player_id, status, action, note, author) "
            "values (%(alert_id)s, %(player_id)s, %(status)s, %(action)s, %(note)s, %(author)s) "
            "returning *",
            row,
        )[0]
        return {**stored, "action_id": str(stored["action_id"])}

    def monitoring_profile(self, player_id: str) -> Row | None:
        rows = self._optional_query(
            "select * from public.player_monitoring_profiles where player_id = %(player_id)s",
            {"player_id": player_id},
        )
        return rows[0] if rows else None

    def team_model_outputs(self, team_id: str, day: date, model_type: str = "injury") -> list[Row]:
        return self._optional_query(
            """
            select o.* from public.model_outputs o
            join public.players p using (player_id)
            where p.team_id = %(team_id)s and o.date = %(day)s and o.model_type = %(type)s
            """,
            {"team_id": team_id, "day": day, "type": model_type},
        )

    def model_outputs(self, player_id, date_from, date_to, model_type="injury") -> list[Row]:
        return self._optional_query(
            """
            select * from public.model_outputs
            where player_id = %(player_id)s and model_type = %(type)s
              and date between %(date_from)s and %(date_to)s
            order by date
            """,
            {
                "player_id": player_id,
                "type": model_type,
                "date_from": date_from,
                "date_to": date_to,
            },
        )

    def pipeline_run(self) -> Row | None:
        rows = self._query("select summary from public.pipeline_runs order by run_id desc limit 1")
        return rows[0]["summary"] if rows else None

    def model_run(self) -> Row | None:
        rows = self._query("select summary from public.model_runs order by run_id desc limit 1")
        return rows[0]["summary"] if rows else None

    def data_dictionary(self) -> list[Row]:
        return self._query("select * from public.data_dictionary order by table_name")
