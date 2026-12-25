"""Cascade rules **v0**: damming index, a parametric breach hydrograph, secondary surge arrival.

Read this before using any number out of this module
----------------------------------------------------
The grid is 30 m. The Bhote Koshi gorge is **under 60 m wide in places**, so the channel that
these rules measure spans fewer than two cells there. Superelevation, run-up on valley walls and
the actual blocking geometry are all unresolved. What follows is a **dimensionless index and a
set of parametric relations**, not an engineering estimate of a landslide dam:

* the damming index compares modelled deposit depth against the height of the lower river bank,
  measured across the valley on the same 30 m DEM (`serac.models.runout.valley`), so both sides
  of the ratio carry the same resolution error;
* the lake is the actual bed upstream filled level to the dam crest;
* the breach hydrograph is a parametric triangular wave whose peak comes from Costa's (1985)
  regression for landslide dams, published with its prediction interval -- it is not routed, not
  a physical breach model, and has no sediment;
* the secondary-surge arrival is the breach peak translated downstream at a wave celerity, not
  a solved flood routing.

Every number this module emits carries its own assumption string, and `DAMMING_V0_LABEL` is
written next to every one of them. `probability` is reported as a `Range` spanning the index's
own uncertainty and is explicitly **not** a calibrated probability: there is no inventory of
landslide dams on this corridor to calibrate against, and one event is not a sample.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import numpy as np
from numpy.typing import NDArray

from serac.domain.common import Range
from serac.models.runout.params import RESOLUTION_LIMITATION
from serac.models.runout.valley import (
    BANK_HALF_WIDTH_M,
    VALLEY_HALF_WIDTH_M,
    LakeBasin,
    ValleyGeometry,
)

F64 = NDArray[np.float64]

DAMMING_V0_LABEL = "cascade rules v0"

DAMMING_INDEX_ASSUMPTION = (
    "Damming index v0 = deposit depth / channel depth. Channel depth is the height of the lower "
    f"river bank within {BANK_HALF_WIDTH_M:g} m of the river, measured across the valley on the "
    "30 m DEM. It is a dimensionless indicator, not a probability derived from data: no inventory "
    "of landslide dams exists for this corridor. The valley is V-shaped, so channel depth grows "
    "with the distance searched for a bank; that distance is a stated choice."
)
LAKE_ASSUMPTION = (
    "The dam stands as high as the deposit is deep, as if that depth crossed the whole valley. "
    "Lake volume is the bed upstream of the dam filled level to the crest, on the 30 m DEM and "
    "within the modelled corridor. It ignores any deposit already lying upstream, which would "
    "take up storage, and it assumes the lake fills to the crest before the dam fails."
)
BREACH_ASSUMPTION = (
    "Breach hydrograph v0 is a parametric triangular wave: peak discharge from Costa (1985, "
    "doi:10.3133/ofr85560) equation 22 for landslide dams, Qmax = 181 (H V)^0.43 with Qmax in "
    "m3/s, dam height H in m and lake volume V in 10^6 m3, published as a 90 % prediction "
    "interval about a factor of ten either side. Costa offers that equation for reconstructing "
    "past peaks; where lives are at risk he recommends the envelope curves of historic failures, "
    "and the top of this interval can lie above his envelope for constructed dams. Rise time "
    "is one third of the total; no routing, no sediment, no progressive erosion. It is a shape, "
    "not a breach model."
)
SURGE_CELERITY_FACTOR = 1.5
"""The surge travels at this times `sqrt(g H)`, with H the dam height. Stated, not fitted."""

SURGE_ASSUMPTION = (
    "Secondary-surge arrival v0 translates the breach peak downstream at a constant wave "
    f"celerity derived from the dam height, {SURGE_CELERITY_FACTOR:g} sqrt(g H). It is not a "
    "solved flood routing and ignores attenuation, tributary inflow and channel storage."
)

BREACH_SOURCE_REF = "costa-1985-usgs-ofr-85-560"
"""Costa, J. E. (1985), Floods from dam failures, USGS Open-File Report 85-560,
doi:10.3133/ofr85560. DOI resolved on Crossref and the report read on 2026-12-24
(sha256 98a708a8984df3e16069f67333bbadf8ac2f3cd39d507b8a52a712d1346c0974)."""

COSTA_LANDSLIDE_K = 181.0
COSTA_LANDSLIDE_A = 0.43
"""Equation 22 and table 7: `Qmax = 181 (HV)^0.43`, r2 0.76, standard error 129 percent.
`Qmax` in m3/s, `H` in m, `V` in **10^6 m3**. Fitted to landslide dams only."""

COSTA_ENVELOPE_K = 1150.0
COSTA_ENVELOPE_A = 0.44
"""Equation 9: the upper envelope of 29 *constructed* dam failures, same units. Costa finds that
landslide dams peak lower than constructed dams of the same height and volume."""

COSTA_LANDSLIDE_CASES: tuple[tuple[str, float, float, float], ...] = (
    ("Gohna, Bireh-ganga River, India, 1894", 274.0, 467.0, 56650.0),
    ("Cerro Condor-Sencca, Mantaro River, Peru, 1945", 92.0, 301.0, 35400.0),
    ("Zepozhu, Dong River, China, 1966", 51.0, 2.7, 560.0),
    ("Yashinkul', Isfayramsay River, USSR, 1966", 90.0, 6.6, 5000.0),
    ("Embankment, Granite Creek tributary, Alaska, 1971", 26.0, 25.2, 1660.0),
    ("Mayunmarca, Mantaro River, Peru, 1974", 170.0, 670.0, 10000.0),
    ("Elk Rock Lake, Washington, 1980", 9.1, 0.3, 453.0),
    ("East Fork Hood River, Oregon, 1980", 10.7, 0.105, 850.0),
    ("Whitehall, South Fork American River, California, 1983", 13.7, 0.4, 64.0),
)
"""Table 6: `(dam, H in m, V in 10^6 m3, peak in m3/s)`. The tenth dam, Tanggudang, has no
published volume and cannot enter a regression on `H V`. Refitting these nine gives 180 and 0.427
with r2 0.757, which is equation 22, so they are the data behind it."""

STUDENT_T_90_DF7 = 1.8946
"""Two-sided 90 % Student t quantile for the nine cases' seven degrees of freedom."""

