"""`scripts/live_reception.py sum`, on made-up times whose answers are known by hand."""

from __future__ import annotations

import csv
import importlib.util
import json
from pathlib import Path
from types import ModuleType

import pytest

SERVER = "example.invalid:18000"
START = 1_000_000_000
SECONDS = 3000
KEYS = ["XX.ONE..HHZ", "XX.TWO..HHZ", "XX.MUTE..HHZ"]


@pytest.fixture
def script(repo_root: Path, monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "live_reception", repo_root / "scripts" / "live_reception.py"
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "SERVERS", {SERVER: KEYS})
    monkeypatch.setattr(module, "EARTHSCOPE", SERVER)
    monkeypatch.setattr(module, "GROUPS", {"two": tuple(KEYS[:2]), "with a mute": tuple(KEYS)})
    return module


def test_the_figures_of_a_log_made_by_hand(script: ModuleType, tmp_path: Path) -> None:
    """Records of 10 s at 1 Hz. ONE: 5 s after its last sample. TWO: 20 s, and silent once."""
    rows: list[list[object]] = [["run_start", START, "", "", SECONDS, "nice 19"]]
    for first in range(START, START + SECONDS, 10):
        rows.append(["record", first + 14, SERVER, KEYS[0], first, first + 9, 10, 1])
        # TWO sends nothing for 200 s and then all of it at once, except one record.
        into = first - START
        if into == 1300:
            continue
        at = START + 1429 if 1200 <= into < 1400 else first + 29
        rows.append(["record", at, SERVER, KEYS[1], first, first + 9, 10, 1])
    rows.append(["run_end", START + SECONDS, "", "", 1.0])
    log = tmp_path / "log.csv"
    with log.open("w", newline="") as file:
        csv.writer(file).writerows([script.COLUMNS, *rows])
    script.add_up(log, tmp_path / "out")
    found = json.loads((tmp_path / "out" / "summary.json").read_text())

    one, two, mute = (found["streams"][f"{key} from {SERVER}"] for key in KEYS)
    assert one["delay_of_a_record_s"] == {"p50": 5.0, "p90": 5.0, "p99": 5.0}
    assert one["wait_for_oldest_sample_s"]["p50"] == 14.0
    assert one["record_length_s"] == 10.0
    assert one["wait_for_a_sample_s"]["p50"] == 9.5  # 5 to 14 s, evenly
    assert one["age_of_newest_sample_s"]["p50"] == 9.5
    assert one["longest_gap_s"] == 10.0 and one["outages"] == [] and one["lost_seconds"] == 0
    assert one["share_of_time_at_most_60_s"] == 1.0

    # TWO's newest sample was START+1199 until START+1429, so it was too old from +1260 on.
    assert two["outages"] == [{"seconds": 169, "at_s": 660, "of_the_connection": False}]
    assert two["longest_gap_s"] == 210.0
    assert two["lost_seconds"] == 10
    assert two["records_twice"] == two["records_older_than_one_before"] == 0

    assert mute["records"] == 0 and mute["share_of_time_at_most_60_s"] == 0.0
    assert mute["outages"][0]["seconds"] == found["window_s"] == SECONDS - 600
    assert mute["wait_for_a_sample_s"]["p50"] is None

    # The slower of the two decides. A station that never answers takes the message with it.
    assert found["groups"]["two"]["wait_until_all_three_have_a_sample_s"]["p50"] == 25.0
    assert found["groups"]["two"]["reach_km"]["p50"] == (180 - 60 - 27 - 25) * 3
    assert found["groups"]["with a mute"]["reach_km"]["p50"] is None
