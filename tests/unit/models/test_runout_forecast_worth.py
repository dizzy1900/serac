"""The two made-up worlds of `reports/runout/FORECAST_WORTH.md`, its record and its pages.

Every valley is made up and both worlds take the solver's equations as the truth. These tests say
nothing about a real flow: they check that the program does what it says, that the record is what
the program gives, and that the page's tables are made from the record.
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pytest

_REPO = Path(__file__).resolve().parents[3]
for _folder in (_REPO / "scripts", _REPO / "tests" / "unit" / "models"):
    if str(_folder) not in sys.path:
        sys.path.insert(0, str(_folder))

import runout_forecast_worth as fw  # noqa: E402

from serac.models.runout.design_v2 import BLOCKS, HORIZON_S  # noqa: E402
from serac.models.runout.params import GRAVITY  # noqa: E402

_PAGES = (
    fw.PAGE,
    _REPO / "reports" / "runout" / "FORECAST_WORTH_PLAN.md",
    _REPO / "docs" / "adr" / "ADR-0059-how-good-a-solver-the-forecast-needs.md",
)


@pytest.fixture(scope="module")
def record() -> dict[str, Any]:
    found: dict[str, Any] = json.loads(fw.RECORD.read_text(encoding="utf-8"))
    return found


def _same(held: Any, made: Any, path: str = "") -> None:
    """Equal but for the last digits of a number, which differ between machines: a record made on
    one and remade on another agrees to 2e-4, twice the rounding of what it holds."""
    if isinstance(held, dict):
        assert isinstance(made, dict) and held.keys() == made.keys(), path
        for key in held:
            _same(held[key], made[key], f"{path}/{key}")
    elif isinstance(held, list):
        assert isinstance(made, list) and len(held) == len(made), path
        for i, (a, b) in enumerate(zip(held, made, strict=True)):
            _same(a, b, f"{path}/{i}")
    elif isinstance(held, float) or isinstance(made, float):
        assert made == pytest.approx(held, rel=2e-4, abs=2e-4), path
    else:
        assert held == made, path


def _valley(kinds: tuple[str, ...], fall: float = 0.05, height: float = math.nan) -> fw.Valley:
    n = len(kinds)
    return fw.Valley(np.full(n, 3000.0), np.full(n, fall), kinds, np.full(n, height))


# -- the stated function ---------------------------------------------------------------------------


def test_a_driven_flow_runs_at_the_steady_speed_of_the_friction_law() -> None:
    volume, mu, xi = np.array([fw.VG]), np.array([0.01]), np.array([1000.0])
    found = fw.travel(_valley(("even",) * 3), volume, mu, xi, law=0.2)
    speed = math.sqrt(1000.0 * fw.H0_M * (0.05 - 0.01))
    assert found[0] == pytest.approx([3000.0 / speed, 6000.0 / speed, 9000.0 / speed])


def test_depth_goes_with_the_cube_root_of_the_volume() -> None:
    mu, xi = np.array([0.01, 0.01]), np.array([1000.0, 1000.0])
    found = fw.travel(_valley(("even",)), np.array([fw.VG, 8.0 * fw.VG]), mu, xi, law=0.2)
    assert found[0, 0] / found[1, 0] == pytest.approx(math.sqrt(2.0))


def test_a_flow_with_more_friction_than_fall_runs_out_and_reaches_nothing_further() -> None:
    valley = fw.Valley(
        np.array([3000.0, 500.0, 3000.0, 3000.0]),
        np.array([0.10, 0.02, 0.02, 0.10]),
        ("even",) * 4,
        np.full(4, math.nan),
    )
    volume, mu, xi = np.array([fw.VG]), np.array([0.05]), np.array([1000.0])
    found = fw.travel(valley, volume, mu, xi, law=0.2)[0]
    speed = math.sqrt(1000.0 * fw.H0_M * 0.05)
    run_out = speed**2 / (2.0 * GRAVITY * 0.03)
    assert 500.0 < run_out < 3500.0
    assert np.isfinite(found[:2]).all()
    assert np.isinf(found[2:]).all()
    assert fw.travel(_valley(("even",), 0.02), volume, mu, xi, law=0.2)[0, 0] == math.inf


def test_an_arrival_after_the_horizon_is_no_arrival() -> None:
    volume, mu, xi = np.array([fw.VG]), np.array([0.0499999]), np.array([500.0])
    assert fw.travel(_valley(("even",)), volume, mu, xi, law=0.2)[0, 0] == math.inf
    assert HORIZON_S == 21600.0


def test_a_sill_is_crossed_only_above_its_height_and_slowly_close_above_it() -> None:
    volume, mu, xi = np.array([fw.VG]), np.array([0.01]), np.array([1000.0])
    head = fw.H0_M + 1000.0 * fw.H0_M * 0.04 / (2.0 * GRAVITY)
    kinds = ("even", "sill", "even")
    plain = fw.travel(_valley(("even",) * 3), volume, mu, xi, law=0.2)[0]
    far = fw.travel(_valley(kinds, height=head / 2.0), volume, mu, xi, law=0.2)[0]
    near = fw.travel(_valley(kinds, height=head / 1.05), volume, mu, xi, law=0.2)[0]
    above = fw.travel(_valley(kinds, height=head * 1.01), volume, mu, xi, law=0.2)[0]
    assert far == pytest.approx(plain)
    assert near[0] == plain[0]
    assert near[1] - plain[0] == pytest.approx((plain[1] - plain[0]) * (1 + 0.2 * math.log(5.0)))
    assert np.isfinite(above[0]) and np.isinf(above[1:]).all()
    probe = fw.travel(_valley(kinds, height=1.0), volume, mu, xi, law=0.2, probe=1)
    assert probe[0] == pytest.approx(head)


def test_the_solver_s_error_multiplies_a_reach_ends_a_path_and_moves_a_limit() -> None:
    volume, mu, xi = np.array([fw.VG] * 2), np.array([0.01] * 2), np.array([1000.0] * 2)
    valley = _valley(("even",) * 3)
    plain = fw.travel(valley, volume, mu, xi, law=0.2)
    slow = fw.travel(valley, volume, mu, xi, law=0.2, factor=np.array([1.0, 1.5, 1.0]))
    assert slow[0, 1] - slow[0, 0] == pytest.approx(1.5 * (plain[0, 1] - plain[0, 0]))
    assert slow[0, 2] - slow[0, 1] == pytest.approx(plain[0, 2] - plain[0, 1])
    ends = np.zeros((2, 3), dtype=bool)
    ends[1, 1] = True
    cut = fw.travel(valley, volume, mu, xi, law=0.2, never=ends)
    assert np.isfinite(cut[0]).all() and np.isfinite(cut[1, 0]) and np.isinf(cut[1, 1:]).all()
    head = fw.H0_M + 1000.0 * fw.H0_M * 0.04 / (2.0 * GRAVITY)
    rise = _valley(("even", "sill", "even"), height=head / 1.03)
    assert np.isfinite(fw.travel(rise, volume, mu, xi, law=0.2)[0]).all()
    moved = fw.travel(rise, volume, mu, xi, law=0.2, shift=np.array([0.0, 0.05, 0.0]))
    assert np.isinf(moved[0, 1])


# -- the registered rule ---------------------------------------------------------------------------


def test_the_counts_are_those_of_the_registered_design() -> None:
    assert fw.LIBRARY == 640 and fw.PAIRS == 32
    assert sum(b.size for b in BLOCKS if not b.only_after_failure) == 884
    assert fw.EDGES[0] == fw.VOLUME.low and fw.EDGES[-1] == fw.VOLUME.high
    assert list(fw.class_of(np.array([fw.EDGES[0], fw.EDGES[1], fw.EDGES[4]]))) == [1, 2, 4]


def test_draws_stay_inside_the_registered_ranges_and_are_even_in_the_logarithm() -> None:
    volume, mu, xi = fw.draws(np.random.default_rng(1), 20000)
    for values, prior in ((volume, fw.VOLUME), (mu, fw.MU), (xi, fw.XI)):
        assert values.min() >= prior.low and values.max() <= prior.high
        middle = math.sqrt(prior.low * prior.high)
        assert (values < middle).mean() == pytest.approx(0.5, abs=0.02)


def test_bounds_are_the_ranks_of_the_registered_rule_and_the_allowance_widens_them() -> None:
    times = np.arange(1.0, 641.0)
    low, best, high = fw.bounds(times)  # type: ignore[misc]
    assert (low, best, high) == (32.0, 320.0, 609.0)
    wide = fw.bounds(times, 0.1, 0.2)
    assert wide is not None
    assert wide[0] == pytest.approx(32.0 * math.exp(-0.1))
    assert wide[2] == pytest.approx(609.0 * math.exp(0.2))
    assert fw.bounds(np.array([1.0] * 18 + [math.inf] * 600)) is None
    assert fw.bounds(np.array([HORIZON_S] * 40), 0.0, 0.5)[2] == HORIZON_S  # type: ignore[index]


def test_the_allowance_takes_away_an_error_that_the_second_grid_does_not_share() -> None:
    rng = np.random.default_rng(2)
    other = rng.uniform(100.0, 1000.0, (32, 2))
    early, late = fw.allowance(1.2 * other, other)
    assert early == pytest.approx([math.log(1.2)] * 2) and list(late) == [0.0, 0.0]
    early, late = fw.allowance(other, other)
    assert list(early) == [0.0, 0.0] and list(late) == [0.0, 0.0]
    few = other.copy()
    few[5:, 1] = math.inf
    early, _ = fw.allowance(1.2 * few, few)
    assert early[1] == early[0]


def test_a_verdict_follows_the_limits_of_the_plan() -> None:
    assert [fw.verdict(x) for x in (0.019, 0.02, 0.08, 0.081, 0.10, 0.101)] == [
        "too wide",
        "kept",
        "kept",
        "strained",
        "strained",
        "broken",
    ]


def test_the_breaking_error_is_read_between_the_tried_ones() -> None:
    b = [-0.1, 0.0, 0.1, 0.2]
    assert fw.breaking(b, [0.0, 0.05, 0.09, 0.13], 0.10, True) == pytest.approx(0.125)
    assert fw.breaking(b, [0.12, 0.05, 0.02, 0.01], 0.10, False) == pytest.approx(-0.1 * 5 / 7)
    assert fw.breaking(b, [0.0, 0.05, 0.06, 0.07], 0.10, True) is None


# -- the errors that are laid on -------------------------------------------------------------------


def test_the_errors_are_those_of_the_stored_records(record: dict[str, Any]) -> None:
    _same(record["world_a"]["errors"], json.loads(json.dumps(fw.measured_errors())))


def test_by_the_ground_every_simulation_has_the_ground_s_error() -> None:
    errors = fw.measured_errors()
    kinds = ("sides along", "drops", "sill", "even")
    laid = fw.laid_on(np.random.default_rng(3), errors, kinds, 50, fw.READINGS[0])
    for cells in fw.CELLS:
        assert (laid[cells].factor == laid[cells].factor[0]).all()
        assert (laid[cells].never == laid[cells].never[0]).all()
        assert laid[cells].shift[2] in errors["sill"][str(cells)]["limit"]
        assert (laid[cells].factor[:, 3] == 1.0).all()
    own = fw.laid_on(np.random.default_rng(3), errors, kinds, 50, fw.READINGS[2])
    assert len(set(own[30].factor[:, 1])) > 40
    low, high = errors["drops"]["30"]["between"]
    assert ((own[30].factor[:, 1] >= 1 + low) & (own[30].factor[:, 1] <= 1 + high)).all()


def test_never_left_out_draws_among_the_runs_that_arrived() -> None:
    errors = fw.measured_errors()
    kinds = ("sides across",) * 40
    with_it = fw.laid_on(np.random.default_rng(4), errors, kinds, 2, fw.READINGS[0])
    without = fw.laid_on(
        np.random.default_rng(4), errors, kinds, 2, fw.READINGS[0], with_never=False
    )
    assert with_it[60].never.any() and not without[60].never.any()
    arrived = {1 + v for v in errors["sides across"]["60"]["values"] if v is not None}
    assert set(without[60].factor.ravel()) <= arrived


# -- the record and the page -----------------------------------------------------------------------


def test_the_part_that_is_made_again_is_what_the_record_holds(record: dict[str, Any]) -> None:
    _same(record["world_a"]["check"], json.loads(json.dumps(fw.check_part())))


def test_without_an_error_the_forecast_keeps_its_promise(record: dict[str, Any]) -> None:
    found = record["world_a"]["family all even"][fw.READINGS[0]]
    for place in fw.PLACES:
        for forecast in fw.FORECASTS:
            whole = found[place][forecast]["whole"]
            for side in ("early", "late"):
                assert 0.04 <= whole[side]["spread"][1] <= 0.06
                assert whole[side]["broken"] <= 0.02 * found["valleys"]
    sweep = record["world_a"]["sweep"]
    at = sweep["b"].index(0.0)
    assert 0.04 <= sweep["miss"]["whole|early|0.0"][at] <= 0.06
    assert 0.04 <= sweep["miss"]["whole|late|0.0"][at] <= 0.06


@pytest.mark.slow
def test_the_sweep_and_the_widths_are_made_again(record: dict[str, Any]) -> None:
    _same(record["world_a"]["sweep"], json.loads(json.dumps(fw.sweep_part())))
    _same(record["world_a"]["width"], json.loads(json.dumps(fw.width_part())))


def test_cells_of_the_page_against_values_read_from_the_record(record: dict[str, Any]) -> None:
    """A mislabelled column would pass the test that the page is pasted from the tables."""
    sweep = record["world_a"]["sweep"]
    late_20 = sweep["miss"]["whole|early|0.0"][sweep["b"].index(0.2)]
    row = next(r for r in fw.t_sweep(record, "early").splitlines() if r.startswith("| whole "))
    assert row.split(" | ")[sweep["b"].index(0.2) + 2].strip(" |") == f"{100 * late_20:.1f} %"
    errors = fw.t_errors(record).splitlines()
    sides = record["world_a"]["errors"]["sides along"]["60"]["values"]
    never = sum(value is None for value in sides)
    assert never == 2
    assert f"| {never} of {len(sides)} |" in next(
        r for r in errors if r.startswith("| sides along | 60 m")
    )
    conditioned = record["world_a"]["conditioned"]["a quarter sides along"]["30 m without"]
    cell = f"{conditioned['valleys_with_one_side_above_0.3']} of {conditioned['valleys_judged']}"
    assert cell in next(
        r
        for r in fw.t_conditioned(record).splitlines()
        if r.startswith("| a quarter sides along | 30 m without")
    )


def test_the_counted_sweep_agrees_with_the_closed_form(record: dict[str, Any]) -> None:
    sweep = record["world_a"]["sweep"]
    for side in ("early", "late"):
        counted, closed = sweep["miss"][f"whole|{side}|0.0"], sweep["closed_form"][f"whole|{side}"]
        assert max(abs(a - b) for a, b in zip(counted, closed, strict=True)) < 0.01


def test_the_strips_were_run_with_the_draws_of_the_plan(record: dict[str, Any]) -> None:
    drawn = fw.strip_draws()
    rows = record["world_b"]["rows"]
    assert rows
    for row in rows:
        volume, mu, xi = (float(x[row["index"]]) for x in drawn[row["strip"]])
        # The last digit of a drawn value differs between machines, so not exactly equal.
        assert (row["volume_m3"], row["mu"], row["xi"]) == pytest.approx((volume, mu, xi), rel=1e-9)
    _same(record["world_b"]["summary"], json.loads(json.dumps(fw.strips_summary(rows))))


def test_the_library_on_the_strips_is_of_the_registered_size_and_its_summary_is_remade(
    record: dict[str, Any],
) -> None:
    held = record["world_b"]["full"]
    for name, index in (("B", 0), ("C", 1)):
        rows = [r for r in held["rows"] if r["strip"] == name and r["set"] == "library"]
        assert [r["index"] for r in rows] == list(range(fw.LIBRARY))
        assert index == list(fw.STRIPS).index(name)
    remade = fw.full_summary(held["rows"], record["world_b"]["rows"])
    _same(held["summary"], json.loads(json.dumps(remade)))


def test_the_widths_at_no_stretch_are_the_sweep_s_closed_form(record: dict[str, Any]) -> None:
    width, sweep = record["world_a"]["width"], record["world_a"]["sweep"]
    assert width["b"] == sweep["b"]
    for side in ("early", "late"):
        one, closed = width["miss"][f"1.0|{side}"], sweep["closed_form"][f"whole|{side}"]
        assert max(abs(a - b) for a, b in zip(one, closed, strict=True)) < 0.01
    early = [width["miss"][f"{w}|early"][width["b"].index(0.2)] for w in width["stretch"]]
    assert early == sorted(early, reverse=True)


def test_every_table_of_the_page_is_made_from_the_record(record: dict[str, Any]) -> None:
    page = fw.PAGE.read_text(encoding="utf-8")
    made = fw.tables(record)
    assert page.count("<!-- table ") == len(fw.BLOCK.findall(page)) >= 12
    assert fw.with_tables(page, made) == page
    named = {match[1] for match in fw.BLOCK.findall(page)}
    assert named <= set(made)


def test_the_pages_say_what_they_are() -> None:
    for page in _PAGES:
        text = page.read_text(encoding="utf-8")
        assert "no person has reviewed" in text.lower(), page.name
        assert "made up" in text.lower() or "made-up" in text.lower(), page.name
    for page in _PAGES:
        assert "v0.2.0" in page.read_text(encoding="utf-8"), page.name
    for page in _PAGES[:2]:
        assert "NOT r.avaflow" in page.read_text(encoding="utf-8"), page.name
    assert "unqualified" in _PAGES[0].read_text(encoding="utf-8")
    assert "Proposed" in _PAGES[2].read_text(encoding="utf-8")
