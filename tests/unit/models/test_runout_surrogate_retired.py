"""The v0 surrogate is retired and still callable, so its known defects may not come back.

Each test here failed before the fix it names.
"""

from __future__ import annotations

import shutil
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import numpy as np
import pytest
import torch
from typer.testing import CliRunner

from serac.cli_runout import app
from serac.domain.forecast import ConfidenceTier
from serac.models.runout.conformal import ConformalCalibration, ConformalMode, apply_correction
from serac.models.runout.errors import SolverVersionMismatchError, SurrogateOutOfBoundsError
from serac.models.runout.forecast import RunoutSurrogate
from serac.models.runout.params import SOLVER_VERSION
from serac.models.runout.surrogate import (
    CorridorFNO,
    Dataset,
    SplitAssignment,
    Standardiser,
    TransectRegressor,
    corridor_features,
    parameter_vector,
)
from serac.models.runout.training import TrainedSurrogate, evaluate, train_and_evaluate

CHAINAGE = np.arange(400) * 250.0 + 125.0
BED = 4000.0 * np.exp(-CHAINAGE / 40000.0) + 400.0
TRANSECTS = ["rasuwagadhi-gyirong", "syabrubesi"]
PARAMETERS: dict[str, Any] = {
    "release_volume_m3": 8.0e7,
    "ice_fraction": 0.5,
    "release_elevation_band_m": (3800.0, 4400.0),
    "entrainment_coefficient": 0.005,
    "mu": 0.04,
    "xi_m_s2": 1000.0,
}
ORIGIN = datetime(2026, 8, 26, 2, 52, 10, tzinfo=UTC)


def _standardiser() -> Standardiser:
    """The committed checkpoint's resolution statistics: 58.70 m, with a spread of 6.12 m."""
    centre = parameter_vector(PARAMETERS, 58.70)
    return Standardiser(mean=[float(c) for c in centre], std=[1.0] * 7 + [6.12])


@pytest.fixture
def trained() -> TrainedSurrogate:
    """Untrained weights: what is under test is what happens to a network's output."""
    torch.manual_seed(0)
    return TrainedSurrogate(
        fno=CorridorFNO(n_parameters=8, n_static=4),
        regressor=TransectRegressor(n_parameters=8, n_transects=2),
        standardiser=_standardiser(),
        static=corridor_features(BED, CHAINAGE),
        depth_scale=30.0,
        arrival_scale=3000.0,
        transect_ids=TRANSECTS,
        split=SplitAssignment(train=["a"], val=["b"], test=["c"]),
        calibration={
            target: ConformalCalibration(
                target=target,
                mode=ConformalMode.SCALED,
                level=0.9,
                correction=0.25,
                n_calibration=34,
                coverage_before=0.8,
                coverage_after=0.9,
                non_negative=True,
            )
            for target in ("max_depth_m", "arrival_time_s")
        },
    )


def _load(path: Path) -> RunoutSurrogate:
    return RunoutSurrogate.load(path, chainage_m=CHAINAGE, bed_min_m=BED)


@pytest.fixture
def loaded(trained: TrainedSurrogate, tmp_path: Path) -> RunoutSurrogate:
    trained.save(tmp_path / "surrogate.pt")
    return _load(tmp_path / "surrogate.pt")


def test_m4_2_a_saved_checkpoint_holds_only_weights_and_loads(
    trained: TrainedSurrogate, tmp_path: Path
) -> None:
    trained.save(tmp_path / "surrogate.pt")
    blob = torch.load(tmp_path / "surrogate.pt", weights_only=False)
    assert "_metadata" not in blob["fno"] and "_metadata" not in blob["regressor"]
    # the strict loader torch itself offers, with no tolerance of ours in between
    CorridorFNO(n_parameters=8, n_static=4).load_state_dict(blob["fno"])


