"""Cascade rules v0 across the ensemble: damming index, breach hydrograph, secondary surge.

It refuses without `--run-retired-ensemble-on-refused-bed` (gap 256). It runs no flow itself, and
it builds the refused corridor bed and reads members of the retired ensemble.

Writes `reports/runout/cascade_v0.json` and `reports/runout/CASCADE_V0.md`. Every number
carries its assumption string, and the 30 m resolution limitation is stated **where the damming
numbers are**, not only in the model card.

Two inputs are not committed. The corridor DEM is looked up in the ledger, or given with `--dem`,
in which case its sha256 must match a ledger row. The ensemble's member profiles
(`corridor.parquet`) are used when they are present. When they are not, the deposit depths are
taken from the superseded report, which holds them at its own seven sites and nowhere else; the
report then says so and evaluates those sites only.
"""

from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import pyarrow.parquet as pq

from serac.models.runout.cascade import (
    BREACH_ASSUMPTION,
    DAMMING_V0_LABEL,
    MIN_CHANNEL_DEPTH_M,
    SURGE_CELERITY_FACTOR,
    breach_hydrograph,
    constriction_at,
    damming_index,
    find_constrictions,
    index_to_probability,
    secondary_surge,
)
from serac.models.runout.corridor import TransectChainage, load_frame, transect_chainages
from serac.models.runout.driver import INDEX_FILENAME, ensemble_solver_version, iter_index
from serac.models.runout.params import (
    RESOLUTION_LIMITATION,
    not_ravaflow,
    superseded_notice,
)
from serac.models.runout.retired import FLAG, NOTICE, RetiredRunRefusedError, require_retired_run
from serac.models.runout.terrain import corridor_terrain
from serac.models.runout.valley import (
    BANK_HALF_WIDTH_M,
    BANK_SENSITIVITY_M,
    ValleyGeometry,
    measure_valley,
)

AOI = "lhende-khola-trishuli"
BINS = 400
SUPERSEDED = "superseded/cascade_v0_2026-09-03.json"

UNCORRECTED_VERSION = "0.2.0"
"""The solver behind the superseded report's deposits, and behind the frozen ensemble."""
UNCORRECTED_SOLVER = (
    "The deposit depths come from the frozen ensemble of serac-swe-voellmy v0.2.0, which leaks "
    "momentum from a channel into its dry banks. They have not been corrected. The channel "
    "depths, lake geometry and breach relation below are corrected, but every damming index, dam "
    "height, lake volume, breach peak and surge still rests on those deposits and will change "
    "when the ensemble is re-run."
)
DEPOSIT_IS_A_BIN_MAXIMUM = (
    "A bin's deposit depth is the deepest cell anywhere across the 3 km wide corridor, so it can "
    "be debris left on the valley side that never reached the river."
)


def member_deposits(repo: Path, reports: Path) -> tuple[np.ndarray, np.ndarray, str] | None:
    """`(chainage, member x bin deposit depth, solver version of the members)`, or None.

    None unless every valid member is present: a partial ensemble has other percentiles.
    """
    valid = [r for r in iter_index(reports / INDEX_FILENAME) if r.get("valid")]
    paths = [repo / r["directory"] / "corridor.parquet" for r in valid]
    if not paths or not all(p.exists() for p in paths):
        return None
    tables = [pq.read_table(p) for p in paths]
    chainage = np.asarray(tables[0]["chainage_m"], dtype=np.float64)
    stack = np.stack([np.asarray(t["deposit_depth_m"], dtype=np.float64) for t in tables])
    return chainage, stack, ensemble_solver_version(valid)


def fmt(value: float) -> str:
    """Two significant figures: the regression supports no more."""
    return f"{float(f'{value:.2g}'):,.0f}"


def fmt_range(peak: dict[str, Any], *, lower_bound: bool, extrapolated: bool) -> str:
    mark = " *" if extrapolated else ""
    low, best, high = (fmt(peak[k]) for k in ("low", "best", "high"))
    if lower_bound:
        return f"at least {best} (at least {low} to at least {high}){mark}"
    return f"{best} ({low} to {high}){mark}"


