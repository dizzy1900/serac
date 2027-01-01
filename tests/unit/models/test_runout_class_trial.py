"""Test A of amendment 18 on made-up libraries: the numbers, what it finds, and when it may run.

SYNTHETIC. The runs are drawn here from the design's own ranges and a made-up law. None of this
describes a flow.
"""

from __future__ import annotations

import dataclasses
import json
import re
from collections.abc import Callable
from fractions import Fraction
from math import comb
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from numpy.typing import NDArray
from tests.unit.models.runout_synthetic import (
    CHAINAGE,
    IDS,
    Law,
    draws,
    friction_law,
    library,
    paired_blocks,
    table,
    volume_law,
)

from serac.models.runout import calibration_v2, class_trial, orderstats
from serac.models.runout.class_trial import (
    OUTCOME_FILENAME,
    Count,
    Need,
    TrialRefusedError,
    a1,
    a2,
    judge,
    need_from,
    power_table,
    verdict,
)
from serac.models.runout.design_v2 import (
    DESIGN_V2_DIR,
    HORIZON_S,
    LIBRARY_SEED,
    PRIORS,
    SECOND_VERIFICATION_SEED,
    VERIFICATION_SEED,
)
from serac.models.runout.ensemble_forecast import (
    ClassForecast,
    EnsembleForecaster,
    volume_class_edges,
)
from serac.models.runout.library import Library, MemberTable, Status

F64 = NDArray[np.float64]


# -- the numbers of the amendment ------------------------------------------------------------------


def _amendment(repo_root: Path) -> str:
    text = (repo_root / DESIGN_V2_DIR / "PREREGISTRATION.md").read_text(encoding="utf-8")
    return text[text.index("### Amendment 18") : text.index("### Amendment 19")]


MISPRINTS = {(100, 0.20): (0.98, 0.97), (120, 0.12): (0.48, 0.47)}
"""Written in the amendment, and right to two places. The exact values are 0.9747 and 0.4745. An
amendment is not edited, so the two stay there (gap 249). Nothing is decided by them."""


def test_every_number_of_the_table_is_worked_out_and_two_were_misprinted(repo_root: Path) -> None:
    rows = re.findall(r"^\| (\d+) \| (\d+) \| (.+) \|$", _amendment(repo_root), re.MULTILINE)
    assert len(rows) == 4
    wrong = {}
    for (n, k, shares), (arrivals, early, chances) in zip(rows, power_table(), strict=True):
        assert (int(n), int(k)) == (arrivals, early)
        for written, share, chance in zip(
            shares.split("|"), class_trial.TABLE_SHARES, chances, strict=True
        ):
            exact = (
                sum(
                    Fraction(comb(arrivals, i) * round(100 * share) ** i)
                    * (100 - round(100 * share)) ** (arrivals - i)
                    for i in range(early, arrivals + 1)
                )
                / Fraction(100) ** arrivals
            )
            assert chance == pytest.approx(float(exact), abs=1e-10)
            if float(written) != round(chance, 2):
                wrong[arrivals, share] = (float(written), round(chance, 2))
    assert wrong == MISPRINTS


def test_the_shares_and_limits_are_those_of_the_amendment(repo_root: Path) -> None:
    text = " ".join(_amendment(repo_root).split())
    shares = [f"{100 * share:.0f} %" for share in class_trial.TABLE_SHARES]
    assert f"true share is {shares[0]} | {shares[1]} | {shares[2]} |" in text
    assert "fail a correct library 1 % of the time" in text and class_trial.WRONGLY_FAILED == 0.01
    assert "true share of 5 %" in text and class_trial.STATED_SHARE == 0.05
    assert "at most 0.25 %" in text and class_trial.NEED_CHANCE == 0.0025
    assert "100 arrivals or more" in text and class_trial.ENOUGH_ARRIVED == 100
    assert "eight folds" in text and class_trial.FOLDS == 8


def test_the_class_sizes_that_the_amendment_gives(repo_root: Path) -> None:
    text = " ".join(_amendment(repo_root).split())
    edges = np.asarray(volume_class_edges())
    for seed, size, said in (
        (LIBRARY_SEED, 640, "160, 154, 163 and 163"),
        (VERIFICATION_SEED, 128, "30, 34, 25 and 39"),
    ):
        volume = draws(seed, list(range(size)))["release_volume_m3"]
        counts = np.histogram(volume, edges)[0].tolist()
        assert f"{counts[0]}, {counts[1]}, {counts[2]} and {counts[3]}" == said and said in text


