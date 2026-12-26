"""Run artefacts: the machine-readable JSON and the human-readable event report.

Two audiences. `reports/m2/<target>.json` is what `validate-lfh` reads, so it carries the
force history verbatim plus the diagnostics a gate needs -- config hash, Green's-function
checksums, timings, geometry. `reports/m2/<target>.md` is what a sceptical reader reads, and
it is written to make disagreement easy to find rather than easy to miss:

* a **Disagreement** section on every new-event report, quoting the public figures with
  attribution and stating the numeric relationship without arguing which is right;
* the refusal, in full, when the geometry could not support a location;
* every assumption behind the mass, verbatim from `MassEstimate.assumptions`.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

from serac.models.lfh.bootstrap import azimuth_interval
from serac.models.lfh.config import LfhConfig
from serac.models.lfh.pipeline import InversionRun, Screening
from serac.models.lfh.references import LfhReferences, LfhTarget
from serac.models.lfh.trajectory import runout_bearing_of

#: Printed wherever a force or a mass is. Remove it only with the fault it describes.
KERNEL_WARNING = (
    "Do not rely on any force, mass or bearing here. In every M2 version so far the band-pass "
    "damages the Green's functions: what it moves to before t = 0 is dropped, and its edge "
    "handling distorts what is kept. How far this shifts the results of recorded events is not "
    "known. See known gap 82 in `RELEASE_STATUS.md`."
)


#: The same place in a report of config 0.4.0, whose kernels are whole.
CANDIDATE_WARNING = (
    "Do not rely on any force, mass or bearing here. This is a run of an M2 configuration that is "
    "not sealed and has not been validated against events."
)


def warning_for(config: LfhConfig) -> str:
    return KERNEL_WARNING if config.repair is None else CANDIDATE_WARNING


def _spread(values: list[float]) -> dict[str, float] | None:
    if not values:
        return None
    p05, p50, p95 = (float(v) for v in np.percentile(values, [5, 50, 95]))
    return {"p05": p05, "p50": p50, "p95": p95}


def background_ratios(screening: Screening) -> dict[str, float]:
    """Last noise block over the median noise, per vertical above the amplitude cut."""
    return {
        c.key: c.block_rms[0] / c.noise_rms
        for c in screening.pre_gate
        if c.component == "Z" and c.block_rms and c.noise_rms > 0
    }


def elevated_background(run: InversionRun) -> bool | None:
    """Whether at least half the verticals were already disturbed just before origin."""
    if run.screening is None or run.config.noise is None:
        return None
    ratios = list(background_ratios(run.screening).values())
    if not ratios:
        return None
    limit = run.config.noise.elevated_background_ratio
    return sum(r > limit for r in ratios) * 2 >= len(ratios)


def runout_bearing(run: InversionRun) -> dict[str, float] | None:
    """Bearing the mass travelled, by the configuration's own definition, over the draws.

    Not the published force azimuth turned around: that one is weighted by squared force and
    points along whichever of the push-off and the braking was stronger.
    """
    if run.draws is None:
        return None
    bearings = [runout_bearing_of(forces, run.config) for forces in run.draws.forces]
    p05, p50, p95 = azimuth_interval(bearings)
    return {"p05": p05, "p50": p50, "p95": p95}


def screening_payload(run: InversionRun) -> dict[str, object]:
    """What config 0.3 measured before deciding. Section 4.6 items are marked as reported only."""
    screening = run.screening
    assert screening is not None and run.config.noise is not None
    kept = {c.key for c in screening.channels}
    draws = run.draws
    repaired = (
        {
            "runout_bearing_definition": run.config.repair.runout_bearing,
            "bearing_turn_without_one_station_deg": (
                screening.support.bearing_turn_deg if screening.support else None
            ),
        }
        if run.config.repair is not None
        else {}
    )
    return {
        "fixture_dir": run.fixture_dir,
        "tests": [test.as_dict() for test in screening.tests],
        "support": screening.support.as_dict() if screening.support else None,
        "gate": {
            c.key: {
                "signal_to_noise": round(c.signal_to_noise, 4),
                "noise_rms_m": c.noise_rms,
                "n_noise_blocks": len(c.block_rms),
                "kept": c.key in kept,
            }
            for c in sorted(screening.pre_gate, key=lambda c: c.key)
        },
        "runout_bearing_deg": runout_bearing(run),
        **repaired,
        "reported_only": {
            "pre_gate_equal_weight_variance_reduction": screening.pre_gate_variance_reduction,
            "peak_force_n_at_gate": screening.gate_sensitivity,
            "background_ratio": background_ratios(screening),
            "elevated_background": elevated_background(run),
            "duration_above_5pct_of_peak_s": _spread(draws.duration_s) if draws else None,
            "duration_energy_5_95_s": _spread(draws.energy_duration_s) if draws else None,
        },
    }


def run_payload(run: InversionRun, *, wall_s: float, config_hash: str) -> dict[str, object]:
    payload = _base_payload(run, wall_s=wall_s, config_hash=config_hash)
    if run.screening is not None:
        payload["screening"] = screening_payload(run)
    return payload


def _base_payload(run: InversionRun, *, wall_s: float, config_hash: str) -> dict[str, object]:
    grid = run.grid
    return {
        "target_id": run.target.target_id,
        "generated_at_utc": datetime.now(tz=UTC).isoformat(),
        "config_hash": config_hash,
        "config": json.loads(run.config.model_dump_json()),
        "wall_clock_s": round(wall_s, 3),
        "timings_s": {k: round(v, 3) for k, v in run.timings_s.items()},
        "force_history": json.loads(run.force_history.model_dump_json()),
        "geometry": (
            {
                "n_stations": run.geometry.n_stations,
                "n_channels": run.geometry.n_channels,
                "azimuthal_gap_deg": round(run.geometry.azimuthal_gap_deg, 2),
                "median_pre_event_snr": round(run.geometry.median_snr, 3),
                "min_distance_deg": round(run.geometry.min_distance_deg, 3),
                "max_distance_deg": round(run.geometry.max_distance_deg, 3),
                "stations": run.geometry.station_keys,
            }
            if run.geometry
            else None
        ),
        "stations": [
            {
                "key": channel.key,
                "component": channel.component,
                "latitude": channel.latitude,
                "longitude": channel.longitude,
                "distance_deg": round(channel.distance_deg, 4),
                "azimuth_deg": round(channel.azimuth_deg, 2),
                **(
                    {"sensor_azimuth_deg": channel.sensor_azimuth_deg}
                    if run.config.inputs is not None
                    else {}
                ),
                "peak_displacement_m": channel.amplitude,
                "pre_event_snr": round(channel.snr, 3),
            }
            for channel in run.channels
        ],
        "grid_search": (
            {
                "n_nodes": len(grid.nodes),
                "spacing_km": grid.grid_spacing_km,
                "stride": grid.stride,
                "lambda_value": grid.lambda_value,
                "best_variance_reduction": grid.best.variance_reduction,
                "uncertainty_radius_km": round(grid.uncertainty_radius_km(), 2),
                "surface": grid.surface(),
            }
            if grid
            else None
        ),
        "l_curve": (
            run.final.l_curve.as_dict()
            if run.final is not None and run.final.l_curve is not None
            else None
        ),
        "estimators": {
            name: (
                {
                    "name": estimate.name,
                    "method": estimate.method,
                    "mass_kg_p05": estimate.mass_kg_p05,
                    "mass_kg_p50": estimate.mass_kg_p50,
                    "mass_kg_p95": estimate.mass_kg_p95,
                    "a_eff": json.loads(estimate.a_eff.model_dump_json()),
                    "diagnostics": estimate.diagnostics,
                }
                if estimate
                else None
            )
            for name, estimate in (("a", run.estimator_a), ("b", run.estimator_b))
        },
        "terrain": (
            {
                "dem_path": run.terrain.dem_path,
                "azimuth_deg": run.terrain.azimuth_deg,
                "source_elevation_m": run.terrain.source_elevation_m,
                "profile_length_m": run.terrain.max_distance_m,
                "n_valid_samples": run.terrain.n_valid,
            }
            if run.terrain
            else None
        ),
        "greens_cache_keys": run.greens_cache_keys,
        "bootstrap_failures": run.draws.failures if run.draws else [],
        "notes": run.notes,
    }


def write_run_json(run: InversionRun, out_dir: Path, *, wall_s: float, config_hash: str) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{run.target.target_id}.json"
    path.write_text(
        json.dumps(run_payload(run, wall_s=wall_s, config_hash=config_hash), indent=2) + "\n",
        encoding="utf-8",
    )
    return path


def _duration_label(run: InversionRun) -> str:
    if run.screening is None:
        return "Duration"
    return "Duration, 5-95 % of cumulative squared force (**not validated**)"


def _interval(value: object, unit: str = "") -> str:
    if value is None:
        return "not reported"
    p05 = getattr(value, "p05", None)
    p50 = getattr(value, "p50", None)
    p95 = getattr(value, "p95", None)
    if p05 is None:
        return "not reported"
    suffix = f" {unit}" if unit else ""
    return f"{p05:.3g} / **{p50:.3g}** / {p95:.3g}{suffix}"


def _disagreement_section(target: LfhTarget, run: InversionRun) -> list[str]:
    """Public figures quoted with attribution, and the numeric relationship, nothing more."""
    lines = ["## Disagreement", ""]
    history = run.force_history
    if not target.public_statements and target.published_mass_kg is None:
        lines.append(
            "No public mass or force figure was retrieved for this event in-session, so there "
            "is nothing to disagree with. That absence is the finding: serac's interval stands "
            "alone and has not been cross-checked against anyone else's."
        )
        lines.append("")
        return lines
    for statement in target.public_statements:
        lines.append(f"- {statement}")
    if target.published_mass_kg is not None:
        published = target.published_mass_kg
        lines.append(
            f'- {published.source_ref}: "{published.excerpt}" '
            f"({published.low:.3g}-{published.high:.3g} {published.units})"
        )
    lines.append("")
    if history.status == "computed" and history.mass is not None:
        mass = history.mass
        lines.append(
            f"serac's own interval is {mass.mass_kg_p05:.3g} to {mass.mass_kg_p95:.3g} kg "
            f"(median {mass.mass_kg_p50:.3g} kg)."
        )
        comparison = target.comparison_mass_kg()
        if comparison is not None:
            low, high, provenance = comparison
            centre = (low * high) ** 0.5
            ratio = mass.mass_kg_p50 / centre if centre > 0 else float("nan")
            overlaps = mass.mass_kg_p05 <= high and mass.mass_kg_p95 >= low
            lines.append("")
            lines.append(
                f"Against {provenance} ({low:.3g}-{high:.3g} kg): the intervals "
                f"{'overlap' if overlaps else 'do NOT overlap'}, and serac's median is "
                f"{ratio:.2f} times the geometric centre of the published interval."
            )
        lines.append("")
        lines.append(
            "This section states the numeric relationship and stops there. serac's estimate "
            "rests on assumptions listed above that the published figures do not share, and "
            "no parameter was adjusted after seeing these numbers."
        )
    else:
        lines.append(
            "serac produced no estimate for this event -- see the refusal above -- so there is "
            "no number to compare. A published figure existing does not make serac's silence "
            "wrong, and serac's silence does not make the published figure wrong."
        )
    lines.append("")
    return lines


def _refusal_explanation(run: InversionRun) -> list[str]:
    """Say which refusal this was, in its own terms.

    The three conditions fail for different reasons and deserve different sentences. Calling a
    nine-station, 78-degree-gap network "sparse" because the fit was poor would be wrong, and
    it would hide the actually interesting finding -- that the geometry was fine.
    """
    notes = run.force_history.notes
    if run.screening is not None:
        lines = [
            "Every test is evaluated even when one fails; the table above has all of them. A "
            "refusal means the records do not support a force history under these tests. It "
            "does not say the event was small.",
        ]
        if elevated_background(run):
            lines += [
                "",
                "**Elevated background**: at least half the verticals were already more than "
                f"{run.config.noise.elevated_background_ratio:g} times their usual noise just "
                "before origin."
                if run.config.noise
                else "",
            ]
        return [*lines, ""]
    if "variance" in notes:
        lines = [
            "The geometry was not the problem here. What failed is the fit: the best trial "
            "location does not explain enough of the recorded variance for the amplitude to be "
            "set by the event rather than by noise. Least squares does not announce this -- it "
            "returns a smooth force history with a well-formed envelope either way -- which is "
            "why the floor is a hard threshold checked before anything is published.",
        ]
        if run.grid is not None:
            floor = run.config.stations.min_variance_reduction
            achieved = run.grid.variance_reduction
            if achieved > 0.75 * floor:
                lines.append("")
                lines.append(
                    f"**This is a marginal refusal**: {achieved:.3f} against a floor of "
                    f"{floor:.2f}. The floor was fixed before this run and has not been moved. "
                    "It is stated plainly because a threshold that gets relaxed when a "
                    "particular event falls just below it is not a threshold."
                )
        return [*lines, ""]
    return [
        "serac refuses rather than guesses. A source location published from a station set "
        "this sparse would be a number with no evidence behind it. Note that this is a "
        "statement about the recording network, not about the event: the signal may be "
        "perfectly clear on the stations that did record it.",
        "",
    ]


def _screening_section(run: InversionRun) -> list[str]:
    screening = run.screening
    if screening is None:
        return []
    version = run.config.config_version.rsplit(".", 1)[0]
    lines = [
        f"## Refusal tests (config {version})",
        "",
        "| test | result | detail |",
        "|---|---|---|",
    ]
    lines += [
        f"| {test.name} | {'pass' if test.passed else '**FAIL**'} | {test.detail} |"
        for test in screening.tests
    ]
    kept = {c.key for c in screening.channels}
    dropped = sum(c.key not in kept for c in screening.pre_gate)
    lines += [
        "",
        f"{dropped} of {len(screening.pre_gate)} channels were left out by the noise gate or the "
        "station cap.",
        "",
    ]
    if screening.support is not None:
        lags = screening.support.station_lag_s
        lines += [
            "| station | leave-one-out variance reduction | best lag (s) |",
            "|---|---:|---:|",
        ]
        lines += [
            f"| `{key}` | {value:.2f} | {lags.get(key, 0.0):+.0f} |"
            for key, value in sorted(
                screening.support.station_prediction.items(), key=lambda kv: -kv[1]
            )
        ]
        lines.append("")
    if screening.pre_gate_variance_reduction is not None:
        peaks = ", ".join(
            f"{gate}: {'refused on geometry' if value is None else f'{value:.2e} N'}"
            for gate, value in screening.gate_sensitivity.items()
        )
        lines += [
            "Reported only, never a reason to pass or refuse: equal-weight variance reduction "
            f"over every channel before the gate {screening.pre_gate_variance_reduction:.3f}; "
            f"peak force at other gate thresholds {peaks}.",
            "",
        ]
    return lines


def event_report(run: InversionRun, references: LfhReferences, *, wall_s: float) -> str:
    target = run.target
    history = run.force_history
    lines: list[str] = [
        f"# M2 force-history inversion — {target.name}",
        "",
        f"- Target id: `{target.target_id}` ({target.role.replace('_', ' ')})",
        f"- Origin: {target.origin_utc.isoformat()}",
        f"- Nominal source: {target.source_latitude:.4f}, {target.source_longitude:.4f}",
        f"- Config hash: `{run.config.config_hash()}`",
        f"- Wall clock: {wall_s:.1f} s",
        f"- Status: **{history.status}**",
        "",
    ]
    if history.status == "computed" or run.screening is not None:
        lines += [f"**{warning_for(run.config)}**", ""]

    lines += ["## Station geometry", ""]
    if run.geometry is None:
        lines += ["No channels survived preparation.", ""]
    else:
        lines += [
            f"{run.geometry.describe()}.",
            "",
            "| channel | distance (deg) | azimuth (deg) | peak displacement (m) | SNR |",
            "|---|---:|---:|---:|---:|",
        ]
        for channel in sorted(run.channels, key=lambda c: c.distance_deg):
            lines.append(
                f"| `{channel.key}` | {channel.distance_deg:.2f} | "
                f"{channel.azimuth_deg:.0f} | {channel.amplitude:.2e} | {channel.snr:.2f} |"
            )
        lines.append("")

    lines += _screening_section(run)

    if history.status != "computed":
        lines += ["## Refusal", "", history.notes, ""]
        lines += _refusal_explanation(run)
        lines += [
            "The contract makes the refusal structural rather than editorial: a "
            '`status="failed"` history may not carry a location, a mass or any force samples.',
            "",
        ]
        lines += _disagreement_section(target, run)
        return "\n".join(lines) + "\n"

    assert history.source_location is not None
    assert history.mass is not None
    location = history.source_location
    lines += [
        "## Result",
        "",
        "| quantity | p05 / **p50** / p95 |",
        "|---|---|",
        f"| Peak force | {_interval(history.peak_force_n, 'N')} |",
        f"| Impulse | {_interval(history.impulse_ns, 'N s')} |",
        f"| {_duration_label(run)} | {_interval(history.duration_s, 's')} |",
        f"| Force azimuth | {_interval(history.force_azimuth_deg, 'deg from north')} |",
        (
            f"| **Mass** | {history.mass.mass_kg_p05:.3g} / "
            f"**{history.mass.mass_kg_p50:.3g}** / {history.mass.mass_kg_p95:.3g} kg |"
        ),
        "",
        f"- Location: {location.latitude:.4f}, {location.longitude:.4f} "
        f"(depth {location.depth_km:.1f} km, method `{location.method}`, "
        f"grid {location.grid_spacing_km:g} km, "
        f"resolution radius {location.uncertainty_radius_km:.1f} km)",
        f"- Variance reduction: {location.variance_reduction:.3f}",
        f"- Azimuthal gap: {location.azimuthal_gap_deg:.0f} deg",
        f"- Regularisation: {history.regularisation}, lambda {history.lambda_value:.4g} "
        + (
            "from the L-curve corner"
            if run.config.repair is None
            else "from the largest marginal likelihood"
        ),
        "",
    ]

    if run.estimator_a is not None and run.estimator_b is not None:
        lines += [
            "### The two mass estimators",
            "",
            "| estimator | method | p05 (kg) | p50 (kg) | p95 (kg) | a_eff basis |",
            "|---|---|---:|---:|---:|---|",
        ]
        for estimate in (run.estimator_a, run.estimator_b):
            lines.append(
                f"| {estimate.name} | `{estimate.method}` | {estimate.mass_kg_p05:.3g} | "
                f"{estimate.mass_kg_p50:.3g} | {estimate.mass_kg_p95:.3g} | "
                f"`{estimate.a_eff.basis}` |"
            )
        ratio = history.mass.consistency_ratio
        lines += [
            "",
            f"Consistency ratio (A/B on the medians): **{ratio:.2f}**"
            + ("" if ratio is None or 1 / 3 <= ratio <= 3 else " — outside [1/3, 3]."),
            "",
            "The published interval is the **union** of the two, not their average.",
            "",
        ]

    if history.greens is not None:
        lines += [
            "### Modelled Green's functions",
            "",
            f"- Earth model: `{history.greens.earth_model}` via {history.greens.provider}",
            f"- Band: {history.greens.band_s[0]:g}-{history.greens.band_s[1]:g} s at "
            f"dt = {history.greens.dt_s:g} s",
            f"- {len(history.greens.cache_sha256)} cached sets, recorded as "
            "`provenance: derived` (ADR-0016); they are modelled physics, never observations, "
            "and are never published on the bus.",
            "",
        ]

    if history.bootstrap is not None:
        lines += [
            "### Uncertainty",
            "",
            f"{history.bootstrap.n_draws} bootstrap draws (seed {history.bootstrap.seed}) "
            f"resampling {', '.join(history.bootstrap.resampled)}.",
            "",
        ]
        if run.draws and run.draws.failures:
            lines += [f"{len(run.draws.failures)} draws failed and were excluded.", ""]

    lines += ["### Assumptions behind the mass", ""]
    lines += [f"{i + 1}. {text}" for i, text in enumerate(history.mass.assumptions)]
    lines += [""]

    if run.notes:
        lines += ["### Notes from the run", ""]
        lines += [f"- {note}" for note in run.notes]
        lines += [""]

    lines += ["## Timings", "", "| stage | seconds |", "|---|---:|"]
    for stage, value in run.timings_s.items():
        lines.append(f"| {stage.replace('_s', '')} | {value:.2f} |")
    lines += [f"| **total wall clock** | **{wall_s:.2f}** |", ""]

    lines += _disagreement_section(target, run)

    used = {
        quantity.source_ref
        for quantity in (
            target.published_mass_kg,
            target.published_peak_force_n,
            target.published_duration_s,
            target.published_volume_m3,
        )
        if quantity is not None
    }
    if target.geometry_source_ref:
        used.add(target.geometry_source_ref)
    if used:
        lines += ["## Sources", ""]
        for source_id in sorted(used):
            source = references.source(source_id)
            lines.append(
                f"- `{source_id}` — {source.citation()}; fetched {source.accessed_utc.date()}, "
                f"sha256 `{source.sha256[:16]}...`, DOI resolved via "
                f"{source.doi_resolved_via or 'not resolved'}"
            )
        lines.append("")
    return "\n".join(lines) + "\n"


def write_event_report(
    run: InversionRun, out_dir: Path, references: LfhReferences, *, wall_s: float
) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{run.target.target_id}.md"
    path.write_text(event_report(run, references, wall_s=wall_s), encoding="utf-8")
    return path


def force_history_csv(run: InversionRun) -> str:
    """The force history as CSV, for anyone who would rather plot it than read JSON."""
    history = run.force_history
    if history.status != "computed":
        return "status,failed\n"
    assert history.force_up_n is not None
    dt = history.sample_interval_s or 1.0
    header = (
        "time_s,up_p05_n,up_p50_n,up_p95_n,north_p05_n,north_p50_n,north_p95_n,"
        "east_p05_n,east_p50_n,east_p95_n"
    )
    columns = [
        history.force_up_p05_n,
        history.force_up_n,
        history.force_up_p95_n,
        history.force_north_p05_n,
        history.force_north_n,
        history.force_north_p95_n,
        history.force_east_p05_n,
        history.force_east_n,
        history.force_east_p95_n,
    ]
    array = np.array(columns, dtype=float)
    rows = [header]
    for index in range(array.shape[1]):
        values = ",".join(f"{v:.6e}" for v in array[:, index])
        rows.append(f"{index * dt:.1f},{values}")
    return "\n".join(rows) + "\n"
