"""Every measured error of solver 0.7.0 in an arrival, in one table, read from the stored records.

    python scripts/runout_solver_errors.py            # writes the two files below
    python scripts/runout_solver_errors.py --check    # exit 1 if they differ from the records

It writes `reports/runout/solver_errors_v0.7.0.json` and `reports/runout/SOLVER_ERRORS.md`. It runs
no solver: every number is copied from a record in `reports/`, and each row names the file and the
place in it. `tests/unit/models/test_runout_solver_errors.py` ties rows to their records.

An error is `(arrival - reference) / reference`; minus is early. Where a record holds per cent or a
speed ratio, the row says how it was turned into that.

**Every bed behind these records is made up. They are not a sample of valleys, and the spread of
a row is not the spread of errors in nature.** No Langtang arrival or reach is read. The beds that
`solver_mend_v0.7.0.json` holds back are not read either. Written by an AI agent; no person has
reviewed it.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]
RUNOUT = REPO / "reports" / "runout"
VERSION = "0.7.0"
RECORD = RUNOUT / f"solver_errors_v{VERSION}.json"
PAGE = RUNOUT / "SOLVER_ERRORS.md"

INDEPENDENT = "the independent 1-D scheme at 3.75 m cells"
OWN_FINE = "this solver along the grid on finer cells: not an independent answer"

Row = dict[str, Any]


def load(name: str) -> Any:
    return json.loads((RUNOUT / name).read_text())


def row(
    kind: str,
    ground: str,
    source: str,
    where: str,
    cells: str,
    values: list[float | None],
    reference: str,
    path: str,
    *,
    solver_never: int = 0,
    reference_never: int = 0,
    note: str = "",
) -> Row:
    """One line of the table. `values` are fractions; `None` is a run with no arrival to compare.

    `solver_never` counts runs where the reference arrives and the solver does not within the
    record's time, and `reference_never` the reverse. Neither has a per cent.
    """
    found = [v for v in values if v is not None]
    return {
        "kind": kind,
        "ground": ground,
        "cells_m": cells,
        "path": path,
        "measured": len(found),
        "earliest": round(min(found), 4) if found else None,
        "latest": round(max(found), 4) if found else None,
        "sign": sign_of(found, solver_never, reference_never),
        "solver_never_arrives": solver_never,
        "solver_arrives_where_the_reference_never_does": reference_never,
        "not_comparable": len(values) - len(found) - solver_never - reference_never,
        "reference": reference,
        "record": source,
        "where_in_the_record": where,
        "note": note,
    }


def sign_of(found: list[float], solver_never: int, reference_never: int) -> str:
    early = any(v < -0.005 for v in found) or reference_never > 0
    late = any(v > 0.005 for v in found) or solver_never > 0
    if early and late:
        return "both"
    return "early" if early else "late" if late else "neither"


# -- one function for each record -------------------------------------------------------------


def from_arrival_effects() -> list[Row]:
    """One row for each family of the solver's missed tests and each cell size."""
    name = f"arrival_effects_v{VERSION}.json"
    cases = load(name)["cases"]
    families: dict[str, list[dict[str, Any]]] = {}
    for case in cases.values():
        families.setdefault(case["family"], []).append(case)
    out = []
    for family, members in sorted(families.items()):
        methods = sorted({m["method"] for m in members})
        references = sorted({str(m["reference"]) for m in members if m["reference"]})
        for cells in ("60", "30"):
            out.append(
                row(
                    f"missed test: {family}",
                    f"the beds of {len(members)} missed tests of the family",
                    name,
                    f"cases[*] with family '{family}', effect_{cells}m",
                    cells,
                    [m[f"effect_{cells}m"] for m in members],
                    "; ".join(references) or "none",
                    " | ".join(methods),
                )
            )
    return out


def from_grid_convergence() -> list[Row]:
    name = f"grid_convergence_v{VERSION}.json"
    record = load(name)
    out = []
    for cells in ("60 m", "30 m", "15 m", "7.5 m"):
        values = [
            v for bed in record["beds"].values() for v in bed["error_by_cell_and_place"][cells]
        ]
        out.append(
            row(
                "drops, along the grid",
                "level floors joined by drops of 4 to 100 m, seven beds, the grid at up to four "
                "places",
                name,
                f"beds[*].error_by_cell_and_place['{cells}']",
                cells.removesuffix(" m"),
                values,
                record["reference"] + ", with a wall at both ends",
                "1.9 or 3.8 km from the release, by the method text of arrival_effects for the "
                "same beds",
                note="gap 266: the reference moves by 6 to 28 % with the length of its own ramp",
            )
        )
    return out


