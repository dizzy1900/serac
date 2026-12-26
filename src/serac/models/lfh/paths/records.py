"""One earthquake record at one station, prepared exactly as M2 prepares a landslide record.

`usable_traces` and `prepare_channels` do the work, so a channel M2 would refuse is refused
here for the same reason. Only the window is longer (`DEVIATIONS.md`, reading 1), and the
horizontals are turned to radial and transverse with the back-azimuth at the station.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

import numpy as np

from serac.adapters.seismic.syngine import geocentric_distance_azimuth
from serac.models.lfh.config import LfhConfig
from serac.models.lfh.paths.measure import Axis
from serac.models.lfh.waveforms import prepare_channels

#: Full scale of a 24-bit digitiser, in counts.
FULL_SCALE_COUNTS = 2.0**23
AXIS = Axis(start_s=-300.0, dt=1.0, n=1801)


@dataclass
class PathRecord:
    """Displacement in metres on `AXIS`: Z up, R away from the source, T clockwise of R."""

    event_id: str
    station: str
    distance_deg: float
    azimuth_deg: float
    radial_deg: float
    channels: list[str]
    data: dict[str, np.ndarray]
    notes: list[str] = field(default_factory=list)


def path_config(sealed: LfhConfig) -> LfhConfig:
    """The sealed configuration with the protocol's window and nothing else changed."""
    return sealed.model_copy(update={"window_before_s": 300.0, "window_after_s": 1500.0})


def radial_at_station(
    source_lat: float, source_lon: float, station_lat: float, station_lon: float
) -> float:
    """Direction of travel at the receiver, clockwise from north: back-azimuth plus 180."""
    _, back = geocentric_distance_azimuth(station_lat, station_lon, source_lat, source_lon)
    return (back + 180.0) % 360.0


def clipped(counts: np.ndarray) -> bool:
    """A sample within 1 % of full scale, or five equal samples in a row at the extreme."""
    x = np.asarray(counts, dtype=float)
    if x.size == 0:
        return False
    if float(np.abs(x).max()) >= 0.99 * FULL_SCALE_COUNTS:
        return True
    for extreme in (x.max(), x.min()):
        run = 0
        for hit in x == extreme:
            run = run + 1 if hit else 0
            if run >= 5:
                return True
    return False


def one_sensor(stream: Any, sealed_channels: Sequence[str] = ()) -> tuple[Any, list[str]]:
    """The traces of one location code: the sealed run's if present, else the first complete one."""
    by_location: dict[str, set[str]] = {}
    for trace in stream:
        by_location.setdefault(str(trace.stats.location), set()).add(str(trace.stats.channel)[-1])
    wanted = {key.split(".")[2] for key in sealed_channels}
    in_sealed = sorted(loc for loc in by_location if loc in wanted and "Z" in by_location[loc])
    complete = sorted(loc for loc, c in by_location.items() if "Z" in c and len(c) >= 3)
    vertical = sorted(loc for loc, c in by_location.items() if "Z" in c)
    order = [*in_sealed, *complete, *vertical]
    if not order:
        return stream.select(location="none-with-a-vertical"), ["no vertical channel in the record"]
    chosen = order[0]
    out = stream.copy()
    out.traces = [t for t in out if str(t.stats.location) == chosen]
    others = sorted(set(by_location) - {chosen})
    notes = [f"location {chosen or '--'} used, not {', '.join(o or '--' for o in others)}"]
    return out, notes if others else []


def rotate_horizontals(
    first: np.ndarray, first_deg: float, second: np.ndarray, second_deg: float, radial_deg: float
) -> tuple[np.ndarray, np.ndarray]:
    """(R, T) from two sensors at any two bearings that are not parallel."""
    a, b, r = (math.radians(v) for v in (first_deg, second_deg, radial_deg))
    sensors = np.array([[math.cos(a), math.sin(a)], [math.cos(b), math.sin(b)]])
    north, east = np.linalg.solve(sensors, np.vstack([first, second]))
    return (
        math.cos(r) * north + math.sin(r) * east,
        -math.sin(r) * north + math.cos(r) * east,
    )


def prepare_record(
    stream: Any,
    inventory: Any,
    *,
    event_id: str,
    station: str,
    origin_utc: datetime,
    source_lat: float,
    source_lon: float,
    config: LfhConfig,
    sealed_channels: Sequence[str] = (),
) -> tuple[PathRecord | None, list[str]]:
    """The record, or None when no vertical survives, and why anything was left out.

    `config` comes from `path_config`.
    """
    chosen, notes = one_sensor(stream, sealed_channels)
    bad = {t.id for t in chosen if clipped(np.asarray(t.data))}
    notes += [f"{key}: clipped; dropped" for key in sorted(bad)]
    chosen.traces = [t for t in chosen if t.id not in bad]
    prepared, more = prepare_channels(
        chosen, inventory, origin_utc=origin_utc, source_lat=source_lat, source_lon=source_lon,
        config=config,
    )  # fmt: skip
    notes += more
    vertical = [c for c in prepared if c.component == "Z"]
    if not vertical:
        return None, notes
    z = vertical[0]
    radial = radial_at_station(source_lat, source_lon, z.latitude, z.longitude)
    data = {"Z": z.broadband}
    pair = [c for c in prepared if c.component != "Z"]
    if len(pair) == 2:
        data["R"], data["T"] = rotate_horizontals(
            pair[0].broadband, pair[0].horizontal_azimuth_deg,
            pair[1].broadband, pair[1].horizontal_azimuth_deg, radial,
        )  # fmt: skip
    else:
        notes.append(f"{len(pair)} usable horizontal(s): no R or T")
    keys = [c.key for c in prepared]
    record = PathRecord(event_id, station, z.distance_deg, z.azimuth_deg, radial, keys, data, notes)
    return record, notes