def assess_sites(
    valley: ValleyGeometry,
    deposits: dict[float, tuple[float, float]],
    transects: list[TransectChainage],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """`(assessed, unmeasured, without deposit)` from the median and p95 deposit per chainage.

    Every chainage given comes back in exactly one of the three lists.
    """
    centres = np.asarray(sorted(deposits), dtype=np.float64)
    relief = {w: valley.bank_relief_at(centres, w) for w in BANK_SENSITIVITY_M}
    sites: list[dict[str, Any]] = []
    unmeasured: list[dict[str, Any]] = []
    without_deposit: list[dict[str, Any]] = []
    for i, s in enumerate(centres):
        median, p95 = deposits[float(s)]
        site = constriction_at(valley, float(s))
        if site is None:
            unmeasured.append(
                {
                    "chainage_m": round(float(s), 1),
                    "channel_depth_m": None,
                    "deposit_depth_median_m": median,
                    "deposit_depth_p95_m": p95,
                    "damming_index": None,
                    "notes": (
                        f"The DEM resolves no bank of {MIN_CHANNEL_DEPTH_M:g} m or more here, so "
                        "there is no channel depth to divide by."
                    ),
                }
            )
            continue
        if p95 == 0.0:
            without_deposit.append(
                {
                    "chainage_m": round(float(s), 1),
                    "channel_depth_m": round(site.channel_depth_m, 1),
                    "deposit_depth_median_m": median,
                    "deposit_depth_p95_m": p95,
                    "notes": (
                        "The 95th-percentile deposit is zero, so there is no dam to assess. Up to "
                        "5 % of members may still leave a deposit here."
                    ),
                }
            )
            continue
        central = damming_index(site, median)
        upper = damming_index(site, p95)
        hydrograph = breach_hydrograph(upper)
        surges = []
        for transect in transects:
            surge = secondary_surge(upper, hydrograph, transect.frame_chainage_m)
            if surge is not None:
                surges.append({"transect_id": transect.transect_id, **surge.as_dict()})
        sensitivity = [
            {
                "bank_half_width_m": width,
                "channel_depth_m": round(float(relief[width][i]), 1),
                "damming_index_at_p95_deposit": (
                    round(p95 / float(relief[width][i]), 4)
                    if relief[width][i] >= MIN_CHANNEL_DEPTH_M
                    else None
                ),
            }
            for width in BANK_SENSITIVITY_M
        ]
        sites.append(
            {
                "chainage_m": round(float(s), 1),
                "channel_depth_m": round(site.channel_depth_m, 1),
                "valley_depth_m": round(site.valley_depth_m, 1),
                "deposit_depth_median_m": median,
                "deposit_depth_p95_m": p95,
                "at_median_deposit": central.as_dict(),
                "at_p95_deposit": upper.as_dict(),
                "probability_uncalibrated_median": round(index_to_probability(central.index), 4),
                "probability_uncalibrated_p95": round(index_to_probability(upper.index), 4),
                "breach_at_p95_deposit": hydrograph.as_dict(),
                "bank_width_sensitivity": sensitivity,
                "secondary_surges": surges,
            }
        )
    return sites, unmeasured, without_deposit


def build_payload(repo: Path, dem: Path | None, old: dict[str, Any]) -> dict[str, Any]:
    """Everything `cascade_v0.json` holds; `old` is the superseded report."""
    reports = repo / "reports" / "runout"
    terrain = corridor_terrain(repo, aoi_id=AOI, resolution_m=30.0, dem=dem)
    frame = load_frame(repo / "data" / "aoi" / AOI, terrain.grid.epsg)
    transects = transect_chainages(repo / "data" / "aoi" / AOI, frame)
    valley = measure_valley(terrain, frame)
    chainage, bed = terrain.thalweg_profile(BINS)
    confined = find_constrictions(chainage, bed, valley=valley, n_sites=12)

    old_sites = {float(s["chainage_m"]): s for s in old["sites"]}
    members = member_deposits(repo, reports)
    if members is not None:
        at, stack, solver_version = members
        members_used = len(stack)
        deposits = {}
        for site in confined:
            column = stack[:, int(np.argmin(np.abs(at - site.chainage_m)))]
            deposits[site.chainage_m] = (
                float(np.median(column)),
                float(np.percentile(column, 95)),
            )
        deposit_source = f"the {members_used} valid ensemble members' corridor profiles"
        selection = "The sites are the most confined reaches, found on the corrected bank relief."
    else:
        solver_version = UNCORRECTED_VERSION
        members_used = int(old["members_used"])
        deposits = {
            s: (float(o["deposit_depth_median_m"]), float(o["deposit_depth_p95_m"]))
            for s, o in old_sites.items()
        }
        deposit_source = f"`reports/runout/{SUPERSEDED}`"
        selection = (
            "The ensemble's member profiles are not available, and the superseded report holds "
            "deposit depths at its own seven sites only. So these are still the seven sites the "
            "old rule picked, which favoured steep reaches rather than confined ones. The most "
            "confined reaches are listed further down without damming numbers."
        )

    sites, unmeasured, without_deposit = assess_sites(valley, deposits, transects)
    return {
        "generated_utc": datetime.now(tz=UTC).isoformat(),
        "label": DAMMING_V0_LABEL,
        "supersedes": f"reports/runout/{SUPERSEDED}",
        "uncorrected_solver": (
            UNCORRECTED_SOLVER if solver_version == UNCORRECTED_VERSION else None
        ),
        "members_used": members_used,
        "deposit_source": deposit_source,
        "site_selection": selection,
        "note": (
            "Deposit depths are the ensemble median and 95th percentile per chainage bin, not a "
            "single member. The breach and surge are evaluated at the 95th percentile, so they "
            "are an upper case rather than a central one. " + DEPOSIT_IS_A_BIN_MAXIMUM
        ),
        "disclaimer": not_ravaflow(solver_version),
        "solver_version": solver_version,
        "superseded": superseded_notice(solver_version),
        "resolution_limitation": RESOLUTION_LIMITATION,
        "dem_sha256": terrain.dem_sha256,
        "sites": sites,
        "unmeasured_sites": unmeasured,
        "sites_without_deposit": without_deposit,
        "most_confined_reaches": [
            {
                "chainage_m": round(c.chainage_m, 1),
                "channel_depth_m": round(c.channel_depth_m, 1),
                # for the page: rounding the line above a second time can be a metre out
                "channel_depth_whole_m": round(c.channel_depth_m),
                "deposit_depth_median_m": deposits.get(c.chainage_m, (None, None))[0],
                "deposit_depth_p95_m": deposits.get(c.chainage_m, (None, None))[1],
            }
            for c in confined
        ],
    }


def site_peak(site: dict[str, Any], peak: dict[str, Any]) -> str:
    """A breach or surge peak with the qualifiers of the breach it comes from."""
    breach = site["breach_at_p95_deposit"]
    return fmt_range(
        peak, lower_bound=breach["lake_is_lower_bound"], extrapolated=breach["extrapolated"]
    )


def comparison(payload: dict[str, Any], old: dict[str, Any]) -> str:
    """What the corrected rules changed, or nothing when more than the rules changed.

    Old and new numbers are comparable only at the same sites with the same deposits, which holds
    while the deposits are read from the superseded report itself.
    """
    old_sites = {s["chainage_m"]: s for s in old["sites"]}
    pairs = [(s, old_sites.get(s["chainage_m"])) for s in payload["sites"]]
    keys = ("deposit_depth_median_m", "deposit_depth_p95_m")
    if not pairs or any(o is None or any(s[k] != o[k] for k in keys) for s, o in pairs):
        return ""
    change_rows = "\n".join(
        f"| {s['chainage_m'] / 1000:.1f} | "
        f"{o['channel_depth_m']:.0f} → {s['channel_depth_m']:.0f} | "
        f"{o['damming_index_at_p95_deposit']:.2f} → {s['at_p95_deposit']['damming_index']:.2f} | "
        f"{o['breach_at_p95_deposit']['lake_volume_m3'] / 1e6:.3g} → "
        f"{'at least ' if s['at_p95_deposit']['lake_truncated'] else ''}"
        f"{s['at_p95_deposit']['lake_volume_m3'] / 1e6:.3g} | "
        f"{fmt(o['breach_at_p95_deposit']['peak_discharge_m3s'])} → "
        f"{'at least ' if s['breach_at_p95_deposit']['lake_is_lower_bound'] else ''}"
        f"{fmt(s['breach_at_p95_deposit']['peak_discharge_m3s']['best'])} |"
        for s, o in pairs
    )
    taller = [
        f"{s['chainage_m'] / 1000:.1f}"
        for s, o in pairs
        if s["at_p95_deposit"]["dam_height_m"] > o["breach_at_p95_deposit"]["dam_height_m"] + 1.0
    ]
    return f"""
## What changed from the superseded report

The version of 2026-09-03 is kept at `reports/runout/{SUPERSEDED}` and
`reports/runout/superseded/CASCADE_V0_2026-09-03.md`. It measured channel depth as the river's own
descent over the 1.5 km upstream, computed every lake as if the bed sloped at 1 %, and took breach
peaks from two constants that match no published regression. All values are at the 95th-percentile
deposit; the deposits themselves are the same.

Dam height used to be capped at that channel depth and is now capped at the valley's depth within
600 m. The dam is taller than before at km {", ".join(taller) or "(none)"}, so secondary surges from
there also travel faster than in the old report.

| Chainage (km) | Channel (m) | Index | Lake (10^6 m3) | Breach peak (m3/s) |
|---|---|---|---|---|
{change_rows}
"""


def render(payload: dict[str, Any], old: dict[str, Any]) -> str:
    """The write-up, from `cascade_v0.json` and the superseded report and nothing else."""
    sites = payload["sites"]
    unmeasured = payload["unmeasured_sites"]
    members_used, source = payload["members_used"], payload["deposit_source"]
    k = f"{SURGE_CELERITY_FACTOR:g}"
    site_rows = "\n".join(
        f"| {s['chainage_m'] / 1000:.1f} | {s['channel_depth_m']:.0f} | "
        f"{s['deposit_depth_median_m']:.1f} | {s['deposit_depth_p95_m']:.1f} | "
        f"{s['at_median_deposit']['damming_index']:.2f} | "
        f"{s['at_p95_deposit']['damming_index']:.2f} | "
        f"{s['at_p95_deposit']['dam_height_m']:.0f} | "
        f"{s['at_p95_deposit']['lake_volume_m3'] / 1e6:.3g}"
        f"{' (at least)' if s['at_p95_deposit']['lake_truncated'] else ''} | "
        f"{site_peak(s, s['breach_at_p95_deposit']['peak_discharge_m3s'])} | "
        f"{fmt(s['breach_at_p95_deposit']['constructed_dam_envelope_m3s'])}"
        f"{' (at least)' if s['breach_at_p95_deposit']['lake_is_lower_bound'] else ''} |"
        for s in sites
    )
    sensitivity_rows = "\n".join(
        f"| {s['chainage_m'] / 1000:.1f} | "
        + " | ".join(
            f"{c['channel_depth_m']:.0f} m, "
            + (
                "null"
                if c["damming_index_at_p95_deposit"] is None
                else f"{c['damming_index_at_p95_deposit']:.2f}"
            )
            for c in s["bank_width_sensitivity"]
        )
        + " |"
        for s in sites
    )
    over_envelope = sum(
        s["breach_at_p95_deposit"]["peak_discharge_m3s"]["high"]
        > s["breach_at_p95_deposit"]["constructed_dam_envelope_m3s"]
        for s in sites
    )
    unmeasured_text = (
        "\nNo damming number is given at km "
        + ", ".join(f"{u['chainage_m'] / 1000:.1f}" for u in unmeasured)
        + f": the DEM resolves no bank of {MIN_CHANNEL_DEPTH_M:g} m or more there.\n"
        if unmeasured
        else ""
    )
    no_deposit = payload["sites_without_deposit"]
    no_deposit_text = (
        "\nNo dam is assessed at km "
        + ", ".join(f"{u['chainage_m'] / 1000:.1f}" for u in no_deposit)
        + ": the 95th-percentile deposit there is zero, though up to 5 % of members may still "
        "leave one.\n"
        if no_deposit
        else ""
    )
    confined_rows = "\n".join(
        f"| {c['chainage_m'] / 1000:.1f} | {c['channel_depth_whole_m']} |"
        for c in payload["most_confined_reaches"]
    )
    surge_rows = "\n".join(
        f"| {s['chainage_m'] / 1000:.1f} | `{surge['transect_id']}` | "
        f"{surge['travel_time_s'] / 60:.1f} | {surge['celerity_m_s']:.1f} | "
        f"{site_peak(s, surge['peak_discharge_m3s'])} |"
        for s in sites[:3]
        for surge in s["secondary_surges"]
    )

    uncorrected = payload["uncorrected_solver"]
    solver_warning = (
        f"> **These numbers still rest on the uncorrected solver.** {uncorrected}\n\n"
        if uncorrected is not None
        else ""
    )
    superseded = payload["superseded"]
    banner = f"\n> **{superseded}**\n" if superseded else ""
    notice = f"> **{payload['notice']}**\n\n" if "notice" in payload else ""
    return f"""# Cascade rules v0 — damming, breach, secondary surge

{notice}> {payload["disclaimer"]}
{banner}
{solver_warning}**Read this before using any number below.** {payload["resolution_limitation"]}

These are a dimensionless index and a set of parametric relations, not an engineering estimate
of a landslide dam. In particular:

* the damming index is deposit depth over channel depth. Channel depth is the height of the
  lower river bank within {BANK_HALF_WIDTH_M:.0f} m of the river, measured across the valley on
  the 30 m DEM. The valley is V-shaped, so a wider search finds a higher bank; the second table
  shows how much that matters;
* the "probability" in the JSON is that index put through a stated logistic with a midpoint at
  index 1 and a scale of 0.4. It is **not** estimated from data. No inventory of landslide dams
  exists for this corridor, and one event is not a sample;
* the lake is the actual bed upstream filled level to the dam crest;
* {BREACH_ASSUMPTION}
* the secondary-surge arrival translates that peak downstream at a constant celerity. It is not
  a solved flood routing, and it ignores attenuation, so it **over-states** the surge downstream.

Deposit depths are the ensemble median and 95th percentile per chainage bin over
{members_used} valid members, read from {source}. {DEPOSIT_IS_A_BIN_MAXIMUM}
Dam height, lake, breach and surge use the 95th percentile, so they are an upper case rather than
a central one.

## Damming sites

{payload["site_selection"]}

Breach peaks are the regression's central value with its 90 % prediction interval, to two
significant figures. The interval covers the scatter of the regression only, not the uncertainty
in the deposit, the dam height or the lake. `p50` and `p95` are the deposit depths and the damming
index at each. `*` marks a peak for a dam and lake smaller or larger than any behind the
regression.

**"At least" marks a lake that reaches the edge of the modelled corridor.** Its volume is a lower
bound, and so are the peak, both ends of the peak's range, and the drain times in the JSON. The top
of that range is not an upper bound.

"Envelope" is Costa's (1985) equation 9, the most that any of 29 constructed dams released for the
same height and volume. Where lives are at risk Costa recommends such envelope curves rather than
the regression. The top of the interval is above the envelope at {over_envelope} of {len(sites)}
sites. It is not cut there, because the nine landslide dams behind it do not support a tighter
bound.

Depths and heights are in m, lakes in 10^6 m3, peaks and envelopes in m3/s.

| km | Channel | p50 | p95 | Index p50 | Index p95 | Dam | Lake | Peak | Envelope |
|---|---|---|---|---|---|---|---|---|---|
{site_rows or "| (none found) | — | — | — | — | — | — | — | — | — |"}
{unmeasured_text}{no_deposit_text}
## How much the bank search distance matters

Channel depth, and the index at the 95th-percentile deposit, looking for a bank within 150, 300
and 600 m. The dam, lake and breach do not depend on it: a dam is capped only by the valley's
depth within 600 m.

| Chainage (km) | Within 150 m | Within 300 m | Within 600 m |
|---|---|---|---|
{sensitivity_rows}

## The most confined reaches on the corrected measure

| Chainage (km) | Channel (m) |
|---|---|
{confined_rows}

## Secondary-surge arrivals from the three most upstream sites

Minutes after the breach begins, not after the detachment. Celerity is {k} √(g H) with H the dam
height, so a taller dam gives an earlier arrival. "At least" applies to the peak only.

| Dam at (km) | Transect | Travel (min) | Celerity (m/s) | Peak (m3/s) |
|---|---|---|---|---|
{surge_rows or "| (none) | — | — | — | — |"}
{comparison(payload, old)}"""


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", nargs="?", type=Path, default=Path("."))
    parser.add_argument("--dem", type=Path, default=None)
    parser.add_argument(FLAG, dest="retired", action="store_true", help="Required.")
    args = parser.parse_args(argv)
    try:
        require_retired_run(args.retired)
    except RetiredRunRefusedError as exc:
        raise SystemExit(str(exc)) from exc
    reports: Path = args.repo / "reports" / "runout"

    old = json.loads((reports / SUPERSEDED).read_text(encoding="utf-8"))
    payload = {"notice": NOTICE, **build_payload(args.repo, args.dem, old)}
    (reports / "cascade_v0.json").write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    (reports / "CASCADE_V0.md").write_text(render(payload, old), encoding="utf-8")
    print(f"wrote {reports / 'cascade_v0.json'} and CASCADE_V0.md")  # noqa: T201


if __name__ == "__main__":
    main()
