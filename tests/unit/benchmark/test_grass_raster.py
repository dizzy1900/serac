"""The GRASS raster reader of `scripts/build_benchmark_terrain.py`, on a made-up raster."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np
import pyarrow as pa


def test_plain_packed_and_empty_rows_are_read(tmp_path: Path) -> None:
    path = Path(__file__).parents[3] / "scripts" / "build_benchmark_terrain.py"
    spec = importlib.util.spec_from_file_location("build_benchmark_terrain", path)
    assert spec is not None and spec.loader is not None
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)

    want = np.array([[1.5, 2.5, 3.5], [4.0, 5.0, 6.0], [7.0, 8.0, 9.0], [0.0, 0.0, 0.0]], "f4")
    codec = pa.Codec("zstd")
    rows = [
        b"\0" + want[0].astype(">f4").tobytes(),
        b"\1" + codec.compress(want[1].astype(">f4").tobytes(), asbytes=True),
        b"\1" + codec.compress(want[2].astype(">f8").tobytes(), asbytes=True),
        b"",
    ]
    starts = np.cumsum([1 + 8 * 5, *map(len, rows)])
    raster = tmp_path / "synthetic"
    raster.write_bytes(
        b"\10" + b"".join(int(s).to_bytes(8, "big") for s in starts) + b"".join(rows)
    )
    assert np.array_equal(script.read_fcell(raster, 4, 3), want)
