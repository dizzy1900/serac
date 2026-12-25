"""Delay corrections learned from earthquakes, simplest first, and how to apply one.

A correction is a delay in seconds to add to a PREM synthetic at one station: the same at every
period (a time shift) or a function of period (a phase shift). Every estimator is a median, a
within-event Theil-Sen slope or a median polish. There is nothing to tune.

An origin-time error adds one unknown constant to every delay of an event, so nothing here reads
an absolute delay: slopes are taken inside an event and station terms after a median polish.
"""

from __future__ import annotations

import gzip
import math
from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

WAVES = ("rayleigh", "love")
FITTED = (
    "uniform_slowness",
    "sector_slowness",
    "station_delay",
    "regional_phase_velocity",
    "sector_phase_velocity",
)


@dataclass(frozen=True)
class Delay:
    """One usable broadband delay, with the usable narrow-band ones of the same trace."""

    event_id: str
    region: str
    station: str
    sector: str  # "near", "northwest", "southeast" or "other"
    wave: str
    distance_deg: float
    azimuth_deg: float
    delay_s: float
    primary: bool = True
    narrow: Mapping[float, float] = field(default_factory=dict)


def sector_of(distance_from_langtang_deg: float, azimuth_from_langtang_deg: float) -> str:
    """The registered station sectors; "other" is a station in neither far sector."""
    if distance_from_langtang_deg < 5.0:
        return "near"
    if 300.0 <= azimuth_from_langtang_deg <= 343.5:
        return "northwest"
    if 113.5 <= azimuth_from_langtang_deg <= 127.5:
        return "southeast"
    return "other"


# --- estimators ---------------------------------------------------------------------------


def median_polish(
    table: Mapping[tuple[str, str], float], sweeps: int = 10
) -> tuple[dict[str, float], dict[str, float], dict[tuple[str, str], float]]:
    """(event effects, station effects, residuals) of an incomplete two-way table.

    The station effects have median zero: the level common to all stations goes to the events,
    because it cannot be told from an error in their origin times.
    """
    residual = dict(table)
    rows = {event: 0.0 for event, _ in table}
    columns = {station: 0.0 for _, station in table}
    for _ in range(sweeps):
        for axis, effects in ((0, rows), (1, columns)):
            for name in effects:
                keys = [k for k in residual if k[axis] == name]
                step = float(np.median([residual[k] for k in keys]))
                effects[name] += step
                for k in keys:
                    residual[k] -= step
    level = float(np.median(list(columns.values()))) if columns else 0.0
    return (
        {event: value + level for event, value in rows.items()},
        {station: value - level for station, value in columns.items()},
        residual,
    )


def relative_delays(
    delays: Iterable[Delay], *, min_stations: int = 3, joint: bool = False
) -> dict[tuple[str, str, str], float]:
    """(event, station, wave) -> delay minus the event effect.

    Only events with `min_stations` stations for the wave type count: with one or two, the polish
    returns zero or half a difference by construction. `joint` removes one event effect for both
    wave types, so that the Love-Rayleigh difference survives.
    """
    out: dict[tuple[str, str, str], float] = {}
    rows = list(delays)
    groups = [("both", WAVES)] if joint else [(w, (w,)) for w in WAVES]
    for _, waves in groups:
        by_event: dict[str, set[str]] = defaultdict(set)
        for d in rows:
            if d.wave in waves:
                by_event[d.event_id].add(d.station)
        table = {
            (d.event_id, f"{d.station}|{d.wave}"): d.delay_s
            for d in rows
            if d.wave in waves and len(by_event[d.event_id]) >= min_stations
        }
        if not table:
            continue
        events, _, _ = median_polish(table)
        for (event, key), value in table.items():
            station, wave = key.split("|")
            out[(event, station, wave)] = value - events[event]
    return out


def theil_sen(x: Sequence[float], y: Sequence[float]) -> float | None:
    """Median of pairwise slopes, or None without two different x."""
    slopes = [
        (y[j] - y[i]) / (x[j] - x[i])
        for i in range(len(x))
        for j in range(i + 1, len(x))
        if abs(x[j] - x[i]) > 1e-6
    ]
    return float(np.median(slopes)) if slopes else None


def _slope(rows: Sequence[Delay], period: float | None) -> float | None:
    """Median over events of the within-event slope, seconds per degree."""
    by_event: dict[str, list[tuple[float, float]]] = defaultdict(list)
    for d in rows:
        value = d.delay_s if period is None else d.narrow.get(period)
        if value is not None:
            by_event[d.event_id].append((d.distance_deg, value))
    slopes = [theil_sen(*zip(*pairs, strict=True)) for pairs in by_event.values()]
    kept = [s for s in slopes if s is not None]
    return float(np.median(kept)) if kept else None


# --- methods ------------------------------------------------------------------------------


