"""The retired v0 surrogate: `RunoutSurrogate.predict()` -> a valid `CascadeForecast`.

**Forecasts come from `serac.models.runout.ensemble_forecast`** (ADR-0019). This class stays so
that the committed checkpoint can be opened as evidence of what v0 did. It takes the friction as an
input, so its interval is the network's own error at a friction nobody will know. Its lowest
quantile head is a ReLU that died in training: every 5th-percentile depth in the committed
checkpoint is 0 m.

Every numeric on a `CascadeForecast` is a `Range`, which is exactly why the surrogate has
quantile heads: `low` and `high` are the 5th and 95th percentile the model actually predicted,
and `best` is its median. Nothing here widens, narrows or invents an interval.

`Range.source_refs` must name at least one source. For a model output the "source" is the model
run, never a document, so the refs are the solver-and-surrogate version slug plus the ensemble
design hash. `ForecastModel.provenance` is `surrogate`, and `confidence_tier` is always
`unqualified`: the network is retired, and it was never compared with a validated simulator.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import torch
from numpy.typing import NDArray

from serac.domain.common import Range
from serac.domain.forecast import (
    LONGEST_SIMULATION_MIN,
    CascadeForecast,
    ConfidenceTier,
    ForecastModel,
    ModelProvenance,
    TransectArrival,
)
from serac.models.runout.assumptions import forecast_assumptions
from serac.models.runout.conformal import (
    ConformalCalibration,
    ConformalMode,
    apply_correction,
)
from serac.models.runout.errors import SolverVersionMismatchError, SurrogateOutOfBoundsError
from serac.models.runout.params import (
    SOLVER_NAME,
    superseded_notice,
)
from serac.models.runout.surrogate import (
    DEPTH_THRESHOLD_M,
    PARAMETER_NAMES,
    QUANTILES,
    SURROGATE_VERSION,
    CorridorFNO,
    Standardiser,
    TransectRegressor,
    parameter_vector,
)

F32 = NDArray[np.float32]

MODEL_SOURCE_REF = "serac-swe-voellmy-surrogate-v0"
"""The `Range.source_refs` entry naming the model run rather than a document."""

DEFAULT_RESOLUTION_M = 60.0
"""The grid of 154 of the 161 training members and of every member the metrics were scored on."""

MAX_STANDARD_DEVIATIONS = 3.0
"""No input drawn uniformly over its range is more than 1.8 from the mean of that range."""


def _range(low: float, best: float, high: float, unit: str, *, notes: str | None = None) -> Range:
    """A `Range` from three quantiles, ordered defensively so a crossing cannot construct one.

    Refuses non-finite input rather than letting a NaN reach the contract: a NaN here means an
    upstream quantity was never measured, and the right response is to fail loudly at the point
    the number was invented, not to publish it.
    """
    if not all(math.isfinite(v) for v in (low, best, high)):
        raise ValueError(
            f"refusing to build a {unit} Range from non-finite quantiles "
            f"(low={low}, best={best}, high={high})"
        )
    lo, hi = (low, high) if low <= high else (high, low)
    mid = min(max(best, lo), hi)
    return Range(
        low=float(lo),
        high=float(hi),
        best=float(mid),
        unit=unit,
        source_refs=[MODEL_SOURCE_REF],
        notes=notes,
    )


def _weights(state: dict[str, Any]) -> dict[str, Any]:
    """A saved `state_dict` without the `_metadata` entry the committed checkpoint carries.

    It was written before `training._clone_state` learned to drop that key, and torch refuses the
    whole dictionary over it, so the frozen surrogate could not be loaded at all.
    """
    return {key: value for key, value in state.items() if key != "_metadata"}


@dataclass(frozen=True)
class SurrogatePrediction:
    """The raw arrays behind a forecast, kept so a caller can inspect what fed the `Range`s."""

    chainage_m: NDArray[np.float64]
    max_depth_q: F32
    arrival_q: F32
    reach_probability: F32
    transect_arrival_q: F32
    transect_stage_q: F32
    transect_reach_probability: F32
    transect_ids: list[str]
    latency_s: float


class RunoutSurrogate:
    """Loads a trained checkpoint and turns a parameter vector into a `CascadeForecast`."""

    name = f"{SOLVER_NAME}-surrogate"
    version = SURROGATE_VERSION

    calibration: dict[str, ConformalCalibration] = {}
    """Conformal corrections loaded from the checkpoint, keyed by target. Empty means the
    checkpoint predates calibration and `infer` returns the raw quantile heads."""

    @property
    def calibration_applied(self) -> tuple[str, ...]:
        """Targets whose published interval carries a conformal correction."""
        return tuple(sorted(self.calibration))

    def _calibrated(self, quantiles: NDArray[np.float32], target: str) -> NDArray[np.float32]:
        """Widen (or narrow) the 5th and 95th percentile of `(quantile, bin)`; keep the median.

        A quantile head's median is a point estimate and conformal calibration says nothing about
        it. Only the interval is corrected, which is what the coverage gate is about.
        """
        calibration = self.calibration.get(target)
        if calibration is None:
            return quantiles
        if quantiles.ndim != 2 or quantiles.shape[0] != len(QUANTILES):
            raise ValueError(f"expected (quantile, bin), got {quantiles.shape}")
        out = np.array(quantiles, dtype=np.float64, copy=True)  # correct in float64
        out[0], out[2] = apply_correction(
            out[0],
            out[2],
            calibration.correction,
            mode=calibration.mode,
            non_negative=calibration.non_negative,
        )
        # The median must stay inside its own interval after a narrowing correction.
        out[1] = np.clip(out[1], out[0], out[2])
        # Back to the dtype the prediction contract declares; the correction is a scalar and a
        # round-trip through float64 changes nothing a float32 field could hold.
        return np.asarray(out, dtype=quantiles.dtype)

    def __init__(
        self,
        fno: CorridorFNO,
        regressor: TransectRegressor,
        standardiser: Standardiser,
        static: F32,
        *,
        depth_scale: float,
        arrival_scale: float,
        transect_ids: list[str],
        chainage_m: NDArray[np.float64],
        bed_min_m: NDArray[np.float64],
        solver_version: str,
        design_hash: str = "",
        device: str = "cpu",
    ) -> None:
        self.fno = fno.eval()
        self.regressor = regressor.eval()
        self.standardiser = standardiser
        self.static = static
        self.depth_scale = depth_scale
        self.arrival_scale = arrival_scale
        self.transect_ids = transect_ids
        self.chainage_m = chainage_m
        self.bed_min_m = bed_min_m
        self.design_hash = design_hash
        self.solver_version = solver_version
        """The solver this surrogate imitates: the one its ensemble was run with, which is not
        necessarily the one in the tree."""
        self.device = torch.device(device)
        self._static_t = torch.as_tensor(static, device=self.device)

    @classmethod
    def load(
        cls,
        checkpoint: Path,
        *,
        chainage_m: NDArray[np.float64],
        bed_min_m: NDArray[np.float64],
        design_hash: str = "",
        device: str = "cpu",
    ) -> RunoutSurrogate:
        blob = torch.load(checkpoint, map_location=device, weights_only=False)
        config = blob["fno_config"]
        fno = CorridorFNO(n_parameters=config["n_parameters"], n_static=config["n_static"])
        fno.load_state_dict(_weights(blob["fno"]))
        regressor = TransectRegressor(
            n_parameters=config["n_parameters"], n_transects=len(blob["transect_ids"])
        )
        regressor.load_state_dict(_weights(blob["regressor"]))
        surrogate = cls(
            fno,
            regressor,
            Standardiser(**blob["standardiser"]),
            np.asarray(blob["static"], dtype=np.float32),
            depth_scale=float(blob["depth_scale"]),
            arrival_scale=float(blob["arrival_scale"]),
            transect_ids=list(blob["transect_ids"]),
            chainage_m=chainage_m,
            bed_min_m=bed_min_m,
            # No default: a checkpoint that does not say which solver it imitates is unusable.
            solver_version=str(blob["solver_version"]),
            design_hash=design_hash,
            device=device,
        )
        # A checkpoint written before conformal calibration existed has no `calibration` key.
        # That is not an error and must not be one: it loads with no correction, `infer` returns
        # the raw quantile heads, and `calibration_applied` says so to anything that asks.
        surrogate.calibration = {
            target: ConformalCalibration(
                target=str(entry["target"]),
                mode=ConformalMode(entry["mode"]),
                level=float(entry["level"]),
                correction=float(entry["correction"]),
                n_calibration=int(entry["n_calibration"]),
                coverage_before=float(entry["coverage_before"]),
                coverage_after=float(entry["coverage_after"]),
                non_negative=bool(entry["non_negative"]),
                version=str(entry.get("version", "")),
            )
            for target, entry in (blob.get("calibration") or {}).items()
        }
        return surrogate

    # -- inference -------------------------------------------------------------------------------

    def infer(
        self, parameters: dict[str, Any], resolution_m: float = DEFAULT_RESOLUTION_M
    ) -> SurrogatePrediction:
        import time as _time

        vector = parameter_vector(parameters, resolution_m)[None, :]
        far = [
            f"{name} is {abs(z):.1f} standard deviations from its training mean"
            for name, z in zip(PARAMETER_NAMES, self.standardiser.apply(vector)[0], strict=True)
            if abs(z) > MAX_STANDARD_DEVIATIONS
        ]
        if far:
            raise ValueError(f"refusing to extrapolate: {'; '.join(far)}")
        tensor = torch.as_tensor(self.standardiser.apply(vector), device=self.device)
        start = _time.perf_counter()
        with torch.no_grad():
            depth_q, arrival_q, reach = self.fno(tensor, self._static_t)
            t_arrival, t_stage, t_reach = self.regressor(tensor)
        latency = _time.perf_counter() - start
        return SurrogatePrediction(
            chainage_m=self.chainage_m,
            max_depth_q=self._calibrated(
                depth_q[0].cpu().numpy() * self.depth_scale, "max_depth_m"
            ),
            arrival_q=self._calibrated(
                arrival_q[0].cpu().numpy() * self.arrival_scale, "arrival_time_s"
            ),
            reach_probability=torch.sigmoid(reach)[0].cpu().numpy(),
            transect_arrival_q=t_arrival[0].cpu().numpy() * self.arrival_scale,
            transect_stage_q=t_stage[0].cpu().numpy() * self.depth_scale,
            transect_reach_probability=torch.sigmoid(t_reach)[0].cpu().numpy(),
            transect_ids=self.transect_ids,
            latency_s=latency,
        )

    # -- the contract ----------------------------------------------------------------------------

    def predict(
        self,
        parameters: dict[str, Any],
        *,
        forecast_id: str,
        aoi_id: str = "lhende-khola-trishuli",
        origin_time_utc: datetime,
        issued_utc: datetime | None = None,
        event_id: str | None = None,
        detection_id: str | None = None,
        resolution_m: float = DEFAULT_RESOLUTION_M,
        reach_threshold: float = 0.5,
        allow_superseded: bool = False,
    ) -> CascadeForecast:
        """A valid `CascadeForecast` with every `Range` taken from the quantile heads.

        Refused when the surrogate learned from another solver than the one in this tree, unless
        `allow_superseded` is set. The forecast is then `unqualified`.
        """
        superseded = superseded_notice(self.solver_version)
        if superseded is not None and not allow_superseded:
            raise SolverVersionMismatchError(
                f"refusing to forecast with a surrogate of another solver. {superseded}"
            )
        prediction = self.infer(parameters, resolution_m)
        issued = issued_utc or datetime.now(tz=UTC)
        if issued < origin_time_utc:
            issued = origin_time_utc

        volume = float(parameters["release_volume_m3"])
        source_volume = _range(
            volume,
            volume,
            volume,
            "m3",
            notes=(
                "The release volume is an input to the surrogate, not a prediction: it comes "
                "from the caller. Nothing in serac turns an M2 mass into a release volume; the "
                "end-to-end lane stops if M2 returns one. The interval is degenerate here "
                "because this model does not estimate volume."
            ),
        )

        runout = self._runout_range(prediction, reach_threshold)
        arrivals = self._transect_arrivals(prediction, reach_threshold)

        return CascadeForecast(
            forecast_id=forecast_id,
            aoi_id=aoi_id,
            event_id=event_id,
            detection_id=detection_id,
            issued_utc=issued,
            origin_time_utc=origin_time_utc,
            source_volume_m3=source_volume,
            runout_km=runout,
            transect_arrivals=arrivals,
            damming=None,  # needs measured valley geometry, which this model never had
            model=ForecastModel(
                name=self.name,
                version=self.version,
                provenance=ModelProvenance.surrogate,
                run_id=None,
            ),
            confidence_tier=ConfidenceTier.unqualified,
            assumptions=self.assumptions(),
        )

    def assumptions(self) -> list[str]:
        """What every forecast from this checkpoint states."""
        return forecast_assumptions(
            solver_version=self.solver_version,
            surrogate=f"{self.name} v{self.version}",
            design_hash=self.design_hash,
        )

    def _runout_range(self, prediction: SurrogatePrediction, threshold: float) -> Range:
        """Furthest chainage inundated above 1 m, per quantile."""
        distances: list[float] = []
        for q in range(prediction.max_depth_q.shape[0]):
            wet = (prediction.max_depth_q[q] > DEPTH_THRESHOLD_M) & (
                prediction.reach_probability > threshold
            )
            distances.append(float(prediction.chainage_m[wet].max()) / 1000.0 if wet.any() else 0.0)
        low, best, high = min(distances), distances[1], max(distances)
        return _range(
            low,
            best,
            high,
            "km",
            notes=(
                f"Furthest corridor chainage with modelled depth above {DEPTH_THRESHOLD_M:g} m, "
                "from the 5th / 50th / 95th percentile depth heads."
            ),
        )

    def _transect_arrivals(
        self, prediction: SurrogatePrediction, threshold: float
    ) -> list[TransectArrival]:
        out: list[TransectArrival] = []
        for j, transect_id in enumerate(prediction.transect_ids):
            if prediction.transect_reach_probability[j] <= threshold:
                # the model says the flow does not get here; emitting an arrival time anyway
                # would be a fabricated number, so the transect is simply omitted
                continue
            arrival = prediction.transect_arrival_q[j]
            if float(np.max(arrival)) / 60.0 > LONGEST_SIMULATION_MIN:
                # Leaving the place out would read as "the flow does not get there".
                raise SurrogateOutOfBoundsError(
                    f"no forecast: at {transect_id} the surrogate gives an arrival later than "
                    f"{LONGEST_SIMULATION_MIN:g} min, longer than any simulation it learned from"
                )
            stage = prediction.transect_stage_q[j]
            # The v0 heads were never shown to stay above zero (gap 78). A depth below zero is no
            # depth: the stage is left out, not cut off at zero, and the arrival says so.
            impossible = bool(np.min(stage) < 0.0)
            no_stage = (
                " No stage is given: a quantile of this model's stage is below zero, which no "
                "depth is."
                if impossible
                else ""
            )
            out.append(
                TransectArrival(
                    transect_id=transect_id,
                    arrival_time_min=_range(
                        arrival[0] / 60.0,
                        arrival[1] / 60.0,
                        arrival[2] / 60.0,
                        "min",
                        notes=(
                            "Minutes after origin_time_utc. The release is emplaced at rest at "
                            "the channel head, so this is biased late by the unmodelled fall "
                            "from the detachment." + no_stage
                        ),
                    ),
                    peak_stage_m=None if impossible else _range(stage[0], stage[1], stage[2], "m"),
                    peak_discharge_m3s=None,
                    lead_time_min=None,
                )
            )
        return out
