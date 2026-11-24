"""Compatibilidad de los zips objetivos antes de unir años (2020 + 2021).

    python -m src.ingestion.gps_compat [zip ...]   → data/bronze/objective_compatibility.json

Para cada zip, sin extraerlo:
- estructura de rutas (``<año>/<año-mes>/<fecha>/<fecha>-Team<X>-<uuid>.parquet``);
- columnas y tipos de una muestra de ficheros;
- muestreo (pasos de tiempo del GPS) y rango de velocidades (m/s);
- formato de IDs de jugador y rango de fechas.
Compara cada zip con el primero (referencia) y lista las diferencias. Si algo no coincide,
el pipeline NO debe unirlos hasta resolverlo (ver docs/data/gold-schema.md).
"""

import io
import json
import sys
import zipfile
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq

from src.ingestion.gps import MEMBER_RE
from src.utils.config import DATA_DIR, objective_zips

SAMPLE_FILES = 6


def _time_seconds(values) -> np.ndarray:
    parts = np.array([str(v).split(":") for v in values], dtype=object)
    return np.array([int(h) * 3600 + int(m) * 60 + float(s) for h, m, s in parts], dtype=float)


def inspect_zip(path: Path) -> dict:
    with zipfile.ZipFile(path) as archive:
        names = [n for n in archive.namelist() if n.endswith(".parquet")]
        matched = [MEMBER_RE.search(n) for n in names]
        valid = [m for m in matched if m]
        dates = sorted({m.group(1) for m in valid})
        players = sorted({m.group(2) for m in valid})
        depth = sorted({n.count("/") for n in names})
        picks = [names[int(i)] for i in np.linspace(0, len(names) - 1, SAMPLE_FILES)]
        schemas, steps, speeds = [], [], []
        for name in picks:
            table = pq.read_table(io.BytesIO(archive.read(name)))
            schemas.append({field.name: str(field.type) for field in table.schema})
            frame = table.select(["time", "speed"]).to_pandas()
            seconds = np.unique(_time_seconds(frame["time"].to_numpy()))
            if len(seconds) > 1:
                steps.append(float(np.median(np.diff(seconds))))
            speed = frame["speed"].to_numpy(dtype=float)
            speeds.append([float(np.nanpercentile(speed, 50)), float(np.nanmax(speed))])
    columns = schemas[0] if schemas else {}
    return {
        "file": path.name,
        "parquet_files": len(names),
        "names_matching_pattern": len(valid),
        "path_depth": depth,
        "date_range": [dates[0], dates[-1]] if dates else None,
        "days": len(dates),
        "players": len(players),
        "player_id_format_ok": all(
            p.startswith("Team") and len(p.split("-", 1)[1]) == 36 for p in players
        ),
        "columns": columns,
        "schema_identical_in_sample": all(s == columns for s in schemas),
        "gps_step_seconds_median": round(float(np.median(steps)), 3) if steps else None,
        "speed_p50_max_ms": [
            round(float(np.median([s[0] for s in speeds])), 2),
            round(max(s[1] for s in speeds), 2),
        ]
        if speeds
        else None,
        "player_ids": players,
    }


def compare(reports: list[dict]) -> list[str]:
    if not reports:
        return []
    reference = reports[0]
    issues = []
    for report in reports[1:]:
        name = report["file"]
        if report["columns"] != reference["columns"]:
            missing = set(reference["columns"]) - set(report["columns"])
            extra = set(report["columns"]) - set(reference["columns"])
            changed = {
                c
                for c in set(reference["columns"]) & set(report["columns"])
                if reference["columns"][c] != report["columns"][c]
            }
            issues.append(
                f"{name}: columnas distintas (faltan {sorted(missing)}, "
                f"sobran {sorted(extra)}, tipo distinto {sorted(changed)})"
            )
        if report["path_depth"] != reference["path_depth"]:
            issues.append(f"{name}: estructura de carpetas distinta {report['path_depth']}")
        if report["gps_step_seconds_median"] != reference["gps_step_seconds_median"]:
            issues.append(f"{name}: muestreo GPS distinto ({report['gps_step_seconds_median']} s)")
        if not report["player_id_format_ok"]:
            issues.append(f"{name}: formato de ID de jugador inesperado")
        if report["names_matching_pattern"] != report["parquet_files"]:
            issues.append(f"{name}: hay ficheros con nombre fuera del patrón")
        if report["speed_p50_max_ms"] and report["speed_p50_max_ms"][1] > 15:
            issues.append(f"{name}: velocidades máximas > 15 m/s (¿unidades?)")
    return issues


def main(paths: list[Path]) -> dict:
    reports = [inspect_zip(path) for path in paths]
    by_team: dict[str, set[str]] = {}
    for report in reports:
        team = report["file"].split("-")[1]
        by_team.setdefault(team, set())
        report["new_player_ids_vs_previous_years"] = len(set(report["player_ids"]) - by_team[team])
        by_team[team] |= set(report["player_ids"])
    result = {
        "zips": [{k: v for k, v in r.items() if k != "player_ids"} for r in reports],
        "issues": compare(reports),
    }
    result["compatible"] = not result["issues"]
    out = DATA_DIR / "bronze" / "objective_compatibility.json"
    out.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    return result


if __name__ == "__main__":
    targets = [Path(p) for p in sys.argv[1:]] or objective_zips()
    print(json.dumps(main(targets), indent=2, ensure_ascii=False))
