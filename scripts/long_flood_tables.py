"""The tables of `reports/runout/LONG_FLOOD.md`, from the records of `long_flood_run.py`.

    python scripts/long_flood_tables.py            # writes the two pages below
    python scripts/long_flood_tables.py --check    # exit 1 if they differ from the records

It writes `reports/runout/LONG_FLOOD_TABLES.md`, and in `reports/runout/LONG_FLOOD.md` it fills each
block between `<!-- table:name -->` and `<!-- /table -->`.

It runs no solver. It reads `reports/runout/long_flood/*.json` and the measurements in
`data/fixtures/long_flood/teton_1976.json`. The rules are those of `LONG_FLOOD_PLAN.md`, section 6,
and the predictions those of section 7. An AI agent wrote this and no person has reviewed it.
"""

# ruff: noqa: E501  (the headers of the tables are long lines)
from __future__ import annotations

import itertools
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]
OUT = REPO / "reports" / "runout" / "long_flood"
DATA = REPO / "data" / "fixtures" / "long_flood" / "teton_1976.json"
FOOT = 0.3048
CUBIC_FOOT = FOOT**3
DATUM_SHIFT_M = 1.07
"""NAVD 88 less the datum of 1929 along the path: NOAA's converter gives 1.02 to 1.10 m."""
ALLOWED_H = {
    "canyon": 0.1,
    "teton": 0.25,
    "sugar_city": 0.5,
    "rexburg": 0.85,
    "henrys_fork": 0.5,
    "menan": 0.5,
    "roberts": 1.0,
    "idaho_falls": 0.5,
    "shelley": 0.5,
    "blackfoot": 0.5,
}
"""The error of each measured arrival: section 4 of the plan."""
NAMES = {
    "canyon": "Teton Canyon",
    "teton": "Town of Teton",
    "sugar_city": "Sugar City",
    "rexburg": "Rexburg",
    "henrys_fork": "Henrys Fork near Rexburg",
    "menan": "Menan Bridge",
    "roberts": "Roberts",
    "idaho_falls": "Idaho Falls",
    "shelley": "near Shelley",
    "blackfoot": "near Blackfoot",
    "above_idaho_falls": "Above Idaho Falls",
}
ORDER = ("middle", "rough", "smooth", "early", "record", "unfilled", "river")

SECTIONS: dict[str, tuple[str, list[str]]] = {}
_current: list[str] = []


def section(key: str, title: str) -> None:
    """Start the table `key`; what `emit` writes goes to it until the next one starts."""
    global _current
    _current = []
    SECTIONS[key] = (title, _current)


def emit(line: str = "") -> None:
    _current.append(line)


def row(*cells: str) -> None:
    emit("| " + " | ".join(cells) + " |")


def head(*cells: str) -> None:
    row(*cells)
    emit("|" + "---|" * len(cells))


Record = dict[str, Any]


def measured() -> Record:
    out: Record = json.loads(DATA.read_text(encoding="utf-8"))
    return out


def runs(cell: int) -> dict[str, Record]:
    found = {
        name: json.loads((OUT / f"{cell}m_{name}.json").read_text(encoding="utf-8"))
        for name in ORDER
        if (OUT / f"{cell}m_{name}.json").exists()
    }
    return found


def hours(data: Record, when: str) -> float:
    start = datetime.fromisoformat(data["breach"])
    return (datetime.fromisoformat(when) - start).total_seconds() / 3600.0


def arrivals(data: Record) -> dict[str, float]:
    return {a["id"]: hours(data, a["time"]) for a in data["arrivals"] if a["id"] in ALLOWED_H}


def came(run: Record, place: str, depth: str = "0.1", which: str = "first_h") -> float | None:
    value: float | None = run["places"][place][f"by_{depth}m"][which]
    return value


