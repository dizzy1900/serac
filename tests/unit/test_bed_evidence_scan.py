"""`scripts/bed_evidence_scan.py`: fetching a ground scan, its cells, and the words for a witness.

Every point and height here is made up in the test (`provenance: synthetic`). The LAZ decoder is not
in the lock file, so the step from bytes to points is replaced.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import shutil
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pytest

EPSG = 32645


@pytest.fixture(scope="module")
def scan(repo_root: Path) -> Any:
    name = "bed_evidence_scan"
    spec = importlib.util.spec_from_file_location(name, repo_root / "scripts" / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def cloud(west: float, south: float, count: int = 60_000) -> np.ndarray:
    rng = np.random.default_rng(5)
    x, y = west + rng.uniform(0, 400, count), south + rng.uniform(0, 300, count)
    z = 600.0 + 0.3 * (x - west) + rng.normal(0.0, 0.8, count)
    wrong = rng.choice(count, 600, replace=False)
    z[wrong] -= rng.uniform(5.0, 1900.0, 600)
    x[:40], y[:40] = west + 8.0 * np.arange(40), south + 8.0  # on the lines between cells
    return np.round(np.column_stack([x, y, z]) * 4000.0) / 4000.0


def as_first_written(points: Any, p: np.ndarray) -> np.ndarray:
    """The reduction to cells as it stood when A3.13 was committed."""
    p = p[(p[:, 2] > points.lib.LOWEST_M) & (p[:, 2] < points.lib.HIGHEST_M)]
    west = np.floor(p[:, 0].min() / 8.0) * 8.0
    north = np.ceil(p[:, 1].max() / 8.0) * 8.0
    col = np.floor((p[:, 0] - west) / 8.0).astype(np.int64)
    row = np.floor((north - p[:, 1]) / 8.0).astype(np.int64)
    z = np.full((int(row.max()) + 1, int(col.max()) + 1), np.nan)
    for r, c in set(zip(row.tolist(), col.tolist(), strict=True)):
        h = np.sort(p[(row == r) & (col == c), 2])
        near = np.searchsorted(h, h + 1.5, "right") - np.searchsorted(h, h - 1.5)
        if (near >= 3).any():
            z[r, c] = np.median(h[near >= 3])
    return z


def test_the_cells_are_those_of_the_first_code_whatever_the_blocks(scan: Any) -> None:
    p = cloud(324_003.3, 3_108_001.7)
    old = as_first_written(scan.points, p)
    whole = scan.points.scan_cells([p], "made up")
    parts = scan.points.scan_cells(np.array_split(p, 7), "made up")
    assert np.array_equal(whole["z"], parts["z"], equal_nan=True)
    assert np.array_equal(whole["z"], old, equal_nan=True)
    assert np.isfinite(old).sum() > 1500
    assert parts["count"].sum() == parts["points"]


def test_no_point_with_a_height_is_refused(scan: Any) -> None:
    with pytest.raises(SystemExit, match="no point"):
        scan.points.scan_cells([np.asarray([[3e5, 3e6, -5.0]])], "made up")


def test_fetch_keeps_cells_and_a_row_but_not_the_file(
    scan: Any, repo_root: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    shutil.copytree(repo_root / "data" / "aoi", tmp_path / "data" / "aoi")
    frame, line = scan.river_line(repo_root)
    middle = line[len(line) // 2]
    made = cloud(middle[0] - 200.0, middle[1] - 150.0)
    monkeypatch.setattr(scan, "FILES", {"made_up": 9})
    monkeypatch.setattr(scan, "download", lambda url, size: b"made up!!")
    monkeypatch.setattr(scan, "blocks_of", lambda body, name: iter(np.array_split(made, 3)))
    args = argparse.Namespace(repo=tmp_path, yes=False)
    scan.stage_fetch(args)
    assert not (tmp_path / "data/manifest.jsonl").exists()
    args.yes = True
    monkeypatch.setattr(scan.shutil, "disk_usage", lambda p: argparse.Namespace(free=6_999_999_999))
    with pytest.raises(SystemExit, match="7 GB"):
        scan.stage_fetch(args)
    monkeypatch.setattr(scan.shutil, "disk_usage", lambda p: argparse.Namespace(free=8_000_000_000))
    scan.stage_fetch(args)
    rows = [json.loads(v) for v in (tmp_path / "data/manifest.jsonl").read_text().splitlines()]
    assert len(rows) == 1 and rows[0]["retention"] == "transient" and rows[0]["size_bytes"] == 9
    assert "Not Provided" in rows[0]["licence"]
    folder = tmp_path / "data/raw/bed_evidence/scan"
    assert sorted(p.name for p in folder.iterdir()) == ["made_up.cells.npz", "made_up.near.npz"]
    near = np.load(folder / "made_up.near.npz")["xyz_quarter_mm"] / 4000.0
    _, off = frame.inverse(near[:, 0], near[:, 1])
    assert 0 < len(near) < len(made) and np.nanmax(np.abs(off)) <= 151.0
    assert len(scan.rules.held_scans(tmp_path)) == 1  # the near points are not taken for a scan
    geoid = scan.lib.Geoid.of(repo_root)
    held = scan.points.read_scan(folder / "made_up.cells.npz", geoid, epsg=EPSG)
    straight = scan.points.scan_window(made, "made_up", geoid, epsg=EPSG)
    assert held.unit == "made_up" and held.day is None
    assert np.array_equal(held.z, straight.z, equal_nan=True)
    scan.stage_fetch(args)  # held already: nothing is asked for again
    assert len((tmp_path / "data/manifest.jsonl").read_text().splitlines()) == 1


@pytest.mark.parametrize(
    ("high", "deep", "within", "said"),
    [
        (True, False, False, "contradicts"),
        (False, True, False, "contradicts"),
        (False, False, True, "agrees"),
        (True, True, False, "silent"),
        (False, False, False, "silent"),
    ],
)
def test_the_three_words(scan: Any, high: bool, deep: bool, within: bool, said: str) -> None:
    assert scan.word({"too_high": high, "too_deep": deep, "within": within})[0] == said
    assert scan.word(None)[0] == "silent"
