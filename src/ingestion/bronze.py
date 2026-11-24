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

from src.utils.config import OBJECTIVE_MD5, RAW_ZIP, SOURCE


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


def _location(zip_path: Path) -> str:
    """data/raw del repo o carpeta externa (SOCCERMON_OBJECTIVE_DIR)."""
    return "data/raw" if zip_path.resolve().parent == RAW_ZIP.parent.resolve() else "externa"


def objective_manifest(zips: list[Path], bronze_dir: Path) -> list[dict]:
    """Bronze de los datos objetivos: los zips (decenas de GB) se quedan en data/raw sin
    copiar ni extraer; aquí se registra su huella (tamaño, nº de ficheros, MD5) para la
    trazabilidad. El MD5 se calcula una sola vez y se reutiliza si el fichero no cambia.
    """
    path = bronze_dir / "objective_manifest.json"
    previous = (
        {item["file"]: item for item in json.loads(path.read_text())} if path.exists() else {}
    )
    entries = []
    for zip_path in zips:
        stat = zip_path.stat()
        cached = previous.get(zip_path.name)
        if cached and cached["bytes"] == stat.st_size and cached["mtime"] == int(stat.st_mtime):
            cached["md5_matches_zenodo"] = cached["md5"] == OBJECTIVE_MD5.get(zip_path.name)
            cached["location"] = _location(zip_path)
            entries.append(cached)
            continue
        with zipfile.ZipFile(zip_path) as archive:
            members = [info for info in archive.infolist() if not info.is_dir()]
        entries.append(
            {
                "file": zip_path.name,
                "bytes": stat.st_size,
                "mtime": int(stat.st_mtime),
                "members": len(members),
                "uncompressed_bytes": sum(info.file_size for info in members),
                "md5": (md5 := _hash(zip_path, "md5")),
                "md5_matches_zenodo": md5 == OBJECTIVE_MD5.get(zip_path.name),
                "location": _location(zip_path),
                "recorded_at": datetime.now(UTC).isoformat(timespec="seconds"),
                "doi": SOURCE["doi"],
            }
        )
    path.write_text(json.dumps(entries, indent=2), encoding="utf-8")
    return entries
