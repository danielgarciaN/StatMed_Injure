"""Bronze: copia intacta de la fuente + manifiesto de trazabilidad.

No se modifica ningún byte. El manifiesto guarda de dónde viene cada fichero, su hash
y cuándo se ingirió, para poder demostrar que Silver/Gold salen de estos datos.
"""

import hashlib
import json
import shutil
import zipfile
from datetime import UTC, datetime
from pathlib import Path

from src.utils.config import SOURCE


def _hash(path: Path, algorithm: str) -> str:
    digest = hashlib.new(algorithm)
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def ingest(source: Path, bronze_dir: Path) -> dict:
    """Ingiere ``subjective.zip`` (o una carpeta ya descomprimida, p. ej. la muestra)."""
    target = bronze_dir / "subjective"
    if target.exists():
        shutil.rmtree(target)
    bronze_dir.mkdir(parents=True, exist_ok=True)

    manifest: dict = {
        "source": SOURCE["name"],
        "doi": SOURCE["doi"],
        "url": SOURCE["url"],
        "version": SOURCE["version"],
        "license": SOURCE["license"],
        "ingested_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "origin": source.name,
    }
    if source.is_file():
        md5 = _hash(source, "md5")
        manifest["zip_sha256"] = _hash(source, "sha256")
        manifest["zip_md5"] = md5
        manifest["zip_md5_matches_zenodo"] = md5 == SOURCE["zip_md5"]
        with zipfile.ZipFile(source) as archive:
            archive.extractall(bronze_dir)
    else:
        manifest["is_sample"] = True
        shutil.copytree(source, target)

    manifest["files"] = [
        {
            "path": path.relative_to(target).as_posix(),
            "bytes": path.stat().st_size,
            "sha256": _hash(path, "sha256"),
        }
        for path in sorted(target.rglob("*"))
        if path.is_file()
    ]
    (bronze_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest
