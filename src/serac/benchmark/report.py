"""The baseline table in words. Every number in it comes from `baselines.json`."""

from __future__ import annotations

import math
from collections.abc import Mapping
from typing import Any

NAMES = ("B1", "B1s", "B2", "B3", "B3s", "B4", "B5", "B7")
UNITS = {"reach_km": "km", "arrival_s": "s", "area_km2": "km2"}


def _number(value: float | None) -> str:
    if value is None or not math.isfinite(value):
        return "never"
    return f"{value:.0f}" if abs(value) >= 100 else f"{value:.2f}"


def render_baselines(table: Mapping[str, Any]) -> str:
    lines = [
        "# Baselines on the real events",
        "",
        "Written by `serac benchmark baselines`; do not edit. The numbers are in `baselines.json`.",
        "",
        "No runout model was run. These are the scores M4 will have to beat "
        "(`PREREGISTRATION.md`, sections 8 and 9). The score is the ranked probability "
        "score in natural-log units, and 0 is perfect. B1 and B3 state one number each; B1s "
        "and B3s are the same laws with a spread, and M4 has to beat both. B2, B4, B5 and "
        'B7, and the spread of B1s, never saw the site they are scored on. "Median off by" '
        "is how far the median lies outside the observed interval, in ln units; M4 has to "
        'be no further out than the baseline with the best score. "Miss" means the whole '
        "observed interval lies outside the forecast's central 90%, which any single number "
        "that is not exactly right does.",
        "",
        "| Site | Endpoint | Observed | Baseline | Median forecast | Central 90% | Score | "
        "Median off by | Miss |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for site, entry in table.items():
        for endpoint, rows in entry["endpoints"].items():
            if endpoint == "footprint":
                continue
            unit = UNITS[rows["quantity"]]
            low, high = rows["observed"]
            star = " (primary)" if endpoint == entry["primary_endpoint"] else ""
            for name in NAMES:
                if name not in rows:
                    continue
                row = rows[name]
                interval = f"{_number(row['low90'])} to {_number(row['high90'])}"
                miss = "yes" if row["miss"] else "no"
                off = row.get("beyond_path_share", 0.0)
                note = f"; {off:.0%} ran off the path" if off else ""
                lines.append(
                    f"| {site} | {endpoint}{star} | {_number(low)} to {_number(high)} {unit} | "
                    f"{name} | {_number(row['median'])}{note} | {interval} | "
                    f"{row['score_ln']:.2f} | {row['median_error_ln']:.2f} | {miss} |"
                )
    beside = [
        (f"{site}, {endpoint}", rows["caveat"])
        for site, entry in table.items()
        for endpoint, rows in entry["endpoints"].items()
        if "caveat" in rows
    ]
    if beside:
        lines += ["", "## Read beside the scores", ""]
        lines += [f"- {where}: {caveat}" for where, caveat in beside]
    contested = [
        (site, endpoint, label, one)
        for site, entry in table.items()
        for endpoint, rows in entry["endpoints"].items()
        for label, one in rows.get("by_reading", {}).items()
    ]
    if contested:
        lines += [
            "",
            "## Contested observations, one reading at a time",
            "",
            "The table above uses the span of all readings. A rule that comes out differently "
            "under two of these is reported as inconclusive (`AMENDMENTS.md`, A2).",
            "",
            "| Site | Endpoint | Reading | Observed | Scores |",
            "|---|---|---|---|---|",
        ]
    for site, endpoint, label, one in contested:
        unit = UNITS[table[site]["endpoints"][endpoint]["quantity"]]
        low, high = one["observed"]
        scores = ", ".join(f"{n} {one[n]['score_ln']:.2f}" for n in NAMES if n in one)
        lines.append(
            f"| {site} | {endpoint} | {label} | {_number(low)} to {_number(high)} {unit} | "
            f"{scores} |"
        )
    lines += [
        "",
        "## What a perfect model could score",
        "",
        "Section 6.4 blurs every M4 prediction by a fixed error before scoring it. The last column "
        "is the least score left after that blur, for a model centred with the answer in hand. The "
        "gap is the most that M4 could win by on the primary endpoint; the best skill is that gap "
        "as a share of the baseline's score.",
        "",
        "| Site | Primary endpoint | Best baseline | Its score | Least possible | Best skill |",
        "|---|---|---|---|---|---|",
    ]
    for site, entry in table.items():
        rows = entry["endpoints"][entry["primary_endpoint"]]
        name, score = min(
            ((n, rows[n]["score_ln"]) for n in NAMES if n in rows),
            key=lambda pair: pair[1],
        )
        least = entry["best_possible_score_ln"]
        lines.append(
            f"| {site} | {entry['primary_endpoint']} | {name} | {score:.3f} | {least:.3f} | "
            f"{1 - least / score:+.2f} |"
        )
    lines += ["", "## Footprints", ""]
    maps = [
        (f"{site}, {name}", row)
        for site, entry in table.items()
        for name, row in entry["endpoints"].get("footprint", {}).items()
        if row is not None
    ]
    if any(row.get("traced_ground_only") for _, row in maps):
        lines += [
            "Areas and scores marked with a star count only the ground that was traced "
            "(`AMENDMENTS.md`, A26). A baseline that floods the valley above it is not penalised "
            "for that.",
            "",
        ]
    for site, row in maps:
        if "score_km2" in row:
            star = "*" if row["traced_ground_only"] else ""
            lines.append(
                f"- {site}{star}: squared error {row['score_km2']:.2f} km2. Forecasting nothing at "
                f"all scores {row['score_km2_if_nothing_forecast']:.2f} km2. It covers "
                f"{row['forecast_km2']:.2f} km2 of a mapped {row['observed_km2']:.2f} km2."
            )
        elif "score_pairs" in row:
            lines.append(
                f"- {site}: {row['score_pairs']:.3f} on {row['pairs']} pairs of points either side "
                "of the trimlines, where a coin flip scores 0.25."
            )
        else:
            lines.append(f"- {site}: not scored; {row['why']}.")
    caveats = {name.split(",")[0]: row["caveat"] for name, row in maps if "caveat" in row}
    lines += [f"- {site}, read beside the score: {caveat}" for site, caveat in caveats.items()]
    return "\n".join(lines) + "\n"