MIN_CHANNEL_DEPTH_M = 5.0
"""Below this the 30 m DEM is not resolving a channel at all and the index is not reported."""

LOWER_BOUND_LAKE_NOTE = (
    "The lake reaches the edge of the modelled corridor, so its volume is a lower bound and so "
    "is every value here: the high end is not an upper bound."
)


@dataclass(frozen=True)
class Constriction:
    """A candidate damming site on the corridor profile."""

    chainage_m: float
    channel_depth_m: float
    """Height of the lower bank above the river, within `BANK_HALF_WIDTH_M` of it."""
    valley_depth_m: float
    """The same, within `VALLEY_HALF_WIDTH_M`: no dam can hold water above this."""
    basin: LakeBasin
    """The terrain a dam here would flood."""

    def __post_init__(self) -> None:
        # the index divides by this depth, so an unresolved channel can never become a site
        if not (
            math.isfinite(self.channel_depth_m) and self.channel_depth_m >= MIN_CHANNEL_DEPTH_M
        ):
            raise ValueError(
                f"channel depth {self.channel_depth_m} m is below the {MIN_CHANNEL_DEPTH_M:g} m "
                "the DEM can resolve"
            )

    @property
    def bed_elevation_m(self) -> float:
        return float(self.basin.elevation_m[self.basin.seed])


@dataclass(frozen=True)
class DammingIndicator:
    """The v0 damming assessment at one constriction."""

    chainage_m: float
    deposit_depth_m: float
    channel_depth_m: float
    index: float
    index_low: float
    index_high: float
    dam_height_m: float
    lake_volume_m3: float
    backwater_m: float
    lake_truncated: bool
    """The lake reaches the edge of the modelled corridor: its volume is a lower bound."""

    @property
    def assumptions(self) -> list[str]:
        return [DAMMING_INDEX_ASSUMPTION, LAKE_ASSUMPTION, RESOLUTION_LIMITATION]

    def as_dict(self) -> dict[str, Any]:
        return {
            "label": DAMMING_V0_LABEL,
            "chainage_m": round(self.chainage_m, 1),
            "deposit_depth_m": round(self.deposit_depth_m, 3),
            "channel_depth_m": round(self.channel_depth_m, 3),
            "damming_index": round(self.index, 4),
            "damming_index_low": round(self.index_low, 4),
            "damming_index_high": round(self.index_high, 4),
            "dam_height_m": round(self.dam_height_m, 3),
            "lake_volume_m3": round(self.lake_volume_m3, 1),
            "backwater_m": round(self.backwater_m, 1),
            "lake_truncated": self.lake_truncated,
            "assumptions": self.assumptions,
        }