def angle_class(angle: float) -> str:
    if angle == 0.0:
        return "along the grid"
    return "at 45 degrees" if angle == 45.0 else "at 6 to 37 degrees"


def from_oblique_channels() -> list[Row]:
    name = f"oblique_channels_v{VERSION}.json"
    record = load(name)
    out = []
    groups: dict[tuple[str, str, float], list[float | None]] = {}
    for run in record["valleys_arrival_effect"]:
        key = (run["valley"], angle_class(run["angle_deg"]), run["cells_m"])
        groups.setdefault(key, []).append(run["effect"])
    for (valley, angle, cells), values in sorted(groups.items()):
        out.append(
            row(
                f"smooth valley, {angle}",
                valley,
                name,
                f"valleys_arrival_effect[*] with valley '{valley}', cells_m {cells:g}",
                f"{cells:g}",
                values,
                "this solver on the same valley along the grid at 10 m cells: not independent",
                "3.3 km from the lower edge of the release (scripts/runout_oblique_channels.py)",
                solver_never=sum(v is None for v in values),
                note="null is " + record["valleys_null_is"],
            )
        )
    banks: dict[str, list[float | None]] = {}
    for run in record["low_banks_speed_ratio"]:
        height = "banks of 4 and 8 m" if run["bank_m"] <= 8.0 else "banks of 12 to 30 m"
        banks.setdefault(height, []).append(1.0 / run["ratio"] - 1.0)
    for height, values in sorted(banks.items()):
        out.append(
            row(
                "channel between low banks, at 6 to 37 degrees",
                f"flat channel 120 or 240 m wide, 8 m of flow, {height}",
                name,
                "low_banks_speed_ratio[*].ratio, turned into 1 / ratio - 1",
                "60",
                values,
                "the analytic speed of uniform flow",
                "a speed after 150 s, 4.5 km down a channel of 6 km; not an arrival",
                note="a speed ratio, so the per cent holds for a front that runs at that speed",
            )
        )
    corners: dict[tuple[str, float], list[float | None]] = {}
    for run in record["corner_drops_arrival_effect"]:
        corners.setdefault((run["joined_at"], run["cells_m"]), []).append(run["effect"])
    for (joined, cells), values in sorted(corners.items()):
        out.append(
            row(
                "drops, " + ("at 45 degrees" if joined == "corners" else "along the grid"),
                f"floors joined by drops of 12, 30 and 100 m, one cell wide, cells joined at "
                f"{joined}",
                name,
                f"corner_drops_arrival_effect[*] with joined_at '{joined}', cells_m {cells:g}",
                f"{cells:g}",
                values,
                OWN_FINE + " (7.5 m)",
                "1.7 km from the release (scripts/runout_oblique_channels.py)",
            )
        )
    return out


def from_pools() -> list[Row]:
    name = f"diagonal_pools_v{VERSION}.json"
    record = load(name)
    out = []
    for friction, beds in record["beds"].items():
        for way, field in (
            ("at 45 degrees", "error_diagonal"),
            ("along the grid", "error_along_the_grid"),
        ):
            for cells in ("60 m", "30 m", "15 m"):
                values = [bed[field][cells] for label, bed in beds.items() if label != "no waves"]
                out.append(
                    row(
                        f"pools, {way}",
                        f"wavy floor with a 4 % fall, channel two cells wide, {friction}",
                        name,
                        f"beds['{friction}'][*].{field}['{cells}'], without 'no waves'",
                        cells.removesuffix(" m"),
                        values,
                        record["reference"] + ": not independent",
                        "2.1 km from the release, by the record's setup",
                        note="null is " + record["null_is"],
                    )
                )
    more = load(f"diagonal_pools_more_v{VERSION}.json")
    out.append(
        row(
            "pools, at 45 degrees",
            "two of those floors, high friction, the grid at four places",
            f"diagonal_pools_more_v{VERSION}.json",
            "error_at_60_m_diagonal_at_four_places[*]",
            "60",
            [
                v
                for values in more["error_at_60_m_diagonal_at_four_places"].values()
                for v in values
            ],
            record["reference"] + ": not independent",
            "2.1 km from the release",
        )
    )
    evidence = load(f"l2_evidence_v{VERSION}.json")
    second = evidence["6 the second pool"]["at_each_station_that_counts"]
    for cells in ("60 m", "30 m"):
        diagonal = [
            place["whole_error"]
            for station in second.values()
            for place in station[cells]["places_of_the_grid"].values()
        ]
        along = [
            station[cells]["the_same_floor_along_the_grid"]["whole_error"]
            for station in second.values()
        ]
        for way, values in (("at 45 degrees", diagonal), ("along the grid", along)):
            out.append(
                row(
                    f"pools, {way}",
                    "wavy floor of 3 m every 400 m, high friction, six stations",
                    f"l2_evidence_v{VERSION}.json",
                    f"'6 the second pool'.at_each_station_that_counts[*]['{cells}']",
                    cells.removesuffix(" m"),
                    values,
                    INDEPENDENT + ", which runs along the grid",
                    "the record gives stations, not path lengths",
                )
            )
    return out


