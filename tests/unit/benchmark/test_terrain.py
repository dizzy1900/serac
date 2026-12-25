"""Reading a pack's terrain again, from a local file that stands in for the provider's."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import numpy as np
import pytest

from serac.adapters.eo.cog_window import GridWindow, read_grid, read_window, write_grid
from serac.adapters.storage.manifest_ledger import sha256_of_file
from serac.benchmark.packs import PackError, Source, Terrain
from serac.benchmark.terrain import STEP_M, fetch_terrain, join_surfaces, read_source

SOURCE = Source(key="s", url="https://example.org", sha256="0" * 64, quote="synthetic")


def terrain(remote: Path, sha256: str = "0" * 64, **changes: object) -> Terrain:
    fields: dict[str, object] = {
        "product": "test",
        "urls": [str(remote)],
        "acquired_from": date(2000, 1, 1),
        "acquired_to": date(2000, 1, 2),
        "acquired_source": SOURCE,
        "path": "data/raw/runout_benchmark/x/t.tif",
        "sha256": sha256,
        "committed": False,
        "epsg": 32632,
        "cell_m": 20.0,
        "bounds": (500_040.0, 5_000_020.0, 500_200.0, 5_000_140.0),
        "resampling": "average",
        "vertical_datum": "none",
        "includes_release": True,
        "licence": "none",
    }
    return Terrain.model_validate({**fields, **changes})


@pytest.fixture
def remote(tmp_path: Path) -> Path:
    """A plane on 2 m cells: 0.1 m up per metre east, 0.05 m down per metre south."""
    window = GridWindow(32632, 500_000.0, 5_000_200.0, 2.0, 150, 100)
    row, col = np.mgrid[0:100, 0:150]
    path = tmp_path / "remote.tif"
    write_grid(path, 1000 + 0.2 * (col + 0.5) - 0.1 * (row + 0.5), window, {})
    return path


def test_a_window_is_averaged_onto_its_own_grid(remote: Path) -> None:
    data, window = read_source(terrain(remote))
    assert (window.width, window.height) == (8, 6)
    east = window.west + (np.arange(8) + 0.5) * 20 - 500_000.0
    south = 5_000_200.0 - (window.north - (np.arange(6) + 0.5) * 20)
    exact = 1000 + 0.1 * east[None, :] - 0.05 * south[:, None]
    assert np.abs(data - exact).max() <= STEP_M / 2 + 1e-3


def test_cells_outside_every_source_are_empty_and_later_sources_fill_them(
    remote: Path, tmp_path: Path
) -> None:
    window = GridWindow(32632, 499_960.0, 5_000_200.0, 20.0, 6, 2)
    alone = read_window([str(remote)], window)
    assert np.isnan(alone[:, :2]).all() and np.isfinite(alone[:, 2:]).all()
    backstop = tmp_path / "backstop.tif"
    write_grid(backstop, np.full((2, 6), 7.0), window, {})
    both = read_window([str(remote), str(backstop)], window)
    assert (both[:, :2] == 7.0).all()
    assert (both[:, 2:] == alone[:, 2:]).all()


def test_a_missing_grid_is_fetched_and_checked_against_its_hash(
    remote: Path, tmp_path: Path
) -> None:
    with pytest.raises(PackError, match="not the grid the pack was built on"):
        fetch_terrain(tmp_path, terrain(remote))
    path = tmp_path / "data/raw/runout_benchmark/x/t.tif"
    assert not path.exists()

    data, window = read_source(terrain(remote))
    write_grid(path, data, window, {"source": "test", "step_m": str(STEP_M)})
    known = terrain(remote, sha256_of_file(path))
    path.unlink()
    assert fetch_terrain(tmp_path, known).endswith("fetched")
    assert "agrees with its source to 0.0000 m" in fetch_terrain(tmp_path, known)

    kept, _ = read_grid(path)
    write_grid(path, kept + 1.0, window, {})
    with pytest.raises(PackError, match=r"differs by up to 1\.00 m"):
        fetch_terrain(tmp_path, known)


def test_two_surfaces_meet_without_a_step() -> None:
    slope = np.linspace(100.0, 50.0, 60)[None, :] * np.ones((5, 1))
    fine = np.where(np.arange(60) < 30, slope, np.nan)
    coarse = slope - 7.0  # another datum
    out, shift = join_surfaces(fine, coarse, 10)
    assert shift == pytest.approx(7.0)
    assert out == pytest.approx(slope)
    # what the shift cannot remove is spread over the blend and is not left as a wall
    tilted, _ = join_surfaces(fine, coarse + 0.2 * np.arange(60), 10)
    assert np.abs(np.diff(tilted - slope, axis=1)).max() < 1.0
    assert tilted[:, :19] == pytest.approx(slope[:, :19])
    holes = coarse.copy()
    holes[:, 5] = np.nan
    assert np.isfinite(join_surfaces(fine, holes, 10)[0]).all()
    with pytest.raises(PackError, match="share no cell"):
        join_surfaces(fine, np.where(np.isfinite(fine), np.nan, coarse), 10)


def test_a_grid_from_an_archive_says_so(remote: Path) -> None:
    with pytest.raises(PackError, match="inside an archive"):
        read_source(terrain(remote, resampling="none"))
