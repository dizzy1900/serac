"""Turn two blind tracings of each benchmark landslide into one frozen outline.

Applies `data/benchmark/observations/FREEZE_RULE.md`, which was committed before this script was
run. It reads the tracings and nothing else: no published value, no model output and no image.
"""

# ruff: noqa: T201  (a script; progress goes to stdout)

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from pyproj import Transformer
from rasterio.features import rasterize, shapes
from rasterio.transform import from_origin
from scipy.ndimage import distance_transform_edt
from shapely.geometry import box, mapping, shape
from shapely.geometry.base import BaseGeometry
from shapely.ops import transform, unary_union

ROOT = Path(__file__).resolve().parents[1]
OBS = ROOT / "data" / "benchmark" / "observations"
IOU_MIN = 0.7
GRID_M = 5.0
SIMPLIFY_M = 2.5
FAR = 1e8
FLAT_CREEK_CUT_A = 6838400.0


@dataclass(frozen=True)
class Item:
    """One traced object. `keep` trims tracer A's lines; `shared` is the extent both covered."""

    name: str
    event_id: str
    epsg: int
    a: str | None
    b: str
    a_suffix: str = ""
    keep: tuple[float, float, float, float] | None = None
    shared: tuple[float, float, float, float] | None = None


FAN = (-FAR, FLAT_CREEK_CUT_A, FAR, FAR)
FAN_SHARED = (-FAR, 6838665.0, FAR, FAR)
ITEMS = (
    Item(
        "bondo-2017-rock-avalanche",
        "piz-cengalo-bondo-2017",
        32632,
        "piz-cengalo-bondo-2017-rock-avalanche",
        "bondo_2017_rock_avalanche_deposit",
        shared=(545250.0, 5128000.0, FAR, FAR),
    ),
    Item(
        "bondo-2017-debris-flow",
        "piz-cengalo-bondo-2017",
        32632,
        "piz-cengalo-bondo-2017-debris-flow-to-30aug",
        "bondo_2017_debris_flow_deposit",
    ),
    Item(
        "kolka-2002-path-and-deposit",
        "kolka-karmadon-2002",
        32638,
        "kolka-karmadon-2002",
        "kolka_2002_avalanche_path_and_deposit",
        shared=(-FAR, 4732995.0, FAR, FAR),
    ),
    Item(
        "kolka-2002-karmadon-ice-dam",
        "kolka-karmadon-2002",
        32638,
        None,
        "kolka_2002_karmadon_ice_dam_deposit",
    ),
    Item(
        "aru-1-2016-on-land",
        "aru-co-2016-07",
        32644,
        "aru-1-2016",
        "aru1_2016_deposit",
        a_suffix="_on_land",
        shared=(617000.0, -FAR, FAR, FAR),
    ),
    Item(
        "aru-2-2016",
        "aru-co-2016-09",
        32644,
        "aru-2-2016",
        "aru2_2016_deposit",
        shared=(618900.0, -FAR, FAR, FAR),
    ),
    Item(
        "flat-creek-2013-fan",
        "flat-creek-2013",
        32607,
        "flat-creek-2013",
        "flat_creek_2013_fan_debris",
        keep=FAN,
        shared=FAN_SHARED,
    ),
    Item(
        "flat-creek-2015-fan",
        "flat-creek-2015",
        32607,
        "flat-creek-2015",
        "flat_creek_2015_fan_debris",
        keep=FAN,
        shared=FAN_SHARED,
    ),
)


def areas_only(geom: BaseGeometry) -> BaseGeometry:
    """Drop the points and lines that an intersection can leave behind."""
    parts = [g for g in getattr(geom, "geoms", [geom]) if g.geom_type.endswith("Polygon")]
    return unary_union(parts)


def load(path: Path, epsg: int, key: str, value: str) -> BaseGeometry:
    to_utm = Transformer.from_crs(4326, epsg, always_xy=True).transform
    for feature in json.loads(path.read_text())["features"]:
        if feature["properties"].get(key) == value:
            return transform(to_utm, shape(feature["geometry"])).buffer(0)
    raise KeyError(f"{path.name}: no {key}={value}")


def signed_distance(geom: BaseGeometry, origin: Any, size: tuple[int, int]) -> Any:
    """Metres to the outline, negative inside, at the centres of the grid cells."""
    inside = rasterize([(geom, 1)], out_shape=size, transform=origin, dtype="uint8").astype(bool)
    outward = distance_transform_edt(~inside) - 0.5 * ~inside
    inward = distance_transform_edt(inside) - 0.5 * inside
    return (outward - inward) * GRID_M


def midway(a: BaseGeometry, b: BaseGeometry) -> BaseGeometry:
    """The line halfway between two outlines: where their mean signed distance is zero."""
    west, south, east, north = unary_union([a, b]).buffer(100).bounds
    west, north = np.floor(west / GRID_M) * GRID_M, np.ceil(north / GRID_M) * GRID_M
    size = (int(np.ceil((north - south) / GRID_M)), int(np.ceil((east - west) / GRID_M)))
    origin = from_origin(west, north, GRID_M, GRID_M)
    mean = (signed_distance(a, origin, size) + signed_distance(b, origin, size)) / 2
    keep = (mean <= 0).astype("uint8")
    cells = [shape(g) for g, v in shapes(keep, mask=keep == 1, transform=origin) if v == 1]
    return areas_only(unary_union(cells).simplify(SIMPLIFY_M))


def iou(a: BaseGeometry, b: BaseGeometry) -> float:
    return float(a.intersection(b).area / a.union(b).area)


def km2(geom: BaseGeometry) -> float:
    return round(geom.area / 1e6, 4)


