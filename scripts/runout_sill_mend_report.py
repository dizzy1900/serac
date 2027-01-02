"""The record of `scripts/runout_sill_mend.py`, and the tables of `reports/runout/SILL_MEND.md`.

    python scripts/runout_sill_mend_report.py record --work DIR [--tests FILE]
    python scripts/runout_sill_mend_report.py page          # writes the tables into the page
    python scripts/runout_sill_mend_report.py check         # exit 1 if a table is not the record's

`record` makes `reports/runout/sill_mend_v<solver version>.json` of the runs in DIR. `page` and
`check` read only that record: every table of the page is made from it and from nothing else.
A table stands in the page between `<!-- table NAME -->` and `<!-- end -->`.

Every bed is made up, and no Langtang arrival or reach is read or used. It is not r.avaflow. An AI
agent wrote this, and no person has reviewed it.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]
VERSION = "0.7.0"
RECORD = REPO / "reports" / "runout" / f"sill_mend_v{VERSION}.json"
PAGE = REPO / "reports" / "runout" / "SILL_MEND.md"
Run = dict[str, Any]
CELLS_M = (60.0, 30.0)
PLACES = (0.0, 0.25, 0.5, 0.75)
REFERENCE_M = 3.75
MEASURED: tuple[str, ...] = ("v0.7.0",)
"""The settings measured at four places of the grid: `Record` reads them from the record."""
KINDS = {"P": "pass", "S": "sill", "W": "pools"}


def small(value: Any) -> Any:
    if isinstance(value, float):
        return float(f"{value:.6g}")
    if isinstance(value, dict):
        return {key: small(each) for key, each in value.items()}
    if isinstance(value, list | tuple):
        return [small(each) for each in value]
    return value


def make_record(work: Path, tests: Path | None) -> dict[str, Any]:
    sys.path.insert(0, str(REPO / "scripts"))
    import runout_sill_mend as study
    from runout_solver_mend_report import tests_of

    runs = sorted(
        study.every_run(work).values(),
        key=lambda run: (run["part"], run["kind"], json.dumps(run["options"], sort_keys=True)),
    )
    held = study.held_back()
    return {
        "provenance": "simulated",
        "generated_by": "scripts/runout_sill_mend.py and scripts/runout_sill_mend_report.py",
        "plan": "reports/runout/SILL_MEND_PLAN.md",
        "solver": f"serac-swe-voellmy v{study.SOLVER_VERSION}",
        "what_it_is": "Made-up strips with a pass, a sill or a wavy floor, run by solver v0.7.0, "
        "by the same solver with switches of solver_mend.py, and by the independent scheme of "
        "scripts/runout_independent_1d.py. Not r.avaflow. No Langtang arrival or reach was read, "
        "and nothing ran on the corridor or on an event. AI agents wrote the plan, the programs "
        "and the page; no person has reviewed any of it.",
        "limits": "Only made-up beds along the grid, uniform across it. A switch is an experiment "
        "without a compiled form and is no solver version. Where the flow only just crosses, the "
        "measure is the amount of water at which it arrives, not a time.",
        "settings": {name: list(switches) for name, switches in study.SETTINGS.items()},
        "measured_at_four_places": list(study.MEASURED),
        "held_back_seed": study.HELD_SEED,
        "held_back_beds": held,
        "processor_hours": round(sum(run["processor_s"] for run in runs) / 3600.0, 2),
        "runs_that_failed": sum(1 for run in runs if "failed" in run["result"]),
        "tests": tests_of(tests),
        "runs": [
            {"part": run["part"], "kind": run["kind"], "options": run["options"],
             "result": small(run["result"])}
            for run in runs
        ],
    }  # fmt: skip


# -- reading the record ----------------------------------------------------------------------------


class Record:
    def __init__(self, record: dict[str, Any]) -> None:
        self.raw = record
        self.runs: list[Run] = record["runs"]
        self.settings: dict[str, list[str]] = record["settings"]
        global MEASURED
        MEASURED = tuple(record["measured_at_four_places"])

    def find(self, kind: str, **options: Any) -> list[Run]:
        """Runs of a kind whose options hold `options`; a missing switch list counts as empty."""
        found = []
        part = options.pop("part", None)
        for run in self.runs:
            parts = (part,) if isinstance(part, str) else part
            if run["kind"] != kind or (parts is not None and run["part"] not in parts):
                continue
            has = run["options"]
            if all(
                (has.get(key) or []) == value if key == "switches" else has.get(key) == value
                for key, value in options.items()
            ):
                found.append(run)
        return found

    def one(self, kind: str, **options: Any) -> dict[str, Any] | None:
        found = self.find(kind, **options)
        return found[0]["result"] if found else None

    def limit(self, bed: str, scheme: str, dx: float, surge: str = "any", place: float = 0.0,
              switches: Iterable[str] = ()) -> float | None:  # fmt: skip
        wanted = list(switches)
        for run in self.find("limit", bed=bed, scheme=scheme, dx=dx, surge=surge, switches=wanted):
            if run["options"].get("place", 0.0) == place and "cfl" not in run["options"]:
                found: float | None = run["result"].get("limit")
                return found
        return None

    def searched(self, bed: str, dx: float, surge: str, place: float,
                 switches: Iterable[str]) -> bool:  # fmt: skip
        """Whether the solver's limit was looked for there, found or not."""
        runs = self.find("limit", bed=bed, scheme="solver", dx=dx, surge=surge,
                         switches=list(switches))  # fmt: skip
        return any(run["options"].get("place", 0.0) == place for run in runs)

    def beds(self, held: bool = False) -> list[str]:
        """The beds with limits, without one whose flow reaches the station over no pass at all
        (the reference's share is not above zero): the table of the reference shows that one."""
        names = {run["options"]["bed"] for run in self.find("limit")}
        found = []
        for name in sorted(names):
            limit = self.limit(name, "reference", REFERENCE_M)
            unusable = kind_of(name) == "pass" and limit is not None and limit <= 0.0
            if name.startswith("H") == held and not unusable:
                found.append(name)
        return found

    def every_bed(self) -> list[str]:
        names = {run["options"]["bed"] for run in self.find("limit")}
        return sorted(name for name in names if not name.startswith("H"))


