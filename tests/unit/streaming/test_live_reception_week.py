"""`scripts/live_reception.py run` and `week`, on made-up times whose answers are known by hand."""

from __future__ import annotations

import csv
import importlib.util
import json
import logging
import math
import threading
import time
from collections.abc import Callable
from pathlib import Path
from types import ModuleType
from typing import Any

import numpy as np
import pytest

START = 1_800_000_000  # 08:00 UTC
SECONDS = 20_000
A, B = "a.invalid:18000", "b.invalid:18000"
STREAMS = [[A, "XX.ONE..HHZ"], [A, "XX.TWO..HHZ"], [B, "XX.FAR..HHZ"]]
Row = list[object]


@pytest.fixture
def script(repo_root: Path, monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "live_reception_week", repo_root / "scripts" / "live_reception.py"
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "SERVERS", {A: ["XX.ONE..HHZ", "XX.TWO..HHZ"], B: ["XX.FAR..HHZ"]})
    monkeypatch.setattr(module, "EARTHSCOPE", A)
    monkeypatch.setattr(module, "MAIN", ("XX.ONE..HHZ", "XX.TWO..HHZ"))
    monkeypatch.setattr(module, "WEEK_GROUPS", {"two": ("XX.ONE..HHZ", "XX.TWO..HHZ")})
    monkeypatch.setattr(module, "LONGEST_WAIT_S", {"HHZ": 600})
    return module


def record(number: int, into: float, late: float = 5) -> Row:
    """Ten seconds at 1 Hz that begin `into` seconds after the start, `late` after their last."""
    return ["r", START + into + 9 + late, number, START + into, 10, 1]


def usual(seconds: int = SECONDS) -> list[Row]:
    rows = [record(n, x) for x in range(0, seconds - 20, 10) for n in range(3)]
    rows += [["open", START + 1, 0], ["open", START + 1, 1], ["clock", START + 1, "+0.001", "0.01"]]
    return [*rows, ["end", START + seconds, "the time is over", 1.0]]


def without(rows: list[Row], a: float, b: float, *numbers: int) -> list[Row]:
    """No record of these streams arrived between two times."""
    return [
        r
        for r in rows
        if not (r[0] == "r" and r[2] in numbers and a <= float(str(r[1])) - START < b)
    ]


Sum = Callable[[list[Row]], dict[str, Any]]


@pytest.fixture
def summed(script: ModuleType, tmp_path: Path) -> Sum:
    def go(rows: list[Row], tail: str = "", in_order: bool = True) -> dict[str, Any]:
        if in_order:
            rows = sorted(rows, key=lambda r: float(str(r[1])))
        plan = json.dumps({"seconds": SECONDS, "streams": STREAMS}).replace('"', "'")
        log = tmp_path / "log.csv"
        with log.open("w", newline="") as file:
            file.write(script.FIRST_LINE + "\n")
            csv.writer(file, lineterminator="\n").writerows([["run", START, plan], *rows])
            file.write(tail)
        script.sum_week(log, tmp_path / "out")
        found: dict[str, Any] = json.loads((tmp_path / "out" / "summary.json").read_text())
        return found

    return go


def one(found: dict[str, Any], key: str = "XX.ONE..HHZ", server: str = A) -> dict[str, Any]:
    stream: dict[str, Any] = found["streams"][f"{key} from {server}"]
    return stream


def test_an_undisturbed_log(summed: Sum) -> None:
    found = summed(usual())
    stream = one(found)
    assert stream["delay_of_a_record_s"] == {"p50": 5.0, "p90": 5.0, "p99": 5.0}
    assert stream["wait_for_a_sample_s"]["p50"] == 9.5
    assert stream["seconds_not_within_the_longest_wait"] == 0
    assert stream["share_of_time_at_most_60_s"] == 1.0
    assert stream["live"]["live"] and stream["live"]["provisional"]
    assert found["live"] == ["XX.ONE..HHZ", "XX.TWO..HHZ"] == found["within_15_s"]
    assert not found["counts_as_a_week"] and found["share_ours_or_unclear"] == {A: 0.0, B: 0.0}
    assert found["breaks_of_the_connection"] == {A: [], B: []}
    assert found["unreadable_lines"] == 0


