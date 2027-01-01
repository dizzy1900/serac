"""The supervisor of the detector stage and of the alert stage."""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable, Iterator
from itertools import pairwise
from pathlib import Path

import pytest
from made_up_bus import serving
from made_up_signal import envelopes
from test_stage_restart import RECORDS, T0, never_died, told
from typer.testing import CliRunner

from serac import cli_stream
from serac.adapters.bus.in_memory import InMemoryBus
from serac.adapters.bus.redis_streams import RedisStreamsBus
from serac.domain import topics
from serac.streaming import supervisor as module
from serac.streaming.supervisor import (
    BLOCKED,
    GAVE_UP,
    REFUSED,
    StageSupervisor,
    read_note,
)

PROGRAM = Path(__file__).with_name("stage_program.py")

DEATHS = {
    # Four detections are due, two of each stream. No record is hit more than four times: after
    # five deliveries that were never finished the runner gives a message up.
    "detector": [
        "after-read:1",
        "before-publish:1",
        "after-publish:1",
        "before-ack:20",
        "after-ack:20",
        "hang-before-publish:1",
        "hang-after-publish:1",
    ],
    "cap": [
        "after-read:1",
        "before-publish:1",
        "after-publish:1",
        "before-ack:1",
        "after-ack:1",
        "hang-before-ack:1",
    ],
}


# ---------------------------------------------------------------- made-up time


class FakeStage:
    pid = 4711

    def __init__(self, world: World, life: Callable[[FakeStage], int | None]) -> None:
        self.world, self.life = world, life
        self.born = world.seconds
        self.beating = True
        self.code: int | None = None
        self.count = 0
        self.closed = False

    @property
    def age(self) -> float:
        return self.world.seconds - self.born

    def beats(self) -> int:
        if self.beating and self.code is None:
            self.count += 1
        return self.count

    def close(self) -> None:
        self.closed = True

    def poll(self) -> int | None:
        if self.code is None:
            self.code = self.life(self)
        return self.code

    def terminate(self) -> None:
        self.code = -15

    def kill(self) -> None:
        self.code = -9


class World:
    def __init__(self, folder: Path, lives: list[Callable[[FakeStage], int | None]]) -> None:
        self.seconds = 0.0
        self.until = 1e6
        self.trouble: Callable[[float], str | None] = lambda _t: None
        self.said: list[str] = []
        self.stages: list[FakeStage] = []
        self.lives = lives
        self.supervisor = StageSupervisor(
            folder / "detector",
            self.start,
            obstacle=lambda: self.trouble(self.seconds),
            say=self.said.append,
            wait=self.wait,
            steady=lambda: self.seconds,
        )

    def wait(self, seconds: float) -> bool:
        self.seconds += seconds
        return self.seconds >= self.until

    def start(self, _despite_clock: bool) -> FakeStage:
        life = self.lives[min(len(self.stages), len(self.lives) - 1)]
        self.stages.append(FakeStage(self, life))
        return self.stages[-1]


def well(_stage: FakeStage) -> None:
    return None


def hangs_after_100_s(stage: FakeStage) -> None:
    stage.beating = stage.age < 100


def test_a_stage_that_gives_no_sign_is_killed_and_started_again(tmp_path: Path) -> None:
    world = World(tmp_path, [hangs_after_100_s, well])
    world.until = 2000
    assert world.supervisor.run() == 0
    assert len(world.stages) == 2 and all(stage.closed for stage in world.stages)
    assert any("the detector stage gives no sign of life" in line for line in world.said)
    assert module.NO_BEAT_S <= world.stages[1].born - 100 < module.NO_BEAT_S + 60


def test_a_stage_that_always_dies_is_given_up_with_growing_pauses(tmp_path: Path) -> None:
    world = World(tmp_path, [lambda _stage: 1])
    assert world.supervisor.run() == GAVE_UP
    born = [stage.born for stage in world.stages]
    pauses = [later - earlier for earlier, later in pairwise(born)]
    assert len(born) == module.TRIES and pauses == sorted(pauses)
    assert pauses[-1] == pytest.approx(module.LONGEST_PAUSE_S, abs=module.CHECK_S)
    note = read_note(tmp_path / "detector")
    assert note is not None and note.state == "gave up"