def test_m4_2_what_is_loaded_answers_as_what_was_saved(
    trained: TrainedSurrogate, loaded: RunoutSurrogate
) -> None:
    vector = torch.as_tensor(
        trained.standardiser.apply(parameter_vector(PARAMETERS, 60.0)[None, :])
    )
    trained.fno.eval()
    with torch.no_grad():
        _, _, reach = trained.fno(vector, torch.as_tensor(trained.static))
    np.testing.assert_allclose(
        loaded.infer(PARAMETERS).reach_probability, torch.sigmoid(reach)[0].numpy(), rtol=1e-5
    )
    assert loaded.calibration == trained.calibration


def test_m4_3_the_correction_widens_every_bin(loaded: RunoutSurrogate) -> None:
    corrected = loaded.infer(PARAMETERS)
    assert loaded.calibration_applied == ("arrival_time_s", "max_depth_m")
    loaded.calibration = {}
    raw = loaded.infer(PARAMETERS)
    for before, after in (
        (raw.max_depth_q, corrected.max_depth_q),
        (raw.arrival_q, corrected.arrival_q),
    ):
        low, high = apply_correction(
            before[0], before[2], 0.25, mode=ConformalMode.SCALED, non_negative=True
        )
        assert after.shape == (3, 400)
        np.testing.assert_allclose(after[0], low, rtol=1e-5, atol=1e-5)
        np.testing.assert_allclose(after[2], high, rtol=1e-5)
        np.testing.assert_allclose(after[1], before[1], rtol=1e-6)
        assert (after[2] > before[2]).all()


def test_m4_7_the_default_grid_is_the_one_the_surrogate_was_scored_on(
    loaded: RunoutSurrogate,
) -> None:
    default = loaded.infer(PARAMETERS)
    np.testing.assert_array_equal(
        default.transect_arrival_q, loaded.infer(PARAMETERS, 60.0).transect_arrival_q
    )


def test_m4_7_a_grid_it_hardly_saw_is_refused(loaded: RunoutSurrogate) -> None:
    """30 m is 4.7 standard deviations from the training mean. It tripled the forecast reaches."""
    with pytest.raises(ValueError, match=r"resolution_m.*4\.7 standard deviations"):
        loaded.infer(PARAMETERS, 30.0)


def test_a_surrogate_of_another_solver_will_not_forecast_unless_told_to(
    loaded: RunoutSurrogate,
) -> None:
    current = loaded.predict(PARAMETERS, forecast_id="x", origin_time_utc=ORIGIN)
    assert not any("SUPERSEDED" in a for a in current.assumptions)
    assert current.confidence_tier == ConfidenceTier.unqualified
    loaded.solver_version = "0.2.0"
    with pytest.raises(SolverVersionMismatchError, match=r"v0\.2\.0"):
        loaded.predict(PARAMETERS, forecast_id="x", origin_time_utc=ORIGIN)
    old = loaded.predict(PARAMETERS, forecast_id="x", origin_time_utc=ORIGIN, allow_superseded=True)
    assert old.confidence_tier == ConfidenceTier.unqualified
    assert any(a.startswith("SUPERSEDED") for a in old.assumptions)


def test_the_committed_checkpoint_still_loads_and_is_refused_as_a_forecast(
    repo_root: Path,
) -> None:
    surrogate = _load(repo_root / "reports/runout/surrogate.pt")
    assert surrogate.solver_version == "0.2.0" != SOLVER_VERSION
    assert surrogate.infer(PARAMETERS).max_depth_q.shape == (3, 400)
    with pytest.raises(SolverVersionMismatchError):
        surrogate.predict(PARAMETERS, forecast_id="x", origin_time_utc=ORIGIN)


def test_it_forecasts_no_damming_because_it_has_no_valley_geometry(
    loaded: RunoutSurrogate,
) -> None:
    forecast = loaded.predict(PARAMETERS, forecast_id="x", origin_time_utc=ORIGIN)
    assert forecast.damming is None
    assert any("Damming not assessed" in a for a in forecast.assumptions)


