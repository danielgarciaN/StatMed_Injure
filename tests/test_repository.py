from pathlib import Path

from pipeline.run_pipeline import run
from pipeline.src.pipeline import run as legacy_run

ROOT = Path(__file__).resolve().parents[1]


def test_compatibility_entry_and_single_migration():
    assert legacy_run is run
    assert len(list((ROOT / "supabase/migrations").glob("*.sql"))) == 1
    assert not list((ROOT / "database").rglob("*.sql"))