def find_constrictions(
    chainage_m: F64,
    bed_min_m: F64,
    *,
    valley: ValleyGeometry | None = None,
    n_sites: int = 12,
    min_separation_m: float = 2000.0,
) -> list[Constriction]:
    """The most deeply confined chainage bins, as candidate damming sites.

    Channel depth is the height of the lower bank above the river, measured across the valley.
    Without `valley` there is nothing to measure it from and no site is returned: a bed profile
    only records how far the river itself descends. An empty list then means "geometry not
    supplied", not "no confined reach". Bins shallower than `MIN_CHANNEL_DEPTH_M`
    are dropped, because the DEM is not resolving a channel there.
    """
    if valley is None or np.isfinite(bed_min_m).sum() < 5:
        return []
    depth = valley.bank_relief_at(chainage_m)
    usable = np.isfinite(depth) & np.isfinite(bed_min_m) & (depth >= MIN_CHANNEL_DEPTH_M)
    chosen: list[Constriction] = []
    for i in sorted(np.flatnonzero(usable), key=lambda k: -depth[k]):
        if len(chosen) >= n_sites:
            break
        if any(abs(chainage_m[i] - c.chainage_m) < min_separation_m for c in chosen):
            continue
        site = constriction_at(valley, float(chainage_m[i]))
        if site is not None:
            chosen.append(site)
    return sorted(chosen, key=lambda c: c.chainage_m)


def constriction_at(valley: ValleyGeometry, chainage_m: float) -> Constriction | None:
    """The damming site at a given chainage, or None where the DEM does not resolve a channel."""
    at = np.asarray([chainage_m], dtype=np.float64)
    channel = float(valley.bank_relief_at(at)[0])
    depth = float(valley.bank_relief_at(at, VALLEY_HALF_WIDTH_M)[0])
    basin = valley.basin_at(chainage_m)
    if basin is None or not math.isfinite(depth):
        return None
    if not channel >= MIN_CHANNEL_DEPTH_M:  # also true of NaN
        return None
    return Constriction(
        chainage_m=chainage_m, channel_depth_m=channel, valley_depth_m=depth, basin=basin
    )


def damming_index(
    constriction: Constriction, deposit_depth_m: float, *, uncertainty: float = 0.5
) -> DammingIndicator:
    """Deposit depth against channel depth, with a stated +/- band.

    `uncertainty` is a **stated** fractional band on the index, not a fitted one: it exists so
    that a downstream `Range` cannot be built as a point value, and its width reflects that
    both the deposit and the channel depth come from the same 30 m surface.

    An unknown deposit is refused rather than passed on: it would come out as an empty lake and
    a breach peak of zero, which reads as "no hazard".
    """
    if not (math.isfinite(deposit_depth_m) and deposit_depth_m >= 0.0):
        raise ValueError(f"the deposit depth must be finite and >= 0, got {deposit_depth_m} m")
    ratio = deposit_depth_m / constriction.channel_depth_m
    # the valley side goes on rising past the near bank, so only its full depth caps the crest
    dam_height = min(deposit_depth_m, constriction.valley_depth_m)
    lake = constriction.basin.fill(constriction.bed_elevation_m + dam_height)
    return DammingIndicator(
        chainage_m=constriction.chainage_m,
        deposit_depth_m=deposit_depth_m,
        channel_depth_m=constriction.channel_depth_m,
        index=ratio,
        index_low=ratio * (1.0 - uncertainty),
        index_high=ratio * (1.0 + uncertainty),
        dam_height_m=dam_height,
        lake_volume_m3=lake.volume_m3,
        backwater_m=lake.backwater_m,
        lake_truncated=lake.truncated,
    )


def index_to_probability(index: float) -> float:
    """Map the damming index onto [0, 1] with a stated logistic. **Not calibrated.**

    The midpoint sits at index 1 (deposit as deep as the channel) and the scale is 0.4. Both
    are chosen so the mapping is monotone and saturating; neither is fitted to anything, and
    the resulting number must never be described as a probability of damming derived from data.
    """
    return float(1.0 / (1.0 + math.exp(-(index - 1.0) / 0.4)))


def breach_peak_envelope_m3s(dam_height_m: float, lake_volume_m3: float) -> float:
    """Costa's (1985) equation 9: the upper envelope of constructed-dam failures, in m3/s."""
    return COSTA_ENVELOPE_K * math.pow(dam_height_m * lake_volume_m3 / 1.0e6, COSTA_ENVELOPE_A)