def arrival_at(record: Record, bed: str, amount: float, scheme: str, dx: float,
               place: float = 0.0, switches: Iterable[str] = (), cfl: float | None = None,
               ) -> tuple[bool, float | None]:  # fmt: skip
    """Whether a run with a set amount of water is in the record, whatever part it was made
    for, and its arrival. Runs that read the arrival at another depth or lay the ground of a
    cell otherwise are not taken; of several the one that stopped at its arrival comes first."""
    found = [
        run for run in record.find("at", bed=bed, amount=amount, scheme=scheme, dx=dx,
                                   switches=list(switches))
        if run["options"].get("place", 0.0) == place and run["options"].get("cfl") == cfl
        and run["options"].get("depth") is None and run["options"].get("rule") is None
    ]  # fmt: skip
    found.sort(key=lambda run: bool(run["options"].get("to_the_end")))
    return (True, decisive(found[0]["result"])) if found else (False, None)


def kind_of(bed: str) -> str:
    return KINDS[bed.lstrip("H")[0]]


def surges(bed: str) -> tuple[str, ...]:
    return ("first", "any") if kind_of(bed) == "pass" else ("any",)


def error(record: Record, bed: str, surge: str, limit: float | None) -> float | None:
    """The error of a limit against the reference on 3.75 m cells: per cent of the depth, or for a
    pass hundredths of the head, with the sign turned so that plus is the late side everywhere."""
    reference = record.limit(bed, "reference", REFERENCE_M, surge)
    if limit is None or reference is None:
        return None
    if kind_of(bed) == "pass":
        return 100.0 * (reference - limit)
    return 100.0 * (limit / reference - 1.0)


def settled(record: Record, bed: str, surge: str) -> bool | None:
    """Section 4 of the plan: the reference's limit moves by less than 1 % from 3.75 to 1.875 m
    cells (0.01 of a share). For the held-back beds, which have no run on 1.875 m: from 7.5 to
    3.75 m."""
    fine = 1.875 if not bed.startswith("H") else REFERENCE_M
    coarse = REFERENCE_M if not bed.startswith("H") else 7.5
    a, b = (record.limit(bed, "reference", dx, surge) for dx in (fine, coarse))
    if a is None or b is None:
        return None
    return abs(a - b) < 0.01 if kind_of(bed) == "pass" else abs(b / a - 1.0) < 0.01


# -- tables ----------------------------------------------------------------------------------------


def number(value: float | None, digits: int = 1, never: str = "never") -> str:
    if value is None:
        return never
    text = f"{value:.{digits}f}"
    return "0" + text[2:] if text.startswith("-0") and float(text) == 0.0 else text


def signed(value: float | None, digits: int = 1) -> str:
    if value is None:
        return "none"
    text = f"{value:+.{digits}f}"
    return text[1:] if float(text) == 0.0 else text


def spread(values: list[float | None], digits: int = 1) -> str:
    """Least to greatest of the values; `none` counts where a run found no limit."""
    real = [value for value in values if value is not None]
    if not real:
        return "none"
    low, high = signed(min(real), digits), signed(max(real), digits)
    text = low if low == high else f"{low} to {high}"
    missing = len(values) - len(real)
    return text + (f" ({missing} without)" if missing else "")


def table(head: list[str], rows: list[list[str]]) -> str:
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    lines += ["| " + " | ".join(row) + " |" for row in rows]
    return "\n".join(lines)


def t_critical(record: Record) -> str:
    cells = (60.0, 30.0, 15.0, 7.5, 3.75)
    rows = []
    for shape, name in (("sill", "ramp of 150 m"), ("hump", "smooth hump"), ("step", "wall")):
        for scheme, label in (("reference", "independent scheme"), ("solver", "v0.7.0")):
            found = [record.one("critical", shape=shape, scheme=scheme, dx=dx, switches=[])
                     for dx in cells]  # fmt: skip
            rows.append([name, label, *(number(f and f["over_exact"], 2, "") for f in found)])
        for setting in MEASURED[1:]:
            found = [
                record.one("critical", shape=shape, scheme="solver", dx=dx,
                           switches=record.settings[setting])
                for dx in cells
            ]  # fmt: skip
            rows.append([name, setting, *(number(f and f["over_exact"], 2, "") for f in found)])
    return table(["Rise", "Run", *(f"{dx:g} m" for dx in cells)], rows)


