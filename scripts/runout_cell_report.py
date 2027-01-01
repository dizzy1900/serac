"""Add up the runs of the cell size study into `reports/runout/cell_size_v<solver version>.json`.

    python scripts/runout_cell_report.py --size DIR --cost DIR --options DIR [--out FILE]

It makes no run. `--size`, `--cost` and `--options` are the folders that `runout_cell_size.py`,
`runout_cell_cost.py` and `runout_cell_options.py` filled. The limits are those of gate G-grid of
the registered plan; they are applied to other pairs than that gate compares.

Every bed is made up. It reads no Langtang arrival or reach, and of the runs on the made-up valley
with the size of the corridor only cost. It is not r.avaflow.
"""

from __future__ import annotations

import argparse
import json
import math
import statistics
from collections import defaultdict
from collections.abc import Iterable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np

from serac.benchmark.runner import solver_code_sha256
from serac.models.runout.design_v2 import BLOCKS, block_indices, member, member_values
from serac.models.runout.params import SOLVER_NAME, SOLVER_VERSION

REPO = Path(__file__).resolve().parents[1]
CELLS = ("60", "30", "15", "7.5")
MEDIAN_LIMIT, P90_LIMIT, DISAGREE_LIMIT = 0.10, 0.20, 3 / 32
"""Gate G-grid, section 4 of `reports/runout_v2/PREREGISTRATION.md`."""
SETTLED = 0.05
MOMENTS = 7
HORIZON = 21_600.0
QUIET_S = 0.060
"""The yardstick of `runout_benchmark_cost.py` when this machine had nothing else to do."""
RESAMPLES = 4000


def read(folder: Path | None) -> list[dict[str, Any]]:
    if folder is None:
        return []
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(folder.glob("*.json"))]


def per_cent(found: float | None, right: float | None) -> float | None:
    return None if not found or not right else round(100.0 * (found / right - 1.0), 1)


def judged(pairs: Iterable[tuple[float | None, float | None]]) -> dict[str, Any]:
    """The three numbers of G-grid over `(arrival, reference)` pairs."""
    pairs = list(pairs)
    both = [abs(math.log(a / b)) for a, b in pairs if a and b]
    signed = [a / b - 1.0 for a, b in pairs if a and b]
    apart = sum((a is None) != (b is None) for a, b in pairs)
    if not both:
        return {"pairs": len(pairs), "one_arrives_and_the_other_not": apart}
    median, p90 = float(np.median(both)), float(np.quantile(both, 0.9))
    return {
        "pairs": len(pairs),
        "both_arrive": len(both),
        "one_arrives_and_the_other_not": apart,
        "median_absolute_log_ratio": round(median, 4),
        "p90_absolute_log_ratio": round(p90, 4),
        "most_early_per_cent": round(100 * min(signed), 1),
        "most_late_per_cent": round(100 * max(signed), 1),
        "within_the_limits": bool(
            median <= MEDIAN_LIMIT
            and p90 <= P90_LIMIT
            and apart / len(pairs) <= DISAGREE_LIMIT + 1e-12
        ),
    }


# -- the single faults, from the stored records ----------------------------------------------------


def stored_faults() -> dict[str, Any]:
    mend = json.loads((REPO / "reports/runout/solver_mend_v0.7.0.json").read_text("utf-8"))
    out: dict[str, Any] = {}
    for letter, key in (("P", "P the pass"), ("W", "W the pools"), ("D", "D the drops")):
        beds = {}
        for bed, entry in mend[key].items():
            runs = entry.get("solver", {})
            plain = runs.get("v0.7.0") or runs.get("plain")
            if plain and not any(w in bed for w in ("level", "no waves", "as an even slope")):
                beds[bed] = {c: plain[c].get("error_points") for c in CELLS if c in plain}
        out[letter] = beds
    return out


# -- arrivals --------------------------------------------------------------------------------------


