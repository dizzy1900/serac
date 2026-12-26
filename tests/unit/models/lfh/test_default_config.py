"""The default is config 0.1.0, and it still gives the numbers committed under its seal.

The opt-in versions read other records and check them in ways 0.1.0 does not. These tests hold the
default to its own records, so that a rule meant for one of them cannot reach it.
"""

from __future__ import annotations

import inspect
import json
import math
from pathlib import Path

import pytest

from serac import cli_lfh
from serac.adapters.seismic.syngine import SyngineGreensLibrary
from serac.adapters.storage.manifest_ledger import JsonlManifestLedger
from serac.models.lfh.config import (
    BROADBAND_CONFIG_VERSION,
    CANDIDATE_CONFIG_VERSION,
    REPAIRED_CONFIG_VERSION,
    LfhConfig,
    config_for_version,
    read_seal,
)
from serac.models.lfh.gsf import GreensCache, TrialLocation, kernels_for
from serac.models.lfh.inversion import accumulate, invert, solve_normal
from serac.models.lfh.pipeline import fixture_dir_for, warning_for
from serac.models.lfh.references import load_references
from serac.models.lfh.waveforms import (
    prepare_channels,
    read_event_waveforms,
    select_channels,
    station_weights,
)

#: Sealed on 3 September 2026, before the opt-in versions existed.
SEALED_HASH = "4762e79e5879b7b2559a0f7d476dddd45fc2dd869858f7a5e023535ff1a0d988"
EVENTS = [
    "bingham-canyon-2013-1",
    "taan-fiord-2015",
    "lamplugh-glacier-2016",
    "chamoli-2021",
    "langtang-lhende-2026",
    "blatten-2025",
]

SAME = 1e-5
"""The records were made on a Mac. Linux differs from them by up to 1.2e-6."""


def _committed(repo: Path, event: str) -> dict:
    return json.loads((repo / "reports/m2" / f"{event}.json").read_text(encoding="utf-8"))


def test_the_default_is_the_sealed_config(repo_root: Path) -> None:
    seal = read_seal(repo_root)
    assert seal is not None
    assert LfhConfig().config_hash() == seal.config_hash == SEALED_HASH
    default = inspect.signature(cli_lfh.run_inversion).parameters["config_version"].default
    assert config_for_version(default) == LfhConfig()
    assert {_committed(repo_root, event)["config_hash"] for event in EVENTS} == {SEALED_HASH}


def test_the_default_reads_the_lh_records_and_the_broadband_ones_are_opt_in(
    repo_root: Path,
) -> None:
    broadband = config_for_version(BROADBAND_CONFIG_VERSION)
    for event in EVENTS:
        target = load_references(repo_root).target(event)
        assert fixture_dir_for(target, LfhConfig()) == Path("data/fixtures/lfh") / event
        assert fixture_dir_for(target, broadband) == Path("data/fixtures/lfh/multiband") / event
        assert fixture_dir_for(target, broadband, "lh") == Path("data/fixtures/lfh") / event
    with pytest.raises(ValueError, match="LH\\? channels only"):
        fixture_dir_for(target, LfhConfig(), "multiband")


def test_only_opt_in_runs_open_their_notes_with_the_kernel_warning(repo_root: Path) -> None:
    assert warning_for(LfhConfig()) == ""
    computed = _committed(repo_root, "taan-fiord-2015")["force_history"]
    assert computed["notes"].startswith("gSF over"), "the sealed records carry no warning"
    for version in (BROADBAND_CONFIG_VERSION, CANDIDATE_CONFIG_VERSION):
        warning = warning_for(config_for_version(version))
        assert "EXPLORATORY" in warning and "must not feed M4 or M5" in warning
        assert "Green's functions" in warning
    repaired = warning_for(config_for_version(REPAIRED_CONFIG_VERSION))
    assert "EXPLORATORY" in repaired and "must not feed M4 or M5" in repaired
    assert "gap 100" in repaired


def test_taan_fiord_re_inverts_to_the_committed_numbers(repo_root: Path, tmp_path: Path) -> None:
    """Offline, at the recorded node: the channels, the fit and the L-curve of the sealed run."""
    config = LfhConfig()
    record = _committed(repo_root, "taan-fiord-2015")
    history = record["force_history"]
    target = load_references(repo_root).target("taan-fiord-2015")
    stream, inventory = read_event_waveforms(repo_root / fixture_dir_for(target, config))
    prepared, _ = prepare_channels(
        stream,
        inventory,
        origin_utc=target.origin_utc,
        source_lat=target.source_latitude,
        source_lon=target.source_longitude,
        config=config,
    )
    channels, _ = select_channels(prepared, config)
    assert [c.key for c in channels] == [s["key"] for s in record["stations"]]
    for channel, station in zip(channels, record["stations"], strict=True):
        assert channel.amplitude == pytest.approx(station["peak_displacement_m"], rel=SAME)
        assert channel.snr == pytest.approx(station["pre_event_snr"], abs=6e-4)

    where = history["source_location"]
    library = SyngineGreensLibrary(
        repo_root / "data/fixtures/greens/lfh", repo_root=repo_root, allow_network=False
    )
    cache = GreensCache(library, JsonlManifestLedger(tmp_path / "manifest.jsonl"), config)
    node = TrialLocation(where["latitude"], where["longitude"], where["depth_km"] * 1000.0)
    kernels = kernels_for(channels, node, cache, station_weights(channels))
    shift, regularisation = config.greens_shift_samples, config.regularisation

    # The recorded fit is the grid search's, on its coarse force basis and its own lambda.
    grid = record["grid_search"]
    coarse = accumulate(
        kernels,
        n_basis=math.ceil(config.n_source_samples / grid["stride"]),
        stride=grid["stride"],
        shift=shift,
        dt=config.dt_s,
    )
    fit = solve_normal(
        coarse,
        stride=grid["stride"],
        zero_endpoints=regularisation.zero_endpoints,
        lambda_value=grid["lambda_value"],
    )
    assert fit.variance_reduction == pytest.approx(history["variance_reduction"], rel=SAME)

    final = invert(
        kernels,
        n_basis=config.n_source_samples,
        stride=1,
        shift=shift,
        dt=config.dt_s,
        zero_endpoints=regularisation.zero_endpoints,
        lambda_min=regularisation.lambda_min,
        lambda_max=regularisation.lambda_max,
        n_lambda=regularisation.n_lambda,
    )
    assert final.lambda_value == pytest.approx(history["lambda_value"], rel=SAME)
    assert final.l_curve is not None
    curve = final.l_curve.as_dict()
    for name in ("residual_norm", "solution_norm"):
        assert curve[name] == pytest.approx(record["l_curve"][name], rel=SAME)