def dagger(run: Record, place: str, depth: str = "0.1") -> str:
    """A mark for an arrival that comes before the one at the place upstream: not the flood."""
    places = list(ALLOWED_H)
    at = places.index(place)
    now = came(run, place, depth)
    above = came(run, places[at - 1], depth) if at else None
    return " †" if now is not None and above is not None and now < above else ""


def error(model: float | None, truth: float, allowed: float | None = None) -> str:
    """`+1.2 h, +34 %`, in italics when it is outside what the measurement allows."""
    if model is None:
        return "*not reached*"
    text = f"{model - truth:+.2f} h, {100.0 * (model - truth) / truth:+.0f} %"
    return f"*{text}*" if allowed is not None and abs(model - truth) > allowed else text


def percent(model: float | None, truth: float) -> float | None:
    return None if model is None else 100.0 * (model - truth) / truth


def gauge_rise(data: Record, gauge: str, rise_m: float) -> float:
    """Hours after the breach when the gauge had risen by `rise_m`, by straight lines.

    The level before the flood is the last reading before the arrival that the report prints."""
    table = [(hours(data, t), ft * FOOT) for t, ft, _ in data["gauges"][gauge]]
    printed = arrivals(data)[gauge]
    before = [level for t, level in table if t < printed]
    # near Shelley the reading at 1:30 already shows the rise, so the one at midnight is meant
    base = min(before[-2:])
    for (t0, a), (t1, b) in itertools.pairwise(table):
        if t1 > hours(data, "1976-06-06T00:00") and a < base + rise_m <= b:
            return t0 + (base + rise_m - a) / (b - a) * (t1 - t0)
    raise ValueError(f"{gauge} never rose by {rise_m} m")


def arrival_tables(data: Record) -> None:
    truth = arrivals(data)
    miles = {a["id"]: a["mile"] for a in data["arrivals"]}
    for cell in (120, 60):
        have = runs(cell)
        section(f"arrivals_{cell}", f"Arrivals, cells of {cell} m, a rise of 0.1 m")
        head("Place", "Miles", "Measured, h", "Error allowed", *have)
        for place, when in truth.items():
            row(
                NAMES[place],
                f"{miles[place]:g}",
                f"{when:.2f}",
                f"{ALLOWED_H[place]:g} h",
                *(
                    error(came(r, place), when, ALLOWED_H[place]) + dagger(r, place)
                    for r in have.values()
                ),
            )
        counts = []
        for r in have.values():
            pairs = [(came(r, p), w, ALLOWED_H[p]) for p, w in truth.items()]
            good = sum(m is not None and abs(m - w) <= a for m, w, a in pairs)
            counts.append(f"{good} of {len(pairs)}")
        row("**Within the error allowed**", "", "", "", *counts)
        section(f"depths_{cell}", f"The same runs by other rules of arrival, cells of {cell} m")
        kept = [n for n in ("middle", "river") if n in have]
        head(
            "Place",
            "Measured, h",
            *(
                f"{n}: {what}"
                for n in kept
                for what in ("0.1 m, first cell", "0.1 m, median", "0.5 m, first cell")
            ),
        )
        for place, when in truth.items():
            cells = []
            for n in kept:
                for depth, which in (("0.1", "first_h"), ("0.1", "median_h"), ("0.5", "first_h")):
                    value = came(have[n], place, depth, which)
                    cells.append("not reached" if value is None else f"{value:.2f}")
            row(NAMES[place], f"{when:.2f}", *cells)


def clocks(data: Record) -> None:
    section("clocks", "If the two gauges ran on standard time: one hour later, rise of 0.1 m")
    have = {f"{n}, {c} m": r for c in (120, 60) for n, r in runs(c).items()}
    truth = arrivals(data)
    head(
        "Run",
        *(
            f"{NAMES[g]}, {what}"
            for g in ("shelley", "blackfoot")
            for what in ("as printed", "one hour later")
        ),
    )
    for key, r in have.items():
        row(
            key,
            *(
                error(came(r, g), truth[g] + shift, ALLOWED_H[g]) + dagger(r, g)
                for g in ("shelley", "blackfoot")
                for shift in (0.0, 1.0)
            ),
        )


