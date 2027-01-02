"""The open laser scans from the ground on the corridor: fetch, reduce to cells, say what they show.

`reports/bed_evidence/PLAN.md`, A3.13, A3.14 and Amendment 4, fix every rule; all were committed
before a height of a scan was seen. The scans are OpenTopography's, DOI 10.5069/G9JQ0Z7V (static
laser scanner, July 2015 to May 2016, no day for a file), open without an account.

    uv run --with laspy==2.7.0 --with lazrs==0.9.0 python scripts/bed_evidence_scan.py fetch --yes
    uv run python scripts/bed_evidence_scan.py show --dem <GLO-30 crop> --work <scratch>

`fetch` reads one file at a time into memory (up to 448 MB, and about 2.5 GB while it is sorted),
gives it a ledger row with `retention: transient`, and keeps in `data/raw/bed_evidence/scan/` (not
in git) only its 8 m cells and its points within 150 m of the river line. It stops below 7 GB of
free disk. `show` needs the floors that `scripts/bed_evidence_report.py beds` left in `--work`; it
writes `reports/bed_evidence/heights.json` through the same code as the 8 m strips, and
`reports/bed_evidence/scan.json`, from which `table` prints the tables of `RESULTS.md`.

**No verdict comes out of this:** a scan is one witness without a day (PLAN section 7).
"""

# ruff: noqa: T201  (a script; progress goes to stdout)
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import io
import json
import shutil
import sys
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from types import ModuleType
from typing import Any

import numpy as np
from numpy.typing import NDArray

F64 = NDArray[np.float64]

ADAPTER = "scripts/bed_evidence_scan.py"
ADAPTER_VERSION = "0.1.0"
BASE = "https://opentopography.s3.sdsc.edu/dataspace/OTDS.072024.32645.1/pointcloud"
PAGE = "https://portal.opentopography.org/dataspace/dataset?opentopoID=OTDS.072024.32645.1"
FILES = {
    "trisuli_lidar_full_scene_UTM_45N": 448_057_862,
    "betrawahti_lidar_UTM_45N": 289_116_174,
    "syabru_landslide1_lidar_UTM_45N": 116_717_785,
    "syabru_landslide2_lidar_UTM_45N": 131_685_922,
}
"""The four files on the corridor and their sizes in bytes, as the server gave them."""
LICENCE = (
    "CC0-1.0 by the data page and the DataCite record; the survey report inside the dataset says "
    "'Use License: Not Provided'"
)
FREE_BYTES = 7_000_000_000
NEAR_M = 150.0
NEAR_MOST = 10_000_000
"""More points than this beside the river are not kept: one scan gave a file of 200 MB."""
BLOCK = 2_000_000


def load(name: str) -> ModuleType:
    """A script beside this one, as a module."""
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(f"{name}.py"))
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
    return sys.modules[name]


points: Any = load("bed_evidence_points")
lib: Any = points.lib
rules: Any = lib.rules


# --- fetch ----------------------------------------------------------------------------------------


def download(url: str, size: int) -> bytes:
    """The file in memory. A redirect is not followed: it would be a login page."""
    import httpx

    got = bytearray()
    with httpx.stream("GET", url, timeout=120, headers={"User-Agent": "research-client/1.0"}) as r:
        if r.status_code != 200:
            raise SystemExit(f"{url}: answer {r.status_code}; if it asks for a login, stop here")
        for part in r.iter_bytes(1 << 20):
            got += part
            if len(got) > size:
                raise SystemExit(
                    f"{url}: larger than the {size} bytes it had; look before you go on"
                )
    if len(got) != size:
        raise SystemExit(f"{url}: {len(got)} bytes instead of {size}")
    return bytes(got)


def blocks_of(body: bytes, name: str) -> Iterator[F64]:
    """The points of a LAZ file, some at a time. It must say that it is UTM zone 45N."""
    import laspy  # type: ignore  # not in the lock file: see the top

    with laspy.open(io.BytesIO(body)) as src:
        crs = b" ".join(v.record_data_bytes() for v in src.header.vlrs)
        if f'"{rules.EPSG}"'.encode() not in crs:
            raise SystemExit(f"{name}: does not say that it is EPSG {rules.EPSG}")
        for part in src.chunk_iterator(BLOCK):
            yield np.column_stack([part.x, part.y, part.z])