def t_climb(record: Record) -> str:
    cells = (60.0, 30.0, 15.0, 7.5, 3.75)
    rows = []

    def row(label: str, scheme: str, switches: list[str]) -> None:
        found = [record.one("climb", scheme=scheme, dx=dx, switches=switches) for dx in cells]
        texts = []
        for each in found:
            if not each or "failed" in each:
                texts.append("")
                continue
            depth = 100.0 * (each["depth_m"] / each["exact_depth_m"] - 1.0)
            flow = 100.0 * (each["discharge_m2_s"] / each["exact_discharge_m2_s"] - 1.0)
            texts.append(f"{signed(depth)}, {signed(flow)}")
        rows.append([label, *texts])

    row("independent scheme", "reference", [])
    for setting in MEASURED:
        row(setting, "solver", record.settings[setting])
    return table(["Run", *(f"{dx:g} m" for dx in cells)], rows)


def t_tip(record: Record) -> str:
    """The share of the head up to which water 0.5 m deep climbs an endless slope, by the height
    of a cell, `slope * dx`: on such a slope only that product counts."""
    rows = []
    runs = record.find("tip")
    if not runs:
        return "No such run is in the record."
    heights = sorted({run["options"]["slope"] * run["options"]["dx"] for run in runs},
                     reverse=True)  # fmt: skip

    def row(label: str, depth: str, **options: Any) -> None:
        texts = []
        for height in heights:
            found = [
                run["result"] for run in record.find("tip", **options)
                if abs(run["options"]["slope"] * run["options"]["dx"] - height) < 1e-9
                and "failed" not in run["result"]
            ]  # fmt: skip
            shares = sorted({round(each["share_reached"][depth], 2) for each in found})
            texts.append(" and ".join(f"{share:.2f}" for share in shares))
        rows.append([label, f"{depth} m", *texts])

    one = runs[0]["result"]
    for depth in ("0.5", "1", "0.1"):
        rows.append(["**exact**", f"{depth} m",
                     *(f"**{one['exact_share'][depth]:.2f}**" for _ in heights)])  # fmt: skip
        row("independent scheme", depth, scheme="reference")
        row("v0.7.0 with `cos(theta)` = 1", depth, scheme="solver", cosine=False)
        row("v0.7.0", depth, scheme="solver", cosine=True)
        for setting in MEASURED[1:]:
            row(setting, depth, scheme="solver", switches=record.settings[setting])
    return table(["Run", "Water at least", *(f"{height:g} m" for height in heights)], rows)


def t_pass_own(record: Record) -> str:
    """The limits of the passes against this solver's own on 3.75 m cells, in hundredths of the
    head; plus is the late side."""
    rows = []
    for bed in record.beds():
        if kind_of(bed) != "pass":
            continue
        for surge in surges(bed):
            fine = record.limit(bed, "solver", REFERENCE_M, surge)
            other = record.limit(bed, "reference", REFERENCE_M, surge)
            if fine is None or other is None:
                continue
            for dx in CELLS_M:
                texts = []
                for setting in MEASURED:
                    found = [
                        record.limit(bed, "solver", dx, surge, place, record.settings[setting])
                        for place in PLACES
                    ]
                    texts.append(spread([None if each is None else 100.0 * (fine - each)
                                         for each in found]))  # fmt: skip
                rows.append([bed + (", first surge" if surge == "first" else ""),
                             f"{fine:.3f}", signed(100.0 * (fine - other)), f"{dx:g} m",
                             *texts])  # fmt: skip
    head = ["Bed", "v0.7.0 on 3.75 m cells", "The reference against it", "Cells", *MEASURED]
    return table(head, rows)


def t_wedge(record: Record) -> str:
    cells = (60.0, 30.0, 15.0, 7.5, 3.75)
    rows = []
    for share in (0.8, 0.5):
        for scheme, label in (("reference", "independent scheme"), ("solver", "v0.7.0")):
            found = [record.one("wedge", scheme=scheme, dx=dx, share=share, switches=[])
                     for dx in cells]  # fmt: skip
            rows.append(
                [
                    f"{share:g} of `mu`",
                    label,
                    *(number(f and f["over_the_crest_m2"], 2, "") for f in found),
                ]
            )
    return table(["Surface falls by", "Run", *(f"{dx:g} m" for dx in cells)], rows)