def outflow(data: Record) -> None:
    """The three inflows against the reservoir's own record: rebuilt from the curves in the runs."""
    section("outflow", "Water out of the reservoir, thousands of acre-feet")
    import importlib.util

    spec = importlib.util.spec_from_file_location("_flood", REPO / "scripts" / "long_flood_run.py")
    assert spec is not None and spec.loader is not None
    program = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = program
    spec.loader.exec_module(program)
    curves = {name: program.flood(name) for name in ("middle", "early", "record")}
    head("Until", "Measured from the stages", *curves)
    total = 0
    for when, _, out in data["reservoir"]["stages"][1:]:
        total += out
        seconds = 3600.0 * hours(data, when)
        row(
            when[-5:],
            f"{total / 1e3:.0f}",
            *(f"{g.volume_until(seconds) / program.ACRE_FOOT / 1e3:.0f}" for g in curves.values()),
        )


def steady(data: Record) -> None:
    section("steady", "The river before the flood: m³/s across each line, hours after 11:57")
    lines = ("above_idaho_falls", "shelley", "blackfoot")
    spans = ((0.0, 1.0), (8.0, 9.0))
    head("Run", "Let in", *(f"{NAMES[p]}, {a:g} to {b:g} h" for p in lines for a, b in spans))
    let_in = data["river_before_the_flood_ft3_s"]["shelley"] * CUBIC_FOOT
    for cell in (120, 60):
        r = runs(cell).get("river")
        if r is None or "passed_m3" not in r:
            continue
        columns, rows = r["passed_m3"]["columns"], r["passed_m3"]["rows"]

        def rate(line: str, a: float, b: float, rows: Any = rows, columns: Any = columns) -> float:
            """Mean discharge between the first samples at or after `a` and `b` hours."""
            first, last = (next(x for x in rows if x[0] >= t) for t in (a, b))
            i = columns.index(line)
            return float((last[i] - first[i]) / (3600.0 * (last[0] - first[0])))

        row(
            f"river, {cell} m",
            f"{let_in:.0f}",
            *(f"{rate(p, a, b):.0f}" for p in lines for a, b in spans),
        )


def reaches(data: Record) -> None:
    truth = list(arrivals(data).items())
    section("reaches", "Time of the front from place to place: model over measurement")
    have = {f"{n}, {c} m": r for c in (120, 60) for n, r in runs(c).items() if n in ORDER}
    have = {k: r for k, r in have.items() if k.startswith(("middle", "river", "record"))}
    head("Reach", "Measured, h", *have)
    before, start = "the dam", 0.0
    previous: dict[str, float | None] = dict.fromkeys(have, 0.0)
    for place, when in truth:
        cells = []
        for key, r in have.items():
            now, last = came(r, place), previous[key]
            cells.append(
                "not reached"
                if now is None or last is None
                else f"{(now - last) / (when - start):.2f}{dagger(r, place)}"
            )
            previous[key] = now
        row(f"{before} to {NAMES[place]}", f"{when - start:.2f}", *cells)
        before, start = NAMES[place], when


def gauges(data: Record) -> None:
    section("gauges", "The two gauges: hours until the river had risen by so much")
    have = {
        f"{n}, {c} m": r for c in (120, 60) for n, r in runs(c).items() if n in ("middle", "river")
    }
    head("Gauge", "Rise", "Measured, h", *have)
    for gauge in ("shelley", "blackfoot"):
        for depth in ("0.1", "0.5"):
            when = gauge_rise(data, gauge, float(depth))
            row(
                NAMES[gauge],
                f"{depth} m",
                f"{when:.2f}",
                *(
                    error(came(r, gauge, depth), when, ALLOWED_H[gauge]) + dagger(r, gauge, depth)
                    for r in have.values()
                ),
            )


