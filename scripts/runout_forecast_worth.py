"""Could the planned runout forecast be truthful with the solver it has? Two made-up worlds.

    nice -n 19 python scripts/runout_forecast_worth.py run --part sweep --work DIR
    nice -n 19 python scripts/runout_forecast_worth.py strips --strip C --last 16 --work DIR
    python scripts/runout_forecast_worth.py record --work DIR
    python scripts/runout_forecast_worth.py page
    python scripts/runout_forecast_worth.py check

Plan, committed before this file existed: `reports/runout/FORECAST_WORTH_PLAN.md`. In both worlds
the truth is the solver's own equations solved well, for parameters drawn from the registered
distributions (`design_v2.PRIORS`), and the forecast is read by the registered rule from 640 other
draws that carry the error of solver v0.7.0.

* World (a), `run`: arrival is a stated function of volume, friction and distance, and the measured
  errors are laid on it from the stored records. Cheap, for the large counts.
* World (b), `strips`: two made-up strips run by the solver as it ships and by the independent
  scheme on 3.75 m cells.

**Every valley is made up. Nothing here runs on the Langtang corridor or on an event of the
benchmark, and no Langtang arrival or reach is read, computed or written.** Both worlds trust the
equations, so nothing here validates a forecast. It is NOT r.avaflow. An AI agent wrote this; no
person has reviewed it.
"""

from __future__ import annotations

import argparse
import itertools
import json
import math
import re
import sys
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray

REPO = Path(__file__).resolve().parents[1]
for folder in (REPO, REPO / "tests" / "unit" / "models", REPO / "scripts", REPO / "src"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

from serac.models.runout.design_v2 import (  # noqa: E402
    BLOCKS,
    HORIZON_S,
    PRIORS,
    REGIME_SPLIT_MU,
    block,
)
from serac.models.runout.ensemble_forecast import VOLUME_CLASSES, volume_class_edges  # noqa: E402
from serac.models.runout.library import MIN_PAIRS, _spread  # noqa: E402
from serac.models.runout.orderstats import (  # noqa: E402
    MIN_ARRIVED_FOR_TAIL,
    clopper_pearson,
    order_bounds,
)
from serac.models.runout.params import GRAVITY, SOLVER_NAME, SOLVER_VERSION  # noqa: E402

F64 = NDArray[np.float64]
BOOL = NDArray[np.bool_]
Result = dict[str, Any]

REPORTS = REPO / "reports" / "runout"
RECORD = REPORTS / f"forecast_worth_v{SOLVER_VERSION}.json"
PAGE = REPORTS / "FORECAST_WORTH.md"
ERRORS = REPORTS / f"solver_errors_v{SOLVER_VERSION}.json"
VALLEYS = REPORTS / f"valley_reference_v{SOLVER_VERSION}.json"
SILLS = REPORTS / f"sill_mend_v{SOLVER_VERSION}.json"

SEED = 2027010211
"""Section 5 of the plan names it for world (b); world (a) uses it too, with the part's number."""

LIBRARY = block("library").size
PAIRS = block("grid30").size
TRUTHS = 4000
VALLEYS_A = 1000

# -- the registered distributions ------------------------------------------------------------------

PRIOR = {prior.name: prior for prior in PRIORS}
VOLUME, MU, XI = (PRIOR[name] for name in ("release_volume_m3", "mu", "xi_m_s2"))
VG = math.sqrt(VOLUME.low * VOLUME.high)
EDGES = volume_class_edges()


def draws(rng: np.random.Generator, n: int) -> tuple[F64, F64, F64]:
    """`n` independent draws of volume, `mu` and `xi` from the registered distributions."""
    unit = rng.random((n, 3))
    out = [
        np.exp(math.log(prior.low) + unit[:, i] * math.log(prior.high / prior.low))
        for i, prior in enumerate((VOLUME, MU, XI))
    ]
    return out[0], out[1], out[2]


def class_of(volume: F64) -> NDArray[np.int64]:
    """1 to 4. A draw on an edge is in the class above, as in the forecaster."""
    return np.clip(np.searchsorted(EDGES, volume, side="right"), 1, VOLUME_CLASSES)


def populations(volume: F64, mu: F64) -> dict[str, BOOL]:
    """The selections that a forecast without a volume publishes, and the narrowest of them."""
    a = mu < REGIME_SPLIT_MU
    number = class_of(volume)
    out: dict[str, BOOL] = {"whole": np.ones(volume.size, dtype=bool), "A": a, "B": ~a}
    for k in range(1, VOLUME_CLASSES + 1):
        out[f"class {k}"] = number == k
        out[f"class {k}, A"] = (number == k) & a
        out[f"class {k}, B"] = (number == k) & ~a
    return out


# -- the stated function of world (a) --------------------------------------------------------------

H0_M = 20.0
"""Depth of flow at the geometric mean of the volume range. A convention of this world."""
EXPONENT = 1.0 / 3.0
"""Depth goes with this power of the volume. The share of arrival at a rise is also given for 1."""
NEAR = 0.25
"""A rise slows the crossing while the head is less than `1 + NEAR` times its height."""
RISES = ("sill", "pass")
KINDS = ("even", "sides along", "sides across", "sides at 45", "drops", "pools", *RISES)


@dataclass(frozen=True)
class Valley:
    """A chain of reaches. A station stands at the end of each."""

    length: F64
    fall: F64
    kind: tuple[str, ...]
    height: F64
    """Of a rise, in metres of head; nan elsewhere."""

    @property
    def reaches(self) -> int:
        return len(self.kind)


def travel(
    valley: Valley,
    volume: F64,
    mu: F64,
    xi: F64,
    *,
    law: float,
    factor: F64 | None = None,
    never: BOOL | None = None,
    shift: F64 | None = None,
    exponent: float = EXPONENT,
    probe: int | None = None,
) -> F64:
    """Arrival at the end of every reach, in seconds; `inf` where the flow is not there in time.

    The truth has no `factor`, `never` or `shift`. The solver's time on a reach is the truth's times
    `factor`; `never` ends its path on a reach; `shift` moves the limit of a rise (plus: it needs
    more). `law` is the constant of the slowing close above a rise. With `probe` the answer is
    instead the head at the start of that reach, `nan` for flows that do not get there.
    """
    n = volume.size
    h = H0_M * (volume / VG) ** exponent
    t, u = np.zeros(n), np.zeros(n)
    alive = np.ones(n, dtype=bool)
    out = np.full((n, valley.reaches), np.inf)
    for r in range(valley.reaches):
        s, long = float(valley.fall[r]), float(valley.length[r])
        driven = s > mu
        steady = np.sqrt(xi * h * np.clip(s - mu, 0.0, None))
        with np.errstate(divide="ignore", invalid="ignore"):
            run = np.where(driven, np.inf, u**2 / (2.0 * GRAVITY * np.where(driven, 1.0, mu - s)))
            leaves = np.where(driven, steady, u * np.sqrt(np.clip(1.0 - long / run, 0.0, 1.0)))
            mean = np.where(driven, steady, 0.5 * (u + leaves))
            took = np.where(mean > 0.0, long / np.where(mean > 0.0, mean, 1.0), np.inf)
        stops = ~driven & (run < long)
        if valley.kind[r] in RISES:
            head = h + np.where(driven, steady, u) ** 2 / (2.0 * GRAVITY)
            if probe == r:
                return np.where(alive, head, np.nan)
            limit = float(valley.height[r]) * (1.0 if shift is None else 1.0 + float(shift[r]))
            over = head / limit - 1.0
            crosses = over > 0.0
            slow = np.clip(np.log(NEAR / np.where(crosses, over, NEAR)), 0.0, None)
            took = took * (1.0 + law * slow)
            stops = stops | ~crosses
        if factor is not None:
            took = took * (factor[r] if factor.ndim == 1 else factor[:, r])
        if never is not None:
            stops = stops | (never[r] if never.ndim == 1 else never[:, r])
        alive = alive & ~stops
        t = t + np.where(alive, took, 0.0)
        u = leaves
        out[:, r] = np.where(alive & (t <= HORIZON_S), t, np.inf)
    return out


# -- the measured errors, from the stored records --------------------------------------------------

CELLS = (60, 30)
ANGLES = {"sides along": (0.0,), "sides across": (14.0, 31.0), "sides at 45": (45.0,)}
LAST = 3
"""The station 4,500 m down the valleys of `VALLEY_REFERENCE.md`, as its page reads them."""


def _row(rows: list[Result], kind: str, ground: str, cells: int) -> Result:
    found = [
        row
        for row in rows
        if row["kind"] == kind and row["ground"].startswith(ground) and row["cells_m"] == str(cells)
    ]
    if len(found) != 1:
        raise KeyError(f"{len(found)} rows for {kind}, {ground}, {cells} m")
    return found[0]


def measured_errors() -> Result:
    """What is laid on each kind of ground at each cell size, and where it comes from.

    For every kind and cell size either `values`, the recorded errors one by one (`None` is a run
    that never arrived), or `between`, the two ends of a row whose record lists no single values.
    Rises have `limit` too: how far the least amount that crosses is moved, as a fraction.
    """
    rows = json.loads(ERRORS.read_text(encoding="utf-8"))["rows"]
    out: Result = {"even": {str(c): {"values": [0.0]} for c in CELLS}}

    valleys = json.loads(VALLEYS.read_text(encoding="utf-8"))
    finest: dict[str, tuple[float, float]] = {}
    for run in valleys["reference_runs"]:
        if run["form"] != "ground" or run["plain_hll"] or run["velocities_constant_in_a_cell"]:
            continue
        across, arrival = run["across_m"], run["arrival_s"]["0.02"][LAST]
        if arrival is not None and across < finest.get(run["valley"], (math.inf, 0.0))[0]:
            finest[run["valley"]] = (across, arrival)
    for kind, angles in ANGLES.items():
        out[kind] = {}
        for cells in CELLS:
            values: list[float | None] = []
            for run in sorted(valleys["solver_runs"], key=lambda r: (r["valley"], r["angle_deg"])):
                if run["angle_deg"] in angles and run["cells_m"] == cells:
                    arrival = run["arrival_s"]["0.02"][LAST]
                    reference = finest[run["valley"]][1]
                    values.append(None if arrival is None else round(arrival / reference - 1.0, 4))
            out[kind][str(cells)] = {"values": values}
        out[kind]["from"] = "valley_reference_v0.7.0.json, last station, against the finest mesh"

    ground = {
        "drops": ("drops, along the grid", "level floors joined by drops of 4 to 100 m"),
        "pools": (
            "pools, along the grid",
            "wavy floor with a 4 % fall, channel two cells wide, low",
        ),
        "pools, high friction": ("pools, along the grid", "wavy floor of 3 m every 400 m, high"),
        "sill": ("missed test: sills", "the beds of 5 missed tests"),
        "pass": ("pass below the head", "a flow without friction climbs"),
    }
    for kind, (name, text) in ground.items():
        out[kind] = {"from": f"solver_errors_v0.7.0.json, row '{name}: {text}'"}
        for cells in CELLS:
            row = _row(rows, name, text, cells)
            out[kind][str(cells)] = {"between": [row["earliest"], row["latest"]]}

    import runout_sill_mend_report as sill

    record = sill.Record(json.loads(SILLS.read_text(encoding="utf-8")))
    for kind, beds, surge in (
        ("sill", ("S1", "S2", "S3", "S4"), "any"),
        ("pass", ("P1", "P2", "P3"), "first"),
        ("pools", ("W1", "W2", "W3"), "any"),
    ):
        for cells in CELLS:
            limits = []
            for bed in beds:
                reference = record.limit(bed, "reference", sill.REFERENCE_M, surge)
                for e in sill.limit_errors(record, bed, surge, float(cells), "v0.7.0"):
                    if e is None or reference is None:
                        raise ValueError(f"{kind} at {cells} m has a run without a limit")
                    # A pass is recorded as the reference's limit less the solver's, in hundredths
                    # of the head. The solver crosses a pass that is higher by that much, so the
                    # head it needs is the reference's limit over its own, less one.
                    moved = reference / (reference - e / 100.0) - 1.0 if kind == "pass" else e / 100
                    limits.append(round(moved, 5))
            out[kind].setdefault(str(cells), {})["limit"] = limits
        out[kind]["limit_from"] = f"sill_mend_v0.7.0.json, beds {', '.join(beds)}, four places"

    slow = []
    for bed in ("S1", "S2", "S3", "S4"):
        limit = record.limit(bed, "reference", sill.REFERENCE_M)
        rows_of = {
            run["options"]["amount"] / limit - 1.0: run["result"]
            for run in record.find("at", part=("at", "far"), bed=bed, scheme="reference")
        }
        over = sorted(rows_of)
        far = rows_of[over[-1]]
        at = far["decides"]
        for x in over[:-1]:
            extra = rows_of[x]["arrival_s"][at] / far["arrival_s"][at] - 1.0
            slow.append(round(extra / math.log(over[-1] / x), 4))
    out["sill"]["law"] = {
        "constant": round(float(np.mean(slow)), 3),
        "single_values": slow,
        "what": "extra time of the reference's crossing at 1.05 and 1.10 times the limit over its "
        "time at 1.25 times, divided by ln(0.25 / (amount over limit - 1)); beds S1 to S4",
    }
    return out


def _pick(entry: Result, unit: F64, index: NDArray[np.int64]) -> tuple[F64, BOOL]:
    """Errors and `never` for draws `unit` in [0, 1) and whole numbers `index`."""
    if "between" in entry:
        low, high = entry["between"]
        return low + unit * (high - low), np.zeros(unit.shape, dtype=bool)
    values = entry["values"]
    chosen = index % len(values)
    never = np.asarray([v is None for v in values])[chosen]
    return np.asarray([0.0 if v is None else v for v in values])[chosen], never


def _pick_arrived(entry: Result, index: NDArray[np.int64]) -> F64:
    """As `_pick`, among the runs that arrived only."""
    values = np.asarray([v for v in entry["values"] if v is not None])
    return np.asarray(values[index % len(values)])


@dataclass(frozen=True)
class Laid:
    """The solver's error on the reaches of one valley at one cell size."""

    factor: F64
    never: BOOL
    shift: F64


READINGS = ("by the ground", "half and half", "by the simulation")
BIG = 1 << 30


def laid_on(
    rng: np.random.Generator,
    errors: Result,
    kinds: tuple[str, ...],
    n: int,
    reading: str,
    *,
    with_never: bool = True,
    pools: str = "pools",
) -> dict[int, Laid]:
    """The solver's error for `n` simulations on reaches of `kinds`, at both cell sizes.

    The two cell sizes share their draws: the same bed of a record gives both, and where a row has
    only its two ends, the same place between them. So a bed that is bad at 60 m is bad at 30 m.
    """
    reaches = len(kinds)
    ground_unit, ground_index = rng.random(reaches), rng.integers(0, BIG, reaches)
    own_unit, own_index = rng.random((n, reaches)), rng.integers(0, BIG, (n, reaches))
    own = rng.random((n, reaches)) < {READINGS[0]: 0.0, READINGS[1]: 0.5, READINGS[2]: 1.0}[reading]
    limit_index = rng.integers(0, BIG, reaches)
    out = {}
    for cells in CELLS:
        factor, never = np.ones((n, reaches)), np.zeros((n, reaches), dtype=bool)
        shift = np.zeros(reaches)
        for r, kind in enumerate(kinds):
            entry = errors[pools if kind == "pools" else kind][str(cells)]
            unit = np.where(own[:, r], own_unit[:, r], ground_unit[r])
            index = np.where(own[:, r], own_index[:, r], ground_index[r])
            error, ends = _pick(entry, unit, index)
            if not with_never and "values" in entry:
                error, ends = _pick_arrived(entry, index), np.zeros(n, dtype=bool)
            factor[:, r], never[:, r] = 1.0 + error, ends
            if kind in RISES:
                limits = errors[kind][str(cells)]["limit"]
                shift[r] = limits[int(limit_index[r]) % len(limits)]
        out[cells] = Laid(factor, never, shift)
    return out


# -- a forecast by the registered rule -------------------------------------------------------------


def allowance(base: F64, other: F64) -> tuple[F64, F64]:
    """Section 3.4 of the pre-registration, for every station: the log factors `early` and `late`.

    `base` are the paired simulations on the main grid and `other` the same on the second one. A
    station with fewer than ten pairs takes the largest found at any other; with none, nothing.
    """
    stations = base.shape[1]
    early, late, measured = np.zeros(stations), np.zeros(stations), np.zeros(stations, dtype=bool)
    for j in range(stations):
        pair = np.isfinite(base[:, j]) & np.isfinite(other[:, j])
        found = _spread(np.log(base[pair, j] / other[pair, j]))
        early[j], late[j] = found["up"], found["down"]
        measured[j] = int(pair.sum()) >= MIN_PAIRS
    if measured.any():
        early[~measured], late[~measured] = early[measured].max(), late[measured].max()
    return early, late


def bounds(times: F64, early: float = 0.0, late: float = 0.0) -> tuple[float, float, float] | None:
    """`(low, median, high)` as published, or None with too few arrivals for a 5 % bound."""
    arrived = times[np.isfinite(times)]
    if arrived.size < MIN_ARRIVED_FOR_TAIL:
        return None
    found = order_bounds(arrived)
    if found is None or found.low is None or found.high is None or found.best is None:
        return None
    return found.low * math.exp(-early), found.best, min(found.high * math.exp(late), HORIZON_S)


def share_limits(arrived: BOOL, a: BOOL) -> tuple[float, float, float]:
    """Section 2.4: the share that arrive, and limits that span the two regimes."""
    sides = [clopper_pearson(int(arrived[w].sum()), int(w.sum())) for w in (a, ~a) if w.any()]
    return float(arrived.mean()), min(s[0] for s in sides), max(s[1] for s in sides)


KEPT = (0.02, 0.08)
BROKEN = 0.10
"""Section 3 of the plan: kept from 2 to 8 %, strained to 10 %, broken above."""


def verdict(miss: float) -> str:
    if miss < KEPT[0]:
        return "too wide"
    if miss <= KEPT[1]:
        return "kept"
    return "strained" if miss <= BROKEN else "broken"


def judged(forecast: F64, truth: F64, early: float, late: float) -> Result | None:
    """Both miss rates of one selection at one station. None if either side has too few arrivals."""
    found = bounds(forecast, early, late)
    arrives = truth[np.isfinite(truth)]
    if found is None or arrives.size < MIN_ARRIVED_FOR_TAIL:
        return None
    low, _, high = found
    return {"early": float((arrives < low).mean()), "late": float((arrives > high).mean())}


# -- world (a): families of valleys ----------------------------------------------------------------


def _kinds(rng: np.random.Generator, family: str, reaches: int) -> tuple[str, ...]:
    if family.startswith("all "):
        return (family[4:].split(",")[0],) * reaches
    if family.startswith("a quarter "):
        return tuple(family[10:] if r % 4 == 1 else "even" for r in range(reaches))
    if family in RISES:
        return tuple(family if r == reaches // 2 else "even" for r in range(reaches))
    if family.startswith("mixed"):
        drawn = [KINDS[int(i)] for i in rng.integers(0, len(KINDS) - len(RISES), reaches)]
        if rng.random() < 0.5:
            drawn[reaches // 2] = "sill"
        return tuple(drawn)
    raise KeyError(family)


def valley_of(
    rng: np.random.Generator, kinds: tuple[str, ...], law: float, crossing: float | None = None
) -> Valley:
    """Reaches of 2 to 4 km with falls of 2 to 12 %. The height of a rise is set so that a drawn
    share, between 0.2 and 0.8, of the truths that get to it cross it."""
    reaches = len(kinds)
    made = Valley(
        rng.uniform(2000.0, 4000.0, reaches),
        rng.uniform(0.02, 0.12, reaches),
        kinds,
        np.full(reaches, np.nan),
    )
    pilot = draws(rng, 4000)
    for r, kind in enumerate(kinds):
        if kind in RISES:
            share = rng.uniform(0.2, 0.8) if crossing is None else crossing
            head = travel(made, *pilot, law=law, probe=r)
            there = head[np.isfinite(head)]
            made.height[r] = float(np.quantile(there, 1.0 - share)) if there.size else 1.0
    return made


FAMILIES = (
    "all even",
    "all sides along",
    "all sides across",
    "all sides at 45",
    "all drops",
    "all pools",
    "all pools, high friction rows",
    "a quarter sides along",
    "a quarter sides across",
    "sill",
    "pass",
    "mixed",
    "mixed, the whole earlier than the sum",
    "all sides along, never left out",
    "all sides across, never left out",
)
SHORTFALL = (0.023, 0.126)
"""Gap 254: the whole error was earlier than the sum of the stretches by 2.3 to 12.6 points."""
FORECASTS = ("60 m with the allowance", "60 m without", "30 m without")
JUDGED = ("whole", "A", "B", "class 1", "class 4", "class 4, A", "class 1, B")
CROSSED = {"class 1 by the whole range": "class 1", "class 4 by the whole range": "class 4"}
PLACES = ("first", "last")


def one_valley(rng: np.random.Generator, family: str, errors: Result, reading: str) -> Result:
    """One valley, its library and truths, and each forecast at the first and the last place."""
    law = errors["sill"]["law"]["constant"]
    kinds = _kinds(rng, family, int(rng.integers(6, 13)))
    valley = valley_of(rng, kinds, law)
    volume, mu, xi = draws(rng, LIBRARY)
    laid = laid_on(
        rng,
        errors,
        kinds,
        LIBRARY,
        reading,
        with_never="never left out" not in family,
        pools="pools, high friction" if "high friction" in family else "pools",
    )
    less = 1.0 - rng.uniform(*SHORTFALL) if "earlier than the sum" in family else 1.0
    runs = {
        cells: less
        * travel(valley, volume, mu, xi, law=law, factor=on.factor, never=on.never, shift=on.shift)
        for cells, on in laid.items()
    }
    runs = {cells: np.where(run <= HORIZON_S, run, np.inf) for cells, run in runs.items()}
    early, late = allowance(runs[60][:PAIRS], runs[30][:PAIRS])
    true = draws(rng, TRUTHS)
    truth = travel(valley, *true, law=law)
    library, fresh = populations(volume, mu), populations(true[0], true[1])
    out: Result = {"kinds": sorted(set(kinds)), "reaches": len(kinds), "places": {}}
    for place, j in zip(PLACES, (0, len(kinds) - 1), strict=True):
        here: Result = {"allowance": [round(float(early[j]), 4), round(float(late[j]), 4)]}
        for forecast in FORECASTS:
            run = runs[30 if forecast.startswith("30") else 60][:, j]
            widen = (float(early[j]), float(late[j])) if "with the" in forecast else (0.0, 0.0)
            misses = {
                name: judged(run[library[name]], truth[fresh[name], j], *widen) for name in JUDGED
            } | {name: judged(run, truth[fresh[of], j], *widen) for name, of in CROSSED.items()}
            share, low, high = share_limits(np.isfinite(run), library["A"])
            real = float(np.isfinite(truth[:, j]).mean())
            here[forecast] = {
                "misses": misses,
                "share": [share, real, low, high],
                "share_in_regimes": [
                    [
                        float(np.isfinite(run[library[s]]).mean()),
                        float(np.isfinite(truth[fresh[s], j]).mean()),
                    ]
                    for s in ("A", "B")
                ],
            }
        arrives = truth[np.isfinite(truth[:, j]), j]
        here["truth_late_over_early"] = (
            None
            if arrives.size < 40
            else float(np.quantile(arrives, 0.95) / np.quantile(arrives, 0.05))
        )
        here["early_needed"] = _needed(runs, library["whole"], truth[:, j], j)
        out["places"][place] = here
    return out


def _needed(runs: dict[int, F64], whole: BOOL, truth: F64, j: int) -> dict[str, float | None]:
    """The log factor by which a raw early bound would have to be moved earlier to be missed 5 % of
    the time: its logarithm over the truth's own 5 % point. Minus where it is already earlier."""
    arrives = truth[np.isfinite(truth)]
    out: dict[str, float | None] = {}
    for cells, run in runs.items():
        found = bounds(run[whole, j])
        enough = found is not None and arrives.size >= MIN_ARRIVED_FOR_TAIL
        out[str(cells)] = (
            float(math.log(found[0] / np.quantile(arrives, 0.05))) if found and enough else None
        )
    return out


def _spread_of(values: list[float]) -> list[float] | None:
    """5th, 50th and 95th per cent point and the mean."""
    if not values:
        return None
    q = np.quantile(values, [0.05, 0.5, 0.95])
    return [round(float(x), 4) for x in (*q, np.mean(values))]


def gathered(valleys: list[Result]) -> Result:
    """Over the valleys of one family and reading: how often each promise holds."""
    out: Result = {"valleys": len(valleys)}
    for place in PLACES:
        rows: Result = {}
        for forecast in FORECASTS:
            here: Result = {}
            for name in (*JUDGED, *CROSSED):
                found = [v["places"][place][forecast]["misses"][name] for v in valleys]
                have = [f for f in found if f is not None]
                entry: Result = {"no_bound": len(found) - len(have)}
                for side in ("early", "late"):
                    values = [f[side] for f in have]
                    counts = {v: sum(verdict(x) == v for x in values) for v in VERDICTS}
                    entry[side] = {"spread": _spread_of(values), **counts}
                here[name] = entry
            shares = np.asarray([v["places"][place][forecast]["share"] for v in valleys])
            regimes = np.asarray(
                [v["places"][place][forecast]["share_in_regimes"] for v in valleys]
            )
            off = shares[:, 0] - shares[:, 1]
            here["share"] = {
                "error": _spread_of(off.tolist()),
                "wrong_by_more_than_0.04": int((np.abs(off) > 0.04).sum()),
                "truth_outside_the_limits": int(
                    ((shares[:, 1] < shares[:, 2]) | (shares[:, 1] > shares[:, 3])).sum()
                ),
                "in_a_regime_wrong_by_more_than_0.06": int(
                    (np.abs(regimes[:, :, 0] - regimes[:, :, 1]) > 0.06).any(axis=1).sum()
                ),
                "true_share": _spread_of(shares[:, 1].tolist()),
            }
            rows[forecast] = here
        width = [v["places"][place]["truth_late_over_early"] for v in valleys]
        rows["truth_late_over_early"] = _spread_of([w for w in width if w is not None])
        for cells in CELLS:
            need = [v["places"][place]["early_needed"][str(cells)] for v in valleys]
            rows[f"early_needed_{cells}"] = {
                "spread": _spread_of([x for x in need if x is not None]),
                "no_bound": sum(x is None for x in need),
            }
        rows["allowance"] = {
            side: _spread_of([v["places"][place]["allowance"][i] for v in valleys])
            for i, side in enumerate(("early", "late"))
        }
        out[place] = rows
    return out


VERDICTS = ("too wide", "kept", "strained", "broken")


def family_part(family: str, count: int = VALLEYS_A) -> Result:
    errors = measured_errors()
    number = FAMILIES.index(family)
    out: Result = {}
    for k, reading in enumerate(READINGS):
        valleys = [
            one_valley(np.random.default_rng([SEED, 1, number, k, i]), family, errors, reading)
            for i in range(count)
        ]
        out[reading] = gathered(valleys)
    return out


# -- world (a): one error everywhere ---------------------------------------------------------------

SWEEP_B = (-0.5, -0.3, -0.2, -0.1, -0.05, -0.03, 0.0, 0.03, 0.05, 0.1, 0.2, 0.3, 0.5, 1.0)
SWEEP_SCATTER = (0.0, 0.1, 0.2, 0.4)
SWEEP_VALLEYS = 400
SWEEP_NAMES = tuple(populations(np.ones(1), np.ones(1)))


def sweep_part(count: int = SWEEP_VALLEYS) -> Result:
    """Even valleys; the solver's time is the truth's times `1 + b`, and times a scatter of its own
    for each simulation. No allowance: the error is the same at 60 and 30 m."""
    law = measured_errors()["sill"]["law"]["constant"]
    sums: dict[tuple[float, float, str, str], list[float]] = {}
    closed: dict[tuple[float, str, str], list[float]] = {}
    width: dict[str, list[float]] = {name: [] for name in SWEEP_NAMES}
    corrected: dict[tuple[float, str], list[float]] = {}
    for i in range(count):
        rng = np.random.default_rng([SEED, 2, i])
        valley = valley_of(rng, ("even",) * int(rng.integers(6, 13)), law)
        volume, mu, xi = draws(rng, LIBRARY)
        true = draws(rng, TRUTHS)
        run = travel(valley, volume, mu, xi, law=law)[:, -1]
        truth = travel(valley, *true, law=law)[:, -1]
        noise = rng.standard_normal(LIBRARY)
        library, fresh = populations(volume, mu), populations(true[0], true[1])
        for name in SWEEP_NAMES:
            arrives = truth[fresh[name] & np.isfinite(truth)]
            if arrives.size >= 40:
                low, high = np.quantile(arrives, [0.05, 0.95])
                width[name].append(float(high / low))
                for b in SWEEP_B:
                    closed.setdefault((b, name, "early"), []).append(
                        float((arrives < low * (1.0 + b)).mean())
                    )
                    closed.setdefault((b, name, "late"), []).append(
                        float((arrives > min(high * (1.0 + b), HORIZON_S)).mean())
                    )
        for b in SWEEP_B:
            for scatter in SWEEP_SCATTER:
                wrong = run * (1.0 + b) * np.exp(scatter * noise)
                wrong = np.where(wrong <= HORIZON_S, wrong, np.inf)
                for name in SWEEP_NAMES:
                    found = judged(wrong[library[name]], truth[fresh[name]], 0.0, 0.0)
                    if found is not None:
                        for side in ("early", "late"):
                            sums.setdefault((b, scatter, name, side), []).append(found[side])
            # the error at 60 m only, the second grid right: what the allowance then does
            wrong = np.where(run * (1.0 + b) <= HORIZON_S, run * (1.0 + b), np.inf)
            early, late = allowance(wrong[:PAIRS, None], run[:PAIRS, None])
            found = judged(wrong, truth, float(early[0]), float(late[0]))
            if found is not None:
                for side in ("early", "late"):
                    corrected.setdefault((b, side), []).append(found[side])
    return {
        "valleys": count,
        "b": list(SWEEP_B),
        "scatter": list(SWEEP_SCATTER),
        "populations": list(SWEEP_NAMES),
        "truth_late_over_early": {n: round(float(np.median(w)), 3) for n, w in width.items() if w},
        "miss": {
            f"{name}|{side}|{scatter}": [
                round(float(np.mean(sums[(b, scatter, name, side)])), 4) for b in SWEEP_B
            ]
            for name in SWEEP_NAMES
            for side in ("early", "late")
            for scatter in SWEEP_SCATTER
        },
        "closed_form": {
            f"{name}|{side}": [round(float(np.mean(closed[(b, name, side)])), 4) for b in SWEEP_B]
            for name in SWEEP_NAMES
            for side in ("early", "late")
        },
        "error_at_60_m_only_with_the_allowance": {
            side: [round(float(np.mean(corrected[(b, side)])), 4) for b in SWEEP_B]
            for side in ("early", "late")
        },
    }


WIDTHS = (0.25, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0)
WIDTH_VALLEYS = 400


def width_part(count: int = WIDTH_VALLEYS) -> Result:
    """What if the spread were narrower or wider? The truth's arrivals of the sweep's valleys,
    stretched in the logarithm about their median, and a solver wrong by `b` everywhere. By the
    closed form only, which the sweep checks at a stretch of 1. Not in the plan: added to answer
    "as a function of the width" beyond the widths that the selections happen to have."""
    law = measured_errors()["sill"]["law"]["constant"]
    miss: dict[tuple[float, float, str], list[float]] = {}
    ratio: dict[float, list[float]] = {w: [] for w in WIDTHS}
    for i in range(count):
        rng = np.random.default_rng([SEED, 2, i])
        valley = valley_of(rng, ("even",) * int(rng.integers(6, 13)), law)
        draws(rng, LIBRARY)
        truth = travel(valley, *draws(rng, TRUTHS), law=law)[:, -1]
        logs = np.log(truth[np.isfinite(truth)])
        for stretch in WIDTHS:
            wide = np.median(logs) + stretch * (logs - np.median(logs))
            low, high = np.quantile(wide, [0.05, 0.95])
            ratio[stretch].append(float(np.exp(high - low)))
            for b in SWEEP_B:
                miss.setdefault((stretch, b, "early"), []).append(
                    float((wide < low + math.log1p(b)).mean())
                )
                miss.setdefault((stretch, b, "late"), []).append(
                    float((wide > high + math.log1p(b)).mean())
                )
    return {
        "valleys": count,
        "b": list(SWEEP_B),
        "stretch": list(WIDTHS),
        "truth_late_over_early": [round(float(np.median(ratio[w])), 2) for w in WIDTHS],
        "miss": {
            f"{w}|{side}": [round(float(np.mean(miss[(w, b, side)])), 4) for b in SWEEP_B]
            for w in WIDTHS
            for side in ("early", "late")
        },
    }


def breaking(b: list[float], miss: list[float], level: float, late_side: bool) -> float | None:
    """The smallest error of one sign at which a miss rate passes `level`, between those tried."""
    order = [i for i, x in enumerate(b) if (x >= 0.0) == late_side or x == 0.0]
    order.sort(key=lambda i: abs(b[i]))
    for before, after in itertools.pairwise(order):
        if miss[before] <= level < miss[after]:
            share = (level - miss[before]) / (miss[after] - miss[before])
            return b[before] + share * (b[after] - b[before])
    return None


# -- world (a): the share that arrive behind a rise ------------------------------------------------

SHARE_SHIFTS = (-0.4, -0.25, -0.17, -0.09, -0.05, -0.02, 0.0, 0.02, 0.047, 0.066, 0.1)
SHARE_VALLEYS = 300


def share_part(count: int = SHARE_VALLEYS) -> Result:
    """Even valleys with one sill in the middle, whose limit the solver has moved by a given share.
    Nothing else is laid on. Judged at the station behind the sill and at the last one."""
    law = measured_errors()["sill"]["law"]["constant"]
    out: Result = {"valleys": count, "shift": list(SHARE_SHIFTS), "exponent": {}}
    for exponent in (EXPONENT, 1.0):
        rows = []
        for shift in SHARE_SHIFTS:
            off, regime, outside, early, late = [], [], 0, [], []
            for i in range(count):
                rng = np.random.default_rng([SEED, 3, i])
                reaches = int(rng.integers(6, 13))
                kinds = tuple("sill" if r == reaches // 2 else "even" for r in range(reaches))
                valley = _with_exponent(rng, kinds, law, exponent)
                volume, mu, xi = draws(rng, LIBRARY)
                true = draws(rng, TRUTHS)
                moved = np.where(np.asarray(kinds) == "sill", shift, 0.0)
                j = reaches // 2
                run = travel(valley, volume, mu, xi, law=law, shift=moved, exponent=exponent)[:, j]
                truth = travel(valley, *true, law=law, exponent=exponent)[:, j]
                a, fresh_a = mu < REGIME_SPLIT_MU, true[1] < REGIME_SPLIT_MU
                share, low, high = share_limits(np.isfinite(run), a)
                real = float(np.isfinite(truth).mean())
                off.append(share - real)
                outside += not low <= real <= high
                regime.append(
                    max(
                        abs(float(np.isfinite(run[w]).mean()) - float(np.isfinite(truth[f]).mean()))
                        for w, f in ((a, fresh_a), (~a, ~fresh_a))
                    )
                )
                found = judged(run, truth, 0.0, 0.0)
                if found is not None:
                    early.append(found["early"])
                    late.append(found["late"])
            rows.append(
                {
                    "shift": shift,
                    "error": _spread_of(off),
                    "wrong_by_more_than_0.04": int((np.abs(off) > 0.04).sum()),
                    "in_a_regime_wrong_by_more_than_0.06": int((np.asarray(regime) > 0.06).sum()),
                    "truth_outside_the_limits": outside,
                    "early": _spread_of(early),
                    "late": _spread_of(late),
                }
            )
        out["exponent"][f"{exponent:.3g}"] = rows
    return out


def _with_exponent(
    rng: np.random.Generator, kinds: tuple[str, ...], law: float, exponent: float
) -> Valley:
    """As `valley_of`, with the depth going with another power of the volume."""
    reaches = len(kinds)
    made = Valley(
        rng.uniform(2000.0, 4000.0, reaches),
        rng.uniform(0.02, 0.12, reaches),
        kinds,
        np.full(reaches, np.nan),
    )
    pilot = draws(rng, 4000)
    share = rng.uniform(0.2, 0.8)
    r = kinds.index("sill")
    head = travel(made, *pilot, law=law, probe=r, exponent=exponent)
    there = head[np.isfinite(head)]
    made.height[r] = float(np.quantile(there, 1.0 - share)) if there.size else 1.0
    return made


# -- world (a): a forecast conditioned on an upper place, and two branches -------------------------

CONDITIONED = ("all even", "all sides along", "a quarter sides along", "all drops", "mixed")
WINDOW = 0.05
CONDITIONED_VALLEYS = 300
CONDITIONED_TRUTHS = 200


def conditioned_part(count: int = CONDITIONED_VALLEYS) -> Result:
    """Section 2.3 of the pre-registration: the simulations whose arrival at the first place,
    widened by the allowance, overlaps what was seen there; their bounds at the last place."""
    errors = measured_errors()
    law = errors["sill"]["law"]["constant"]
    out: Result = {"valleys": count, "truths_a_valley": CONDITIONED_TRUTHS, "window": WINDOW}
    for family in CONDITIONED:
        number = FAMILIES.index(family)
        tally = {
            f: {"early": [], "late": [], "none": 0, "few": 0, "width": [], "chosen": []}
            for f in FORECASTS
        }
        for i in range(count):
            rng = np.random.default_rng([SEED, 4, number, i])
            kinds = _kinds(rng, family, int(rng.integers(6, 13)))
            valley = valley_of(rng, kinds, law)
            volume, mu, xi = draws(rng, LIBRARY)
            laid = laid_on(rng, errors, kinds, LIBRARY, READINGS[0])
            runs = {
                cells: travel(
                    valley,
                    volume,
                    mu,
                    xi,
                    law=law,
                    factor=on.factor,
                    never=on.never,
                    shift=on.shift,
                )
                for cells, on in laid.items()
            }
            early, late = allowance(runs[60][:PAIRS], runs[30][:PAIRS])
            truth = travel(valley, *draws(rng, 4 * CONDITIONED_TRUTHS), law=law)
            both = np.flatnonzero(np.isfinite(truth[:, 0]) & np.isfinite(truth[:, -1]))
            for forecast in FORECASTS:
                run = runs[30 if forecast.startswith("30") else 60]
                allowed = "with the" in forecast
                e0, l0 = (float(early[0]), float(late[0])) if allowed else (0.0, 0.0)
                e1, l1 = (float(early[-1]), float(late[-1])) if allowed else (0.0, 0.0)
                hit: dict[str, list[bool]] = {"early": [], "late": []}
                for k in both[:CONDITIONED_TRUTHS]:
                    seen = (truth[k, 0] * (1.0 - WINDOW), truth[k, 0] * (1.0 + WINDOW))
                    chosen = (run[:, 0] * math.exp(l0) >= seen[0]) & (
                        run[:, 0] * math.exp(-e0) <= seen[1]
                    )
                    if not chosen.any():
                        tally[forecast]["none"] += 1
                        continue
                    found = bounds(run[chosen, -1], e1, l1)
                    if found is None:
                        tally[forecast]["few"] += 1
                        continue
                    hit["early"].append(bool(truth[k, -1] < found[0]))
                    hit["late"].append(bool(truth[k, -1] > found[2]))
                    tally[forecast]["width"].append(found[2] / found[0])
                    tally[forecast]["chosen"].append(int(chosen.sum()))
                for side in ("early", "late"):
                    if len(hit[side]) >= 20:
                        tally[forecast][side].append(float(np.mean(hit[side])))
        out[family] = {
            forecast: {
                "early": _spread_of(t["early"]),
                "late": _spread_of(t["late"]),
                "valleys_with_one_side_above_0.3": sum(
                    max(a, b) > 0.3 for a, b in zip(t["early"], t["late"], strict=True)
                ),
                "valleys_judged": len(t["early"]),
                "no_simulation_fits": t["none"],
                "too_few_for_a_bound": t["few"],
                "late_over_early_bound": _spread_of(t["width"]),
                "simulations_chosen": _spread_of(t["chosen"]),
            }
            for forecast, t in tally.items()
        }
    return out


CONDITIONED_B = (-0.2, -0.1, -0.05, -0.03, -0.02, -0.01, 0.0, 0.01, 0.02, 0.03, 0.05, 0.1, 0.2)
CONDITIONED_SWEEP_VALLEYS = 200


def conditioned_sweep_part(count: int = CONDITIONED_SWEEP_VALLEYS) -> Result:
    """Even valleys. The solver is right as far as the first place and wrong by `b` on the way from
    there to the last: what that does to a forecast that is conditioned on the first place. Not in
    the plan; added to put a number on "an error that depends on the ground"."""
    law = measured_errors()["sill"]["law"]["constant"]
    hits = {b: {"early": 0, "late": 0, "judged": 0, "none": 0, "few": 0} for b in CONDITIONED_B}
    width = []
    for i in range(count):
        rng = np.random.default_rng([SEED, 6, i])
        valley = valley_of(rng, ("even",) * int(rng.integers(6, 13)), law)
        run = travel(valley, *draws(rng, LIBRARY), law=law)
        truth = travel(valley, *draws(rng, 4 * CONDITIONED_TRUTHS), law=law)
        both = np.flatnonzero(np.isfinite(truth[:, 0]) & np.isfinite(truth[:, -1]))
        for b in CONDITIONED_B:
            with np.errstate(invalid="ignore"):
                below = run[:, 0] + (run[:, -1] - run[:, 0]) * (1.0 + b)
            below = np.where(below <= HORIZON_S, below, np.inf)
            tally = hits[b]
            for k in both[:CONDITIONED_TRUTHS]:
                chosen = (run[:, 0] >= truth[k, 0] * (1.0 - WINDOW)) & (
                    run[:, 0] <= truth[k, 0] * (1.0 + WINDOW)
                )
                if not chosen.any():
                    tally["none"] += 1
                    continue
                found = bounds(below[chosen])
                if found is None:
                    tally["few"] += 1
                    continue
                tally["judged"] += 1
                tally["early"] += bool(truth[k, -1] < found[0])
                tally["late"] += bool(truth[k, -1] > found[2])
                if b == 0.0:
                    width.append(found[2] / found[0])
    return {
        "valleys": count,
        "b": list(CONDITIONED_B),
        "early": [round(hits[b]["early"] / hits[b]["judged"], 4) for b in CONDITIONED_B],
        "late": [round(hits[b]["late"] / hits[b]["judged"], 4) for b in CONDITIONED_B],
        "judged": [hits[b]["judged"] for b in CONDITIONED_B],
        "no_simulation_fits": hits[0.0]["none"],
        "too_few_for_a_bound": hits[0.0]["few"],
        "late_over_early_bound": _spread_of(width),
    }


BRANCH_VALLEYS = 1500
GAPS = ((0.10, 0.20), (0.20, 0.50), (0.50, math.inf))
BRANCH_KINDS = {
    "drawn": None,
    "sides along against drops": ("sides along", "drops"),
    "sides along against even": ("sides along", "even"),
}


def branches_part(count: int = BRANCH_VALLEYS) -> Result:
    """A trunk of three reaches and two branches of three to five. How often the forecast's medians
    put the ends of the branches in the wrong order, by how far apart the true medians are."""
    errors = measured_errors()
    law = errors["sill"]["law"]["constant"]
    plain = KINDS[: len(KINDS) - len(RISES)]
    out: Result = {"pairs_drawn": count}
    for n, (name, fixed) in enumerate(BRANCH_KINDS.items()):
        wrong = {f: [[0, 0] for _ in GAPS] for f in FORECASTS}
        for i in range(count):
            rng = np.random.default_rng([SEED, 5, n, i])
            sizes = (3, int(rng.integers(3, 6)), int(rng.integers(3, 6)))
            if fixed is None:
                kinds = tuple(plain[int(k)] for k in rng.integers(0, len(plain), sum(sizes)))
            else:
                kinds = ("even",) * 3 + (fixed[0],) * sizes[1] + (fixed[1],) * sizes[2]
            both = valley_of(rng, kinds, law)
            volume, mu, xi = draws(rng, LIBRARY)
            true = draws(rng, TRUTHS)
            laid = laid_on(rng, errors, kinds, LIBRARY, READINGS[0])
            cut = (slice(0, 3 + sizes[1]), [0, 1, 2, *range(3 + sizes[1], sum(sizes))])
            medians: dict[str, list[float]] = {f: [] for f in (*FORECASTS, "truth")}
            for part in cut:
                valley = Valley(
                    both.length[part],
                    both.fall[part],
                    tuple(np.asarray(kinds)[part]),
                    both.height[part],
                )
                truth = travel(valley, *true, law=law)[:, -1]
                medians["truth"].append(
                    float(np.median(truth[np.isfinite(truth)]))
                    if np.isfinite(truth).sum() >= 40
                    else math.nan
                )
                for forecast in FORECASTS:
                    on = laid[30 if forecast.startswith("30") else 60]
                    run = travel(
                        valley,
                        volume,
                        mu,
                        xi,
                        law=law,
                        factor=on.factor[:, part],
                        never=on.never[:, part],
                    )[:, -1]
                    found = bounds(run)
                    medians[forecast].append(math.nan if found is None else found[1])
            gap = abs(math.log(medians["truth"][0] / medians["truth"][1]))
            for forecast in FORECASTS:
                if not np.isfinite([gap, *medians[forecast]]).all():
                    continue
                for g, (low, high) in enumerate(GAPS):
                    if math.log1p(low) <= gap < math.log1p(high):
                        wrong[forecast][g][1] += 1
                        wrong[forecast][g][0] += (medians[forecast][0] < medians[forecast][1]) != (
                            medians["truth"][0] < medians["truth"][1]
                        )
        out[name] = wrong
    out["gaps"] = [[low, None if math.isinf(high) else high] for low, high in GAPS]
    return out


# -- world (a): one small part that the test makes again -------------------------------------------

CHECK_VALLEYS = 12


def check_part() -> Result:
    return {
        "all even": family_part("all even", CHECK_VALLEYS)[READINGS[0]],
        "all sides along": family_part("all sides along", CHECK_VALLEYS)[READINGS[0]],
    }


PARTS: dict[str, Callable[[], Result]] = {
    "sweep": sweep_part,
    "width": width_part,
    "share": share_part,
    "conditioned": conditioned_part,
    "branches": branches_part,
    "conditioned sweep": conditioned_sweep_part,
    "check": check_part,
    **{f"family {name}": (lambda name=name: family_part(name)) for name in FAMILIES},
}


# -- world (b): two strips, run by the solver and by the independent scheme ------------------------

STRIPS = {"B": ("B DSPE, 120 m", 150.0), "C": ("C DSPE, 30 m", 45.0)}
"""The bed of `scripts/runout_cell_size.py` whose ground is used, and the depth of the release at
the geometric mean of the volume range (section 5 of the plan)."""
STRIP_DRAWS = 96
SCHEMES = (("reference", 3.75), ("solver", 60.0), ("solver", 30.0))


def strip_draws() -> dict[str, tuple[F64, F64, F64]]:
    """The draws of world (b): strip B first, then C, from one generator, as the plan says."""
    rng = np.random.default_rng(SEED)
    return {name: draws(rng, STRIP_DRAWS) for name in STRIPS}


def run_strip_draw(
    name: str,
    index: int,
    drawn: tuple[F64, F64, F64] | None = None,
    schemes: tuple[tuple[str, float], ...] | None = None,
) -> Result:
    """One draw on one strip, by the three schemes. The imports are the solver's own tools."""
    import runout_cell_size as cell_size
    import runout_sill_core as core

    bed, depth = STRIPS[name]
    ground, length, stations = cell_size.valley(bed)
    volume, mu, xi = (float(x[index]) for x in (drawn or strip_draws()[name]))
    strip = core.Strip(
        ground=ground,
        length=length,
        release=cell_size.RELEASE_M,
        depth=depth * (volume / VG) ** EXPONENT,
        speed=0.0,
        mu=mu,
        xi=xi,
        stations=tuple(stations),
    )
    out: Result = {
        "strip": name,
        "index": index,
        "volume_m3": volume,
        "mu": mu,
        "xi": xi,
        "depth_m": strip.depth,
    }
    for scheme, dx in schemes or SCHEMES:
        began = time.process_time()
        found = core.run_strip(strip, scheme, dx)
        out[f"{scheme} {dx:g}"] = {
            "arrival_s": found["arrival_s"],
            "cpu_s": round(time.process_time() - began, 1),
        }
    return out


def strip_function(name: str, volume: F64, mu: F64, xi: F64) -> F64:
    """World (a)'s stated function on the ground of a strip: four even reaches with its fall. The
    depth is the strip's release depth, so only the shape of the spread can be compared."""
    import runout_cell_size as cell_size

    bed, depth = STRIPS[name]
    of = cell_size.STRETCHES[name]
    valley = Valley(
        np.full(4, of["length"]), np.full(4, of["fall"]), ("even",) * 4, np.full(4, np.nan)
    )
    scaled = VG * (depth / H0_M) ** (1.0 / EXPONENT) * (volume / VG)
    del bed
    return travel(valley, scaled, mu, xi, law=0.0)


def strips_summary(rows: list[Result]) -> Result:
    """The four uses of world (b) that the plan names."""
    out: Result = {}
    for name in STRIPS:
        mine = sorted((r for r in rows if r["strip"] == name), key=lambda r: r["index"])
        if not mine:
            continue

        def times(key: str, rows_of: list[Result] = mine) -> F64:
            return np.asarray(
                [[math.inf if t is None else t for t in r[key]["arrival_s"]] for r in rows_of]
            )

        truth, coarse, fine = times("reference 3.75"), times("solver 60"), times("solver 30")
        volume, mu, xi = (np.asarray([r[k] for r in mine]) for k in ("volume_m3", "mu", "xi"))
        function = strip_function(name, volume, mu, xi)
        stations: list[Result] = []
        for j in range(truth.shape[1]):
            here: Result = {"truth_arrives": int(np.isfinite(truth[:, j]).sum())}
            for label, run in (("60", coarse), ("30", fine)):
                both = np.isfinite(truth[:, j]) & np.isfinite(run[:, j])
                error = np.log(run[both, j] / truth[both, j])
                here[label] = {
                    "arrives": int(np.isfinite(run[:, j]).sum()),
                    "never_where_the_truth_does": int(
                        (np.isfinite(truth[:, j]) & ~np.isfinite(run[:, j])).sum()
                    ),
                    "only_the_solver": int(
                        (~np.isfinite(truth[:, j]) & np.isfinite(run[:, j])).sum()
                    ),
                    "error": None
                    if error.size < 5
                    else {
                        "median": round(float(np.expm1(np.median(error))), 4),
                        "p05_p95": [
                            round(float(np.expm1(x)), 4) for x in np.quantile(error, [0.05, 0.95])
                        ],
                        "mean_of_the_logarithm": round(float(np.mean(error)), 4),
                        "scatter_between_draws": round(float(np.std(error)), 4),
                    },
                    "left_one_out": _left_one_out(run[:, j], truth[:, j]),
                }
            pair = np.isfinite(coarse[:PAIRS, j]) & np.isfinite(fine[:PAIRS, j])
            here["allowance"] = _spread(np.log(coarse[:PAIRS, j][pair] / fine[:PAIRS, j][pair]))
            arrives = truth[np.isfinite(truth[:, j]), j]
            stated = function[np.isfinite(function[:, j]), j]
            here["truth_late_over_early"] = (
                None
                if arrives.size < 20
                else round(float(np.quantile(arrives, 0.95) / np.quantile(arrives, 0.05)), 3)
            )
            here["function_late_over_early"] = (
                None
                if stated.size < 20
                else round(float(np.quantile(stated, 0.95) / np.quantile(stated, 0.05)), 3)
            )
            here["function_arrives"] = int(stated.size)
            stations.append(here)
        out[name] = {
            "draws": len(mine),
            "stations": stations,
            "cpu_s": round(sum(r[f"{s} {dx:g}"]["cpu_s"] for r in mine for s, dx in SCHEMES), 0),
        }
    return out


def _left_one_out(run: F64, truth: F64) -> Result:
    """Bounds from the solver's runs of all draws but one; the truth of the one left out."""
    early = late = counted = 0
    for k in np.flatnonzero(np.isfinite(truth)):
        found = bounds(np.delete(run, k))
        if found is None:
            continue
        counted += 1
        early += truth[k] < found[0]
        late += truth[k] > found[2]
    return {
        "counted": counted,
        "before_the_early_bound": int(early),
        "after_the_late_bound": int(late),
    }


# -- world (b), added: a library of the registered size on the same strips -------------------------

FULL: dict[str, tuple[int, int, tuple[tuple[str, float], ...]]] = {
    "library": (LIBRARY, 7, (("solver", 60.0), ("solver", 30.0))),
}
"""Not in the plan: added because a run of the solver on a strip costs a second or two. 640 draws
of their own, run by the solver at 60 and 30 m, give the bounds of the registered rule; the truths
are the reference runs of the plan's 96 draws, which are other draws."""
FULL_JUDGED = ("whole", "A", "B", "class 1", "class 4")


def full_draws(name: str, which: str) -> tuple[F64, F64, F64]:
    count, number, _ = FULL[which]
    return draws(np.random.default_rng([SEED, number, sorted(STRIPS).index(name)]), count)


def run_full_draw(name: str, which: str, index: int) -> Result:
    found = run_strip_draw(name, index, full_draws(name, which), FULL[which][2])
    out: Result = {"strip": name, "set": which, "index": index}
    cost = 0.0
    for scheme, dx in FULL[which][2]:
        key = f"{scheme} {dx:g}"
        out[key] = [None if t is None else round(t, 2) for t in found[key]["arrival_s"]]
        cost += found[key]["cpu_s"]
    out["cpu_s"] = round(cost, 1)
    return out


def full_summary(rows: list[Result], planned: list[Result]) -> Result:
    """The registered rule on real runs: bounds from the library, misses counted over the truths,
    which are the reference runs of the plan's draws."""
    out: Result = {}
    for name in STRIPS:
        sets: dict[str, list[Result]] = {
            which: sorted(
                (r for r in rows if r["strip"] == name and r["set"] == which),
                key=lambda r: r["index"],
            )
            for which in FULL
        }
        mine = sorted((r for r in planned if r["strip"] == name), key=lambda r: r["index"])
        if [r["index"] for r in sets["library"]] != list(range(LIBRARY)) or not mine:
            continue

        def times(which: str, key: str, of: dict[str, list[Result]] = sets) -> F64:
            return np.asarray([[math.inf if t is None else t for t in r[key]] for r in of[which]])

        runs = {60: times("library", "solver 60"), 30: times("library", "solver 30")}
        truth = np.asarray(
            [[math.inf if t is None else t for t in r["reference 3.75"]["arrival_s"]] for r in mine]
        )
        volume, mu, _ = full_draws(name, "library")
        true = tuple(np.asarray([r[k] for r in mine]) for k in ("volume_m3", "mu"))
        library, fresh = populations(volume, mu), populations(true[0], true[1])
        early, late = allowance(runs[60][:PAIRS], runs[30][:PAIRS])
        stations = []
        for j in range(truth.shape[1]):
            here: Result = {
                "allowance": [round(float(early[j]), 4), round(float(late[j]), 4)],
                "truth_arrives": int(np.isfinite(truth[:, j]).sum()),
            }
            arrives = truth[np.isfinite(truth[:, j]), j]
            here["truth_late_over_early"] = (
                None
                if arrives.size < 40
                else round(float(np.quantile(arrives, 0.95) / np.quantile(arrives, 0.05)), 3)
            )
            for forecast in FORECASTS:
                run = runs[30 if forecast.startswith("30") else 60][:, j]
                widen = (float(early[j]), float(late[j])) if "with the" in forecast else (0.0, 0.0)
                entry: Result = {}
                for group in FULL_JUDGED:
                    found = bounds(run[library[group]], *widen)
                    real = truth[fresh[group], j]
                    real = real[np.isfinite(real)]
                    entry[group] = (
                        None
                        if found is None or real.size < MIN_ARRIVED_FOR_TAIL
                        else {
                            "truths": int(real.size),
                            "before_the_early_bound": int((real < found[0]).sum()),
                            "after_the_late_bound": int((real > found[2]).sum()),
                        }
                    )
                share, low, high = share_limits(np.isfinite(run), library["A"])
                entry["share"] = [
                    round(share, 4),
                    round(float(np.isfinite(truth[:, j]).mean()), 4),
                    round(low, 4),
                    round(high, 4),
                ]
                here[forecast] = entry
            stations.append(here)
        out[name] = {
            "stations": stations,
            "truths": len(mine),
            "cpu_s": round(sum(r["cpu_s"] for which in FULL for r in sets[which]), 0),
        }
    return out


# -- the record ------------------------------------------------------------------------------------


def make_record(work: Path) -> Result:
    parts = {}
    for name in PARTS:
        path = work / f"{name.replace(' ', '_').replace(',', '')}.json"
        if not path.exists():
            raise SystemExit(f"{path} is missing: run the part '{name}' first")
        parts[name] = json.loads(path.read_text(encoding="utf-8"))
    rows = [
        json.loads(line)
        for path in sorted(work.glob("strip_*.jsonl"))
        for line in path.read_text(encoding="utf-8").splitlines()
    ]
    full = [
        json.loads(line)
        for path in sorted(work.glob("full_*.jsonl"))
        for line in path.read_text(encoding="utf-8").splitlines()
    ]
    return {
        "provenance": "simulated",
        "generated_by": "scripts/runout_forecast_worth.py",
        "plan": "reports/runout/FORECAST_WORTH_PLAN.md",
        "solver": f"{SOLVER_NAME} v{SOLVER_VERSION}",
        "what_it_is": "what the measured errors of the solver do to the promise of the registered "
        "forecast, on made-up valleys. Both worlds take the solver's equations as the truth, so "
        "nothing here validates a forecast. No Langtang arrival or reach was read or computed.",
        "seed": SEED,
        "registered": {
            "library": LIBRARY,
            "pairs": PAIRS,
            "runs": sum(b.size for b in BLOCKS if not b.only_after_failure),
            "horizon_s": HORIZON_S,
            "volume_m3": [VOLUME.low, VOLUME.high],
            "mu": [MU.low, MU.high],
            "xi_m_s2": [XI.low, XI.high],
            "class_edges_m3": list(EDGES),
        },
        "world_a": {
            "depth_at_the_mean_volume_m": H0_M,
            "exponent": EXPONENT,
            "truths_a_valley": TRUTHS,
            "kept": list(KEPT),
            "broken_above": BROKEN,
            "errors": measured_errors(),
            **parts,
        },
        "world_b": {
            "strips": {
                k: {"bed": v[0], "depth_at_the_mean_volume_m": v[1]} for k, v in STRIPS.items()
            },
            "schemes": [f"{s} {dx:g}" for s, dx in SCHEMES],
            "rows": rows,
            "summary": strips_summary(rows),
            "full": {
                "sets": {
                    k: {"draws": v[0], "schemes": [f"{s} {dx:g}" for s, dx in v[2]]}
                    for k, v in FULL.items()
                },
                "rows": full,
                "summary": full_summary(full, rows),
            },
        },
    }


# -- the tables of the page ------------------------------------------------------------------------


def pc(value: float | None, digits: int = 0) -> str:
    return "none" if value is None else f"{100.0 * value:.{digits}f} %"


def table(head: list[str], rows: list[list[str]]) -> str:
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    lines += ["| " + " | ".join(row) + " |" for row in rows]
    return "\n".join(lines)


def t_errors(record: Result) -> str:
    errors = record["world_a"]["errors"]
    rows = []
    for kind in (
        "sides along",
        "sides across",
        "sides at 45",
        "drops",
        "pools",
        "pools, high friction",
        "sill",
        "pass",
    ):
        for cells in CELLS:
            entry = errors[kind][str(cells)]
            if "between" in entry:
                low, high = entry["between"]
                what, never = f"{pc(low)} to {pc(high)}, evenly", "0"
            else:
                values = [v for v in entry["values"] if v is not None]
                what = (
                    f"{pc(min(values))} to {pc(max(values))}, {len(values)} runs"
                    if values
                    else "none"
                )
                never = f"{len(entry['values']) - len(values)} of {len(entry['values'])}"
            limit = entry.get("limit")
            moved = "" if limit is None else f"{pc(min(limit), 1)} to {pc(max(limit), 1)}"
            rows.append([kind, f"{cells} m", what, never, moved])
    return table(
        [
            "Kind of ground",
            "Cells",
            "Error of the time on a reach",
            "Never arrives",
            "Limit of the rise moved by",
        ],
        rows,
    )


def t_sweep(record: Result, side: str) -> str:
    sweep = record["world_a"]["sweep"]
    shown = ("whole", "A", "B", "class 1", "class 4", "class 4, A", "class 1, B")
    rows = []
    for name in shown:
        miss = sweep["miss"][f"{name}|{side}|0.0"]
        rows.append(
            [name, f"{sweep['truth_late_over_early'][name]:.1f}", *(pc(m, 1) for m in miss)]
        )
    return table(
        [
            "Selection",
            "Late over early bound of the truth",
            *(f"{100 * b:+.0f} %" for b in sweep["b"]),
        ],
        rows,
    )


def t_width(record: Result) -> str:
    found = record["world_a"]["width"]
    at = [found["b"].index(b) for b in (0.05, 0.1, 0.2, 0.5)]
    rows = []
    for w, ratio in zip(found["stretch"], found["truth_late_over_early"], strict=True):
        early, late = found["miss"][f"{w}|early"], found["miss"][f"{w}|late"]
        rows.append(
            [
                f"{ratio:.1f}",
                *(pc(early[i], 1) for i in at),
                pc(breaking(found["b"], early, KEPT[1], True), 1),
                pc(breaking(found["b"], early, BROKEN, True), 1),
                pc(breaking(found["b"], late, BROKEN, False), 1),
            ]
        )
    return table(
        [
            "Late over early bound of the truth",
            "Early bound missed at 5 % late",
            "10 % late",
            "20 % late",
            "50 % late",
            "Early bound strained from a lateness of",
            "broken from",
            "Late bound broken from an earliness of",
        ],
        rows,
    )


def t_breaks(record: Result) -> str:
    sweep = record["world_a"]["sweep"]
    rows = []
    for name in sweep["populations"]:
        early = sweep["miss"][f"{name}|early|0.0"]
        late = sweep["miss"][f"{name}|late|0.0"]
        rows.append(
            [
                name,
                f"{sweep['truth_late_over_early'][name]:.1f}",
                pc(breaking(sweep["b"], early, KEPT[1], True), 1),
                pc(breaking(sweep["b"], early, BROKEN, True), 1),
                pc(breaking(sweep["b"], late, KEPT[1], False), 1),
                pc(breaking(sweep["b"], late, BROKEN, False), 1),
            ]
        )
    return table(
        [
            "Selection",
            "Late over early bound of the truth",
            "Early bound strained from a lateness of",
            "broken from",
            "Late bound strained from an earliness of",
            "broken from",
        ],
        rows,
    )


def t_scatter(record: Result) -> str:
    sweep = record["world_a"]["sweep"]
    at = [sweep["b"].index(b) for b in (0.0, 0.1, 0.2)]
    rows = []
    for scatter in sweep["scatter"]:
        cells = []
        for i in at:
            cells += [
                pc(sweep["miss"][f"whole|{side}|{scatter}"][i], 1) for side in ("early", "late")
            ]
        rows.append([pc(scatter), *cells])
    return table(
        [
            "Scatter between simulations",
            "No common error: early",
            "late",
            "10 % late: early",
            "late",
            "20 % late: early",
            "late",
        ],
        rows,
    )


def t_closed(record: Result) -> str:
    sweep = record["world_a"]["sweep"]
    rows = []
    for name in ("whole", "class 4, A"):
        for side in ("early", "late"):
            counted, closed = (
                sweep["miss"][f"{name}|{side}|0.0"],
                sweep["closed_form"][f"{name}|{side}"],
            )
            worst = max(abs(a - b) for a, b in zip(counted, closed, strict=True))
            rows.append([name, side, pc(worst, 1)])
    return table(["Selection", "Bound", "Largest difference, counted against closed form"], rows)


def t_only_60(record: Result) -> str:
    sweep = record["world_a"]["sweep"]
    found = sweep["error_at_60_m_only_with_the_allowance"]
    return table(
        ["Bound", *(f"{100 * b:+.0f} %" for b in sweep["b"])],
        [[side, *(pc(m, 1) for m in found[side])] for side in ("early", "late")],
    )


def _cells(entry: Result, side: str, valleys: int) -> list[str]:
    found = entry[side]
    if found["spread"] is None:
        return ["none", "none", "none", "none", f"{entry['no_bound']}"]
    judged_here = valleys - entry["no_bound"]
    return [
        pc(found["spread"][1], 1),
        f"{pc(found['spread'][0], 1)} to {pc(found['spread'][2], 1)}",
        pc(found["broken"] / judged_here),
        pc(found["too wide"] / judged_here),
        f"{entry['no_bound']}",
    ]


def t_families(
    record: Result, place: str, side: str, reading: str = READINGS[0], name: str = "whole"
) -> str:
    rows = []
    for family in FAMILIES:
        found = record["world_a"][f"family {family}"][reading]
        for forecast in FORECASTS:
            entry = found[place][forecast][name]
            rows.append([family, forecast, *_cells(entry, side, found["valleys"])])
    return table(
        [
            "Valleys",
            "Forecast",
            "Missed, median over valleys",
            "5th to 95th valley",
            "Valleys where it is broken",
            "too wide",
            "Valleys without a bound",
        ],
        rows,
    )


def t_readings(record: Result) -> str:
    rows = []
    for family in ("all sides along", "a quarter sides along", "all drops", "mixed"):
        for reading in READINGS:
            found = record["world_a"][f"family {family}"][reading]
            cells = []
            for forecast in (FORECASTS[0], FORECASTS[2]):
                entry = found["last"][forecast]["whole"]
                for side in ("early", "late"):
                    cells.append(
                        "none" if entry[side]["spread"] is None else pc(entry[side]["spread"][1], 1)
                    )
            rows.append([family, reading, *cells])
    return table(
        [
            "Valleys",
            "How the error enters",
            "60 m with the allowance: early",
            "late",
            "30 m without: early",
            "late",
        ],
        rows,
    )


def t_classes(record: Result) -> str:
    rows = []
    for family in ("all even", "all sides along", "a quarter sides along", "all drops", "mixed"):
        found = record["world_a"][f"family {family}"][READINGS[0]]["last"][FORECASTS[2]]
        cells = []
        for name in (
            "whole",
            "class 1",
            "class 4",
            "class 4, A",
            "class 1, B",
            "class 4 by the whole range",
            "class 1 by the whole range",
        ):
            spread = found[name]["early" if "class 1 by" not in name else "late"]["spread"]
            cells.append("none" if spread is None else pc(spread[1], 1))
        rows.append([family, *cells])
    return table(
        [
            "Valleys, 30 m without an allowance",
            "Whole range: early",
            "Class 1: early",
            "Class 4: early",
            "Class 4 in A: early",
            "Class 1 in B: early",
            "Truths of class 4 before the whole-range early bound",
            "Truths of class 1 after the whole-range late bound",
        ],
        rows,
    )


def t_share(record: Result) -> str:
    rows = []
    for family in FAMILIES:
        found = record["world_a"][f"family {family}"][READINGS[0]]
        for forecast in (FORECASTS[1], FORECASTS[2]):
            share = found["last"][forecast]["share"]
            n = found["valleys"]
            rows.append(
                [
                    family,
                    forecast.split(" without")[0],
                    f"{share['true_share'][1]:.2f}",
                    f"{share['error'][1]:+.3f}",
                    f"{share['error'][0]:+.3f} to {share['error'][2]:+.3f}",
                    pc(share["wrong_by_more_than_0.04"] / n),
                    pc(share["in_a_regime_wrong_by_more_than_0.06"] / n),
                    pc(share["truth_outside_the_limits"] / n),
                ]
            )
    return table(
        [
            "Valleys",
            "Cells",
            "True share, median",
            "Forecast less truth, median",
            "5th to 95th valley",
            "Wrong by more than 0.04",
            "In a regime by more than 0.06",
            "Truth outside the published limits",
        ],
        rows,
    )


def t_rise(record: Result) -> str:
    found = record["world_a"]["share"]
    rows = []
    for exponent, lines in found["exponent"].items():
        for line in lines:
            n = found["valleys"]
            rows.append(
                [
                    f"{100 * line['shift']:+.1f} %",
                    exponent,
                    f"{line['error'][1]:+.3f}",
                    f"{line['error'][0]:+.3f} to {line['error'][2]:+.3f}",
                    pc(line["wrong_by_more_than_0.04"] / n),
                    pc(line["truth_outside_the_limits"] / n),
                    pc(line["early"][1], 1),
                    pc(line["late"][1], 1),
                ]
            )
    return table(
        [
            "Limit moved by",
            "Depth goes with the volume to the power",
            "Share: forecast less truth, median",
            "5th to 95th valley",
            "Wrong by more than 0.04",
            "Truth outside the limits",
            "Early bound missed behind it",
            "Late bound missed",
        ],
        rows,
    )


def t_conditioned(record: Result) -> str:
    found = record["world_a"]["conditioned"]
    rows = []
    for family in CONDITIONED:
        for forecast in FORECASTS:
            entry = found[family][forecast]
            if entry["early"] is None:
                rows.append(
                    [
                        family,
                        forecast,
                        "none",
                        "none",
                        "none",
                        "none",
                        "none",
                        f"{entry['no_simulation_fits']}",
                        f"{entry['too_few_for_a_bound']}",
                    ]
                )
                continue
            rows.append(
                [
                    family,
                    forecast,
                    pc(entry["early"][1], 1),
                    pc(entry["late"][1], 1),
                    f"{pc(entry['early'][2])} early, {pc(entry['late'][2])} late",
                    f"{entry['valleys_with_one_side_above_0.3']} of {entry['valleys_judged']}",
                    f"{entry['late_over_early_bound'][1]:.2f}",
                    f"{entry['no_simulation_fits']}",
                    f"{entry['too_few_for_a_bound']}",
                ]
            )
    return table(
        [
            "Valleys",
            "Forecast",
            "Early bound missed, median over valleys",
            "Late bound missed",
            "95th valley",
            "Valleys with one side above 30 %, of those judged",
            "Late over early bound, median",
            "Truths that no simulation fits",
            "Truths with too few for a bound",
        ],
        rows,
    )


def t_conditioned_sweep(record: Result) -> str:
    found = record["world_a"]["conditioned sweep"]
    return table(
        ["Bound", *(f"{100 * b:+.0f} %" for b in found["b"])],
        [[side, *(pc(m, 1) for m in found[side])] for side in ("early", "late")],
    )


def t_branches(record: Result) -> str:
    found = record["world_a"]["branches"]
    rows = []
    for name in BRANCH_KINDS:
        for forecast in (FORECASTS[1], FORECASTS[2]):
            cells = [
                f"{wrong} of {pairs}" + (f" ({pc(wrong / pairs)})" if pairs else "")
                for wrong, pairs in found[name][forecast]
            ]
            rows.append([name, forecast.split(" without")[0], *cells])
    return table(
        ["Branches", "Cells", "True medians 10 to 20 % apart", "20 to 50 %", "more than 50 %"], rows
    )


def t_widening(record: Result) -> str:
    rows = []
    for family in FAMILIES:
        found = record["world_a"][f"family {family}"][READINGS[0]]
        for cells in CELLS:
            need = found["last"][f"early_needed_{cells}"]
            if need["spread"] is None:
                rows.append([family, f"{cells} m", "none", "none", "none", f"{need['no_bound']}"])
                continue
            median, high = need["spread"][1], need["spread"][2]
            factor = math.exp(max(high, 0.0))
            rows.append(
                [
                    family,
                    f"{cells} m",
                    pc(math.expm1(median), 1),
                    f"{factor:.2f}",
                    pc(1.0 - 1.0 / factor),
                    f"{need['no_bound']}",
                ]
            )
    return table(
        [
            "Valleys",
            "Cells",
            "Raw early bound over the truth's 5 % point, median",
            "Factor that brings it back in 95 % of valleys",
            "Share of the early time given away",
            "Valleys without a bound",
        ],
        rows,
    )


def t_strips(record: Result) -> str:
    rows = []
    for name, found in record["world_b"]["summary"].items():
        for j, here in enumerate(found["stations"]):
            for cells in ("60", "30"):
                run = here[cells]
                error = run["error"]
                out = run["left_one_out"]
                rows.append(
                    [
                        name,
                        f"{j + 1}",
                        f"{cells} m",
                        f"{here['truth_arrives']} of {found['draws']}",
                        f"{run['arrives']}",
                        f"{run['never_where_the_truth_does']}",
                        f"{run['only_the_solver']}",
                        "none" if error is None else pc(error["median"], 1),
                        "none"
                        if error is None
                        else f"{pc(error['p05_p95'][0], 1)} to {pc(error['p05_p95'][1], 1)}",
                        "none"
                        if error is None
                        else pc(math.expm1(error["mean_of_the_logarithm"]), 1),
                        "none" if error is None else f"{error['scatter_between_draws']:.3f}",
                        f"{out['before_the_early_bound']} and {out['after_the_late_bound']} of "
                        f"{out['counted']}",
                    ]
                )
    return table(
        [
            "Strip",
            "Station",
            "Cells",
            "Truth arrives",
            "Solver arrives",
            "Never where the truth does",
            "Only the solver",
            "Error, median",
            "5th to 95th draw",
            "Error, mean in the logarithm",
            "Scatter between draws, in the logarithm",
            "Left out one by one: before the early bound and after the late",
        ],
        rows,
    )


def t_strip_spread(record: Result) -> str:
    rows = []
    for name, found in record["world_b"]["summary"].items():
        for j, here in enumerate(found["stations"]):
            real, stated = here["truth_late_over_early"], here["function_late_over_early"]
            rows.append(
                [
                    name,
                    f"{j + 1}",
                    f"{here['truth_arrives']}",
                    f"{here['function_arrives']}",
                    "none" if real is None else f"{real:.2f}",
                    "none" if stated is None else f"{stated:.2f}",
                    f"{here['allowance']['up']:.3f}",
                    f"{here['allowance']['down']:.3f}",
                ]
            )
    return table(
        [
            "Strip",
            "Station",
            "Truth arrives",
            "By the function",
            "Late over early bound, real runs",
            "by the function",
            "Allowance, early",
            "late",
        ],
        rows,
    )


def t_full(record: Result) -> str:
    rows = []
    for name, found in record["world_b"]["full"]["summary"].items():
        for j, here in enumerate(found["stations"]):
            for forecast in FORECASTS:
                entry = here[forecast]
                cells = []
                for group in FULL_JUDGED:
                    got = entry[group]
                    cells.append(
                        "none"
                        if got is None
                        else f"{got['before_the_early_bound']} and {got['after_the_late_bound']} "
                        f"of {got['truths']}"
                    )
                share = entry["share"]
                rows.append(
                    [name, f"{j + 1}", forecast, *cells, f"{share[0]:.2f} against {share[1]:.2f}"]
                )
    return table(
        [
            "Strip",
            "Station",
            "Forecast",
            *(f"{g}: before the early bound and after the late" for g in FULL_JUDGED),
            "Share that arrive, forecast against truth",
        ],
        rows,
    )


def tables(record: Result) -> dict[str, str]:
    made = {
        "errors": t_errors(record),
        "sweep early": t_sweep(record, "early"),
        "sweep late": t_sweep(record, "late"),
        "breaks": t_breaks(record),
        "width": t_width(record),
        "scatter": t_scatter(record),
        "closed": t_closed(record),
        "only 60": t_only_60(record),
        "families last early": t_families(record, "last", "early"),
        "families last late": t_families(record, "last", "late"),
        "families first early": t_families(record, "first", "early"),
        "readings": t_readings(record),
        "classes": t_classes(record),
        "share": t_share(record),
        "rise": t_rise(record),
        "conditioned": t_conditioned(record),
        "branches": t_branches(record),
        "conditioned sweep": t_conditioned_sweep(record),
        "widening": t_widening(record),
    }
    if record["world_b"]["summary"]:
        made["strips"] = t_strips(record)
        made["strip spread"] = t_strip_spread(record)
    if record["world_b"]["full"]["summary"]:
        made["full"] = t_full(record)
    return made


BLOCK = re.compile(r"(<!-- table ([^>]+?) -->\n)((?:(?!<!-- )[^\n]*\n)*)(<!-- end -->)")


def with_tables(page: str, made: dict[str, str]) -> str:
    def put(match: re.Match[str]) -> str:
        name = match.group(2)
        if name not in made:
            raise KeyError(f"the page asks for a table the record cannot give: {name}")
        return match.group(1) + made[name] + "\n" + match.group(4)

    return BLOCK.sub(put, page)


def jobs(first: int, last: int) -> Iterator[int]:
    yield from range(first, min(last, STRIP_DRAWS))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    running = sub.add_parser("run")
    running.add_argument("--part", required=True, choices=sorted(PARTS))
    running.add_argument("--work", type=Path, required=True)
    strips = sub.add_parser("strips")
    strips.add_argument("--strip", required=True, choices=sorted(STRIPS))
    strips.add_argument("--first", type=int, default=0)
    strips.add_argument("--last", type=int, default=STRIP_DRAWS)
    strips.add_argument("--work", type=Path, required=True)
    whole = sub.add_parser("full")
    whole.add_argument("--strip", required=True, choices=sorted(STRIPS))
    whole.add_argument("--set", required=True, choices=sorted(FULL))
    whole.add_argument("--first", type=int, default=0)
    whole.add_argument("--last", type=int, required=True)
    whole.add_argument("--work", type=Path, required=True)
    recording = sub.add_parser("record")
    recording.add_argument("--work", type=Path, required=True)
    sub.add_parser("page")
    sub.add_parser("check")
    showing = sub.add_parser("show")
    showing.add_argument("name", nargs="?")
    options = parser.parse_args()
    if options.command == "run":
        began = time.process_time()
        found = PARTS[options.part]()
        path = options.work / f"{options.part.replace(' ', '_').replace(',', '')}.json"
        path.write_text(json.dumps(found, separators=(",", ":")) + "\n", encoding="utf-8")
        sys.stdout.write(f"{options.part}: {time.process_time() - began:.0f} s of processor\n")
        return
    if options.command == "strips":
        path = options.work / f"strip_{options.strip}.jsonl"
        done = set()
        if path.exists():
            done = {json.loads(line)["index"] for line in path.read_text("utf-8").splitlines()}
        for index in jobs(options.first, options.last):
            if index in done:
                continue
            row = run_strip_draw(options.strip, index)
            with path.open("a", encoding="utf-8") as file:
                file.write(json.dumps(row, separators=(",", ":")) + "\n")
            cost = sum(row[f"{s} {dx:g}"]["cpu_s"] for s, dx in SCHEMES)
            sys.stdout.write(f"{options.strip} {index}: {cost:.0f} s of processor\n")
            sys.stdout.flush()
        return
    if options.command == "full":
        path = options.work / f"full_{options.strip}_{options.set}.jsonl"
        done = set()
        if path.exists():
            done = {json.loads(line)["index"] for line in path.read_text("utf-8").splitlines()}
        for index in range(options.first, min(options.last, FULL[options.set][0])):
            if index in done:
                continue
            row = run_full_draw(options.strip, options.set, index)
            with path.open("a", encoding="utf-8") as file:
                file.write(json.dumps(row, separators=(",", ":")) + "\n")
        sys.stdout.write(f"{options.strip} {options.set} to {options.last}\n")
        return
    if options.command == "record":
        record = make_record(options.work)
        RECORD.write_text(json.dumps(record, separators=(",", ":")) + "\n", encoding="utf-8")
        sys.stdout.write(f"wrote {RECORD.relative_to(REPO)}\n")
        return
    made = tables(json.loads(RECORD.read_text(encoding="utf-8")))
    if options.command == "show":
        for name, text in made.items():
            if options.name in (None, name):
                sys.stdout.write(f"\n{name}\n{text}\n")
        return
    page = PAGE.read_text(encoding="utf-8")
    new = with_tables(page, made)
    if page.count("<!-- table ") != len(BLOCK.findall(page)):
        raise SystemExit("a table of the page is not closed by its own <!-- end -->")
    if options.command == "page":
        PAGE.write_text(new, encoding="utf-8")
        sys.stdout.write(f"{len(BLOCK.findall(new))} tables written\n")
    elif new != page:
        raise SystemExit("a table of the page is not what the record gives")


if __name__ == "__main__":
    main()