def t_reference(record: Record) -> str:
    rows = []
    for bed in record.every_bed():
        for surge in surges(bed):
            digits = 3 if kind_of(bed) == "pass" else 2
            fine = [record.limit(bed, "reference", dx, surge) for dx in (15.0, 7.5, 3.75, 1.875)]
            coarse = [record.limit(bed, "reference", dx, surge) for dx in CELLS_M]
            own = [record.limit(bed, "solver", dx, surge) for dx in (15.0, 7.5, 3.75)]
            verdict = settled(record, bed, surge)
            rows.append([
                bed + (", first surge" if surge == "first" else ""),
                *(number(each, digits, "none") for each in (*coarse, *fine)),
                "" if verdict is None else ("yes" if verdict else "**no**"),
                *(number(each, digits, "") for each in own),
            ])  # fmt: skip
    head = ["Bed", "60 m", "30 m", "15 m", "7.5 m", "3.75 m", "1.875 m", "Settled",
            "v0.7.0, 15 m", "7.5 m", "3.75 m"]  # fmt: skip
    return table(head, rows)


def limit_errors(record: Record, bed: str, surge: str, dx: float, setting: str,
                 places: tuple[float, ...] | None = None) -> list[float | None]:  # fmt: skip
    """The errors of a setting's limits at the places of the grid where every setting of
    `MEASURED` was run. A run that found no limit counts, and shows as `None`."""
    switches = record.settings[setting]
    if places is None:
        places = tuple(
            place for place in PLACES
            if all(record.searched(bed, dx, surge, place, record.settings[each])
                   for each in MEASURED)
        )  # fmt: skip
    return [
        error(record, bed, surge, record.limit(bed, "solver", dx, surge, place, switches))
        for place in places
    ]


def t_limits(record: Record, held: bool = False) -> str:
    rows = []
    for bed in record.beds(held):
        for surge in surges(bed):
            verdict = settled(record, bed, surge)
            for dx in CELLS_M:
                name = bed + (", first surge" if surge == "first" else "")
                mark = "" if verdict else " (reference not settled)"
                rows.append([name + mark, f"{dx:g} m",
                             *(spread(limit_errors(record, bed, surge, dx, setting))
                               for setting in MEASURED)])  # fmt: skip
    return table(["Bed", "Cells", *MEASURED], rows)


def t_limits_one_place(record: Record) -> str:
    """Every setting that was run with the grid at its first place; empty where it was not."""
    ran = {tuple(run["options"].get("switches") or []) for run in record.find("limit")}
    names = [name for name, switches in record.settings.items() if tuple(switches) in ran]
    rows = []
    for bed in record.beds():
        for surge in surges(bed):
            for dx in CELLS_M:
                texts = []
                for setting in names:
                    done = record.searched(bed, dx, surge, 0.0, record.settings[setting])
                    found = limit_errors(record, bed, surge, dx, setting, PLACES[:1])
                    texts.append(spread(found) if done else "")
                name = bed + (", first surge" if surge == "first" else "")
                rows.append([name, f"{dx:g} m", *texts])
    return table(["Bed", "Cells", *names], rows)


SILL_LIMIT = {60.0: 5.0, 30.0: 3.0}
PASS_LIMIT = {60.0: 5.0, 30.0: 3.0}


def verdicts(record: Record, held: bool = False) -> dict[str, dict[str, Any]]:
    """Section 6 of the plan, for the limits: per kind of bed and setting, and per cell size,
    whether every settled bed is within the limit at every place of the grid that was run, and
    on how many beds the error is at most half of v0.7.0's at every place. Pools and sills: 5 %
    at 60 m and 3 % at 30 m. Passes: 0.05 and 0.03 of the head."""
    out: dict[str, dict[str, Any]] = {}
    for kind in ("pass", "sill", "pools"):
        for setting in MEASURED:
            worst: dict[float, float] = {}
            missing = counted = 0
            halved_at = dict.fromkeys(CELLS_M, 0)
            within = dict.fromkeys(CELLS_M, True)
            for bed in record.beds(held):
                if kind_of(bed) != kind:
                    continue
                for surge in surges(bed):
                    if not settled(record, bed, surge):
                        continue
                    counted += 1
                    for dx in CELLS_M:
                        found = limit_errors(record, bed, surge, dx, setting)
                        before = limit_errors(record, bed, surge, dx, "v0.7.0")
                        missing += sum(each is None for each in found)
                        real = [abs(each) for each in found if each is not None]
                        if real:
                            worst[dx] = max(worst.get(dx, 0.0), max(real))
                        bound = (PASS_LIMIT if kind == "pass" else SILL_LIMIT)[dx]
                        within[dx] &= len(real) == len(found) > 0 and max(real) <= bound
                        halved_at[dx] += bool(found) and all(
                            now is not None and was is not None and abs(now) <= 0.5 * abs(was)
                            for now, was in zip(found, before, strict=True)
                        )
            out[f"{kind}: {setting}"] = {
                "beds": counted, "worst": worst, "without_a_limit": missing, "within": within,
                "beds_halved_at_every_place": halved_at,
            }  # fmt: skip
    return out


