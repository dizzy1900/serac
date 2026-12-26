"""Why synthetics come back low under LFH config 0.3.0: the filter damages the Green's functions.

The band-pass runs both ways over a response that starts at t = 0. That does two things. Part of
the response moves to before t = 0, where the kernel does not reach, and is dropped. And the filter
reflects the response at its first sample, which distorts what is kept. The records start 120 s
before the origin and are not damaged this way. Three variants, at the nominal node on the 1 s
basis, on SYNTHETIC sources in recorded noise and on the three recorded development events:

    as_built   what 0.2.1 and 0.3.0 do
    padded     zeros around the response before filtering, and both sides kept: repairs both faults
    causal     a one-way filter on both sides, which has neither fault

The synthetic force is one 90 s cycle. The loss depends on how long the force lasts, so these
numbers hold for that force only. On recorded events the other two kernels show how sensitive the
answer is. They are not corrections.

A diagnosis for a later version, not a result of 0.3.0. Nothing here passes or refuses an event.

    python scripts/diagnose_lfh_kernel_filter.py
"""

# ruff: noqa: T201  (a script; progress goes to stdout)
from __future__ import annotations

import json
import math
from dataclasses import replace
from pathlib import Path
from typing import Any

import numpy as np
from run_lfh_acceptance import LH_ONLY, NULLS, REPORTS, Bench, _truth_kernels

from serac.models.lfh import acceptance as acc
from serac.models.lfh.config import LfhConfig
from serac.models.lfh.gsf import GreensCache, TrialLocation, kernels_for
from serac.models.lfh.inversion import predict, solve_normal
from serac.models.lfh.mass import summarise
from serac.models.lfh.support import assess, station_systems
from serac.models.lfh.trajectory import runout_azimuth
from serac.models.lfh.waveforms import (
    StationChannel,
    bandpass,
    noise_weights,
    prepare_channels,
    read_event_waveforms,
    select_channels,
)
from serac.ports.greens import EarthModel

PAD = 600
TRUE_PEAK_N = 2e11


def _solve(
    bench: Bench,
    channels: list[StationChannel],
    raw: dict[str, np.ndarray],
    config: LfhConfig,
    *,
    padded: bool,
    truth: np.ndarray | None,
) -> dict[str, Any]:
    node = TrialLocation(bench.target.source_latitude, bench.target.source_longitude, 1000.0)
    cache = GreensCache(bench.library, bench.ledger, config)
    kernels = kernels_for(channels, node, cache, noise_weights(channels, config))
    shift, dt = config.greens_shift_samples, config.dt_s
    if padded:
        wide = {k: np.pad(v, ((0, 0), (PAD, PAD))) for k, v in raw.items()}
        kernels = [
            replace(k, kernels=np.vstack([bandpass(r, dt=dt, config=config) for r in wide[k.key]]))
            for k in kernels
        ]
        shift += PAD
    systems = station_systems(
        channels, kernels, n_basis=config.n_source_samples, shift=shift, dt=dt
    )
    solution = solve_normal(systems.total, stride=1)
    support = assess(channels, kernels, systems, solution, shift=shift, config=config)
    out: dict[str, Any] = {
        "n_channels": len(channels),
        "variance_reduction": support.variance_reduction,
        "prediction_variance_reduction": support.prediction_variance_reduction,
        "peak_force_n": support.peak_force_n,
        "peak_to_noise": support.peak_to_noise,
    }
    if truth is None:
        azimuth = summarise(solution.forces, dt=dt).azimuth_deg
        out["force_azimuth_plus_180_deg"] = (azimuth + 180.0) % 360.0
        out["net_displacement_bearing_deg"] = runout_azimuth(solution.forces, dt=dt)
    else:
        misses = [
            k.data - predict(k.kernels, truth, n_time=k.data.size, shift=shift, dt=dt)
            for k in kernels
        ]
        out["peak_over_truth"] = support.peak_force_n / TRUE_PEAK_N
        #: Share of the records' power that the true force itself fails to predict.
        out["misfit_of_the_true_force"] = sum(float(m @ m) for m in misses) / sum(
            float(k.data @ k.data) for k in kernels
        )
    return {k: v if isinstance(v, int) else float(f"{v:.4g}") for k, v in out.items()}


def main() -> None:
    repo = Path(".").resolve()
    rows: list[dict[str, Any]] = []
    for event in LH_ONLY:
        bench = Bench(repo, event)
        inventory = bench.inventory(f"data/fixtures/lfh/multiband/{event}")
        before = bench.stream([repo / NULLS / "pre" / event / "a.mseed"])
        long_records, _ = read_event_waveforms(repo / f"data/fixtures/lfh/long/multiband/{event}")
        trial = acc.pre_origins(bench.target.origin_utc)[10]
        two_way = bench.config
        one_way = two_way.model_copy(
            update={"band": two_way.band.model_copy(update={"zerophase": False})}
        )
        force = acc.synthetic_force(TRUE_PEAK_N, two_way)
        for name, config, padded in (
            ("as_built", two_way, False),
            ("padded", two_way, True),
            ("causal", one_way, False),
        ):
            bench.config = config
            noise = bench.prepare(before, inventory, trial)
            recorded, _ = prepare_channels(
                long_records,
                inventory,
                origin_utc=bench.target.origin_utc,
                source_lat=bench.target.source_latitude,
                source_lon=bench.target.source_longitude,
                config=config,
            )
            raw = _truth_kernels(bench, [*noise, *recorded], EarthModel.prem_a_20s)
            for case, scale in (("synthetic", 1.0), ("synthetic, noise / 1000", 1e-3)):
                quiet = [replace(c, record=_record(c) * scale) for c in noise]
                loud = [acc.add_synthetic(c, raw[c.key], force, config) for c in quiet]
                kept, _ = select_channels(loud, config)
                result = _solve(bench, kept, raw, config, padded=padded, truth=force)
                rows.append({"event": event, "case": case, "kernel": name, **result})
            kept, _ = select_channels(recorded, config)
            result = _solve(bench, kept, raw, config, padded=padded, truth=None)
            rows.append({"event": event, "case": "recorded event", "kernel": name, **result})
            for row in rows[-3:]:
                print(json.dumps(row), flush=True)
    assert all(math.isfinite(row["peak_force_n"]) for row in rows)
    payload = {
        "what": (__doc__ or "").strip(),
        "provenance_of_synthetic_cases": "synthetic",
        "true_peak_n": TRUE_PEAK_N,
        "rows": rows,
    }
    out = repo / REPORTS / "kernel_filter_diagnosis.json"
    out.write_text(json.dumps(payload, indent=1) + "\n", encoding="utf-8")


def _record(channel: StationChannel) -> np.ndarray:
    assert channel.record is not None
    return channel.record


if __name__ == "__main__":
    main()