def test_a_bus_that_is_gone_is_waited_for_and_never_given_up(tmp_path: Path) -> None:
    world = World(tmp_path, [lambda stage: BLOCKED if stage.age > 5 else None])
    world.trouble = lambda t: "the bus does not answer" if 100 < t < 20_000 else None
    world.until = 30_000
    assert world.supervisor.run() == 0
    assert any("waits: the bus does not answer" in line for line in world.said)
    assert not any("GIVES UP" in line for line in world.said)


def test_a_wrong_command_needs_a_person_at_once(tmp_path: Path) -> None:
    world = World(tmp_path, [lambda _stage: REFUSED])
    assert world.supervisor.run() == GAVE_UP and len(world.stages) == 1


def test_the_command_refuses_what_it_could_never_run(tmp_path: Path) -> None:
    for wrong in (["feed"], ["detector", "--bus", "in_memory"], ["cap", "--repo", str(tmp_path)]):
        result = CliRunner().invoke(
            cli_stream.app, ["supervise-stage", *wrong, "--run-dir", str(tmp_path / "run")]
        )
        assert result.exit_code in (2, REFUSED), result.output
    assert not (tmp_path / "run").exists()


# ---------------------------------------------------------------- real programs


@pytest.fixture
def programs() -> Iterator[list[subprocess.Popen[bytes]]]:
    running: list[subprocess.Popen[bytes]] = []
    yield running
    for program in running:
        if program.poll() is None:
            program.terminate()  # the supervisor ends its stage
            try:
                program.wait(timeout=30)
            except subprocess.TimeoutExpired:
                program.kill()
        program.wait()


def _until(what: Callable[[], bool], log: Path, seconds: float = 300.0) -> None:
    end = time.monotonic() + seconds
    while not what():
        assert time.monotonic() < end, f"waited too long\n{log.read_text()[-3000:]}"
        time.sleep(0.5)


def test_killed_and_hung_at_every_step_each_alert_is_sent_once(
    tmp_path: Path,
    repo_root: Path,
    monkeypatch: pytest.MonkeyPatch,
    programs: list[subprocess.Popen[bytes]],
) -> None:
    """Real processes, SIGKILL and SIGSTOP, both stages."""
    expected = never_died(InMemoryBus, repo_root)
    log = tmp_path / "log"
    with tempfile.TemporaryDirectory(dir="/tmp") as short, serving(f"{short}/bus") as url:
        monkeypatch.setenv("SERAC_REDIS_URL", url)
        bus = RedisStreamsBus.from_url(url, timeout_s=30)
        for envelope in envelopes(T0, RECORDS):
            bus.publish(envelope)
        for stage, deaths in DEATHS.items():
            (tmp_path / f"deaths-{stage}").write_text("\n".join(deaths))
            with log.open("ab") as out:
                command = [sys.executable, str(PROGRAM), "supervise", stage, str(tmp_path)]
                programs.append(subprocess.Popen(command, stdout=out, stderr=out, cwd=repo_root))

        def done() -> bool:
            return (
                not any((tmp_path / f"deaths-{s}").read_text() for s in DEATHS)
                and bus.unfinished(topics.WAVEFORMS, "detector") == 0
                and bus.unfinished(topics.DETECTIONS, "cap") == 0
            )

        _until(done, log)
        time.sleep(3)  # whatever would come twice has had time to
        assert told(bus) == expected, log.read_text()[-3000:]
        assert not bus.dead_letters(topics.WAVEFORMS) and not bus.dead_letters(topics.DETECTIONS)
        said = log.read_text()
        steps = [death for deaths in DEATHS.values() for death in deaths]
        hangs = sum(death.startswith("hang") for death in steps)
        assert said.count("ended with signal 9") == len(steps) - hangs
        assert said.count("gives no sign of life") == hangs
        assert "GIVES UP" not in said

        # The supervisor itself is killed: its stage must not go on without one.
        first = programs[0]
        note = read_note(tmp_path / "detector")
        assert note is not None and note.pid
        first.kill()
        first.wait()

        def gone() -> bool:
            try:
                os.kill(note.pid, 0)
            except ProcessLookupError:
                return True
            return False

        _until(gone, log, 60.0)
        programs[1].send_signal(signal.SIGTERM)
        assert programs[1].wait(timeout=60) == 0
        stopped = read_note(tmp_path / "cap")
        assert stopped is not None and stopped.state == "stopped"