def from_passes() -> list[Row]:
    name = f"solver_mend_v{VERSION}.json"
    record = load(name)
    groups: dict[tuple[str, str], list[float | None]] = {}
    for bed, entry in record["P the pass"].items():
        if "pass at" not in bed:
            continue
        height = float(bed.split("pass at ")[1].split(" of head")[0])
        label = "pass below the head" if height < 1.0 else "pass above the head"
        for cells, run in entry["solver"]["plain"].items():
            points = run["error_points"]
            groups.setdefault((label, cells), []).append(None if points is None else points / 100)
    out = []
    for (label, cells), values in sorted(groups.items()):
        out.append(
            row(
                label,
                "a flow without friction climbs an even slope of 10 or 20 % to a level pass at "
                + ("0.5 of its head" if "below" in label else "1.05 to 1.2 of its head"),
                name,
                "'P the pass'[*].solver.plain[cells].error_points / 100",
                cells,
                values,
                INDEPENDENT + ", which has no cosine (gap 263)",
                "a station past the crest; the record gives no path length",
                note="null: the record holds no per cent, mostly because the reference never "
                "arrives",
            )
        )
    friction = record["P6 the pass with friction (added after the plan)"]
    tally: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for bed, entry in friction.items():
        height = float(bed.split("pass at ")[1].split(" of head")[0])
        label = "pass below the head" if height < 1.0 else "pass above the head"
        for cells, run in entry["solver"]["v0.7.0"].items():
            tally.setdefault((label, cells), []).append(run)
    for (label, cells), runs in sorted(tally.items()):
        both = [r["error_points"] / 100 for r in runs if r["error_points"] is not None]
        rest = [r for r in runs if r["error_points"] is None]
        arrives = [r.get("arrives", r["arrival_s"] is not None) for r in rest]
        reference = [bool(r.get("reference_arrives")) for r in rest]
        out.append(
            row(
                label + ", with friction",
                "the same climbs with five frictions, mu 0.005 to 0.1",
                name,
                "'P6 the pass with friction (added after the plan)'[*].solver['v0.7.0'][cells]",
                cells,
                [*both, *[None] * (len(runs) - len(both))],
                INDEPENDENT + ", which has no cosine (gap 263)",
                "a station past the crest; the record gives no path length",
                solver_never=sum(r and not a for a, r in zip(arrives, reference, strict=True)),
                reference_never=sum(a and not r for a, r in zip(arrives, reference, strict=True)),
                note="not comparable: neither arrives",
            )
        )
    return out


def from_valleys_with_several_faults() -> list[Row]:
    out = []
    name = f"l2_evidence_v{VERSION}.json"
    valleys = load(name)["8 a valley with several faults"]
    for cells in ("60 m", "30 m"):
        along = [v for bed in valleys.values() for v in bed[cells]["whole_error"]]
        slanted = [
            v
            for bed in valleys.values()
            for v in bed[cells]["in_a_channel_at_45_degrees"]["whole_error"]
        ]
        for way, values in (("along the grid", along), ("in a channel at 45 degrees", slanted)):
            out.append(
                row(
                    f"several features in a row, {way}",
                    "a 2 % valley with drops, a sill, pools and an even stretch in three orders, "
                    "two frictions, four stations",
                    name,
                    f"'8 a valley with several faults'[*]['{cells}']",
                    cells.removesuffix(" m"),
                    values,
                    INDEPENDENT,
                    "about 1.3, 2.5, 3.7 and 4.9 km from the release",
                    note="gap 254: the errors of the stretches do not add up",
                )
            )
    name = f"cell_size_v{VERSION}.json"
    beds = load(name)["valleys_with_several_faults"]["beds"]
    for family in ("A", "B", "C"):
        for cells in ("60", "30", "15", "7.5"):
            values = [
                v / 100
                for label, bed in beds.items()
                if label.startswith(family + " ")
                for station in bed["stations"]
                if station["settled"]
                for v in station[cells]
            ]
            out.append(
                row(
                    "several features in a row, along the grid",
                    f"valleys of family {family} of CELL_SIZE_PLAN.md, four stations, the grid at "
                    "four places",
                    name,
                    f"valleys_with_several_faults.beds['{family} *'].stations[*]['{cells}'] / 100",
                    cells,
                    values,
                    INDEPENDENT,
                    "four stations, one after each stretch of 1.2 or 1.5 km",
                )
            )
    return out


