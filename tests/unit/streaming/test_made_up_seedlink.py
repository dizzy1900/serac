"""The made-up SeedLink server of the rehearsal, and the script that measures it. No socket here."""

from __future__ import annotations

import importlib.util
import io
import re
from datetime import UTC, datetime
from pathlib import Path
from types import ModuleType

import made_up_seedlink as made_up
import pytest
from obspy import read

NOW = datetime(2027, 1, 7, 20, tzinfo=UTC).timestamp()


def asked(*lines: str, slow: int = 1) -> made_up.Talk:
    talk = made_up.Talk(made_up.streams(slow), 10.0, NOW)
    for line in lines:
        assert talk.answer(line) == b"OK\r\n", line
    return talk


def test_it_has_the_streams_of_the_trial_and_answers_on_this_computer_only(
    repo_root: Path,
) -> None:
    script = (repo_root / "scripts" / "chain_trial.sh").read_text(encoding="utf-8")
    loop = script.split("for key in ")[1].split("; do")[0].replace("\\\n", " ").split()
    assert set(made_up.RATES) == set(loop)
    assert made_up.HOST == "127.0.0.1"


@pytest.mark.parametrize("slow", [1, 2])
def test_each_record_is_one_packet_and_the_next_one_fits_on(slow: int) -> None:
    for made in made_up.streams(slow).values():
        first = int(NOW // made.length_s)
        one, two = (read(io.BytesIO(made.record(n)))[0].stats for n in (first, first + 1))
        assert f"{one.network}.{one.station}.{one.location}.{one.channel}" == made.key
        assert abs(two.starttime - one.endtime - one.delta) < 0.01 * one.delta
        assert made.record(first) == made.record(first)


def test_a_record_comes_after_its_last_sample_and_once() -> None:
    talk = asked("STATION KKN NK", "SELECT BHZ", "DATA")
    assert talk.ready(NOW) == []
    got = [p for second in range(1, 61) for p in talk.ready(NOW + second)]
    assert len(got) == 6 and len(set(got)) == 6
    assert all(re.match(rb"SL[0-9A-F]{6}", p) and len(p) == 520 for p in got)


def test_it_goes_on_by_time_and_by_number() -> None:
    length = made_up.streams()["NK", "KKN"].length_s
    by_time = asked("STATION KKN NK", "SELECT BHZ", "TIME 2027,1,7,19,50,0")
    assert by_time.next["NK", "KKN"] == (NOW - 600) // length
    number = (int(NOW // length) - 30) % 0x1000000
    by_number = asked("STATION KKN NK", "SELECT BHZ", f"DATA {number:#x}")
    assert by_number.next["NK", "KKN"] == NOW // length - 30


def test_it_refuses_what_it_does_not_have() -> None:
    talk = made_up.Talk(made_up.streams(), 10.0, NOW)
    assert talk.answer("STATION XXX NK") == b"ERROR\r\n" == talk.answer("SELECT BHZ")
    assert talk.answer("STATION KKN NK") == b"OK\r\n"
    assert talk.answer("SELECT HHZ") == b"ERROR\r\n"


@pytest.fixture
def measure(repo_root: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "chain_rehearsal", repo_root / "scripts" / "chain_rehearsal.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_estimate_multiplies_the_growth_after_the_first_half_hour(
    measure: ModuleType, tmp_path: Path
) -> None:
    path = tmp_path / "run.csv"
    lines = [f"utc,{measure.RECORDS},trial,records.csv"]
    for minute in range(0, 181):
        memory = 999_000_000 if minute < 30 else 100_000_000 + minute * 60 * 300
        when = f"2027-01-02T{minute // 60:02d}:{minute % 60:02d}:00Z"
        lines.append(f"{when},{minute * 60},{'' if minute == 90 else memory},{minute * 60 * 100}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    table = measure.table(path)
    assert "151 samples over 2.50 h" in table and "3600 records an hour" in table
    four_days = 29_327 / 13_800 * 96 * 3600
    assert f"| 300 | {300 * four_days / 1e6:.0f} |" in table.split("`trial`")[1].split("\n")[0]
    assert f"| 100 | {100 * four_days / 1e6:.0f} |" in table.split("`records.csv`")[1]
    assert "31 samples over 0.50 h" in measure.table(path, 30, 60)
    with pytest.raises(SystemExit, match="not enough"):
        measure.table(path, 179)


def test_the_table_of_the_harms_tells_before_from_again(
    measure: ModuleType, tmp_path: Path
) -> None:
    path = tmp_path / "harms.csv"
    said = [(51, "listening"), (111, "listening"), (295, "nobody_is_listening"), (591, "listening")]
    path.write_text(
        "harm,ended_s,answer_s,condition\n"
        + "".join(f"cut,420,{at},{condition}\n" for at, condition in said)
        + "emptied,2,35,partly_blind\n",
        encoding="utf-8",
    )
    table = measure.harms(path)
    assert "| cut | 420 | 111 | 295 | 591 |" in table
    assert "| emptied | 2 | none | 35 | none |" in table


def test_a_stage_of_another_trial_is_not_measured(
    measure: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    mine, other = tmp_path / "mine", tmp_path / "other"
    python = "/x/bin/python3 -m serac.cli_stream"
    processes = [
        f"10 1 {python} supervise-stage detector --run-dir {mine} --",
        f"11 10 {python} run detector --bus redis",
        f"20 1 {python} supervise-stage detector --run-dir {other} --",
        f"21 20 {python} run detector --bus redis",
        f"31 1 {python} run cap --bus redis",
        "40 1",
    ]
    monkeypatch.setattr(measure, "_said", lambda *c: "\n".join(processes) if c[0] == "ps" else "")
    monkeypatch.setattr(measure, "_memory", lambda: {10: 1, 11: 2, 20: 3, 21: 4, 31: 5})
    line = measure.look(mine, "1", tmp_path)
    assert (line["supervise_detector"], line["detector"], line["cap"]) == (1, 2, "")