def line_gap(a: BaseGeometry, b: BaseGeometry) -> dict[str, float]:
    """Distance from points every 10 m along each outline to the other outline, pooled."""
    gaps: list[float] = []
    for one, other in ((a.boundary, b.boundary), (b.boundary, a.boundary)):
        steps = np.arange(0, one.length, 10.0)
        gaps += [one.interpolate(s).distance(other) for s in steps]
    return {
        "median_m": round(float(np.median(gaps)), 1),
        "p90_m": round(float(np.percentile(gaps, 90)), 1),
        "max_m": round(float(np.max(gaps)), 1),
    }


def largest_pieces(geom: BaseGeometry, count: int = 5) -> list[dict[str, Any]]:
    parts = sorted(getattr(geom, "geoms", [geom]), key=lambda g: -g.area)[:count]
    return [
        {
            "area_km2": km2(p),
            "centre_utm_m": [round(p.representative_point().x), round(p.representative_point().y)],
            "bounds_utm_m": [round(v) for v in p.bounds],
        }
        for p in parts
        if p.area >= 1000
    ]


def compare(item: Item) -> tuple[dict[str, Any], dict[str, BaseGeometry]]:
    """Status, figures and frozen lines (UTM) of one object."""
    b_path = OBS / "tracings" / "tracer-b" / f"{item.b}.geojson"
    b = {k: load(b_path, item.epsg, "role", k) for k in ("inner", "best", "outer")}
    record: dict[str, Any] = {
        "object": item.name,
        "event_id": item.event_id,
        "epsg": item.epsg,
        "tracer_b": {"file": f"tracings/tracer-b/{item.b}.geojson"}
        | {f"{k}_km2": km2(g) for k, g in b.items()},
    }
    if item.a is None:
        record["status"] = "single_tracing"
        return record, {f"tracer_b_{k}": g for k, g in b.items()}

    a_path = OBS / "tracings" / "tracer-a" / f"{item.a}.geojson"
    a = {k: load(a_path, item.epsg, "line", k + item.a_suffix) for k in ("inner", "best", "outer")}
    if item.keep:
        a = {k: areas_only(g.intersection(box(*item.keep))) for k, g in a.items()}
    overlap = iou(a["best"], b["best"])
    both, either = a["best"].intersection(b["best"]), a["best"].union(b["best"])
    record |= {
        "tracer_a": {"file": f"tracings/tracer-a/{item.a}.geojson"}
        | {f"{k}_km2": km2(g) for k, g in a.items()},
        "iou": round(overlap, 4),
        "area_a_minus_b_km2": round((a["best"].area - b["best"].area) / 1e6, 4),
        "line_gap": line_gap(a["best"], b["best"]),
        "only_a_km2": km2(a["best"].difference(b["best"])),
        "only_b_km2": km2(b["best"].difference(a["best"])),
        "largest_only_a": largest_pieces(a["best"].difference(b["best"])),
        "largest_only_b": largest_pieces(b["best"].difference(a["best"])),
    }
    if item.shared:
        window = box(*item.shared)
        record["iou_in_shared_extent"] = round(
            iou(a["best"].intersection(window), b["best"].intersection(window)), 4
        )
    if overlap < IOU_MIN:
        record["status"] = "unresolved"
        return record, {"tracer_a_best": a["best"], "tracer_b_best": b["best"]}

    lines = {
        "best": midway(a["best"], b["best"]),
        "band_inner": areas_only(both),
        "band_outer": areas_only(either),
        "tracers_inner": areas_only(a["inner"].intersection(b["inner"])),
        "tracers_outer": areas_only(a["outer"].union(b["outer"])),
    }
    record["status"] = "resolved"
    record["frozen"] = {f"{k}_km2": km2(g) for k, g in lines.items()}
    return record, lines


def rounded(coords: Any) -> Any:
    if isinstance(coords[0], (int, float)):
        return [round(c, 6) for c in coords]
    return [rounded(c) for c in coords]


def write(record: dict[str, Any], lines: dict[str, BaseGeometry]) -> None:
    """Keep the best outline in its own file, so no reader takes the band for deposit."""
    best = {k: g for k, g in lines.items() if k == "best"}
    rest = {k: g for k, g in lines.items() if k != "best"}
    for folder, chosen in (("outlines", best), ("lines", rest)):
        if chosen:
            write_geojson(OBS / folder / f"{record['object']}.geojson", record, chosen)


def write_geojson(path: Path, record: dict[str, Any], lines: dict[str, BaseGeometry]) -> None:
    to_wgs = Transformer.from_crs(record["epsg"], 4326, always_xy=True).transform
    features = []
    for name, geom in lines.items():
        geometry = mapping(transform(to_wgs, geom))
        features.append(
            {
                "type": "Feature",
                "properties": {"line": name, "area_km2": km2(geom)},
                "geometry": {
                    "type": geometry["type"],
                    "coordinates": rounded(geometry["coordinates"]),
                },
            }
        )
    out = {
        "type": "FeatureCollection",
        "name": record["object"],
        "properties": {
            k: record[k] for k in ("object", "event_id", "epsg", "status", "iou") if k in record
        }
        | {"rule": "data/benchmark/observations/FREEZE_RULE.md"},
        "features": features,
    }
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(out) + "\n")


def main() -> None:
    records = []
    for item in ITEMS:
        record, lines = compare(item)
        write(record, lines)
        records.append(record)
        print(
            record["object"], record["status"], record.get("iou"), record.get("frozen"), flush=True
        )
    body = {"iou_threshold": IOU_MIN, "grid_m": GRID_M, "objects": records}
    (OBS / "comparison.json").write_text(json.dumps(body, indent=1) + "\n")


if __name__ == "__main__":
    main()