def strips(rows: list[dict[str, Any]]) -> dict[str, Any]:
    at: dict[tuple[Any, ...], list[float | None]] = {}
    for row in rows:
        o = row["options"]
        if row["kind"] == "strip":
            found = row["result"].get("arrival_s")
            at[(o["bed"], o["scheme"], f"{o['dx']:g}", o["data"], o["shift"])] = found
    beds = sorted({k[0] for k in at})
    places: dict[str, Any] = {}
    pooled: dict[str, dict[str, list[Any]]] = {k: defaultdict(list) for k in ("valleys", "ABC")}
    left_out: list[str] = []
    for bed in beds:
        if bed[:2] in ("W ", "D "):
            continue
        fine, check = (at[(bed, "reference", c, "true", 0.0)] for c in ("3.75", "7.5"))
        row: dict[str, Any] = {"reference_s": fine, "stations": []}
        for j, (a, b) in enumerate(zip(fine, check, strict=True)):
            settled = a is not None and b is not None and abs(b / a - 1.0) < SETTLED
            neither = a is None and b is None
            entry: dict[str, Any] = {"settled": settled or neither}
            if not entry["settled"]:
                left_out.append(f"{bed}, station {j + 1}")
            for cell in CELLS:
                found = [
                    at[key][j]
                    for p in (0.0, 0.25, 0.5, 0.75)
                    if (key := (bed, "solver", cell, "true", p * float(cell))) in at
                ]
                entry[cell] = [per_cent(f, a) for f in found]
                entry[f"{cell}, arrives"] = sum(f is not None for f in found)
                if entry["settled"]:
                    pooled["valleys"][cell].extend((f, a) for f in found)
                    if j == len(fine) - 1:
                        pooled["ABC"][cell].extend((f, a) for f in found)
            row["stations"].append(entry)
        places[bed] = row
    return {
        "beds": places,
        "stations_not_counted_because_the_reference_moves": left_out,
        "all_stations": {c: judged(v) for c, v in pooled["valleys"].items()},
        "last_station_only": {c: judged(v) for c, v in pooled["ABC"].items()},
    }