def test_a_break_of_the_server_costs_time_but_makes_nothing_late(summed: Sum) -> None:
    """A is away from 6000 to 7000 and then sends all of it. B goes on."""
    rows = without(usual(), 6000, 7000, 0, 1)
    rows += [["lost", START + 6120, 0, "silent"], ["open", START + 6990, 0]]
    rows += [
        ["r", START + 7001, n, START + x, 10, 1] for x in range(5990, 6980, 10) for n in (0, 1)
    ]
    found = summed(rows)
    stream = one(found)
    (each,) = found["breaks_of_the_connection"][A]
    assert each["whose"] == "the server's" and 985 <= each["seconds"] <= 1000
    assert found["breaks_of_the_connection"][B] == []
    assert stream["wait_for_a_sample_s"]["p99"] == 14.0
    assert stream["delay_of_a_record_s"]["p99"] == 5.0
    assert stream["records_asked_again"] >= 98
    assert stream["asked_again_and_later_than_the_margin"] == 0
    assert stream["breaks_of_the_station"]["number"] == 0, "it is the connection's"
    # But a detector had nothing for all of it.
    window = SECONDS - 600
    assert stream["share_of_time_at_most_60_s"] == pytest.approx(1 - 940 / window, abs=0.002)
    assert stream["live"]["share_of_moments_covered"] == pytest.approx(1 - 940 / window, abs=0.01)
    assert found["share_ours_or_unclear"][A] == 0.0


def crashed(usual_rows: list[Row], tail: list[Row]) -> list[Row]:
    rows = without(usual_rows, 6000, 9000, 0, 1, 2)
    rows += [["resume", START + 8990, START + 5999, 0, "x"], *tail]
    return [*rows, ["clock", START + 8991, "+0.001", "0.01"]]


def test_a_crash_of_ours_is_blamed_on_nobody(summed: Sum) -> None:
    rows = crashed(usual(), [["open", START + 8995, 0], ["open", START + 8995, 1]])
    found = summed(rows)
    for key, server in (("XX.ONE..HHZ", A), ("XX.FAR..HHZ", B)):
        stream = one(found, key, server)
        assert stream["share_of_time_at_most_60_s"] == 1.0
        assert stream["live"]["share_of_moments_covered"] == 1.0
        assert stream["seconds_not_within_the_longest_wait"] == 0
        assert stream["wait_for_a_sample_s"]["p99"] == 14.0
        assert stream["breaks_of_the_station"]["number"] == 0
        assert stream["records_asked_again"] == 0, "a new program asks for nothing older"
        assert [b["whose"] for b in found["breaks_of_the_connection"][server]] == ["ours"]
    assert found["interruptions_of_the_program"] == 1
    assert found["share_ours_or_unclear"][A] == pytest.approx(3300 / 19_400, abs=0.001)


def test_a_dead_line_is_ours_and_a_long_pause_after_it_too(summed: Sum) -> None:
    rows = without(without(usual(), 6000, 6500, 0, 1, 2), 6500, 6800, 0, 1)
    rows += [["lost", START + 6121, 0, "x"], ["lost", START + 6122, 1, "x"]]
    rows += [["open", START + 6500, 1], ["open", START + 6799, 0]]
    found = summed(rows)
    assert [b["whose"] for b in found["breaks_of_the_connection"][A]] == ["ours"]
    assert one(found)["share_of_time_at_most_60_s"] == 1.0
    assert one(found)["live"]["live"]


def test_a_break_that_nobody_can_place_is_unclear(summed: Sum) -> None:
    """B has been dead since the beginning, so its silence says nothing about our line."""
    rows = without(without(usual(), 0, SECONDS, 2), 6000, 6500, 0, 1)
    rows += [["lost", START + 6121, 0, "x"], ["open", START + 6499, 0]]
    found = summed(rows)
    assert [b["whose"] for b in found["breaks_of_the_connection"][A]] == ["unclear"]
    assert found["share_unclear"][A] == pytest.approx(800 / 19_400, abs=0.002)
    assert [b["whose"] for b in found["breaks_of_the_connection"][B]] == ["the server's"]
    # An answer of the time server shows that our line worked.
    found = summed([*rows, ["clock", START + 6125, "+0.001", "0.01"]])
    assert [b["whose"] for b in found["breaks_of_the_connection"][A]] == ["the server's"]
    assert found["share_unclear"] == {A: 0.0, B: 0.0}