def near_river(blocks: Iterator[F64], line: F64, kept: list[F64]) -> Iterator[F64]:
    """Passes every block on and keeps its points within 150 m of the river line."""
    from scipy.spatial import cKDTree

    tree = cKDTree(line)
    for block in blocks:
        cell = np.floor(block[:, :2] / 8.0)
        cells, back = np.unique(cell, axis=0, return_inverse=True)
        far, _ = tree.query((cells + 0.5) * 8.0, distance_upper_bound=NEAR_M + 20.0)
        some = np.flatnonzero(np.isfinite(far)[back.ravel()])
        off, _ = tree.query(block[some, :2], distance_upper_bound=NEAR_M)
        kept.append(block[some[np.isfinite(off)]])
        yield block


def river_line(repo: Path) -> tuple[Any, F64]:
    """The river's frame, and points on its line no more than 5 m apart."""
    from serac.models.runout.corridor import load_frame

    frame = load_frame(repo / "data" / "aoi" / rules.AOI, rules.EPSG)
    p = np.asarray(frame.points, dtype=np.float64)
    along = np.r_[0.0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]
    at = np.arange(0.0, along[-1], 5.0)
    return frame, np.column_stack([np.interp(at, along, p[:, 0]), np.interp(at, along, p[:, 1])])


def record(repo: Path, file: Path, made_from: str) -> None:
    """A ledger row for a file that this script made out of a scan: nothing lies there without."""
    from serac.adapters.storage.manifest_ledger import JsonlManifestLedger, sha256_of_file
    from serac.domain.manifest import DataSource, ManifestEntry, ManifestStatus, Provenance

    JsonlManifestLedger(repo / "data/manifest.jsonl").append(
        ManifestEntry(
            source=DataSource.serac_artefact,
            product_id=f"bed_evidence/scan/{file.name.removesuffix('.npz')}",
            product_level="8 m cells or points near the river, made from a ground scan",
            aoi_id=rules.AOI,
            path=file.relative_to(repo).as_posix(),
            params={"made_from_sha256": made_from},
            sha256=sha256_of_file(file),
            size_bytes=file.stat().st_size,
            retrieved_at=datetime.now(tz=UTC),
            licence=LICENCE,
            licence_source_url=PAGE,
            provenance=Provenance.derived,
            status=ManifestStatus.fetched,
            adapter=ADAPTER,
            adapter_version=ADAPTER_VERSION,
        )
    )


def stage_fetch(args: argparse.Namespace) -> None:
    from serac.adapters.storage.manifest_ledger import JsonlManifestLedger
    from serac.domain.manifest import (
        DataSource,
        ManifestEntry,
        ManifestStatus,
        Provenance,
        Retention,
    )

    repo: Path = args.repo
    folder = repo / rules.RAW / "scan"
    todo = [n for n in FILES if not (folder / f"{n}.cells.npz").exists()]
    print(len(todo), "files,", round(sum(FILES[n] for n in todo) / 1e6), "MB to read in memory")
    if not args.yes:
        print("nothing was downloaded; add --yes")
        return
    ledger = JsonlManifestLedger(repo / "data/manifest.jsonl")
    _, line = river_line(repo)
    folder.mkdir(parents=True, exist_ok=True)
    for name in todo:
        if shutil.disk_usage(repo).free < FREE_BYTES:
            raise SystemExit("stopped: less than 7 GB free on this disk")
        url = f"{BASE}/{name}.laz"
        body = download(url, FILES[name])
        digest = hashlib.sha256(body).hexdigest()
        ledger.append(
            ManifestEntry(
                source=DataSource.source_document,
                product_id=f"bed_evidence/scan/{name}",
                product_level="ground-based laser scan, points (LAZ)",
                aoi_id=rules.AOI,
                path=f"{rules.RAW}/scan/{name}.laz",
                url=url,
                sha256=digest,
                size_bytes=len(body),
                retrieved_at=datetime.now(tz=UTC),
                licence=LICENCE,
                licence_source_url=PAGE,
                provenance=Provenance.real,
                status=ManifestStatus.fetched,
                retention=Retention.transient,
                time_start=datetime(2015, 7, 1, tzinfo=UTC),
                time_end=datetime(2016, 5, 31, tzinfo=UTC),
                adapter=ADAPTER,
                adapter_version=ADAPTER_VERSION,
                notes="DOI 10.5069/G9JQ0Z7V. Read in memory and never written to disk. The dates "
                "are those of the whole survey; the file has no day.",
            )
        )
        kept: list[F64] = []
        cells = points.scan_cells(near_river(blocks_of(body, name), line, kept), name)
        del body
        near = np.concatenate(kept)
        np.savez_compressed(folder / f"{name}.cells.npz", **cells)
        record(repo, folder / f"{name}.cells.npz", digest)
        if len(near) <= NEAR_MOST:
            whole = np.round(near * 4000.0).astype(np.int64)
            np.savez_compressed(folder / f"{name}.near.npz", xyz_quarter_mm=whole)
            record(repo, folder / f"{name}.near.npz", digest)
        print(name, cells["points"], "points;", int(np.isfinite(cells["z"]).sum()), "cells;",
              len(near), "points within 150 m of the line", flush=True)  # fmt: skip


