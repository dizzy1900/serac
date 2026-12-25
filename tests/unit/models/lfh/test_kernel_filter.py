"""Does the true force explain noise-free data? Not while the filter damages the kernels.

SYNTHETIC: a known force pushed through committed, modelled Green's functions (PREM), with no
noise added. The data are made from the unfiltered responses and band-passed afterwards, as the
ground and `prepare_channels` do it. Synthetics made from the filtered kernels, as in
`test_inversion.py`, cannot see this fault, because both sides then carry it.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import numpy as np
import pytest

from serac.adapters.seismic.syngine import SyngineGreensLibrary, as_arrays, rotate_to_zne
from serac.adapters.storage.manifest_ledger import JsonlManifestLedger
from serac.models.lfh.config import LfhConfig
from serac.models.lfh.gsf import GreensCache
from serac.models.lfh.inversion import design_matrix
from serac.models.lfh.report import KERNEL_WARNING
from serac.models.lfh.waveforms import bandpass

CONFIG = LfhConfig()
#: Distances (degrees) and made-up azimuths. The Green's sets are committed fixtures.
STATIONS = ((0.55, 20.0), (0.65, 110.0), (0.70, 200.0))
#: Long enough for the filter's response to die out before the kernel starts.
PAD = 600
MAX_MISFIT = 0.01

Elementary = dict[tuple[str, str], np.ndarray]


@pytest.fixture(scope="module")
def cache(repo_root: Path, tmp_path_factory: pytest.TempPathFactory) -> GreensCache:
    library = SyngineGreensLibrary(
        repo_root / "data/fixtures/greens/lfh", repo_root=repo_root, allow_network=False
    )
    ledger = JsonlManifestLedger(tmp_path_factory.mktemp("ledger") / "manifest.jsonl")
    return GreensCache(library, ledger, CONFIG)


def _synthetic_force() -> np.ndarray:
    """SYNTHETIC. One 90 s cycle of 2e11 N starting 20 s after origin, mostly horizontal."""
    t = np.arange(CONFIG.n_source_samples) * CONFIG.dt_s - CONFIG.source_lead_s - 20.0
    shape = np.where((t >= 0) & (t <= 90.0), np.sin(2 * np.pi * t / 90.0), 0.0)
    force = np.vstack([-0.5 * shape, 0.3 * shape, 1.0 * shape])
    return np.asarray(force * 2e11 / float(np.linalg.norm(force, axis=0).max()))


def _predict(kernels: np.ndarray, force: np.ndarray, *, n_time: int, shift: int) -> np.ndarray:
    """What M2's own forward model says this force records."""
    matrix = design_matrix(
        kernels, n_time=n_time, n_basis=force.shape[1], stride=1, shift=shift, dt=CONFIG.dt_s
    )
    return np.asarray(matrix @ force.reshape(-1))


def _padded(raw: Elementary) -> Elementary:
    """Zeros before the response, so the filter has somewhere to put what it moves earlier."""
    return {
        name: bandpass(np.pad(values, (PAD, PAD)), dt=CONFIG.dt_s, config=CONFIG)
        for name, values in raw.items()
    }


def _misfit_of_the_true_force(
    cache: GreensCache, kernel_of: Callable[[float, Elementary], Elementary], *, shift: int
) -> float:
    """Share of the noise-free data power that the force behind the data does not explain."""
    force = _synthetic_force()
    missed = total = 0.0
    for distance, azimuth in STATIONS:
        raw = as_arrays(cache.library.get(cache.request_for(distance, 1000.0), cache.ledger))
        truth = rotate_to_zne(raw, azimuth)
        kernels = rotate_to_zne(kernel_of(distance, raw), azimuth)
        for component in ("Z", "N", "E"):
            ground = _predict(
                truth[component],
                force,
                n_time=CONFIG.n_window_samples,
                shift=CONFIG.greens_shift_samples,
            )
            data = bandpass(ground, dt=CONFIG.dt_s, config=CONFIG)
            model = _predict(kernels[component], force, n_time=data.size, shift=shift)
            missed += float(np.sum((data - model) ** 2))
            total += float(np.sum(data**2))
    return missed / total


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason=(
        "RELEASE_STATUS.md Known gap 82: the band-pass damages the Green's functions in every M2 "
        "version. A version that repairs the kernels has to pass this; delete the marker then"
    ),
)
def test_the_true_force_explains_noise_free_data(cache: GreensCache) -> None:
    misfit = _misfit_of_the_true_force(
        cache,
        lambda distance, _: cache.elementary(distance, 1000.0),
        shift=CONFIG.greens_shift_samples,
    )
    assert misfit < MAX_MISFIT


def test_padding_before_the_filter_repairs_the_kernel(cache: GreensCache) -> None:
    """The check above can be met, so its failure is the kernel's and not the test's."""
    misfit = _misfit_of_the_true_force(
        cache, lambda _, raw: _padded(raw), shift=CONFIG.greens_shift_samples + PAD
    )
    assert misfit < MAX_MISFIT


def test_keeping_the_part_before_zero_is_not_enough(cache: GreensCache) -> None:
    """The second fault: the filter reflects each kernel at its first sample."""

    def rejoined(distance: float, raw: Elementary) -> Elementary:
        damaged = cache.elementary(distance, 1000.0)
        return {
            name: np.concatenate([values[:PAD], damaged[name], values[PAD + damaged[name].size :]])
            for name, values in _padded(raw).items()
        }

    misfit = _misfit_of_the_true_force(cache, rejoined, shift=CONFIG.greens_shift_samples + PAD)
    assert misfit > MAX_MISFIT


def test_every_report_that_prints_a_force_carries_the_warning(repo_root: Path) -> None:
    reports = (repo_root / "reports/m2").glob("*.md")
    printing = [p for p in reports if "| Peak force |" in p.read_text(encoding="utf-8")]
    assert len(printing) == 3
    silent = [p.name for p in printing if KERNEL_WARNING not in p.read_text(encoding="utf-8")]
    assert not silent, f"these print a force without the known-fault warning: {silent}"