def breach_peak_discharge(
    dam_height_m: float, lake_volume_m3: float, *, lake_is_lower_bound: bool = False
) -> Range:
    """Peak outflow of a failed landslide dam, as the regression's 90 % prediction interval.

    `best` is Costa's (1985) equation 22. The interval comes from the scatter of the nine dams
    it was fitted to, in log space with Student's t, and widens away from the middle of them. It
    is about a factor of ten either side. Its top can pass the constructed-dam envelope
    (`breach_peak_envelope_m3s`) and is deliberately not cut there, because nine dams do not
    support a tighter bound.

    Every end of the range rises with the volume. When the volume is only a lower bound, so are
    all three values, and the notes say that `high` is not an upper bound.
    """
    if dam_height_m <= 0.0 or lake_volume_m3 <= 0.0:
        return Range(
            low=0.0,
            high=0.0,
            best=0.0,
            unit="m3/s",
            source_refs=[BREACH_SOURCE_REF],
            notes="No water is impounded, so there is nothing to release.",
        )
    factors = np.log([h * v for _, h, v, _ in COSTA_LANDSLIDE_CASES])
    peaks = np.log([q for *_, q in COSTA_LANDSLIDE_CASES])
    residuals = peaks - (math.log(COSTA_LANDSLIDE_K) + COSTA_LANDSLIDE_A * factors)
    n = len(factors)
    variance = float((residuals**2).sum()) / (n - 2)
    x = math.log(dam_height_m * lake_volume_m3 / 1.0e6)
    centre = float(factors.mean())
    leverage = (x - centre) ** 2 / float(((factors - centre) ** 2).sum())
    half_width = STUDENT_T_90_DF7 * math.sqrt(variance * (1.0 + 1.0 / n + leverage))
    best = COSTA_LANDSLIDE_K * math.exp(COSTA_LANDSLIDE_A * x)
    notes = (
        "Costa (1985) eq. 22 for landslide dams with the 90 % prediction interval of its nine "
        "cases (table 6)."
    )
    if not factors.min() <= x <= factors.max():
        notes += " Extrapolated: height x volume lies outside the fitted dams."
    if lake_is_lower_bound:
        notes += f" {LOWER_BOUND_LAKE_NOTE}"
    return Range(
        low=best * math.exp(-half_width),
        high=best * math.exp(half_width),
        best=best,
        unit="m3/s",
        source_refs=[BREACH_SOURCE_REF],
        notes=notes,
    )


@dataclass(frozen=True)
class BreachHydrograph:
    """A parametric triangular breach wave. v0: a shape, not a breach model.

    The times and `discharge_at` follow the regression's central peak. `total_time_range_s` is
    what the peak's own interval implies: a higher peak empties the same lake sooner.
    """

    peak_discharge_m3s: Range
    rise_time_s: float
    total_time_s: float
    total_time_range_s: tuple[float, float]
    lake_volume_m3: float
    dam_height_m: float
    lake_is_lower_bound: bool
    """The lake was cut off at the corridor edge: volume, peak and times are all lower bounds."""

    @property
    def central_peak_m3s(self) -> float:
        best = self.peak_discharge_m3s.best
        if best is None:
            raise ValueError("the breach peak carries no central value")
        return best

    def discharge_at(self, t_s: float) -> float:
        if t_s <= 0.0 or t_s >= self.total_time_s:
            return 0.0
        if t_s <= self.rise_time_s:
            return self.central_peak_m3s * t_s / self.rise_time_s
        fall = self.total_time_s - self.rise_time_s
        return self.central_peak_m3s * (self.total_time_s - t_s) / fall

    @property
    def assumptions(self) -> list[str]:
        return [BREACH_ASSUMPTION, LAKE_ASSUMPTION, RESOLUTION_LIMITATION]

    def as_dict(self) -> dict[str, Any]:
        return {
            "label": DAMMING_V0_LABEL,
            "peak_discharge_m3s": _range_dict(self.peak_discharge_m3s),
            "constructed_dam_envelope_m3s": round(
                breach_peak_envelope_m3s(self.dam_height_m, self.lake_volume_m3), 1
            ),
            "rise_time_s": round(self.rise_time_s, 1),
            "total_time_s": round(self.total_time_s, 1),
            "total_time_range_s": [round(t, 1) for t in self.total_time_range_s],
            "lake_volume_m3": round(self.lake_volume_m3, 1),
            "lake_is_lower_bound": self.lake_is_lower_bound,
            "dam_height_m": round(self.dam_height_m, 2),
            "assumptions": self.assumptions,
        }


