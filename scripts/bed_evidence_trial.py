"""Made-up valleys whose truth is known, read by the code that will read the real windows.

Every height here is invented (`provenance: synthetic`). No satellite measured any of it, and the
result says how the *code* errs on ground of this kind, not how good a real model is.

    uv run python scripts/bed_evidence_trial.py            # the table, about a minute
    uv run python scripts/bed_evidence_trial.py --seeds 3

Each case lays a river through a gorge, gives the two made-up beds a known error, lets three
strips of three days see the valley with noise, a shift up or down and the case's own fault, and
asks for a verdict. The strips are written as GeoTIFF files with heights above the ellipsoid and
read back, so that the whole path is tried.
"""

# ruff: noqa: T201  (a script; progress goes to stdout)
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
import tempfile
from collections import Counter
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from functools import cache, partial
from pathlib import Path
from types import ModuleType
from typing import Any

import numpy as np
from numpy.typing import NDArray

F64 = NDArray[np.float64]
OUT = "reports/bed_evidence/trial.json"
EPSG = 32645
LENGTH_M = 4980.0
HALF_M = 1500.0
WEST, NORTH = 340_000.0, 3_110_010.0
"""A box inside the real geoid grid. The ground in it is invented."""
TOP_M = 1800.0
FALL = 0.03
PLACE = {"id": "trial", "kind": "barrier", "km_from": 1.8, "km_to": 2.4}
MIDDLE = 2100.0
DAYS = ("2014-10-15", "2015-11-03", "2016-11-06")


def load_windows() -> ModuleType:
    name = "bed_evidence_windows"
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(
            name, Path(__file__).with_name("bed_evidence_windows.py")
        )
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
    return sys.modules[name]


lib: Any = load_windows()


def river_x(y: F64) -> F64:
    return WEST + HALF_M + 150.0 * np.sin((NORTH - y) / 700.0)


def smooth_noise(rng: np.random.Generator, x: F64, y: F64, step: float) -> F64:
    """Noise of spread 1 that changes over `step` metres, the same wherever it is asked for."""
    from scipy.ndimage import map_coordinates

    knots = rng.normal(size=(int(8000 / step) + 8, int(6000 / step) + 8))
    at = np.stack([(NORTH + 1000.0 - y) / step, (x - WEST + 1500.0) / step])
    return np.asarray(map_coordinates(knots, at, order=3, mode="nearest")) / 0.65


@dataclass
class Case:
    """One kind of valley and what is true in it."""

    name: str
    truth: str
    """What is true of the barrier, or of the first bed."""
    asks: str = "bed"
    bed_error: float = 0.0
    shape: Callable[[F64, F64, F64], F64] | None = None
    strip: Callable[..., F64] | None = None
    days: tuple[str, ...] = DAYS
    sideways: float = 0.0
    wall: float = 0.8
    works: list[tuple[str, str, float, float]] = field(default_factory=list)


def hump(s: F64, height: float, half: float = 150.0) -> F64:
    return height * np.clip(1.0 - np.abs(s - MIDDLE) / half, 0.0, None)


@dataclass
class Layout:
    """The made-up river line and the grids on it: the same in every case."""

    frame: Any
    fine: tuple[F64, F64]
    coarse: tuple[F64, F64]
    s8: F64
    n8: F64
    s30: F64
    n30: F64
    parts: list[tuple[float, float, F64, F64]]


@cache
def layout() -> Layout:
    from serac.models.runout.corridor import CorridorFrame

    y = NORTH - np.arange(-600.0, LENGTH_M + 600.0, 30.0)
    line = np.column_stack([river_x(y), y])
    step = np.hypot(*np.diff(line, axis=0).T)
    along = np.concatenate([[0.0], np.cumsum(step)])
    every = np.arange(0.0, along[-1], 30.0)
    points = np.column_stack([np.interp(every, along, line[:, k]) for k in (0, 1)])
    flat = np.zeros_like(points)
    frame = CorridorFrame(
        epsg=EPSG, spacing_m=30.0, half_width_m=HALF_M, points=points, chainage=every,
        tangent=flat, normal=flat, curvature=flat[:, 0], smooth_sigma_m=0.0,
    )  # fmt: skip
    fine, coarse = grid(8.0), grid(30.0)
    parts = [
        (dx, dy, *frame.inverse(coarse[0] + dx, coarse[1] + dy))
        for dx in (-11.25, -3.75, 3.75, 11.25)
        for dy in (-11.25, -3.75, 3.75, 11.25)
    ]
    return Layout(frame, fine, coarse, *frame.inverse(*fine), *frame.inverse(*coarse), parts)