@pytest.mark.parametrize("by", [3600.0, -3600.0, 40.0])
def test_a_clock_that_jumps_and_comes_back_spoils_no_figure(summed: Sum, by: float) -> None:
    rows: list[Row] = []
    for r in sorted(usual(), key=lambda r: float(str(r[1]))):
        at = float(str(r[1]))
        if at < START + 6000 or at >= START + 6900:
            rows.append(r)
            continue
        if not any(x[0] == "jump" for x in rows):
            rows.append(["jump", START + 6000 + by, START + 5999, by])
            rows.append(["clock", START + 6001 + by, f"{-by:+.3f}", "0.01"])
        rows.append([r[0], at + by, *r[2:]])
    back = next(i for i, r in enumerate(rows) if r[1] == START + 6904)
    rows[back:back] = [
        ["jump", START + 6900, START + 6899 + by, -by],
        ["clock", START + 6901, "+0.001", "0.01"],
    ]
    found = summed(rows, in_order=False)  # type: ignore[call-arg]
    stream = one(found)
    assert found["stretches_with_a_wrong_clock"] == 1
    assert stream["delay_of_a_record_s"] == {"p50": 5.0, "p90": 5.0, "p99": 5.0}
    assert stream["wait_for_a_sample_s"]["p99"] == 14.0
    assert stream["share_of_time_at_most_60_s"] == 1.0 and stream["live"]["live"]
    assert stream["records_ending_in_the_future"] == 0
    assert found["share_ours_or_unclear"][A] == pytest.approx(1200 / 19_400, abs=0.002)


def test_half_lines_and_nonsense_are_counted_and_stop_nothing(summed: Sum) -> None:
    whole = summed(usual())
    found = summed(usual(), tail="\0\0\0\nr,17999\nr,1,99,1,1,1\nhello\nr,1800019999.0,0,18000")  # type: ignore[call-arg]
    assert found["unreadable_lines"] == 5
    assert one(found) == one(whole)


def test_a_hole_of_one_second_spoils_the_minute_before_it(script: ModuleType) -> None:
    arrived = np.arange(1000.0) + 10
    assert script.covered(arrived)[: 1000 - 59].all()
    arrived[500] = np.inf
    bad = np.flatnonzero(~script.covered(arrived)[: 1000 - 59])
    assert (bad[0], bad[-1], len(bad)) == (441, 500, 60)
    arrived[500] = 500 + 60  # for a moment at 441, in time only until 561
    assert script.covered(arrived)[: 1000 - 59].all()
    arrived[500] = 500 + 62
    assert np.flatnonzero(~script.covered(arrived)[: 1000 - 59]).tolist() == [441]


def test_live_takes_all_but_one_day(script: ModuleType) -> None:
    day = 86_400
    good, counts = np.ones(7 * day, dtype=bool), np.ones(7 * day, dtype=bool)
    good[:8000] = False
    assert script.is_live(good, counts)["live"] and not script.is_live(good, counts)["provisional"]
    good[day : day + 8000] = False
    assert not script.is_live(good, counts)["live"]
    counts[: 2 * day] = False
    assert script.is_live(good, counts)["live"], "time that is ours counts neither way"


