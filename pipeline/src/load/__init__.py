import json

import psycopg
from psycopg import sql
from psycopg.types.json import Jsonb

from pipeline.src.transform import TABLES


def load_postgres(data: dict[str, list[dict]], database_url: str) -> dict[str, int]:
    """One transaction, stable IDs, no deletes. A failed batch rolls back all tables."""
    counts = {}
    with psycopg.connect(database_url, connect_timeout=10) as conn:
        for table in TABLES:
            rows = data[table]
            for row in rows:
                columns = list(row)
                query = sql.SQL(
                    "insert into public.{table} ({columns}) values ({values}) "
                    "on conflict (id) do update set {updates}"
                ).format(
                    table=sql.Identifier(table),
                    columns=sql.SQL(",").join(map(sql.Identifier, columns)),
                    values=sql.SQL(",").join(sql.Placeholder() for _ in columns),
                    updates=sql.SQL(",").join(
                        sql.SQL("{}=excluded.{}").format(sql.Identifier(c), sql.Identifier(c))
                        for c in columns
                        if c not in ("id", "created_at", "updated_at")
                    ),
                )
                conn.execute(
                    query, [Jsonb(v) if isinstance(v, (dict, list)) else v for v in row.values()]
                )
            counts[table] = len(rows)
    return counts


def fixture_sql(data: dict[str, list[dict]]) -> str:
    """Development-only insert script, idempotent and safe to run through SQL Editor/MCP."""
    if any(source["kind"] != "synthetic" for source in data["data_sources"]):
        raise ValueError("SQL fixture export accepts synthetic sources only")
    statements = ["begin;"]
    for table in TABLES:
        if not data[table]:
            continue
        # Identifiers come exclusively from TABLES; data is escaped as an SQL literal.
        payload = json.dumps(data[table], ensure_ascii=False).replace("'", "''")
        statements.append(
            f"insert into public.{table} select * from json_populate_recordset("
            f"null::public.{table}, '{payload}'::json) on conflict (id) do nothing;"
        )
    statements.append("commit;")
    return "\n".join(statements)