# --- what one witness shows -----------------------------------------------------------------------


def word(value: dict[str, Any] | None) -> tuple[str, str]:
    """A witness's value for a bed in one of three words (A4.5). It is no verdict."""
    if value is None:
        return "silent", "a reading in too few pieces of the place"
    if value["too_high"] and value["too_deep"]:
        return "silent", "too high in one part of the place and too deep in another"
    if value["too_high"]:
        return "contradicts", "the bed is too high"
    if value["too_deep"]:
        return "contradicts", "the bed is too deep"
    if value["within"]:
        return "agrees", ""
    return "silent", "the floor was not seen in enough pieces; no surface over 15 m below the bed"


def shows(unit: Any, floors: dict[str, F64], works: Any, place: dict[str, Any]) -> dict[str, Any]:
    """What one unit shows at a place for each bed, by the code of `judge_bed`."""
    first, last = lib.bins_of(place)
    here = [r for r in unit.readings if first <= r["bin"] <= last]
    flagged = works.dam | works.bridge
    clear = sum(not flagged[r["bin"]] for r in here)
    out: dict[str, Any] = {
        "pieces": last - first + 1,
        "pieces_near_mapped_works": int(flagged[first : last + 1].sum()),
        "mapped_works": sorted({v for b in range(first, last + 1) for v in works.names.get(b, [])}),
        "pieces_read": len(here),
        "pieces_with_a_30_m_mean": sum(r["coarse"] is not None for r in here),
        "pieces_with_the_floor_seen": sum(r["seen"] for r in here),
    }
    for bed in rules.BEDS:
        found = lib.judge_bed([unit], floors, bed, place, works)
        said, values = [], {}
        for grid in rules.GRIDS:
            value = found[str(grid)]["witnesses"].get(unit.name)
            if value is None and len(here) >= rules.needed_bins(last - first + 1) > clear:
                said.append(("silent", "read only beside mapped works, where nothing is judged"))
            elif not here:
                said.append(("silent", "nothing was read here"))
            else:
                said.append(word(value))
            values[str(grid)] = None if value is None else value
        same = said[0][0] == said[1][0] and (said[0][0] != "contradicts" or said[0] == said[1])
        out[bed] = {
            "word": said[0][0] if same else "silent",
            "why": said[0][1]
            if same
            else "; ".join(
                f"at {g} m: {' '.join(w).strip()}" for g, w in zip(rules.GRIDS, said, strict=True)
            ),
            "values": values,
        }
    return out


def before_the_copy_test(window: Any, frame: Any) -> dict[int, dict[str, Any]]:
    """The lowest supported cell of each piece before the copy test takes cells away."""
    from scipy.spatial import cKDTree

    s, n = lib.along_river(window, frame, cKDTree(np.asarray(frame.points)))
    return {r["bin"]: r for r in rules.read_bins(window.z, s, n, window.cell_m)}


def unchecked(window: Any, frame: Any, ground: Any, sources: dict[str, Any], fit: Any) -> Any:
    """The same readings with the check of A3.14 left out and no shift. **Not by the plan.**"""
    from unittest.mock import patch

    passed = {
        "tied": True, "tied_by": "nothing: the check was left out", "shift_m": 0.0,
        "spread_m": lib.SCAN_SPREAD_M, "left_over_by_5_km": {},
        "sideways": fit or {"sideways_m": 0.0},
    }  # fmt: skip
    with patch.object(lib, "tie_scan", lambda *_: passed):
        return lib.read_unit([window], ground, frame, sources, epsg=rules.EPSG, scan=True)