def test_an_hour_of_the_day_needs_four_days(script: ModuleType) -> None:
    n = 5 * 86_400
    wait, counts = np.full(n, 7.0), np.ones(n, dtype=bool)
    begin = START - START % 86_400
    counts[: 2 * 86_400][(np.arange(2 * 86_400) // 3600) % 24 == 3] = False
    hours = script.by_hour_of_day(wait, counts, begin, counts, wait)
    assert [h["hour_utc"] for h in hours if "wait_p90_s" not in h] == [3]
    assert hours[4]["wait_p90_s"] == 7.0 and hours[4]["at_most_20_s"] == 1.0


def with_a_step_back(rows: list[Row], stray: bool) -> list[Row]:
    """The clock is an hour behind from 6000 to 6010. One record is written before that is seen."""
    out: list[Row] = []
    for r in sorted(without(rows, 6000, 6020, 0, 1, 2), key=lambda r: float(str(r[1]))):
        if float(str(r[1])) >= START + 6010 and not any(x[0] == "jump" for x in out):
            if stray:
                out.append(["r", START + 2400.5, 0, START + 5995, 10, 1])
            out += [
                ["jump", START + 2401, START + 6000, -3600],
                ["clock", START + 2402, "+3600.0", "0.01"],
                ["jump", START + 6010, START + 2409, 3600],
                ["clock", START + 6011, "+0.001", "0.01"],
            ]
        out.append(r)
    return out


def test_a_record_written_before_a_jump_is_noticed_hides_nothing(summed: Sum) -> None:
    rows = without(usual(), 3000, 5000, 0)
    found = [one(summed(with_a_step_back(rows, x), in_order=False)) for x in (False, True)]  # type: ignore[call-arg]
    assert found[0] == found[1]
    assert found[1]["breaks_of_the_station"]["number"] == 1
    assert found[1]["share_of_time_at_most_60_s"] < 0.91


def test_a_new_start_whose_clock_nobody_checked_is_not_trusted(summed: Sum) -> None:
    rows = [r for r in crashed(usual(), []) if r[0] != "clock" or r[1] == START + 1]
    found = summed([*rows, ["clock", START + 8992, "", ""]])
    assert found["stretches_with_a_wrong_clock"] == 1
    assert one(found)["wait_for_a_sample_s"]["p99"] == 14.0
    assert found["window_s"] == 5999 - 600, "it ends with the last time that can be trusted"


def test_a_line_that_died_is_not_cleared_by_what_came_later(summed: Sum) -> None:
    """B was dead before. The time server was silent at first and answered when A was still away."""
    rows = without(without(usual(), 0, 7000, 2), 6000, 7100, 0, 1)
    rows += [["lost", START + 6121, 0, "x"], ["open", START + 7099, 0]]
    rows += [["clock", START + 6125, "", ""], ["clock", START + 7050, "+0.001", "0.01"]]
    found = summed(rows)
    assert [b["whose"] for b in found["breaks_of_the_connection"][A]] == ["unclear"]
    assert one(found)["share_of_time_at_most_60_s"] == 1.0


def test_two_dead_servers_are_no_dead_line_if_the_time_server_answers(summed: Sum) -> None:
    rows = without(without(usual(), 6000, 12_000, 2), 6400, 9000, 0, 1)
    rows += [["lost", START + 6521, 0, "x"], ["open", START + 8999, 0]]
    rows += [["lost", START + 6121, 1, "x"], ["open", START + 11_999, 1]]
    found = summed([*rows, ["clock", START + 6525, "+0.001", "0.01"]])
    assert [b["whose"] for b in found["breaks_of_the_connection"][A]] == ["the server's"]
    assert one(found)["share_of_time_at_most_60_s"] < 0.9 and not one(found)["live"]["live"]


def test_stalls_are_ours_but_no_breaks_of_a_connection(summed: Sum) -> None:
    rows = [
        *usual(),
        *(["stall", START + x + 7, START + x, 6.0] for x in range(1000, 19_000, 1000)),
    ]
    found = summed(rows)
    assert found["breaks_of_the_connection"] == {A: [], B: []}
    assert found["share_ours_or_unclear"][A] == pytest.approx(18 * 307 / 19_400, abs=0.002)
    # In the same second the clock jumped far ahead: the row's own time says nothing.
    found = summed([*usual(), ["stall", START + 9060, START + 4000, 60.0]])
    assert found["share_ours_or_unclear"][A] == pytest.approx(361 / 19_400, abs=0.002)


def test_the_15_s_must_hold_on_all_but_one_day(
    script: ModuleType, summed: Sum, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Days of 4,000 s. Of two of them little counts, but that is late."""
    monkeypatch.setattr(script, "DAY_S", 4000)
    slow = lambda x: 4600 <= x < 5000 or 8600 <= x < 9400  # noqa: E731
    rows = [r for r in usual() if not (r[0] == "r" and r[2] == 0)]
    rows += [record(0, x, 30 if slow(x) else 5) for x in range(0, SECONDS - 20, 10)]
    rows = without(rows, 5700, 8500, 0, 1)
    rows += [["lost", START + 5800, 0, "x"], ["open", START + 8499, 0]]
    found = summed(rows)
    assert one(found)["wait_for_a_sample_s"]["p90"] <= 15
    assert found["within_15_s"] == ["XX.TWO..HHZ"]


# ---------------------------------------------------------------- writing


@pytest.mark.parametrize("content", ["a note", '{"a": 1}', "one\ntwo\nthree without an end"])
def test_a_foreign_file_is_left_as_it_is(script: ModuleType, tmp_path: Path, content: str) -> None:
    path = tmp_path / "note"
    path.write_text(content)
    with pytest.raises(SystemExit, match="not a log"):
        script.Log(path)
    assert path.read_text() == content


def test_a_long_tail_of_zeros_is_cut(script: ModuleType, tmp_path: Path) -> None:
    path = tmp_path / "log.csv"
    whole = script.FIRST_LINE + "\nrun,5.000,{}\nbeat,6.000\n"
    path.write_bytes(whole.encode() + b"\0" * 200_000)
    log = script.Log(path)
    assert (log.cut, log.last_at, log.new) == (200_000, 6.0, False)
    log.flush()
    assert path.read_text() == whole


def test_a_log_opened_again_loses_only_its_half_line(script: ModuleType, tmp_path: Path) -> None:
    path = tmp_path / "log.csv"
    log = script.Log(path)
    log.write("run", 5.0, json.dumps({"seconds": 9}).replace('"', "'"))
    log.write("lost", 6.0, 0, 'a "reason",\nwith all')
    with pytest.raises(SystemExit, match="another program"):
        script.Log(path)
    log.flush()
    log._file.close()
    with path.open("ab") as file:
        file.write(b"r,7.000,1,3.0")
    again = script.Log(path)
    assert not again.new and again.cut == 13 and again.last_at == 6.0
    assert script.read_plan(again.first_rows[1]) == (5.0, {"seconds": 9})
    again.write("resume", 8.0)
    again.flush()
    rows = list(csv.reader(path.read_text().splitlines()))
    assert rows[2:] == [["lost", "6.000", "0", "a 'reason', with all"], ["resume", "8.000"]]
    other = tmp_path / "other.csv"
    other.write_text("kind,at\nrun_start,5\n")
    with pytest.raises(SystemExit, match="not a log"):
        script.Log(other)
    empty = tmp_path / "empty.csv"
    empty.write_text(script.FIRST_LINE + "\nrun,5.0")
    assert script.Log(empty).new, "a crash before the plan was whole"


class _LeftError(Exception):
    pass


@pytest.fixture
def quick(script: ModuleType, monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    """No server, no time server, and a made-up time that runs a thousand times faster."""
    base, real = 1_800_000_000.0, time.monotonic()

    def fast() -> float:
        return (time.monotonic() - real) * 1000

    logs: list[Any] = []

    class Kept(script.Log):  # type: ignore[name-defined, misc]
        def __init__(self, path: Path) -> None:
            for old in logs:
                old._file.close()
            super().__init__(path)
            logs.append(self)

    def leave(_code: int) -> None:
        logs[-1]._file.close()  # as the end of a real process does
        raise _LeftError

    clock = {"wrong": 0.0}
    fake = type("T", (), {k: staticmethod(getattr(time, k)) for k in ("process_time",)})
    fake.time = staticmethod(lambda: base + fast() + clock["wrong"])  # type: ignore[attr-defined]
    fake.sleep = staticmethod(lambda s: time.sleep(s / 1000))  # type: ignore[attr-defined]
    monkeypatch.setattr(script, "time", fake)
    monkeypatch.setattr(script, "steady", fast)
    monkeypatch.setattr(script, "Log", Kept)
    monkeypatch.setattr(script, "STALL_S", math.inf)  # a busy test machine stalls at this speed
    monkeypatch.setattr(script, "JUMP_S", 1800.0)
    monkeypatch.setattr(script, "read_time_server", lambda: ("+0.001", "0.010"))
    monkeypatch.setattr(script, "listen", lambda *_: None)
    monkeypatch.setattr(script.os, "_exit", leave)
    monkeypatch.setattr(script.signal, "signal", lambda *_: None)
    script.clock = clock  # type: ignore[attr-defined]
    # `run` takes these over for a whole process. Here other tests come after it.
    for name in ("obspy.clients.seedlink", "serac.adapters.seismic.seedlink"):
        logger = logging.getLogger(name)
        monkeypatch.setattr(logger, "handlers", [])
        monkeypatch.setattr(logger, "propagate", logger.propagate)
        monkeypatch.setattr(logger, "level", logger.level)
    return script


def rows_of(path: Path) -> list[list[str]]:
    return list(csv.reader(path.read_text().splitlines()))[1:]


def test_a_run_ends_by_itself_and_goes_on_after_a_crash(
    quick: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    out = tmp_path / "log.csv"
    disk = quick.shutil.disk_usage(tmp_path)
    monkeypatch.setattr(quick.shutil, "disk_usage", lambda _p: disk._replace(free=4_999_999_999))
    with pytest.raises(_LeftError):
        quick.run(2000.0, out)
    assert rows_of(out)[-1][2] == "less than 5 GB of disk are free"
    monkeypatch.setattr(quick.shutil, "disk_usage", lambda _p: disk._replace(free=10**11))
    with pytest.raises(SystemExit, match="another length"):
        quick.run(3000.0, out)
    monkeypatch.setattr(quick, "LARGEST_LOG", 1)
    with pytest.raises(_LeftError):
        quick.run(2000.0, out)
    assert rows_of(out)[-1][2] == "the log is as large as it may be"
    monkeypatch.setattr(quick, "LARGEST_LOG", 10**9)
    with pytest.raises(_LeftError):
        quick.run(2000.0, out)
    rows = rows_of(out)
    assert [r[0] for r in rows if r[0] in ("run", "resume", "end")] == [
        *("run", "end", "resume", "end", "resume", "end")
    ]
    assert rows[-1][2] == "the time is over"
    assert float(rows[-1][1]) - float(rows[0][1]) == pytest.approx(2000, abs=400)
    assert any(r[0] == "beat" for r in rows) and any(r[0] == "clock" for r in rows)
    assert quick.look(out) == 1, "it does not run any more"
    with pytest.raises(SystemExit, match="is over"):
        quick.run(2000.0, out)


def test_a_clock_set_a_year_ahead_does_not_end_the_run(quick: ModuleType, tmp_path: Path) -> None:
    out = tmp_path / "log.csv"
    threading.Timer(0.5, lambda: quick.clock.update(wrong=3.0e7)).start()
    with pytest.raises(_LeftError):
        quick.run(3000.0, out)
    rows = rows_of(out)
    jump = next(r for r in rows if r[0] == "jump")
    assert float(jump[3]) == pytest.approx(3.0e7, rel=0.01)
    assert float(rows[-1][1]) - float(jump[1]) > 1000, "it went on"
    after = rows[rows.index(jump) :]
    assert any(r[0] == "clock" for r in after), "the time server is asked at once"


def test_every_connection_leaves_its_rows(
    script: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    class Client:
        def run(self) -> None:
            raise OSError("reset, by the peer")

    monkeypatch.setattr(script.seedlink, "obspy_client_factory", lambda _s: Client())
    log, lost = script.Log(tmp_path / "log.csv"), threading.Event()
    client = script.watched(log, 1, lost)(B)
    with pytest.raises(OSError):
        client.run()
    log.flush()
    rows = rows_of(tmp_path / "log.csv")
    assert [r[0] for r in rows] == ["try", "open", "lost"] and lost.is_set()
    assert rows[2][2:] == ["1", "OSError('reset, by the peer')"]
