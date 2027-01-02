"""The tables of `reports/runout/MEASURED_FLOWS.md`, from the records of `measured_flows_run.py`.

    python scripts/measured_flows_tables.py            # writes the two pages below
    python scripts/measured_flows_tables.py --check    # exit 1 if they differ from the records

It writes `reports/runout/MEASURED_FLOWS_TABLES.md`, and in `reports/runout/MEASURED_FLOWS.md` it
fills each block between `<!-- table:name -->` and `<!-- /table -->`.

It runs no solver and reads nothing but `reports/runout/measured_flows/*.json`. The rules of
agreement are those of `reports/runout/MEASURED_FLOWS_PLAN.md`, sections 4.5, 5 and 6.5.
An AI agent wrote this and no person has reviewed it.
"""

# ruff: noqa: E501  (the headers of the tables are long lines)
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

OUT = Path(__file__).resolve().parents[1] / "reports" / "runout" / "measured_flows"
STATIONS = (2.5, 31.7, 65.4, 80.0, 89.8)


SECTIONS: dict[str, tuple[str, list[str]]] = {}
_current: list[str] = []


def section(key: str, title: str) -> None:
    """Start the table `key`; what `emit` writes goes to it until the next one starts."""
    global _current
    _current = []
    SECTIONS[key] = (title, _current)


def emit(line: str = "") -> None:
    _current.append(line)


def _load(name: str) -> Any:
    return json.loads((OUT / name).read_text(encoding="utf-8"))


def _s(value: float | None, digits: int = 1) -> str:
    return "none" if value is None else f"{value:.{digits}f}"


def _pct(model: float, measured: float) -> str:
    return f"{100.0 * (model - measured) / measured:+.0f} %"


# -- W1 -------------------------------------------------------------------------------------------


def malpasset_runs() -> list[dict[str, Any]]:
    runs = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(OUT.glob("malpasset_*.json"))]
    return sorted(
        runs,
        key=lambda r: (
            r["run"]["grid_turned_degrees"],
            r["run"].get("dry_depth_m", 0.02),
            -r["run"]["xi"],
            -r["run"]["cell_m"],
        ),
    )


def interval_verdict(points: dict[str, Any], to: str, measured: float) -> tuple[float, float, bool]:
    """Model interval of arrivals, interval from arrival at A to highest level, and agreement."""
    low = points[to]["arrival_s"] - points["A"]["arrival_s"]
    high = points[to]["time_of_highest_s"] - points["A"]["arrival_s"]
    return low, high, low - 20.0 <= measured <= high + 20.0


