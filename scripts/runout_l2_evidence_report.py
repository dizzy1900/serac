"""Reads the runs of `runout_l2_evidence.py` and writes `reports/runout/l2_evidence_v<version>.json`.

The definitions are those of `reports/runout/L2_EVIDENCE_PLAN.md`. Every bed is made up; **no
Langtang arrival or reach is read or used**. All shares are fractions of the reference arrival:
0.01 is one point. Null means not measured, or no arrival; it never means zero.

    python scripts/runout_l2_evidence_report.py --work DIR [--tables FILE]
"""

# ruff: noqa: E501, B023
# The keys of the record are sentences, so that the file can be read without this program. The
# small functions inside loops are called in the same turn of the loop only.
from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))

import runout_arrival_effects as ae  # noqa: E402
import runout_l2_evidence as ev  # noqa: E402

from serac.models.runout.params import SOLVER_NAME, SOLVER_VERSION  # noqa: E402

Number = float | None
POINT = 0.01
STORED = REPO / f"reports/runout/arrival_effects_v{SOLVER_VERSION}.json"

CASES: dict[int, str] = {
    23: "test_a_slow_slug_going_up_a_plane_is_ballistic[15.0]",
    24: "test_water_crosses_pools_in_a_diagonal_channel_on_time[high-2 m every 250 m]",
    25: "test_climbing_an_even_slope_never_adds_energy[0.1]",
    26: "test_climbing_an_even_slope_never_adds_energy[0.2]",
    27: "test_climbing_a_long_steep_ramp_never_adds_energy[0.6-30.0]",
    28: "test_climbing_a_long_steep_ramp_never_adds_energy[1.0-15.0]",
    29: "test_flow_on_a_step_has_paid_for_the_climb[20.0-2-15.0]",
    30: "test_run_up_does_not_depend_on_the_cell_size",
    31: "test_run_up_along_a_diagonal_channel_lifts_the_centre_of_mass_as_on_a_plane[0.1]",
    32: "test_fast_flow_over_a_cliff_in_a_staircase_gains_no_energy[6-15.0]",
    33: "test_noise_on_a_uniform_flow_decays[1.0]",
    34: "test_rounding_in_the_bed_does_not_change_a_surge_that_meets_still_water",
    35: "test_a_slab_below_yield_only_relaxes_its_edge_on_a_fine_grid",
    36: "test_v18_a_slab_below_yield_stays_put_on_a_slope[30.0]",
    37: "test_a_flow_that_stops_stays_where_it_stopped",
    38: "test_water_crosses_pools_in_a_diagonal_channel_on_time[high-3 m every 400 m]",
}


class Runs:
    """The stored results. A run that is missing stops the program: nothing is left out silently."""

    def __init__(self, work: Path) -> None:
        self.work = work

    def __call__(self, kind: str, /, **options: Any) -> dict[str, Any]:
        found = ev.stored(self.work, ev.job("", kind, **options))
        if found is None:
            raise SystemExit(f"not run yet: {kind} {options}")
        return found


def over(a: Number, b: Number) -> Number:
    return None if a is None or b is None else a / b - 1.0


def less(a: Number, b: Number) -> Number:
    return None if a is None or b is None else a - b