@pytest.mark.parametrize("arrivals", [100, 137, 160, 400])
def test_the_count_that_shows_a_need_is_the_smallest_one(arrivals: int) -> None:
    from scipy.stats import binom

    k = need_from(arrivals)
    assert binom.sf(k - 1, arrivals, 0.05) <= 0.0025 < binom.sf(k - 2, arrivals, 0.05)


# -- many made-up libraries ------------------------------------------------------------------------


@pytest.fixture(scope="module")
def frame() -> Library:
    """One library to hang other draws in. One bin of the corridor is enough here."""
    lib = library(640, with_grid=False, with_bed=False)
    bins = {n: getattr(lib.members, n)[:, :1] for n in ("max_depth_bins_m", "arrival_bins_s")}
    members = dataclasses.replace(
        lib.members, **bins, deposit_bins_m=lib.members.deposit_bins_m[:, :1]
    )
    manifest = lib.manifest.model_copy(update={"bin_chainage_m": lib.manifest.bin_chainage_m[:1]})
    return Library(manifest, members)


def _drawn(
    frame: Library, rng: np.random.Generator, size: int, law: Law = friction_law
) -> MemberTable:
    """`size` fresh runs, as the design draws them but from any generator."""
    p = {q.name: np.asarray([q.draw(float(u)) for u in rng.random(size)]) for q in PRIORS}
    speed, stop = law(p)
    time = CHAINAGE[None, :] / speed[:, None]
    there = stop[:, None] >= CHAINAGE[None, :]
    status = np.full(there.shape, str(Status.stopped_short), dtype="<U13")
    status[there] = np.where(time[there] <= HORIZON_S, Status.arrived, Status.censored)
    arrived = status == Status.arrived
    arrival = np.where(arrived, time, np.nan)
    return dataclasses.replace(
        frame.members.take(np.arange(size)),
        parameters=p,
        status=status,
        arrival_s=arrival,
        first_2cm_s=arrival,
        first_2m_s=arrival,
        peak_depth_m=np.where(arrived, 2.0, np.nan),
        peak_discharge_m3s=np.where(arrived, 2.0, np.nan),
    )


def _classes(frame: Library, members: MemberTable) -> list[ClassForecast]:
    return (
        EnsembleForecaster(Library(frame.manifest, members))
        .forecast(
            forecast_id="t",
            origin_time_utc=calibration_v2.REFERENCE_ORIGIN,
            issued_utc=calibration_v2.REFERENCE_ORIGIN,
        )
        .classes
    )


def _failures(
    frame: Library,
    repeats: int,
    seed: int,
    spoil: Callable[[list[ClassForecast]], list[ClassForecast]] = lambda classes: classes,
) -> int:
    rng = np.random.default_rng(seed)
    failed = 0
    for _ in range(repeats):
        classes = spoil(_classes(frame, _drawn(frame, rng, 640)))
        failed += not all(c.inside for c in a1(classes, IDS, _drawn(frame, rng, 128)))
    return failed


def test_a1_passes_right_bounds_about_as_often_as_it_should(frame: Library) -> None:
    """At most 1 % of correct libraries may fail. More than 9 of 300 would come up once in 1,000
    at that rate. Counts are whole numbers, so the true rate lies below it."""
    assert _failures(frame, 300, seed=1) <= 9


def _with_bounds(
    classes: list[ClassForecast], change: Callable[[ClassForecast, orderstats.OrderBounds], Any]
) -> list[ClassForecast]:
    return [
        dataclasses.replace(
            group,
            populations=[
                dataclasses.replace(
                    p, arrival_s=dataclasses.replace(p.arrival_s, **change(group, p.arrival_s))
                )
                for p in group.populations
            ],
        )
        for group in classes
    ]


def _early_bound_at_the_median(classes: list[ClassForecast]) -> list[ClassForecast]:
    return _with_bounds(classes, lambda group, b: {"low": b.best or b.low})


def _late_bound_at_the_median(classes: list[ClassForecast]) -> list[ClassForecast]:
    return _with_bounds(classes, lambda group, b: {"high": b.best or b.high})


def _bounds_of_the_other_end(classes: list[ClassForecast]) -> list[ClassForecast]:
    """Each class with the bounds of its mirror image: the classes are mixed up."""
    return [
        dataclasses.replace(group, populations=other.populations)
        for group, other in zip(classes, reversed(classes), strict=True)
    ]


@pytest.mark.parametrize("spoil", [_early_bound_at_the_median, _late_bound_at_the_median])
def test_a1_fails_when_a_bound_is_wrong(
    frame: Library, spoil: Callable[[list[ClassForecast]], list[ClassForecast]]
) -> None:
    assert _failures(frame, 30, seed=2, spoil=spoil) >= 28


