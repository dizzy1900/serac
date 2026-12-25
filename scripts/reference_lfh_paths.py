"""Phase velocity of the synthetics themselves: the reference every GDM52 delay is taken from.

    python scripts/reference_lfh_paths.py fetch     # two Syngine tensor sets, 14 MB
    python scripts/reference_lfh_paths.py table     # reports/lfh_paths/synthetic_reference.json

GDM52 prints a PREM velocity in each file. That PREM has an ocean, and Syngine's has none. Syngine's
two databases of the same model also disagree: `prem_a_5s` follows the exact modes of PREM, and
`prem_a_20s`, which M2 uses, runs ahead of them. The reference is therefore built in two steps, each
of which can be checked: the exact mode velocity of PREM without an ocean, plus the measured
difference between the two databases.
"""
# ruff: noqa: T201

from __future__ import annotations

import argparse
import gzip
import json
from typing import Any

import measure_lfh_paths as raw
import numpy as np

from serac.adapters.seismic.syngine_tensor import ELEMENTARY, TensorRequest
from serac.adapters.storage.manifest_ledger import JsonlManifestLedger
from serac.models.lfh.paths.correct import slowness_difference
from serac.models.lfh.paths.measure import KM_PER_DEG
from serac.models.lfh.paths.prem_modes import phase_velocity

OUT = raw.REPO / "reports/lfh_paths/synthetic_reference.json"
PERIODS = (25.0, 27.0, 30.0, 32.0, 35.0, 40.0, 45.0, 50.0, 60.0, 75.0, 100.0, 125.0)
#: Trace that carries each wave with one azimuthal order and no radiation node.
TRACE = {"rayleigh": ("rL", "Z"), "love": ("LT", "T")}
USED = TensorRequest(
    "prem_a_20s", 15000.0, tuple(float(d) for d in range(6, 37)), duration_s=1700.0
)
EXACT = TensorRequest(
    "prem_a_5s", 15000.0, tuple(float(d) for d in range(6, 61)), duration_s=3300.0
)


def printed_velocity(wave: str, period: float) -> float:
    """The PREM velocity in the header of a GDM52 file."""
    letter, suffix = {"rayleigh": ("R", 1), "love": ("L", 0)}[wave]
    path = raw.RAW / f"gdm52/{letter}{period:03.0f}_{suffix}_GDM52.pix.gz"
    for line in gzip.decompress(path.read_bytes()).decode("ascii").splitlines()[:10]:
        if "PVEL0" in line:
            return float(line.split(":")[1])
    raise ValueError(path)


def fitted_velocity(traces: np.ndarray, km: np.ndarray, period: float, guess: float) -> float:
    """Velocity from the traces alone: the phase at one period, fitted against distance.

    Good only far from the source, where overtones have separated from the fundamental mode.
    """
    t, turn = np.arange(traces.shape[1]), 2.0j * np.pi / period
    phase = []
    for row, x in zip(traces, km, strict=True):
        rise = np.clip((t - x / 4.6 + 60.0) / 60.0, 0.0, 1.0)
        fall = np.clip((x / 2.7 + 150.0 - t) / 60.0, 0.0, 1.0)
        window = np.sin(np.pi / 2.0 * rise * fall) ** 2
        phase.append(np.angle(np.sum(row * window * np.exp(-turn * t)) * np.exp(turn * x / guess)))
    slope = np.polyfit(km, np.unwrap(phase), 1)[0]
    return float(1.0 / (1.0 / guess - slope * period / (2.0 * np.pi)))


def table(network: bool = False) -> dict[str, Any]:
    ledger = JsonlManifestLedger(raw.REPO / "data/manifest.jsonl")
    used, exact = (raw.library(network=network).get(r, ledger) for r in (USED, EXACT))
    n, count = used.samples.shape[2], len(USED.distances_deg)
    km = np.array(USED.distances_deg) * KM_PER_DEG
    far = np.array(EXACT.distances_deg) >= 30.0
    far_km = np.array(EXACT.distances_deg)[far] * KM_PER_DEG
    rows: dict[str, Any] = {}
    for wave, trace in TRACE.items():
        index = ELEMENTARY.index(trace)
        for period in PERIODS:
            mode = phase_velocity(wave, period, ocean=False)
            slope, intercept, scatter = slowness_difference(
                used.samples[:, index], exact.samples[:count, index, :n], km,
                dt=1.0, period_s=period,
            )  # fmt: skip
            rows[f"{wave}/{period:g}"] = {
                "phase_velocity_km_s": round(1.0 / (1.0 / mode + slope), 4),
                "exact_prem_without_ocean_km_s": round(mode, 4),
                "exact_prem_with_ocean_km_s": round(phase_velocity(wave, period, ocean=True), 4),
                "printed_in_gdm52_km_s": printed_velocity(wave, period),
                "prem_a_5s_fitted_30_60_deg_km_s": round(
                    fitted_velocity(exact.samples[far, index], far_km, period, mode), 4
                ),
                "prem_a_20s_minus_prem_a_5s_s_per_12_deg": round(slope * 12 * KM_PER_DEG, 2),
                "intercept_s": round(intercept, 2),
                "scatter_s": round(scatter, 2),
            }
    return {
        "provenance": "derived",
        "model": "prem_a_20s",
        "meaning": "fundamental-mode phase velocity of the synthetics used in the path study",
        "method": "exact modes of PREM without an ocean, plus the phase slope between Syngine's "
        "prem_a_20s and prem_a_5s over 6-36 degrees; source 15 km deep",
        "tensor_sets_sha256": {USED.cache_key(): used.sha256, EXACT.cache_key(): exact.sha256},
        "rows": rows,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=("fetch", "table"))
    stage = parser.parse_args().stage
    if stage == "fetch":
        ledger = JsonlManifestLedger(raw.REPO / "data/manifest.jsonl")
        for request in (USED, EXACT):
            print(raw.library(network=True).get(request, ledger).samples.shape)
        return
    found = table()
    OUT.write_text(json.dumps(found, indent=1) + "\n")
    for key, row in found["rows"].items():
        print(key, *row.values())


if __name__ == "__main__":
    main()