def t_verdict(record: Record, held: bool = False) -> str:
    rows = []
    for name, found in verdicts(record, held).items():
        kind, setting = name.split(": ")
        if not found["beds"]:
            continue
        rows.append([
            kind, setting, str(found["beds"]),
            *(number(found["worst"].get(dx), 1, "none") for dx in CELLS_M),
            str(found["without_a_limit"]),
            *("yes" if found["within"][dx] else "no" for dx in CELLS_M),
            *(f"{found['beds_halved_at_every_place'][dx]} of {found['beds']}" for dx in CELLS_M),
        ])  # fmt: skip
    head = ["Rise", "Setting", "Settled beds", "Worst at 60 m", "at 30 m", "Runs without a limit",
            "Within the limit at 60 m", "at 30 m", "Beds with the error halved at 60 m",
            "at 30 m"]  # fmt: skip
    return table(head, rows)


def amounts(record: Record, bed: str) -> list[tuple[str, float]]:
    """The fixed amounts that were run for a bed, with their names."""
    limit = record.limit(bed, "reference", REFERENCE_M)
    if limit is None:
        return []
    found = sorted({run["options"]["amount"] for run in record.find("at", bed=bed)})
    named = []
    for amount in found:
        label = f"{amount - limit:+.2f}" if kind_of(bed) == "pass" else f"{amount / limit:.2f}"
        named.append(
            ("half the head" if (kind_of(bed), amount) == ("pass", 0.5) else label, amount)
        )
    return named


def decisive(result: dict[str, Any] | None) -> float | None:
    if not result or "failed" in result:
        return None
    found: float | None = result["arrival_s"][result.get("decides", -1)]
    return found


def t_at(record: Record, held: bool = False) -> str:
    rows = []
    for bed in record.beds(held):
        for label, amount in amounts(record, bed):
            known, reference = arrival_at(record, bed, amount, "reference", REFERENCE_M)
            if not known or not record.find("at", bed=bed, amount=amount, scheme="solver",
                                            place=0.25):  # fmt: skip
                continue
            for dx in CELLS_M:
                texts = []
                for setting in MEASURED:
                    times = [
                        arrival_at(record, bed, amount, "solver", dx, place,
                                   record.settings[setting])[1]
                        for place in PLACES
                    ]  # fmt: skip
                    came = [each for each in times if each is not None]
                    never = len(times) - len(came)
                    if reference is None:
                        texts.append(f"{len(came)} of 4 arrive")
                    elif not came:
                        texts.append("**never**")
                    else:
                        ratios = [each / reference for each in came]
                        text = f"{min(ratios):.2f} to {max(ratios):.2f}"
                        texts.append(text + (f", **{never} never**" if never else ""))
                rows.append([bed, label, number(reference, 0), f"{dx:g} m", *texts])
    return table(["Bed", "Amount", "Reference, s", "Cells", *MEASURED], rows)


def cause_beds(record: Record) -> list[str]:
    return sorted({run["options"]["bed"] for run in record.raw["runs"] if run["part"] == "cause"
                   and run["kind"] == "at"})  # fmt: skip


def read(result: dict[str, Any] | None, bed: str) -> str:
    """What a run near the limit gave: arrival, and a measure that needs no threshold."""
    if not result or "failed" in result:
        return "failed" if result else ""
    arrival = number(decisive(result), 0)
    if kind_of(bed) == "pass":
        return f"{arrival}; {number(result.get('beyond_m2'), 0, '')} m²"
    if kind_of(bed) == "sill":
        return f"{arrival}; {number(result['peak_m'][0], 2)} m"
    marks = [each for each in result.get("marks_s", []) if each is not None]
    return f"{arrival}; {len(marks)} of {len(result.get('marks_s', []))}"


def t_cause(record: Record, bed: str) -> str:
    named = [(label, amount) for label, amount in amounts_of_cause(record, bed)]
    rows = []

    def row(label: str, scheme: str, cells: tuple[float, ...], **options: Any) -> None:
        texts = []
        for _, amount in named:
            for dx in cells:
                found = record.find("at", part=("cause", "sound"), bed=bed, amount=amount,
                                    scheme=scheme, dx=dx, **options)  # fmt: skip
                found = [
                    run
                    for run in found
                    if all(
                        run["options"].get(key) is None
                        for key in ("cfl", "depth", "rule")
                        if key not in options
                    )
                    and (run["options"].get("switches") or []) == options.get("switches", [])
                ]
                texts.append(read(found[0]["result"], bed) if found else "")
        rows.append([label, *texts])

    fine = (REFERENCE_M, REFERENCE_M)
    row("independent scheme, 3.75 m", "reference", fine)
    row("independent scheme, same cells", "reference", CELLS_M)
    row("v0.7.0", "solver", CELLS_M)
    for cfl in (0.2, 0.1):
        row(f"CFL number {cfl:g}", "solver", CELLS_M, cfl=cfl)
    for rule in ("centre", "top"):
        row(f"ground of a cell by its {rule}", "solver", CELLS_M, rule=rule)
    seen: list[list[str]] = []
    for run in record.find("at", part=("cause", "sound"), bed=bed, scheme="solver"):
        names = run["options"].get("switches") or []
        if names and names not in seen:
            seen.append(names)
    for names in sorted(seen):
        row("`" + "`, `".join(names) + "`", "solver", CELLS_M, switches=names)
    head = ["Run"]
    for label, _ in named:
        head += [f"{label}: 60 m", f"{label}: 30 m"]
    return table(head, rows)


