"""Configuration for the force-history inversion, and the seal that stops it being tuned.

Every number the inversion depends on lives here, in one frozen pydantic model with a stable
hash. That is not tidiness: it is the anti-tuning mechanism. `validate-lfh` reproduces
published force histories under a config, `serac lfh seal` records that config's hash and the
git sha in `reports/m2/seal.json`, and the Langtang and Blatten runs are then required to
carry the same hash. If a knob is turned between the reproduction and the new-event run, the
gate says so.

The hash covers the config only. Fixture checksums and Green's-function checksums are checked
separately by the suite, so a changed input shows up as a different failure than a changed
knob.
"""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal, Self

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    SerializerFunctionWrapHandler,
    model_serializer,
    model_validator,
)

from serac.ports.greens import EarthModel

#: The default: LH? channels only, sealed in `reports/m2/seal.json`.
LFH_CONFIG_VERSION = "0.1.0"

#: Broadband input (ADR-0018). Opt-in, because it does worse than 0.1.0 on the published events.
#: 0.2.1 differs from 0.2.0 only in what `amplitude_outlier_factor` does (both directions, not
#: loud channels alone). The version is in the hash, so runs from before the change do not match.
BROADBAND_CONFIG_VERSION = "0.2.1"

#: 0.2.1's pre-registered successor (`reports/m2/PREREGISTRATION_v03.md`, ADR-0021). Opt-in: it
#: broke two of its own rules. Every version but the default is built by `config_for_version`.
CANDIDATE_CONFIG_VERSION = "0.3.0"

#: The next candidate (`reports/m2/PREREGISTRATION_v04.md`, ADR-0027): 0.3.0's noise model and
#: refusal tests, with undamaged kernels and the smoothing chosen again. Not sealed.
REPAIRED_CONFIG_VERSION = "0.4.0"

#: Every version that has to be asked for by name.
OPT_IN_CONFIG_VERSIONS = (
    BROADBAND_CONFIG_VERSION,
    CANDIDATE_CONFIG_VERSION,
    REPAIRED_CONFIG_VERSION,
)

#: Where the seal lives. The path is part of the contract with `validate-lfh`.
SEAL_PATH = Path("reports/m2/seal.json")
#: Earlier seals, byte for byte, named by the config hash they recorded.
SUPERSEDED_DIR = Path("reports/m2/superseded")


class BandConfig(BaseModel):
    """The long-period band the inversion works in.

    20-150 s is the classic single-force window: long enough that the source is effectively a
    point and the 1-D Earth model is adequate, short enough that a 30-200 s mass movement is
    resolved. It is also why 1 sps suffices, whether the station archives LH? at that rate or
    (from 0.2.1) a BH?/HH? channel is decimated to it, and that is what makes the offline
    fixtures small enough to commit.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    short_period_s: float = Field(default=20.0, gt=0)
    long_period_s: float = Field(default=150.0, gt=0)
    corners: int = Field(default=4, ge=2, le=8)
    zerophase: bool = True

    @model_validator(mode="after")
    def _ordered(self) -> Self:
        if self.short_period_s >= self.long_period_s:
            raise ValueError("short_period_s must be shorter than long_period_s")
        return self


class GridConfig(BaseModel):
    """The gSF trial-location grid."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    half_width_km: float = Field(default=10.0, gt=0)
    spacing_km: float = Field(default=2.0, gt=0)
    depths_m: tuple[float, ...] = (1000.0,)

    @property
    def n_per_side(self) -> int:
        return 2 * round(self.half_width_km / self.spacing_km) + 1


