"""The baseline table in words. Every number in it comes from `baselines.json`."""

from __future__ import annotations

import math
from collections.abc import Mapping
from typing import Any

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
        "(`PREREGISTRATION.md`, sections 8 and 9). The score is the ranked probability score in "
        "natural-log units: 0 is perfect, and for a single-valued forecast 0.10 means about 10% "
        "off. B2, B4 and B5 never saw the site they are scored on. "
        '"Miss" means the whole observed interval lies outside the forecast\'s central 90%; B1 '
        "and B3 give one value and no interval, so it does not apply to them.",
        "",
        "| Site | Endpoint | Observed | Baseline | Median forecast | Central 90% | Score | Miss |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for site, entry in table.items():
        for endpoint, rows in entry["endpoints"].items():
            if endpoint == "footprint":
                continue
            unit = UNITS[rows["quantity"]]
            low, high = rows["observed"]
            star = " (primary)" if endpoint == entry["primary_endpoint"] else ""
            for name in ("B1", "B2", "B3", "B4", "B5"):
                if name not in rows:
                    continue
                row = rows[name]
                single = name in ("B1", "B3")
                interval = "-" if single else f"{_number(row['low90'])} to {_number(row['high90'])}"
                miss = "-" if single else ("yes" if row["miss"] else "no")
                off = row.get("beyond_path_share", 0.0)
                note = f"; {off:.0%} ran off the path" if off else ""
                lines.append(
                    f"| {site} | {endpoint}{star} | {_number(low)} to {_number(high)} {unit} | "
                    f"{name} | {_number(row['median'])}{note} | {interval} | "
                    f"{row['score_ln']:.2f} | {miss} |"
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
            ((n, row["score_ln"]) for n, row in rows.items() if isinstance(row, dict)),
            key=lambda pair: pair[1],
        )
        least = entry["best_possible_score_ln"]
        lines.append(
            f"| {site} | {entry['primary_endpoint']} | {name} | {score:.3f} | {least:.3f} | "
            f"{1 - least / score:+.2f} |"
        )
    lines += ["", "## Footprints, B3 only", ""]
    for site, entry in table.items():
        row = entry["endpoints"].get("footprint", {}).get("B3")
        if row is None:
            continue
        if "score_km2" in row:
            lines.append(
                f"- {site}: squared error {row['score_km2']:.2f} km2. Forecasting nothing at all "
                f"scores {row['score_km2_if_nothing_forecast']:.2f} km2. B3 covers "
                f"{row['forecast_km2']:.2f} km2 of a mapped {row['observed_km2']:.2f} km2."
            )
        elif "score_pairs" in row:
            lines.append(
                f"- {site}: {row['score_pairs']:.3f} on {row['pairs']} pairs of points either side "
                "of the trimlines, where a coin flip scores 0.25."
            )
        else:
            lines.append(f"- {site}: not scored; {row['why']}.")
    return "\n".join(lines) + "\n"