def grid(cell: float) -> tuple[F64, F64]:
    x = np.arange(WEST + cell / 2, WEST + 2 * HALF_M, cell)
    y = np.arange(NORTH - cell / 2, NORTH - LENGTH_M, -cell)
    xx, yy = np.meshgrid(x, y)
    return xx, yy


class Valley:
    """The invented ground, its 30 m models and its beds."""

    def __init__(self, case: Case, seed: int) -> None:
        self.case, self.seed = case, seed
        lay = layout()
        self.frame, self.fine, self.coarse = lay.frame, lay.fine, lay.coarse
        self.s8, self.n8, self.s30, self.n30 = lay.s8, lay.n8, lay.s30, lay.n30
        self.ground8 = self.ground(*self.fine, self.s8, self.n8)
        self.ground30 = self.block(self.coarse[0], self.coarse[1])

    def block(self, x: F64, y: F64) -> F64:
        """The mean ground under each 30 m cell, from 16 points in it."""
        total = np.zeros(x.shape)
        for dx, dy, s, n in layout().parts:
            total += self.ground(x + dx, y + dy, s, n)
        return total / 16.0

    def ground(self, x: F64, y: F64, s: F64, n: F64) -> F64:
        """A gorge up to 200 m deep between rough hills, with terraces that lie nearly level."""
        rng = np.random.default_rng(self.seed)
        away = np.abs(n)
        hills = 60.0 * smooth_noise(rng, x, y, 450.0) + 4.0 * smooth_noise(rng, x, y, 60.0)
        slope = np.minimum(away * self.case.wall, 200.0) + 0.25 * np.clip(away - 250.0, 0.0, None)
        rough = np.clip((away - 20.0) / 60.0, 0.0, 1.0) * 1.5 * smooth_noise(rng, x, y, 24.0)
        open_ = (np.sin(s / 350.0) > 0.2) & (away > 420.0) & (away < 760.0)
        z = TOP_M - FALL * s + slope + rough + hills * np.clip((away - 250.0) / 300.0, 0.0, 1.0)
        level = TOP_M - FALL * s + 200.0 + 0.05 * away
        z = np.where(open_, level + 0.1 * (z - level), z)
        floor = TOP_M - FALL * s
        if self.case.shape is not None:
            z = self.case.shape(z, s, n)
        return np.maximum(z, floor)

    def model30(self, seed: int, wall: float, spread: float) -> F64:
        """A 30 m model: the ground with noise, and at the river a wall that is not there."""
        rng = np.random.default_rng(self.seed * 100 + seed)
        z = self.ground30 + rng.normal(0.0, spread, self.ground30.shape)
        near = np.abs(self.n30) < 110.0
        bump = TOP_M - FALL * self.s30 + hump(self.s30, wall) + 3.0 * np.sin(self.s30 / 90.0)
        return np.where(near, np.maximum(z, bump), z)

    def reference(self) -> tuple[Any, dict[str, Any]]:
        glo = self.model30(1, 48.0, 0.7)
        flm = np.where(np.abs(self.n30) < 150.0, 5, 2)
        ground = lib.Ground(
            x_min=WEST, y_max=NORTH, res=30.0, glo=glo, flm=flm,
            hem=np.full(glo.shape, 1.0), s=self.s30, n=self.n30, laser=np.zeros((0, 4)),
        )  # fmt: skip
        rasters = {
            name: lib.Raster(z, WEST, NORTH, 30.0, 30.0, EPSG)
            for name, z in (
                ("glo30", glo),
                ("srtm", self.model30(2, 52.0, 2.0)),
                ("aw3d30", self.model30(3, 44.0, 1.5)),
            )
        }
        return ground, rasters

    def floors(self) -> dict[str, F64]:
        """Both beds: the true floor of 30 m cells, the first with the case's error."""
        true = lib.rules.floor_of(self.ground30, self.s30, np.abs(self.n30) < lib.rules.BELT_M)
        names = (("patch-breach", self.case.bed_error), ("lower-of-two", 0.0))
        return {f"{bed}_{g}": true + e for bed, e in names for g in lib.rules.GRIDS}

    def strip(self, k: int, rasters: dict[str, Any], *, up: float) -> F64:
        """What strip `k` holds: the ground seen with its own noise and the case's fault."""
        rng = np.random.default_rng(self.seed * 1000 + k)
        angle = rng.uniform(0.0, 2.0 * np.pi)
        east, north = self.case.sideways * np.cos(angle), self.case.sideways * np.sin(angle)
        x, y = self.fine
        s, n = self.frame.inverse(x - east, y - north)
        z = self.ground(x - east, y - north, s, n) if self.case.sideways else self.ground8.copy()
        z += 0.6 * smooth_noise(rng, x, y, 40.0) + rng.normal(0.0, 0.4, z.shape)
        if self.case.strip is not None:
            z = self.case.strip(z, self.s8, self.n8, x, y, k, rasters, rng)
        return z + up


