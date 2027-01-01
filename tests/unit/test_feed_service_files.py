"""The files that run the live chain as services: their form, and that they fit the commands.

None was ever installed or started. What can be checked without that is checked here: that every
option exists, that the exit codes are those of the program, and that nothing stops in silence.
"""

from __future__ import annotations

import configparser
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
import typer
import yaml

from serac.adapters.seismic import feed_numbers as n
from serac.cli import app
from serac.streaming.life_numbers import GOOD_FOR_S
from serac.streaming.supervisor import GAVE_UP, REFUSED

ROOT = Path(__file__).resolve().parents[2]
SYSTEMD = ROOT / "infra" / "systemd"
COMPOSE = ROOT / "infra" / "docker" / "compose.feed.yaml"
UNITS = sorted([*SYSTEMD.glob("*.service"), *SYSTEMD.glob("*.timer")])


def unit(name: str) -> configparser.ConfigParser:
    parser = configparser.ConfigParser(interpolation=None, strict=True)
    parser.optionxform = str  # type: ignore[assignment, method-assign]
    parser.read_string((SYSTEMD / name).read_text(encoding="utf-8"))
    return parser


def environment() -> dict[str, str]:
    lines = (SYSTEMD / "feed.env.example").read_text(encoding="utf-8").splitlines()
    return dict(line.split("=", 1) for line in lines if line and not line.startswith("#"))


def parse(words: list[str]) -> dict[str, object]:
    """Parse a command line of `serac` as the program would, without running it."""
    command: Any = typer.main.get_command(app)
    context = command.make_context("serac", ["stream"], resilient_parsing=True)
    while hasattr(command, "get_command"):
        found = command.get_command(context, words[0])
        assert found is not None, words
        command, words = found, words[1:]
    return dict(command.make_context("serac", list(words)).params)


def exec_start(name: str) -> list[str]:
    words: list[str] = []
    for word in shlex.split(unit(name)["Service"]["ExecStart"]):
        words += shlex.split(environment()[word[1:]]) if word.startswith("$") else [word]
    assert words[0] == "/opt/serac/.venv/bin/serac"
    return words[1:]


@pytest.mark.parametrize("path", UNITS, ids=lambda p: p.name)
def test_a_unit_has_the_form_of_one_and_says_it_was_never_installed(path: Path) -> None:
    parser = unit(path.name)
    known = {"Unit", "Service", "Install", "Timer"}
    assert set(parser.sections()) <= known and "Unit" in parser
    for section in parser.sections():
        for key in parser[section]:
            assert re.fullmatch(r"[A-Z][A-Za-z]+", key), key
    assert re.search("never installed or started", path.read_text(encoding="utf-8"), re.I)
    for name in re.findall(r"[\w@%-]+\.(?:service|timer)", path.read_text(encoding="utf-8")):
        plain = re.sub(r"@.*\.", "@.", name)
        assert (SYSTEMD / plain).exists(), name


def test_the_service_starts_a_command_that_exists_and_stops_only_for_a_person() -> None:
    options = parse(exec_start("serac-feed.service"))
    assert str(options["state"]) == "/var/lib/serac/feed.sqlite"
    assert options["bus"] == "redis"
    service = unit("serac-feed.service")
    assert service["Service"]["Restart"] == "always"
    assert service["Unit"]["StartLimitIntervalSec"] == "0", "else systemd gives up in silence"
    stops = {int(x) for x in service["Service"]["RestartPreventExitStatus"].split()}
    assert stops == {REFUSED, GAVE_UP}
    assert "OnFailure" in service["Unit"]
    assert int(service["Service"]["WatchdogSec"]) >= 2 * n.STOP_S + 3 * n.CHECK_S
    assert int(service["Service"]["TimeoutStopSec"]) >= 2 * n.STOP_S + n.CHECK_S


def test_the_check_asks_the_same_file_and_goes_on_after_a_failure() -> None:
    asked = parse(exec_start("serac-feed-check.service"))
    assert asked["state"] == parse(exec_start("serac-feed.service"))["state"]
    assert "OnFailure" in unit("serac-feed-check.service")["Unit"]
    timer = unit("serac-feed-check.timer")["Timer"]
    assert "OnCalendar" in timer and not any("Active" in key for key in timer)


@pytest.mark.parametrize("stage", ["detector", "cap"])
def test_a_stage_service_starts_its_stage_and_stops_only_for_a_person(stage: str) -> None:
    name = f"serac-{stage}.service"
    options = parse(exec_start(name))
    assert options["stage"] == stage and options["bus"] == "redis"
    assert str(options["run_dir"]) == "/var/lib/serac"
    if stage == "cap":
        assert str(options["repo"]) == "/opt/serac", "that is where the schema of a message lies"
    service, feed = unit(name), unit("serac-feed.service")
    for key in ("Type", "User", "Restart", "RestartPreventExitStatus", "KillMode", "WatchdogSec"):
        assert service["Service"][key] == feed["Service"][key], key
    assert service["Unit"]["StartLimitIntervalSec"] == "0"
    assert "OnFailure" in service["Unit"]


def test_the_chain_is_asked_for_every_stream_of_the_feed_and_the_answer_is_kept() -> None:
    asked = parse(exec_start("serac-chain-check.service"))
    assert asked["stream"] == parse(exec_start("serac-feed.service"))["stream"]
    assert str(asked["write"]) == "/var/lib/serac/chain-state.json"
    service = unit("serac-chain-check.service")
    assert "OnFailure" in service["Unit"]
    assert int(service["Service"]["TimeoutStartSec"]) > 60 + 3 * n.CHECK_S, "it watches for 60 s"
    timer = unit("serac-chain-check.timer")["Timer"]
    assert timer["Unit"] == "serac-chain-check.service"
    every = int(re.fullmatch(r"\*:\*:00/(\d+)", timer["OnCalendar"]).group(1))  # type: ignore[union-attr]
    assert every < GOOD_FOR_S, "else the file is out of date in the good case, too"


def test_systemd_accepts_the_units(tmp_path: Path) -> None:
    analyze = shutil.which("systemd-analyze")
    if analyze is None:
        pytest.skip("systemd-analyze is not here: this computer has no systemd")
    for path in UNITS:
        text = path.read_text(encoding="utf-8")
        # serac is not installed here, so its program is stood in for by one that is.
        text = text.replace("/opt/serac/.venv/bin/serac", sys.executable)
        (tmp_path / path.name).write_text(text, encoding="utf-8")
    units = [str(tmp_path / p.name) for p in UNITS if "@" not in p.name]
    done = subprocess.run(
        [analyze, "verify", "--man=no", *units],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    complaints = [line for line in done.stderr.splitlines() if "serac-" in line]
    assert done.returncode == 0 and not complaints, done.stderr


def test_the_compose_file_starts_and_asks_the_same_feed() -> None:
    services = yaml.safe_load(COMPOSE.read_text(encoding="utf-8"))["services"]
    feed = services["feed"]
    state = parse(feed["command"])["state"]
    assert feed["healthcheck"]["test"][:2] == ["CMD", "serac"]
    assert parse(feed["healthcheck"]["test"][2:])["state"] == state
    folder = str(Path(str(state)).parent)
    assert any(v.endswith(f":{folder}") for v in feed["volumes"])
    dockerfile = (ROOT / "infra" / "docker" / "Dockerfile").read_text(encoding="utf-8")
    assert re.search(rf"install .*--owner=serac.* {folder}\n", dockerfile)
    for service in services.values():
        assert service["restart"] == "unless-stopped"
        assert "max-size" in service["logging"]["options"], "a log must not fill the disk"