def amounts_of_cause(record: Record, bed: str) -> list[tuple[str, float]]:
    limit = record.limit(bed, "reference", REFERENCE_M)
    found = sorted({run["options"]["amount"] for run in record.find("at", part="cause", bed=bed)})
    if limit is None:
        return []
    if kind_of(bed) == "pass":
        return [(f"{amount - limit:+.2f}", amount) for amount in found]
    return [(f"{amount / limit:.2f}", amount) for amount in found]


def t_by_depth(record: Record) -> str:
    rows = []
    for bed in cause_beds(record):
        for label, amount in amounts_of_cause(record, bed):
            for depth in (0.1, None, 1.0):
                texts = []
                for scheme, cells in (("reference", (REFERENCE_M,)), ("solver", CELLS_M)):
                    for dx in cells:
                        found = [
                            run for run in record.find("at", part="cause", bed=bed, amount=amount,
                                                       scheme=scheme, dx=dx, switches=[])
                            if run["options"].get("depth") == depth
                            and all(run["options"].get(k) is None for k in ("cfl", "rule"))
                        ]  # fmt: skip
                        texts.append(number(decisive(found[0]["result"]), 0) if found else "")
                own = 0.3 if kind_of(bed) == "pools" else 0.5
                rows.append([bed, label, f"{own if depth is None else depth:g} m", *texts])
    return table(["Bed", "Amount", "Arrival read at", "Reference", "v0.7.0, 60 m", "30 m"], rows)


def t_handed(record: Record) -> str:
    rows = []
    for bed in sorted({run["options"]["bed"] for run in record.find("handed")}):
        runs = record.find("handed", bed=bed)
        amount = runs[0]["options"]["amount"]
        fine = record.one("at", part="cause", bed=bed, amount=amount, scheme="reference",
                          dx=REFERENCE_M, depth=None)  # fmt: skip
        rows.append([bed, "never handed over: the reference", "", read(fine, bed), "", "", ""])
        whole = [record.one("at", part="cause", bed=bed, amount=amount, scheme=scheme, dx=dx,
                            switches=[], cfl=None, depth=None, rule=None)
                 for dx in CELLS_M for scheme in ("solver", "reference")]  # fmt: skip
        rows.append([bed, "from the release: the whole run", "0", *(read(w, bed) for w in whole)])
        moments: list[list[Any]] = []
        for run in runs:
            if run["options"]["moment"] not in moments:
                moments.append(run["options"]["moment"])
        moments.sort(key=lambda moment: (moment[0] != "time", moment[1] if moment[0] == "time"
                                         else ("toe", "500 m before the foot", "foot",
                                               "crest").index(moment[1])))  # fmt: skip
        for moment in moments:
            texts, at = [], None
            for dx in CELLS_M:
                for scheme in ("solver", "reference"):
                    every = record.find("handed", bed=bed, dx=dx, moment=moment, scheme=scheme)
                    every.sort(key=lambda run: not run["options"].get("beyond", False))
                    found = every[0]["result"] if every else None
                    at = found["moment_s"] if found and found.get("moment_s") is not None else at
                    texts.append(read(found, bed) if found and "arrival_s" in found else "")
            what = f"after {moment[1]:g} s" if moment[0] == "time" else f"front: {moment[1]}"
            rows.append([bed, what, number(at, 0, ""), *texts])
    head = ["Bed", "Handed over", "At, s", "v0.7.0, 60 m", "Independent, 60 m", "v0.7.0, 30 m",
            "Independent, 30 m"]  # fmt: skip
    return table(head, rows)


def t_steps(record: Record) -> str:
    rows = []
    for bed in sorted({run["options"]["bed"] for run in record.raw["runs"]
                       if run["part"] == "steps"}):  # fmt: skip
        amount = record.find("at", part="steps", bed=bed)[0]["options"]["amount"]
        for dx in CELLS_M:
            for setting in MEASURED:
                texts = []
                for place in PLACES[::2]:
                    times = [
                        arrival_at(record, bed, amount, "solver", dx, place,
                                   record.settings[setting], cfl)[1]
                        for cfl in (None, 0.225, 0.1)
                    ]  # fmt: skip
                    texts.append(", ".join(number(each, 0) for each in times))
                rows.append([bed, f"{dx:g} m", setting, *texts])
    return table(["Bed", "Cells", "Setting", "Grid at 0", "Grid at 1/2"], rows)


def t_energy(record: Record) -> str:
    rows = []
    for run in record.find("energy"):
        has = run["options"]
        rows.append([has["bed"], f"{has['dx']:g} m", f"{has['cfl']:g}",
                     "two stages" if has.get("switches") else "v0.7.0",
                     f"{100.0 * (run['result']['greatest_energy'] - 1.0):+.3f}",
                     f"{100.0 * (run['result']['energy_at_the_end'] - 1.0):+.1f}"])  # fmt: skip
    return table(["Bed", "Cells", "CFL number", "Step", "Greatest gain, %", "At the end, %"], rows)