def write_strip(path: Path, z: F64, x: F64, y: F64, geoid: Any) -> None:
    """A strip as the account command writes it: heights above the ellipsoid, -9999 in gaps."""
    import rasterio
    from pyproj import Transformer
    from rasterio.transform import from_origin

    lon, lat = Transformer.from_crs(EPSG, 4326, always_xy=True).transform(x, y)
    h = z + geoid.height(lat, lon)
    with rasterio.open(
        path, "w", driver="GTiff", height=z.shape[0], width=z.shape[1], count=1, dtype="float32",
        crs=f"EPSG:{EPSG}", transform=from_origin(WEST, NORTH, 8.0, 8.0), nodata=-9999.0,
    ) as dst:  # fmt: skip
        dst.write(np.where(np.isfinite(h), h, -9999.0).astype(np.float32), 1)
        dst.update_tags(km_to="5.0", provenance="synthetic")


# --- the cases ------------------------------------------------------------------------------------


def gap(z: F64, s: F64, n: F64, *_: Any, half: float = 12.0) -> F64:
    return np.where(np.abs(n) < half, np.nan, z)


def filled(
    how: str, source: str, half: float, lift: float = 0.0, off: float = 0.0
) -> Callable[..., F64]:
    """The gap at the floor filled from a 30 m model, as a maker might do it."""

    def strip(z: F64, s: F64, n: F64, x: F64, y: F64, k: int, rasters: Any, rng: Any) -> F64:
        fill = rasters[source].at(x + off, y, how, epsg=EPSG) + lift
        return np.where(np.abs(n) < half, fill, z)

    return strip


def pit(z: F64, s: F64, n: F64, *_: Any, half: float = 50.0) -> F64:
    """A wrong match: the same hole, 40 m deep, on every day."""
    return np.where((np.abs(s - MIDDLE) < half) & (np.abs(n - 30.0) < 25.0), z - 40.0, z)


def tilted(z: F64, s: F64, n: F64, x: F64, y: F64, *_: Any) -> F64:
    """A strip that leans: 10 m from one end of the window to the other."""
    return z + 10.0 * ((NORTH - y) / LENGTH_M - 0.5)


def rough(z: F64, rng: Any) -> F64:
    """A surface with a strip's noise on it. A perfectly even one would pass for a copy."""
    return z + np.asarray(rng.normal(0.0, 0.4, z.shape))


def snow(z: F64, s: F64, n: F64, *more: Any) -> F64:
    """Two metres everywhere near the river, and an avalanche cone 45 m high across it."""
    low = TOP_M - FALL * s + hump(s, 45.0)
    return np.where(np.abs(n) < 250.0, np.maximum(z + 2.0, rough(low, more[-1])), z)


def lake(z: F64, s: F64, n: F64, up: float = 0.0) -> F64:
    """A real dam 25 m high with water up to its crest, `up` metres above the listed place."""
    crest = TOP_M - FALL * (MIDDLE - up) + 25.0
    dam = TOP_M - FALL * s + hump(s + up, 25.0, 120.0)
    z = np.maximum(z, dam)
    return np.where(s < MIDDLE - up, np.maximum(z, crest), z)


def slot_begins(z: F64, s: F64, n: F64) -> F64:
    """Walls of 76 degrees from the middle of the place on; the river itself falls evenly."""
    return np.where(s > MIDDLE, TOP_M - FALL * s + np.minimum(4.0 * np.abs(n), 200.0), z)


def smoothed(z: F64, s: F64, n: F64, *more: Any) -> F64:
    """A strip whose matching averaged over some cells, as a 30 m model does on a larger scale."""
    from scipy.ndimage import gaussian_filter

    return rough(np.asarray(gaussian_filter(z, 1.0, mode="nearest")), more[-1])


def bridge(z: F64, s: F64, n: F64, *more: Any) -> F64:
    """A deck 10 m wide and 40 m above the river, from wall to wall."""
    deck = TOP_M - FALL * MIDDLE + 40.0
    return np.where(np.abs(s - MIDDLE) < 6.0, np.maximum(z, rough(deck + 0 * z, more[-1])), z)


def broad_bridge(z: F64, s: F64, n: F64, *more: Any) -> F64:
    """A deck that covers a whole 60 m piece of the river."""
    deck = TOP_M - FALL * MIDDLE + 40.0
    return np.where(np.abs(s - MIDDLE) < 62.0, np.maximum(z, rough(deck + 0 * z, more[-1])), z)


