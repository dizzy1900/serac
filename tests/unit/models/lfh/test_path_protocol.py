"""The path-calibration protocol is pinned, and its event list follows from its rules.

The protocol was committed before any earthquake waveform was fetched. These tests keep it
that way: the hash moves if a threshold, an event or a rule is edited, and the event table is
re-derived from the committed ComCat responses so it cannot be a hand-picked set.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from serac.models.lfh.paths import protocol as paths

REPO = Path(__file__).resolve().parents[4]

#: Canonical sha256 of reports/lfh_paths/protocol.json as registered on 2026-12-24.
#: Do not update this to make a test pass. A changed protocol is a new protocol-<version>.json
#: with an entry in reports/lfh_paths/DEVIATIONS.md, and this one stays as it is.
REGISTERED_SHA256 = "62679e02f334874fd0eb2009efaacfa74109582e282649df1d087c4e7217c8be"


@pytest.fixture(scope="module")
def protocol() -> dict[str, Any]:
    return paths.load_protocol(REPO)


def test_protocol_is_the_registered_one() -> None:
    assert paths.protocol_sha256(REPO) == REGISTERED_SHA256


def test_canonical_hash_ignores_layout_but_not_content() -> None:
    assert paths.canonical_sha256({"b": 1, "a": [1.0, 2]}) == paths.canonical_sha256(
        {"a": [1.0, 2], "b": 1}
    )
    assert paths.canonical_sha256({"a": 5.0}) != paths.canonical_sha256({"a": 5.1})


def test_event_table_is_what_the_rules_select(protocol: dict[str, Any]) -> None:
    selections = paths.selections_from_fixtures(REPO, protocol)
    table = {row["event_id"]: row for row in protocol["events"]["table"]}
    assert {s.event.event_id for s in selections} == set(table)
    for selection in selections:
        row = table[selection.event.event_id]
        assert row["tier"] == selection.tier, selection.event.event_id
        assert row["region"] == selection.region
        assert row["contamination_margin"] == selection.contamination_margin
        assert row["exclusion_reasons"] == list(selection.reasons)
        assert row["magnitude"] == selection.event.magnitude
        assert row["latitude"] == selection.event.latitude


def test_selection_counts_and_named_exclusions(protocol: dict[str, Any]) -> None:
    selections = {s.event.event_id: s for s in paths.selections_from_fixtures(REPO, protocol)}
    tiers = [s.tier for s in selections.values()]
    assert (tiers.count("A"), tiers.count("B"), tiers.count("excluded")) == (16, 2, 5)
    # The Mww 7.1 of 2025-01-07 is a finite source and must stay out.
    assert selections["us6000pi9w"].tier == "excluded"
    # Half an hour after the Gorkha mainshock: contaminated as well as too large.
    assert any("us20002926" in reason for reason in selections["us2000292y"].reasons)
    assert sorted(i for i, s in selections.items() if s.contamination_margin) == [
        "us10005j6b",
        "us2000iws8",
        "us6000lcgj",
    ]
    # Every region has an event, and the only tier-A source within a degree is the 2015 one.
    regions = {s.region for s in selections.values() if s.tier == "A"}
    assert regions == {"near", "east", "northeast", "north", "west", "southeast"}
    assert [i for i, s in selections.items() if s.tier == "A" and s.region == "near"] == [
        "us100029rn"
    ]


def test_no_landslide_event_is_in_the_protocol(protocol: dict[str, Any]) -> None:
    for row in protocol["events"]["table"]:
        assert row["event_id"].startswith("us")
        assert row["magnitude_type"] in {"mww", "mwc", "mwb"}
    stations = protocol["stations"]["primary"]
    assert len(stations) == 10
    assert sum(1 for s in stations if s["langtang_distance_deg"] >= 5.0) == 9


def test_every_committed_detail_carries_a_full_tensor(protocol: dict[str, Any]) -> None:
    for row in protocol["events"]["table"]:
        if row["tier"] == "excluded":
            assert "moment_tensors" not in row
            continue
        detail = paths.read_bytes(REPO / protocol["events"]["detail_files"][row["event_id"]])
        assert row["nominal_tensor_product"].encode() in detail
        assert all(len(t["tensor_nm_rr_tt_pp_rt_rp_tp"]) == 6 for t in row["moment_tensors"])


def test_cross_track_geometry() -> None:
    origin, target = (0.0, 0.0), (0.0, 10.0)
    assert paths.cross_track_km(origin, target, (0.0, 4.0)) == pytest.approx(0.0, abs=1e-6)
    # One degree south of an eastward path is to the right of travel.
    assert paths.cross_track_km(origin, target, (-1.0, 4.0)) == pytest.approx(111.19, rel=1e-3)
    assert paths.along_track_deg(origin, target, (-1.0, 4.0)) == pytest.approx(4.0, rel=1e-3)
    assert paths.azimuth_deg(0.0, 0.0, 1.0, 0.0) == pytest.approx(0.0)
    assert paths.distance_deg(0.0, 0.0, 0.0, 90.0) == pytest.approx(90.0)


def test_decision_thresholds_are_ordered(protocol: dict[str, Any]) -> None:
    rules = protocol["decision_rules"]
    adequate = rules["PREM_ADEQUATE"]["all_of"]["p90_abs_relative_delay_s_at_most"]
    untrusted = rules["NOT_TRUSTWORTHY"]["all_of"]["any_of"]["median_abs_relative_delay_s_at_least"]
    band = protocol["independence"]["m2_configuration_read"]["band_s"]
    # A quarter and a half of the shortest period M2 fits: the verdicts cannot overlap.
    assert adequate == band[0] / 4
    assert untrusted == band[0] / 2
    assert rules["win_margin"]["over_none"]["median_vr_gain"] > 0


def test_the_amendment_changes_only_what_deviations_says() -> None:
    """1.1.0 was committed before any delay was measured; any later edit shows here."""
    assert paths.protocol_sha256(REPO, paths.AMENDED_PATH) == (
        "e457290e72c518fea0468594679a22dab9d562d98415bf237dd6fcb0e898be85"
    )

    def leaves(node: Any, at: str = "") -> dict[str, Any]:
        if isinstance(node, dict):
            return {k: v for key in node for k, v in leaves(node[key], f"{at}/{key}").items()}
        return {at: node}

    before, after = (
        leaves(paths.load_protocol(REPO)),
        leaves(paths.load_protocol(REPO, paths.AMENDED_PATH)),
    )
    assert {k for k in {*before, *after} if before.get(k) != after.get(k)} == {
        "/protocol_version",
        "/status",
        "/data/quality_rules/snr_definition",
        "/data/quality_rules/source_dominated_when/applies_per_quantity",
        "/data/quality_rules/source_dominated_when/ensemble",
        "/events/source_parameters/source_ensemble",
        "/source_versus_path/depth/treatment",
    }
