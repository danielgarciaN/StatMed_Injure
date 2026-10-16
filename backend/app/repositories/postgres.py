from datetime import date, timedelta
from typing import Any

from psycopg import Connection, sql
from psycopg_pool import ConnectionPool

from app.repositories.base import DATE_FIELDS, RESOURCES


class PostgresRepository:
    def __init__(self, pool: ConnectionPool[Connection[dict[str, Any]]]):
        self.pool = pool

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
        metrics = resource == "player_session_metrics"
        field = DATE_FIELDS.get(resource)
        query = sql.SQL("select t.*{extra} from public.{table} t {join} where true").format(
            extra=sql.SQL(", s.date" if metrics else ""),
            table=sql.Identifier(resource),
            join=sql.SQL("join public.sessions s on s.id=t.session_id" if metrics else ""),
        )
        params: list[Any] = []
        if player_id:
            query += sql.SQL(" and t.player_id = %s")
            params.append(player_id)
        date_column = sql.Identifier("s" if metrics else "t", field or "id")
        if field and date_from:
            query += sql.SQL(" and {} >= %s").format(date_column)
            params.append(date_from)
        if field and date_to:
            # Half-open UTC day boundary also includes evening alerts.
            query += sql.SQL(" and {} < %s").format(date_column)
            params.append(date_to + timedelta(days=1))
        if status:
            query += sql.SQL(" and t.status = %s")
            params.append(status)
        order = (
            date_column
            if field
            else sql.Identifier("t", "external_id" if resource == "players" else "id")
        )
        query += sql.SQL(" order by {} {}, t.id {} limit %s offset %s").format(
            order, sql.SQL("desc" if field else "asc"), sql.SQL("desc" if field else "asc")
        )
        params.extend([limit, offset])
        with self.pool.connection() as conn:
            return list(conn.execute(query, params).fetchall())

    def player(self, player_id: str) -> dict[str, Any] | None:
        with self.pool.connection() as conn:
            return conn.execute("select * from public.players where id=%s", (player_id,)).fetchone()

    def overview_rows(self, as_of: date) -> dict[str, list[dict[str, Any]]]:
        # Fixed number of queries; no per-player N+1 requests or truncated histories.
        with self.pool.connection() as conn:
            result = {
                "players": list(
                    conn.execute(
                        "select * from public.players where active order by external_id"
                    ).fetchall()
                ),
                "data_sources": list(
                    conn.execute("select * from public.data_sources order by name").fetchall()
                ),
            }
            for table in ("wellness", "availability"):
                result[table] = list(
                    conn.execute(
                        sql.SQL(
                            "select distinct on (player_id) * from public.{} "
                            "where date <= %s order by player_id, date desc, id desc"
                        ).format(sql.Identifier(table)),
                        (as_of,),
                    ).fetchall()
                )
            result["player_session_metrics"] = list(
                conn.execute(
                    "select distinct on (m.player_id) m.*, s.date "
                    "from public.player_session_metrics m "
                    "join public.sessions s on s.id=m.session_id where s.date <= %s "
                    "order by m.player_id, s.date desc, m.id desc",
                    (as_of,),
                ).fetchall()
            )
            result["alerts"] = list(
                conn.execute(
                    "select * from public.alerts where status='pending' and occurred_at < %s "
                    "order by occurred_at desc, id desc",
                    (as_of + timedelta(days=1),),
                ).fetchall()
            )
        return result