def rounded(value: Any, digits: int = 4) -> Any:
    if isinstance(value, float):
        return round(value, digits) if math.isfinite(value) else None
    if isinstance(value, dict):
        return {k: rounded(v, digits) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [rounded(v, digits) for v in value]
    return value


def judged(whole: Number, ways: dict[str, Number], nothing: float) -> dict[str, Any]:
    """The outcome of each way of estimating the fault's part, and the verdict of section 4.2."""
    if whole is None:
        return {"verdict": "no number: the flow does not arrive in the solver or in the reference"}
    known = {name: f for name, f in ways.items() if f is not None}
    outcomes = {name: ev.outcome(whole, f, nothing) for name, f in known.items()}
    hidden = max(
        (ev.hidden_by(whole, f) for n, f in known.items() if outcomes[n] == "hidden"), default=0.0
    )
    early = any(f < -nothing for f in known.values())
    late = any(f > nothing for f in known.values())
    if early and late and any(abs(f) > abs(whole) for f in known.values()):
        verdict = "cannot be excused: the ways disagree about the sign of the fault's part, and one is larger than the whole error"
    elif hidden > 0.0:
        verdict = (
            f"hidden: the whole error understates the fault's part by {100 * hidden:.1f} points"
        )
    elif "bounded only by the rest" in outcomes.values():
        verdict = "the whole error bounds the fault, but only because the rest is larger and of the other sign"
    else:
        verdict = "the whole error bounds the fault"
    return {
        "whole_error": whole,
        "fault_part": known,
        "outcome": outcomes,
        "ways_disagree_about_the_sign": early and late,
        "nothing_is": nothing,
        "verdict": verdict,
    }


# -- 4.1 -------------------------------------------------------------------------------------------


def class_a() -> dict[str, Any]:
    """Class A, from the stored record only: where the stored control says that the number L2
    holds is smaller than the fault's part."""
    cases = json.loads(STORED.read_text(encoding="utf-8"))["cases"]
    found: dict[str, Any] = {}
    for name, case in cases.items():
        for size in ("60 m", "30 m"):
            at = case.get("at", {}).get(size) or {}
            fault = at.get("fault") or {}
            left, whole = fault.get("left"), at.get("effect")
            if not fault.get("carried") or left is None or whole is None:
                continue
            nothing = max(POINT, at.get("reference_uncertainty") or 0.0)
            kind = ev.outcome(whole, left, nothing)
            found.setdefault(name, {})[size] = {
                "whole_error": whole,
                "fault_part_by_the_control": left,
                "outcome": kind,
                "hidden_by": ev.hidden_by(whole, left) if kind == "hidden" else 0.0,
            }
    return found


# -- 4.2 -------------------------------------------------------------------------------------------


def arrival(result: dict[str, Any]) -> Number:
    value: Number = result["arrival_s"]
    return value


def climb_case(runs: Runs, number: int, dx: float) -> dict[str, Any]:
    spec = ev.CLIMB_CASES[number]

    def solver(level: bool, cell: float) -> dict[str, Any]:
        return runs("row", spec=spec | {"level": level}, scheme="solver", dx=cell)

    def reference(level: bool, cell: float) -> Number:
        return arrival(runs("row", spec=spec | {"level": level}, scheme="reference", dx=cell))

    due, flat = reference(False, 3.75), reference(True, 3.75)
    moves = [abs(over(reference(False, cell), due) or 0.0) for cell in (7.5, ae.STEEP_REFERENCE_M)]
    run = solver(False, dx)
    whole = over(arrival(run), due)
    control = over(arrival(solver(True, dx)), flat)
    finer = less(
        over(arrival(run), arrival(solver(False, ev.FINE_M))),
        over(arrival(solver(True, dx)), arrival(solver(True, ev.FINE_M))),
    )
    if number == 30:
        head = round(runs("tip", dx=dx)["height_m"] / runs("tip", dx=15.0)["height_m"], 4)
        size = {"share_of_the_velocity_head_that_the_tip_reaches": head}
        put_in = arrival(runs("row", spec=spec | {"head": head}, scheme="reference", dx=3.75))
    else:
        boost = round(max(run["energy_rise"], 0.0), 5)
        size = {
            "energy_rise_in_the_arrival_run": run["energy_rise"],
            "put_into_the_reference": boost,
        }
        put_in = arrival(runs("row", spec=spec | {"boost": boost}, scheme="reference", dx=3.75))
    ways = {
        "1 control": less(whole, control),
        "2 finer grid": finer,
        "3 size of the fault in the reference": over(put_in, due),
    }
    return {
        "reference_s": due,
        "reference_uncertainty": max(moves),
        "arrival_s": arrival(run),
        "error_of_the_control": control,
        "fault_size": size,
    } | judged(whole, ways, max(POINT, max(moves)))


def settled(arrivals: list[Number]) -> tuple[str, Number]:
    there = [a for a in arrivals if a is not None]
    if not there:
        return "never", None
    if len(there) < len(arrivals) or max(there) / min(there) - 1.0 > ae.UNSETTLED_FROM:
        return "not settled", None
    return "arrives", arrivals[0]


def near_the_top(runs: Runs, number: int) -> dict[str, Any]:
    found: dict[str, Any] = {}
    for share in ev.NEAR_THE_TOP:
        bed = ev.CLIMB_CASES[number] | {"share": share}
        cells = (*ev.REFERENCE_M, ae.STEEP_REFERENCE_M)
        due = [arrival(runs("row", spec=bed, scheme="reference", dx=cell)) for cell in cells]
        state, at = settled(due)
        here: dict[str, Any] = {
            "reference": state,
            "reference_s_at_3.75_7.5_1.875_m": due,
        }
        for dx in ev.NEAR_THE_TOP_CELLS_M:
            for cosine in (True, False):
                mine = arrival(runs("row", spec=bed, scheme="solver", dx=dx, cosine=cosine))
                if state == "not settled":
                    said: Any = {"solver_s": mine}
                elif state == "never":
                    said = (
                        "neither arrives"
                        if mine is None
                        else {"only the solver arrives, at s": mine}
                    )
                else:
                    said = (
                        "only the reference arrives" if mine is None else {"effect": over(mine, at)}
                    )
                here[f"{dx:g} m{'' if cosine else ', cos(theta) = 1'}"] = said
        found[f"{share:g} of the head"] = here
    return found


def climb_sweep(runs: Runs) -> dict[str, Any]:
    found: dict[str, Any] = {}
    for name, args in ev.CLIMB_SWEEP.items():
        here: dict[str, Any] = {}
        for dx in ev.GRIDS_M:

            def one(level: bool, scheme: str, cell: float) -> Number:
                bed = {"bed": "sweep", "args": args, "level": level}
                return arrival(runs("row", spec=bed, scheme=scheme, dx=cell))

            due, flat = one(False, "reference", 3.75), one(True, "reference", 3.75)
            mine, level = one(False, "solver", dx), one(True, "solver", dx)
            if due is None or mine is None or flat is None or level is None:
                here[f"{dx:g} m"] = {
                    "outcome": "no number",
                    "arrives": {"reference": due is not None, "solver": mine is not None,
                                "reference with nothing to climb": flat is not None,
                                "solver with nothing to climb": level is not None},
                }  # fmt: skip
                continue
            moves = abs(over(one(False, "reference", 7.5), due) or math.inf)
            whole, control = over(mine, due), over(level, flat)
            assert whole is not None and control is not None
            nothing = max(POINT, moves if math.isfinite(moves) else POINT)
            here[f"{dx:g} m"] = {
                "whole_error": whole,
                "rest_by_the_control": control,
                "fault_part_by_the_control": whole - control,
                "reference_uncertainty": moves if math.isfinite(moves) else None,
                "outcome": ev.outcome(whole, whole - control, nothing),
                "hidden_by": ev.hidden_by(whole, whole - control)
                if ev.outcome(whole, whole - control, nothing) == "hidden" else 0.0,
            }  # fmt: skip
        found[name] = here
    return found


# -- 4.3 -------------------------------------------------------------------------------------------


def slanted(runs: Runs, slope: float, dx: float, ways_too: bool) -> dict[str, Any]:
    def reference(level: bool, cell: float) -> Number:
        bed = {"bed": "slanted", "drawn": dx, "slope": slope, "level": level}
        return arrival(runs("row", spec=bed, scheme="reference", dx=cell))

    def solver(climb: bool, cell: float) -> Number:
        return arrival(runs("slanted", dx=cell, slope=slope, climb=climb))

    due = reference(False, 3.75)
    moves = abs(over(reference(False, 7.5), due) or 0.0)
    whole = over(solver(True, dx), due)
    control = over(solver(False, dx), reference(True, 3.75))
    ways: dict[str, Number] = {"1 control": less(whole, control)}
    size = None
    if ways_too:
        fine = ev.FINE_CHANNEL_M
        ways["2 finer grid"] = less(
            over(solver(True, dx), solver(True, fine)), over(solver(False, dx), solver(False, fine))
        )
        head = round(runs("diagonal centroid", dx=dx)["head_reached"], 4)
        bed = {"bed": "slanted", "drawn": dx, "head": head}
        put_in = arrival(runs("row", spec=bed, scheme="reference", dx=3.75))
        ways["3 size of the fault in the reference"] = over(put_in, due)
        size = {"share_of_the_velocity_head_that_the_centre_of_mass_reaches": head}
    return {
        "reference_s": due,
        "reference_uncertainty": moves,
        "error_of_the_control": control,
        "fault_size": size,
    } | judged(whole, ways, max(POINT, moves))


def cliff(runs: Runs, tread: int, depth: float, dx: float, ways_too: bool) -> dict[str, Any]:
    def reference(over_m: float, cell: float, **more: Any) -> Number:
        bed = {"bed": "fast cliff", "depth": depth, "over": over_m} | more
        return arrival(runs("row", spec=bed, scheme="reference", dx=cell))

    def solver(cosine: bool, cell: float) -> dict[str, Any]:
        return runs("fast cliff", dx=cell, tread=tread, depth=depth, cosine=cosine)

    due = reference(0.0, 3.75)
    others = [reference(0.0, 7.5), reference(60.0, 3.75)]
    moves = max(abs(over(other, due) or 0.0) for other in others)
    run = solver(True, dx)
    whole = over(arrival(run), due)
    control = over(arrival(solver(False, dx)), due)
    ways: dict[str, Number] = {"1 control": less(whole, control)}
    size = None
    if ways_too:
        fine = ev.FINE_CHANNEL_M
        ways["2 finer grid"] = less(
            over(arrival(run), arrival(solver(True, fine))),
            over(arrival(solver(False, dx)), arrival(solver(False, fine))),
        )
        boost = round(max(run["energy_rise"], 0.0), 5)
        ways["3 size of the fault in the reference"] = over(reference(0.0, 3.75, boost=boost), due)
        size = {
            "energy_rise_in_the_arrival_run": run["energy_rise"],
            "put_into_the_reference": boost,
        }
    # the reference is known to 40% only, but the fault's part is a difference of two solver runs
    return {
        "reference_s": due,
        "reference_uncertainty": moves,
        "error_of_the_control": control,
        "fault_size": size,
    } | judged(whole, ways, POINT)


# -- 4.4 to 4.6 ------------------------------------------------------------------------------------


def noise(runs: Runs) -> dict[str, Any]:
    found: dict[str, Any] = {}
    for dx in ev.GRIDS_M:

        def one(froude: float, size: float, seed: int, mu: float) -> Number:
            return arrival(
                runs("noise", dx=dx, froude=froude, size=size, seed=seed,
                     mu=mu or ae.SMOOTH["mu"], xi=1000.0 if mu else ae.SMOOTH["xi"])
            )  # fmt: skip

        groups: dict[str, list[Number]] = {}
        for froude, size, seed, mu in ev.NOISE_SWEEP:
            if size == 0.0:
                continue
            name = (
                f"Fr {froude:g}, noise {size:g} m, {'mu 0.005, xi 1000' if mu else 'no friction'}"
            )
            groups.setdefault(name, []).append(
                over(one(froude, size, seed, mu), one(froude, 0.0, 0, mu))
            )
        found[f"{dx:g} m"] = {
            name: {
                "draws": len(shifts),
                "largest_shift": max((abs(s) for s in shifts if s is not None), default=None),
                "draws_with_no_arrival_in_one_of_the_two": sum(s is None for s in shifts),
            }
            for name, shifts in groups.items()
        }
        found[f"{dx:g} m"]["arrival_without_noise_s"] = {
            f"Fr {fr:g}{', mu 0.005' if mu else ''}": one(fr, 0.0, 0, mu)
            for fr, size, _, mu in ev.NOISE_SWEEP if size == 0.0
        }  # fmt: skip
    return found


def rounding(runs: Runs) -> dict[str, Any]:
    found: dict[str, Any] = {}
    for slope, still, size in ev.ROUNDING_SWEEP:
        name = f"plane {100 * slope:.0f} %, {still:g} m of still water, noise {size:g} m"
        found[name] = {
            f"{dx:g} m": runs("rounding", dx=dx, slope=slope, still=still, size=size)["by_width_m"]
            for dx in ev.GRIDS_M
        }
    return found


def pool_at(
    runs: Runs, name: str, stations: list[float], index: int, dx: float, rule: str
) -> dict[str, Any]:
    """The whole error, the control and the fault's part at one station, at each place of the grid.
    `rule` is `arrival_s` (the page) or `by_the_rule_of_the_test_s`."""

    def at(result: dict[str, Any]) -> Number:
        value: Number = result[rule][index]
        return value

    def reference(floor: str, cell: float) -> Number:
        return at(runs("pool reference", name=floor, dx=cell, stations=stations))

    due, flat = reference(name, 3.75), reference("no waves", 3.75)
    coarser = reference(name, 7.5)
    moves = None if due is None or coarser is None else abs(coarser / due - 1.0)
    places = {}
    for moved in ev.PLACES:
        mine = at(runs("pools", name=name, dx=dx, stations=stations, moved=moved))
        try:
            plain = at(runs("pools", name="no waves", dx=dx, stations=stations, moved=moved))
        except SystemExit:
            plain = at(runs("pools", name="no waves", dx=dx, stations=stations, moved=0.0))
        whole, control = over(mine, due), over(plain, flat)
        places[f"{moved:g}"] = {
            "arrival_s": mine,
            "whole_error": whole,
            "error_of_the_control": control,
            "fault_part_by_the_control": less(whole, control),
        }
    along = at(runs("pools", name=name, dx=dx, stations=stations, diagonal=False))
    return {
        "reference_s": due,
        "reference_at_7.5_m_s": coarser,
        "reference_uncertainty": moves,
        "reference_without_waves_s": flat,
        "places_of_the_grid": places,
        "the_same_floor_along_the_grid": {"arrival_s": along, "whole_error": over(along, due)},
    }


def first_pool(runs: Runs) -> dict[str, Any]:
    stations = [ev.pools.STATION_M]
    found: dict[str, Any] = {}
    for rule in ("arrival_s", "by_the_rule_of_the_test_s"):
        fine = runs("pools", name=ev.POOL_1, dx=ev.FINE_M, stations=stations, diagonal=False)[rule][
            0
        ]
        flat = runs("pools", name="no waves", dx=ev.FINE_M, stations=stations, diagonal=False)[
            rule
        ][0]
        for dx in ev.GRIDS_M:
            here = pool_at(runs, ev.POOL_1, stations, 0, dx, rule)
            for place in here["places_of_the_grid"].values():
                moved = place["arrival_s"]
                control = less(
                    over(place["arrival_s"], here["reference_s"]),
                    place["fault_part_by_the_control"],
                )
                plain = (
                    None if control is None else (1.0 + control) * here["reference_without_waves_s"]
                )
                place["against_this_solver_along_the_grid_at_7.5_m"] = over(moved, fine)
                place["fault_part_by_the_finer_grid"] = less(over(moved, fine), over(plain, flat))
            here["this_solver_along_the_grid_at_7.5_m_s"] = fine
            found.setdefault(rule, {})[f"{dx:g} m"] = here
    return found


def second_pool(runs: Runs) -> dict[str, Any]:
    names, stations = list(ev.POOL_STATIONS), list(ev.POOL_STATIONS.values())
    fine, coarse = (
        runs("pool reference", name=ev.POOL_2, dx=cell, stations=stations)
        for cell in ev.REFERENCE_M
    )
    candidates: dict[str, Any] = {}
    taken = None
    for i, name in enumerate(names):
        a, b = fine["arrival_s"][i], coarse["arrival_s"][i]
        counts = a is not None and b is not None and abs(b / a - 1.0) < 0.05
        candidates[name] = {
            "station_m": stations[i],
            "reference_at_3.75_m_s": a,
            "reference_at_7.5_m_s": b,
            "counts": counts,
            "greatest_depth_of_the_reference_within_120_m": fine[
                "greatest_depth_within_120_m_of_each_station_m"
            ][i],
            "least_of_the_greatest_depths_within_120_m": fine[
                "least_of_the_greatest_depths_within_120_m_m"
            ][i],
        }
        if counts and taken is None and name != "the test's station":
            taken = name
    found: dict[str, Any] = {
        "candidates_in_the_order_of_the_plan": candidates,
        "taken": taken,
        "reference_is_0.5_m_deep_as_far_as_m": fine["furthest_0.5_m_deep_m"],
    }
    for i, name in enumerate(names):
        if candidates[name]["counts"]:
            found.setdefault("at_each_station_that_counts", {})[name] = {
                f"{dx:g} m": pool_at(runs, ev.POOL_2, stations, i, dx, "arrival_s")
                for dx in ev.GRIDS_M
            }
    found["by_the_rule_of_the_test_at_the_test's_station"] = {
        f"{dx:g} m": pool_at(runs, ev.POOL_2, stations, 0, dx, "by_the_rule_of_the_test_s")
        for dx in ev.GRIDS_M
    }
    return found


# -- 5.1 -------------------------------------------------------------------------------------------


def profile(result: dict[str, Any], key: str = "after_half_an_hour_m") -> tuple[Any, Any]:
    h = np.array(result[key])
    return result["first_x_m"] + np.arange(h.size) * result["dx"], h


def beyond(result: dict[str, Any], edge: float, key: str = "after_half_an_hour_m") -> float:
    """Flow beyond `edge`, in m2 per metre of width."""
    x, h = profile(result, key)
    share = np.clip((x + result["dx"] / 2.0 - edge) / result["dx"], 0.0, 1.0)
    return float((h * share).sum() * result["dx"])


def slab(runs: Runs, height: float, slope: float, mu: float) -> dict[str, Any]:
    def one(dx: float, scheme: str = "solver", **more: Any) -> dict[str, Any]:
        return runs("slab", height=height, slope=slope, mu=mu, dx=dx, scheme=scheme, **more)

    fine, finer, other = one(ev.FINE_M), one(ev.FINER_M), one(3.75, "independent")
    edges = {
        "this solver at 7.5 m": fine["front_after_half_an_hour_m"] + ev.FINE_M / 2.0,
        "this solver at 3.75 m": finer["front_after_half_an_hour_m"] + ev.FINER_M / 2.0,
    }
    found: dict[str, Any] = {
        "right_slump_m": {name: edge - ev.SLAB_TO_M for name, edge in edges.items()},
        "the_fine_references_still_change_after_half_an_hour": None,
        "independent_scheme_front_travel_m": other["front_after_half_an_hour_m"]
        + 1.875
        - ev.SLAB_TO_M,
        "independent_scheme_upper_end_moves_m": ev.SLAB_FROM_M - (other["first_x_m"] - 1.875),
    }
    for dx in ev.GRIDS_M:
        mine = one(dx, hours=6.0)
        edge = mine["front_after_half_an_hour_m"] + dx / 2.0
        volumes = {name: beyond(mine, at) for name, at in edges.items()}
        found[f"{dx:g} m"] = {
            "slump_m": edge - ev.SLAB_TO_M,
            "slump_in_cells": (edge - ev.SLAB_TO_M) / dx,
            "beyond_the_right_slump_in_cells": {n: (edge - at) / dx for n, at in edges.items()},
            "volume_beyond_the_right_edge_m2": volumes,
            "enough_for_an_arrival": max(volumes.values()) >= ev.ARRIVAL_AREA_M2,
            "largest_change_between_half_an_hour_and_six_hours_m": mine[
                "largest_change_after_half_an_hour_m"
            ],
            "front_moves_after_half_an_hour_m": mine["front_at_the_end_m"]
            - mine["front_after_half_an_hour_m"],
        }
    return found


def slabs(runs: Runs) -> dict[str, Any]:
    sweep = {
        f"face {height:g} m, slope {100 * slope:g} %, mu {mu:g}": slab(runs, height, slope, mu)
        for height, slope, mu in ev.SLAB_SWEEP
    }
    traps = {
        f"face {h:g} m, slope {100 * s:g} %, mu {mu:g}, drop {offset:+g} m, {n} slab(s)": runs(
            "slab trap", height=h, slope=s, mu=mu, offset=offset, slabs=n
        )
        for h, s, mu, offset, n in ev.SLAB_TRAPS
    }
    funnel = {f"{dx:g} m": runs("slab funnel", dx=dx) for dx in (*ev.GRIDS_M, ev.FINE_M)}
    surges: dict[str, Any] = {}
    for surge in ev.SURGES_M:
        for dx in ev.GRIDS_M:
            run = runs("slab surge", dx=dx, surge=surge)
            own, right, fine = (
                run[k]
                for k in (
                    "over_its_own_slump_s",
                    "over_the_slump_of_7.5_m_cells_s",
                    "this_solver_at_7.5_m_s",
                )
            )
            surges[f"surge {surge:g} m, {dx:g} m cells"] = run | {
                "fault_part": [over(a, b) for a, b in zip(own, right, strict=True)],
                "whole_error_against_7.5_m_cells": [
                    over(a, b) for a, b in zip(own, fine, strict=True)
                ],
            }
    return {
        "sweep": sweep,
        "beds_built_to_break_it": traps,
        "funnel": funnel,
        "a_flow_crosses_the_edge": surges,
    }


# -- 5.2, 7, 8 -------------------------------------------------------------------------------------


def stops(runs: Runs) -> dict[str, Any]:
    return {
        name: {f"{dx:g} m": runs("stopped", dx=dx, **options) for dx in ev.STOPPED_CELLS_M}
        for name, options in ev.STOPPED_BEDS.items()
    }


def creep(runs: Runs) -> dict[str, Any]:
    layers: dict[str, Any] = {}
    for held, mu in ev.LAYERS:
        here = {}
        for dx in ev.CREEP_CELLS_M:
            run = runs("layer", held=held, mu=mu, dx=dx)
            here[f"{dx:g} m"] = {
                "front_travel_in_cells": (run["front_at_the_end_m"] - run["front_at_the_start_m"])
                / dx,
                "front_travel_after_half_an_hour_in_cells": (
                    run["front_at_the_end_m"] - run["front_after_half_an_hour_m"]
                )
                / dx,
                "largest_change_of_depth_m": float(
                    np.abs(
                        np.array(run["at_the_end_m"]) - np.array(run["after_half_an_hour_m"])
                    ).max()
                ),
                "centre_travel_m": run["centre_travel_m"],
            }
        layers[f"surface at {held:g} of what friction holds, mu {mu:g}"] = here
    bumped = {}
    for dx in ev.CREEP_CELLS_M:
        run = runs("layer", held=0.95, mu=0.3, dx=dx, bumped=True)
        bumped[f"{dx:g} m"] = {
            "front_travel_in_cells": (run["front_at_the_end_m"] - run["front_at_the_start_m"]) / dx,
            "front_travel_after_half_an_hour_in_cells": (
                run["front_at_the_end_m"] - run["front_after_half_an_hour_m"]
            )
            / dx,
            "largest_change_after_half_an_hour_m": run["largest_change_after_half_an_hour_m"],
        }
    other = runs("layer", held=0.95, mu=0.3, dx=3.75, scheme="independent")
    slabs_: dict[str, Any] = {}
    for height in ev.CREEP_SLABS_M:

        def one(dx: float, **more: Any) -> dict[str, Any]:
            return runs("slab", height=height, slope=0.2, mu=0.3, dx=dx, scheme="solver", **more)

        right = one(ev.FINE_M)["front_after_half_an_hour_m"] + ev.FINE_M / 2.0
        here = {"right_slump_m": right - ev.SLAB_TO_M}
        for dx in ev.CREEP_CELLS_M:
            run = one(dx, hours=6.0)
            edge = lambda key: run[key] + dx / 2.0  # noqa: E731
            here[f"{dx:g} m"] = {  # type: ignore[assignment]
                "reading 2, cells from the start": (edge("front_at_the_end_m") - ev.SLAB_TO_M) / dx,
                "reading 3, cells from half an hour on": (
                    run["front_at_the_end_m"] - run["front_after_half_an_hour_m"]
                )
                / dx,
                "reading 4, cells beyond the right slump": (edge("front_at_the_end_m") - right)
                / dx,
                "what_a_solver_without_fault_would_give_for_reading_2": (right - ev.SLAB_TO_M) / dx,
            }
        slabs_[f"slab of {height:g} m"] = here
    return {
        "reading 1, held layers": layers,
        "a held layer that a flow runs into": bumped,
        "the independent scheme on a held layer": {
            "front_travel_in_half_an_hour_m": other["front_after_half_an_hour_m"]
            - other["front_at_the_start_m"],
            "front_travel_in_six_hours_m": other["front_at_the_end_m"]
            - other["front_at_the_start_m"],
        },
        "slabs": slabs_,
    }


def valley(runs: Runs) -> dict[str, Any]:
    found: dict[str, Any] = {}
    for friction in ev.VALLEY_FRICTION:
        for order in ev.VALLEY_ORDERS:
            here: dict[str, Any] = {}
            for dx in ev.GRIDS_M:

                def errors(
                    which: str, key: str = "arrival_s", **more: Any
                ) -> tuple[list[Number], list[Number], list[Number]]:
                    mine = runs(
                        "valley", order=which, friction=friction, scheme="solver", dx=dx, **more
                    )[key]
                    due = runs(
                        "valley", order=which, friction=friction, scheme="reference", dx=3.75
                    )[key]
                    return mine, due, [less(a, b) for a, b in zip(mine, due, strict=True)]

                mine, due, whole = errors(order)
                coarser = runs(
                    "valley", order=order, friction=friction, scheme="reference", dx=7.5
                )["arrival_s"]
                _, _, even = errors("EEEE")
                alone = {}
                total: list[Number] = list(even)
                for which in ev.valleys_of(order)[1:-1]:
                    _, _, single = errors(which)
                    part = [less(a, b) for a, b in zip(single, even, strict=True)]
                    alone[which] = part
                    total = [
                        None if t is None or p is None else t + p
                        for t, p in zip(total, part, strict=True)
                    ]
                _, due_line, diagonal = errors(order, "as_a_channel_s", diagonal=True)
                _, even_line, even_diagonal = errors("EEEE", "as_a_channel_s", diagonal=True)
                last = -1
                gap = (
                    None
                    if whole[last] is None or total[last] is None or due[last] is None
                    else (whole[last] - total[last]) / due[last]
                )
                here[f"{dx:g} m"] = {
                    "reference_s": due,
                    "reference_at_7.5_m_s": coarser,
                    "arrival_s": mine,
                    "whole_error_s": whole,
                    "whole_error": [over(a, b) for a, b in zip(mine, due, strict=True)],
                    "error_of_the_even_valley_s": even,
                    "each_stretch_alone_less_the_even_valley_s": alone,
                    "sum_of_the_separate_errors_s": total,
                    "sum_of_the_separate_errors": [
                        None if t is None or d is None else t / d
                        for t, d in zip(total, due, strict=True)
                    ],
                    "whole_less_sum_at_the_last_station": gap,
                    "adds_up": None if gap is None else abs(gap) <= 2 * POINT,
                    "in_a_channel_at_45_degrees": {
                        "whole_error": [
                            None if e is None or d is None else e / d
                            for e, d in zip(diagonal, due_line, strict=True)
                        ],
                        "even_valley": [
                            None if e is None or d is None else e / d
                            for e, d in zip(even_diagonal, even_line, strict=True)
                        ],
                    },
                }
            found[f"{order}, {friction} friction"] = here
    return found


# -- all of it -------------------------------------------------------------------------------------


def report(work: Path) -> dict[str, Any]:
    runs = Runs(work)
    stored = json.loads(STORED.read_text(encoding="utf-8"))
    climbs: dict[str, Any] = {}
    for number in ev.CLIMB_CASES:
        here = {f"{dx:g} m": climb_case(runs, number, dx) for dx in ev.GRIDS_M}
        for size, mine in here.items():
            mine["whole_error_in_the_stored_record"] = stored["cases"][CASES[number]]["at"][size][
                "effect"
            ]
        if number in ev.NEAR_THE_TOP_CASES:
            here["pass_near_the_top"] = near_the_top(runs, number)
        climbs[CASES[number]] = here
    channels = {
        CASES[31]: {f"{dx:g} m": slanted(runs, 0.1, dx, True) for dx in ev.GRIDS_M}
        | {
            "sweep": {
                f"slope {100 * s:g} %": {
                    f"{dx:g} m": slanted(runs, s, dx, False) for dx in ev.GRIDS_M
                }
                for s in ev.SLANTED_SLOPES
            }
        },
        CASES[32]: {f"{dx:g} m": cliff(runs, 6, 5.0, dx, True) for dx in ev.GRIDS_M}
        | {
            "sweep": {
                f"tread {t} cells, {d:g} m deep": {
                    f"{dx:g} m": cliff(runs, t, d, dx, False) for dx in ev.GRIDS_M
                }
                for t, d in ev.CLIFF_SWEEP
            }
        },
    }
    for name in (CASES[31], CASES[32]):
        for size in ("60 m", "30 m"):
            channels[name][size]["whole_error_in_the_stored_record"] = stored["cases"][name]["at"][
                size
            ]["effect"]
    jobs = ev.every_job(work)
    seconds = sum(
        json.loads((work / f"{ev.key_of(this)}.json").read_text(encoding="utf-8"))["processor_s"]
        for this in jobs
    )
    return rounded(
        {
            "provenance": "simulated",
            "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
            "generated_by": "scripts/runout_l2_evidence.py and scripts/runout_l2_evidence_report.py",
            "plan": "reports/runout/L2_EVIDENCE_PLAN.md",
            "solver": f"{SOLVER_NAME} v{SOLVER_VERSION}",
            "solver_source_sha256": ae.solver_source_sha256(),
            "what_it_is": "Evidence for question Q5 of docs/OWNER_DECISIONS.md, on made-up beds. "
            "Not r.avaflow. No Langtang arrival or reach was read or used. AI agents made it; "
            "no person has reviewed it.",
            "units": "errors are fractions of the reference arrival (0.01 is one point); minus is early",
            "runs": len(jobs),
            "processor_minutes": seconds / 60.0,
            "4.1 class A, from the stored record": class_a(),
            "4.2 climbs and run-up along the grid": climbs,
            "4.2 sweep": climb_sweep(runs),
            "4.3 channels not along the grid": channels,
            "4.4 noise": noise(runs),
            "4.5 surge into still water": rounding(runs),
            "4.6 the first pool": first_pool(runs),
            "5.1 slab edges": slabs(runs),
            "5.2 the flow that stops": stops(runs),
            "6 the second pool": second_pool(runs),
            "7 creep": creep(runs),
            "8 a valley with several faults": valley(runs),
        }
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=REPO / ev.RECORD)
    options = parser.parse_args()
    found = report(options.work)
    options.out.write_text(json.dumps(found, indent=1) + "\n", encoding="utf-8")
    sys.stdout.write(f"wrote {options.out}\n")


if __name__ == "__main__":
    main()