def from_cell_size_valleys() -> list[Row]:
    name = f"cell_size_v{VERSION}.json"
    record = load(name)
    crossing = record["valleys_that_cross_the_grid"]
    out = []
    groups: dict[tuple[str, str], list[float | None]] = {}
    for bed, by_cell in crossing["gorges, per cent of the reference along the grid"].items():
        angle = float(bed.split(", ")[1].split(" degrees")[0])
        for label, value in by_cell.items():
            cells, data = label.split(" m cells, ")
            if data == "true ground":
                groups.setdefault((angle_class(angle), cells), []).append(
                    None if value is None else value / 100
                )
    for (angle, cells), values in sorted(groups.items()):
        out.append(
            row(
                f"gorge 20 or 40 m wide, {angle}",
                "a slot with a flat floor, sides of 0.6 above walls of 40 m, 6 % fall",
                name,
                "valleys_that_cross_the_grid['gorges, ...'][*]['<cells> m cells, true ground']",
                cells,
                values,
                "this solver along the grid at 3.75 m cells: not independent",
                "3.3 km from the lower edge of the release (scripts/runout_cell_size.py)",
                solver_never=sum(v is None for v in values),
                note="null: nothing arrived within 1,800 s",
            )
        )
    data = [bed["data_per_cent"] for bed in record["data_or_computing"]["beds"].values()]
    out.append(
        row(
            "elevation data with one height every 30 m",
            "22 made-up beds along the grid, the samples at two places",
            name,
            "data_or_computing.beds[*].data_per_cent / 100",
            "the reference's own cells",
            [None if v is None else v / 100 for v in data],
            "the reference on the true ground",
            "the last station of each bed",
            note="gap 268. The error of the data alone, whatever the cells of the run",
        )
    )
    return out


NOT_AN_ARRIVAL = [
    {
        "what": "slow start on a steep slope (gap 218)",
        "record": "reports/ravaflow_comparison/rows.jsonl, case A2",
        "why_not_in_the_table": "speeds after 10 and 40 s on a 20 % slope, not an arrival; "
        "7.8 % slow after 10 s at 60 m cells and 0.2 % after 40 s by RELEASE_STATUS.md",
    },
    {
        "what": "steep valley sides weaken the drive (gap 271), and side friction (gap 273)",
        "record": f"reports/runout/side_slope_v{VERSION}.json",
        "why_not_in_the_table": "speeds against exact cases, and arrivals of one form of the "
        "equations against another; no arrival against a reference",
    },
    {
        "what": "map distance on a steep open slope (gap 272)",
        "record": f"reports/runout/side_slope_v{VERSION}.json, kind 'slab'",
        "why_not_in_the_table": "a distance fallen in 10 s, not an arrival",
    },
    {
        "what": "material at rest beside a drop (gap 253)",
        "record": f"reports/runout/l2_evidence_v{VERSION}.json, '5.1 slab edges'",
        "why_not_in_the_table": "an area that goes over a brink; it has no reference arrival",
    },
    {
        "what": "dams hold too little (gap 84 b)",
        "record": "the solver's tests",
        "why_not_in_the_table": "a level, not an arrival; the arrival of the overflow is in the "
        "row 'missed test: dams and leaks'",
    },
]

