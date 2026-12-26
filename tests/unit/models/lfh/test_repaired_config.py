"""Config 0.4.0: whole kernels, zero net impulse, lambda from the evidence, one bearing.

SYNTHETIC throughout: random noise and a damped oscillation standing in for a Green's function,
made in memory, and committed modelled Green's functions where the rotation is tested.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pytest
from tests.unit.models.lfh.test_noise_config import (
    SOURCE,
    SyntheticGreens,
    _force,
    _network,
)

from serac.models.lfh.bootstrap import force_azimuth
from serac.models.lfh.config import (
    CANDIDATE_CONFIG_VERSION,
    REPAIRED_CONFIG_VERSION,
    LfhConfig,
    RepairConfig,
    config_for_version,
)
from serac.models.lfh.gsf import (
    GreensCache,
    NodeSystems,
    TrialLocation,
    _channel_kernel,
    arrival_turn,
    kernels_for,
)
from serac.models.lfh.inversion import accumulate, balanced_basis, solve_normal
from serac.models.lfh.mass import half_rise_time_s, seismic_impulse_estimate, summarise
from serac.models.lfh.pipeline import screen
from serac.models.lfh.support import peak_of
from serac.models.lfh.trajectory import momentum_axis_bearing, runout_azimuth, runout_bearing_of
from serac.models.lfh.waveforms import bandpass, noise_weights, sane_channels

V03 = config_for_version(CANDIDATE_CONFIG_VERSION)
V04 = config_for_version(REPAIRED_CONFIG_VERSION)
QUICK = V04.model_copy(
    update={"grid": V04.grid.model_copy(update={"half_width_km": 5.0, "spacing_km": 5.0})}
)


class WholeGreens(SyntheticGreens):
    """`SyntheticGreens` with the padding `GreensCache` gives 0.4.0's kernels."""

    def elementary(self, distance_deg: float, depth_m: float) -> dict[tuple[str, str], np.ndarray]:
        key = self.request_for(distance_deg, depth_m).cache_key()  # type: ignore[attr-defined]
        if key not in self.memo:
            pad = self.config.kernel_pad_samples
            self.memo[key] = {
                name: bandpass(np.pad(values, (pad, pad)), dt=1.0, config=self.config)
                for name, values in self.raw(distance_deg, depth_m).items()
            }
        return self.memo[key]


# --- the configuration ------------------------------------------------------------------------


def test_earlier_configs_keep_their_hashes_and_carry_no_trace_of_the_repair(
    repo_root: Path,
) -> None:
    def recorded(path: str) -> str:
        return str(json.loads((repo_root / "reports/m2" / path).read_text())["config_hash"])

    assert LfhConfig().config_hash() == recorded("seal.json")
    assert V03.config_hash() == recorded("v0.3.0/acceptance_pre_seal.json")
    for config in (LfhConfig(), V03):
        assert "repair" not in json.loads(config.model_dump_json())
        assert config.greens_shift_samples == config.unfiltered_shift_samples == -60
        assert not config.constraints["zero_net_impulse"]
        assert config.independent_share is None


def test_the_repair_changes_only_the_version_and_its_own_block() -> None:
    old, new = json.loads(V03.canonical_json()), json.loads(V04.canonical_json())
    assert new.pop("repair") is not None
    assert (old.pop("config_version"), new.pop("config_version")) == ("0.3.0", "0.4.0")
    assert old == new


def test_the_repair_constants_are_the_pre_registered_ones() -> None:
    """A change here breaks the pre-registration. That is the point of the test."""
    assert V04.repair is not None
    assert V04.repair.model_dump() == {
        "kernel_pad_s": 600.0,
        "zero_net_impulse": True,
        "lambda_rule": "evidence",
        "rotate_with_arrival": True,
        "runout_bearing": "force_axis_towards_peak_momentum",
        "acceleration_time": "twice_the_half_rise",
        "max_terrain_bearing_turn_deg": 30.0,
        "excluded_stations": ("IN.SHL",),
    }
    assert V04.independent_share == pytest.approx(2 * (1 / 20 - 1 / 150))
    assert V04.greens_shift_samples == 540


