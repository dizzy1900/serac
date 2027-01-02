"""Records that come late, twice, overlapping or with a wandering clock (gap 316).

Made-up signal on a made-up bus. The detector is a stub: nothing here says that it detects
anything. Each rule has its place in the table of ADR-0056.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import numpy as np
import pytest
from made_up_signal import KEYS, RATE_HZ, envelopes, samples
from test_stage_restart import T0, on, run

from serac.adapters.bus.in_memory import InMemoryBus
from serac.domain import topics
from serac.domain.detection import DetectionCandidate
from serac.domain.life import SignOfLife
from serac.domain.seismic import sha256_of_bytes
from serac.streaming.detector_stub import DetectorStub
from serac.streaming.life import Teller
from serac.streaming.stage import StageRunner

A = KEYS[0]
ONE = timedelta(seconds=1 / RATE_HZ)


def records(n: int, **options: Any) -> list[Any]:
    return list(envelopes(T0, n, keys=(A,), **options))


def shifted(envelope: Any, by: timedelta) -> Any:
    chunk = envelope.payload
    moved = chunk.model_copy(
        update={
            "start_time_utc": chunk.start_time_utc + by,
            "end_time_utc": chunk.end_time_utc + by,
        }
    )
    return envelope.model_copy(update={"payload": moved})


def cut(first: int, n: int, *, name: str = "cut", gain: float = 1.0) -> Any:
    """A record of samples `first` to `first + n`, however the others are cut."""
    (envelope,) = records(1)
    data = (samples(first, n) * gain).astype("<f4").tobytes()
    begins = T0 + first * ONE
    chunk = envelope.payload.model_copy(
        update={
            "trace_id": f"made-up/{name}/{first}",
            "start_time_utc": begins,
            "end_time_utc": begins + (n - 1) * ONE,
            "npts": n,
            "data": data,
            "data_sha256": sha256_of_bytes(data),
        }
    )
    return envelope.model_copy(update={"payload": chunk, "message_id": f"{name}-{first}"})


def copy(envelope: Any, n: int = 1) -> Any:
    return envelope.model_copy(update={"message_id": f"copy-{n}"})


def times(feed: list[Any], detector: DetectorStub | None = None) -> list[float]:
    """Seconds after T0 of the detections that this feed gives, in the order of sending."""
    bus = InMemoryBus()
    for envelope in feed:
        bus.publish(envelope)
    run(bus, detector or DetectorStub())
    return [
        round((d.detected_at_stream_utc - T0).total_seconds(), 2)
        for d in on(bus, topics.DETECTIONS)
        if isinstance(d, DetectionCandidate)
    ]


def test_in_order_the_stub_fires_at_60_s_and_360_s() -> None:
    assert times(records(80)) == [59.95, 359.95]


def test_a_copy_too_old_for_the_old_buffer_gives_no_second_detection() -> None:
    sent = records(50)
    assert times([*sent, copy(sent[3])]) == [59.95]


def test_an_old_copy_does_not_make_the_station_forget_that_it_fired() -> None:
    sent = records(60)
    assert times([*sent[:45], copy(sent[3]), *sent[45:]]) == [59.95]


def test_two_records_in_the_wrong_order_give_what_the_right_order_gives() -> None:
    sent = records(40)
    sent[11], sent[12] = sent[12], sent[11]
    assert times(sent) == [59.95]


def test_a_late_record_that_fills_a_hole_lets_the_detection_come() -> None:
    sent = records(13)
    assert times([*sent[:5], *sent[6:], sent[5]]) == [59.95]


def test_a_part_overlap_with_equal_samples_is_no_hole() -> None:
    sent = records(80)
    feed = [*sent[:20], cut(1950, 100), *sent[20:]]
    detector = DetectorStub()
    assert times(feed, detector) == [59.95, 359.95]
    assert detector.gap_resets == 0


def test_a_part_overlap_with_other_samples_is_believed_and_counted() -> None:
    sent = records(80)
    detector = DetectorStub()
    assert times([*sent[:20], cut(1950, 100, gain=0.5), *sent[20:]], detector) == [59.95, 359.95]
    assert detector.gap_resets == 0
    assert detector.replaced == 2, "by the cut one, and back by the record"


def test_a_gap_keeps_the_quiet_after_a_detection() -> None:
    sent = records(60)
    assert times([*sent[:20], *sent[30:]]) == [59.95]


def test_a_clock_that_drifts_by_less_than_half_a_sample_leaves_no_hole() -> None:
    feed = [shifted(e, n * 0.4 * ONE) for n, e in enumerate(records(80))]
    detector = DetectorStub()
    assert len(times(feed, detector)) == 2
    assert detector.gap_resets == 0


def test_a_clock_that_runs_slow_by_three_samples_a_record_still_lets_the_stub_look() -> None:
    feed = [shifted(e, -n * 3 * ONE) for n, e in enumerate(records(80))]
    detector = DetectorStub()
    assert len(times(feed, detector)) == 2
    assert detector.gap_resets == 0


def test_a_clock_that_runs_fast_by_three_samples_a_record_leaves_holes() -> None:
    """As a station that loses three samples a record. The rule is as before."""
    feed = [shifted(e, n * 3 * ONE) for n, e in enumerate(records(80))]
    detector = DetectorStub()
    assert times(feed, detector) == []
    assert detector.gap_resets == 79


def test_an_overlap_with_a_drifting_clock_leaves_no_sliver_that_cuts_the_run() -> None:
    """Found by the random test, seed 4081: one sample of the overlapping record was rounded to
    lie beside what is held, inside it in time."""
    feed = [shifted(e, -n * 0.2 * ONE) for n, e in enumerate(records(20))]
    extra = shifted(cut(946, 55), -1.8 * ONE)
    detector = DetectorStub()
    assert len(times([*feed[:11], extra, *feed[11:]], detector)) == 1
    assert detector.gap_resets == 0


def test_a_record_from_the_future_disturbs_nothing() -> None:
    sent = records(80)
    ahead = shifted(copy(sent[0]), timedelta(days=1))
    assert times([*sent[:40], ahead, *sent[40:]]) == [59.95, 359.95]


def test_records_that_follow_a_clock_that_jumped_ahead_are_believed() -> None:
    """Ten records carried a time 100 s ahead. Then the clock was right again."""
    sent = records(80)
    wrong = [shifted(e, timedelta(seconds=100)) for e in sent[:10]]
    detector = DetectorStub()
    assert times([*wrong, *sent[10:]], detector)[0] <= 200
    assert detector.replaced > 0


def test_another_sampling_rate_is_a_hole_and_forgets_no_detection() -> None:
    sent = records(60)
    slow = cut(20 * 100, 50, name="slow")
    slow = slow.model_copy(
        update={
            "payload": slow.payload.model_copy(
                update={
                    "sampling_rate_hz": 10.0,
                    "end_time_utc": slow.payload.start_time_utc + timedelta(seconds=4.9),
                }
            )
        }
    )
    assert times([*sent[:20], slow, *sent[21:]]) == [59.95]


def test_a_whole_hour_that_comes_late_is_looked_at() -> None:
    old = records(30)
    new = records(30, first=720)
    assert times([*new, *old]) == [3659.95, 59.95]


def test_the_sign_of_life_holds_through_a_copy_and_a_filled_hole() -> None:
    sent = records(40)
    for extra in ([*sent[:30], copy(sent[3]), *sent[30:]], [*sent[:28], sent[29], sent[28]]):
        bus = InMemoryBus()
        for envelope in extra:
            bus.publish(envelope)
        now = extra[-1].payload.end_time_utc + timedelta(seconds=1)
        teller = Teller(bus, "detector", now=lambda now=now: now)  # type: ignore[misc]
        runner = StageRunner(bus, DetectorStub(), teller=teller)
        while runner.step():
            pass
        teller.tell()
        sign = bus.log(topics.LIFE)[-1].payload
        assert isinstance(sign, SignOfLife)
        assert sign.streams[0].unbroken_since_utc == T0


# ---------------------------------------------------------------- what an independent agent found


@pytest.mark.parametrize("by", [-1.0, -0.51, 0.51, 0.7, 1.0, 1.4, 2.0])
@pytest.mark.parametrize("original_again", [False, True])
def test_a_record_sent_again_with_a_corrected_time_cuts_no_run(
    by: float, original_again: bool
) -> None:
    """A held stretch of one sample was passed over, and the run was cut around it."""
    feed: list[Any] = []
    for envelope in records(80):
        feed += [envelope, shifted(copy(envelope, 1), by * ONE)]
        if original_again:
            feed.append(copy(envelope, 2))
    detector = DetectorStub()
    assert len(times(feed, detector)) == 2
    assert detector.gap_resets == 0


def test_a_record_of_one_sample_ahead_of_its_time_cuts_no_run() -> None:
    sent = records(40)
    assert times([*sent[:10], cut(1050, 1), *sent[10:]]) == [59.95]


def test_one_new_sample_beyond_what_is_held_is_taken() -> None:
    sent = records(20)
    detector = DetectorStub()
    times([*sent, cut(1950, 51)], detector)
    assert (detector.repeated, detector.late) == (0, 0)


@pytest.mark.parametrize("replayed", [False, True])
def test_a_new_run_keeps_the_live_stretch_through_a_long_backfill(replayed: bool) -> None:
    """Forty minutes of old records, or of a replay, came after 200 s of live ones."""
    live = records(40, first=2000)
    old = records(480)
    if replayed:
        old = [e.model_copy(update={"replay_run_id": "made-up"}) for e in old]
    bus = InMemoryBus()
    for envelope in [*live, *old]:
        bus.publish(envelope)
    run(bus, DetectorStub())
    again = DetectorStub()
    again.recall(bus, lambda: None)
    (channel,) = [c for (r, _, _), c in again._channels.items() if r is None and c.pieces]
    assert channel.held_since(live[-1].payload.end_time_utc) == live[0].payload.start_time_utc


def test_a_new_run_reads_a_repeat_again_that_put_back_what_was_replaced() -> None:
    """Found by the random test, seed 2675: a record, one that differs, and the first again."""
    sent = records(20)
    bus = InMemoryBus()
    for envelope in [*sent, cut(1900, 100, gain=0.5), copy(sent[19])]:
        bus.publish(envelope)
    steady = DetectorStub()
    run(bus, steady)
    again = DetectorStub()
    again.recall(bus, lambda: None)
    windows = [
        d._channels[(None, A, RATE_HZ)].window(len(d._channels[(None, A, RATE_HZ)].pieces) - 1)
        for d in (steady, again)
    ]
    assert np.array_equal(windows[0][1], windows[1][1])


def test_the_sign_claims_nothing_over_a_flat_stretch_that_was_dated_ahead() -> None:
    sent = records(56)
    flat = cut(4000, 1000, name="flat", gain=0.0)
    bus = InMemoryBus()
    now = [T0 + timedelta(seconds=100)]
    teller = Teller(bus, "detector", now=lambda: now[0])
    runner = StageRunner(bus, DetectorStub(), teller=teller)
    for envelope in [*sent[:20], flat, *sent[20:40], *sent[50:]]:
        now[0] = max(now[0], envelope.payload.end_time_utc) if envelope is not flat else now[0]
        bus.publish(envelope)
        while runner.step():
            pass
    teller.tell()
    sign = bus.log(topics.LIFE)[-1].payload
    assert isinstance(sign, SignOfLife)
    assert sign.streams[0].unbroken_since_utc == sent[50].payload.start_time_utc


def test_the_made_up_signal_is_the_same_however_it_is_cut() -> None:
    assert np.array_equal(samples(100, 100)[:50], samples(100, 50))