def beside(reading: dict[str, Any], floors: dict[str, F64], works: Any) -> dict[str, Any]:
    """A reading with how far each bed's floor stands above it, for information."""
    b = reading["bin"]
    out = {**reading, "near_mapped_works": bool(works.dam[b] or works.bridge[b])}
    for kind in ("fine", "coarse"):
        for bed in rules.BEDS:
            for grid in rules.GRIDS:
                floor, low = float(floors[f"{bed}_{grid}"][b]), reading[kind]
                known = low is not None and np.isfinite(floor)
                out[f"{bed}_{grid}_minus_{kind}_m"] = round(floor - low, 1) if known else None
    return out


def by_halves(window: Any, ground: Any) -> dict[str, Any]:
    """The fit of A3.14 on each half of the cells, for information: how firm is the outcome?"""
    from dataclasses import replace

    seen = np.isfinite(window.z)
    if not seen.any():
        return {}
    x, y = float(np.median(window.x[seen])), float(np.median(window.y[seen]))
    parts = {
        "west": window.x < x, "east": window.x >= x, "south": window.y < y, "north": window.y >= y,
    }  # fmt: skip
    return {
        k: lib.sideways_fit([replace(window, z=np.where(half, window.z, np.nan))], ground)
        for k, half in parts.items()
    }


