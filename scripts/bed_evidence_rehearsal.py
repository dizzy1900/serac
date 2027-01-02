"""The whole answer command on the real river line, with made-up strips whose truth is known.

Every height of the strips is invented (`provenance: synthetic`): the radar ground, with the floor
of one of the two beds cut into it as the truth, three days, noise, and a shift up or down. Because
synthetic data may not lie under `data/` of this repository, it works in a throwaway copy only: a
folder whose name starts with `rehearsal`, which holds the repository and the ledgered 30 m tiles.

    git worktree add --detach ../rehearsal-a && cp -R data/raw/dem_* ../rehearsal-a/data/raw/
    cd ../rehearsal-a
    python scripts/bed_evidence_rehearsal.py --work ../rehearsal-work --truth patch-breach

It writes one summary into `--work`. The one on record is `reports/bed_evidence/rehearsal.json`. It
says how the code behaves on ground of this kind, and nothing about the real river.
"""

# ruff: noqa: T201  (a script; progress goes to stdout)
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray

sys.path.insert(0, str(Path(__file__).parent))

F64 = NDArray[np.float64]
DAYS = (("20141015", 4.0), ("20151103", -3.0), ("20161106", 7.0))
"""Three days with no snow, and how far each strip stands too high."""
MADE_UP = "_0000_MADEUP_MADEUP"
WALL_M = 45.0
LEAN_M = 24.0


def true_floor(floors: dict[str, F64], truth: str, wall_km: float | None) -> tuple[F64, F64]:
    """The middle of each 60 m piece in km, and the floor that the strips will show."""
    floor = floors[f"{truth}_30"].copy()
    km = np.asarray((np.arange(floor.size) + 0.5) * 0.06, dtype=np.float64)
    if wall_km is not None:
        floor = floor + WALL_M * np.clip(1.3 - np.abs(km - wall_km) / 0.15, 0.0, 1.0)
    return km, floor