def t_valleys(record: Record) -> str:
    rows = []
    names = sorted({run["options"]["name"] for run in record.find("valley")})
    for name in names:
        for dx in CELLS_M:
            base = record.one("valley", name=name, dx=dx, switches=[])
            if not base:
                continue
            texts = []
            for setting in MEASURED[1:]:
                found = record.one("valley", name=name, dx=dx, switches=record.settings[setting])
                if not found or "failed" in found:
                    texts.append("failed" if found else "")
                    continue
                moved = [100.0 * (a / b - 1.0) for a, b in
                         zip(found["arrival_s"], base["arrival_s"], strict=True)]  # fmt: skip
                texts.append(", ".join(signed(each, 2) for each in moved))
            rows.append([name, f"{dx:g} m", ", ".join(number(t, 1) for t in base["arrival_s"]),
                         *texts])  # fmt: skip
    return table(["Valley", "Cells", "v0.7.0 at 2, 5 and 10 km, s", *MEASURED[1:]], rows)


def t_rest(record: Record) -> str:
    rows = []
    for what in ("lake", "sheet at 0.5", "sheet at 0.99", "slab at 0.5"):
        for dx in CELLS_M:
            texts = []
            for setting in MEASURED:
                found = record.one("rest", what=what, dx=dx, switches=record.settings[setting])
                if not found or "failed" in found:
                    texts.append("failed" if found else "")
                    continue
                speed, change = found["fastest_m_s"], found["largest_change_m"]
                texts.append(f"{speed:.2g} m/s, {change:.2g} m")
            rows.append([what, f"{dx:g} m", *texts])
    return table(["At rest", "Cells", *MEASURED], rows)


def t_flights(record: Record) -> str:
    rows = []
    for name in sorted({run["options"]["name"] for run in record.find("flight")}):
        reference = record.one("flight", name=name, scheme="reference")
        due = reference and reference.get("arrival_s")
        for dx in CELLS_M:
            texts = []
            for setting in MEASURED:
                found = [
                    record.one("flight", name=name, dx=dx, scheme="solver", place=place,
                               switches=record.settings[setting])
                    for place in PLACES
                ]  # fmt: skip
                times = [each and each.get("arrival_s") for each in found]
                if due:
                    texts.append(spread([None if t is None else 100.0 * (t / due - 1.0)
                                         for t in times], 0))  # fmt: skip
                else:
                    texts.append(", ".join(number(t, 0) for t in times))
            rows.append([name, number(due, 0), f"{dx:g} m", *texts])
    return table(["Drops", "Reference, s", "Cells", *MEASURED], rows)


def t_traps(record: Record) -> str:
    rows = []
    for run in record.find("trap", switches=[]):
        has = run["options"]
        texts = []
        for setting in MEASURED:
            found = record.one("trap", height=has["height"], slope=has["slope"], mu=has["mu"],
                               offset=has["offset"], slabs=has["slabs"],
                               switches=record.settings[setting])  # fmt: skip
            if not found or "failed" in found:
                texts.append("failed" if found else "")
                continue
            texts.append(", ".join(
                number(bed.get(cells), 0, "") for bed in found.values() for cells in ("60", "30")
            ))  # fmt: skip
        rows.append([f"{has['height']:g} m slab, slope {has['slope']:g}, drop moved "
                     f"{has['offset']:g} m, {has['slabs']} in a row", *texts])  # fmt: skip
    return table(["Bed", *MEASURED], rows)


def t_mass(record: Record) -> str:
    """Over every run of the record that reports it: the greatest change of the volume as a share
    of itself, and how often a depth below zero had to be mended."""
    rows = []
    for setting in MEASURED:
        wanted = record.settings[setting]
        runs = [
            run["result"] for run in record.runs
            if run["options"].get("scheme", "solver") == "solver"
            and (run["options"].get("switches") or []) == wanted
            and isinstance(run["result"], dict) and "mass_error" in run["result"]
        ]  # fmt: skip
        told = [each["repairs"] for each in runs if each.get("repairs") is not None]
        rows.append([setting, str(len(runs)),
                     f"{max((abs(each['mass_error']) for each in runs), default=0.0):.1e}",
                     str(len(told)), str(sum(told))])  # fmt: skip
    head = ["Setting", "Runs", "Greatest change of volume", "Runs that count mended depths",
            "Depths mended"]  # fmt: skip
    return table(head, rows)


def t_cost(record: Record) -> str:
    hours = record.raw["processor_hours"]
    rows = [["Runs in the record", str(len(record.runs))],
            ["Runs that failed", str(record.raw["runs_that_failed"])],
            ["Processor time of those runs, hours", f"{hours:.1f}"]]  # fmt: skip
    return table(["", ""], rows)