def peaks(data: Record) -> None:
    section("peaks", "Largest discharge, thousands of m³/s, and when")
    have = {f"{n}, {c} m": r for c in (120, 60) for n, r in runs(c).items()}
    places = {p["id"]: p for p in data["peaks"]}
    head("Run", *(NAMES[p] for p in places))

    def span(p: Record) -> str:
        a, b = hours(data, p["from"]), hours(data, p["to"])
        when = f"{a:.1f} h" if a == b else f"{a:.1f} to {b:.1f} h"
        return f"{p['ft3_s'] * CUBIC_FOOT / 1e3:.2f} at {when}"

    row("**Measured**", *(span(p) for p in places.values()))
    for key, r in have.items():
        cells = []
        for p in places:
            q, t = r["peaks"][p]["m3_s"], r["peaks"][p]["h"]
            late = t > r["run"]["simulated_h"] - 1.0
            # by the momentum along a line, and in the first runs on lines that were too short
            old = "passed_m3" not in r
            short = (
                "over " if "lines" not in r and p in ("canyon", "shelley") else "~" if old else ""
            )
            cells.append(f"{short}{q / 1e3:.2f} at {t:.1f} h" + (" (still rising)" if late else ""))
        row(key, *cells)


def high_water(data: Record) -> None:
    section("high_water", "High water at the surveyed cross-sections, model less the marks, m")
    have = {f"{n}, {c} m": r for c in (120, 60) for n, r in runs(c).items()}
    have = {k: r for k, r in have.items() if not k.startswith(("early", "unfilled"))}
    marks = {
        x["no"]: (x["mile"], sum(x["marks"]) / 2 * FOOT + DATUM_SHIFT_M, x["ground"] * FOOT)
        for x in data["cross_sections"]["rows"]
        if x["at"] is not None
    }
    today = {x["no"]: x["ground_m"] for r in have.values() for x in r["cross_sections"]}
    head("Section", "Mile", "Depth of 1976 by marks less ground", "Ground today less 1976", *have)
    for no, (mile, mark, ground) in marks.items():
        if no not in today:
            continue
        cells = []
        for r in have.values():
            found = [x["level_m"] for x in r["cross_sections"] if x["no"] == no]
            if not found:
                cells.append("not taken")
            else:
                cells.append("dry" if found[0] is None else f"{found[0] - mark:+.1f}")
        row(
            str(no),
            f"{mile:g}",
            f"{mark - DATUM_SHIFT_M - ground:.1f}",
            f"{today[no] - ground - DATUM_SHIFT_M:+.1f}",
            *cells,
        )


def near_marks(data: Record, r: Record) -> tuple[int, int]:
    marks = {
        x["no"]: sum(x["marks"]) / 2 * FOOT + DATUM_SHIFT_M
        for x in data["cross_sections"]["rows"]
        if x["at"] is not None
    }
    levels = [(x["level_m"], marks[x["no"]]) for x in r["cross_sections"] if x["no"] in marks]
    return sum(v is not None and abs(v - m) <= 1.0 for v, m in levels), len(levels)


def what_ran() -> None:
    section("runs", "The runs")
    head(
        "Run", "xi, m/s²", "Peak let in, m³/s", "Hours", "Steps", "Minutes of computing",
        "Let in, million m³", "Left by the outlet", "Lost or gained (relative)", "Flooded, km²",
        "Wet at the closed edge, km²",
    )  # fmt: skip
    for cell in (120, 60):
        for name, r in runs(cell).items():
            f = r["run"]
            row(
                f"{name}, {cell} m",
                f"{r['friction']['xi']:g}",
                f"{r['inflow']['peak_m3_s']:,}",
                f"{f['simulated_h']:g}",
                f"{f['steps']:,}",
                f"{(f['wall_s'] + r.get('river_before', {}).get('wall_s', 0)) / 60:.0f}",
                f"{f['inflow_m3'] / 1e6:.1f}",
                f"{f['left_by_the_outlet_m3'] / 1e6:.1f}",
                f"{f['mass_error_relative']:.0e}",
                f"{r['flooded_km2']:g}",
                f"{r['at_the_closed_edge_km2']:g}",
            )


