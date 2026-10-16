"""Load or export the committed synthetic fixture. Never reads study data."""

import argparse
import json
import os
from pathlib import Path

from dotenv import load_dotenv

from pipeline.src.load import fixture_sql, load_postgres

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--sql", type=Path, help="Export SQL instead of connecting")
    args = parser.parse_args()
    data = json.loads((ROOT / "data/samples/synthetic.json").read_text(encoding="utf-8"))
    if args.sql:
        args.sql.parent.mkdir(parents=True, exist_ok=True)
        args.sql.write_text(fixture_sql(data), encoding="utf-8")
        print("Synthetic SQL exported.")
    else:
        load_dotenv(ROOT / ".env")
        dsn = os.getenv("PIPELINE_DATABASE_URL")
        if not dsn:
            parser.error("PIPELINE_DATABASE_URL required")
        print(load_postgres(data, dsn))


if __name__ == "__main__":
    main()
