"""The calibration report as a page: `calibration.md`, made from `calibration.json` alone.

It repeats the numbers and passes no judgement. `serac.validation.runout_v2` renders the committed
report again and compares, so the page cannot be edited apart from the numbers it shows.

`reports/runout_v2/PREREGISTRATION.md`, section 3.5.
"""

from __future__ import annotations

from typing import Any

from serac.models.runout.design_v2 import REGIME_SPLIT_MU
from serac.models.runout.library import ARRIVAL_DEPTH_M
from serac.models.runout.params import not_ravaflow

RENDERED_FILENAME = "calibration.md"
FOLD_MISSES_ACCEPTED = (0.02, 0.08)
"""G-cov's region for each side, printed beside the counts. The gate has its own."""


def _show(value: float | None, digits: int = 1, scale: float = 1.0) -> str:
    return "none" if value is None else f"{value * scale:.{digits}f}"


def _span(pair: list[int] | None) -> str:
    return "none" if pair is None else f"{pair[0]} to {pair[1]}"


def _markdown_table(header: str, rows: list[list[Any]]) -> list[str]:
    names = header.split(" | ")
    lines = [names, ["---"] * len(names), *rows]
    return [*("| " + " | ".join(str(cell) for cell in line) + " |" for line in lines), ""]


def _miss_tables(block: dict[str, Any], *, folds: bool) -> list[str]:
    """How often each bound was missed, by the library's own folds and by fresh members."""
    rows, twins = block["rows"], block["twins"]
    out = []
    if folds:
        low, high = FOLD_MISSES_ACCEPTED
        out += [
            "Bounds from seven eighths of the library, missed by members of the last eighth.",
            f"Accepted: {low:.0%} to {high:.0%} on each side, for the population `all` where at",
            "least 100 members arrive.",
            "",
            *_markdown_table(
                "transect | population | scored | below the lower bound | above the upper bound",
                [
                    [row["transect"], row["population"], scored]
                    + [
                        f"{row['folds'][side]} ({row['folds'][side] / scored:.1%})"
                        if scored
                        else "none"
                        for side in ("below_low", "above_high")
                    ]
                    for row in rows
                    for scored in [row["folds"]["arrived"]]
                ],
            ),
        ]
    out += [
        "The whole library's bounds, missed by members of a fresh block. The accepted regions hold",
        "99 % of cases. The gate judges the population `all`.",
        "",
        *_markdown_table(
            "transect | population | members | arrived | accepted | below the lower bound | "
            "above the upper bound | accepted on each side",
            [
                [
                    row["transect"],
                    row["population"],
                    new["members"],
                    new["arrived"],
                    _span(new["arrived_region"]),
                    new["below_low"],
                    new["above_high"],
                    _span(new["miss_region"]),
                ]
                for row in rows
                for new in [row["verification"]]
            ],
        ),
    ]
    if block["unreached"]:
        out += [
            "Transects that no library member reaches, and the fresh members that do.",
            "",
            *_markdown_table(
                "transect | library members | fresh members | arrived | accepted",
                [
                    [
                        *(row[k] for k in ("transect", "selected", "members", "arrived")),
                        _span(row["arrived_region"]),
                    ]
                    for row in block["unreached"]
                ],
            ),
        ]
    out += [
        "Each fresh member as the truth, seen through a noisy volume and a noisy first arrival.",
        "The gate counts one where no member arrives as a miss on each side.",
        "",
        *_markdown_table(
            "transect | forecasts scored | no member arrives | misses expected on each side | "
            "below the lower bound | above the upper bound | accepted on each side",
            [
                [
                    twin["transect"],
                    twin["twins"],
                    twin["no_member_arrives"],
                    _show(twin["expected_misses"]),
                    twin["below_low"],
                    twin["above_high"],
                    _span(twin["miss_region"]),
                ]
                for twin in twins
            ],
        ),
    ]
    return out


