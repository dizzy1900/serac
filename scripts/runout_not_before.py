"""The test of `reports/runout/NOT_BEFORE_PLAN.md`: is a "not before" time ever too late?

The plan was committed before this program was written. Valleys that the table of measured errors
has not seen are drawn by a seeded generator, run with the solver at 60 and 30 m and with a
reference on much finer cells, and each statement of `serac.models.runout.not_before` is counted
against the reference.

    nice -n 19 python scripts/runout_not_before.py --work DIR [--workers 2] [--only strips]
    python scripts/runout_not_before.py --work DIR --report

One small file for each run goes into DIR; those that are there are skipped. `--report` writes
`reports/runout/not_before_v<solver version>.json` from them and runs nothing.

**Every bed is made up. No Langtang arrival or reach is read or used**, no event is run and the
solver is not changed. It is not r.avaflow. Written by an AI agent; no person has reviewed it.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
import time
from collections.abc import Callable, Iterator
from contextlib import suppress
from multiprocessing import Pool
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray

REPO = Path(__file__).resolve().parents[1]
for folder in (REPO, REPO / "tests" / "unit" / "models", REPO / "scripts"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

import runout_arrival_effects as ae  # noqa: E402
import runout_l2_evidence as l2  # noqa: E402
import runout_oblique_channels as oblique  # noqa: E402

from serac.models.runout import not_before as nb  # noqa: E402
from serac.models.runout.params import SOLVER_VERSION  # noqa: E402

F64 = NDArray[np.float64]
Ground = Callable[[F64], F64]
RECORD = REPO / "reports" / "runout" / f"not_before_v{SOLVER_VERSION}.json"
TABLE = REPO / "reports" / "runout" / f"solver_errors_v{SOLVER_VERSION}.json"
CELLS_M = (60.0, 30.0)
PLACES = (0.0, 0.25, 0.5, 0.75)
STRIP_SEED, ACROSS_SEED = 2027010101, 2027010102
STRIPS, ACROSS = 40, 12
STRIP_REFERENCE_M = (3.75, 7.5)
ACROSS_REFERENCE_M = (7.5, 15.0)
REFERENCE_MOVES_AT_MOST = 0.05
GIVE_UP_S = 6000.0
ACROSS_GIVE_UP_S = 1500.0
RAMP_M = 60.0

# -- strips: valleys along the grid, uniform across ------------------------------------------------

HEAD_M, TAIL_M = 1200.0, 600.0
RELEASE_M = (300.0, 1140.0)
HUMP_M = 600.0


def descent(kind: str, s: F64, of: dict[str, float], fall: float) -> F64:
    """How far the floor lies below the head of a stretch, `s` metres into it."""
    even = fall * s
    if kind == "D":
        flat = max(fall - of["drop"] / of["every"], 0.0)
        into = np.clip(s % of["every"] - (of["every"] - RAMP_M), 0.0, RAMP_M) / RAMP_M
        whole = np.floor(s / of["every"])
        return flat * s + of["drop"] * (whole + into)
    if kind == "S":
        middle = of["length"] / 2.0
        away = np.abs(s - middle)
        shape = np.where(
            away < 30.0, 1.0, 0.5 * (1.0 + np.cos(np.pi * np.clip((away - 30.0) / 60.0, 0, 1)))
        )
        return even - of["sill"] * shape
    if kind == "P":
        return even - of["wave"] * np.sin(2.0 * math.pi * s / of["period"])
    if kind == "R":
        begin = (of["length"] - HUMP_M) / 2.0
        inside = np.clip((s - begin) / HUMP_M, 0.0, 1.0)
        height = of["rise"] + fall * HUMP_M / 2.0
        return even - height * 0.5 * (1.0 - np.cos(2.0 * math.pi * inside))
    return even


def draw_strips() -> dict[str, dict[str, Any]]:
    """The 40 valleys of section 5 of the plan. Each has at least two kinds of feature."""
    rng = np.random.default_rng(STRIP_SEED)
    out: dict[str, dict[str, Any]] = {}
    while len(out) < STRIPS:
        order = "".join(rng.choice(list("EDSPR"), size=int(rng.integers(4, 7))))
        if len(set(order) - {"E"}) < 2:
            continue
        stretches = []
        for kind in order:
            length = 60.0 * round(float(rng.uniform(900.0, 1500.0)) / 60.0)
            of = {"length": length}
            if kind == "D":
                of |= {"drop": float(rng.uniform(8, 80)), "every": float(rng.uniform(450, 900))}
                of["every"] = length / max(1, round(length / of["every"]))
            if kind == "S":
                of["sill"] = float(rng.uniform(4.0, 18.0))
            if kind == "P":
                of["wave"] = float(rng.uniform(1.5, 5.0))
                of["period"] = length / round(length / float(rng.uniform(200.0, 500.0)))
            if kind == "R":
                of["rise"] = float(rng.uniform(15.0, 40.0))
            stretches.append({"kind": kind} | {k: round(v, 3) for k, v in of.items()})
        out[f"strip {len(out) + 1:02d} {order}"] = {
            "order": order,
            "fall": round(float(rng.uniform(0.02, 0.10)), 4),
            "mu": round(float(np.exp(rng.uniform(math.log(0.004), math.log(0.06)))), 5),
            "xi": round(float(np.exp(rng.uniform(math.log(200.0), math.log(3000.0)))), 1),
            "depth": round(float(rng.uniform(15.0, 120.0)), 1),
            "stretches": stretches,
        }
    return out


def strip_floor(valley: dict[str, Any]) -> tuple[Ground, float, list[float]]:
    """The ground, its length, and a station 60 m past the end of each stretch.

    A valley may instead give `points`, corners `(x, z)` of a floor that is straight between them
    and keeps its first and last slope beyond them, with its own `stations`: the beds of
    `runout_not_before_refuted.py`.
    """
    if "points" in valley:
        px, pz = np.array(valley["points"], dtype=float).T
        head, tail = (pz[1] - pz[0]) / (px[1] - px[0]), (pz[-1] - pz[-2]) / (px[-1] - px[-2])
        px = np.concatenate([[px[0] - 1000.0], px, [px[-1] + 1000.0]])
        pz = np.concatenate([[pz[0] - 1000.0 * head], pz, [pz[-1] + 1000.0 * tail]])
        return (
            lambda x: np.asarray(np.interp(x, px, pz)),
            float(px[-2]),
            [float(station) for station in valley["stations"]],
        )
    fall, stretches = valley["fall"], valley["stretches"]
    starts = np.concatenate([[0.0], np.cumsum([of["length"] for of in stretches])])
    ends = [float(descent(of["kind"], np.array([of["length"]]), of, fall)[0]) for of in stretches]
    below = np.concatenate([[0.0], np.cumsum(ends)])
    total = float(starts[-1])

    def ground(x: F64) -> F64:
        s = x - HEAD_M
        down = np.where(s < 0.0, fall * s, below[-1] + fall * (s - total))
        for i, of in enumerate(stretches):
            here = (s >= starts[i]) & (s < starts[i + 1])
            down = np.where(here, below[i] + descent(of["kind"], s - starts[i], of, fall), down)
        return -down

    stations = [HEAD_M + float(end) + ae.SLAB_M for end in starts[1:]]
    return ground, HEAD_M + total + TAIL_M, stations


def strip_cells(valley: dict[str, Any], dx: float, shift: float) -> tuple[F64, F64, list[float]]:
    ground, length, stations = strip_floor(valley)
    length = 60.0 * math.ceil((length + 60.0) / 60.0)
    x, z = l2.cell_means(lambda s: ground(s - shift), length, dx)
    return x, z, [s + shift for s in stations]


def run_strip(name: str, scheme: str, dx: float, shift: float) -> dict[str, Any]:
    return run_valley(draw_strips()[name], scheme, dx, shift)


def run_valley(valley: dict[str, Any], scheme: str, dx: float, shift: float) -> dict[str, Any]:
    """Arrivals at the stations of a strip, by the solver or by the independent scheme."""
    x, z, stations = strip_cells(valley, dx, shift)
    h0 = valley["depth"] * l2.covered(x, dx, RELEASE_M[0] + shift, RELEASE_M[1] + shift)
    watches: list[ae.Watch] = [ae.Slab(x, dx, s) for s in stations]
    if scheme == "reference":

        def see(t: float, h: F64, q: F64) -> bool:
            for watch in watches:
                watch.see(t, h)
            return all(watch.arrival is not None for watch in watches)

        l2.independent_march(
            z, h0, np.zeros(x.size), dx, valley["mu"], valley["xi"], GIVE_UP_S, see
        )
    else:
        rows = np.ones((3, 1))
        ae.watched(
            z * rows, h0 * rows, dx, watches, GIVE_UP_S, show=lambda h: h[1],
            mu=valley["mu"], xi=valley["xi"],
        )  # fmt: skip
    return {"arrival_s": [watch.arrival for watch in watches]}


def strip_path(valley: dict[str, Any], dx: float, shift: float, station: int) -> nb.PathGround:
    """The ground of the run from the upper end of the release to a station."""
    x, z, stations = strip_cells(valley, dx, shift)
    first = int(np.searchsorted(x, RELEASE_M[0] + shift))
    last = int(np.searchsorted(x, stations[station] + ae.SLAB_M))
    return nb.strip_ground(z[first : last + 1], dx)


# -- valleys across the grid -----------------------------------------------------------------------

LENGTH_M, HALF_M = 6000.0, 420.0
POOL_M = (200.0, 1200.0)
REACH_M = 1500.0
BLEND_M = 300.0
STATIONS_M = (2700.0, 4200.0, 5700.0)
ANGLES = (11.0, 20.0, 31.0, 45.0)


def draw_across() -> dict[str, dict[str, Any]]:
    """The 12 valleys of section 5 of the plan."""
    rng = np.random.default_rng(ACROSS_SEED)
    out: dict[str, dict[str, Any]] = {}
    for i in range(ACROSS):
        reaches = []
        for _ in range(3):
            if rng.random() < 0.5:
                reaches.append({"shape": "V", "floor": 0.0, "side": float(rng.uniform(0.2, 1.2))})
            else:
                reaches.append({
                    "shape": "trough", "floor": float(rng.uniform(40.0, 240.0)),
                    "side": float(rng.uniform(0.5, 3.0)),
                })  # fmt: skip
        feature = str(rng.choice(["none", "one drop", "two drops", "pools"]))
        drops = [
            {"at": float(rng.uniform(1500.0, 5400.0)), "drop": float(rng.uniform(8.0, 40.0))}
            for _ in range({"one drop": 1, "two drops": 2}.get(feature, 0))
        ]
        pools = None
        if feature == "pools":
            period = REACH_M / round(REACH_M / float(rng.uniform(200.0, 400.0)))
            pools = {
                "reach": int(rng.integers(0, 3)), "wave": float(rng.uniform(1.5, 4.0)),
                "period": period,
            }  # fmt: skip
        out[f"across {i + 1:02d}"] = json.loads(
            json.dumps({
                "reaches": reaches, "feature": feature, "drops": drops, "pools": pools,
                "fall": float(rng.uniform(0.04, 0.10)),
                "mu": float(np.exp(rng.uniform(math.log(0.01), math.log(0.05)))),
                "xi": float(np.exp(rng.uniform(math.log(400.0), math.log(2000.0)))),
                "depth": float(rng.uniform(20.0, 40.0)),
                "angles": [0.0, *sorted(float(a) for a in rng.choice(ANGLES, 2, replace=False))],
            }),
            parse_float=lambda text: round(float(text), 4),
        )  # fmt: skip
    return out


def side_height(valley: dict[str, Any], along: F64, away: F64) -> F64:
    """Height of the valley side above the floor. Reaches are blended over 300 m."""
    heights = [r["side"] * np.maximum(away - r["floor"] / 2.0, 0.0) for r in valley["reaches"]]
    out = heights[0]
    for i in (1, 2):
        share = np.clip((along - (POOL_M[1] + i * REACH_M - BLEND_M / 2.0)) / BLEND_M, 0.0, 1.0)
        out = out * (1.0 - share) + heights[i] * share
    return np.asarray(out)


def floor_height(valley: dict[str, Any], along: F64) -> F64:
    z = (LENGTH_M - along) * valley["fall"]
    for drop in valley["drops"]:
        z = z - drop["drop"] * np.clip((along - drop["at"]) / RAMP_M, 0.0, 1.0)
    pools = valley["pools"]
    if pools:
        begin = POOL_M[1] + pools["reach"] * REACH_M
        inside = (along >= begin) & (along < begin + REACH_M)
        wave = pools["wave"] * np.sin(2.0 * math.pi * (along - begin) / pools["period"])
        z = z + np.where(inside, wave, 0.0)
    return np.asarray(z)


def across_bed(valley: dict[str, Any], angle: float, dx: float) -> tuple[F64, ...]:
    """`(along, across, ground, water)`: means over each cell of the true ground."""
    fine = max(2, round(dx / 3.75))
    along, across, _, _ = oblique.frame(angle, LENGTH_M, HALF_M, dx / fine, 2 * fine)

    def mean(values: F64) -> F64:
        rows, cols = values.shape[0] // fine, values.shape[1] // fine
        cut = values[: rows * fine, : cols * fine]
        return np.asarray(cut.reshape(rows, fine, cols, fine).mean(axis=(1, 3)))

    away = np.abs(across)
    side = side_height(valley, along, away)
    ground = floor_height(valley, along) + side
    released = (along > POOL_M[0]) & (along < POOL_M[1])
    water = np.where(released, np.maximum(valley["depth"] - side, 0.0), 0.0)
    return mean(along), mean(across), mean(ground), mean(water)


def run_across(name: str, angle: float, dx: float) -> dict[str, Any]:
    valley = draw_across()[name]
    along, across, ground, water = across_bed(valley, angle, dx)
    away = np.abs(across)
    cells = [
        np.flatnonzero((np.abs(along - s) <= max(30.0, dx / 2)) & (away < max(90.0, dx)))
        for s in STATIONS_M
    ]
    found: list[float | None] = [None] * len(cells)

    def probe(t: float, dt: float, h: F64, u: F64, v: F64) -> None:
        flat = h.ravel()
        for i, here in enumerate(cells):
            if found[i] is None and float(flat[here].max()) > ae.THRESHOLD_M:
                found[i] = t
        if all(f is not None for f in found):
            raise ae.Arrived

    with suppress(ae.Arrived):
        ae.march(
            ground, water, t_end=ACROSS_GIVE_UP_S, dx=dx, mask=away < HALF_M + 2 * dx,
            mu=valley["mu"], xi=valley["xi"], probe=probe,
        )  # fmt: skip
    return {"arrival_s": found}


def across_path(valley: dict[str, Any], angle: float, dx: float, station: int) -> nb.PathGround:
    """The ground of the run along the valley line from the release to a station."""
    _, _, ground, _ = across_bed(valley, angle, dx)
    c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    ends = np.array([POOL_M[0], STATIONS_M[station]])
    line = np.stack([ends * c + HALF_M * s, ends * s + HALF_M * c], axis=1)
    return nb.read_ground(ground, dx, line)


def true_width_class(valley: dict[str, Any], dx: float, station: int) -> str:
    """The narrowest reach as far as a station, by its true width 10 m above the floor."""
    widths = [
        r["floor"] + 2.0 * nb.WIDTH_ABOVE_FLOOR_M / r["side"]
        for r in valley["reaches"][: station + 1]
    ]
    return nb.width_class(min(widths), dx)


# -- the jobs --------------------------------------------------------------------------------------

Job = tuple[str, str, str]
RUNS: dict[str, Callable[..., dict[str, Any]]] = {"strip": run_strip, "across": run_across}


def job(part: str, kind: str, /, **options: Any) -> Job:
    return part, kind, json.dumps(options, sort_keys=True)


def path_of(work: Path, this: Job) -> Path:
    return work / f"{hashlib.sha256(f'{this[1]} {this[2]}'.encode()).hexdigest()[:20]}.json"


def jobs() -> Iterator[Job]:
    for name in draw_strips():
        for dx in STRIP_REFERENCE_M:
            yield job("strips", "strip", name=name, scheme="reference", dx=dx, shift=0.0)
        for dx in CELLS_M:
            for place in PLACES:
                yield job("strips", "strip", name=name, scheme="solver", dx=dx, shift=place * dx)
    for name, valley in draw_across().items():
        for dx in ACROSS_REFERENCE_M:
            yield job("across", "across", name=name, angle=0.0, dx=dx)
        for dx in CELLS_M:
            for angle in valley["angles"]:
                yield job("across", "across", name=name, angle=angle, dx=dx)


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
    row = {"part": part, "kind": kind, "options": options, "result": result, "processor_s": took}
    path_of(Path(work), this).write_text(json.dumps(row) + "\n", encoding="utf-8")
    return f"{took:8.1f} s {part} {text} {result}"


def stored(work: Path, this: Job) -> dict[str, Any]:
    row: dict[str, Any] = json.loads(path_of(work, this).read_text())
    return row


# -- the count -------------------------------------------------------------------------------------

STATEMENTS = ("S0 raw", "S1-max", "S1-sum", "S1-flat")


def judge(
    arrival: float | None,
    reference: float | None,
    moves: float | None,
    ground: nb.PathGround,
    table: list[dict[str, Any]],
) -> dict[str, Any]:
    """One station of one run against its reference, for every statement."""
    kinds = nb.kinds_of(ground)
    out: dict[str, Any] = {"arrival_s": arrival, "reference_s": reference, "kinds": list(kinds)}
    if reference is None or moves is None:
        out["counts"] = "no: the reference does not arrive" + (
            "" if arrival is None else ", and the solver does"
        )
        return out
    if moves >= REFERENCE_MOVES_AT_MOST:
        out["counts"] = f"no: the reference moves by {100 * moves:.1f} % between its two cells"
        return out
    if arrival is None:
        out["counts"] = "no: the forecast has no arrival, and the reference arrives"
        return out
    out |= {"counts": "yes", "reference_moves": round(moves, 4)}
    out["error"] = round(arrival / reference - 1.0, 4)
    times: dict[str, float | None] = {"S0 raw": arrival}
    for rule in ("max", "sum"):
        said = nb.not_before(arrival, ground, table, rule)
        times[f"S1-{rule}"] = said.not_before_s
        band = nb.widened_band(arrival, arrival, ground, table, rule)
        out[f"S2-{rule} upper over reference"] = (
            None if band.not_after_s is None else round(band.not_after_s / reference, 4)
        )
        out[f"S2-{rule} has a lower end"] = band.not_before_s is not None
        if rule == "max":
            out["reasons"] = list(said.reasons)
    times["S1-flat"] = arrival / (1.0 + nb.flat_late(ground.cells_m, table))
    out["T over reference"] = {
        name: None if t is None else round(t / reference, 4) for name, t in times.items()
    }
    return out


def summary(stations: list[dict[str, Any]]) -> dict[str, Any]:
    """The counts of section 5 of the plan over a set of station runs."""
    counted = [s for s in stations if s["counts"] == "yes"]
    out: dict[str, Any] = {
        "station_runs": len(stations),
        "counted": len(counted),
        "not_counted": {
            reason: sum(s["counts"] == reason for s in stations)
            for reason in sorted({s["counts"].split(" by ")[0] for s in stations} - {"yes"})
        }
        | {
            "no: the reference moves": sum(
                s["counts"].startswith("no: the reference moves") for s in stations
            )
        },
    }
    if not counted:
        return out
    errors = [s["error"] for s in counted]
    out["solver_error"] = {"earliest": min(errors), "latest": max(errors)}
    for name in STATEMENTS:
        given = [
            (s["T over reference"][name], s["reference_moves"])
            for s in counted
            if s["T over reference"][name] is not None
        ]
        ratios = [r for r, _ in given]
        out[name] = {
            "gives_a_time": len(given),
            "gives_none": len(counted) - len(given),
            "too_late": sum(r > 1.0 + moves for r, moves in given),
            "too_late_strictly": sum(r > 1.0 for r in ratios),
            "latest_T_over_reference": max(ratios) if ratios else None,
            "median_T_over_reference": round(float(np.median(ratios)), 4) if ratios else None,
            "smallest_T_over_reference": min(ratios) if ratios else None,
        }
    for rule in ("max", "sum"):
        lower = [s for s in counted if s[f"S2-{rule} has a lower end"]]
        upper = [s[f"S2-{rule} upper over reference"] for s in lower]
        ends = [u for u in upper if u is not None]
        below = sum(s["T over reference"][f"S1-{rule}"] > 1.0 + s["reference_moves"] for s in lower)
        widths = [
            u / s["T over reference"][f"S1-{rule}"]
            for s, u in zip(lower, upper, strict=True)
            if u is not None
        ]
        out[f"S2-{rule}"] = {
            "gives_a_band": len(lower),
            "no_latest_time": len(upper) - len(ends),
            "reference_before_the_band": below,
            "reference_after_the_band": sum(
                u < 1.0 - s["reference_moves"]
                for s, u in zip(lower, upper, strict=True)
                if u is not None
            ),
            "median_upper_over_lower": round(float(np.median(widths)), 3) if widths else None,
        }
    reasons: dict[str, int] = {}
    for s in counted:
        for reason in s.get("reasons", []):
            key = reason.split(":")[0]
            reasons[key] = reasons.get(key, 0) + 1
    out["why_no_time"] = dict(sorted(reasons.items()))
    return out


def moved(fine: float | None, coarse: float | None) -> float | None:
    if fine is None:
        return None
    return 1.0 if coarse is None else abs(coarse / fine - 1.0)


def report(work: Path) -> dict[str, Any]:
    table = nb.load_table(TABLE)
    groups: dict[str, list[dict[str, Any]]] = {}
    valleys: dict[str, Any] = {}
    seconds = 0.0
    runs = failed = 0
    for this in dict.fromkeys(jobs()):
        row = stored(work, this)
        runs, seconds = runs + 1, seconds + row["processor_s"]
        failed += "failed" in row["result"]

    def arrivals(part: str, **options: Any) -> list[float | None]:
        result = stored(work, job(part, "strip" if part == "strips" else "across", **options))[
            "result"
        ]
        found: list[float | None] = result.get("arrival_s", [])
        return found

    for name, valley in draw_strips().items():
        fine, coarse = (
            arrivals("strips", name=name, scheme="reference", dx=dx, shift=0.0)
            for dx in STRIP_REFERENCE_M
        )
        entry: dict[str, Any] = {"made_of": valley, "reference_s": fine, "runs": {}}
        for dx in CELLS_M:
            for place in PLACES:
                found = arrivals("strips", name=name, scheme="solver", dx=dx, shift=place * dx)
                judged = []
                for i, arrival in enumerate(found):
                    ground = strip_path(valley, dx, place * dx, i)
                    one = judge(arrival, fine[i], moved(fine[i], coarse[i]), ground, table)
                    has_pass = "R" in valley["order"][: i + 1]
                    where = "along the grid, " + ("with a pass" if has_pass else "without a pass")
                    groups.setdefault(f"{where}; {dx:g} m", []).append(one)
                    judged.append(one)
                entry["runs"][f"{dx:g} m, place {place:g}"] = judged
        valleys[name] = entry
    for name, valley in draw_across().items():
        fine, coarse = (
            arrivals("across", name=name, angle=0.0, dx=dx) for dx in ACROSS_REFERENCE_M
        )
        entry = {"made_of": valley, "reference_s": fine, "runs": {}}
        for dx in CELLS_M:
            for angle in valley["angles"]:
                found = arrivals("across", name=name, angle=angle, dx=dx)
                judged = []
                for i, arrival in enumerate(found):
                    ground = across_path(valley, angle, dx, i)
                    one = judge(arrival, fine[i], moved(fine[i], coarse[i]), ground, table)
                    width = true_width_class(valley, dx, i)
                    where = (
                        f"a valley with sides, along the grid, {width}"
                        if angle == 0.0
                        else f"across the grid, {width}"
                    )
                    one["angle_deg"] = angle
                    groups.setdefault(f"{where}; {dx:g} m", []).append(one)
                    judged.append(one)
                entry["runs"][f"{dx:g} m, {angle:g} degrees"] = judged
        valleys[name] = entry
    return {
        "provenance": "simulated",
        "generated_by": "scripts/runout_not_before.py",
        "plan": "reports/runout/NOT_BEFORE_PLAN.md",
        "solver": f"serac-swe-voellmy v{SOLVER_VERSION}",
        "what_it_is": "Made-up valleys that the table of measured errors has not seen, run at 60 "
        "and 30 m and against a reference on finer cells, and each candidate statement of "
        "serac.models.runout.not_before counted against the reference. Not r.avaflow. No Langtang "
        "arrival or reach was read. Written by an AI agent; no person has reviewed it.",
        "limits": "One run stands for a forecast. The reference of the valleys across the grid is "
        "this solver along the grid at 7.5 m cells, which is not independent. A made-up valley is "
        "not drawn from nature: no count here is a rate for a real valley.",
        "units": "T over reference: 1 is the reference arrival, above 1 is too late, 0 is 'now'",
        "seeds": {"strips": STRIP_SEED, "across": ACROSS_SEED},
        "runs": runs,
        "runs_that_failed": failed,
        "processor_minutes": round(seconds / 60.0, 1),
        "summary": {name: summary(stations) for name, stations in sorted(groups.items())},
        "valleys": valleys,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--only", default="")
    parser.add_argument("--report", action="store_true")
    args = parser.parse_args()
    if args.report:
        RECORD.write_text(json.dumps(report(args.work), indent=1) + "\n", encoding="utf-8")
        sys.stdout.write(f"wrote {RECORD.relative_to(REPO)}\n")
        return
    args.work.mkdir(parents=True, exist_ok=True)
    left = [
        (str(args.work), this)
        for this in dict.fromkeys(jobs())
        if args.only in this[0] and not path_of(args.work, this).exists()
    ]
    left.sort(key=lambda task: json.loads(task[1][2])["dx"])
    sys.stdout.write(f"{len(left)} runs to make\n")
    with Pool(args.workers) as pool:
        for line in pool.imap_unordered(do, left):
            sys.stdout.write(line + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
