"""Made-up strips on which a "not before" time is too late: what a second agent built.

The first count of `scripts/runout_not_before.py` found no "not before" time too late on a bed along
the grid without a pass. A second AI agent, which had no part in that work, then built the beds
below: a sill that the flow only just crosses. They are kept here so that anybody can run them.

    nice -n 19 python scripts/runout_not_before_refuted.py

It writes `reports/runout/not_before_refuted_v<solver version>.json`, with one process, in a few
minutes. The beds are run and judged by the functions of `runout_not_before.py`.

**Every bed is made up, and each was tuned to fail**: the depth of the release was moved until the
flow just crosses the sill. They show that the statement can fail, and say nothing about how
often. No Langtang arrival or reach is read or used. It is not r.avaflow. Written by AI agents; no
person has reviewed it.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]
for folder in (REPO, REPO / "tests" / "unit" / "models", REPO / "scripts"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

import runout_not_before as study  # noqa: E402

from serac.models.runout import not_before as nb  # noqa: E402
from serac.models.runout.params import SOLVER_VERSION  # noqa: E402

RECORD = REPO / "reports" / "runout" / f"not_before_refuted_v{SOLVER_VERSION}.json"
CLIMB_M, CREST_M, BEYOND = 150.0, 120.0, (240.0, 9.0)


def sill(fall: float, back: float, rise: float) -> tuple[list[tuple[float, float]], list[float]]:
    """Corners of a floor that falls evenly, climbs `rise` over 150 m to a level crest of 120 m
    that begins `back` metres after the head, and falls 9 m over the next 240 m. The stations are
    the end of the crest and the foot behind it."""
    points = [(0.0, fall * study.HEAD_M), (study.HEAD_M + back, -fall * back)]
    x, z = study.HEAD_M + back + CLIMB_M, -fall * back + rise
    points += [(x, z), (x + CREST_M, z)]
    crest = x + CREST_M
    x, z = crest + BEYOND[0], z - BEYOND[1]
    points += [(x, z), (x + 900.0, z - fall * 900.0)]
    return points, [crest, crest + BEYOND[0]]


def sill_bed(
    fall: float, back: float, rise: float, mu: float, xi: float, depth: float
) -> dict[str, Any]:
    points, stations = sill(fall, back, rise)
    return {
        "points": points, "stations": stations, "fall": fall, "mu": mu, "xi": xi, "depth": depth,
        "order": "", "in_the_ranges_of_the_plan": "fall, mu, xi, depth and height are, when the "
        "fall is 2 % or more; the shape of the sill and the place of the stations are not",
    }  # fmt: skip


def drawn_bed(
    fall: float, mu: float, xi: float, depth: float, first: float, height: float
) -> dict[str, Any]:
    """A valley of the plan's own shapes, every number inside the ranges of its generator."""
    return {
        "order": "ESPE", "fall": fall, "mu": mu, "xi": xi, "depth": depth,
        "stretches": [
            {"kind": "E", "length": first},
            {"kind": "S", "length": 900.0, "sill": height},
            {"kind": "P", "length": 900.0, "wave": 2.0, "period": 300.0},
            {"kind": "E", "length": 900.0},
        ],
        "in_the_ranges_of_the_plan": "yes, all of it; the depth was tuned",
    }  # fmt: skip


BEDS: dict[str, dict[str, Any]] = {
    "sill of 7 m, fall 0.5 %, depth 34.4 m": sill_bed(0.005, 1500.0, 7.0, 0.012, 1300.0, 34.4),
    "sill of 7 m, fall 0.5 %, depth 36.1 m": sill_bed(0.005, 1500.0, 7.0, 0.012, 1300.0, 36.1),
    "sill of 10 m, fall 2 %, depth 46.4 m": sill_bed(0.02, 1500.0, 10.0, 0.03, 1300.0, 46.4),
    "sill of 10 m, fall 2 %, depth 48.7 m": sill_bed(0.02, 1500.0, 10.0, 0.03, 1300.0, 48.7),
    "drawn shapes, sill of 13 m, depth 75.3 m": drawn_bed(0.03, 0.05, 1000.0, 75.3, 1200.0, 13.0),
    "drawn shapes, sill of 13 m, depth 76 m": drawn_bed(0.03, 0.05, 1000.0, 76.0, 1200.0, 13.0),
    "drawn shapes, sill of 12 m, depth 59.7 m": drawn_bed(0.02, 0.03, 1300.0, 59.7, 1500.0, 12.0),
}


def run(bed: dict[str, Any], table: list[dict[str, Any]]) -> dict[str, Any]:
    fine, coarse = (
        study.run_valley(bed, "reference", dx, 0.0)["arrival_s"] for dx in study.STRIP_REFERENCE_M
    )
    out: dict[str, Any] = {"made_of": bed, "reference_s": fine, "reference_at_7.5_m_s": coarse}
    out["runs"] = {}
    for dx in study.CELLS_M:
        stations = []
        for place in study.PLACES:
            found = study.run_valley(bed, "solver", dx, place * dx)["arrival_s"]
            judged = [
                study.judge(
                    arrival,
                    fine[i],
                    study.moved(fine[i], coarse[i]),
                    study.strip_path(bed, dx, place * dx, i),
                    table,
                )
                for i, arrival in enumerate(found)
            ]
            out["runs"][f"{dx:g} m, place {place:g}"] = judged
            stations += judged
        out[f"summary at {dx:g} m"] = study.summary(stations)
    return out


def main() -> None:
    table = nb.load_table(study.TABLE)
    beds = {}
    for name, bed in BEDS.items():
        beds[name] = run(bed, table)
        sys.stdout.write(f"{name}\n")
        sys.stdout.flush()
    record = {
        "provenance": "simulated",
        "generated_by": "scripts/runout_not_before_refuted.py",
        "plan": "reports/runout/NOT_BEFORE_PLAN.md, section 7",
        "solver": f"serac-swe-voellmy v{SOLVER_VERSION}",
        "what_it_is": "Made-up strips along the grid, without a pass, on which the 'not before' "
        "time of serac.models.runout.not_before is later than the reference. Built by a second "
        "AI agent to refute the first count. Not r.avaflow. No Langtang arrival or reach was "
        "read. No person has reviewed it.",
        "limits": "Each bed was tuned to fail: the depth of the release was moved until the flow "
        "just crosses the sill. They show that the statement can fail and not how often.",
        "units": "T over reference: 1 is the reference arrival, above 1 is too late",
        "beds": beds,
    }
    RECORD.write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")
    sys.stdout.write(f"wrote {RECORD.relative_to(REPO)}\n")


if __name__ == "__main__":
    main()
