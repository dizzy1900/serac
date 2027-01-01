"""Measure gap 83: where the conditioned corridor bed drains only across a corner.

Writes `reports/runout/connectivity.json`. At each resolution, in `links` mode, it lists the cells
that depend on the solver's corner links over a sill of more than 1 m; in `carve` mode, every cell
`carve_corners` lowered. The totals cover them all. `notches` counts the corners between two higher
cells, and how many of them the solver keeps shut because they lie on a ridge. No flow is run and
no arrival time is read.

    python scripts/runout_connectivity_report.py [--repo .] [--dem path/to/glo30_crop.tif]

The DEM is the ledgered Copernicus GLO-30 crop. It is not committed; `--dem` names a copy outside
the repository. `find_corridor_dem` hashes it and refuses one the ledger does not record.
"""

from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from serac.models.runout.bed_choice import TODAY, require_accepted_bed
from serac.models.runout.connectivity import CONNECTIVITIES, Connectivity
from serac.models.runout.terrain import DEFAULT_AOI, CorridorTerrain, corridor_terrain

RESOLUTIONS = (90.0, 60.0, 30.0)


def terrain(
    repo: Path, dem: Path | None, resolution_m: float, connectivity: Connectivity
) -> CorridorTerrain:
    """The corridor, for this report and for the four that import this function.

    They give the solver no side outlets, so on an open bed the edge would be closed without a word.
    """
    ground = corridor_terrain(repo, resolution_m=resolution_m, connectivity=connectivity, dem=dem)
    if ground.side_outlet_mask is not None or ground.extension_mask is not None:
        raise ValueError(
            "this report closes the edge of the corridor, so it cannot use a bed with side outlets "
            "or added ground"
        )
    return ground


def ground_to_run_on(
    repo: Path, dem: Path | None, resolution_m: float, connectivity: Connectivity
) -> CorridorTerrain:
    """`terrain`, for the reports that run the solver on it. They know today's bed only, so they
    refuse for as long as it is not accepted."""
    require_accepted_bed(repo, TODAY)
    return terrain(repo, dem, resolution_m, connectivity)


def table(cells: list[dict[str, Any]], depth: str, over_m: float) -> dict[str, Any]:
    """The cells more than `over_m` deep as columns and rows."""
    deep = [cell for cell in cells if cell[depth] is None or cell[depth] > over_m]
    columns = sorted(deep[0]) if deep else []
    rounded = [
        [round(v, 3) if isinstance(v := cell[name], float) else v for name in columns]
        for cell in deep
    ]
    return {"columns": columns, "rows": rounded}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path("."))
    parser.add_argument("--dem", type=Path)
    args = parser.parse_args()
    rows: list[dict[str, Any]] = []
    for resolution_m in RESOLUTIONS:
        for connectivity in CONNECTIVITIES:
            row = terrain(args.repo, args.dem, resolution_m, connectivity).connectivity_report()
            for key, depth, over_m in (("cuts", "depth_m", 0.0), ("corner_saddles", "rise_m", 1.0)):
                row[key]["cells"] = table(row[key]["cells"], depth, over_m)
                row[key]["cells_listed"] = f"deeper than {over_m:g} m" if over_m else "all"
            rows.append(row)
            print(  # noqa: T201
                f"{resolution_m:g} m {connectivity}: "
                + json.dumps(
                    {
                        "fill": {k: v for k, v in row["fill"].items() if k != "largest"},
                        **{
                            key: {k: v for k, v in row[key].items() if k != "cells"}
                            for key in ("cuts", "corner_saddles")
                        },
                        "notches": row["notches"],
                        "active": row["active_cells"],
                        "undrained": row["cells_undrained_through_faces"],
                        "behind_a_sill_over_1_m": row["cells_behind_a_sill_over_1_m"],
                    }
                ),
                flush=True,
            )
    out = {
        "generated_utc": datetime.now(tz=UTC).isoformat(),
        "generator": "scripts/runout_connectivity_report.py",
        "aoi_id": DEFAULT_AOI,
        "provenance": "derived",
        "source": "Copernicus GLO-30 (dem_glo30 rows of data/manifest.jsonl) and OSM corridor",
        "note": (
            "Conditioning only: no flow was run. `links` leaves the bed as filled and the solver "
            "passes water across the corners listed. `carve` lowers the cells listed instead."
        ),
        "runs": rows,
    }
    path = args.repo / "reports" / "runout" / "connectivity.json"
    path.write_text(json.dumps(out, sort_keys=True, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"wrote {path}")  # noqa: T201


if __name__ == "__main__":
    main()