def describe(
    window: Any, frame: Any, ground: Any, sources: dict[str, Any], floors: dict[str, F64],
    works: Any, places: list[dict[str, Any]],
) -> dict[str, Any]:  # fmt: skip
    """One scan: its check, and what it shows by the plan or, if it is refused, apart from it."""
    unit = lib.read_unit([window], ground, frame, sources, epsg=rules.EPSG, scan=True)
    by_plan = bool(unit.tie["tied"])
    shown = unit if by_plan else unchecked(window, frame, ground, sources, unit.tie["sideways"])
    from scipy.spatial import cKDTree

    s, n = lib.along_river(window, frame, cKDTree(np.asarray(frame.points)))
    under = {int(b) for b in np.unique(s[np.abs(n) < rules.BELT_M] // rules.BIN_M)}
    raw = before_the_copy_test(window, frame)
    readings = [
        beside(r, floors, works)
        | {
            "fine_before_the_copy_test_m": raw[r["bin"]]["fine"],
            "offset_before_the_copy_test_m": raw[r["bin"]]["offset_m"],
        }
        for r in shown.readings
    ]
    rows = []
    for place in places:  # also those under the outline where the scan saw nothing
        first, last = lib.bins_of(place)
        if not any(first <= b <= last for b in under):
            continue
        rows.append(
            {k: place[k] for k in ("id", "kind", "km_from", "km_to")}
            | shows(shown, floors, works, place)
        )
    return {
        "scan": window.unit,
        "km_under_the_outline": [round(min(under) * 0.06, 2), round(max(under) * 0.06 + 0.06, 2)]
        if under
        else None,
        "cells_with_a_height": int(np.isfinite(window.z).sum()),
        "check": unit.tie,
        "check_by_halves_for_information": by_halves(window, ground),
        "refused": not by_plan,
        "by_the_plan": by_plan,
        "copy_test": shown.copies,
        "pieces_read": len(shown.readings),
        "pieces_with_the_floor_seen": sum(r["seen"] for r in shown.readings),
        "km_read": [shown.readings[0]["km"], shown.readings[-1]["km"]] if shown.readings else None,
        "places": rows,
        "readings": readings,
    }


def stage_show(args: argparse.Namespace) -> None:
    repo: Path = args.repo
    held = rules.held_scans(repo)
    if not held:
        raise SystemExit("no scan is held: run the stage `fetch` first")
    rules.stage_heights(args)  # the verdicts: all null, by the code of the strips
    floors = dict(np.load(lib.need(args.work / "bed_evidence_floors.npz", "the stage `beds`")))
    frame, _ = river_line(repo)
    geoid = lib.Geoid.of(repo)
    ground = lib.real_ground(repo, args.work, geoid)
    sources = lib.real_sources(repo, args.dem, lib.BOX)
    works = lib.load_works(repo, frame)
    places = json.loads((repo / rules.OUT / "places.json").read_text())["places"]
    out = {
        "what": "What each ground scan shows (PLAN.md A3.13, A3.14, Amendment 4). One witness "
        "without a day: no verdict. Where `by_the_plan` is false the scan was refused, and its "
        "places and readings stand apart from the plan and are no evidence by it.",
        "scans": [
            describe(
                points.read_scan(p, geoid, epsg=rules.EPSG),
                frame, ground, sources, floors, works, places,
            )
            for p in held
        ],
    }  # fmt: skip
    (repo / rules.OUT / "scan.json").write_text(json.dumps(out, indent=1) + "\n")
    stage_table(args)


def stage_table(args: argparse.Namespace) -> None:
    """The tables of `RESULTS.md`, from the record."""
    record = json.loads((args.repo / rules.OUT / "scan.json").read_text())
    print("| Scan | Radar cells | Up (m) | Sideways (m) | By the rule |")
    print("|---|---|---|---|---|")
    for s in record["scans"]:
        fit = s["check"]["sideways"] or {"cells": "under 200", "up_m": "", "sideways_m": ""}
        said = f"refused: {s['check']['why']}" if s["refused"] else "accepted"
        print(f"| {s['scan']} | {fit['cells']} | {fit['up_m']} | {fit['sideways_m']} | {said} |")
    for s in record["scans"]:
        if not s["places"]:
            continue
        quote = "" if s["by_the_plan"] else '"'
        print(f"\n{s['scan']}, {'by the plan' if s['by_the_plan'] else 'NOT BY THE PLAN'}\n")
        print("| Place | Pieces | Read | Floor seen | `patch-breach` | `lower-of-two` |")
        print("|---|---|---|---|---|---|")
        for p in s["places"]:
            cells = [
                f"{quote}{p[bed]['word']}{quote}" + (f": {p[bed]['why']}" if p[bed]["why"] else "")
                for bed in rules.BEDS
            ]
            print(f"| {p['id']} | {p['pieces']} | {p['pieces_read']} "
                  f"| {p['pieces_with_the_floor_seen']} | {cells[0]} | {cells[1]} |")  # fmt: skip
    for s in record["scans"]:
        if not s["readings"]:
            continue
        print(f"\n{s['scan']}, readings{'' if s['by_the_plan'] else ', NOT BY THE PLAN'}\n")
        heads = ["km", "Lowest (m)", "Off the line (m)", "Before the copy test: lowest, off (m)"]
        heads += ["Belt with data", "30 m mean (m)"]
        heads += [f"`{bed}` minus lowest, 60 / 30 m" for bed in rules.BEDS]
        print("| " + " | ".join(heads) + " |")
        print("|---|---|---|---|---|---|---|")
        for r in s["readings"]:
            gaps = [
                " / ".join(
                    "none" if (v := r[f"{bed}_{grid}_minus_fine_m"]) is None else f"{v:+.1f}"
                    for grid in rules.GRIDS
                )
                for bed in rules.BEDS
            ]
            mean = "none" if r["coarse"] is None else f"{r['coarse']:.1f}"
            first = [f"{r['km']:.2f}", f"{r['fine']:.1f}", f"{r['offset_m']:+.0f}"]
            raw = (r["fine_before_the_copy_test_m"], r["offset_before_the_copy_test_m"])
            first.append(f"{raw[0]:.1f}, {raw[1]:+.0f}")
            print("| " + " | ".join([*first, f"{100 * r['belt_share']:.0f} %", mean, *gaps]) + " |")


def main() -> None:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("stage", choices=("fetch", "show", "table"))
    parser.add_argument("--repo", type=Path, default=Path("."))
    parser.add_argument("--dem", type=Path, help="the ledgered corridor GLO-30 crop")
    parser.add_argument("--work", type=Path, help="scratch folder with the floors of the beds")
    parser.add_argument("--yes", action="store_true", help="download; without it nothing is")
    args = parser.parse_args()
    if args.stage == "show" and (args.dem is None or args.work is None):
        parser.error("show needs --dem and --work")
    getattr(sys.modules[__name__], f"stage_{args.stage}")(args)


if __name__ == "__main__":
    main()