@dataclass(frozen=True)
class Correction:
    """`curve(station, sector, wave, distance)` -> (periods, delays); one period is a shift."""

    method: str
    curve: Callable[[str, str, str, float], tuple[np.ndarray, np.ndarray]]
    parameters: dict[str, float | None]

    def at(
        self, station: str, sector: str, wave: str, distance_deg: float
    ) -> tuple[np.ndarray, np.ndarray]:
        return self.curve(station, sector, wave, distance_deg)

    def broadband(self, station: str, sector: str, wave: str, distance_deg: float) -> float:
        """The delay a 20-150 s measurement should see: the curve at 30-50 s for a phase shift."""
        periods, delays = self.at(station, sector, wave, distance_deg)
        if periods.size == 1:
            return float(delays[0])
        return float(np.mean(np.interp((30.0, 35.0, 40.0, 45.0, 50.0), periods, delays)))


_ANY = np.array([1.0])


def _slopes(
    rows: Sequence[Delay], sectors: bool, period: float | None = None
) -> dict[tuple[str, str], float | None]:
    out: dict[tuple[str, str], float | None] = {}
    for wave in WAVES:
        mine = [d for d in rows if d.wave == wave]
        out[(wave, "all")] = _slope(mine, period)
        if sectors:
            for sector in ("near", "northwest", "southeast"):
                out[(wave, sector)] = _slope([d for d in mine if d.sector == sector], period)
    return out


def _pick(slopes: Mapping[tuple[str, str], float | None], wave: str, sector: str) -> float:
    """The sector slope, else the uniform one, else no correction."""
    for key in ((wave, sector), (wave, "all")):
        value = slopes.get(key)
        if value is not None:
            return value
    return 0.0


def _named(
    slopes: Mapping[tuple[str, str], float | None], suffix: str = ""
) -> dict[str, float | None]:
    return {f"{w}/{s}{suffix}": v for (w, s), v in slopes.items()}


def fit(method: str, training: Sequence[Delay], periods: Sequence[float] = ()) -> Correction:
    """Fit one method. `+aux` uses the auxiliary stations in `training`; others ignore them."""
    aux = method.endswith("+aux")
    name = method.removesuffix("+aux")
    rows = [d for d in training if aux or d.primary]
    if name in ("uniform_slowness", "sector_slowness"):
        slopes = _slopes(rows, name == "sector_slowness")
        return Correction(
            method,
            lambda _st, sector, wave, dist: (_ANY, np.array([_pick(slopes, wave, sector) * dist])),
            _named(slopes),
        )
    if name == "station_delay":
        return _fit_station_delay(method, rows)
    if name in ("regional_phase_velocity", "sector_phase_velocity"):
        by_period = {p: _slopes(rows, name.startswith("sector"), p) for p in sorted(periods)}
        grid = np.array(sorted(by_period))

        def curve(_: str, sector: str, wave: str, dist: float) -> tuple[np.ndarray, np.ndarray]:
            known = [
                (p, _pick(s, wave, sector))
                for p, s in by_period.items()
                if s.get((wave, "all")) is not None or s.get((wave, sector)) is not None
            ]
            if not known:
                return _ANY, np.zeros(1)
            ps, vs = np.array(known).T
            return grid, np.interp(grid, ps, vs) * dist

        named: dict[str, float | None] = {}
        for p, s in by_period.items():
            named |= _named(s, f"@{p:g}s")
        return Correction(method, curve, named)
    raise ValueError(f"{method} is not a fitted method")


def _fit_station_delay(method: str, rows: Sequence[Delay]) -> Correction:
    slopes = _slopes(rows, True)
    effects: dict[tuple[str, str], float] = {}
    offset = dict.fromkeys(WAVES, 0.0)
    for wave in WAVES:
        mine = [d for d in rows if d.wave == wave]
        table = {(d.event_id, d.station): d.delay_s for d in mine}
        if not table:
            continue
        _, stations, _ = median_polish(table)
        count: dict[str, int] = defaultdict(int)
        for _, station in table:
            count[station] += 1
        kept = {s: v for s, v in stations.items() if count[s] >= 3}
        effects |= {(s, wave): v for s, v in kept.items()}
        typical = {
            s: _pick(slopes, wave, next(d.sector for d in mine if d.station == s))
            * float(np.median([d.distance_deg for d in mine if d.station == s]))
            for s in kept
        }
        if kept:
            offset[wave] = float(np.median([kept[s] - typical[s] for s in kept]))

    def curve(station: str, sector: str, wave: str, dist: float) -> tuple[np.ndarray, np.ndarray]:
        value = effects.get((station, wave))
        if value is None:
            value = _pick(slopes, wave, sector) * dist + offset[wave]
        return _ANY, np.array([value])

    return Correction(method, curve, {f"{s}/{w}": v for (s, w), v in effects.items()})


