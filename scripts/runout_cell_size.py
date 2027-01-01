"""Error of an arrival against cell size, and the part of it that 30 m elevation data leave behind.

The plan is `reports/runout/CELL_SIZE_PLAN.md`; it was committed before this program was written.
This file holds the beds and runs of its sections 3 and 4. The costs are in `runout_cell_cost.py`,
the ways of paying less in `runout_cell_options.py`, and `runout_cell_report.py` writes the record.

**Every bed is made up. No Langtang arrival or reach is read or used**, no event is run and the
solver is not changed. It is not r.avaflow.

    nice -n 19 python scripts/runout_cell_size.py --work DIR [--workers 2] [--only PART]

One small file for each run goes into DIR. Those that are there are skipped.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
import time
from collections.abc import Callable, Iterator
from multiprocessing import Pool
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray
from scipy.interpolate import CubicSpline, PchipInterpolator

REPO = Path(__file__).resolve().parents[1]
for folder in (REPO, REPO / "tests" / "unit" / "models", REPO / "scripts"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

import runout_arrival_effects as ae  # noqa: E402
import runout_l2_evidence as l2  # noqa: E402
import runout_oblique_channels as oblique  # noqa: E402

F64 = NDArray[np.float64]
Ground = Callable[[F64], F64]
CELLS_M = (60.0, 30.0, 15.0, 7.5)
REFERENCE_M = (3.75, 7.5)
SAMPLE_M = 30.0
"""Spacing of the elevation data."""
PLACES = (0.0, 0.25, 0.5, 0.75)
SAMPLE_PLACES_M = (0.0, 15.0)
GIVE_UP_S = 6000.0

# -- valleys with several faults in a row, along the grid ------------------------------------------

STRETCHES: dict[str, dict[str, float]] = {
    "B": dict(fall=0.08, length=1500.0, drop=60.0, every=750.0, wave=6.0, period=300.0, sill=12.0),
    "C": dict(fall=0.04, length=1200.0, drop=24.0, every=600.0, wave=4.0, period=300.0, sill=10.0),
}
VALLEYS: dict[str, tuple[str, str, float, float, float]] = {
    # family, order of the stretches, mu, xi, depth of the release
    **{
        f"A {order}, {name} friction": ("A", order, *l2.VALLEY_FRICTION[name], 15.0)
        for order in l2.VALLEY_ORDERS
        for name in l2.VALLEY_FRICTION
    },
    **{
        f"{family} {order}, {depth:g} m": (family, order, mu, xi, depth)
        for family, mu, xi, depths in (
            ("B", 0.05, 1000.0, (120.0, 180.0)),
            ("C", 0.01, 3000.0, (30.0, 60.0)),
        )
        for order in ("DSPE", "PDES")
        for depth in depths
    },
}
"""The first depth of B and of C is the smallest of 20, 30, 45, 60, 90 and 120 m at which the
independent scheme, at 15 m cells, reaches the last station of both orders, or nearly (C PDES
stops short at 20 m). It was chosen from that scheme alone. The second is a larger release."""
RELEASE_M = (300.0, 1140.0)


def stretch(kind: str, s: F64, of: dict[str, float]) -> F64:
    """Height above the end of a stretch, `s` metres into it. Drops have a ramp 60 m long."""
    even = (of["length"] - s) * of["fall"]
    if kind == "D":
        into = np.maximum(s % of["every"] - (of["every"] - 60.0), 0.0) / 60.0
        return of["length"] * of["fall"] - of["drop"] * (np.floor(s / of["every"]) + into)
    if kind == "S":
        return even + np.where((s >= 540.0) & (s < 660.0), of["sill"], 0.0)
    if kind == "P":
        return even + of["wave"] * np.sin(2.0 * math.pi * s / of["period"])
    return even


def valley(name: str) -> tuple[Ground, float, list[float]]:
    """The ground, its length and the stations, 60 m past the end of each stretch."""
    family, order, *_ = VALLEYS[name]
    if family == "A":
        return l2.valley_floor(order), l2.valley_length(order), l2.valley_stations(order)
    of = STRETCHES[family]
    long, fall = of["length"], of["length"] * of["fall"]
    head, tail = l2.HEAD_M, l2.TAIL_M
    top = len(order) * fall + tail * of["fall"]

    def ground(x: F64) -> F64:
        s = x - head
        out = np.full(x.shape, top)
        for i, kind in enumerate(order):
            here = (s >= i * long) & (s < (i + 1) * long)
            out = np.where(here, top - (i + 1) * fall + stretch(kind, s - i * long, of), out)
        return np.where(
            s >= len(order) * long, (head + len(order) * long + tail - x) * of["fall"], out
        )

    stations = [head + (i + 1) * long + ae.SLAB_M for i in range(len(order))]
    return ground, head + len(order) * long + tail, stations


Strip = tuple[Ground, float, list[float], tuple[float, float, float], float, float]
"""Ground, length, stations, release (from, to, depth), mu, xi: a bed along the grid."""


def strip_of(bed: str) -> Strip:
    """Any bed of section 4 that runs along the grid."""
    if bed in VALLEYS:
        _, _, mu, xi, depth = VALLEYS[bed]
        return *valley(bed), (*RELEASE_M, depth), mu, xi
    if bed.startswith("W "):
        row = ae.pool_bed(bed[2:])
        # the last one is the hollow at which SOLVER_MEND.md reads this floor
        stations = [l2.POOL_STATIONS[f"hollow {side}"] for side in ("upstream", "downstream")]
    else:
        row = ae.flight_bed(bed[2:])
        stations = [row.station]
    ((low, high, depth, _),) = row.blocks
    return row.ground, row.length, stations, (low, high, depth), row.mu, row.xi


DROP_BEDS = tuple(f"D {name}" for name in (*ae.FLIGHTS, *ae.OTHER_FLIGHTS))
POOL_BEDS = (f"W {l2.POOL_2}",)


def sampled(ground: Ground) -> Ground:
    """What is left of `ground` in elevation data with a mean every 30 m: straight lines between
    the middles of the squares. The squares begin at 0."""

    def drawn(x: F64) -> F64:
        last = math.ceil(float(x.max()) / SAMPLE_M) + 1
        fine = (np.arange((last + 1) * 16) + 0.5) * SAMPLE_M / 16
        means = ground(fine).reshape(last + 1, 16).mean(axis=1)
        return np.interp(x, (np.arange(last + 1) + 0.5) * SAMPLE_M, means)

    return drawn


CURVES: dict[str, Any] = {"30 m, curve": PchipInterpolator, "30 m, spline": CubicSpline}
"""Two other ways to draw ground between 30 m means, from the check in section 7 of CELL_SIZE.md.
Unlike straight lines both give each mean back. Both overshoot beside high walls."""


def keeping_means(ground: Ground, length: float, dx: float, curve: Any) -> tuple[F64, F64]:
    """Cells cut from a curve through the running sum of the 30 m means."""
    count = math.ceil(length / SAMPLE_M) + 2
    _, means = l2.cell_means(ground, count * SAMPLE_M, SAMPLE_M)
    summed = np.concatenate([[0.0], np.cumsum(means * SAMPLE_M)])
    n = round(length / dx)
    edges = np.arange(n + 1) * dx
    drawn = curve(np.arange(count + 1) * SAMPLE_M, summed)(edges)
    return (np.arange(n) + 0.5) * dx, np.diff(drawn) / dx


def bed_cells(ground: Ground, length: float, dx: float, data: str) -> tuple[F64, F64]:
    """Cell middles and ground. From `data` "30 m" cells of 30 m hold the samples themselves, those
    of 60 m the mean of two, and smaller ones the line between two."""
    if data == "true":
        return l2.cell_means(ground, length, dx)
    if data in CURVES and dx < SAMPLE_M:
        return keeping_means(ground, length, dx, CURVES[data])
    n = round(length / dx)
    x = (np.arange(n) + 0.5) * dx
    if dx >= SAMPLE_M:
        k = round(dx / SAMPLE_M)
        _, means = l2.cell_means(ground, length, SAMPLE_M)
        return x, means[: n * k].reshape(n, k).mean(axis=1)
    return x, sampled(ground)(x)


def run_strip(bed: str, scheme: str, dx: float, data: str, shift: float) -> dict[str, Any]:
    """Arrivals along the grid, with the bed moved `shift` metres against the cells and samples."""
    ground, length, stations, (low, high, depth), mu, xi = strip_of(bed)
    length = 60.0 * math.ceil((length + 60.0) / 60.0)
    x, z = bed_cells(lambda s: ground(s - shift), length, dx, data)
    h0 = depth * l2.covered(x, dx, low + shift, high + shift)
    watches: list[ae.Watch] = [ae.Slab(x, dx, s + shift) for s in stations]
    if scheme == "reference":

        def see(t: float, h: F64, q: F64) -> bool:
            for watch in watches:
                watch.see(t, h)
            return all(watch.arrival is not None for watch in watches)

        l2.independent_march(z, h0, np.zeros(x.size), dx, mu, xi, GIVE_UP_S, see)
    else:
        rows = np.ones((3, 1))
        ae.watched(z * rows, h0 * rows, dx, watches, GIVE_UP_S, show=lambda h: h[1], mu=mu, xi=xi)
    return {"arrival_s": [watch.arrival for watch in watches]}


# -- V shapes and gorges ---------------------------------------------------------------------------


def run_v(name: str, angle: float, dx: float) -> dict[str, Any]:
    """The stored V shapes of `runout_oblique_channels.py` at another cell size. First wetting at
    2 cm within 900 s, as stored."""
    return {"arrival_s": [oblique.valley(name, angle, dx)]}


GORGE_SLOPE, GORGE_DEEP_M, GORGE_SIDE = 0.06, 40.0, 0.6
GORGE_LENGTH_M, GORGE_HALF_M, GORGE_STATION_M = 5400.0, 300.0, 4500.0
GORGE_RELEASE = (200.0, 1200.0, 30.0)


def fine_mean(values: F64, k: int) -> F64:
    rows, cols = values.shape[0] // k, values.shape[1] // k
    return np.asarray(values[: rows * k, : cols * k].reshape(rows, k, cols, k).mean(axis=(1, 3)))


def bilinear(z: F64, k: int) -> F64:
    """Cells `k` times smaller, straight between the middles of the old ones."""
    from serac.benchmark.simulate import _refine_surface

    return _refine_surface(z, k)


def gorge(width: float, angle: float, place: float, dx: float, data: str) -> tuple[F64, ...]:
    """`(along, across, ground, water)` on cells of `dx`. `place` moves the slot, in metres, off
    the middle of a cell of 60 m."""
    c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    nx = 60 * math.ceil((GORGE_LENGTH_M * c + 2 * GORGE_HALF_M * s) / 60.0) + 60
    ny = 60 * math.ceil((GORGE_LENGTH_M * s + 2 * GORGE_HALF_M * c) / 60.0) + 60

    def on(step: float) -> tuple[F64, F64]:
        x, y = np.meshgrid(
            (np.arange(round(nx / step)) + 0.5) * step - GORGE_HALF_M * s,
            (np.arange(round(ny / step)) + 0.5) * step - (GORGE_HALF_M * c + 30.0 + place),
        )
        return x * c + y * s, y * c - x * s

    def true(step: float) -> tuple[F64, F64]:
        fine = max(2, round(step / 1.875))
        along, across = on(step / fine)
        away = np.abs(across)
        side = np.where(
            away < width / 2, 0.0, GORGE_DEEP_M + GORGE_SIDE * np.maximum(away - width / 2, 0.0)
        )
        low, high, depth = GORGE_RELEASE
        water = np.where((along > low) & (along < high), np.maximum(depth - side, 0.0), 0.0)
        return fine_mean((GORGE_LENGTH_M - along) * GORGE_SLOPE + side, fine), fine_mean(
            water, fine
        )

    along, across = on(dx)
    ground, water = true(dx)
    if data == "30 m":
        seen, _ = true(SAMPLE_M)
        if dx > SAMPLE_M:
            ground = fine_mean(seen, round(dx / SAMPLE_M))
        else:
            k = round(SAMPLE_M / dx)
            ground = seen if k == 1 else bilinear(seen, k)
    return along, across, ground, water


def run_gorge(width: float, angle: float, place: float, dx: float, data: str) -> dict[str, Any]:
    along, across, ground, water = gorge(width, angle, place, dx, data)
    away = np.abs(across)
    at = (np.abs(along - GORGE_STATION_M) <= max(30.0, dx / 2)) & (away < max(90.0, dx))
    cells = np.flatnonzero(at)
    found: dict[str, float] = {}

    def probe(t: float, dt: float, h: F64, u: F64, v: F64) -> None:
        if float(h.ravel()[cells].max()) > ae.THRESHOLD_M:
            found["arrival_s"] = t
            raise ae.Arrived

    from contextlib import suppress

    with suppress(ae.Arrived):
        ae.march(
            ground, water, t_end=1800.0, dx=dx, mask=away < GORGE_HALF_M + 2 * dx, mu=0.03,
            xi=800.0, probe=probe,
        )  # fmt: skip
    return {"arrival_s": [found.get("arrival_s")], "volume_m3": float(water.sum()) * dx * dx}


# -- the jobs --------------------------------------------------------------------------------------

Job = tuple[str, str, str]
RUNS: dict[str, Callable[..., dict[str, Any]]] = {
    "strip": run_strip, "v": run_v, "gorge": run_gorge,
}  # fmt: skip


def job(part: str, kind: str, /, **options: Any) -> Job:
    return part, kind, json.dumps(options, sort_keys=True)


def path_of(work: Path, this: Job) -> Path:
    return work / f"{hashlib.sha256(f'{this[1]} {this[2]}'.encode()).hexdigest()[:20]}.json"


def jobs() -> Iterator[Job]:
    strips = (*VALLEYS, *POOL_BEDS, *DROP_BEDS)
    for bed in VALLEYS:
        for dx in REFERENCE_M:
            yield job(
                "valleys", "strip", bed=bed, scheme="reference", dx=dx, data="true", shift=0.0
            )
        for dx in CELLS_M:
            for place in PLACES:
                yield job(
                    "valleys", "strip", bed=bed, scheme="solver", dx=dx, data="true",
                    shift=place * dx,
                )  # fmt: skip
    for bed in strips:
        for shift in SAMPLE_PLACES_M:
            for dx in REFERENCE_M:
                for data in ("true", "30 m"):
                    yield job(
                        "data", "strip", bed=bed, scheme="reference", dx=dx, data=data, shift=shift
                    )
            for dx in CELLS_M:
                for data in ("true", "30 m"):
                    yield job(
                        "data", "strip", bed=bed, scheme="solver", dx=dx, data=data, shift=shift
                    )
    # asked for by the independent check
    for bed in strips:
        for shift in (7.5, 22.5):
            yield job(
                "check", "strip", bed=bed, scheme="reference", dx=3.75, data="true", shift=shift
            )
            for dx in CELLS_M:
                yield job(
                    "check", "strip", bed=bed, scheme="solver", dx=dx, data="30 m", shift=shift
                )
        for data in CURVES:
            for shift in SAMPLE_PLACES_M:
                for dx in (15.0, 7.5):
                    yield job(
                        "check", "strip", bed=bed, scheme="solver", dx=dx, data=data, shift=shift
                    )
    for name in ("V, sides 0.3, slope 5%", "V, sides 1.0, slope 5%"):
        for angle in (0.0, 20.0, 45.0):
            for dx in CELLS_M:
                yield job("V shapes", "v", name=name, angle=angle, dx=dx)
    for width in (20.0, 40.0):
        for dx in (7.5, 3.75):
            yield job("gorges", "gorge", width=width, angle=0.0, place=0.0, dx=dx, data="true")
        for angle, place in ((0.0, 0.0), (0.0, 30.0), (20.0, 0.0), (45.0, 0.0)):
            for data in ("true", "30 m"):
                for dx in CELLS_M:
                    yield job(
                        "gorges", "gorge", width=width, angle=angle, place=place, dx=dx, data=data
                    )
            yield job(
                "gorges", "gorge", width=width, angle=angle, place=place, dx=3.75, data="30 m"
            )


def do(task: tuple[str, Job]) -> str:
    work, this = task
    part, kind, text = this
    options = json.loads(text)
    began = time.process_time()
    try:
        result = RUNS[kind](**options)
    except Exception as failure:  # a run that fails is a result, and is counted
        result = {"failed": f"{type(failure).__name__}: {failure}"}
    took = round(time.process_time() - began, 2)
    row = {
        "part": part, "kind": kind, "options": options, "result": result, "processor_s": took
    }  # fmt: skip
    path_of(Path(work), this).write_text(json.dumps(row) + "\n", encoding="utf-8")
    return f"{took:8.1f} s {part} {text} {result}"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--only", default="")
    args = parser.parse_args()
    args.work.mkdir(parents=True, exist_ok=True)
    left = [
        (str(args.work), this)
        for this in dict.fromkeys(jobs())
        if args.only in this[0] and not path_of(args.work, this).exists()
    ]
    left.sort(key=lambda task: -json.loads(task[1][2])["dx"])
    sys.stdout.write(f"{len(left)} runs to make\n")
    with Pool(args.workers) as pool:
        for line in pool.imap_unordered(do, left):
            sys.stdout.write(line + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