def write_windows(
    repo: Path, work: Path, truth: str, wall_km: float | None, lean: bool, upto: float
) -> None:
    import bed_evidence_earthdata as account
    import bed_evidence_windows as lib
    import rasterio
    from pyproj import Transformer
    from rasterio.transform import from_origin
    from scipy.ndimage import map_coordinates
    from scipy.spatial import cKDTree

    from serac.models.runout.corridor import load_frame

    rules = lib.rules
    frame = load_frame(repo / "data" / "aoi" / rules.AOI, rules.EPSG)
    geoid = lib.Geoid.of(repo)
    km, floor = true_floor(dict(np.load(work / "bed_evidence_floors.npz")), truth, wall_km)
    known = np.isfinite(floor)
    radar = lib.real_ground(repo, work, geoid)
    tree = cKDTree(np.asarray(frame.points))
    to_lonlat = Transformer.from_crs(rules.EPSG, 4326, always_xy=True)
    folder = repo / rules.RAW / "hma8m"
    folder.mkdir(parents=True, exist_ok=True)
    for part in account.pieces(repo):
        if part["km_from"] >= upto:
            break
        west, south, east, north = part["bounds"]
        west, north = np.floor(west / 8) * 8 + 3, np.ceil(north / 8) * 8 + 5
        nx, ny = int((east - west) / 8), int((north - south) / 8)
        x, y = np.meshgrid(west + 8 * (np.arange(nx) + 0.5), north - 8 * (np.arange(ny) + 0.5))
        at = [(radar.y_max - y) / 30 - 0.5, (x - radar.x_min) / 30 - 0.5]
        glo = np.where(np.isfinite(radar.glo), radar.glo, np.nanmin(radar.glo))
        z = np.asarray(map_coordinates(glo, at, order=3, mode="nearest"))
        far, _ = tree.query(np.column_stack([x.ravel(), y.ravel()]), distance_upper_bound=300)
        near = (far < 300).reshape(x.shape)
        s, n = frame.inverse(x[near], y[near])
        low, off = np.interp(s / 1000, km[known], floor[known]), np.abs(n)
        bank = np.minimum(z[near], low + 0.8 * np.clip(off - 14, 0, None))
        z[near] = np.where(off < 160, np.maximum(bank, low), z[near])
        lon, lat = to_lonlat.transform(x, y)
        ellipsoid = z + geoid.height(lat, lon)
        for i, (day, up) in enumerate(DAYS):
            rng = np.random.default_rng(1000 * i + int(part["km_from"]))
            knots = rng.normal(size=(ny // 5 + 6, nx // 5 + 6))
            rows = np.meshgrid(np.arange(ny) / 5, np.arange(nx) / 5, indexing="ij")
            noise = 0.6 * map_coordinates(knots, rows, order=3, mode="nearest") / 0.65
            h = ellipsoid + noise + rng.normal(0, 0.4, z.shape) + up
            if lean and i == 2:
                h += LEAN_M * float(np.clip((part["km_from"] - 15) / 20, 0, 1))
            unit = f"HMA_DEM8m_AT_{day}{MADE_UP}"
            with rasterio.open(
                folder / f"{unit}_km{part['km_from']:05.1f}.tif", "w", driver="GTiff", height=ny,
                width=nx, count=1, dtype="float32", crs=f"EPSG:{rules.EPSG}", nodata=-9999.0,
                transform=from_origin(west, north, 8, 8), compress="deflate",
            ) as out:  # fmt: skip
                out.write(h.astype(np.float32), 1)
                out.update_tags(
                    source_granule=f"{unit}.tif", day=f"{day[:4]}-{day[4:6]}-{day[6:]}",
                    km_from=part["km_from"], km_to=part["km_to"], provenance="synthetic",
                )  # fmt: skip


def wrong(verdict: str | None, errors: list[F64], margin: float) -> bool:
    """Whether a verdict contradicts what was built, `errors` being bed minus truth by grid."""
    if verdict is None:
        return False
    if verdict == "agrees":
        return all(abs(float(np.nanmedian(e))) > margin for e in errors)
    sign = 1.0 if verdict.endswith("high") else -1.0
    return all(float(np.nanmax(sign * e)) < 15.0 for e in errors)


def score(
    found: dict[str, Any], floors: dict[str, F64], truth: str, wall_km: float | None, upto: float
) -> dict[str, Any]:
    km, floor = true_floor(floors, truth, wall_km)
    beds: dict[str, Counter[str]] = {"patch-breach": Counter(), "lower-of-two": Counter()}
    mistakes, barriers = [], []
    spread = max((u["tie"].get("spread_m", 0.0) for u in found["units"]), default=0.0)
    for place in found["places"]:
        if place["km_to"] > upto:
            continue
        here = (km > place["km_from"]) & (km < place["km_to"])
        for bed, count in beds.items():
            verdict = place[bed]["verdict"]
            count[str(verdict)] += 1
            errors = [floors[f"{bed}_{g}"][here] - floor[here] for g in (60, 30)]
            if wrong(verdict, errors, 15.0 + 3.0 * spread):
                mistakes.append({"place": place["id"], "bed": bed, "verdict": verdict})
        if "barrier" in place:
            barriers.append({"place": place["id"], **{k: place["barrier"][k] for k in
                             ("verdict", "reason")}})  # fmt: skip
    return {
        "truth": truth, "wall_km": wall_km, "upto_km": upto,
        "strips": [{k: u["tie"].get(k) for k in ("tied", "shift_m", "why")} | {"day": u["day"]}
                   for u in found["units"]],
        "verdicts": {bed: dict(count) for bed, count in beds.items()},
        "wrong": mistakes, "barriers": barriers,
    }  # fmt: skip


def main() -> None:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--truth", choices=("patch-breach", "lower-of-two"), required=True)
    parser.add_argument("--wall-km", type=float, help="a real wall 45 m high stands here")
    parser.add_argument("--lean", action="store_true", help="the third strip leans by 24 m")
    parser.add_argument("--upto-km", type=float, default=45.0)
    args = parser.parse_args()
    repo = Path(".").resolve()
    windows = repo / "data/raw/bed_evidence/hma8m"
    if not repo.name.startswith("rehearsal"):
        raise SystemExit("made-up strips may not lie in the repository: use a copy, see the top")
    if any(MADE_UP not in p.name for p in windows.glob("*")):
        raise SystemExit("this copy holds windows that are not made up: nothing was written")
    import bed_evidence_answer as answer

    args.work.mkdir(parents=True, exist_ok=True)
    todo = answer.steps(repo, args.work, answer.crop(repo))
    for step in todo:
        if step[:2] == ["bed_evidence_report.py", "heights"]:
            write_windows(repo, args.work, args.truth, args.wall_km, args.lean, args.upto_km)
        print("now:", *step[:2], flush=True)
        subprocess.run([sys.executable, str(repo / "scripts" / step[0]), *step[1:]], check=True)
    found = json.loads((repo / "reports/bed_evidence/heights.json").read_text())
    floors = dict(np.load(args.work / "bed_evidence_floors.npz"))
    out = score(found, floors, args.truth, args.wall_km, args.upto_km) | {"leans": args.lean}
    (args.work / "rehearsal.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps({k: out[k] for k in ("verdicts", "wrong")}))


if __name__ == "__main__":
    main()