class RegularisationConfig(BaseModel):
    """Second-difference Tikhonov, with lambda taken from the L-curve corner.

    Zero endpoints are not a regularisation choice but a physical one: a mass movement starts
    at rest and ends at rest, so the net force it exerts is zero before it begins and after it
    stops. Enforcing that removes the ramp the inversion would otherwise be free to add.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    order: Literal[2] = 2
    zero_endpoints: bool = True
    lambda_min: float = Field(default=1e-4, gt=0)
    lambda_max: float = Field(default=1e4, gt=0)
    n_lambda: int = Field(default=40, ge=5)

    @model_validator(mode="after")
    def _ordered(self) -> Self:
        if self.lambda_min >= self.lambda_max:
            raise ValueError("lambda_min must be below lambda_max")
        return self


class InputConfig(BaseModel):
    """What config 0.2.1 adds: broadband input, and which channels are too broken to use.

    None on `LfhConfig` is 0.1.0, which reads LH? channels as they come: gaps, sensor bearings
    and response metadata are not looked at, and only channels that are too loud are cut.

    The filter is a symmetric (zero-phase) FIR low-pass, so it moves nothing in time. Its
    transition band ends below the 0.5 Hz output Nyquist and its pass band is flat to well
    above 0.05 Hz, the short-period edge of the working band.

    The rejection rules read the record and its metadata only. None of them looks at how large
    the signal is or how well a channel fits.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    cutoff_hz: float = Field(default=0.4, gt=0, lt=0.5)
    half_width_s: float = Field(default=10.0, gt=0)
    #: Longest gap that may be bridged by linear interpolation: a quarter of the shortest
    #: period in the band. A channel with a longer gap in the window is dropped, not patched.
    max_gap_s: float = Field(default=5.0, ge=0)
    #: A channel whose detrended raw counts vary by less than this is flat-lined. Weights are
    #: one over the trace RMS, so a dead channel left in would outvote every live one.
    min_raw_std_counts: float = Field(default=1.0, ge=0)
    #: Largest disagreement between a channel's stated sensitivity and the gain its own response
    #: stages compute to at the same frequency. Beyond it the metadata contradicts itself, and
    #: a wrong gain goes straight into the force.
    max_gain_mismatch: float = Field(default=0.10, gt=0)
    #: Velocity response at the band's centre period (55 s) as a fraction of the stated
    #: sensitivity. BH? and HH? name a sampling rate, not a sensor: some are 5-30 s
    #: instruments that hardly record this band.
    min_midband_response: float = Field(default=0.5, ge=0, le=1)


class StationConfig(BaseModel):
    """Which channels the inversion is allowed to stand on, and when it must refuse."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    min_distance_deg: float = Field(default=0.5, ge=0)
    max_distance_deg: float = Field(default=15.0, gt=0)
    max_stations: int = Field(default=12, ge=1)
    channels: tuple[str, ...] = ("LHZ", "LHN", "LHE", "LH1", "LH2")
    #: One band per station, the first of these it has data in. Using two bands from one
    #: sensor would count the same ground motion twice. None is 0.1.0, which reads LH? only, and
    #: is then left out of the serialised form so that its seal still holds.
    band_preference: tuple[str, ...] | None = None
    #: A location from a five-station, 250-degree-gap network is a fabricated number.
    min_stations: int = Field(default=5, ge=1)
    max_azimuthal_gap_deg: float = Field(default=200.0, gt=0, le=360)
    #: Traces whose band-passed amplitude is this many times the median are dropped as glitches.
    #: From 0.2.1 also those that far below it. That side was added on 2026-12-24 **after** the
    #: multiband reproductions failed: weights are one over the RMS, so a near-dead channel
    #: dominated the fit (ADR-0018).
    amplitude_outlier_factor: float = Field(default=20.0, gt=1)
    #: The model must explain at least this fraction of the data variance, or serac refuses.
    #:
    #: Geometry is not the only way an inversion can be unsupported. When the signal is not in
    #: the records at all, least squares still returns a smooth force history with a clean
    #: envelope -- and an amplitude set by noise rather than by the event. The synthetic
    #: round-trip in `tests/unit/models/lfh/test_inversion.py` shows exactly this: a
    #: deliberately broken inversion lands at VR = 0.11 and looks fine.
    #:
    #: A fifth of the variance is a low bar deliberately: it is meant to catch "there is no
    #: signal here", not to grade quality. It refuses **more** than the brief requires and can
    #: never make serac agree with a published number it would otherwise disagree with.
    min_variance_reduction: float = Field(default=0.20, ge=0, le=1)

    @model_serializer(mode="wrap")
    def _omit_absent_preference(self, handler: SerializerFunctionWrapHandler) -> dict[str, Any]:
        payload: dict[str, Any] = handler(self)
        if self.band_preference is None:
            payload.pop("band_preference", None)
        return payload


#: What 0.2.1 and 0.3.0 read: any of three bands, one per station.
_BANDS = ("LH", "BH", "HH")
BROADBAND_STATIONS = StationConfig(
    channels=tuple(f"{band}{code}" for band in _BANDS for code in ("Z", "N", "E", "1", "2")),
    band_preference=_BANDS,
)


class MassConfig(BaseModel):
    """Assumptions the two mass estimators are allowed to make, stated up front."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    #: Basal friction as a **fraction of tan(theta)**, not an absolute coefficient.
    #:
    #: The apparent friction of a mass movement is its Heim ratio H/L = tan(theta): that is
    #: what the runout geometry measures. Basal friction must be *below* it during the
    #: acceleration phase or the mass would never move at all, so an absolute range like
    #: [0.10, 0.45] is wrong wherever tan(theta) < 0.45 -- it drives the effective
    #: acceleration to its floor and inflates the mass by an order of magnitude. Bingham
    #: Canyon, with H/L = 0.29, is exactly such a case.
    #:
    #: Parameterising mu = friction_ratio * tan(theta) makes the constraint structural:
    #: a_eff = g sin(theta) (1 - friction_ratio), which is positive for any slope by
    #: construction and reduces to the familiar Coulomb form.
    friction_ratio_min: float = Field(default=0.20, gt=0, lt=1)
    friction_ratio_max: float = Field(default=0.80, gt=0, lt=1)
    #: Bulk densities used only to convert a published *volume* into a mass for comparison.
    rock_density_kg_m3: float = Field(default=2700.0, gt=0)
    ice_density_kg_m3: float = Field(default=917.0, gt=0)
    gravity_m_s2: float = Field(default=9.81, gt=0)
    #: Path angles the DEM-free estimator is clamped to; outside this a slide is not a slide.
    min_path_angle_deg: float = Field(default=8.0, gt=0, lt=90)
    max_path_angle_deg: float = Field(default=55.0, gt=0, lt=90)

    @model_validator(mode="after")
    def _ordered(self) -> Self:
        if self.friction_ratio_min >= self.friction_ratio_max:
            raise ValueError("friction_ratio_min must be below friction_ratio_max")
        if self.min_path_angle_deg >= self.max_path_angle_deg:
            raise ValueError("min_path_angle_deg must be below max_path_angle_deg")
        return self