def test_a1_fails_when_the_classes_are_mixed_up() -> None:
    """Here the volume alone decides the arrival, so each class has its own quarter of them."""
    lib = library(640, volume_law, with_grid=False, with_bed=False)
    fresh = table(VERIFICATION_SEED, list(range(128)), volume_law)
    classes = _classes(lib, lib.members)
    assert all(c.inside for c in a1(classes, IDS, fresh))
    wrong = a1(_bounds_of_the_other_end(classes), IDS, fresh)
    assert {c.class_number for c in wrong if not c.inside} >= {1, 4}


def test_a1_fails_when_fewer_or_more_arrive_than_the_library_says(frame: Library) -> None:
    rng = np.random.default_rng(3)
    classes = _classes(frame, _drawn(frame, rng, 640))
    nobody = _drawn(frame, rng, 128, lambda p: (friction_law(p)[0], np.zeros(len(p["mu"]))))
    found = a1(classes, IDS, nobody)
    assert any(not c.inside and c.what == "arrivals" and c.found == 0 for c in found)


def test_the_regions_are_widened_for_all_counts_together(frame: Library) -> None:
    rng = np.random.default_rng(4)
    classes = _classes(frame, _drawn(frame, rng, 640))
    counts = a1(classes, IDS, _drawn(frame, rng, 128))
    assert 30 < len(counts) <= 48, "the amendment says at most 48"
    assert {c.what for c in counts} == {
        "before the lower bound",
        "after the upper bound",
        "arrivals",
    }
    for c in counts:
        group = classes[c.class_number - 1]
        reach = next(r for r in group.reach if r.transect_id == c.transect)
        assert (reach.arrived > 0) or c.what == "arrivals"
    # with all 48, each region leaves out 1 % / 48, half of it on each side
    lib = library(640, volume_law, with_grid=False, with_bed=False)
    [*_, last] = a1(
        _classes(lib, lib.members), IDS, table(VERIFICATION_SEED, list(range(128)), volume_law)
    )
    from scipy.stats import hypergeom

    members = {
        "library": lib.members,
        "fresh": table(VERIFICATION_SEED, list(range(128)), volume_law),
    }
    edge = volume_class_edges()[3]
    of, new = (int((t.parameters["release_volume_m3"] >= edge).sum()) for t in members.values())
    arrived = [
        int(
            (
                (t.parameters["release_volume_m3"] >= edge) & (t.status[:, -1] == Status.arrived)
            ).sum()
        )
        for t in members.values()
    ]
    total = len(a1(_classes(lib, lib.members), IDS, members["fresh"]))
    tail = 0.01 / total / 2
    law = hypergeom(of + new, sum(arrived), new)
    low, high = last.region
    assert law.cdf(low - 1) <= tail < law.cdf(low)
    assert law.cdf(high - 1) < 1 - tail <= law.cdf(high) + 1e-12


def test_a_widened_class_is_held_against_the_range_it_drew_from(frame: Library) -> None:
    rng = np.random.default_rng(5)
    members = _drawn(frame, rng, 640)
    large = members.parameters["release_volume_m3"] >= volume_class_edges()[3]
    thinned = members.take(~large | (np.cumsum(large) <= 60))
    [*_, last] = _classes(frame, thinned)
    assert last.published.widened
    fresh = _drawn(frame, rng, 128)
    volume = fresh.parameters["release_volume_m3"]
    inside = volume >= last.selection.volume_m3[0]
    assert inside.sum() > (volume >= volume_class_edges()[3]).sum()
    row = next(c for c in a1([last], IDS, fresh) if c.what == "arrivals" and c.transect == IDS[0])
    assert row.found == int((inside & (fresh.status[:, 0] == Status.arrived)).sum())


def test_a_class_without_numbers_is_left_out(frame: Library) -> None:
    small = _classes(frame, frame.members.take(np.arange(40)))
    assert all(group.selection.withheld for group in small)
    assert a1(small, IDS, frame.members.take(np.arange(40, 80))) == []


# -- A2 --------------------------------------------------------------------------------------------


