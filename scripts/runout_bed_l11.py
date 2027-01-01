"""Measure launch condition L11 of the new ensemble on every river bed, at 60 m and at 30 m.

L11 (`reports/runout_v2/PREREGISTRATION.md`, amendments 1, 6, 11 and 12) allows at most 0.5 million
m3 of fill in basins that touch the edge of the model domain, and no fill deeper than 10 m within
90 m of the mapped river line. It also refuses a bed that leaves out part of the mapped corridor,
adds ground or outlets without declaring them, or lets a side outlet take the river.
`serac.models.runout.bed_check` is the one definition. This script does not repeat it, and takes
the limits from it. What the script adds is the list of ponds behind the two numbers. The list is
counted separately, and the script stops unless it adds up to what `measure` says.

    layers RES     (scripts/runout_bed_report.py) the elevation sources, into `--work`
    measure RES    build every bed and measure it, into `--work`
    evidence RES   profiles of every elevation source at the ponds that break a limit, into `--work`
    write          `reports/runout_bed/l11.json` and `l11_profiles.csv`
    compare        `reports/runout_bed/comparison.json`: `patch-breach` beside `glo-breach` and
                   `lower-of-two`. It needs `runout_bed_report.py bed` for the three, at both grids

Two more things are measured, neither of them part of L11:

- **fill above the bed's own ground.** L11 counts from the raw GLO-30 ground. A bed that first
  lowers its channel can then hold a pond that L11 sees only in part. The same two quantities are
  therefore also counted from the surface the pond was filled on (`surface_before`).
- **three diagnostics**, which are not beds and which nothing may run on. `glo-breach` without
  its cut limits shows what the limits leave standing. `lower-of-two` with every ASTER patch kept
  that SRTM agrees with shows whether that bed's result hangs on believing AW3D30 against the other
  two (DESIGN.md Amendment 3). `patch-breach` with the same patches no longer counted as patches
  shows whether that bed meets L11 only by cutting ground that SRTM shows too (Amendment 4, D3).

No flow model is run and nothing here reads an arrival time or a reach. The numbers of
`multi-source`, of `lower-of-two` and of its diagnostic rest on AW3D30, which the project's owner
accepted under JAXA's general terms on 27 December 2026 (`docs/DATA_SOURCES.md`). The SRTM and
AW3D30 profiles, and by how much `lower-of-two` lowers each reach, stay in `--work`.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import importlib.util
import json
import pickle
import sys
from dataclasses import replace
from pathlib import Path
from types import ModuleType
from typing import Any

import numpy as np

from serac.models.runout import bed as bedlib
from serac.models.runout import bed_check as serac_bed_check
from serac.models.runout import bed_layers

BED_CHECK_PATH = "src/serac/models/runout/bed_check.py"
BED_CHECK_SHA256 = "78c2c4a5e418e84ff9c80e56ab15b520e9c9153079edd0c54de4284944dc8d8a"
"""The definition of L11 the committed numbers were measured with. If the module changes, this stops
the script and a test fails: measure again, then name the new one."""

RESOLUTIONS = (60, 30)
UNLIMITED = "glo-breach-without-cut-limits"
LOWER = "lower-of-two"
SRTM_HEARD = "lower-of-two-where-srtm-does-not-object"
PATCH = "patch-breach"
PATCH_SRTM_HEARD = "patch-breach-where-srtm-does-not-object"
DIAGNOSTIC_ONLY = (UNLIMITED, SRTM_HEARD, PATCH_SRTM_HEARD)
BEDS = ("today", *bedlib.BEDS, *DIAGNOSTIC_ONLY)
FROM_AW3D30 = ("multi-source", LOWER, SRTM_HEARD)
CREDIT = (
    "Elevation data: ALOS World 3D-30m (AW3D30) v3.2, original data provided by JAXA. It is used "
    "in " + ", ".join(FROM_AW3D30)
)
STRUCTURE_REACH_M = 1000.0
BARRIER_CUT_M = 14.1
"""Three times the 4.7 m default error of DESIGN.md section 3.2: more than this is not error."""


def say(*parts: Any) -> None:
    sys.stdout.write(" ".join(str(p) for p in parts) + "\n")


def bed_check(repo: Path) -> ModuleType:
    """`serac.models.runout.bed_check`, if it is the definition named above."""
    found = hashlib.sha256((repo / BED_CHECK_PATH).read_bytes()).hexdigest()
    if found != BED_CHECK_SHA256:
        raise ValueError(f"bed_check.py hashes to {found}, not to the definition measured against")
    return serac_bed_check


# --- the ponds behind the two numbers -------------------------------------------------------------


def ponds(
    fill: np.ndarray, mask: np.ndarray, offset: np.ndarray, area: float, check: ModuleType
) -> tuple[np.ndarray, list[dict[str, Any]]]:
    """Number the patches of `fill` (across faces and corners), and describe each."""
    from scipy import ndimage

    ring = np.ones((3, 3))
    labels, count = ndimage.label(fill > 0.0, structure=ring)
    index = np.arange(1, count + 1)
    if not count:
        return labels, []
    at_edge = (
        mask & ndimage.binary_dilation(np.pad(~mask, 1, constant_values=True), ring)[1:-1, 1:-1]
    )
    near = np.where(mask & (np.abs(offset) <= check.RIVER_HALF_WIDTH_M), fill, 0.0)
    volume = ndimage.sum(fill, labels, index) * area
    deepest = ndimage.maximum(fill, labels, index)
    river = ndimage.maximum(near, labels, index)
    edge = ndimage.maximum(at_edge, labels, index) > 0
    return labels, [
        {
            "patch": int(k),
            "volume_m3": float(volume[k - 1]),
            "deepest_fill_m": float(deepest[k - 1]),
            "deepest_fill_near_river_m": float(river[k - 1]),
            "touches_edge": bool(edge[k - 1]),
        }
        for k in index
    ]


def over_the_limits(found: list[dict[str, Any]], check: ModuleType) -> list[dict[str, Any]]:
    """Every pond too deep near the river, and the largest edge ponds until the rest would pass."""
    edge = sorted((p for p in found if p["touches_edge"]), key=lambda p: p["volume_m3"])
    allowed, total = set(), 0.0
    for p in edge:
        total += p["volume_m3"]
        if total <= check.EDGE_FILL_MAX_M3:
            allowed.add(p["patch"])
    out = []
    for p in found:
        breaks = []
        if p["touches_edge"] and p["patch"] not in allowed:
            breaks.append("edge")
        if p["deepest_fill_near_river_m"] > check.RIVER_FILL_MAX_M:
            breaks.append("river")
        if breaks:
            out.append({**p, "breaks": breaks})
    return sorted(out, key=lambda p: -p["volume_m3"])


def own_ground_fill(terrain: Any, check: ModuleType) -> np.ndarray:
    """Fill above the surface each pond was filled on, rather than above raw GLO-30."""
    ground = terrain.elevation_raw if terrain.bed is None else terrain.bed.surface_before
    change = np.where(
        terrain.domain_mask, np.asarray(terrain.elevation, dtype=np.float64) - ground, 0.0
    )
    return np.where(change > check.FILLED_M, change, 0.0)


def totals(found: list[dict[str, Any]]) -> tuple[float, float]:
    """`(fill in ponds at the edge, deepest fill near the river)`."""
    return (
        float(sum(p["volume_m3"] for p in found if p["touches_edge"])),
        float(max((p["deepest_fill_near_river_m"] for p in found), default=0.0)),
    )


def nearest_structures(
    structures: tuple[bedlib.Structure, ...], first_m: float, last_m: float
) -> list[dict[str, Any]]:
    """Mapped river works within 1 km along the river of a pond, and how far from its ends."""
    out = []
    for s in structures:
        away = max(first_m - s.chainage_m, s.chainage_m - last_m, 0.0)
        if away <= STRUCTURE_REACH_M:
            out.append(
                {
                    "structure_id": s.structure_id,
                    "name": s.name or None,
                    "chainage_m": round(s.chainage_m),
                    "offset_m": round(s.offset_m),
                    "metres_from_pond_along_river": round(away),
                }
            )
    return out


def measure_bed(
    terrain: Any,
    structures: tuple[bedlib.Structure, ...],
    check: ModuleType,
    repo: Path | None = None,
) -> dict[str, Any]:
    """L11 on one bed by `bed_check.measure`, and the ponds that make it up.

    With `repo`, the bed is also held against the mapped corridor there, as the launch check does.
    """
    corridor = None if repo is None else check.mapped_corridor(repo, terrain)
    m = check.measure(terrain, corridor)
    problems = [*m.problems, *([] if repo is None else check.map_problems(repo, terrain))]
    area = terrain.cell_area_m2
    mask = terrain.domain_mask
    raw = np.asarray(terrain.elevation_raw, dtype=np.float64)
    change = np.where(mask, np.asarray(terrain.elevation, dtype=np.float64) - raw, 0.0)
    fill = np.where(change > check.FILLED_M, change, 0.0)
    offset, chainage = np.asarray(terrain.offset_m), np.asarray(terrain.chainage_m)
    labels, found = ponds(fill, mask, offset, area, check)
    edge, river = totals(found)
    if not np.isclose(edge, m.edge_fill_volume_m3, rtol=1e-9, atol=1e-6) or river != (
        m.river_fill_max_m
    ):
        raise AssertionError(f"the ponds give {edge}, {river}; bed_check.measure gives {m}")
    own_edge, own_river = totals(
        ponds(own_ground_fill(terrain, check), mask, offset, area, check)[1]
    )

    owner = np.zeros(mask.shape, dtype=np.int64)
    records: dict[int, bedlib.Depression] = {}
    if terrain.bed is not None:
        table = terrain.bed.alterations
        owner[table["row"], table["col"]] = table["depression_id"]
        records = {d.depression_id: d for d in terrain.bed.depressions}
    listed = []
    for p in over_the_limits(found, check):
        cells = labels == p.pop("patch")
        low = np.unravel_index(int(np.argmax(np.where(cells, fill, 0.0))), fill.shape)
        first, last = float(chainage[cells].min()), float(chainage[cells].max())
        d = records.get(int(owner[low]))
        listed.append(
            {
                "from_m": round(first),
                "to_m": round(last),
                "deepest_at_m": round(float(chainage[low])),
                "offset_m": round(float(offset[low])),
                **p,
                "depression_id": d.depression_id if d else None,
                "evidence": d.evidence if d else None,
                "limit_exceeded": d.limit_exceeded if d else None,
                "structures_within_1_km": nearest_structures(structures, first, last),
            }
        )
    return {
        "edge_fill_volume_m3": m.edge_fill_volume_m3,
        "river_fill_max_m": m.river_fill_max_m,
        "fill_volume_m3": m.fill_volume_m3,
        "edge_limit_met": m.edge_fill_volume_m3 <= check.EDGE_FILL_MAX_M3,
        "river_limit_met": m.river_fill_max_m <= check.RIVER_FILL_MAX_M,
        "above_the_beds_own_ground": {
            "edge_fill_volume_m3": own_edge,
            "river_fill_max_m": own_river,
            "both_limits_met": own_edge <= check.EDGE_FILL_MAX_M3
            and own_river <= check.RIVER_FILL_MAX_M,
        },
        "standing_basins_m3": None
        if terrain.bed is None
        else float(
            (terrain.bed.spill_surface - terrain.bed.elevation)[terrain.bed.kept_mask].sum() * area
        ),
        "river_cut_max_m": m.river_cut_max_m,
        "bed_sha256": m.fingerprint,
        "corner_links_shut_by_side_outlets": m.links_shut,
        "refused_because": problems,
        "meets_l11": m.acceptable and not problems,
        "ponds_over_a_limit": listed,
    }


# --- stages ---------------------------------------------------------------------------------------


def report_script(repo: Path) -> ModuleType:
    """`scripts/` is not a package, so `runout_bed_report.py` is loaded from its file."""
    path = repo / "scripts" / "runout_bed_report.py"
    spec = importlib.util.spec_from_file_location("runout_bed_report_for_l11", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def bed_spec(bed: str) -> bedlib.BedSpec:
    if bed == UNLIMITED:
        return replace(bedlib.BEDS["glo-breach"], max_cut_depth_m=1.0e6, max_cut_length_m=1.0e5)
    return bedlib.BEDS[{SRTM_HEARD: LOWER, PATCH_SRTM_HEARD: PATCH}.get(bed, bed)]


def srtm_supports(layers: bedlib.NativeLayers, extra: Any) -> np.ndarray:
    """Native cells patched from ASTER where SRTM is not lower than the patch by more than error.

    SRTM is first shifted onto GLO-30 the way AW3D30 is. A patch that is itself SRTM says nothing.
    """
    chainage = np.nan_to_num(extra["s"].astype(np.float64))
    belt = extra["mask"] & (np.abs(extra["n"]) < 90.0)
    srtm = extra["srtm"].astype(np.float64)
    shift = bedlib.aw3d_offset(replace(layers, aw3d=srtm), chainage, belt, bedlib.BEDS[LOWER])
    supported = srtm - shift >= layers.glo - BARRIER_CUT_M
    return np.asarray(belt & (layers.flm == bedlib.FLM_ASTER) & supported)


def build(args: argparse.Namespace, bed: str) -> Any:
    """The terrain of one bed, kept in `--work` because a 30 m bed takes a minute."""
    kept: Path = args.work / f"l11_terrain_{bed}_{int(args.res)}.pkl.gz"
    if kept.exists():
        with gzip.open(kept, "rb") as handle:
            return pickle.load(handle)  # written below
    report = report_script(args.repo)
    inputs = None
    if bed != "today":
        layers, extra = report.cached_layers(args, args.res)
        if bed == SRTM_HEARD:
            layers = replace(
                layers, aw3d=np.where(srtm_supports(layers, extra), np.nan, layers.aw3d)
            )
        if bed == PATCH_SRTM_HEARD:
            assert layers.flm is not None
            heard = srtm_supports(layers, extra)
            layers = replace(layers, flm=np.where(heard, bedlib.FLM_EDITED, layers.flm))
        inputs = bedlib.BedInputs(bed_spec(bed), layers, structures_on(args, report))
    terrain = report.terrain_on(args, args.res, inputs)
    with gzip.open(kept, "wb", 1) as handle:
        pickle.dump(terrain, handle, protocol=5)
    return terrain


def structures_on(args: argparse.Namespace, report: ModuleType) -> tuple[bedlib.Structure, ...]:
    _, frame, _ = report.grid_and_frame(args.repo, args.res)
    return bed_layers.load_structures(args.repo / bed_layers.OSM_FIXTURE, frame)


def stage_measure(args: argparse.Namespace) -> None:
    check = bed_check(args.repo)
    structures = structures_on(args, report_script(args.repo))
    for bed in BEDS:
        out = measure_bed(build(args, bed), structures, check, args.repo)
        (args.work / f"l11_{bed}_{int(args.res)}.json").write_text(json.dumps(out, indent=1))
        say(
            f"{bed} {int(args.res)} m: edge {out['edge_fill_volume_m3']:.0f} m3, river "
            f"{out['river_fill_max_m']:.2f} m, {len(out['ponds_over_a_limit'])} ponds over"
        )


def stage_evidence(args: argparse.Namespace) -> None:
    """What every source shows at the ponds that `glo-breach` leaves over a limit.

    `barrier` is the ground the diagnostic bed cuts by more than 14.1 m to drain the pond.
    `both_show` is the lower of GLO-30 and the other source: ground that a cut may not call false.
    """
    report = report_script(args.repo)
    layers, extra = report.cached_layers(args, args.res)
    terrain, free = build(args, "glo-breach"), build(args, UNLIMITED)
    b = free.bed
    raw = np.asarray(terrain.elevation_raw, dtype=np.float64)
    chainage = np.asarray(terrain.chainage_m, dtype=np.float64)
    offset = np.asarray(terrain.offset_m, dtype=np.float64)
    belt = terrain.domain_mask & ~terrain.bed.extension_mask & (np.abs(offset) < 90.0)
    factor = layers.glo.shape[0] // raw.shape[0]
    owner = np.zeros(raw.shape, dtype=np.int64)
    owner[b.alterations["row"], b.alterations["col"]] = b.alterations["depression_id"]
    own = np.zeros(raw.shape, dtype=np.int64)
    table = terrain.bed.alterations
    own[table["row"], table["col"]] = table["depression_id"]
    lowest = {}
    for name, values in (("aw3d30", layers.aw3d), ("srtm", extra["srtm"].astype(np.float64))):
        shift = bedlib.aw3d_offset(replace(layers, aw3d=values), chainage, belt, terrain.bed.spec)
        under = bedlib._blocks(values, factor)
        lowest[name] = np.where(np.isfinite(under), under, np.inf).min(axis=2) - shift
    out = []
    for p in json.loads((args.work / f"l11_glo-breach_{int(args.res)}.json").read_text())[
        "ponds_over_a_limit"
    ]:
        number = p["depression_id"]
        need = b.depressions[number - 1]
        cut = (owner == number) & (b.surface_before - b.elevation > 0.01)
        barrier = cut & (b.surface_before - b.elevation > BARRIER_CUT_M)
        cells = np.repeat(np.repeat(barrier, factor, 0), factor, 1)
        classes, counts = np.unique(layers.flm[cells], return_counts=True)
        body = belt & (own == number) & (terrain.bed.elevation - terrain.bed.surface_before > 0.01)
        ground = np.fmin(raw, b.surface_before)
        out.append(
            {
                "depression_id": number,
                "pond_from_m": p["from_m"],
                "pond_to_m": p["to_m"],
                "cut_needed_m": need.max_cut_m,
                "cut_length_needed_m": need.cut_length_m,
                "barrier_from_m": float(chainage[barrier].min()),
                "barrier_to_m": float(chainage[barrier].max()),
                "barrier_native_cells": int(cells.sum()),
                "barrier_share_by_filling_mask": {
                    str(int(k)): float(n / cells.sum())
                    for k, n in zip(classes, counts, strict=True)
                },
                "barrier_share_with_height_error": float(np.isfinite(layers.hem[cells]).mean()),
                "barrier_share_flagged_water": float(
                    np.isin(extra["wbm"][cells], (1, 2, 3)).mean()
                ),
                "glo30_pond_floor_range_m": float(np.ptp(terrain.bed.surface_before[body])),
                "withheld": {
                    name: {
                        "barrier_above_source_max_m": float((ground - z)[barrier].max()),
                        "cut_below_both_max_m": float(
                            (np.fmin(ground, z) - b.elevation)[cut].max()
                        ),
                        "cut_cells": int(cut.sum()),
                        "cut_cells_over_14m_below_both": int(
                            (np.fmin(ground, z) - b.elevation > BARRIER_CUT_M)[cut].sum()
                        ),
                        "source_above_glo30_at_pond_low_m": float(
                            (z - ground)[body][np.argmin(ground[body])]
                        ),
                    }
                    for name, z in lowest.items()
                },
            }
        )
    (args.work / f"l11_evidence_{int(args.res)}.json").write_text(json.dumps(out, indent=1))
    lowered = floor_reaches(args, layers, extra)
    (args.work / f"l11_reaches_{int(args.res)}.json").write_text(json.dumps(lowered, indent=1))
    (args.work / "l11_scatter.json").write_text(json.dumps(srtm_scatter(extra), indent=1))
    profile(args, extra, layers)
    say(json.dumps(out, indent=1))


def srtm_scatter(extra: Any) -> dict[str, dict[str, float]]:
    """How closely GLO-30 follows SRTM in the gorge (km 4 to 20), by what GLO-30 was patched from.

    The scatter of GLO-30 minus SRTM once a median over 5 by 5 native cells is taken off, as 1.4826
    times the median absolute value. Patches as close to it as SRTM itself are no second witness.
    """
    from scipy import ndimage

    away = np.nan_to_num(extra["glo_nearest"].astype(np.float64) - extra["srtm"])
    away -= ndimage.median_filter(away, 5)
    chainage = np.nan_to_num(extra["s"])
    gorge = extra["mask"] & (np.abs(extra["n"]) < 90.0) & (chainage > 4e3) & (chainage < 2e4)
    names = {"tandemx": 2, "aster_patch": 3, "srtm90_patch": 4, "srtm30_patch": 5}
    out = {}
    for name, number in names.items():
        cells = gorge & (extra["flm"] == number)
        scatter = 1.4826 * float(np.median(np.abs(away[cells])))
        out[name] = {"cells": int(cells.sum()), "scatter_m": round(scatter, 1)}
    return out


def floor_reaches(
    args: argparse.Namespace, layers: bedlib.NativeLayers, extra: Any
) -> list[dict[str, Any]]:
    """Where `lower-of-two` lowers the river by more than the error in step 2, and who agrees."""
    terrain = build(args, LOWER)
    b = terrain.bed
    ground = np.asarray(terrain.elevation_raw, dtype=np.float64)
    drop = np.where(b.domain_mask, ground - b.surface_before, 0.0)
    over = drop > BARRIER_CUT_M
    chainage = np.asarray(terrain.chainage_m, dtype=np.float64)
    factor = layers.glo.shape[0] // drop.shape[0]
    support = bedlib._blocks(srtm_supports(layers, extra), factor)
    patched = bedlib._blocks(layers.flm, factor)
    out = []
    for r in b.lowered_reaches:
        cells = over & (chainage >= r.from_m - 1.0) & (chainage <= r.to_m + 1.0)
        aster = patched[cells] == bedlib.FLM_ASTER
        srtm = np.isin(patched[cells], (bedlib.FLM_SRTM90, bedlib.FLM_SRTM30))
        out.append(
            {
                "from_m": round(r.from_m),
                "to_m": round(r.to_m),
                "cells": r.cells,
                "evidence": r.evidence,
                "aster_patch_share": round(float(aster.mean()), 2),
                "srtm_patch_share": round(float(srtm.mean()), 2),
                "aster_patch_that_srtm_agrees_with_share": round(
                    float((aster & support[cells]).mean()), 2
                ),
                "structure_ids": list(r.structure_ids),
                "withheld": {
                    "max_lowering_m": r.max_lowering_m,
                    "deepest_at_m": r.deepest_at_m,
                },
            }
        )
    return out


REACHES_KM = ((11.4, 15.6), (16.8, 19.2), (21.0, 24.0), (50.0, 52.2))
"""The river around the ponds `glo-breach` leaves over a limit at either grid, and what is below."""


def profile(args: argparse.Namespace, extra: Any, layers: bedlib.NativeLayers) -> None:
    """The lowest native value within 90 m of the river, each 60 m, in every source."""
    belt = extra["mask"] & (np.abs(extra["n"]) < 90.0)
    rows = []
    for low, high in REACHES_KM:
        for k in range(round(low * 1000 / 60), round(high * 1000 / 60)):
            here = belt & (extra["s"] >= k * 60.0) & (extra["s"] < (k + 1) * 60.0)
            if not here.any():
                continue
            classes, counts = np.unique(layers.flm[here], return_counts=True)
            rows.append(
                {
                    "chainage_m": k * 60 + 30,
                    "glo30_floor_m": round(float(extra["glo_nearest"][here].min()), 1),
                    "filling_mask_class": int(classes[np.argmax(counts)]),
                    "cells": int(here.sum()),
                    "cells_with_height_error": int(np.isfinite(layers.hem[here]).sum()),
                    "cells_flagged_water": int(np.isin(extra["wbm"][here], (1, 2, 3)).sum()),
                    "srtm_floor_m": round(float(np.nanmin(extra["srtm"][here])), 1),
                    "aw3d30_floor_m": round(float(np.nanmin(extra["aw3d_nearest"][here])), 1),
                }
            )
    write_csv(args.work / "l11_profiles_all_sources.csv", rows)
    write_csv(
        args.work / "l11_profiles.csv",
        [{k: v for k, v in r.items() if not k.startswith(("srtm", "aw3d30"))} for r in rows],
    )


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def stage_write(args: argparse.Namespace) -> None:
    from serac.models.runout.terrain import find_corridor_dem

    check = bed_check(args.repo)
    reports = args.repo / "reports" / "runout_bed"
    beds = {
        bed: {
            f"{r}m": json.loads((args.work / f"l11_{bed}_{r}.json").read_text())
            for r in RESOLUTIONS
        }
        for bed in BEDS
    }
    evidence = {
        f"{r}m": [
            {k: v for k, v in e.items() if k != "withheld"}
            for e in json.loads((args.work / f"l11_evidence_{r}.json").read_text())
        ]
        for r in RESOLUTIONS
    }
    doc = {
        "generator": "scripts/runout_bed_l11.py",
        "definition": {
            "path": BED_CHECK_PATH,
            "sha256": BED_CHECK_SHA256,
            "edge_fill_max_m3": check.EDGE_FILL_MAX_M3,
            "river_fill_max_m": check.RIVER_FILL_MAX_M,
            "river_half_width_m": check.RIVER_HALF_WIDTH_M,
        },
        "note": "meets_l11 is the whole condition on a bed: both limits, and nothing in "
        "refused_because. It does not say that the bed passes its own rules (RESULTS.md).",
        "credit": CREDIT,
        "dem_sha256": find_corridor_dem(args.repo, path=args.dem)[1],
        "beds": beds,
        "diagnostic_only": list(DIAGNOSTIC_ONLY),
        "glo_breach_ponds": evidence,
        "glo30_minus_srtm_scatter_km_4_to_20": json.loads(
            (args.work / "l11_scatter.json").read_text()
        ),
        "lower_of_two_reaches_lowered_over_the_error": {
            f"{r}m": [
                {k: v for k, v in e.items() if k != "withheld"}
                for e in json.loads((args.work / f"l11_reaches_{r}.json").read_text())
            ]
            for r in RESOLUTIONS
        },
        "not_here": "The SRTM and AW3D30 profiles, and by how much lower-of-two lowers each reach. "
        "`evidence` writes them to --work.",
    }
    (reports / "l11.json").write_text(json.dumps(doc, indent=1) + "\n")
    (reports / "l11_profiles.csv").write_bytes((args.work / "l11_profiles.csv").read_bytes())
    say("wrote", reports / "l11.json")


# --- the comparison -------------------------------------------------------------------------------

COMPARED = ("glo-breach", LOWER, PATCH)


def source_floors(args: argparse.Namespace, terrain: Any) -> dict[str, np.ndarray]:
    """The river ground each source shows per cell, on GLO-30's datum. NaN where it has none.

    GLO-30: today's ground or the channel floor of `glo-breach`, whichever is lower. The others: the
    lowest native value under the cell, less the offset measured along the river.
    """
    layers, extra = report_script(args.repo).cached_layers(args, args.res)
    chainage = np.asarray(terrain.chainage_m, dtype=np.float64)
    belt = near_river(terrain)
    raw = np.asarray(terrain.elevation_raw, dtype=np.float64)
    out = {"glo30": np.fmin(raw, terrain.bed.surface_before)}
    for name, values in (("aw3d30", layers.aw3d), ("srtm", extra["srtm"].astype(np.float64))):
        shift = bedlib.aw3d_offset(replace(layers, aw3d=values), chainage, belt, terrain.bed.spec)
        under = bedlib._blocks(values, layers.glo.shape[0] // raw.shape[0])
        lowest = np.where(np.isfinite(under), under, np.inf).min(axis=2)
        out[name] = np.where(np.isfinite(lowest), lowest - shift, np.nan)
    return out


def near_river(terrain: Any) -> np.ndarray:
    offset = np.abs(np.asarray(terrain.offset_m, dtype=np.float64))
    return np.asarray(terrain.domain_mask & ~terrain.bed.extension_mask & (offset < 90.0))


def by_place(cells: np.ndarray, chainage: np.ndarray, gap_m: float = 180.0) -> list[dict[str, Any]]:
    """`cells` grouped along the river, apart where more than `gap_m` lies between two."""
    along = np.sort(chainage[cells])
    parts = np.split(along, np.flatnonzero(np.diff(along) > gap_m) + 1) if along.size else []
    return [{"from_m": round(p[0]), "to_m": round(p[-1]), "cells": int(p.size)} for p in parts]


def below_the_sources(terrain: Any, floors: dict[str, np.ndarray]) -> dict[str, Any]:
    """R14f: river cells the bed cuts by more than the error below ground that sources agree on."""
    chainage = np.asarray(terrain.chainage_m, dtype=np.float64)
    out = {}
    for name, sources in (
        ("below_glo30_and_aw3d30", ("glo30", "aw3d30")),
        ("below_glo30_and_srtm", ("glo30", "srtm")),
        ("below_all_three", ("glo30", "aw3d30", "srtm")),
    ):
        shown = np.min([floors[s] for s in sources], axis=0)  # NaN where one of them has none
        cells = near_river(terrain) & (shown - terrain.bed.elevation > BARRIER_CUT_M)
        out[name] = {"cells": int(cells.sum()), "places": by_place(cells, chainage)}
    return out


def stage_compare(args: argparse.Namespace) -> None:
    report = report_script(args.repo)
    measured = {
        bed: {r: json.loads((args.work / f"bed_{bed}_{r}.json").read_text()) for r in RESOLUTIONS}
        for bed in COMPARED
    }
    doc: dict[str, Any] = {
        "generator": "scripts/runout_bed_l11.py compare",
        "credit": "Elevation data: ALOS World 3D-30m (AW3D30) v3.2, original data provided by "
        "JAXA. It shapes lower-of-two, and every bed's cells are counted against it.",
        "error_m": BARRIER_CUT_M,
        "beds": {bed: {} for bed in COMPARED},
        "check_of_the_count": {},
    }
    for r in RESOLUTIONS:
        at = argparse.Namespace(**{**vars(args), "res": float(r)})
        a = build(at, "glo-breach")
        floors = source_floors(at, a)
        free = below_the_sources(build(at, UNLIMITED), floors)
        doc["check_of_the_count"][f"{r}m"] = {UNLIMITED: free["below_glo30_and_aw3d30"]["cells"]}
        for bed in COMPARED:
            terrain, m = build(at, bed), measured[bed][r]
            change = np.where(
                terrain.domain_mask,
                np.asarray(terrain.bed.elevation) - np.asarray(terrain.elevation_raw, np.float64),
                0.0,
            )
            own = np.where(near_river(terrain), terrain.bed.elevation - a.bed.elevation, 0.0)
            hidden = terrain.bed.spill_surface - terrain.bed.cut_surface
            l11 = json.loads((args.work / f"l11_{bed}_{r}.json").read_text())
            doc["beds"][bed][f"{r}m"] = {
                "altered_cells": m["summary"]["altered_cells"],
                "lowered_m3": m["summary"]["lowered_m3"],
                "raised_m3": m["summary"]["raised_m3"],
                "cells_lowered_over_the_error": int((change < -BARRIER_CUT_M).sum()),
                "deepest_lowering_m": m["R2"]["max_lowering_m"],
                "deepest_cut_m": m["R2"]["deepest_cut_m"],
                "longest_cut_m": m["R2"]["longest_cut_m"],
                "depressions_cut_over_14m": m["R2"]["cut_over_14m"],
                "evidenced_barriers_cut": m["R12"]["evidenced_cut"],
                "slope_index": m["R4"]["slope_index"],
                "river_cells_lower_than_glo_breach_by_over_the_error": int(
                    (own < -BARRIER_CUT_M).sum()
                ),
                "river_fill_after_all_cuts_m": float(
                    np.where(near_river(terrain), hidden, 0.0).max()
                ),
                "edge_fill_m3": l11["edge_fill_volume_m3"],
                "river_fill_m": l11["river_fill_max_m"],
                "river_fill_above_own_ground_m": l11["above_the_beds_own_ground"][
                    "river_fill_max_m"
                ],
                "meets_l11": l11["meets_l11"],
                **below_the_sources(terrain, floors),
            }
    for bed in COMPARED:
        g = report.refinement(args, bed, measured[bed][60], measured[bed][30])
        doc["beds"][bed]["60m_over_30m"] = {
            k: g[k]
            for k in (
                "altered_60_over_30",
                "breach_60_over_30",
                "cross_section_60_over_30",
                "median_m",
                "within_10m",
            )
        }
    path = args.repo / "reports" / "runout_bed" / "comparison.json"
    path.write_text(json.dumps(doc, indent=1) + "\n")
    say(json.dumps(doc, indent=1))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("stage", choices=("measure", "evidence", "write", "compare"))
    parser.add_argument("--repo", type=Path, default=Path("."))
    parser.add_argument("--dem", type=Path, required=True, help="the ledgered corridor GLO-30 crop")
    parser.add_argument("--work", type=Path, required=True, help="scratch directory")
    parser.add_argument("--res", type=float, choices=(60.0, 30.0), default=60.0)
    args = parser.parse_args()
    args.work.mkdir(parents=True, exist_ok=True)
    getattr(sys.modules[__name__], f"stage_{args.stage}")(args)


if __name__ == "__main__":
    main()