def render(report: dict[str, Any]) -> str:
    """The report as markdown, from its numbers alone. It passes no judgement."""
    rows = report["rows"]
    lines = ["# Calibration of the v2 runout forecast", ""]
    if report["provenance"] != "derived":
        lines += [f"**{report['provenance'].upper()}. No number here describes any flow.**", ""]
    lines += [
        "Written from `calibration.json` and not by hand.",
        "",
        not_ravaflow(report["solver_version"]),
        "",
        "It says how well the forecast covers **the simulator** under the stated prior. It says",
        "nothing about a real flow. Whether a number is good enough is decided by",
        "`serac validate runout`, which works each one out again.",
        "",
        f"- Selection: {report['selection']}",
        f"- Library table: sha256 `{report['library_sha256']}`",
        f"- Verification table: sha256 `{report['verification_sha256']}`",
        f"- Solver source: sha256 `{report['solver_source_sha256']}`",
        "",
        "## Members and reach",
        "",
        f"Regime A is mu below {REGIME_SPLIT_MU:g} and B is mu from there up. For `all`, the",
        "limits span those of the two regimes.",
        "",
        *_markdown_table(
            "transect | population | selected | arrived | stopped short | censored | failed | "
            "reach | limits",
            [
                [
                    *(row[k] for k in ("transect", "population", "selected", "arrived")),
                    *(row[k] for k in ("stopped_short", "censored", "failed")),
                    _show(row["reach"][1], 3),
                    f"{row['reach'][0]:.3f} to {row['reach'][2]:.3f}",
                ]
                for row in rows
            ],
        ),
        "## Arrival bounds, in minutes",
        "",
        "Before and after the allowances for the grid and for the bed. The last column is the miss",
        "probability on each side that 95 % of such ensembles stay below.",
        "",
        *_markdown_table(
            "transect | population | rank | low | median | high | published low | published high | "
            "cut off by the horizon | miss limit",
            [
                [
                    row["transect"],
                    row["population"],
                    row["rank"],
                    *(_show(row[k], 1, 1 / 60) for k in ("low_s", "best_s", "high_s")),
                    _show(row["published_low_min"]),
                    _show(row["published_high_min"]),
                    f"{row['cut_off']:.1%}",
                    f"{row['miss_limit']:.1%}",
                ]
                for row in rows
            ],
        ),
        "## Misses, before the allowances",
        "",
        *_miss_tables(report, folds=True),
    ]
    if report["second"] is not None:
        lines += [
            "## Misses in the second verification block",
            "",
            "Run after a failure of the first. Table: sha256",
            f"`{report['second']['verification_sha256']}`",
            "",
            *_miss_tables(report["second"], folds=False),
        ]
    default, after = (report["scores"][k] for k in ("default", "after_first_arrival"))
    lines += [
        "## The brief's scores of a single most likely outcome",
        "",
        *_markdown_table(
            "score | by default | after a first arrival",
            [
                ["median overlap of the area under more than 1 m"]
                + [_show(s["median_iou"], 3) for s in (default, after)],
                *(
                    [
                        f"mean arrival error at {row['transect']}, s",
                        *(_show(s["arrival_mae_s"][row["transect"]], 0) for s in (default, after)),
                    ]
                    for row in report["definition"]
                ),
            ],
        ),
        f"## If arrival were another depth than {ARRIVAL_DEPTH_M:g} m",
        "",
        "Members of the library that pass each depth, and the median of the natural logarithm of",
        "the time to that depth over the time to the one in use.",
        "",
        *_markdown_table(
            f"transect | pass 2 cm | pass {ARRIVAL_DEPTH_M:g} m | pass 2 m | log ratio, 2 cm | "
            "log ratio, 2 m",
            [
                [
                    *(row[k] for k in ("transect", "reach_2cm", "arrived", "reach_2m")),
                    *(_show(row[f"{k}_median_log_ratio"], 3) for k in ("2cm", "2m")),
                ]
                for row in report["definition"]
            ],
        ),
    ]
    if report["entrainment"] is not None:
        lines += [
            "## Effect of the entrainment closure",
            "",
            "Pairs of members with and without it. Logarithms of the value with it over the value",
            "without it, where both arrive. No forecast uses this.",
            "",
            *_markdown_table(
                "transect | pairs | both arrive | only with | only without | arrival, median | "
                "arrival, 90th percentile of the size | depth, median | "
                "depth, 90th percentile of the size",
                [
                    [
                        *(row[k] for k in ("transect", "pairs", "both_arrive")),
                        *(row[k] for k in ("only_with", "only_without")),
                        *(
                            _show(row[f"{what}_{k}"], 3)
                            for what in ("arrival", "depth")
                            for k in ("median_log_ratio", "p90_abs_log_ratio")
                        ),
                    ]
                    for row in report["entrainment"]
                ],
            ),
        ]
    return "\n".join(lines).rstrip("\n") + "\n"