def _largest_early(
    frame: Library, rng: np.random.Generator, arrivals: int, share: float
) -> tuple[MemberTable, NDArray[np.bool_]]:
    """640 runs that arrive at the first place. 5 % of all arrive before 1,000 s, and `share` of the
    `arrivals` largest: the early bound is right on average and wrong for them."""
    largest = np.zeros(640, dtype=bool)
    largest[rng.permutation(640)[:arrivals]] = True
    others = (0.05 * 640 - share * arrivals) / (640 - arrivals)
    early = rng.random(640) < np.where(largest, share, others)
    time = np.where(early, rng.uniform(100.0, 1000.0, 640), rng.uniform(1000.0, 20_000.0, 640))
    status = np.full((640, 4), str(Status.stopped_short), dtype="<U13")
    status[:, 0] = Status.arrived
    arrival = np.full((640, 4), np.nan)
    arrival[:, 0] = time
    deep = np.where(np.isfinite(arrival), 2.0, np.nan)
    members = dataclasses.replace(
        frame.members,
        status=status,
        arrival_s=arrival,
        first_2cm_s=arrival,
        first_2m_s=arrival,
        peak_depth_m=deep,
        peak_discharge_m3s=deep,
    )
    return members, largest


@pytest.mark.parametrize(
    ("arrivals", "share"), [(n, p) for n in (100, 160) for p in (0.05, 0.12, 0.15, 0.20)]
)
def test_a2_finds_a_need_about_as_often_as_the_table_says(
    frame: Library, arrivals: int, share: float
) -> None:
    """The bound scatters from library to library, which the table leaves out. So the two agree to
    about a tenth, and not exactly."""
    rng = np.random.default_rng(int(1000 * share) + arrivals)
    repeats = 250
    found = 0
    for _ in range(repeats):
        members, largest = _largest_early(frame, rng, arrivals, share)
        found += bool(a2(members, largest, IDS)[0].shown)
    stated = class_trial.chance_to_find(arrivals, share)
    assert abs(found / repeats - stated) < 0.12
    if share == 0.05:
        assert found <= 5


def test_a2_counts_by_the_folds_and_from_all_members(frame: Library) -> None:
    members, largest = _largest_early(frame, np.random.default_rng(7), 160, 0.15)
    early = 0
    for held in range(8):
        rest = sorted(members.arrival_s[members.index % 8 != held, 0].tolist())
        bound = rest[int(0.05 * (len(rest) + 1)) - 1]
        early += sum(
            members.arrival_s[i, 0] < bound
            for i in range(640)
            if largest[i] and members.index[i] % 8 == held
        )
    [first, *others] = a2(members, largest, IDS)
    assert (first.arrivals, first.early, first.early_that_show_a_need) == (160, early, 18)
    assert all(need.shown is None and need.arrivals == 0 for need in others)


def test_a2_has_no_answer_below_100_arrivals_or_without_a_bound(frame: Library) -> None:
    members, largest = _largest_early(frame, np.random.default_rng(8), 99, 0.2)
    assert a2(members, largest, IDS)[0] == Need(IDS[0], 99, None, None)
    members, largest = _largest_early(frame, np.random.default_rng(8), 160, 0.2)
    status, runout = members.status.copy(), members.runout_m.copy()
    gone = np.flatnonzero(~largest)[:60]
    status[gone], runout[gone] = Status.failed, np.nan
    arrival = np.where(status == Status.arrived, members.arrival_s, np.nan)
    without = dataclasses.replace(
        members,
        status=status,
        runout_m=runout,
        arrival_s=arrival,
        outflow_m3=np.where(np.isnan(runout), np.nan, members.outflow_m3),
    )
    assert a2(without, largest, IDS)[0].shown is None


# -- what follows ----------------------------------------------------------------------------------

GOOD = [Count(1, IDS[0], "arrivals", 3, (1, 5))]
BAD = [*GOOD, Count(2, IDS[0], "arrivals", 9, (1, 5))]
NEEDED, NOT_NEEDED = Need(IDS[0], 160, 18, 18), Need(IDS[1], 160, 17, 18)
NO_ANSWER = Need(IDS[2], 40, None, None)
UNCOUNTED = Need(IDS[2], 160, None, None)


@pytest.mark.parametrize(
    ("first", "second", "needs", "follows"),
    [
        (GOOD, None, [NOT_NEEDED, NEEDED, NO_ANSWER], "the classes stay"),
        (GOOD, None, [NOT_NEEDED, NO_ANSWER], "only the whole range is published from now on"),
        (GOOD, None, [NO_ANSWER], "A2 has no answer: the classes stay"),
        (GOOD, None, [NOT_NEEDED, UNCOUNTED], "A2 has no answer: the classes stay"),
        (GOOD, None, [NEEDED, UNCOUNTED], "the classes stay"),
        (BAD, GOOD, [NEEDED], "the classes stay"),
        (BAD, None, [NEEDED], "no classes are published"),
        (BAD, BAD, [NEEDED], "no classes are published"),
        (BAD, None, [NO_ANSWER], "no classes are published"),
    ],
)
def test_what_follows(
    first: list[Count], second: list[Count] | None, needs: list[Need], follows: str
) -> None:
    assert verdict(first, second, needs)["what_follows"].startswith(follows)


