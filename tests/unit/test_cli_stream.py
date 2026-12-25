"""`serac stream ...` / `serac replay` through Typer's CliRunner (offline)."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import fakeredis
import pytest
import typer
from typer.testing import CliRunner

from serac import cli_stream
from serac.adapters.bus.redis_streams import RedisStreamsBus
from serac.cli_stream import _run_stage, app
from serac.domain import topics
from serac.domain.codec import wrap
from serac.domain.detection import DetectionCandidate
from serac.domain.seismic import Sncl
from serac.streaming.detector_stub import DetectorStub, DetectorStubConfig
from serac.streaming.synthetic import synthetic_chunks

T0 = datetime(2026, 8, 26, 2, 50, tzinfo=UTC)

runner = CliRunner()


def test_replay_chamoli_at_speed_max_writes_report(repo_root: Path, tmp_path: Path) -> None:
    result = runner.invoke(
        app,
        [
            "replay",
            "--event",
            "chamoli-2021",
            "--speed",
            "max",
            "--report-dir",
            str(tmp_path),
            "--repo",
            str(repo_root),
        ],
    )
    assert result.exit_code == 0, result.output
    assert "chamoli-2021: completed" in result.output
    assert "stub=True" in result.output
    assert "status=Test" in result.output
    assert "not an operational alert system" in result.output
    report = json.loads((tmp_path / "chamoli-2021.json").read_text())
    assert report["is_stub"] is True
    assert report["counts"]["pending_after_drain"] == 0
    assert report["wall_clock_latencies"]["valid"] is False


def test_replay_synthetic_lane(repo_root: Path, tmp_path: Path) -> None:
    result = runner.invoke(
        app,
        [
            "replay",
            "--event",
            "synthetic-lp-burst",
            "--report-dir",
            str(tmp_path),
            "--repo",
            str(repo_root),
        ],
    )
    assert result.exit_code == 0, result.output
    report = json.loads((tmp_path / "synthetic-lp-burst.json").read_text())
    assert report["contains_synthetic"] is True
    assert report["counts"]["detections_emitted"] >= 1
    assert report["counts"]["cap_messages_emitted"] >= 1


def test_replay_cap_stub_flag(repo_root: Path, tmp_path: Path) -> None:
    result = runner.invoke(
        app,
        [
            "replay",
            "--event",
            "synthetic-lp-burst",
            "--cap",
            "stub",
            "--report-dir",
            str(tmp_path),
            "--repo",
            str(repo_root),
        ],
    )
    assert result.exit_code == 0, result.output
    assert "CAP stage=cap-stub" in result.output
    assert "status=Test" in result.output


def test_replay_missing_fixture_exits_2(repo_root: Path, tmp_path: Path) -> None:
    result = runner.invoke(
        app, ["replay", "--event", "nope", "--report-dir", str(tmp_path), "--repo", str(repo_root)]
    )
    assert result.exit_code == 2
    assert "not fetched" in result.output


def test_replay_rejects_bad_speed(repo_root: Path, tmp_path: Path) -> None:
    result = runner.invoke(
        app,
        ["replay", "--event", "synthetic-lp-burst", "--speed", "warp", "--repo", str(repo_root)],
    )
    assert result.exit_code != 0


def test_golden_check_matches_committed_file(repo_root: Path) -> None:
    result = runner.invoke(app, ["golden", "--repo", str(repo_root)])
    assert result.exit_code == 0, result.output
    assert "golden matches" in result.output


def test_golden_update_writes_file(repo_root: Path, tmp_path: Path) -> None:
    # A repo copy that lacks the golden file: --update creates it, a plain check then passes.
    root = tmp_path / "repo"
    src = repo_root / "data" / "fixtures" / "seismic" / "chamoli-2021"
    dst = root / "data" / "fixtures" / "seismic" / "chamoli-2021"
    dst.mkdir(parents=True)
    for f in src.iterdir():
        (dst / f.name).write_bytes(f.read_bytes())
    missing = runner.invoke(app, ["golden", "--repo", str(root)])
    assert missing.exit_code == 1
    written = runner.invoke(app, ["golden", "--update", "--repo", str(root)])
    assert written.exit_code == 0, written.output
    assert (root / "tests" / "fixtures" / "golden" / "detector_stub_chamoli-2021.json").exists()
    assert runner.invoke(app, ["golden", "--repo", str(root)]).exit_code == 0


def test_run_seedlink_dry_run_does_not_connect() -> None:
    result = runner.invoke(
        app,
        [
            "run",
            "seedlink",
            "--stream",
            "NK.KKN..BHZ",
            "--server",
            "example.invalid:18000",
            "--dry-run",
        ],
    )
    assert result.exit_code == 0, result.output
    assert "example.invalid:18000" in result.output
    assert "verified_live: False" in result.output


def test_run_detector_on_in_memory_bus_idles_until_deadline() -> None:
    result = runner.invoke(app, ["run", "detector", "--bus", "in_memory", "--max-seconds", "0"])
    assert result.exit_code == 0, result.output
    assert "detector-stub: processed 0" in result.output


def test_run_cap_on_in_memory_bus(repo_root: Path) -> None:
    result = runner.invoke(
        app, ["run", "cap", "--bus", "in_memory", "--max-seconds", "0", "--repo", str(repo_root)]
    )
    assert result.exit_code == 0, result.output
    assert "cap: processed 0" in result.output
    assert "status=Test" in result.output
    assert "not an operational alert system" in result.output


def test_run_cap_stub_flag_uses_cap_stub(repo_root: Path) -> None:
    result = runner.invoke(
        app,
        [
            "run",
            "cap",
            "--cap",
            "stub",
            "--bus",
            "in_memory",
            "--max-seconds",
            "0",
            "--repo",
            str(repo_root),
        ],
    )
    assert result.exit_code == 0, result.output
    assert "cap-stub: processed 0" in result.output
    assert "status=Test" in result.output


def test_run_cap_rejects_an_unknown_kind(repo_root: Path) -> None:
    result = runner.invoke(
        app,
        ["run", "cap", "--cap", "live", "--max-seconds", "0", "--repo", str(repo_root)],
    )
    assert result.exit_code == 1
    assert "xsd" in result.output and "stub" in result.output


def test_unknown_bus_is_rejected() -> None:
    result = runner.invoke(
        app, ["run", "detector", "--bus", "carrier-pigeon", "--max-seconds", "0"]
    )
    assert result.exit_code != 0


def test_the_live_detector_stage_defaults_to_the_stub() -> None:
    """The default stays the stub while validate-discriminator reports an unmet criterion."""
    result = runner.invoke(app, ["run", "detector", "--max-seconds", "0.1"])
    assert result.exit_code == 0
    assert "detector-stub" in result.output or "stub" in result.output
    assert "discriminator-lgbm" not in result.output


def test_the_live_detector_stage_can_mount_the_trained_model() -> None:
    """Gap 56: the replay lane could select the trained detector and the live lane could not."""
    result = runner.invoke(
        app,
        ["run", "detector", "--detector", "discriminator", "--max-seconds", "0.1"],
    )
    assert result.exit_code == 0, result.output
    assert "is_stub=False" in result.output
    assert "discriminator-lgbm" in result.output
    # Mounting a real detector does not make the lane an alert system, and the command says so.
    assert "status=Test" in result.output


def test_an_unknown_detector_is_refused_rather_than_defaulted() -> None:
    result = runner.invoke(app, ["run", "detector", "--detector", "magic", "--max-seconds", "0.1"])
    assert result.exit_code == 1
    assert "unknown detector" in result.output


def test_a_missing_artifact_is_an_error_not_a_silent_fallback(tmp_path: Path) -> None:
    """A lane that says it ran the trained model must have run it."""
    result = runner.invoke(
        app,
        [
            "run",
            "detector",
            "--detector",
            "discriminator",
            "--repo",
            str(tmp_path),
            "--max-seconds",
            "0.1",
        ],
    )
    assert result.exit_code == 1
    assert "no trained discriminator" in result.output
    assert "stub" not in result.output.split("no trained discriminator")[0]


def test_a_stage_that_lost_messages_says_so_and_exits_nonzero(
    capsys: pytest.CaptureFixture[str],
) -> None:
    client = fakeredis.FakeRedis(server=fakeredis.FakeServer())
    bus = RedisStreamsBus(client)
    stage = DetectorStub(DetectorStubConfig(allow_synthetic=True))
    bus.ensure_group(topics.WAVEFORMS, stage.group)
    for chunk in synthetic_chunks(start_utc=T0, n_chunks=5, chunk_seconds=1):
        bus.publish(wrap(chunk, topic=topics.WAVEFORMS, producer="t", stream_time_utc=T0))
    client.xadd(topics.WAVEFORMS, {b"envelope": b"not json"})
    client.xtrim(topics.WAVEFORMS, maxlen=2, approximate=False)
    with pytest.raises(typer.Exit) as stopped:
        _run_stage(stage, bus, max_seconds=0.5)
    assert stopped.value.exit_code == 1
    err = capsys.readouterr().err
    assert "1 message(s) DEAD-LETTERED" in err
    assert "4 message(s) LOST" in err


@pytest.mark.parametrize("command", ["detector", "cap"])
def test_a_second_process_with_its_own_name_leaves_the_first_ones_messages_alone(
    command: str, repo_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Every process was `c0`, so a second one took what the first was still handling."""
    server = fakeredis.FakeServer()
    monkeypatch.setattr(
        cli_stream, "_bus", lambda name: RedisStreamsBus(fakeredis.FakeRedis(server=server))
    )
    first = RedisStreamsBus(fakeredis.FakeRedis(server=server))
    topic = topics.WAVEFORMS if command == "detector" else topics.DETECTIONS
    chunk = next(iter(synthetic_chunks(start_utc=T0, n_chunks=1, chunk_seconds=1)))
    payload = chunk if command == "detector" else _candidate()
    first.ensure_group(topic, command)
    first.publish(wrap(payload, topic=topic, producer="t", stream_time_utc=T0))
    assert len(first.read(topic, command, "c0")) == 1  # the first process is handling it

    run = ["run", command, "--bus", "redis", "--max-seconds", "0.3"]
    run += ["--allow-synthetic"] if command == "detector" else ["--repo", str(repo_root)]
    second = runner.invoke(app, [*run, "--consumer", "c1"])
    assert second.exit_code == 0, second.output
    assert "processed 0" in second.output
    (held,) = first.pending_entries(topic, command)
    assert (held.consumer, held.delivery_count) == ("c0", 1)

    # The default name is the first process's, so a restart recovers its message.
    assert "processed 1" in runner.invoke(app, run).output


def test_a_consumer_needs_a_name() -> None:
    result = runner.invoke(app, ["run", "detector", "--consumer", " ", "--max-seconds", "0"])
    assert result.exit_code == 2


def _candidate() -> DetectionCandidate:
    return DetectionCandidate(
        detection_id="t/NK.KKN..BHZ/1",
        sncl=Sncl(network="NK", station="KKN", location="", channel="BHZ"),
        detector="t",
        detector_version="0",
        window_start_utc=T0,
        window_end_utc=T0,
        detected_at_stream_utc=T0,
        score=1.0,
        threshold=1.0,
        source_location=None,
        is_stub=True,
        input_trace_ids=[],
    )