def apply_delay(data: np.ndarray, dt: float, periods: np.ndarray, delays: np.ndarray) -> np.ndarray:
    """`data` delayed by `delays(period)`, linear in period and held constant beyond the ends."""
    n = data.shape[-1]
    n_fft = 2 ** math.ceil(math.log2(n + 512))
    f = np.fft.rfftfreq(n_fft, dt)
    period = 1.0 / np.maximum(f, 1e-6)
    tau = np.interp(period, periods, delays) if periods.size > 1 else np.full_like(f, delays[0])
    shifted = np.fft.irfft(np.fft.rfft(data, n_fft) * np.exp(-2j * np.pi * f * tau), n_fft)
    return np.asarray(shifted[..., :n], dtype=float)


def slowness_difference(
    first: np.ndarray, second: np.ndarray, km: np.ndarray, *, dt: float, period_s: float
) -> tuple[float, float, float]:
    """(s/km, intercept s, scatter s): how much later `first` arrives than `second` per km.

    Rows are traces of the same source at the distances `km`, starting at the origin. Comparing
    two models trace by trace takes out what a phase velocity fitted to one of them alone keeps:
    the source, overtones and near-source terms, which are nearly the same in both.
    """
    n = first.shape[-1]
    t = np.arange(n) * dt
    n_fft = 2 ** math.ceil(math.log2(n + 8 * period_s / dt))
    f = np.fft.rfftfreq(n_fft, dt)
    narrow = np.exp(-(((f - 1.0 / period_s) * period_s / 0.1) ** 2))
    phase = []
    for a, b, x in zip(first, second, km, strict=True):
        rise = np.clip((t - x / 4.9 + 60.0) / 60.0, 0.0, 1.0)
        fall = np.clip((x / 2.7 + 150.0 - t) / 60.0, 0.0, 1.0)
        window = np.sin(np.pi / 2.0 * rise * fall) ** 2
        cross = np.fft.rfft(a * window, n_fft) * np.conj(np.fft.rfft(b * window, n_fft))
        phase.append(np.angle(np.sum(cross * narrow)))
    late = -np.unwrap(phase) * period_s / (2.0 * np.pi)
    slope, intercept = np.polyfit(km, late, 1)
    return float(slope), float(intercept), float(np.std(late - slope * km - intercept))


# --- GDM52 --------------------------------------------------------------------------------


@dataclass(frozen=True)
class PhaseVelocityMaps:
    """GDM52 isotropic phase velocity on its 1-degree cells, km/s: `grid[wave][period]`.

    Row `i`, column `j` is the cell centred at latitude `i - 89.5`, longitude `j - 179.5`.
    """

    grid: Mapping[str, Mapping[float, np.ndarray]]

    def path_slowness(
        self, wave: str, period: float, source: tuple[float, float], station: tuple[float, float]
    ) -> float:
        """Mean of 1/c along the great circle, s/km."""
        c = self.grid[wave][period]
        lat, lon = great_circle(source, station, 200)
        i = np.clip(np.floor(lat + 90.0).astype(int), 0, 179)
        j = np.floor((lon + 180.0) % 360.0).astype(int) % 360
        return float(np.mean(1.0 / c[i, j]))


def great_circle(
    a: tuple[float, float], b: tuple[float, float], n: int
) -> tuple[np.ndarray, np.ndarray]:
    """Latitudes and longitudes of the midpoints of `n` equal pieces of the path."""

    def unit(p: tuple[float, float]) -> np.ndarray:
        la, lo = math.radians(p[0]), math.radians(p[1])
        return np.array([math.cos(la) * math.cos(lo), math.cos(la) * math.sin(lo), math.sin(la)])

    u, v = unit(a), unit(b)
    angle = math.acos(float(np.clip(u @ v, -1.0, 1.0)))
    t = (np.arange(n) + 0.5) / n
    w = (np.outer(np.sin((1 - t) * angle), u) + np.outer(np.sin(t * angle), v)) / math.sin(angle)
    return np.degrees(np.arcsin(w[:, 2])), np.degrees(np.arctan2(w[:, 1], w[:, 0]))


def read_gdm52(directory: Path, periods: Sequence[float]) -> PhaseVelocityMaps:
    grid: dict[str, dict[float, np.ndarray]] = {"rayleigh": {}, "love": {}}
    for wave, letter, suffix in (("rayleigh", "R", 1), ("love", "L", 0)):
        for period in periods:
            path = directory / f"{letter}{period:03.0f}_{suffix}_GDM52.pix.gz"
            reference = None
            cells = np.full((180, 360), np.nan)
            for line in gzip.decompress(path.read_bytes()).decode("ascii").splitlines():
                if line.startswith("#"):
                    if "PVEL0" in line:
                        reference = float(line.split(":")[1])
                    continue
                lat, lon, _, percent = (float(v) for v in line.split()[:4])
                cells[round(lat + 89.5), round(lon + 179.5)] = percent
            if reference is None or np.isnan(cells).any():
                raise ValueError(f"{path.name} is not a complete GDM52 phase-velocity map")
            grid[wave][float(period)] = reference * (1.0 + cells / 100.0)
    return PhaseVelocityMaps(grid)