def test_nothing_counted_is_no_pass() -> None:
    with pytest.raises(TrialRefusedError, match="nothing to judge"):
        verdict([], None, [NEEDED])


# -- once, and not before the calibration report ---------------------------------------------------


@pytest.fixture(scope="module")
def reported(tmp_path_factory: pytest.TempPathFactory) -> Path:
    directory = tmp_path_factory.mktemp("trial")
    library(640).save(directory, paired_blocks())
    calibration_v2.write(directory)
    return directory


@pytest.fixture
def copy(reported: Path, tmp_path: Path) -> Path:
    for path in reported.iterdir():
        (tmp_path / path.name).write_bytes(path.read_bytes())
    return tmp_path


def test_it_is_judged_once(copy: Path) -> None:
    outcome = judge(copy)
    assert outcome["a1_passed"] and outcome["a1_second_block"] is None
    assert json.loads((copy / OUTCOME_FILENAME).read_text(encoding="utf-8")) == json.loads(
        json.dumps(outcome)
    )
    assert len(outcome["a2"]) == 4 and outcome["provenance"] == "synthetic"
    with pytest.raises(TrialRefusedError, match="judged once"):
        judge(copy)


def test_it_is_not_judged_before_the_calibration_report(copy: Path) -> None:
    (copy / "calibration.json").unlink()
    with pytest.raises(TrialRefusedError, match="after the calibration report"):
        judge(copy)
    assert not (copy / OUTCOME_FILENAME).exists()


def _slower(factor: float) -> Law:
    def law(p: dict[str, F64]) -> tuple[F64, F64]:
        speed, stop = friction_law(p)
        return speed / factor, stop

    return law


def _with_fresh(directory: Path, **blocks: MemberTable) -> Path:
    library(640).save(directory, {**paired_blocks(), **blocks})
    calibration_v2.write(directory)
    return directory


def test_a_second_block_that_is_still_owed_is_waited_for(tmp_path: Path) -> None:
    wrong = table(VERIFICATION_SEED, list(range(128)), _slower(6.0))
    _with_fresh(tmp_path, verification=wrong)
    with pytest.raises(TrialRefusedError, match="may still be run"):
        judge(tmp_path)
    assert not (tmp_path / OUTCOME_FILENAME).exists()
    outcome = judge(tmp_path, second_block_will_not_run=True)
    assert not outcome["a1_passed"] and outcome["what_follows"].startswith("no classes")


def test_the_second_block_is_used_once_when_the_first_fails(tmp_path: Path) -> None:
    wrong = table(VERIFICATION_SEED, list(range(128)), _slower(6.0))
    right = table(SECOND_VERIFICATION_SEED, list(range(128)))
    outcome = judge(_with_fresh(tmp_path, verification=wrong, verification2=right))
    assert outcome["a1_passed"] and outcome["a1_second_block"]


def test_nothing_in_serac_calls_it_and_no_forecast_reads_it(repo_root: Path) -> None:
    for folder in ("src", "scripts"):
        for path in (repo_root / folder).rglob("*.py"):
            text = path.read_text(encoding="utf-8")
            if path.name == "launch.py":  # names the file among those it freezes
                text = text.replace('"models/runout/class_trial.py"', "")
            assert path.name == "class_trial.py" or "class_trial" not in text, path


def test_a_forecast_still_says_that_it_was_not_judged(copy: Path) -> None:
    judge(copy)
    said = " ".join(calibration_v2.reference_forecast(EnsembleForecaster.load(copy)).assumptions)
    assert "has not been tested (test A" in said


def test_the_two_wrong_cells_of_amendment_18_are_as_the_errata_says(repo_root: Path) -> None:
    """Gap 249. Two figures of the plan are corrected beside it, since the plan is not edited."""
    rows = {n: chances for n, _, chances in power_table()}
    assert f"{rows[100][2]:.2f}" == "0.97" and f"{rows[120][0]:.2f}" == "0.47"
    errata = (repo_root / "reports" / "runout_v2" / "ERRATA.md").read_text(encoding="utf-8")
    assert "| 100 | 20 % | 0.98 | 0.97 |" in errata and "| 120 | 12 % | 0.48 | 0.47 |" in errata