def test_nothing_is_trained_on_superseded_members(repo_root: Path, tmp_path: Path) -> None:
    """Training writes into `reports/runout` by default, over the evidence."""
    shutil.copy(repo_root / "reports/runout/ensemble_index.jsonl", tmp_path)
    with pytest.raises(SolverVersionMismatchError, match="nothing is trained"):
        train_and_evaluate(repo_root, reports_dir=tmp_path)
    assert [p.name for p in tmp_path.iterdir()] == ["ensemble_index.jsonl"]


def test_the_train_command_refuses_without_a_traceback(repo_root: Path, tmp_path: Path) -> None:
    index = "reports/runout/ensemble_index.jsonl"
    (tmp_path / "reports/runout").mkdir(parents=True)
    shutil.copyfile(repo_root / index, tmp_path / index)
    result = CliRunner().invoke(app, ["train", "--repo", str(tmp_path)])
    assert result.exit_code == 1 and isinstance(result.exception, SystemExit)
    assert "refused:" in result.output and "nothing is trained" in result.output


def test_m4_1_evaluation_reports_each_side_so_a_dead_lower_head_shows(
    trained: TrainedSurrogate,
) -> None:
    n = 40
    wet = np.full((n, 400), 5.0, dtype=np.float32)
    data = Dataset(
        run_ids=[f"m{i}" for i in range(n)],
        parameters=np.stack([parameter_vector(PARAMETERS, 60.0)] * n),
        static=trained.static,
        max_depth=wet,
        arrival=wet * 100.0,
        reached=np.ones_like(wet),
        transect_arrival=np.full((n, 2), 500.0, dtype=np.float32),
        transect_peak_stage=np.full((n, 2), 5.0, dtype=np.float32),
        transect_ids=TRANSECTS,
    )
    # a dead ReLU: the lowest quantile's output is pushed far below zero, as in the checkpoint
    trained.calibration = {}
    head = trained.fno.body.projection.fcs[-1]
    with torch.no_grad():
        head.bias[0] = -1.0e3
    rates = evaluate(trained, data)["coverage"]["max_depth_miss_rates"]
    assert rates["below_low"] == 0.0


def test_a_negative_stage_quantile_gives_no_stage_and_says_why() -> None:
    """The v0 heads were not shown to stay above zero, and the contract refuses a negative depth."""
    prediction = SimpleNamespace(
        transect_ids=["fictional-transect-a", "fictional-transect-b"],
        transect_reach_probability=np.array([0.9, 0.9]),
        transect_arrival_q=np.array([[60.0, 120.0, 180.0], [60.0, 120.0, 180.0]]),
        transect_stage_q=np.array([[-0.4, 1.0, 2.0], [0.5, 1.0, 2.0]]),
    )
    first, second = RunoutSurrogate._transect_arrivals(
        None,  # type: ignore[arg-type]
        prediction,  # type: ignore[arg-type]
        0.5,
    )
    assert first.peak_stage_m is None
    assert first.arrival_time_min.notes is not None
    assert "No stage" in first.arrival_time_min.notes
    assert second.peak_stage_m is not None and second.peak_stage_m.low == 0.5


def test_an_arrival_past_the_longest_simulation_is_refused_by_name() -> None:
    prediction = SimpleNamespace(
        transect_ids=["fictional-transect-a"],
        transect_reach_probability=np.array([0.9]),
        transect_arrival_q=np.array([[3600.0, 7200.0, 21660.0]]),
        transect_stage_q=np.array([[0.5, 1.0, 2.0]]),
    )
    with pytest.raises(SurrogateOutOfBoundsError, match="fictional-transect-a"):
        RunoutSurrogate._transect_arrivals(
            None,  # type: ignore[arg-type]
            prediction,  # type: ignore[arg-type]
            0.5,
        )
