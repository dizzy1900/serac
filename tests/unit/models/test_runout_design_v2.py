"""The v2 design is what the preregistration says, and any member can be recomputed from it."""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pytest

from serac.models.runout.design_v2 import (
    BLOCKS,
    LIBRARY_SEED,
    PRIORS,
    UNSOURCED,
    block,
    block_indices,
    member,
    member_values,
    regime_of,
    regime_shares,
    write_design,
)


def test_the_blocks_are_the_884_preregistered_runs_and_one_held_back() -> None:
    assert {b.name: b.size for b in BLOCKS} == {
        "library": 640,
        "verification": 128,
        "grid30": 32,
        "bed_alt": 32,
        "no_entrainment": 32,
        "half_cfl": 8,
        "dry_5mm": 8,
        "repeat": 4,
        "verification2": 128,
    }
    assert [b.name for b in BLOCKS if b.only_after_failure] == ["verification2"]
    assert [b.name for b in BLOCKS if b.other_bed] == ["bed_alt"]
    assert sum(b.size for b in BLOCKS if not b.only_after_failure) == 884


def test_every_range_is_the_preregistered_one(repo_root: Path) -> None:
    ranges = {p.name: (p.low, p.high, p.log) for p in PRIORS}
    assert ranges == {
        "mu": (0.001, 0.30, True),
        "xi_m_s2": (500.0, 6500.0, True),
        "release_volume_m3": (1e7, 1.6e8, True),
        "ice_fraction": (0.10, 0.35, False),
        "entrainment_coefficient": (1e-4, 3e-2, True),
        "release_band_base_m": (3600.0, 4600.0, False),
        "release_band_width_m": (400.0, 1200.0, False),
    }
    text = (repo_root / "reports/runout_v2/PREREGISTRATION.md").read_text(encoding="utf-8")
    for prior in PRIORS:
        for doi in (part for part in prior.source.replace(",", " ").split() if "doi:" in part):
            assert doi.removeprefix("doi:").strip(";") in text, doi


def test_the_three_unsourced_ranges_say_so() -> None:
    assert {p.name for p in PRIORS if UNSOURCED in p.source} == {
        "mu",
        "xi_m_s2",
        "entrainment_coefficient",
    }


def test_a_member_depends_on_nothing_but_its_seed_and_index() -> None:
    alone = member_values(LIBRARY_SEED, 500)
    in_sequence = [member_values(LIBRARY_SEED, i) for i in range(501)][500]
    assert alone == in_sequence
    assert member_values(LIBRARY_SEED + 1, 500) != alone


def test_members_are_drawn_from_the_prior_and_not_stratified() -> None:
    draws = [member_values(LIBRARY_SEED, i) for i in range(2000)]
    unit = np.array([(math.log(d["mu"] / 0.001)) / math.log(300) for d in draws])
    assert unit.min() >= 0.0 and unit.max() <= 1.0
    # Kolmogorov distance of 2,000 uniform draws: 1.95 / sqrt(n) is the 0.1 % point.
    distance = np.abs(np.sort(unit) - (np.arange(2000) + 0.5) / 2000).max()
    assert distance < 1.95 / math.sqrt(2000)
    # A Latin hypercube has exactly one member per stratum. Independent draws leave 1/e empty.
    empty = 1.0 - len(set((unit * 2000).astype(int))) / 2000
    assert empty == pytest.approx(math.exp(-1), abs=0.03)


def test_the_regime_shares_are_the_stated_convention() -> None:
    shares = regime_shares(0.001, 0.30)
    assert shares["A"] == pytest.approx(math.log(20) / math.log(300))
    assert round(shares["A"], 3) == 0.525 and round(shares["B"], 3) == 0.475


def test_paired_blocks_rerun_library_members_with_one_thing_changed() -> None:
    _, base, base_settings = member(block("library"), 3)
    _, at30, settings30 = member(block("grid30"), 3)
    assert at30 == base
    assert (base_settings.resolution_m, settings30.resolution_m) == (60.0, 30.0)
    assert settings30.model_copy(update={"resolution_m": 60.0}) == base_settings
    _, dry, _ = member(block("no_entrainment"), 3)
    assert dry == base.model_copy(update={"entrainment_coefficient": 0.0})


def test_step_blocks_are_the_first_eight_low_friction_members() -> None:
    chosen = block_indices(block("half_cfl"))
    assert len(chosen) == 8 and chosen == block_indices(block("dry_5mm"))
    regimes = [regime_of(member_values(LIBRARY_SEED, i)["mu"]) for i in range(chosen[-1] + 1)]
    assert [i for i, r in enumerate(regimes) if r == "A"] == chosen


def test_no_member_is_stopped_early_and_all_run_six_hours() -> None:
    for b in BLOCKS:
        _, _, settings = member(b, block_indices(b)[0])
        assert settings.max_time_s == 21_600.0
        assert settings.stop_kinetic_fraction == 0.0


def test_the_committed_design_is_the_one_in_the_code(repo_root: Path, tmp_path: Path) -> None:
    committed = repo_root / "reports/runout_v2/design.json"
    assert committed.read_bytes() == write_design(tmp_path).read_bytes()
    document = json.loads(committed.read_text(encoding="utf-8"))
    # The file may not change after the launch, so it may not say that there has been none.
    assert "section 10" in document["status"]
    assert "not launched" not in document["status"].lower()
    assert document["total_runs"] == 884