def predictions(data: Record) -> None:
    """Section 7 of the plan, judged from the records: on 60 m where there is a run, and on 120 m."""
    truth = arrivals(data)
    section("predictions", "The predictions of the plan")
    head("", "Prediction", "At 120 m", "At 60 m")
    sizes = {c: runs(c) for c in (120, 60)}

    def off(c: int, name: str, place: str) -> float | None:
        r = sizes[c].get(name)
        return None if r is None else percent(came(r, place), truth[place])

    def verdict(good: bool | None, text: str) -> str:
        return "no run" if good is None else f"{'right' if good else '**wrong**'}: {text}"

    def span(c: int, names: tuple[str, ...], place: str) -> float | None:
        values = [off(c, n, place) for n in names]
        known = [v for v in values if v is not None]
        return max(known) - min(known) if len(known) == len(names) else None

    def show(v: float | None) -> str:
        return "not reached" if v is None else f"{v:+.0f} %"

    def l1(c: int) -> str:
        v = came(sizes[c]["middle"], "canyon")
        d = None if v is None else v - truth["canyon"]
        return verdict(
            d is not None and 0 <= d <= 0.1, "not reached" if d is None else f"{d:+.2f} h"
        )

    def l2(c: int) -> str:
        v = came(sizes[c]["middle"], "rexburg")
        d = None if v is None else v - truth["rexburg"]
        return verdict(
            d is not None and abs(d) <= 0.5, "not reached" if d is None else f"{d:+.2f} h"
        )

    def l3(c: int) -> str:
        late = []
        for p in ("menan", "roberts", "idaho_falls", "shelley", "blackfoot"):
            v = came(sizes[c]["middle"], p)
            late.append(None if v is None else v - truth[p])
        known = [v for v in late if v is not None]
        good = len(known) == 5 and known[0] > 0 and all(b > a for a, b in itertools.pairwise(known))
        return verdict(
            good, ", ".join("not reached" if v is None else f"{v:+.1f}" for v in late) + " h"
        )

    def l4(c: int) -> str:
        a, b = off(c, "middle", "shelley"), off(c, "middle", "blackfoot")
        good = a is not None and b is not None and 20 <= a <= 60 and 30 <= b <= 80
        return verdict(good, f"{show(a)} and {show(b)}{dagger(sizes[c]['middle'], 'blackfoot')}")

    def l5(c: int) -> str:
        if "river" not in sizes[c]:
            return "no run"
        a, b = off(c, "river", "shelley"), off(c, "river", "blackfoot")
        good = a is not None and b is not None and abs(a) <= 25 and abs(b) <= 25
        return verdict(good, f"{show(a)} and {show(b)}{dagger(sizes[c]['river'], 'blackfoot')}")

    def l6(c: int) -> str:
        names = ("rough", "smooth")
        v = span(c, names, "blackfoot")
        if v is None and all(n in sizes[c] for n in names):
            return "undecided: not reached in one of them"
        return verdict(None if v is None else v >= 30, f"{v:.0f} points" if v is not None else "")

    def l7(c: int) -> str:
        names = ("middle", "early", "record")
        a, b = span(c, names, "teton"), span(c, names, "shelley")
        if a is None or b is None:
            return "no run"
        return verdict(a > 30 and b < 10, f"{a:.0f} and {b:.0f} points")

    def l8() -> str:
        a, b = (came(sizes[c]["middle"], "shelley") for c in (120, 60))
        if a is None or b is None:
            return "not reached"
        v = 100.0 * (a - b) / b
        return verdict(v > 10, f"{v:+.0f} %")

    def l9(c: int) -> str:
        if "unfilled" not in sizes[c]:
            return "no run"
        a, b = (came(sizes[c][n], "idaho_falls") for n in ("unfilled", "middle"))
        if a is None or b is None:
            return "undecided: not reached in one of them"
        v = 100.0 * (a - b) / b
        return verdict(v > 20, f"{v:+.0f} %")

    def l10(c: int) -> str:
        q = next(p["ft3_s"] for p in data["peaks"] if p["id"] == "shelley") * CUBIC_FOOT
        river = data["river_before_the_flood_ft3_s"]["shelley"] * CUBIC_FOOT
        top = sizes[c]["middle"]["peaks"]["shelley"]["m3_s"]
        v, flood_only = 100.0 * (top - q) / q, 100.0 * (top - q + river) / (q - river)
        return verdict(
            10 <= v <= 60, f"{v:+.0f} % (without the river's own flow {flood_only:+.0f} %)"
        )

    def l11(c: int) -> str:
        good, total = near_marks(data, sizes[c]["middle"])
        return verdict(good > total / 2, f"{good} of {total}")

    for name, text, judge in (
        ("L1", "canyon: 0 to 0.1 h late", l1),
        ("L2", "Rexburg: within 0.5 h", l2),
        ("L3", "late from Menan Bridge on, and later in hours at each place", l3),
        ("L4", "Shelley 20 to 60 % late, Blackfoot 30 to 80 %", l4),
        ("L5", "on a flowing river within 25 % at both", l5),
        ("L6", "friction moves Blackfoot by 30 points or more", l6),
        ("L7", "inflow moves Teton by over 30 points, Shelley by under 10", l7),
    ):
        row(name, text, *(judge(c) if "middle" in sizes[c] else "no run" for c in (120, 60)))
    if any("middle" not in sizes[c] for c in (120, 60)):
        return
    row("L8", "120 m later than 60 m at Shelley by over 10 %", l8(), "")
    row("L9", "unfilled ground: Idaho Falls later by over 20 %", l9(120), l9(60))
    row("L10", "peak at Shelley too large by 10 to 60 %", l10(120), l10(60))
    row("L11", "high water within 1 m at more than half of the sections", l11(120), l11(60))