def _range_dict(value: Range) -> dict[str, Any]:
    return {
        "low": round(value.low, 1),
        "best": None if value.best is None else round(value.best, 1),
        "high": round(value.high, 1),
        "unit": value.unit,
        "source_refs": value.source_refs,
        "notes": value.notes,
    }


def breach_hydrograph(indicator: DammingIndicator) -> BreachHydrograph:
    """Triangular wave: its area is the impounded volume, its peak `breach_peak_discharge`."""
    volume = indicator.lake_volume_m3
    peak = breach_peak_discharge(
        indicator.dam_height_m, volume, lake_is_lower_bound=indicator.lake_truncated
    )
    if peak.best is None or peak.low <= 0.0:
        times = (0.0, 0.0, 0.0)
    else:
        # the triangle's area must be the lake volume: 0.5 * Qp * T = V
        times = (2.0 * volume / peak.high, 2.0 * volume / peak.best, 2.0 * volume / peak.low)
    return BreachHydrograph(
        peak_discharge_m3s=peak,
        rise_time_s=times[1] / 3.0,
        total_time_s=times[1],
        total_time_range_s=(times[0], times[2]),
        lake_volume_m3=volume,
        dam_height_m=indicator.dam_height_m,
        lake_is_lower_bound=indicator.lake_truncated,
    )


@dataclass(frozen=True)
class SecondarySurge:
    """When a breach wave would reach a downstream chainage, and how big it would be."""

    from_chainage_m: float
    to_chainage_m: float
    travel_time_s: float
    celerity_m_s: float
    peak_discharge_m3s: Range

    @property
    def assumptions(self) -> list[str]:
        return [SURGE_ASSUMPTION, BREACH_ASSUMPTION, RESOLUTION_LIMITATION]

    def as_dict(self) -> dict[str, Any]:
        return {
            "label": DAMMING_V0_LABEL,
            "from_chainage_m": round(self.from_chainage_m, 1),
            "to_chainage_m": round(self.to_chainage_m, 1),
            "travel_time_s": round(self.travel_time_s, 1),
            "celerity_m_s": round(self.celerity_m_s, 3),
            "peak_discharge_m3s": _range_dict(self.peak_discharge_m3s),
            "assumptions": self.assumptions,
        }


def secondary_surge(
    indicator: DammingIndicator,
    hydrograph: BreachHydrograph,
    to_chainage_m: float,
    *,
    gravity: float = 9.80665,
) -> SecondarySurge | None:
    """Translate the breach peak downstream at `1.5 sqrt(g H)`, with H the dam height.

    Returns None when the target is upstream of the dam. No attenuation: a real routing would
    reduce the peak over 50 km, so this over-states the surge downstream and that is stated
    rather than fudged with an unjustified decay constant.
    """
    distance = to_chainage_m - indicator.chainage_m
    if distance <= 0.0:
        return None
    depth = max(indicator.dam_height_m, 1.0)
    celerity = SURGE_CELERITY_FACTOR * math.sqrt(gravity * depth)
    return SecondarySurge(
        from_chainage_m=indicator.chainage_m,
        to_chainage_m=to_chainage_m,
        travel_time_s=distance / celerity,
        celerity_m_s=celerity,
        peak_discharge_m3s=hydrograph.peak_discharge_m3s,
    )


def assess(
    chainage_m: F64,
    bed_min_m: F64,
    deposit_depth_m: F64,
    *,
    valley: ValleyGeometry,
    n_sites: int = 12,
) -> list[dict[str, Any]]:
    """Full v0 cascade assessment along one member's corridor profile."""
    out: list[dict[str, Any]] = []
    for constriction in find_constrictions(chainage_m, bed_min_m, valley=valley, n_sites=n_sites):
        idx = int(np.argmin(np.abs(chainage_m - constriction.chainage_m)))
        deposit = float(deposit_depth_m[idx])
        if deposit == 0.0:
            continue
        indicator = damming_index(constriction, deposit)
        hydrograph = breach_hydrograph(indicator)
        out.append(
            {
                **indicator.as_dict(),
                "probability_uncalibrated": round(index_to_probability(indicator.index), 4),
                "probability_low": round(index_to_probability(indicator.index_low), 4),
                "probability_high": round(index_to_probability(indicator.index_high), 4),
                "breach": hydrograph.as_dict(),
            }
        )
    return out
