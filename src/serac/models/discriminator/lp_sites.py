"""Which sites a long-period stream uses: one rule, applied to background and events alike.

The rule exists because a detection probability and a false-alarm rate belong together only if
they were measured on the same geometry. High Mountain Asia has few open long-period sites, the
nearest well over ten degrees from most of it, while Alaska has dozens within five. Taking the
nearest sites everywhere would measure detection on an array the target region does not have.
So every stream aims for the same eight distances (`TARGET_DISTANCES_DEG`), which are the
distances of the array High Mountain Asia actually offers, measured from the lattice centre.

**A site is `network.station`.** Two sensors in one vault, or two networks at one observatory,
are one look at the ground: candidates closer together than `MIN_SEPARATION_DEG` are never both
chosen. **Availability is asked, never assumed**: the caller tries the chosen site, and
`SitePicker.reject` puts the next candidate in its place. Selection sees coordinates and
availability only, never amplitude.
"""

from __future__ import annotations

import math
import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from typing import Final

from pydantic import BaseModel, ConfigDict, Field

KM_PER_DEGREE: Final = 111.19492664455873

TARGET_DISTANCES_DEG: Final = (11.0, 13.0, 15.0, 16.0, 16.5, 17.0, 18.5, 18.5)
MIN_RADIUS_DEG: Final = 5.0
MAX_RADIUS_DEG: Final = 20.0
MIN_SITES: Final = 4
AZIMUTH_BINS: Final = 6
AZIMUTH_REUSE_PENALTY_DEG: Final = 1.0
MIN_SEPARATION_DEG: Final = 0.5
MIN_AVAILABILITY: Final = 0.95
# Sea-floor sensors are noisy at 20-50 s and High Mountain Asia has none.
MIN_ELEVATION_M: Final = -50.0
# Short-period sensors and accelerometers whose data are also archived as 1 Hz "LH" channels.
# They do not record the 20-50 s band; matched against the archive's own sensor description.
NOT_LONG_PERIOD: Final = re.compile(
    r"HS-1|\bL-?22|\bL-?4|S-13|GS-?11|BH-1 Corehole|CMG-?6T|CMG40T-1|ES-T|0\.5g|geophone|episensor",
    re.IGNORECASE,
)


class Site(BaseModel):
    """One place in the ground with a vertical channel."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    network: str = Field(min_length=1)
    station: str = Field(min_length=1)
    latitude: float
    longitude: float
    centre: str = ""
    elevation_m: float = 0.0
    sensor: str = ""

    @property
    def key(self) -> str:
        return f"{self.network}.{self.station}"

    @property
    def records_long_period(self) -> bool:
        """On land, and not a sensor known to be blind at 20-50 s."""
        return self.elevation_m >= MIN_ELEVATION_M and not NOT_LONG_PERIOD.search(self.sensor)


def degrees_between(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance in degrees of arc on a sphere."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return math.degrees(2 * math.asin(min(1.0, math.sqrt(a))))


def bearing_deg(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2, dl = math.radians(lat1), math.radians(lat2), math.radians(lon2 - lon1)
    y = math.sin(dl) * math.cos(p2)
    x = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    return math.degrees(math.atan2(y, x)) % 360.0


def unique_sites(rows: Iterable[Site]) -> list[Site]:
    """One entry per `network.station`, in key order."""
    seen: dict[str, Site] = {}
    for row in rows:
        seen.setdefault(row.key, row)
    return [seen[k] for k in sorted(seen)]


@dataclass
class SitePicker:
    """Fills eight distance targets around a centre, skipping sites the caller rejects."""

    latitude: float
    longitude: float
    candidates: Sequence[Site]
    targets_deg: Sequence[float] = TARGET_DISTANCES_DEG
    chosen: list[Site | None] = field(default_factory=list)
    rejected: set[str] = field(default_factory=set)

    def __post_init__(self) -> None:
        self.candidates = [
            s
            for s in unique_sites(s for s in self.candidates if s.records_long_period)
            if MIN_RADIUS_DEG <= self.distance(s) <= MAX_RADIUS_DEG
        ]
        self.chosen = [None] * len(self.targets_deg)

    def distance(self, site: Site) -> float:
        return degrees_between(self.latitude, self.longitude, site.latitude, site.longitude)

    def _bin(self, site: Site) -> int:
        bearing = bearing_deg(self.latitude, self.longitude, site.latitude, site.longitude)
        return int(bearing // (360.0 / AZIMUTH_BINS)) % AZIMUTH_BINS

    def next_slot(self) -> tuple[int, Site] | None:
        """The next empty target and the best remaining site for it, or None when done."""
        kept = [s for s in self.chosen if s is not None]
        used = [self._bin(s) for s in kept]
        for slot, target in enumerate(self.targets_deg):
            if self.chosen[slot] is not None:
                continue
            open_sites = [
                s
                for s in self.candidates
                if s.key not in self.rejected
                and all(s.key != k.key for k in kept)
                and all(
                    degrees_between(s.latitude, s.longitude, k.latitude, k.longitude)
                    >= MIN_SEPARATION_DEG
                    for k in kept
                )
            ]
            if not open_sites:
                return None
            best = min(
                open_sites,
                key=lambda s: (
                    round(
                        abs(self.distance(s) - target)
                        + AZIMUTH_REUSE_PENALTY_DEG * used.count(self._bin(s)),
                        6,
                    ),
                    s.key,
                ),
            )
            return slot, best
        return None

    def accept(self, slot: int, site: Site) -> None:
        self.chosen[slot] = site

    def reject(self, site: Site) -> None:
        self.rejected.add(site.key)

    @property
    def sites(self) -> list[Site]:
        return [s for s in self.chosen if s is not None]
