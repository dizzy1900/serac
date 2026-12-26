"""Derive the M1 v2 pre-registered event split and frozen constants, deterministically.

Usage (from the repository root, offline)::

    python scripts/m1v2_preregister_split.py            # rewrite reports/m1/preregistration_v2.json
    python scripts/m1v2_preregister_split.py --check    # exit 1 if the committed file differs

This is the machine-readable half of `reports/m1/PREREGISTRATION_v2.md`. It reads one input,
the committed ESEC fixture, and nothing else: no waveform, no model, no network. The output
carries no timestamp, so regenerating it on any clone reproduces the committed bytes, and a
gate can prove that the split a result was scored on is the split that was registered.

Nothing here is a result. The populations are defined by catalogue metadata that existed
before any M1 v2 statistic was computed on any event:

* P1 (primary): ESEC sub-type "Rock/ice/debris avalanches and slides" whose catalogued
  long-period observation distance `MaxdistlpKm` is at least 500 km.
* P2 (secondary): the same sub-type with ESEC `Volume` of at least 1e7. ESEC states no unit
  for `Volume` and none is assumed here; the threshold is a number in the catalogue's own
  column, used only to define a second population that is not selected on the outcome.

Events closer than 25 km are one group (one slope, one massif) whatever their dates, because
they share a path, a station set and often a failure surface. A group is the unit of the
split and of every interval.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path
from typing import Any

from serac.adapters.seismic.esec import EsecEvent, EsecSubType, load_esec_fixture
from serac.models.discriminator.regions import region_for

REGISTRATION_ID = "serac-m1-v2-prereg-1"
OUTPUT = Path("reports/m1/preregistration_v2.json")

P1_MIN_LP_DISTANCE_KM = 500.0
P2_MIN_VOLUME = 1.0e7
GROUP_LINK_KM = 25.0
SUB_TYPE_LABEL = "rock/ice/debris avalanches and slides"
EARTH_RADIUS_KM = 6371.0088

# Events any serac component has already examined in the long-period band. Their groups are
# development material and can never be test material. ESEC ids, with the reason.
EXPOSED_ESEC_IDS: dict[str, str] = {
    "81": "Lamplugh Glacier 2016: M2 reproduction target; design check F4",
    "59": "Taan Fiord 2015: M2 reproduction target; design check F4",
    "20": "Bingham Canyon 2013 (1): M2 reproduction target; design check F4",
    "21": "Bingham Canyon 2013 (2): same slope and day as ESEC 20",
}
# The operational region. Its groups are never development material.
FORCED_TEST_REGION = "high_mountain_asia"
# Scored before by M1 v0 and inspected individually; in neither development nor test.
NON_BLIND_LIBRARY_EVENTS = ("chamoli-2021", "langtang-lhende-2026")
# Event-library records outside ESEC P1. Scored once, reported descriptively, never gated.
DESCRIPTIVE_LIBRARY_EVENTS = (
    "aru-co-2016-07",
    "aru-co-2016-09",
    "blatten-2025",
    "kolka-karmadon-2002",
    "marmolada-2022",
    "sedongpu-2017",
    "sedongpu-2018-10",
    "south-lhonak-2023",
)
# Co-seismic with the M7.8 Gorkha earthquake; no long-period method can separate it.
EXCLUDED_LIBRARY_EVENTS = {"langtang-2015": "co-seismic with the 2015 M7.8 Gorkha mainshock"}

SPLIT_SALT = "serac-m1v2-split-v1:"
DEV_MODULUS = 4  # a non-forced group is development when its hash is 0 modulo this

# Every constant of the detector and of its evaluation. `tuned_on_development` lists the only
# three numbers that may still move, the grid they may move on, and nothing else may move.
FROZEN: dict[str, Any] = {
    "detector": {
        "component": "vertical only, one channel per site (network.station)",
        "instrument_response": "not used: each statistic is a ratio in one band on one channel",
        "filters": "causal (one-pass) Butterworth, order 4, second-order sections",
        "lp_band_hz": [0.02, 0.05],
        "lp_sample_rate_hz": 1.0,
        "lp_rms_window_s": 60,
        "sp_band_hz": [0.5, 2.0],
        "sp_min_sample_rate_hz": 10.0,
        "sp_rms_window_s": 10,
        "background_window_s": [3600, 600],
        "background_min_valid_s": 1800,
        "max_interpolated_gap_s": 30,
        "lattice_half_width_deg": 3.0,
        "lattice_spacing_deg": 0.5,
        "group_velocity_km_s": [2.6, 4.2],
        "sp_fastest_velocity_km_s": 8.5,
        "arrival_window_pad_s": 30,
        "source_duration_allowance_s": 150,
        "origin_time_step_s": 10,
        "origin_time_lookback_s": 900,
        "stride_s": 10,
        "min_live_sites": 4,
        "stack": "k-th largest site value, k = ceil(n_live / 2)",
        "sp_ratio_noise_window_s": [600, 60],
        "prior_burst_lookback_s": [2700, 60],
        "prior_burst_noise_quantile": 0.25,
        "catalogue_mask": {
            "min_magnitude": 6.0,
            "assumed_publication_latency_s": 1200,
            "window_velocity_km_s": [2.5, 4.5],
            "tail_s": {"below_7": 1800, "7_to_8": 3600, "8_and_above": 10800},
        },
        "cooldown_s": 1800,
    },
    "tuned_on_development": {
        "lp_stack_threshold_amplitude_ratio": [3, 4, 5, 6, 8, 10],
        "lp_over_sp_log10_ratio_threshold": [-0.25, 0.0, 0.25, 0.5, 0.75],
        "prior_burst_threshold_amplitude_ratio": [3, 5, 8],
    },
    "site_sets": {
        "R_primary": {"radius_deg": [5.0, 15.0], "max_sites": 8, "min_sites": 4},
        "N_secondary": {"radius_deg": [1.0, 15.0], "max_sites": 10, "min_sites": 4},
        "azimuth_bins": 6,
        "min_availability": 0.95,
        "lattice_centre_jitter_deg": 1.5,
        "jitter_salt": "serac-m1v2-jitter-v1:",
    },
    "streams": {
        "positive_window_s": [-7200, 1200],
        "earthquake_window_s": [-7200, 3600],
        "teleseism_window_s": [-7200, 7200],
        "scored_pre_origin_s": 3600,
        "detection_window_s": 900,
        "development_test_guard_s": 21600,
        "background_block_days": 10,
        "background_regions": {
            "high_mountain_asia": {"anchor": [28.5, 85.0]},
            "alaska_yukon": {"anchor": [60.5, -142.5]},
        },
        "development_background_block_starts": [
            "2022-02-20",
            "2022-04-20",
            "2022-06-20",
            "2022-08-20",
            "2022-10-20",
            "2022-12-20",
        ],
        "test_background_block_starts": [
            "2023-01-20",
            "2023-03-20",
            "2023-05-20",
            "2023-07-20",
            "2023-09-20",
            "2023-11-20",
        ],
        "earthquake_strata": {
            "E1_regional_strong": "M >= 5.0, depth <= 70 km, 1-15 deg from the anchor",
            "E2_teleseismic": "M >= 6.0, more than 15 deg from the anchor",
            "E3_regional_moderate": "4.0 <= M < 5.0, depth <= 70 km, 1-15 deg from the anchor",
        },
        "earthquake_development_years": [2021, 2022],
        "earthquake_test_years": [2023, 2024, 2025],
        "earthquakes_per_stratum": {"development": 10, "test": 30},
        "earthquake_order_salt": "serac-m1v2-eq-v1:",
    },
    "scoring": {
        "primary_site_set": "R_primary",
        "primary_event_per_group": "the latest scorable P1 event of the group",
        "clean_detection": (
            "first alarm in [origin, origin + detection_window_s] and no alarm in "
            "[origin - scored_pre_origin_s, origin)"
        ),
        "development_selection": (
            "among grid points with development background episodes <= floor(days / 30) and "
            "at most 1 development earthquake stream with an alarm, maximise cleanly detected "
            "development P1 groups; ties to the larger LP threshold, then the larger ratio "
            "threshold, then the smaller prior-burst threshold; an empty feasible set ends "
            "the study with the test set unopened"
        ),
        "v0_comparison": {
            "artifact": "baselines/discriminator/loro_hma",
            "mode": "sliding_180s",
            "threshold": 0.5,
            "background_hours_per_region": 12,
            "background_segment_hours": 2,
            "background_segment_start": "00:00 UTC on day 5 of each test background block",
            "earthquake_streams": 20,
            "earthquake_stream_choice": "first 7 of E1, 7 of E3 and 6 of E2 in hash order",
            "stream_window_s": [-3600, 900],
        },
    },
    "acceptance": {
        "confidence": 0.95,
        "false_alarm_rate_upper_bound_per_day": 0.10,
        "min_scorable_test_background_days": {"total": 90, "high_mountain_asia": 30},
        "detection_probability_lower_bound": 0.50,
        "min_scorable_test_groups": 15,
        "earthquake_false_alarm_upper_bound": 0.20,
        "max_pre_origin_alarms_on_test_event_streams": 2,
        "max_alarming_streams_per_earthquake_stratum": 2,
        "bootstrap_resamples": 10000,
        "bootstrap_seed": 20261224,
        "causality_tolerance": 1e-6,
        "alarm_time_tolerance_s": 10,
        "min_throughput_times_real_time": 50,
        "v0_comparison_max_p": 0.05,
        "development_false_alarm_target_per_day": 1.0 / 30.0,
        "development_max_earthquake_streams_with_alarm": 1,
    },
    "budget": {
        "planned_download_gb": 2.5,
        "hard_cap_gb": 3.0,
        "min_free_disk_gb": 9.0,
        "v0_comparison_cpu_hours": 8.0,
    },
}


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(a))


def _in_p1(event: EsecEvent) -> bool:
    return (
        event.sub_type is EsecSubType.rock_ice_debris_avalanche
        and (event.max_distance_lp_km or 0.0) >= P1_MIN_LP_DISTANCE_KM
    )


def _in_p2(event: EsecEvent) -> bool:
    volume = event.volume.value if event.volume is not None else None
    return (
        event.sub_type is EsecSubType.rock_ice_debris_avalanche
        and volume is not None
        and volume >= P2_MIN_VOLUME
    )


def _components(events: list[EsecEvent]) -> list[list[EsecEvent]]:
    """Connected components under the 25 km link, by union-find."""
    parent = list(range(len(events)))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i, a in enumerate(events):
        for j in range(i + 1, len(events)):
            b = events[j]
            if haversine_km(a.latitude, a.longitude, b.latitude, b.longitude) <= GROUP_LINK_KM:
                parent[find(i)] = find(j)
    groups: dict[int, list[EsecEvent]] = {}
    for i, event in enumerate(events):
        groups.setdefault(find(i), []).append(event)
    return list(groups.values())


def _assign(group_id: str, members: list[EsecEvent], region: str) -> tuple[str, str]:
    exposed = sorted(e.event_id for e in members if e.event_id in EXPOSED_ESEC_IDS)
    if exposed:
        return "development", f"exposed: ESEC {', '.join(exposed)}"
    if region == FORCED_TEST_REGION:
        return "test", "forced: operational region"
    digest = hashlib.sha256((SPLIT_SALT + group_id).encode()).hexdigest()
    bucket = int(digest[:8], 16) % DEV_MODULUS
    return ("development" if bucket == 0 else "test"), f"hash bucket {bucket} of {DEV_MODULUS}"


def build(repo: Path) -> dict[str, Any]:
    events = [e for e in load_esec_fixture(repo) if _in_p1(e) or _in_p2(e)]
    groups: list[dict[str, Any]] = []
    for members in _components(events):
        members.sort(key=lambda e: (e.start_utc, int(e.event_id)))
        group_id = "esec-" + str(min(int(e.event_id) for e in members))
        first = members[0]
        region = region_for(first.latitude, first.longitude)
        split, reason = _assign(group_id, members, region)
        groups.append(
            {
                "group_id": group_id,
                "split": split,
                "reason": reason,
                "region": region,
                "events": [
                    {
                        "esec_id": e.event_id,
                        "name": e.name,
                        "start_utc": e.start_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
                        "latitude": e.latitude,
                        "longitude": e.longitude,
                        "max_distance_lp_km": e.max_distance_lp_km,
                        "volume_unit_unstated": e.volume.value if e.volume else None,
                        "in_p1": _in_p1(e),
                        "in_p2": _in_p2(e),
                    }
                    for e in members
                ],
            }
        )
    groups.sort(key=lambda g: int(str(g["group_id"]).removeprefix("esec-")))

    def count(split: str, population: str) -> int:
        chosen = [g for g in groups if g["split"] == split]
        return len([g for g in chosen if any(e[population] for e in g["events"])])

    return {
        "registration_id": REGISTRATION_ID,
        "document": "reports/m1/PREREGISTRATION_v2.md",
        "esec_fixture": "data/fixtures/esec/esec_events_2026-09-03.xml",
        "populations": {
            "P1": f"{SUB_TYPE_LABEL}, MaxdistlpKm >= {P1_MIN_LP_DISTANCE_KM:g}",
            "P2": f"{SUB_TYPE_LABEL}, Volume >= {P2_MIN_VOLUME:g} (unit unstated)",
        },
        "group_link_km": GROUP_LINK_KM,
        "split_rule": {
            "salt": SPLIT_SALT,
            "development_when_hash_mod": DEV_MODULUS,
            "forced_test_region": FORCED_TEST_REGION,
            "exposed_esec_ids": EXPOSED_ESEC_IDS,
        },
        "counts": {
            "groups": len(groups),
            "development_groups_p1": count("development", "in_p1"),
            "test_groups_p1": count("test", "in_p1"),
            "development_groups_p2": count("development", "in_p2"),
            "test_groups_p2": count("test", "in_p2"),
        },
        "non_blind_library_events": list(NON_BLIND_LIBRARY_EVENTS),
        "descriptive_library_events": list(DESCRIPTIVE_LIBRARY_EVENTS),
        "excluded_library_events": EXCLUDED_LIBRARY_EVENTS,
        "frozen": FROZEN,
        "groups": groups,
    }


def render(repo: Path) -> str:
    return json.dumps(build(repo), indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="fail if the committed file differs")
    args = parser.parse_args()
    repo = Path(__file__).resolve().parents[1]
    text = render(repo)
    target = repo / OUTPUT
    if args.check:
        if not target.exists() or target.read_text(encoding="utf-8") != text:
            sys.stderr.write(f"{OUTPUT} is missing or differs from the registered derivation\n")
            return 1
        sys.stdout.write(f"{OUTPUT} matches the registered derivation\n")
        return 0
    target.write_text(text, encoding="utf-8")
    sys.stdout.write(f"wrote {OUTPUT}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