def t_time(record: Record) -> str:
    rows = []
    for cells in (60, 200):
        base = record.one("time", cells=cells, switches=["plain"])
        texts = []
        for setting in MEASURED[1:]:
            found = record.one("time", cells=cells, switches=record.settings[setting])
            if not found or not base:
                texts.append("")
                continue
            a, b = found["ms_per_step"][1], base["ms_per_step"][1]
            texts.append(f"{a:.1f} ms, {a / b:.2f} times")
        rows.append([f"{cells} cells a side", number(base and base["ms_per_step"][1], 1, ""),
                     *texts])  # fmt: skip
    return table(["Field", "Plain step, ms", *MEASURED[1:]], rows)


def test_names(setting: str) -> str:
    """A setting as its junit file names it: `tests_<name>.xml`, blanks as underscores."""
    return "plain" if setting == "v0.7.0" else setting.replace(",", "")


def t_tests(record: Record) -> str:
    tests = record.raw.get("tests")
    if not tests:
        return "No test run is in the record."
    rows = []
    named = [(setting, test_names(setting)) for setting in record.settings]
    for label, name in (("v0.7.0 compiled", "v070 compiled"), *named):
        found = tests.get(name)
        if not found:
            continue
        label = "v0.7.0 by the reference step" if name == "plain" else label
        rows.append([label, str(found["tests"]), str(found["missed"]),
                     str(len(found["met_in_v0.7.0_and_missed_here"])),
                     str(len(found["missed_in_v0.7.0_and_met_here"]))])  # fmt: skip
    return table(["Setting", "Tests", "Missed", "Lost (met by v0.7.0)", "Gained"], rows)


def t_lost(record: Record) -> str:
    tests = record.raw.get("tests")
    if not tests:
        return "No test run is in the record."
    rows = []
    for column, word in (("met_in_v0.7.0_and_missed_here", "lost"),
                         ("missed_in_v0.7.0_and_met_here", "gained")):  # fmt: skip
        names: dict[str, list[str]] = {}
        for setting in record.settings:
            for test in tests.get(test_names(setting), {}).get(column, []):
                names.setdefault(test, []).append(setting)
        rows += [
            [word, f"`{test}`", "; ".join(settings)] for test, settings in sorted(names.items())
        ]
    return table(["", "Test", "With"], rows)


def tables(record: Record) -> dict[str, str]:
    made: dict[str, Callable[[], str]] = {
        "critical": lambda: t_critical(record),
        "climb": lambda: t_climb(record),
        "tip": lambda: t_tip(record),
        "pass own": lambda: t_pass_own(record),
        "wedge": lambda: t_wedge(record),
        "reference": lambda: t_reference(record),
        "limits": lambda: t_limits(record),
        "limits at one place": lambda: t_limits_one_place(record),
        "verdict": lambda: t_verdict(record),
        "at": lambda: t_at(record),
        "by depth": lambda: t_by_depth(record),
        "handed": lambda: t_handed(record),
        "steps": lambda: t_steps(record),
        "energy": lambda: t_energy(record),
        "valleys": lambda: t_valleys(record),
        "rest": lambda: t_rest(record),
        "flights": lambda: t_flights(record),
        "traps": lambda: t_traps(record),
        "time": lambda: t_time(record),
        "mass": lambda: t_mass(record),
        "cost": lambda: t_cost(record),
        "tests": lambda: t_tests(record),
        "lost": lambda: t_lost(record),
        "held limits": lambda: t_limits(record, held=True),
        "held verdict": lambda: t_verdict(record, held=True),
        "held at": lambda: t_at(record, held=True),
    }
    for bed in cause_beds(record):
        made[f"cause {bed}"] = lambda bed=bed: t_cause(record, bed)  # type: ignore[misc]
    return {name: make() for name, make in made.items()}


BLOCK = re.compile(r"(<!-- table ([^>]+?) -->\n)((?:(?!<!-- )[^\n]*\n)*)(<!-- end -->)")
"""A table of the page: its opening line, its rows, its closing line. The rows are lines that
open no comment, so an empty table cannot take the text up to the next one with it."""


def with_tables(page: str, made: dict[str, str]) -> str:
    def put(match: re.Match[str]) -> str:
        name = match.group(2)
        if name not in made:
            raise KeyError(f"the page asks for a table the record cannot give: {name}")
        return match.group(1) + made[name] + "\n" + match.group(4)

    return BLOCK.sub(put, page)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    recording = sub.add_parser("record")
    recording.add_argument("--work", type=Path, required=True)
    recording.add_argument("--tests", type=Path, help="folder of tests_<setting>.xml")
    sub.add_parser("page")
    sub.add_parser("check")
    showing = sub.add_parser("show")
    showing.add_argument("name", nargs="?")
    options = parser.parse_args()
    if options.command == "record":
        record = make_record(options.work, options.tests)
        RECORD.write_text(json.dumps(record, indent=None, separators=(",", ":")) + "\n", "utf-8")
        sys.stdout.write(f"wrote {RECORD.relative_to(REPO)}: {len(record['runs'])} runs\n")
        return
    made = tables(Record(json.loads(RECORD.read_text(encoding="utf-8"))))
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
        sys.stdout.write("a table of the page is not what the record gives\n")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
