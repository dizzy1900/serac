"""Putting a published release on the solver's grid without gaining or losing any of it (G12).

Two mistakes are easy here and both change the volume by more than the solver's own error. A
thickness measured at right angles to the slope is not a depth: Blatten's grid holds 9.358
million m3 read correctly and 7.92 million m3 if read as vertical. And interpolating a thin,
sharp-edged mass onto another grid does not conserve it, so cells are averaged by area instead.
"""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

from serac.errors import SeracError

F64 = NDArray[np.float64]
BOOL = NDArray[np.bool_]

MAX_VOLUME_ERROR = 0.005
"""Gate G12: the emplaced release matches the volume asked for within 0.5%."""


class EmplacementError(SeracError):
    """The release on the grid is not the release that was asked for."""


def vertical_depth(normal_thickness: F64, bed: F64, cell_m: float) -> F64:
    """Slope-normal thickness divided by the cosine of the bed slope."""
    dzdy, dzdx = np.gradient(bed, cell_m)
    out: F64 = normal_thickness * np.sqrt(1.0 + dzdx**2 + dzdy**2)
    return out


def coarsen(grid: F64, factor: int) -> F64:
    """Block means. Trailing rows and columns that do not fill a block are padded with zero."""
    rows, cols = grid.shape
    padded = np.pad(grid, ((0, -rows % factor), (0, -cols % factor)))
    r, c = padded.shape
    out: F64 = padded.reshape(r // factor, factor, c // factor, factor).mean(axis=(1, 3))
    return out


def refine(grid: F64, factor: int) -> F64:
    """Each cell split into `factor` x `factor` equal ones, for the half-cell reruns."""
    return np.asarray(np.repeat(np.repeat(grid, factor, axis=0), factor, axis=1), dtype=np.float64)


def scale_to_volume(depth: F64, volume_m3: float, cell_m: float, domain: BOOL) -> F64:
    """Scale a depth grid to a volume; refuse a release that hangs over the edge of the domain."""
    held = float(depth[domain].sum()) * cell_m**2
    total = float(depth.sum()) * cell_m**2
    if not held > 0:
        raise EmplacementError("the release does not touch the model domain")
    if (total - held) / total > MAX_VOLUME_ERROR:
        raise EmplacementError(
            f"{(total - held) / total:.1%} of the release lies outside the model domain"
        )
    out: F64 = np.where(domain, depth, 0.0) * (volume_m3 / held)
    check_volume(out, volume_m3, cell_m)
    return out


def uniform_release(outline: BOOL, volume_m3: float, cell_m: float, domain: BOOL) -> F64:
    """The registered fallback: the source outline at one thickness."""
    return scale_to_volume(outline.astype(np.float64), volume_m3, cell_m, domain)


def check_volume(depth: F64, volume_m3: float, cell_m: float) -> float:
    """Relative error of the emplaced volume; raises above the gate's 0.5%."""
    error = float(depth.sum()) * cell_m**2 / volume_m3 - 1.0
    if (depth < 0).any() or abs(error) > MAX_VOLUME_ERROR:
        raise EmplacementError(f"emplaced volume is off by {error:.2%}")
    return error