def wall(z: F64, s: F64, n: F64, height: float = 45.0) -> F64:
    """Rock or debris across the valley, with no lake behind it."""
    return np.maximum(z, TOP_M - FALL * s + hump(s, height))


WINTER = ("2015-01-21", "2015-12-21", "2016-01-07")
WINTER_AND_MAY = ("2015-05-08", "2016-01-07", "2016-04-28")


def cases() -> list[Case]:
    fills = [
        ("GLO-30, bilinear, 24 m wide", filled("bilinear", "glo30", 12.0)),
        ("GLO-30, cubic, 24 m wide", filled("cubic", "glo30", 12.0)),
        ("GLO-30, nearest, 24 m wide", filled("nearest", "glo30", 12.0)),
        ("GLO-30, bilinear, moved up 3 m", filled("bilinear", "glo30", 12.0, 3.0)),
        ("SRTM, bilinear, 24 m wide", filled("bilinear", "srtm", 12.0)),
        ("GLO-30, bilinear, laid 4 m off", filled("bilinear", "glo30", 12.0, 0.0, 4.0)),
        ("GLO-30, cubic, laid 4 m off", filled("cubic", "glo30", 12.0, 0.0, 4.0)),
        ("GLO-30, bilinear, whole belt", filled("bilinear", "glo30", 95.0)),
    ]
    return [
        Case("true floor", "right"),
        Case("bed 30 m too high", "too high", bed_error=30.0),
        Case("bed 50 m too deep", "too deep", bed_error=-50.0),
        Case("bed 30 m too deep", "too deep", bed_error=-30.0),
        Case("bed 12 m too high (inside the limit)", "right", bed_error=12.0),
        Case("slot with walls of 63 degrees", "right", wall=2.0),
        Case("real wall 45 m high, seen", "real", "barrier", shape=wall),
        Case("real wall 30 m high, seen", "real", "barrier", shape=partial(wall, height=30.0)),
        Case("false wall, seen through", "false", "barrier"),
        Case("gap 24 m wide at the floor", "right", strip=gap),
        Case("gap 24 m wide, bed 60 m too high", "too high", bed_error=60.0, strip=gap),
        Case("a hole 40 m deep by a wrong match", "right", strip=pit),
        Case("a hole 40 m deep by a wrong match, barrier", "false", "barrier", strip=pit),
        Case("the same hole, 260 m long", "right", strip=partial(pit, half=130.0)),
        Case("the same hole, 260 m long, barrier", "false", "barrier",
             strip=partial(pit, half=130.0)),
        Case("the same hole, 320 m long", "right", strip=partial(pit, half=160.0)),
        Case("the same hole, 320 m long, barrier", "false", "barrier",
             strip=partial(pit, half=160.0)),
        Case("a narrow slot begins, strips smoothed", "right", shape=slot_begins, strip=smoothed),
        Case("a narrow slot begins, strips smoothed, barrier", "false", "barrier",
             shape=slot_begins, strip=smoothed),
        Case("strips that lean by 10 m", "right", strip=tilted),
        Case("gap 24 m wide at the floor, barrier", "false", "barrier", strip=gap),
        *(Case(f"gap filled from {n}", "false", "barrier", strip=f) for n, f in fills),
        *(Case(f"gap filled from {n}, bed", "right", strip=f) for n, f in fills[:3]),
        *(Case(f"shifted sideways {d} m", "right", sideways=float(d)) for d in (10, 20, 30)),
        *(
            Case(f"shifted sideways {d} m, barrier", "false", "barrier", sideways=float(d))
            for d in (10, 20, 30)
        ),
        Case("avalanche snow, three winter days", "false", "barrier", strip=snow, days=WINTER),
        Case("avalanche snow, winter days and May", "false", "barrier", strip=snow,
             days=WINTER_AND_MAY),
        Case("avalanche snow, winter days, bed", "right", strip=snow, days=WINTER),
        Case("lake behind a real dam", "real", "barrier", shape=lake),
        Case("lake, the dam 120 m above the listed place", "real", "barrier",
             shape=partial(lake, up=120.0)),
        Case("lake, the dam 180 m above the listed place", "real", "barrier",
             shape=partial(lake, up=180.0)),
        Case("lake behind a real dam, bed cut through it", "too deep", shape=lake,
             bed_error=-25.0),
        Case("bridge 12 m wide", "false", "barrier", strip=bridge),
        Case("covered 124 m, mapped as a bridge", "false", "barrier", strip=broad_bridge,
             works=[("deck", "bridge", MIDDLE, 0.0)]),
        Case("covered 124 m, not mapped", "false", "barrier", strip=broad_bridge),
    ]  # fmt: skip


