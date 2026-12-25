"""Write the committed outputs of the path calibration from the working directory.

    python scripts/report_lfh_paths.py --work DIR

`measurements.jsonl.gz`, `calibration_table.json`, `calibration_table.md`, `verdict.json` and
`results.json` under `reports/lfh_paths/`. The prose is `RESULTS.md`, written by hand from these.
"""
# ruff: noqa: T201

from __future__ import annotations

import argparse
import gzip
import json
from collections import Counter
from pathlib import Path
from typing import Any

import analyse_lfh_paths as registered
import measure_lfh_paths as raw
import numpy as np

OUT = raw.REPO / "reports/lfh_paths"
REVISED = "explore_final"


def rounded(value: Any, digits: int = 3) -> Any:
    if isinstance(value, float):
        return round(value, digits)
    if isinstance(value, dict):
        return {k: rounded(v, digits) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [rounded(v, digits) for v in value]
    return value


def load(work: Path, name: str) -> Any:
    return json.loads((work / name).read_text())


def write(name: str, document: Any) -> None:
    text = json.dumps(rounded(document), indent=1, sort_keys=False) + "\n"
    (OUT / name).write_text(text)
    print(name, len(text))


def amplitude_table() -> dict[str, dict[str, Any]]:
    """Broadband observed over PREM amplitude per station and wave, wherever it is usable.

    The correlation rule is waived: the amplitude is the one at the best alignment, so a poor
    match biases it. `median_correlation` says how poor.
    """
    out: dict[str, dict[str, Any]] = {}
    chosen = [
        r for r in registered.rows()
        if r["period_s"] is None and r["component"] in registered.WAVE
        and r["station"] in raw.PRIMARY and r["snr"] >= 5.0 and r["node_ratio"] >= 0.3
        and r["amplitude_stable"] and r["amplitude_ratio"] is not None
        and raw.EVENTS[r["event_id"]]["tier"] == "A"
    ]  # fmt: skip
    for key in sorted({(r["station"], registered.WAVE[r["component"]]) for r in chosen}):
        mine = [r for r in chosen if (r["station"], registered.WAVE[r["component"]]) == key]
        logs = np.log([r["amplitude_ratio"] for r in mine])
        out["/".join(key)] = {
            "n": len(mine),
            "median": float(np.exp(np.median(logs))),
            "scatter_factor": float(np.exp(1.4826 * np.median(np.abs(logs - np.median(logs)))))
            if len(mine) >= 3
            else None,
            "median_correlation": float(np.median([r["correlation"] for r in mine])),
        }
    return out


def loss() -> dict[str, Any]:
    """Why broadband Rayleigh measurements at primary stations fell, tier A."""
    mine = [
        r for r in registered.rows()
        if r["period_s"] is None and r["component"] == "Z" and r["station"] in raw.PRIMARY
        and raw.EVENTS[r["event_id"]]["tier"] == "A"
    ]  # fmt: skip
    reasons: Counter[str] = Counter()
    for r in mine:
        reasons.update(r["failed"] + r["excluded"])
    strong = [r for r in mine if r["snr"] >= 5.0]
    return {
        "measured": len(mine),
        "passing": sum(not r["failed"] and not r["excluded"] for r in mine),
        "reasons": dict(reasons),
        "with_snr_5": len(strong),
        "with_snr_5_and_correlation_below_0.7": sum(r["correlation"] < 0.7 for r in strong),
        "median_snr_of_those_below_0.7": float(
            np.median([r["snr"] for r in strong if r["correlation"] < 0.7])
        ),
    }


def scored(work: Path, folder: str) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for p in ("20", "40", "60"):
        document = load(work, f"{folder}/scores_{p}.json")
        out[f"{p}-150 s"] = {
            "events": len(document["channels"]),
            "channels": sum(len(c) for c in document["channels"].values()),
            **{
                f"leave_one_{fold}_out": {
                    method: {
                        "median_vr": row["median_vr"],
                        "gain_over_none": row["gain_over_none"],
                        "median_abs_event_shift_s": float(
                            np.median(np.abs(list(row["shift_s"].values())))
                        ),
                        "per_event": row["score"],
                    }
                    for method, row in body.items()
                }
                for fold, body in document["folds"].items()
            },
        }
    return out


def force_test(work: Path, folder: str) -> dict[str, Any]:
    return {
        f"{p}-150 s": {
            k: v
            for k, v in load(work, f"{folder}/force_{p}.json").items()
            if k != "langtang_delay_s"
        }
        for p in ("20", "40", "60")
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--work", type=Path, required=True)
    work = parser.parse_args().work
    registered.WORK = work

    lines = "\n".join(json.dumps(rounded(r)) for r in registered.rows()) + "\n"
    (OUT / "measurements.jsonl.gz").write_bytes(gzip.compress(lines.encode(), mtime=0))
    print("measurements", len(registered.rows()))

    delays = load(work, f"{REVISED}/delays.json")
    forces = {p: load(work, f"{REVISED}/force_{p}.json") for p in ("20", "40", "60")}
    table = {
        "provenance": "real",
        "status": "exploratory; not a correction to apply",
        "meaning": "observed minus PREM (prem_a_20s), seconds; positive is late",
        "waves": {"rayleigh": "vertical", "love": "transverse"},
        "tier": "A",
        "by_period": delays["periods"],
        "station_seconds_per_degree": delays["station_seconds_per_degree"],
        "broadband_amplitude_ratio": amplitude_table(),
        "gdm52_predicted_delay_from_langtang_s": forces["20"]["langtang_delay_s"],
        "station_health": registered.health(),
        "sign_at_60_75_100_s_after_gdm52": delays["long_period_sign"],
    }
    write("calibration_table.json", table)

    variants = {}
    for name in registered.VARIANTS:
        document = load(work, f"scores/{name}.json")
        variants[name] = {
            "retained_events": document["retained"],
            **{
                scope: body["verdict_without_force_test"]
                for scope, body in document["scopes"].items()
            },
        }
    write(
        "verdict.json",
        {
            "protocol": "1.1.0",
            "overall": variants["main"]["overall"],
            "northwest": variants["main"]["northwest"],
            "southeast": variants["main"]["southeast"],
            "protocol_1.0.0": "UNRESOLVED: its source rule keeps a subset of what 1.1.0 keeps, "
            "and with its noise rule (variant registered_noise) the floor is not met either",
            "robustness": variants,
            "loss_of_broadband_rayleigh": loss(),
        },
    )

    write(
        "results.json",
        {
            "registered_verdict": "UNRESOLVED",
            "exploratory": {
                "held_out_scores": scored(work, REVISED),
                "force_test_synthetic": force_test(work, REVISED),
            },
            "exploratory_as_first_planned": {
                "difference": "with the registered polarity flag; see DEVIATIONS.md",
                "held_out_scores": scored(work, "explore"),
                "after_gdm52_100_draws": {
                    k: v["after_gdm52_100_draws"] for k, v in force_test(work, "explore").items()
                },
            },
        },
    )

    rows = [
        "# Path delays, seconds: observed minus PREM\n",
        "Generated by `scripts/report_lfh_paths.py` from tier-A earthquakes. Exploratory: see "
        "`RESULTS.md`. GDM52 columns use the PREM reference printed in its files. "
        "`left` is observed minus GDM52.\n",
        "| wave | period (s) | n | median | s per degree | scatter (s per degree) "
        "| GDM52 | left, median | left, scatter |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for key, e in delays["periods"].items():
        wave, period = key.split("/")
        o, s = e["observed_s"], e["seconds_per_degree"]
        g = e.get("gdm52_published_s", {})
        left = e.get("observed_minus_gdm52_published_s", {})
        cells = [o["median"], s["median"], s["scatter"], g.get("median"), left.get("median"),
                 left.get("scatter")]  # fmt: skip
        shown = " | ".join("-" if c is None else f"{c:.1f}" for c in cells)
        rows.append(f"| {wave} | {period} | {o['n']} | {shown} |")
    rows += [
        "\n## Seconds per degree by station\n",
        "Median over events, with the number of events. Unknown stays blank.\n",
        "| station / wave | " + " | ".join(f"{p:g} s" for p in (30, 40, 50, 60, 75)) + " |",
        "|---|---|---|---|---|---|",
    ]
    for key, curve in sorted(delays["station_seconds_per_degree"].items()):
        cells_text = [
            f"{curve[p]['median']:.1f} ({curve[p]['n']})" if p in curve else ""
            for p in ("30", "40", "50", "60", "75")
        ]
        rows.append(f"| {key} | " + " | ".join(cells_text) + " |")
    rows += [
        "\n## Broadband amplitude, observed over PREM\n",
        "Taken at the best alignment even where the waveforms do not match, so biased by the "
        "mismatch. `corr` is the median correlation.\n",
        "| station / wave | n | median | scatter factor | corr |",
        "|---|---|---|---|---|",
    ]
    for key, a in table["broadband_amplitude_ratio"].items():  # type: ignore[attr-defined]
        spread = "-" if a["scatter_factor"] is None else f"{a['scatter_factor']:.2f}"
        rows.append(
            f"| {key} | {a['n']} | {a['median']:.2f} | {spread} | {a['median_correlation']:.2f} |"
        )
    (OUT / "calibration_table.md").write_text("\n".join(rows) + "\n")


if __name__ == "__main__":
    main()