class BootstrapConfig(BaseModel):
    """What the 5-95% intervals are resampled over."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    n_draws: int = Field(default=200, ge=20)
    seed: int = 20260903
    resample_stations: bool = True
    #: An execution knob, not an inversion setting, so it is excluded from serialisation and
    #: therefore from `LfhConfig.config_hash()`. Hashing it would make the seal notice a change
    #: of thread count as if it were a change to the inversion -- the committed seal predates
    #: this field and would stop validating, and the only honest remedy for a broken seal
    #: (re-sealing after the new events were run) is the thing the seal exists to prevent.
    max_workers: int | None = Field(
        default=None,
        ge=1,
        exclude=True,
        description=(
            "Threads used to re-invert draws. None uses the machine's CPU count. Draws are "
            "independent by construction (each has its own spawned RNG stream), so this changes "
            "the wall clock and not the numbers; `max_workers=1` runs them in order."
        ),
    )
    #: Multiplicative jitter applied to each band corner, drawn log-uniformly.
    band_jitter: float = Field(default=1.25, ge=1.0)
    #: Multiplicative jitter applied to lambda, drawn log-uniformly.
    lambda_jitter: float = Field(default=3.0, ge=1.0)
    depths_m: tuple[float, ...] = (500.0, 1000.0, 2000.0)


class NoiseConfig(BaseModel):
    """What config 0.3.0 adds: a measured noise level, and refusal tests that use it.

    Every value was fixed in `reports/m2/PREREGISTRATION_v03.md` before this class existed,
    after seeing the four development events. None of them may be tuned.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    #: The record each channel needs, relative to origin.
    record_before_s: float = Field(default=7260.0, gt=0)
    record_after_s: float = Field(default=840.0, gt=0)
    #: Cosine taper at each end of the record, in seconds. This is 0.2.1's 5 % of its 1,020 s
    #: record. Kept as a length: 5 % of the longer record would taper the data window itself.
    taper_s: float = Field(default=51.0, gt=0)
    #: Noise blocks: nothing from the first `run_in_s` of the gap-free run or the last
    #: `guard_before_origin_s` before origin.
    run_in_s: float = Field(default=300.0, ge=0)
    guard_before_origin_s: float = Field(default=300.0, ge=0)
    block_s: float = Field(default=900.0, gt=0)
    block_stride_s: float = Field(default=450.0, gt=0)
    min_blocks: int = Field(default=5, ge=1)
    #: A channel is kept only if its data-window RMS is this many times its noise.
    min_signal_to_noise: float = Field(default=2.0, gt=0)
    #: Assumed relative waveform error of the 1-D Earth model. 1.0 gives the 0.2.1 weights.
    weight_eps: float = Field(default=0.3, ge=0)
    min_prediction_vr: float = Field(default=0.20, ge=0, le=1)
    min_station_prediction_vr: float = Field(default=0.20, ge=0, le=1)
    min_supporting_stations: int = Field(default=5, ge=1)
    max_supporting_gap_deg: float = Field(default=200.0, gt=0, le=360)
    min_peak_to_noise: float = Field(default=5.0, gt=0)
    min_noise_windows: int = Field(default=5, ge=1)
    #: Reported, never used to pass or refuse (section 4.6 of the pre-registration).
    report_gates: tuple[float, ...] = (1.5, 3.0)
    elevated_background_ratio: float = Field(default=3.0, gt=0)
    max_lag_s: float = Field(default=15.0, ge=0)
    lag_base_s: float = Field(default=1.0, ge=0)
    lag_per_degree_s: float = Field(default=2.0, ge=0)


