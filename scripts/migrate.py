"""Apply pending SQL files transactionally using Supabase's migration ledger."""

import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]


def main():
    load_dotenv(ROOT / ".env")
    dsn = os.getenv("MIGRATION_DATABASE_URL")
    if not dsn:
        raise SystemExit("MIGRATION_DATABASE_URL is required (migration owner, not API role)")
    with psycopg.connect(dsn, connect_timeout=10) as conn:
        conn.execute("select pg_advisory_xact_lock(20261016)")
        conn.execute("create schema if not exists supabase_migrations")
        conn.execute(
            "create table if not exists supabase_migrations.schema_migrations "
            "(version text primary key, statements text[], name text)"
        )
        applied = {
            r[0] for r in conn.execute("select version from supabase_migrations.schema_migrations")
        }
        for path in sorted((ROOT / "database/migrations").glob("*.sql")):
            version, name = path.stem.split("_", 1)
            if version in applied:
                continue
            statement = path.read_text(encoding="utf-8")
            conn.execute(statement)
            conn.execute(
                "insert into supabase_migrations.schema_migrations(version, name, statements) "
                "values (%s, %s, %s)",
                (version, name, [statement]),
            )
            print(f"Applied {path.name}")


if __name__ == "__main__":
    main()