def test_the_repair_belongs_to_one_version_only() -> None:
    for changes in (
        {"repair": RepairConfig()},
        {"config_version": "0.3.0", "noise": V04.noise, "repair": RepairConfig()},
        {"config_version": "0.4.0", "noise": V04.noise},
    ):
        with pytest.raises(ValueError, match="different methods"):
            LfhConfig.model_validate(changes)


def test_the_station_with_the_quarter_cycle_error_is_left_out() -> None:
    from dataclasses import replace

    channels = _network(2e11)
    bad = replace(channels[0], network="IN", station="SHL", key="IN.SHL..LHZ")
    kept, notes = sane_channels([bad, *channels[1:]], V04)
    assert bad.key not in {c.key for c in kept}
    assert any("IN.SHL" in note for note in notes)
    assert bad.key in {c.key for c in sane_channels([bad, *channels[1:]], V03)[0]}


# --- the solver -------------------------------------------------------------------------------


def test_the_balanced_basis_is_orthonormal_and_sums_to_zero() -> None:
    basis = balanced_basis(17)
    np.testing.assert_allclose(basis.T @ basis, np.eye(16), atol=1e-12)
    np.testing.assert_allclose(basis.sum(axis=0), 0.0, atol=1e-12)


def test_node_systems_equal_the_direct_normal_equations_with_whole_kernels() -> None:
    channels = _network(2e11)
    greens = WholeGreens(QUICK)
    weights = noise_weights(channels, QUICK)
    node = TrialLocation(SOURCE[0] + 0.03, SOURCE[1] - 0.05, 1000.0)
    direct = accumulate(
        kernels_for(channels, node, greens, weights),  # type: ignore[arg-type]
        n_basis=61,
        stride=5,
        shift=QUICK.greens_shift_samples,
        dt=1.0,
    )
    fast, _ = NodeSystems(greens, QUICK, stride=5).normal(  # type: ignore[arg-type]
        channels, node, weights, {}
    )
    np.testing.assert_allclose(fast.ata, direct.ata, rtol=0, atol=1e-9 * np.abs(direct.ata).max())
    np.testing.assert_allclose(fast.atd, direct.atd, rtol=0, atol=1e-9 * np.abs(direct.atd).max())


def test_a_known_force_comes_back_with_zero_net_impulse_and_passes_every_test() -> None:
    result = screen(
        _network(2e11),
        source_lat=SOURCE[0],
        source_lon=SOURCE[1],
        config=QUICK,
        cache=WholeGreens(QUICK),  # type: ignore[arg-type]
    )
    assert result.refusal is None, result.refusal
    assert result.final is not None
    forces = result.final.forces
    assert peak_of(forces) == pytest.approx(2e11, rel=0.15)
    np.testing.assert_allclose(forces.sum(axis=1), 0.0, atol=1e-6 * peak_of(forces))
    np.testing.assert_allclose(forces[:, [0, -1]], 0.0, atol=1e-6 * peak_of(forces))
    truth = _force(2e11).reshape(-1)
    assert np.corrcoef(forces.reshape(-1), truth)[0, 1] > 0.95


def test_the_evidence_asks_for_more_smoothing_when_there_is_more_noise() -> None:
    greens = WholeGreens(QUICK)
    chosen = []
    for noise_m in (2e-9, 2e-8, 2e-7):
        channels = _network(2e11, noise_m=noise_m)
        place = TrialLocation(*SOURCE, 1000.0)
        normal = accumulate(
            kernels_for(channels, place, greens, noise_weights(channels, QUICK)),  # type: ignore[arg-type]
            n_basis=61,
            stride=5,
            shift=QUICK.greens_shift_samples,
            dt=1.0,
        )
        reg = QUICK.regularisation
        solution = solve_normal(
            normal,
            stride=5,
            lambda_min=reg.lambda_min,
            lambda_max=reg.lambda_max,
            n_lambda=reg.n_lambda,
            independent_share=QUICK.independent_share,
            **QUICK.constraints,
        )
        chosen.append(solution.lambda_value)
    assert chosen[0] < chosen[1] < chosen[2]