class RepairConfig(BaseModel):
    """What config 0.4.0 adds: whole kernels, and the constraint and smoothing they need.

    Every value was fixed in `reports/m2/PREREGISTRATION_v04.md`, which says which were chosen
    after seeing synthetic data. None of them may be tuned.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    #: Zeros put on both sides of each Green's function before the two-way filter, and kept. Four
    #: times the longest period in the band.
    kernel_pad_s: float = Field(default=600.0, gt=0)
    #: The slide is at rest before and after, so the force it exerts sums to zero.
    zero_net_impulse: bool = True
    #: Lambda maximises the marginal likelihood of the records, with the noise level unknown.
    lambda_rule: Literal["evidence"] = "evidence"
    #: Radial and transverse motion are turned with the direction in which the wave arrives.
    rotate_with_arrival: bool = True
    runout_bearing: Literal["force_axis_towards_peak_momentum"] = "force_axis_towards_peak_momentum"
    #: The impulse mass estimator divides by a time to peak momentum. It is twice the time the
    #: momentum takes from half its peak to its peak, which under the estimator's own constant
    #: acceleration is the whole of it, and does not depend on where noise crosses a threshold.
    acceleration_time: Literal["twice_the_half_rise"] = "twice_the_half_rise"
    #: The terrain profile is not used when leaving out one station turns the bearing further.
    max_terrain_bearing_turn_deg: float = Field(default=30.0, gt=0, le=180)
    #: IN.SHL's vertical is a quarter of a cycle out (`RELEASE_STATUS.md` known gap 93).
    excluded_stations: tuple[str, ...] = ("IN.SHL",)


class LfhConfig(BaseModel):
    """Everything the inversion depends on, hashed into the seal."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    config_version: str = LFH_CONFIG_VERSION
    earth_model: EarthModel = EarthModel.prem_a_20s
    dt_s: float = Field(default=1.0, gt=0)
    #: Data window, relative to the event origin time.
    window_before_s: float = Field(default=120.0, ge=0)
    window_after_s: float = Field(default=780.0, gt=0)
    #: Length of the force time series, and where it starts relative to origin.
    source_duration_s: float = Field(default=300.0, gt=0)
    source_lead_s: float = Field(default=60.0, ge=0)
    greens_duration_s: float = Field(default=900.0, gt=0)
    greens_step_deg: float = Field(default=0.05, gt=0)

    band: BandConfig = BandConfig()
    grid: GridConfig = GridConfig()
    regularisation: RegularisationConfig = RegularisationConfig()
    stations: StationConfig = StationConfig()
    mass: MassConfig = MassConfig()
    bootstrap: BootstrapConfig = BootstrapConfig()
    #: None is 0.1.0, `noise` None is 0.2.1 and earlier. Either is then left out of the
    #: serialised form, so those configs still hash to what their seals recorded.
    inputs: InputConfig | None = None
    noise: NoiseConfig | None = None
    #: None before 0.4.0, and then left out of the serialised form for the same reason.
    repair: RepairConfig | None = None

    @model_validator(mode="after")
    def _version_matches_method(self) -> Self:
        version = self.config_version
        broadband = version in OPT_IN_CONFIG_VERSIONS
        gated = version in (CANDIDATE_CONFIG_VERSION, REPAIRED_CONFIG_VERSION)
        blocks = {
            "inputs": (self.inputs, broadband),
            "band_preference": (self.stations.band_preference, broadband),
            "noise": (self.noise, gated),
            "repair": (self.repair, version == REPAIRED_CONFIG_VERSION),
        }
        if any((block is not None) != wanted for block, wanted in blocks.values()):
            found = ", ".join(
                f"{name}={'None' if block is None else 'set'}"
                for name, (block, _) in blocks.items()
            )
            raise ValueError(
                f"config_version {version} and {found} describe different methods; "
                "use config_for_version()"
            )
        return self

    @model_serializer(mode="wrap")
    def _omit_absent_blocks(self, handler: SerializerFunctionWrapHandler) -> dict[str, Any]:
        payload: dict[str, Any] = handler(self)
        for name in ("inputs", "noise", "repair"):
            if getattr(self, name) is None:
                payload.pop(name, None)
        return payload

    def canonical_json(self) -> str:
        """Key-sorted, whitespace-free JSON: the bytes the hash is taken over."""
        return json.dumps(json.loads(self.model_dump_json()), sort_keys=True, separators=(",", ":"))

    def config_hash(self) -> str:
        return hashlib.sha256(self.canonical_json().encode("utf-8")).hexdigest()

    @property
    def n_source_samples(self) -> int:
        return round(self.source_duration_s / self.dt_s) + 1

    @property
    def constraints(self) -> dict[str, bool]:
        """What every solve imposes on the force, whichever lambda it uses."""
        return {
            "zero_endpoints": self.regularisation.zero_endpoints,
            "zero_net_impulse": self.repair is not None and self.repair.zero_net_impulse,
        }

    @property
    def independent_share(self) -> float | None:
        """Independent samples per sample of a band-passed record; None picks the L-curve.

        A record confined to a bandwidth `B` carries `2 B` independent numbers a second.
        """
        if self.repair is None:
            return None
        width_hz = 1.0 / self.band.short_period_s - 1.0 / self.band.long_period_s
        return min(2.0 * self.dt_s * width_hz, 1.0)

    @property
    def n_window_samples(self) -> int:
        return round((self.window_before_s + self.window_after_s) / self.dt_s) + 1

    @property
    def kernel_pad_samples(self) -> int:
        """Samples a filtered kernel holds before t = 0. None before 0.4.0."""
        return 0 if self.repair is None else round(self.repair.kernel_pad_s / self.dt_s)

    @property
    def greens_shift_samples(self) -> int:
        """`unfiltered_shift_samples` for the kernels `GreensCache.elementary` returns.

        Those start `kernel_pad_samples` before t = 0, so every index into them is that much
        larger. Everything that touches a filtered kernel uses this one offset.
        """
        return self.unfiltered_shift_samples + self.kernel_pad_samples

    @property
    def unfiltered_shift_samples(self) -> int:
        """Green's-function index offset between the data window and the force series.

        Data sample `n` sits at `-window_before_s + n*dt` relative to origin; force sample `j`
        sits at `-source_lead_s + j*dt`. The Green's function must be evaluated at the elapsed
        time between them, so its index is `n - j - (window_before - source_lead)` and the
        offset is the negative of that lead difference.

        Getting this wrong is silent and expensive. Written once as
        `-(window_before + source_lead)` instead of `-(window_before - source_lead)`, it
        misaligned data and synthetics by 120 s. Nothing raised: the inversion returned a
        smooth force history with a well-formed L-curve and an honest-looking envelope, and a
        peak force two orders of magnitude too large, because amplitude is what least squares
        reaches for when it cannot match phase. The only visible symptom was the variance
        reduction falling to 0.11. `tests/unit/models/lfh/test_inversion.py` pins both the
        value and that symptom.
        """
        return -round((self.window_before_s - self.source_lead_s) / self.dt_s)