WRONG = {
    "right": ("against: too high", "against: too deep"),
    "too high": ("agrees", "against: too deep"),
    "too deep": ("agrees", "against: too high"),
    "real": ("false",),
    "false": ("real",),
}
RIGHT = {
    "right": "agrees",
    "too high": "against: too high",
    "too deep": "against: too deep",
    "real": "real",
    "false": "false",
}


def one(job: tuple[int, int], repo: Path) -> dict[str, Any]:
    """One case, one made-up valley: what the code says."""
    number, seed = job
    case = cases()[number]
    valley = Valley(case, seed + 1)
    geoid = lib.Geoid.of(repo)
    ground, rasters = valley.reference()
    # The line starts 600 m above the grid; places and works are given along the line.
    works = lib.flag_works(case.works, lib.rules.BINS, lib.rules.BIN_M)
    place = dict(PLACE, kind="barrier" if case.asks == "barrier" else "bed")
    units = []
    with tempfile.TemporaryDirectory() as folder:
        for k, day in enumerate(case.days):
            path = Path(folder) / f"HMA_DEM8m_AT_{day.replace('-', '')}_0500_A_B_km000.0.tif"
            up = float(np.random.default_rng(seed * 7 + k).uniform(-6.0, 6.0))
            write_strip(path, valley.strip(k, rasters, up=up), *valley.fine, geoid)
            window = lib.read_window(path, geoid, epsg=EPSG)
            units.append(lib.read_unit([window], ground, valley.frame, rasters, epsg=EPSG))
            units[-1].tie["true_shift_m"] = up
    found = lib.judge([place], units, valley.floors(), works)[0]
    said = found["barrier"] if case.asks == "barrier" else found["patch-breach"]
    return {
        "case": case.name,
        "truth": case.truth,
        "asks": case.asks,
        "says": said["verdict"],
        "reason": said["reason"],
        "ties": [
            {
                "tied": u.tie["tied"],
                "why": u.tie.get("why"),
                "shift_error_m": round(u.tie["shift_m"] - u.tie["true_shift_m"], 2)
                if u.tie.get("shift_m") is not None
                else None,
                "sideways_m": (u.tie["sideways"] or {}).get("sideways_m"),
                "copies": u.copies,
                "seen": sum(r["seen"] for r in u.readings),
            }
            for u in units
        ],
    }


def table(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    for name in dict.fromkeys(r["case"] for r in rows):
        mine = [r for r in rows if r["case"] == name]
        truth = mine[0]["truth"]
        said = Counter(r["says"] or "null" for r in mine)
        out.append(
            {
                "case": name,
                "truth": truth,
                "valleys": len(mine),
                "right": said[RIGHT[truth]],
                "wrong": sum(said[w] for w in WRONG[truth]),
                "null_or_unknown": said["null"] + said["unknown"],
                "says": dict(said),
                "reasons": dict(Counter(r["reason"] for r in mine if r["reason"]).most_common(3)),
                "units_refused": sum(not t["tied"] for r in mine for t in r["ties"]),
            }
        )
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--repo", type=Path, default=Path("."))
    parser.add_argument("--seeds", type=int, default=8)
    parser.add_argument("--only", default="", help="cases whose name holds this text")
    parser.add_argument("--dry", action="store_true", help="print, and write no file")
    args = parser.parse_args()
    jobs = [(i, k) for i, c in enumerate(cases()) if args.only in c.name for k in range(args.seeds)]
    with ProcessPoolExecutor(2) as pool:
        rows = []
        for row in pool.map(partial(one, repo=args.repo), jobs):
            rows.append(row)
            print(row["case"], "|", row["truth"], "|", row["says"], "|", row["reason"], flush=True)
    found = table(rows)
    for r in found:
        print(
            f"{r['case']:52} {r['truth']:9} right {r['right']} wrong {r['wrong']} "
            f"null {r['null_or_unknown']}  refused {r['units_refused']}  {r['reasons']}"
        )
    if args.dry:
        return
    out = {
        "provenance": "synthetic",
        "what": "What the reading code says about made-up valleys whose truth is known. Every "
        "height is invented. It shows how the code errs on such ground, not how good the real "
        "models are (PLAN.md, Amendment 3).",
        "valleys_per_case": args.seeds,
        "cases": found,
    }
    (args.repo / OUT).write_text(json.dumps(out, indent=1) + "\n")


if __name__ == "__main__":
    main()