NEVER_TESTED = [
    "any real ground, in this table: every row is a made-up bed, and no row is compared with a "
    "measured flow. Three measured flows were compared with the solver on 1 January 2027, one "
    "of them on a real valley (`MEASURED_FLOWS.md`); their points are not rows of this table",
    "a bend of the valley line (ADR-0042: no cosine supplies the centripetal part)",
    "a valley whose direction to the grid changes along the path",
    "a V-shaped or narrow reach together with drops, pools or a pass in one valley",
    "a confluence, or a valley that widens onto a fan, as part of a path with other features",
    "a path longer than about 5 km: the corridor is of the order of 100 km",
    "a release that falls onto the valley from a flank: every release starts at rest",
    "ground from real elevation data, with noise, holes, trees and water for ground (gap 268)",
    "flow that entrains, melts or changes its friction along the way: the solver has none of it",
    "a dam that forms and breaks",
    "a reach at angles between 37 and 45 degrees to the grid, and V shapes with sides between "
    "0.3 and 1.0 or steeper than 1.0",
    "passes between 0.5 and 1.05 of the head without friction, and any pass reached obliquely",
]


def build() -> dict[str, Any]:
    rows = [
        *from_grid_convergence(),
        *from_oblique_channels(),
        *from_pools(),
        *from_passes(),
        *from_valleys_with_several_faults(),
        *from_cell_size_valleys(),
        *from_arrival_effects(),
    ]
    return {
        "provenance": "simulated",
        "generated_by": "scripts/runout_solver_errors.py",
        "solver": f"serac-swe-voellmy v{VERSION}",
        "what_it_is": "Every measured error of the solver in an arrival that the stored records "
        "hold, one row for each kind of ground and cell size. Copied, not computed anew.",
        "limits": "Every bed is made up. The rows are not a sample of valleys: the beds were "
        "chosen by the agents that measured them, many to show a fault. No Langtang arrival or "
        "reach is read. Written by an AI agent; no person has reviewed it.",
        "units": "fractions of the reference arrival; minus is early",
        "rows": rows,
        "measured_but_not_as_an_arrival": NOT_AN_ARRIVAL,
        "never_tested": NEVER_TESTED,
    }


def per_cent(value: float | None) -> str:
    return "none" if value is None else f"{100 * value:+.0f} %"


def page(record: dict[str, Any]) -> str:
    lines = [
        "# Measured errors of solver 0.7.0 in an arrival",
        "",
        "Written by `scripts/runout_solver_errors.py` from the stored records; do not edit it by "
        "hand. The same rows, with the place of each in its record, are in "
        f"`solver_errors_v{VERSION}.json`.",
        "",
        "> **Every bed is made up, and the beds were chosen by the agents that measured them, many "
        "to show a fault. A row is not a sample of valleys, and its spread is not the spread of "
        "errors in nature.** No Langtang arrival or reach was read. AI agents wrote the records "
        "and this page; no person has reviewed them. It is **NOT r.avaflow**. The stored ensemble "
        "is from solver v0.2.0 and plays no part here.",
        "",
        'Minus is early. "Never" counts runs in which the solver did not arrive though its '
        'reference did; "only solver" the reverse. Neither has a per cent.',
        "",
        "| Ground | Cells | Runs | Earliest | Latest | Never | Only solver | Reference | Path |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for r in record["rows"]:
        path = r["path"] if len(r["path"]) < 90 else "see the record's method texts"
        lines.append(
            f"| {r['kind']}: {r['ground']} | {r['cells_m']} | {r['measured']} | "
            f"{per_cent(r['earliest'])} | {per_cent(r['latest'])} | {r['solver_never_arrives']} | "
            f"{r['solver_arrives_where_the_reference_never_does']} | {r['reference']} | {path} |"
        )
    lines += ["", "## Measured, but not as an arrival", ""]
    lines += [
        f"- **{item['what']}**: {item['record']}. {item['why_not_in_the_table']}."
        for item in record["measured_but_not_as_an_arrival"]
    ]
    lines += ["", "## Ground that was never tested", ""]
    lines += [f"- {item}" for item in record["never_tested"]]
    return "\n".join(lines) + "\n"


def texts() -> tuple[str, str]:
    record = build()
    return json.dumps(record, indent=1, ensure_ascii=False) + "\n", page(record)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--check", action="store_true")
    check = parser.parse_args().check
    for path, text in zip((RECORD, PAGE), texts(), strict=True):
        if check:
            if not path.exists() or path.read_text() != text:
                sys.exit(f"{path.relative_to(REPO)} is not what the records give")
        else:
            path.write_text(text)
            sys.stdout.write(f"wrote {path.relative_to(REPO)}\n")


if __name__ == "__main__":
    main()