def config_for_version(version: str) -> LfhConfig:
    """The frozen default configuration of a known version."""
    if version == LFH_CONFIG_VERSION:
        return LfhConfig()
    if version in OPT_IN_CONFIG_VERSIONS:
        gated = version in (CANDIDATE_CONFIG_VERSION, REPAIRED_CONFIG_VERSION)
        return LfhConfig(
            config_version=version,
            stations=BROADBAND_STATIONS,
            inputs=InputConfig(),
            noise=NoiseConfig() if gated else None,
            repair=RepairConfig() if version == REPAIRED_CONFIG_VERSION else None,
        )
    raise ValueError(
        f"unknown LFH config version {version!r}; known: "
        + ", ".join((LFH_CONFIG_VERSION, *OPT_IN_CONFIG_VERSIONS))
    )


class Seal(BaseModel):
    """The sealed config: what the published reproductions were run under.

    A run against a new event carries its own config hash; `validate-lfh` compares it with
    this one and errors if they differ. The point is narrow and mechanical -- it cannot tell
    an honest change from a dishonest one, only that a change happened after the
    reproductions were validated, which is exactly when a change most needs explaining.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    contract_version: str = LFH_CONFIG_VERSION
    sealed_at_utc: AwareDatetime = Field(default_factory=lambda: datetime.now(tz=UTC))
    config_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    git_sha: str | None = None
    config: LfhConfig
    reproductions: list[str] = Field(
        default_factory=list,
        description="Published events that computed under this config before sealing.",
    )
    supersedes_config_hash: str | None = Field(
        default=None,
        pattern=r"^[0-9a-f]{64}$",
        description="The seal this one replaced, kept under `reports/m2/superseded/`.",
    )
    notes: str = Field(
        default=(
            "Sealed before Langtang 2026 and Blatten 2025 were run under this config. "
            "`reproductions` lists the published events that computed; it does not say they "
            "met the gate's criteria. Any later change to the config invalidates the seal."
        ),
        min_length=1,
    )

    @model_validator(mode="after")
    def _hash_matches(self) -> Self:
        actual = self.config.config_hash()
        if actual != self.config_hash:
            raise ValueError(f"seal config_hash {self.config_hash} does not hash the config")
        return self


def seal_config(
    config: LfhConfig,
    *,
    git_sha: str | None,
    reproductions: list[str],
    notes: str | None = None,
    supersedes: str | None = None,
) -> Seal:
    kwargs: dict[str, Any] = {
        "contract_version": config.config_version,
        "config_hash": config.config_hash(),
        "git_sha": git_sha,
        "config": config,
        "reproductions": sorted(reproductions),
        "supersedes_config_hash": supersedes,
    }
    if notes is not None:
        kwargs["notes"] = notes
    return Seal(**kwargs)


def write_seal(seal: Seal, repo: Path) -> Path:
    path = repo / SEAL_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(seal.model_dump_json(indent=2) + "\n", encoding="utf-8")
    return path


def supersede_seal(repo: Path) -> str | None:
    """Move the current seal aside unchanged and return the config hash it recorded.

    Read as plain JSON: a seal from before a config field was added no longer validates
    against today's model, and that is exactly the seal that needs keeping.
    """
    path = repo / SEAL_PATH
    if not path.exists():
        return None
    recorded = str(json.loads(path.read_text(encoding="utf-8"))["config_hash"])
    archived = repo / SUPERSEDED_DIR / f"seal-{recorded[:12]}.json"
    if archived.exists() and archived.read_bytes() != path.read_bytes():
        raise ValueError(f"{archived} already holds a different seal; refusing to overwrite it")
    archived.parent.mkdir(parents=True, exist_ok=True)
    path.replace(archived)
    return recorded


def read_seal(repo: Path) -> Seal | None:
    path = repo / SEAL_PATH
    if not path.exists():
        return None
    return Seal.model_validate_json(path.read_text(encoding="utf-8"))