# --- rotation, bearing and mass ---------------------------------------------------------------


def test_transverse_motion_follows_the_direction_of_arrival() -> None:
    """Far from the source the two azimuths differ by degrees, and only 0.4.0 allows for it."""
    from dataclasses import replace

    place = TrialLocation(30.0, 80.0, 1000.0)
    base = replace(_network(0.0, n_stations=1)[2], latitude=40.0, longitude=95.0)
    turn = arrival_turn(base, place, V04)
    assert arrival_turn(base, place, V03) == 0.0
    assert 5.0 < abs((turn + 180.0) % 360.0 - 180.0) < 12.0

    from serac.adapters.seismic.syngine import geocentric_distance_azimuth

    _, back = geocentric_distance_azimuth(40.0, 95.0, 30.0, 80.0)
    _, azimuth = geocentric_distance_azimuth(30.0, 80.0, 40.0, 95.0)
    pulse = np.zeros(4)
    pulse[1] = 1.0
    zero = np.zeros(4)
    only_transverse = {
        ("up", "Z"): zero,
        ("up", "R"): zero,
        ("north", "Z"): zero,
        ("north", "R"): zero,
        ("east", "T"): pulse,
    }
    radial = replace(base, component="N", sensor_azimuth_deg=(back + 180.0) % 360.0)
    seen = _channel_kernel(only_transverse, radial, azimuth, turn)
    np.testing.assert_allclose(seen, 0.0, atol=1e-12)


def test_whole_kernels_start_before_the_origin(
    repo_root: Path, tmp_path_factory: pytest.TempPathFactory
) -> None:
    from serac.adapters.seismic.syngine import SyngineGreensLibrary
    from serac.adapters.storage.manifest_ledger import JsonlManifestLedger

    def filtered(config: LfhConfig) -> dict[tuple[str, str], np.ndarray]:
        library = SyngineGreensLibrary(
            repo_root / "data/fixtures/greens/lfh", repo_root=repo_root, allow_network=False
        )
        ledger = JsonlManifestLedger(tmp_path_factory.mktemp("ledger") / "manifest.jsonl")
        return GreensCache(library, ledger, config).elementary(0.55, 1000.0)

    old, new = filtered(V03), filtered(V04)
    for name, values in new.items():
        assert values.size == old[name].size + 1200
        assert np.abs(values[:600]).max() > 0


@pytest.mark.parametrize("azimuth", [10.0, 100.0, 190.0, 280.0])
def test_the_bearing_is_the_way_the_mass_moves(azimuth: float) -> None:
    angle = math.radians(azimuth)
    pulse = _force(1.0)[2] / 0.9
    # The mass accelerates towards `azimuth`, so the ground is pushed the other way.
    force = np.vstack([0.5 * pulse, -math.cos(angle) * pulse, -math.sin(angle) * pulse])
    assert momentum_axis_bearing(force, dt=1.0) == pytest.approx(azimuth)
    assert runout_bearing_of(force, V04) == pytest.approx(azimuth)
    assert runout_bearing_of(force, V03) == pytest.approx(runout_azimuth(force, dt=1.0))
    published = force_azimuth(force, summarise(force, dt=1.0), V04)
    assert (published + 180.0) % 360.0 == pytest.approx(azimuth)


def test_the_acceleration_time_does_not_depend_on_a_faint_early_force() -> None:
    clean = _force(2e11)
    noisy = clean.copy()
    noisy[2, 5:75] += 0.06 * 2e11 * np.sin(2 * np.pi * np.arange(70) / 35.0)
    assert half_rise_time_s(clean, dt=1.0) == pytest.approx(45.0, abs=2.0)
    assert half_rise_time_s(noisy, dt=1.0) == pytest.approx(half_rise_time_s(clean, dt=1.0), abs=3)

    def mass(force: np.ndarray, half_rise: bool) -> float:
        return seismic_impulse_estimate(
            force, dt=1.0, config=V04.mass, half_rise=half_rise
        ).mass_kg_p50

    assert mass(noisy, True) / mass(clean, True) == pytest.approx(1.0, abs=0.1)
    assert mass(noisy, False) / mass(clean, False) < 0.7