def build() -> None:
    SECTIONS.clear()
    data = measured()
    what_ran()
    arrival_tables(data)
    gauges(data)
    clocks(data)
    outflow(data)
    steady(data)
    reaches(data)
    peaks(data)
    high_water(data)
    predictions(data)


def whole() -> str:
    """Every table under its heading: `LONG_FLOOD_TABLES.md`."""
    build()
    out = [
        "# Solver 0.7.0 against the Teton flood of 1976: every table",
        "",
        "Written by `scripts/long_flood_tables.py` from the records in `long_flood/`; do not edit it"
        " by hand. What the tables mean is in `LONG_FLOOD.md`. An arrival in italics is outside the"
        " error that the plan allows its measurement, early or late. † marks an arrival that comes before"
        " the one at the place upstream: that is not the flood (`LONG_FLOOD.md`, section 5). Written by an AI agent; no"
        " person has reviewed it. **Nothing here shows that the solver is validated.** The solver is"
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
            if line.strip() == "<!-- /table -->":
                skipping = False
                out.append(line)
            continue
        out.append(line)
        text = line.strip()
        if text.startswith("<!-- table:"):
            out += SECTIONS[text.removeprefix("<!-- table:").removesuffix(" -->")][1]
            skipping = True
    if skipping:
        raise ValueError("a table block is not closed")
    return "\n".join(out)


def main(argv: list[str]) -> int:
    report = OUT.parent / "LONG_FLOOD.md"
    tables = OUT.parent / "LONG_FLOOD_TABLES.md"
    wanted = {tables: whole()}
    if report.exists():
        wanted[report] = filled(report.read_text(encoding="utf-8"))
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
