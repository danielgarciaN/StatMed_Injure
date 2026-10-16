import argparse
import hashlib
import json
import os
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from dotenv import load_dotenv

from pipeline.src.extract import JsonExtractor
from pipeline.src.features import build_gold
from pipeline.src.load import load_postgres
from pipeline.src.transform import records, transform

ROOT = Path(__file__).resolve().parents[2]


def run(source: Path, data_dir: Path, database_url: str | None = None) -> dict:
    run_id = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:8]
    raw = JsonExtractor(source).extract()
    for layer in ("bronze", "silver", "gold"):
        (data_dir / layer / run_id).mkdir(parents=True, exist_ok=False)
    (data_dir / "bronze" / run_id / "source.json").write_bytes(raw)
    manifest: dict = {
        "run_id": run_id,
        "source_sha256": hashlib.sha256(raw).hexdigest(),
        "pipeline_version": "0.1.0",
        "started_at": datetime.now(UTC).isoformat(),
        "status": "started",
    }
    manifest_path = data_dir / "bronze" / run_id / "manifest.json"
    try:
        silver = transform(raw)
        gold = build_gold(silver)
        for layer, frames in (("silver", silver), ("gold", gold)):
            (data_dir / layer / run_id / "canonical.json").write_text(
                json.dumps(records(frames), ensure_ascii=False, indent=2, allow_nan=False),
                encoding="utf-8",
            )
        data = records(gold)
        manifest["counts"] = {t: len(rows) for t, rows in data.items()}
        manifest["loaded"] = database_url is not None
        if database_url:
            load_postgres(data, database_url)
        manifest["status"] = "success"
    except Exception:
        manifest["status"] = "failed"
        raise
    finally:
        manifest["finished_at"] = datetime.now(UTC).isoformat()
        manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def main():
    parser = argparse.ArgumentParser(description="Canonical ETL; no ML or medical rules")
    parser.add_argument("--input", type=Path, default=ROOT / "data/samples/synthetic.json")
    parser.add_argument("--data-dir", type=Path, default=ROOT / "data")
    parser.add_argument("--load", action="store_true", help="Load Gold into PostgreSQL")
    args = parser.parse_args()
    load_dotenv(ROOT / ".env")
    dsn = os.getenv("PIPELINE_DATABASE_URL") if args.load else None
    if args.load and not dsn:
        parser.error("PIPELINE_DATABASE_URL is required with --load")
    print(json.dumps(run(args.input, args.data_dir, dsn), indent=2))


if __name__ == "__main__":
    main()