def malpasset() -> None:
    runs = malpasset_runs()
    if not runs:
        return
    measured = runs[0]["measured"]
    section("transformers", "Malpasset: the three transformers")
    emit(
        "| Cells | Friction | Grid | Dry depth | Arrives at A (measured 100 s) | A to B, arrivals"
        " (measured 1,140 s) | the same with 0.5 m | A to B, to highest level | Agrees | A to C,"
        " arrivals (measured 1,320 s) | the same with 0.5 m | A to C, to highest level | Agrees |"
    )
    emit("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for record in runs:
        run = record["run"]
        points = run["points"]
        cells = []
        for to in ("B", "C"):
            want = measured["interval_s"][f"A to {to}"]
            if points[to]["arrival_s"] is None:
                cells += ["never", "none", "none", "no"]
                continue
            low, high, fine = interval_verdict(points, to, want)
            deeper = points[to]["arrival_above_0.5m_s"]
            half = None if deeper is None else deeper - points["A"]["arrival_above_0.5m_s"]
            cells += [
                f"{low:,.0f} s ({_pct(low, want)})",
                "never 0.5 m deep" if half is None else f"{half:,.0f} s ({_pct(half, want)})",
                f"{high:,.0f} s",
                "yes" if fine else "no",
            ]
        emit(
            f"| {run['cell_m']:g} m | K {run['strickler']:g} at {run['at_depth_m']:g} m,"
            f" xi {run['xi']:,.0f} | {'turned 30°' if run['grid_turned_degrees'] else 'as the map'}"
            f" | {run.get('dry_depth_m', 0.02):g} m | {_s(points['A']['arrival_s'], 0)} s"
            f" ({_pct(points['A']['arrival_s'], measured['A_s'])}) | " + " | ".join(cells) + " |"
        )
    section("speed", "Malpasset: arrival after the break at B and C, and the time from B to C")
    emit(
        "| Cells | Friction | Grid | At B by 0.1 m (measured 1,240 s) | At B by 0.5 m"
        " | At C by 0.1 m (measured 1,420 s) | At C by 0.5 m | B to C by 0.1 m (measured 180 s) |"
    )
    emit("|---|---|---|---|---|---|---|---|")
    for record in runs:
        run = record["run"]
        p = run["points"]
        cells = []
        for to, want in (("B", 1240.0), ("C", 1420.0)):
            for key in ("arrival_s", "arrival_above_0.5m_s"):
                got = p[to][key]
                cells.append("never" if got is None else f"{got:,.0f} s ({_pct(got, want)})")
        emit(
            f"| {run['cell_m']:g} m | K {run['strickler']:g} at {run['at_depth_m']:g} m"
            f" | {'turned 30°' if run['grid_turned_degrees'] else 'as the map'} | "
            + " | ".join(cells)
            + f" | {p['C']['arrival_s'] - p['B']['arrival_s']:.0f} s |"
        )
    section("gauges", "Malpasset: highest depth at the nine gauges of the 1:400 model, in metres")
    names = list(measured["highest_depth_m"])
    emit("| Cells | Friction | Grid | " + " | ".join(names) + " | Within 20 % or 1 m |")
    emit("|---|---|---|" + "---|" * (len(names) + 1))
    emit(
        "| **measured** | | | "
        + " | ".join(f"**{measured['highest_depth_m'][n]:g}**" for n in names)
        + " | |"
    )
    for record in runs:
        run = record["run"]
        cells, good = [], 0
        for n in names:
            want = measured["highest_depth_m"][n]
            got = run["points"][n]["highest_depth_m"]
            fine = abs(got - want) <= max(0.2 * want, 1.0)
            good += fine
            cells.append(f"{got:.1f}" if fine else f"*{got:.1f}*")
        emit(
            f"| {run['cell_m']:g} m | K {run['strickler']:g} at {run['at_depth_m']:g} m"
            f" | {'turned 30°' if run['grid_turned_degrees'] else 'as the map'} | "
            + " | ".join(cells)
            + f" | {good} of {len(names)} |"
        )
    section(
        "gauge_levels",
        "Malpasset, not in the plan: highest water level at the gauges, model less measured, in metres",
    )
    emit("| Cells | Friction | Grid | " + " | ".join(names) + " |")
    emit("|---|---|---|" + "---|" * len(names))
    first = runs[0]["run"]["points"]
    emit(
        "| **measured level: published depth and the mesh's ground** | | | "
        + " | ".join(
            f"**{measured['highest_depth_m'][n] + first[n]['mesh_ground_m']:.1f}**" for n in names
        )
        + " |"
    )
    for record in runs:
        run = record["run"]
        cells = []
        for n in names:
            point = run["points"][n]
            want = measured["highest_depth_m"][n] + point["mesh_ground_m"]
            cells.append(f"{point['highest_depth_m'] + point['cell_ground_m'] - want:+.1f}")
        emit(
            f"| {run['cell_m']:g} m | K {run['strickler']:g} at {run['at_depth_m']:g} m"
            f" | {'turned 30°' if run['grid_turned_degrees'] else 'as the map'} | "
            + " | ".join(cells)
            + " |"
        )
    section("ground", "Malpasset: the ground under each point, cell against mesh, in metres")
    emit("| Cells | Grid | " + " | ".join(["A", "B", "C", *names]) + " |")
    emit("|---|---|" + "---|" * (len(names) + 3))
    seen = set()
    for record in runs:
        run = record["run"]
        key = (run["cell_m"], run["grid_turned_degrees"])
        if key in seen:
            continue
        seen.add(key)
        if len(seen) == 1:
            emit(
                "| mesh | | "
                + " | ".join(
                    f"{run['points'][n]['mesh_ground_m']:.1f}" for n in ["A", "B", "C", *names]
                )
                + " |"
            )
        emit(
            f"| {run['cell_m']:g} m | {'turned 30°' if run['grid_turned_degrees'] else 'as the map'} | "
            + " | ".join(
                f"{run['points'][n]['cell_ground_m']:.1f}" for n in ["A", "B", "C", *names]
            )
            + " |"
        )
    section("cost", "Malpasset: what each run cost")
    emit(
        "| Cells | Friction | Grid | Cells in the valley | Steps | Seconds of computing | Mass error | Reservoir, million m³ |"
    )
    emit("|---|---|---|---|---|---|---|---|")
    for record in runs:
        run = record["run"]
        emit(
            f"| {run['cell_m']:g} m | K {run['strickler']:g} at {run['at_depth_m']:g} m"
            f" | {'turned 30°' if run['grid_turned_degrees'] else 'as the map'} | {run['cells']:,}"
            f" | {run['steps']:,} | {run['wall_s']:,.0f} | {run['mass_error_relative']:.1e}"
            f" | {run['reservoir_volume_m3'] / 1e6:.2f} |"
        )


# -- W2 -------------------------------------------------------------------------------------------


def laboratory() -> None:
    record = _load("laboratory.json")
    measured = record["measured"]
    want = measured["front_speed_m_s"]
    section("front", "Laboratory dam break: front speed over four stretches of 1 m, in m/s")
    emit("| Run | Cells | Dry depth | 0 to 1 m | 1 to 2 m | 2 to 3 m | 3 to 4 m | Within 10 % |")
    emit("|---|---|---|---|---|---|---|---|")
    emit("| **measured** | | | " + " | ".join(f"**{v:g}**" for v in want) + " | |")
    emit(
        f"| Ritter, no friction, no cells | | | {record['ritter_front_m_s']:.2f} | same | same | same | 0 of 4 |"
    )

    def row(label: str, run: dict[str, Any]) -> None:
        got = run["front_speed_m_s_above_2mm"]
        fine = [abs(g - w) <= 0.1 * w for g, w in zip(got, want, strict=True)]
        emit(
            f"| {label} | {run['cell_m'] * 100:g} cm | {run['dry_depth_m'] * 1000:g} mm | "
            + " | ".join(
                f"{g:.2f}" if ok else f"*{g:.2f}*" for g, ok in zip(got, fine, strict=True)
            )
            + f" | {sum(fine)} of 4 |"
        )

    for run in record["runs"]:
        row(
            "no friction to speak of (xi 1,000,000)" if run["xi"] > 1e5 else f"xi {run['xi']:,.0f}",
            run,
        )
    for run in record["scale_check_100_times_larger"]:
        label = "no friction" if run["xi"] > 1e5 else f"xi {run['xi']:,.0f}"
        row(f"{label}, everything 100 times larger, speed divided by 10", run)
    for run in record["not_in_the_plan_thinner_dry_depth"]:
        row("not in the plan: no friction, thinner dry depth", run)

    section("levels", "Laboratory dam break: water level at 20 places and 15 times (300 values)")
    emit(
        "| Run | Cells | Within 5 mm or 10 %, all times | The same up to 2 s | Up to 2 s, only where the measured level has left its first value | Root mean square difference | Largest difference |"
    )
    emit("|---|---|---|---|---|---|---|")
    times = measured["times_s"]
    for run in record["runs"]:
        good = early = count_early = moved = count_moved = 0
        squares = 0.0
        worst = 0.0
        for k in range(len(measured["places_m"])):
            for j, when in enumerate(times):
                m = measured["levels_m"][k][j]
                d = run["levels_m"][k][j] - m
                fine = abs(d) <= max(0.005, 0.1 * m)
                good += fine
                squares += d * d
                worst = max(worst, abs(d))
                if when <= 2.0:
                    count_early += 1
                    early += fine
                    if m != measured["levels_m"][k][0]:
                        count_moved += 1
                        moved += fine
        n = len(times) * len(measured["places_m"])
        label = "no friction to speak of" if run["xi"] > 1e5 else f"xi {run['xi']:,.0f}"
        emit(
            f"| {label} | {run['cell_m'] * 100:g} cm | {good} of {n} | {early} of {count_early}"
            f" | {moved} of {count_moved} | {100 * (squares / n) ** 0.5:.1f} cm | {100 * worst:.1f} cm |"
        )


# -- D1 -------------------------------------------------------------------------------------------


def flume_errors(measured: dict[str, Any], rule: str) -> dict[float, list[float | None]]:
    """Half the gate's opening time plus half the spread among days of one volume, per station."""
    out: dict[float, list[float | None]] = {}
    for volume in (8.0, 10.0):
        days = [d for d in measured.values() if d["volume_m3"] == volume]
        gate = 0.5 * max(d["gate_open_s"] for d in days)
        errors: list[float | None] = []
        for k in range(len(STATIONS)):
            got = [d[rule][k] for d in days if d[rule][k] is not None]
            errors.append(max(0.1, gate + 0.5 * (max(got) - min(got))) if got else None)
        out[volume] = errors
    return out


def _label(run: dict[str, Any]) -> str:
    text: str = run["friction"].replace("fitted in the ", "of the ")
    return text.split(" with ")[0]


def flume(name: str = "flume.json", brief: bool = False) -> None:
    if not (OUT / name).exists():
        return
    record = _load(name)
    measured = record["measured"]
    rule = record.get("measured_arrival_used", "arrival_s")
    errors = flume_errors(measured, rule)
    title = "Flume" if not brief else "Flume, fitted and judged by the rule of the plan"
    tag = "_plan_rule" if brief else ""
    if not brief:
        section("flume_measured", "Flume: what was measured")
        emit(
            "| Day | Volume | Gate open after | "
            + " | ".join(f"Arrival at {p:g} m" for p in STATIONS)
            + " | "
            + " | ".join(f"Highest at {p:g} m" for p in STATIONS)
            + " |"
        )
        emit("|---|---|---|" + "---|" * 10)
        for day, d in measured.items():
            emit(
                f"| {day.replace('_', '-')} | {d['volume_m3']:g} m³ | {d['gate_open_s']:.2f} s | "
                + " | ".join(f"{_s(a, 2)} s" if a is not None else "none" for a in d["arrival_s"])
                + " | "
                + " | ".join(
                    "none" if h is None else f"{100 * h:.0f} cm" for h in d["highest_thickness_m"]
                )
                + " |"
            )
        for volume in (8.0, 10.0):
            emit(
                f"| error allowed, {volume:g} m³ | | | "
                + " | ".join("none" if e is None else f"± {e:.2f} s" for e in errors[volume])
                + " | | | | | |"
            )
        section(
            "flume_measured_plan_rule",
            "Flume: the arrival by the rule of the plan (above 2 cm for 0.05 s)",
        )
        other = flume_errors(measured, "arrival_by_the_rule_of_the_plan_s")
        emit("| Day | " + " | ".join(f"{p:g} m" for p in STATIONS) + " |")
        emit("|---|---|---|---|---|---|")
        for day, d in measured.items():
            emit(
                f"| {day.replace('_', '-')} | "
                + " | ".join(f"{_s(a, 2)}" for a in d["arrival_by_the_rule_of_the_plan_s"])
                + " |"
            )
        for volume in (8.0, 10.0):
            emit(
                f"| error allowed, {volume:g} m³ | "
                + " | ".join("none" if e is None else f"± {e:.2f} s" for e in other[volume])
                + " |"
            )

    section("flume_fit" + tag, f"{title}: the fit")
    emit("| Reading | mu | xi | Left over at 31.7 and 65.4 m | Runs of the search |")
    emit("|---|---|---|---|---|")
    for reading, fit in record["fits"].items():
        emit(
            f"| {reading} | {fit['mu']} | {fit['xi']:,.0f} | {fit['left_over_s'][0]:+.3f} s,"
            f" {fit['left_over_s'][1]:+.3f} s | {fit['runs']} |"
        )

    all_runs = (
        [(r, "") for r in record["runs"]]
        + [
            (r, ", dry 1 mm, not in the plan")
            for r in record.get("not_in_the_plan_thinner_dry_depth", [])
        ]
        + [
            (r, ", channel ends at 82.5 m, not in the plan")
            for r in record.get("not_in_the_plan_channel_ends_at_82.5_m", [])
        ]
    )
    judged_runs = list(all_runs)
    for volume in (8.0, 10.0):  # no model at all: how far does one flow foretell the others?
        judged_runs.append(
            (
                {
                    "friction": "no model: the measured times of 14 June as the prediction",
                    "reading": "none",
                    "cell_m": 0.0,
                    "volume_m3": volume,
                    "arrival_s": measured["2016_06_14"][rule],
                },
                "",
            )
        )
    if not brief:
        section("flume_arrivals", "Flume: model arrivals, and model less measured on each day")
        emit(
            "| Friction | Reading | Cells | Volume | Day | "
            + " | ".join(f"{p:g} m" for p in STATIONS)
            + " | Judged arrivals that agree |"
        )
        emit("|---|---|---|---|---|---|---|---|---|---|---|")
    totals: dict[tuple[str, str, str], list[int]] = {}
    by_station: dict[tuple[str, str, str], list[list[int]]] = {}
    for run, extra in judged_runs:
        cell = f"{run['cell_m']:g} m{extra}" if run["cell_m"] else "none"
        head = f"| {_label(run)} | {run['reading']} | {cell} | {run['volume_m3']:g} m³ |"
        if not brief:
            emit(
                head + " model | " + " | ".join(f"{_s(a, 2)} s" for a in run["arrival_s"]) + " | |"
            )
        key = (_label(run), run["reading"], cell)
        totals.setdefault(key, [0, 0])
        by_station.setdefault(key, [[0, 0] for _ in STATIONS])
        for day, d in measured.items():
            if d["volume_m3"] != run["volume_m3"]:
                continue
            if run["reading"] == "none" and day == "2016_06_14":
                continue
            cells, good, judged = [], 0, 0
            for k in range(len(STATIONS)):
                got, want, err = run["arrival_s"][k], d[rule][k], errors[run["volume_m3"]][k]
                fitted = day == "2016_06_14" and k in (1, 2)
                if want is None and got is None:
                    text, fine = "neither arrives", True
                elif want is None:
                    text, fine = "model arrives, flow did not", False
                    if d["highest_thickness_m"][k] is None:
                        text = "no sensor"
                elif got is None:
                    text, fine = "flow arrived, model does not", False
                else:
                    assert err is not None
                    fine = abs(got - want) <= err
                    text = f"{got - want:+.2f} s" if fine else f"*{got - want:+.2f} s*"
                if fitted:
                    text += " (fitted)"
                elif k > 0:
                    judged += 1
                    good += fine
                    by_station[key][k][0] += fine
                    by_station[key][k][1] += 1
                cells.append(text)
            totals[key][0] += good
            totals[key][1] += judged
            if not brief:
                emit(
                    head
                    + f" {day.replace('_', '-')} | "
                    + " | ".join(cells)
                    + f" | {good} of {judged} |"
                )
    section(
        "flume_counts" + tag,
        f"{title}: judged arrivals that agree, all days of the run's volumes together",
    )
    emit(
        "| Friction | Reading | Cells | "
        + " | ".join(f"{p:g} m" for p in STATIONS[1:])
        + " | All |"
    )
    emit("|---|---|---|---|---|---|---|---|")
    for key, (good, judged) in totals.items():
        emit(
            f"| {key[0]} | {key[1]} | {key[2]} | "
            + " | ".join(f"{g} of {n}" for g, n in by_station[key][1:])
            + f" | {good} of {judged} |"
        )
    if brief:
        return

    section(
        "flume_thickness", "Flume: highest thickness at right angles to the bed, in centimetres"
    )
    emit(
        "| Friction | Reading | Cells | Volume | "
        + " | ".join(f"{p:g} m" for p in STATIONS)
        + " | Deposit reaches | Left by the outlet |"
    )
    emit("|---|---|---|---|---|---|---|---|---|---|---|")
    for volume in (8.0, 10.0):
        days = [d for d in measured.values() if d["volume_m3"] == volume]
        spans = []
        for k in range(len(STATIONS)):
            got = [
                d["highest_thickness_m"][k] for d in days if d["highest_thickness_m"][k] is not None
            ]
            spans.append((min(got), max(got), sum(got) / len(got)))
        emit(
            f"| **measured, lowest to highest day** | | | {volume:g} m³ | "
            + " | ".join(f"**{100 * lo:.0f} to {100 * hi:.0f}**" for lo, hi, _ in spans)
            + " | see the text | none |"
        )
        for run, extra in all_runs:
            if run["volume_m3"] != volume:
                continue
            cells = []
            for h, (lo, hi, mean) in zip(run["highest_thickness_m"], spans, strict=True):
                fine = lo <= h <= hi or abs(h - mean) <= 0.3 * mean
                cells.append(f"{100 * h:.0f}" if fine else f"*{100 * h:.0f}*")
            emit(
                f"| {_label(run)} | {run['reading']} | {run['cell_m']:g} m{extra} | {volume:g} m³ | "
                + " | ".join(cells)
                + f" | {run['deposit_reaches_bed_distance_m']:.1f} m"
                f" | {run['left_by_the_outlet_m3']:.1f} m³ |"
            )


def tradeoff() -> None:
    name = "flume_tradeoff_not_in_the_plan.json"
    if not (OUT / name).exists():
        return
    record = _load(name)
    want = record["measured_2016_06_14_arrival_s"]
    section("tradeoff", "Flume, not in the plan: mu held, xi fitted to the arrival at 65.4 m")
    emit(
        "| Reading | mu | xi | Arrival at 31.7 m (measured "
        f"{want[1]:.2f} s) | at 65.4 m (fitted, {want[2]:.2f} s) | at 80 m | at 89.8 m, 8 m³"
        " | at 89.8 m, 10 m³ | Deposit reaches, 8 m³ | 10 m³ | Left by the outlet, 8 m³ | 10 m³ |"
    )
    emit("|---|---|---|---|---|---|---|---|---|---|---|---|")
    runs = record["runs"]
    for small in runs:
        if small.get("xi") is None:
            emit(f"| {small['reading']} | {small['mu']:g} | none fits | | | | | | | | | |")
            continue
        if small["volume_m3"] != 8.0:
            continue
        large = next(
            r
            for r in runs
            if r.get("xi") == small["xi"]
            and r["reading"] == small["reading"]
            and r["mu"] == small["mu"]
            and r["volume_m3"] == 10.0
        )
        a, b = small["arrival_s"], large["arrival_s"]
        emit(
            f"| {small['reading']} | {small['mu']:g} | {small['xi']:,.0f} | {a[1]:.2f} s"
            f" | {a[2]:.2f} s | {a[3]:.2f} s | {_s(a[4], 2)} s | {_s(b[4], 2)} s"
            f" | {small['deposit_reaches_bed_distance_m']:.1f} m"
            f" | {large['deposit_reaches_bed_distance_m']:.1f} m"
            f" | {small['left_by_the_outlet_m3']:.1f} m³ | {large['left_by_the_outlet_m3']:.1f} m³ |"
        )


OPEN, CLOSE = "<!-- table:{} -->", "<!-- /table -->"


def build() -> None:
    SECTIONS.clear()
    malpasset()
    laboratory()
    flume()
    tradeoff()
    flume("flume_by_the_rule_of_the_plan.json", brief=True)


def whole() -> str:
    """Every table under its heading: `MEASURED_FLOWS_TABLES.md`."""
    build()
    out = [
        "# Solver 0.7.0 against three measured flows: every table",
        "",
        "Written by `scripts/measured_flows_tables.py` from the records in `measured_flows/`; do"
        " not edit it by hand. What the tables mean is in `MEASURED_FLOWS.md`. Values in italics"
        " are outside the plan's bound of agreement. Written by an AI agent; no person has"
        " reviewed it. **Nothing here shows that the solver is validated.** The solver is"
        " `serac-swe-voellmy` v0.7.0; it is **NOT r.avaflow**. The stored ensemble is from solver"
        " v0.2.0 and plays no part here.",
    ]
    for title, lines in SECTIONS.values():
        out += ["", f"## {title}", "", *lines]
    return "\n".join(out) + "\n"


def filled(page: str) -> str:
    """`page` with each block between `<!-- table:key -->` and `<!-- /table -->` written anew."""
    build()
    out: list[str] = []
    skipping = False
    for line in page.split("\n"):
        if skipping:
            if line.strip() == CLOSE:
                skipping = False
                out.append(line)
            continue
        out.append(line)
        for key, (_, lines) in SECTIONS.items():
            if line.strip() == OPEN.format(key):
                out += lines
                skipping = True
    return "\n".join(out)


def main(argv: list[str]) -> int:
    report = OUT.parent / "MEASURED_FLOWS.md"
    tables = OUT.parent / "MEASURED_FLOWS_TABLES.md"
    wanted = {tables: whole(), report: filled(report.read_text(encoding="utf-8"))}
    for path, text in wanted.items():
        if "--check" in argv:
            if not path.exists() or path.read_text(encoding="utf-8") != text:
                sys.stderr.write(f"{path.name} is not what the records give\n")
                return 1
        else:
            path.write_text(text, encoding="utf-8")
            sys.stdout.write(f"wrote {path.name}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
