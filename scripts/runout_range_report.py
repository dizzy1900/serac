"""Summarise `reports/runout_range/results.jsonl` into `summary.json`. NOT r.avaflow.

`uv run python scripts/runout_range_report.py`. Reads the study's own output, the frozen index and,
for one comparison line, the event record. It changes no run and selects no member.
"""

from __future__ import annotations

import json
import statistics
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]
OUT = REPO / "reports" / "runout_range"
TRANSECTS = ("rasuwagadhi-gyirong", "syabrubesi", "betrawati", "galchhi")
FLUXES = ("production", "corrected")

Row = dict[str, Any]


def spread(values: Iterable[float]) -> dict[str, float] | None:
    v = sorted(values)
    if not v:
        return None
    return {"min": round(v[0], 1), "median": round(statistics.median(v), 1), "max": round(v[-1], 1)}


def arrivals(rows: list[Row]) -> dict[str, Any]:
    out: dict[str, Any] = {"members": len(rows)}
    for t in TRANSECTS:
        hit = [r["arrival_min"][t] for r in rows if r["arrival_min"][t] is not None]
        out[t] = {"reached": len(hit), "arrival_min": spread(hit)}
    out["reach_km"] = spread(r["reach_km"] for r in rows)
    return out


def grouped(rows: list[Row], key: Callable[[Row], float]) -> dict[str, Any]:
    levels = sorted({key(r) for r in rows})
    return {
        f"{level:g}": {
            f: arrivals([r for r in rows if key(r) == level and r["flux"] == f]) for f in FLUXES
        }
        for level in levels
    }


def main() -> None:
    text = (OUT / "results.jsonl").read_text(encoding="utf-8")
    rows = [json.loads(line) for line in text.splitlines() if line]
    planned = json.loads((OUT / "design.json").read_text())
    index = (REPO / "reports/runout/ensemble_index.jsonl").read_text().splitlines()
    frozen = {r["run_id"]: r for r in map(json.loads, filter(None, index))}

    def block(name: str, flux: str | None = None) -> list[Row]:
        return [r for r in rows if r["block"] == name and flux in (None, r["flux"])]

    low_mu = block("A") + block("X")
    replay: dict[str, Any] = {}
    for flux in FLUXES:
        members = block("F", flux)
        replay[flux] = {
            "extended_limits": arrivals(members),
            "reach_km_at_3600s": spread(r["reach_km_at_3600s"] for r in members),
        }
    names = {r["id"].split("-", 1)[1].rsplit("-", 1)[0] for r in block("F")}
    replay["committed"] = {
        "members": len(names),
        "reach_km": spread(frozen[n]["results"]["reach_m"] / 1000.0 for n in names),
    }
    event = json.loads((REPO / "data/events/langtang-lhende-2026.json").read_text())
    observed = {t["transect_id"]: t["arrival_time_min"] for t in event["transect_observations"]}
    summary = {
        # rows written since gap 256 say that they are no forecast; so does what is made from them
        **next(({"notice": r["notice"]} for r in rows if "notice" in r), {}),
        "design_hash": planned["design_hash"],
        "planned": len(planned["members"]),
        "completed": len(rows),
        "worst_mass_relative_error": max(abs(r["mass_relative_error"]) for r in rows),
        "worst_repaired_m3": max(r["repaired_m3"] for r in rows),
        "stop_reasons": {
            f: {
                s: sum(r["stop_reason"] == s for r in rows if r["flux"] == f)
                for s in ("time_limit", "kinetic", "step_limit", "dry")
            }
            for f in FLUXES
        },
        "velocity_cap": {
            f: {
                "members_clipped": sum(
                    r["velocity_clipped_steps"] > 0 for r in low_mu if r["flux"] == f
                ),
                "latest_clip_s": max(
                    r["velocity_clipped_until_s"] for r in low_mu if r["flux"] == f
                ),
                "members": sum(r["flux"] == f for r in low_mu),
            }
            for f in FLUXES
        },
        "low_friction_all": {f: arrivals([r for r in low_mu if r["flux"] == f]) for f in FLUXES},
        "low_friction_front_still_moving": {
            f: sum(r["front_moving_at_end"] for r in low_mu if r["flux"] == f) for f in FLUXES
        },
        "low_friction_reach_km_at_3600s": {
            f: spread(r["reach_km_at_3600s"] for r in low_mu if r["flux"] == f) for f in FLUXES
        },
        "frozen_kinetic_stop_would_fire": {
            f: sum(r["frozen_kinetic_stop_s"] is not None for r in low_mu if r["flux"] == f)
            for f in FLUXES
        },
        "by_mu": grouped(block("A"), lambda r: r["parameters"]["mu"]),
        "by_volume": grouped(block("A"), lambda r: r["parameters"]["release_volume_m3"]),
        "by_entrainment": grouped(block("A"), lambda r: r["parameters"]["entrainment_coefficient"]),
        "by_xi": grouped(block("X"), lambda r: r["parameters"]["xi_m_s2"]),
        "numerics": {
            r["id"]: {
                k: r[k] for k in ("arrival_min", "reach_km", "velocity_clipped_steps", "wall_s")
            }
            for r in [*block("N"), *(r for r in block("A") if "-mu0.0025-v56-ce0.001-" in r["id"])]
        },
        "frozen_replay": replay,
        "observed_arrival_min": observed,
        "kernel_core_hours": round(sum(r["wall_s"] for r in rows) / 3600.0, 2),
    }
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=1))  # noqa: T201


if __name__ == "__main__":
    main()