def data_error(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Section 4 of the plan: what the 30 m data lose, and what the cells lose on top."""
    at = {}
    for row in rows:
        o = row["options"]
        if row["kind"] == "strip" and row["part"] != "check":
            key = (o["bed"], o["shift"], o["scheme"], f"{o['dx']:g}", o["data"])
            at[key] = row["result"].get("arrival_s")
    beds: dict[str, Any] = {}
    pairs: dict[str, list[Any]] = defaultdict(list)
    for bed, shift in sorted({k[:2] for k in at if k[4] == "30 m"}):
        here = (bed, shift)
        truth = at[(*here, "reference", "3.75", "true")]
        check = at[(*here, "reference", "7.5", "true")]
        seen = at[(*here, "reference", "3.75", "30 m")]
        j = len(truth) - 1
        a, b, s = truth[j], check[j], seen[j]
        settled = (a is None and b is None) or (
            a is not None and b is not None and abs(b / a - 1.0) < SETTLED
        )
        entry: dict[str, Any] = {
            "truth_s": a,
            "settled": settled,
            "data_per_cent": per_cent(s, a),
            "arrives_on_the_30_m_ground": s is not None,
        }
        for cell in CELLS:
            true, both = (at[(*here, "solver", cell, d)][j] for d in ("true", "30 m"))
            entry[cell] = {
                "true_ground_against_truth": per_cent(true, a),
                "30_m_ground_against_the_reference_on_it": per_cent(both, s),
                "30_m_ground_against_truth": per_cent(both, a),
                "arrives_on_the_30_m_ground": both is not None,
            }
            if settled:
                pairs[f"true ground, {cell} m cells"].append((true, a))
                pairs[f"30 m data, {cell} m cells, the computing alone"].append((both, s))
                pairs[f"30 m data, {cell} m cells, all of it"].append((both, a))
        if settled:
            pairs["30 m data, the data alone"].append((s, a))
        beds[f"{bed}; samples moved {shift:g} m"] = entry
    return {"beds": beds, "summary": {k: judged(v) for k, v in pairs.items()}}


def second_look(rows: list[dict[str, Any]], across: dict[str, Any]) -> dict[str, Any]:
    """What the independent check asked for: four places of the samples and not two, each family of
    beds alone, two other ways to draw ground between the samples, the solver against itself, and
    the limits over all beds of section 3 of the plan, V shapes and 40 m gorges included."""
    at: dict[tuple[str, float, str, str, str], float | None] = {}
    for row in rows:
        o = row["options"]
        if row["kind"] == "strip":
            key = (o["bed"], o["shift"], o["scheme"], f"{o['dx']:g}", o["data"])
            at[key] = row["result"]["arrival_s"][-1]
    beds = sorted({k[0] for k in at if k[4] == "30 m"})
    four = (0.0, 7.5, 15.0, 22.5)
    # each place has its own: on the 2 % valleys the reference itself moves by 1 to 2 %
    truth = {(b, p): at[(b, p, "reference", "3.75", "true")] for b in beds for p in four}
    families = {
        "valleys": [b for b in beds if b[:2] not in ("W ", "D ")],
        "drops": [b for b in beds if b.startswith("D ")],
        "pools": [b for b in beds if b.startswith("W ")],
    }

    def told(cell: str, data: str, places: Iterable[float], some: list[str]) -> dict[str, Any]:
        return judged((at[(b, p, "solver", cell, data)], truth[b, p]) for b in some for p in places)

    out: dict[str, Any] = {
        "four_places_of_the_samples": {c: told(c, "30 m", four, beds) for c in CELLS},
        "each_place": {
            f"{c} m cells, samples moved {p:g} m": told(c, "30 m", (p,), beds)
            for c in ("30", "15")
            for p in four
        },
        "each_family_four_places": {
            f"{name}, {c} m cells": told(c, "30 m", four, some)
            for name, some in families.items()
            for c in CELLS
        },
        "other_ways_to_draw_the_ground": {
            f"{data}, {c} m cells": told(c, data, (0.0, 15.0), beds)
            for data in ("30 m", "30 m, curve", "30 m, spline")
            for c in ("15", "7.5")
        },
        "pools_other_ways_per_cent": {
            f"{data}, {c} m cells": [
                per_cent(at[(b, p, "solver", c, data)], truth[b, p])
                for b in families["pools"]
                for p in (0.0, 15.0)
            ]
            for data in ("30 m", "30 m, curve", "30 m, spline")
            for c in ("15", "7.5")
        },
        "data_alone_by_the_solver_itself": {
            c: judged(
                (at[(b, p, "solver", c, "30 m")], at[(b, p, "solver", c, "true")])
                for b in beds
                for p in (0.0, 15.0)
            )
            for c in ("15", "7.5")
        },
    }
    slanting = {}
    for c in CELLS:
        found = [
            v[c] for v in across["V shapes, per cent of the reference along the grid"].values()
        ]
        found += [
            v[f"{c} m cells, 30 m ground"]
            for k, v in across["gorges, per cent of the reference along the grid"].items()
            if k.startswith("40 m")
        ]
        pairs: list[tuple[float | None, float | None]] = [
            (None if f is None else 1.0 + f / 100.0, 1.0) for f in found
        ]
        straight = [(at[(b, 0.0, "solver", c, "30 m")], truth[b, 0.0]) for b in beds]
        slanting[c] = {"V shapes and gorges": judged(pairs), "all beds": judged(straight + pairs)}
    out["with_v_shapes_and_40_m_gorges"] = slanting
    return out


V_REFERENCE = {
    "V, sides 0.3, slope 5%": "S1 V, sides 0.3",
    "V, sides 1.0, slope 5%": "S2 V, sides 1.0",
}


def crossing(rows: list[dict[str, Any]]) -> dict[str, Any]:
    stored = json.loads((REPO / "reports/runout/channel_model.json").read_text("utf-8"))
    right = {v["case"]: v["reference"]["arrival_at_0.02_m_s"] for v in stored["valleys"]}
    vees: dict[str, Any] = defaultdict(dict)
    gorges: dict[str, Any] = defaultdict(dict)
    found = {}
    for row in rows:
        o, arrival = row["options"], (row["result"].get("arrival_s") or [None])[0]
        if row["kind"] == "v":
            vees[f"{o['name']}, {o['angle']:g} degrees"][f"{o['dx']:g}"] = per_cent(
                arrival, right[V_REFERENCE[o["name"]]]
            )
        if row["kind"] == "gorge":
            found[(o["width"], o["angle"], o["place"], f"{o['dx']:g}", o["data"])] = arrival
    for (width, angle, place, cell, data), arrival in found.items():
        truth = found.get((width, 0.0, 0.0, "3.75", "true"))
        name = f"{width:g} m wide, {angle:g} degrees" + (", between two rows" if place else "")
        gorges[name][f"{cell} m cells, {data} ground"] = per_cent(arrival, truth)
    return {
        "V shapes, per cent of the reference along the grid": vees,
        "gorges, per cent of the reference along the grid": gorges,
        "gorge_reference_s": {
            f"{w:g} m, {c} m cells": found.get((w, 0.0, 0.0, c, "true"))
            for w in (20.0, 40.0)
            for c in ("3.75", "7.5")
        },
        "null": "nothing arrived",
    }


# -- cost ------------------------------------------------------------------------------------------


def over_six_hours(pieces: list[dict[str, Any]], what: str) -> float:
    """The pieces of one member joined by straight lines over the six hours."""
    pieces = sorted(pieces, key=lambda p: p["moment_s"])
    times = [p["moment_s"] for p in pieces] + [HORIZON]
    rates = [p[what] for p in pieces] + [pieces[-1][what]]
    return float(np.trapezoid(rates, times))


def friction(index: int) -> float:
    return member_values(BLOCKS[0].seed, index)["mu"]


def fifth(index: int) -> int:
    return min(int(5 * math.log(friction(index) / 0.001) / math.log(300.0)), 4)


def runs_by_block(main: str) -> list[tuple[str, int, float, str]]:
    """`(block, runs, how much dearer, cells)`. The block of 30 m is paired with the main grid: it
    keeps 30 m when the main grid is 60 m, and is half the main cells otherwise."""
    out = []
    for b in BLOCKS:
        if b.only_after_failure:
            continue
        settings = member(b, block_indices(b)[0])[2]
        cells = main
        if "resolution_m" in b.settings:
            cells = {"60": "30", "30": "15", "15": "7.5", "7.5": "3.75"}[main]
        out.append((b.name, b.size, 0.45 / settings.cfl, cells))
    return out


def slowness(row: dict[str, Any]) -> float:
    return float(row["yardstick_before_s"] + row["yardstick_after_s"]) / (2.0 * QUIET_S)


def processor_if_quiet(key: Any, pieces: Any, whole: Any, name: str) -> float:
    """Seconds of a member, each timing divided by how slow the machine was just then."""
    if name == "whole":
        return float(whole[key]["processor_s"]) / slowness(whole[key])
    what = "processor_s_per_simulated_s"
    return over_six_hours([{**p, what: p[what] / slowness(p)} for p in pieces[key]], what)


def hours_if_quiet(blocks: Any, quiet: dict[str, float]) -> Any:
    if any(c not in quiet for *_, c in blocks):
        return None
    return round(sum(n * dear * quiet[c] for _, n, dear, c in blocks) / 3600.0)


def other_members(rows: list[dict[str, Any]], ten: list[dict[str, Any]]) -> dict[str, Any]:
    """Members that are not the most ordinary of their fifth, run whole by the independent check,
    against what the ten say at their friction (straight lines in the logarithm of it), each
    timing divided by how slow the machine was."""
    if not rows:
        return {"ratio": 1.0}
    known = sorted(ten, key=lambda r: friction(r["member"]))
    at = [math.log(friction(r["member"])) for r in known]
    took = [r["processor_s"] / slowness(r) for r in known]
    told = {r["member"]: float(np.interp(math.log(friction(r["member"])), at, took)) for r in rows}
    found = {r["member"]: r["processor_s"] / slowness(r) / told[r["member"]] for r in rows}
    each = [found[r["member"]] * told[r["member"]] for r in rows]
    return {
        "members": {str(i): round(v, 2) for i, v in sorted(found.items())},
        "ratio": round(sum(each) / sum(told.values()), 3),
    }


def costs(rows: list[dict[str, Any]], others: list[dict[str, Any]]) -> dict[str, Any]:
    whole = {
        (r["ground"], f"{r['cells_m']:g}", r["member"]): r for r in rows if r.get("how") == "whole"
    }
    by_member: dict[tuple[str, str, int], list[dict[str, Any]]] = defaultdict(list)
    for r in rows:
        if r.get("how") == "piece":
            by_member[(r["ground"], f"{r['cells_m']:g}", r["member"])].append(r)
    joined = {
        key: {
            "processor_s": over_six_hours(p, "processor_s_per_simulated_s"),
            "in_the_compiled_step_s": over_six_hours(p, "compiled_s_per_simulated_s"),
            "steps": over_six_hours(p, "steps_per_simulated_s"),
        }
        for key, p in by_member.items()
        if len(p) == MOMENTS
    }
    check = {
        f"{key[0]}, {key[1]} m, member {key[2]}": round(
            joined[key]["processor_s"] / whole[key]["processor_s"], 3
        )
        for key in sorted(set(joined) & set(whole))
    }
    checked = [key for key in joined if key in whole]
    off = (
        sum(joined[k]["processor_s"] for k in checked)
        / sum(whole[k]["processor_s"] for k in checked)
        if checked
        else 1.0
    )
    members: dict[str, dict[int, dict[str, float]]] = defaultdict(dict)
    how: dict[str, dict[int, str]] = defaultdict(dict)
    for name, source in (("pieces", joined), ("whole", whole)):  # a whole run counts first
        for (ground, cell, index), r in source.items():
            if ground == "confined":
                members[cell][index] = {
                    k: float(r[k]) for k in ("processor_s", "in_the_compiled_step_s", "steps")
                }
                how[cell][index] = name
    out: dict[str, Any] = {
        "members": {
            c: {
                str(i): {"mu": round(friction(i), 4), "how": how[c][i]}
                | {k: round(v, 1) for k, v in r.items()}
                for i, r in sorted(
                    m.items(), key=lambda e: member_values(BLOCKS[0].seed, e[0])["mu"]
                )
            }
            for c, m in members.items()
        },
        "pieces_over_whole_run": check,
        "pieces_over_whole_run_together": round(off, 3),
    }
    growth = {}
    shared = {
        (a, b): sorted(set(members[a]) & set(members[b])) for a, b in (("60", "30"), ("30", "15"))
    }
    for (a, b), both in shared.items():
        if both:
            growth[f"{a} to {b} m"] = {
                "members": len(both),
                **{
                    k: round(
                        sum(members[b][i][k] for i in both) / sum(members[a][i][k] for i in both), 2
                    )
                    for k in ("processor_s", "in_the_compiled_step_s", "steps")
                },
            }
    out["growth_when_cells_halve"] = growth
    twice = [k[2] for k in whole if k[:2] == ("confined", "30")]
    if twice:
        out["growth_60_to_30_m_whole_runs_only"] = {
            str(i): round(
                whole[("confined", "30", i)]["processor_s"]
                / whole[("confined", "60", i)]["processor_s"],
                2,
            )
            for i in twice
        }
    clean = {
        name: {k: processor_if_quiet(k, by_member, whole, name) for k in checked}
        for name in ("pieces", "whole")
    }
    off_quiet = sum(clean["pieces"].values()) / sum(clean["whole"].values()) if checked else 1.0
    out["pieces_over_whole_run_together_each_by_its_own_yardstick"] = round(off_quiet, 3)
    quiet: dict[str, float] = {}
    for cell, found in members.items():
        each: list[list[float]] = [[] for _ in range(5)]
        for i in found:
            by_pieces = how[cell][i] == "pieces"
            took = processor_if_quiet(("confined", cell, i), by_member, whole, how[cell][i])
            each[fifth(i)].append(took / (off_quiet if by_pieces else 1.0))
        if found:
            quiet[cell] = float(np.mean([np.mean(g) for g in each if g]))
    out["seconds_of_a_member_if_quiet"] = {c: round(v) for c, v in quiet.items()}
    out["other_members"] = other = other_members(
        others, [r for (g, c, _), r in whole.items() if (g, c) == ("confined", "60")]
    )
    rng = np.random.default_rng(20270101)
    seconds: dict[str, Any] = {}
    for cell, found in list(members.items()):
        if not found:
            continue
        # members by pieces are divided by how much too dear the pieces came out where a whole run
        # could tell; the upper end leaves them as they are, the lower divides by the worst
        ends = []
        for by in (max([off, *check.values()]), off, 1.0):
            told: list[list[float]] = [[] for _ in range(5)]
            for i, r in found.items():
                told[fifth(i)].append(r["processor_s"] / (1.0 if how[cell][i] == "whole" else by))
            groups = [g for g in told if g]
            draws = np.mean(
                [[np.mean(rng.choice(g, len(g))) for g in groups] for _ in range(RESAMPLES)],
                axis=1,
            )
            ends.append(
                (
                    np.quantile(draws, 0.025),
                    np.mean([np.mean(g) for g in groups]),
                    np.quantile(draws, 0.975),
                )
            )
        seconds[cell] = np.array([ends[0][0], ends[1][1], ends[2][2] * other["ratio"]])
    if "15" in seconds and "30" in seconds:
        step = seconds["15"][1] / seconds["30"][1]
        # not measured: the growth from 30 to 15 m once more, or 8: four times the cells, twice
        # the steps
        for cell, below in (("7.5", "15"), ("3.75", "7.5")):
            low, mid, high = seconds[below]
            seconds[cell] = np.array(
                [low * min(step, 8.0) * 0.8, mid * step, high * max(step, 8.0) * 1.2]
            )
    out["seconds_of_a_member_low_central_high"] = {
        c: [round(float(x)) for x in v] for c, v in seconds.items()
    }
    yards = [r[k] for r in rows for k in ("yardstick_before_s", "yardstick_after_s") if k in r]
    slower = statistics.median(yards) / QUIET_S if yards else 1.0
    out["times_as_fast_on_a_quiet_machine"] = round(slower, 2)
    out["all_884_runs_core_hours"] = {}
    for main in CELLS:
        blocks = runs_by_block(main)
        if any(c not in seconds for *_, c in blocks):
            continue
        every = sum(n * dear * seconds[main] for _, n, dear, _ in blocks) / 3600.0
        paired = sum(n * dear * seconds[c] for _, n, dear, c in blocks) / 3600.0
        out["all_884_runs_core_hours"][main] = {
            "every_block_at_this_size": [round(float(x), 1) for x in every],
            "with_its_block_of_32_at_half_the_size": [round(float(x), 1) for x in paired],
            "runs": sum(n for _, n, _, _ in blocks),
            "every_block_if_quiet": hours_if_quiet([(*b[:3], main) for b in blocks], quiet),
            "with_its_block_of_32_if_quiet": hours_if_quiet(blocks, quiet),
        }
    out["machine"] = {
        "load_average": spread_of([r["load_average"] for r in rows if "load_average" in r]),
        "yardstick_s": spread_of(
            [r[k] for r in rows for k in ("yardstick_before_s", "yardstick_after_s") if k in r]
        ),
        "yardstick_on_a_quiet_machine_s": QUIET_S,
    }
    out["peak_memory_gb"] = {
        c: max(r["peak_memory_gb"] for r in rows if f"{r.get('cells_m', 0):g}" == c and "how" in r)
        for c in CELLS
        if any(f"{r.get('cells_m', 0):g}" == c and "how" in r for r in rows)
    }
    far = defaultdict(list)
    for r in rows:
        if r.get("how") and r["ground"] == "confined":
            far[f"{r['cells_m']:g}"].append(r["share_of_wet_cells_beyond_120_240_480_m"])
    out["share_of_wet_cells_beyond_120_240_480_m_of_the_valley_line"] = {
        c: [round(float(x), 3) for x in np.mean(v, axis=0)] for c, v in far.items()
    }
    by_size = defaultdict(list)
    for r in rows:
        if "rasters_bytes" in r:
            by_size[f"{r['cells_m']:g}"].append(r["rasters_bytes"])
    out["rasters_kilobytes_of_a_member"] = {
        c: {"runs": len(v), "mean": round(statistics.mean(v) / 1e3), "most": round(max(v) / 1e3)}
        for c, v in by_size.items()
    }
    out["runs"] = rows
    return out


def spread_of(values: list[float]) -> dict[str, float]:
    return (
        {"least": min(values), "median": statistics.median(values), "most": max(values)}
        if values
        else {}
    )


# -- options ---------------------------------------------------------------------------------------


def options(rows: list[dict[str, Any]], sizes: list[dict[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {"blocks": [r for r in rows if r["trial"] == "blocks"]}
    nests: dict[str, Any] = defaultdict(dict)
    for r in rows:
        if r["trial"] == "nested":
            nests[r["options"]["bed"]][r["options"]["name"]] = r["result"]
    for found in nests.values():
        fine = found["15 m everywhere"]
        for result in found.values():
            result["per_cent_of_15_m_everywhere"] = [
                per_cent(a, b) for a, b in zip(result["arrival_s"], fine["arrival_s"], strict=True)
            ]
            result["cell_steps_of_15_m_everywhere"] = round(
                result["wet_cell_steps"] / fine["wet_cell_steps"], 3
            )
    out["nested"] = nests
    right = {}
    for r in sizes:
        o = r["options"]
        if r["kind"] == "strip" and (o["scheme"], o["data"], o["dx"], o["shift"]) == (
            "reference",
            "true",
            3.75,
            0.0,
        ):
            right[o["bed"]] = r["result"]["arrival_s"]
    table: dict[str, Any] = defaultdict(dict)
    pairs = defaultdict(list)
    for r in rows:
        if r["trial"] == "tables":
            o = r["options"]
            a, b = r["result"]["arrival_s"][-1], right[o["bed"]][-1]
            table[o["bed"]][f"{o['dx']:g} m, {o['how']}"] = per_cent(a, b)
            pairs[f"{o['dx']:g} m, {o['how']}"].append((a, b))
    out["tables"] = {"beds": table, "summary": {k: judged(v) for k, v in pairs.items()}}
    members: dict[str, dict[int, Any]] = defaultdict(dict)
    spent: dict[str, list[float]] = defaultdict(list)
    for r in rows:
        if r["trial"] == "members":
            cell = f"{r['options']['dx']:g}"
            members[cell][r["options"]["index"]] = r["result"]["arrival_s"]
            spent[cell].append(r["processor_s"])
    if members:
        out["members"] = few_and_many(members)
        out["members"]["for_the_same_money"] = {
            f"{a} m and {b} m": same_money(members, a, b, dearer)
            for a, b, dearer in (("60", "30", 7.0), ("30", "15", 7.0), ("60", "15", 49.0))
        }
        out["members"]["with_a_library_of_640"] = {
            f"{a} m and {b} m, {n} pairs": same_money(members, a, b, 7.0, (640, n, 640 - n))
            for a, b in (("60", "30"), ("30", "15"))
            for n in (32, 128)
        }
        out["members"]["processor_s_of_a_member"] = {
            c: statistics.mean(v) for c, v in spent.items()
        }
    return out


def few_and_many(members: dict[str, dict[int, Any]]) -> dict[str, Any]:
    """Option e. The chance of arrival at each station, and of arrival before the median, from
    a few fine members, with and without many coarse ones as a correction; how well one cell size
    goes with another. `gain` is how many times more fine members would be needed without it."""
    indices = sorted(set.intersection(*(set(m) for m in members.values())))
    out: dict[str, Any] = {"members": len(indices), "stations": {}}
    finest = CELLS[-1]
    for j in (0, 1, 2, 3):
        times = {
            c: np.array([m[i][j] if m[i][j] is not None else np.inf for i in indices], dtype=float)
            for c, m in members.items()
        }
        fine = times[finest]
        arrived = np.isfinite(fine)
        here: dict[str, Any] = {
            "chance_of_arrival": {
                c: round(float(np.isfinite(t).mean()), 3) for c, t in times.items()
            },
            "median_arrival_of_those_that_arrive_s": {
                c: round(float(np.median(t[np.isfinite(t)])), 1)
                for c, t in times.items()
                if np.isfinite(t).any()
            },
        }
        cut = float(np.median(fine[arrived])) if arrived.any() else math.inf
        for c in ("60", "30", "15"):
            both = np.isfinite(times[c]) & arrived
            row = {"arrive_in_one_of_the_two_only": int((np.isfinite(times[c]) ^ arrived).sum())}
            if both.any():
                row["median_per_cent"] = round(
                    100 * float(np.median(times[c][both] / fine[both] - 1)), 1
                )
            for name, limit in (("arrives", np.inf), ("arrives before the median", cut)):
                a = (fine < limit if limit < np.inf else arrived).astype(float)
                b = (times[c] < limit if limit < np.inf else np.isfinite(times[c])).astype(float)
                if a.std() and b.std():
                    r = float(np.corrcoef(a, b)[0, 1])
                    row[f"correlation, {name}"] = round(r, 3)
                    row[f"gain, {name}"] = round(1.0 / max(1.0 - r * r, 1e-3), 1)
            here[f"{c} m against {finest} m"] = row
        out["stations"][str(j + 1)] = here
    return out


DRAWS = 1000
BUDGET = 40
"""Fine members that the money would buy."""


def same_money(
    members: dict[str, dict[int, Any]],
    coarse: str,
    fine: str,
    dearer: float,
    counts: tuple[int, int, int] | None = None,
) -> Any:
    """Root mean square error over `DRAWS` draws of (1) `BUDGET` fine members alone and (2) fewer
    fine ones, each with its coarse twin, and more coarse ones, for the same money. Right is what
    all members of the fine grid say. The correction is of the share that has arrived by a time.
    `counts` gives (1), the pairs and the further coarse ones, without regard to the money."""
    indices = sorted(set(members[coarse]) & set(members[fine]))
    last = {
        c: np.array([m[i][-1] if m[i][-1] is not None else np.inf for i in indices], dtype=float)
        for c, m in members.items()
        if c in (coarse, fine)
    }
    f, c = last[fine], last[coarse]
    grid = np.unique(np.concatenate([f, c]))
    grid = grid[np.isfinite(grid)]
    levels = (0.05, 0.5, 0.95)

    def told(share: Any) -> list[float]:
        share = np.maximum.accumulate(np.clip(share, 0.0, 1.0))
        arrived = float(share[-1])
        where = [min(int(np.searchsorted(share, q * arrived)), len(grid) - 1) for q in levels]
        return [arrived, *(math.log(grid[k]) for k in where)]

    def by(times: Any) -> Any:
        return (times[:, None] <= grid).mean(axis=0)

    right = np.array(told(by(f)))
    rng = np.random.default_rng(20270101)
    alone = BUDGET
    pairs = int(0.6 * BUDGET)
    more = int(BUDGET * dearer - pairs * (dearer + 1.0))
    if counts is not None:
        alone, pairs, more = counts
    off: dict[str, list[Any]] = {"fine alone": [], "coarse alone": [], "fine and coarse": []}
    for _ in range(DRAWS):
        k = rng.integers(0, len(indices), alone)
        off["fine alone"].append(np.array(told(by(f[k]))) - right)
        k, j = rng.integers(0, len(indices), pairs), rng.integers(0, len(indices), more)
        every = np.concatenate([c[k], c[j]])
        off["coarse alone"].append(np.array(told(by(every))) - right)
        off["fine and coarse"].append(np.array(told(by(every) + by(f[k]) - by(c[k]))) - right)
    return {
        "fine_members_alone": alone,
        "pairs": pairs,
        "further_coarse_members": more,
        "a_fine_member_costs_coarse_ones": dearer,
        "error_of": ["chance of arrival, points", *(f"{100 * q:g} % arrival, %" for q in levels)],
        **{
            name: [round(100 * float(x), 1) for x in np.sqrt(np.mean(np.square(v), axis=0))]
            for name, v in off.items()
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--size", type=Path, required=True)
    parser.add_argument("--cost", type=Path)
    parser.add_argument("--options", type=Path)
    parser.add_argument(
        "--out", type=Path, default=REPO / f"reports/runout/cell_size_v{SOLVER_VERSION}.json"
    )
    args = parser.parse_args()
    sizes, cost, tried = read(args.size), read(args.cost), read(args.options)
    failed = [r for r in (*sizes, *tried) if "failed" in r.get("result", {})]
    record = {
        "provenance": "simulated",
        "generated_utc": datetime.now(tz=UTC).isoformat(timespec="seconds"),
        "generated_by": "scripts/runout_cell_report.py",
        "plan": "reports/runout/CELL_SIZE_PLAN.md",
        "solver": f"{SOLVER_NAME} v{SOLVER_VERSION}",
        "solver_code_sha256": solver_code_sha256(),
        "what_it_is": (
            "Arrivals on made-up beds, and costs on a made-up valley with the size of the "
            "corridor. No Langtang arrival or reach was read or computed and no event was run. NOT "
            "r.avaflow. Per cent of the reference arrival; minus is early; null: one of the two "
            "never arrives."
        ),
        "limits": {
            "from": "gate G-grid, section 4 of reports/runout_v2/PREREGISTRATION.md",
            "median": MEDIAN_LIMIT,
            "p90": P90_LIMIT,
            "share_that_disagrees": DISAGREE_LIMIT,
        },
        "runs": len(sizes) + len(cost) + len(tried),
        "runs_that_failed": len(failed),
        "processor_minutes_of_the_arrival_runs": round(sum(r["processor_s"] for r in sizes) / 60),
        "single_faults_stored_per_cent": stored_faults(),
        "valleys_with_several_faults": strips(sizes),
        "data_or_computing": data_error(sizes),
        "valleys_that_cross_the_grid": crossing(sizes),
        "second_look": second_look(sizes, crossing(sizes)),
        "cost": costs(cost, read(args.cost / "other")) if cost else None,
        "options": options(tried, sizes) if tried else None,
    }
    args.out.write_text(json.dumps(record, indent=1, default=dict) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
