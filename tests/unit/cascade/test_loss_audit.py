"""What must always hold for an avoided-loss figure (`docs/ALERT_AUDIT.md`), attacked.

SYNTHETIC: every request is the fictional one of `serac.alerting.example`, edited, or made up by a
seeded generator. Each test of a mend failed before it (ADR-0061).
"""

from __future__ import annotations

import json
import random
from collections.abc import Callable
from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from serac.alerting.example import CHECK_TIME, check_request
from serac.cascade.compute import (
    SURGE_ONLY_DETAIL,
    CascadeLossResult,
    UnusableLossInputError,
    compute_avoided_loss,
)
from serac.cascade.table import _fraction, _money
from serac.cascade.table import _range as _shown_range
from serac.cli_cascade import app
from serac.domain.avoided_loss import AvoidedLossRequest
from serac.domain.common import Range
from serac.domain.door import PRIOR_FORECASTER

Edit = Callable[[dict[str, Any]], None]


def _range(low: float, high: float, unit: str) -> dict[str, Any]:
    return {"low": low, "high": high, "best": None, "unit": unit, "source_refs": ["made-up"]}


def _request(edit: Edit | None = None) -> AvoidedLossRequest:
    payload = check_request().model_dump(mode="json")
    if edit is not None:
        edit(payload)
    return AvoidedLossRequest.model_validate(payload)


def _loss(edit: Edit | None = None, **given: Any) -> CascadeLossResult:
    return compute_avoided_loss(_request(edit), **given)


def _scenario_lead(low: float, high: float, *, own: bool = False) -> Edit:
    def edit(payload: dict[str, Any]) -> None:
        payload["scenarios"][1]["lead_time_min"] = _range(low, high, "min")
        if not own:
            for arrival in payload["forecast"]["transect_arrivals"]:
                arrival["lead_time_min"] = None

    return edit


@pytest.mark.parametrize(("low", "high"), [(5000, 5000), (10, 30.001), (10.001, 20)])
def test_a_lead_time_longer_than_the_arrival_is_refused(low: float, high: float) -> None:
    with pytest.raises(UnusableLossInputError, match="no lead time is longer than the arrival"):
        _loss(_scenario_lead(low, high))


def test_a_lead_time_as_long_as_the_arrival_or_not_used_is_taken() -> None:
    assert _loss(_scenario_lead(10, 30)).computed
    assert _loss(_scenario_lead(-50, 0)).computed
    assert _loss(_scenario_lead(5000, 5000, own=True)).computed  # the forecast's own one counts


def test_no_loss_before_the_forecast_exists() -> None:
    with pytest.raises(UnusableLossInputError, match="before it exists"):
        _loss(computed_utc=CHECK_TIME - timedelta(seconds=1))
    assert _loss(computed_utc=CHECK_TIME).computed


def _zero_value(payload: dict[str, Any]) -> None:
    payload["exposure"][0]["replacement_value"].update(low=0, high=0)


def _zero_depth(payload: dict[str, Any]) -> None:
    payload["forecast"]["transect_arrivals"][0]["peak_stage_m"] = _range(0, 0, "m")


def _unknown_maker(payload: dict[str, Any]) -> None:
    payload["forecast"]["model"]["name"] = "anything"


def _new_contract(payload: dict[str, Any]) -> None:
    payload["forecast"]["contract_version"] = "1.0.0"


@pytest.mark.parametrize(
    ("edit", "reason"),
    [
        (_zero_value, "is zero"),
        (_zero_depth, "depth of zero"),
        (_unknown_maker, "nobody has said"),
        (_new_contract, "is written for contract"),
    ],
)
def test_an_input_that_would_make_a_false_figure_is_refused(edit: Edit, reason: str) -> None:
    with pytest.raises(UnusableLossInputError, match=reason):
        _loss(edit)


def test_a_place_that_only_a_surge_reaches_is_not_called_unreached() -> None:
    def edit(payload: dict[str, Any]) -> None:
        payload["exposure"][3]["transect_id"] = "surge-only"
        payload["forecast"]["damming"]["secondary_surges"][0]["transect_id"] = "surge-only"

    result = _loss(edit)
    row = next(r for r in result.response.by_asset if r.asset_id == "fictional-unreached")
    assert not row.determined and row.blocked_detail == SURGE_ONLY_DETAIL
    said = [a for a in result.response.assumptions if "landslide dam forms" in a]
    assert said and "surge-only" in said[0] and "It is not zero" in said[0]


def test_a_small_loss_is_not_printed_as_zero() -> None:
    def edit(payload: dict[str, Any]) -> None:
        payload["exposure"][0]["replacement_value"].update(low=4000, high=4000)

    assert _money(_loss(edit).by_asset[0].expected_loss) == "<0.01 to <0.01 M USD (2000)"


def _run(tmp_path: Path, text: str, *more: str) -> Any:
    path = tmp_path / "request.json"
    path.write_text(text, encoding="utf-8")
    return CliRunner().invoke(app, ["avoided-loss", "--request", str(path), *more])


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        (_request(_zero_value).model_dump_json(), "is zero"),
        ('{"request_id": "a", "request_id": "b"}', "given twice"),
        ("{}", "forecast"),
        ("no json", "Expecting value"),
    ],
)
def test_the_command_refuses_aloud_and_disowns_an_old_answer(
    tmp_path: Path, text: str, reason: str
) -> None:
    out = tmp_path / "answer.json"
    out.write_text("from an earlier run", encoding="utf-8")
    result = _run(tmp_path, text, "--out", str(out))
    assert result.exit_code == 2
    assert reason in result.stderr and "NOT WRITTEN" in result.stderr
    assert out.read_text(encoding="utf-8") == "from an earlier run"


def test_capacities_of_another_valley_are_refused(tmp_path: Path) -> None:
    result = _run(tmp_path, _request().model_dump_json(), "--aoi", "lhende-khola-trishuli")
    assert result.exit_code == 2 and "the forecast is about" in " ".join(result.stderr.split())


@pytest.mark.parametrize("seed", range(4))
def test_no_made_up_request_breaks_a_sentence(seed: int) -> None:
    rng = random.Random(seed)
    for _ in range(60):
        payload = check_request().model_dump(mode="json")
        places = payload["forecast"]["transect_arrivals"]
        for place in places:
            place["peak_stage_m"] = rng.choice([None, _range(*sorted(_depths(rng)), "m")])
        for item in payload["exposure"]:
            item["transect_id"] = rng.choice([None, "nowhere", *(p["transect_id"] for p in places)])
            if rng.random() < 0.4:
                item["replacement_value"] = None
            elif rng.random() < 0.3:
                item["replacement_value"].update(currency="NPR", price_year=2024)
        result = compute_avoided_loss(AvoidedLossRequest.model_validate(payload))
        rows = result.response.by_asset
        asked = {i["asset_id"] for i in payload["exposure"]}
        for scenario in ("no-warning", "warning"):
            mine = [r for r in rows if r.scenario_id == scenario]
            assert {r.asset_id for r in mine} == asked  # nobody is left out
            costed = [r.expected_loss for r in mine if r.expected_loss is not None]
            totals = [t for t in result.response.losses if t.scenario_id == scenario]
            for end in ("low", "high"):
                for total in totals:
                    money = total.expected_loss
                    same = [
                        getattr(c, end)
                        for c in costed
                        if (c.currency, c.price_year) == (money.currency, money.price_year)
                    ]
                    assert getattr(money, end) == pytest.approx(sum(same))
                    missing = len(asked) - len(costed)
                    assert f"{missing} of {len(asked)} asset(s) are undetermined" in money.basis
        by_key = {(r.asset_id, r.scenario_id): r for r in rows}
        for asset in asked:
            without, warned = by_key[asset, "no-warning"], by_key[asset, "warning"]
            assert without.determined == warned.determined
            if without.expected_loss and warned.expected_loss and warned.avoided_vs_baseline:
                assert warned.expected_loss.high <= without.expected_loss.high
                assert warned.avoided_vs_baseline.high <= without.expected_loss.high
        turned = json.loads(json.dumps(payload))
        rng.shuffle(turned["exposure"])
        rng.shuffle(turned["forecast"]["transect_arrivals"])
        again = compute_avoided_loss(AvoidedLossRequest.model_validate(turned))
        assert again.undetermined == result.undetermined
        assert [t.expected_loss.high for t in again.response.losses] == pytest.approx(
            [t.expected_loss.high for t in result.response.losses]
        )


def _depths(rng: random.Random) -> list[float]:
    return [rng.choice([0.001, 1.0, rng.uniform(0.001, 12)]) for _ in range(2)]


# --- what the second agent found (`docs/ALERT_AUDIT.md`) ------------------------------------------


def test_the_prior_gives_no_loss_when_somebody_adds_depths() -> None:
    def prior(d: dict[str, Any]) -> None:
        d["forecast"]["model"]["name"] = PRIOR_FORECASTER
        d["forecast"]["model"]["provenance"] = "surrogate"

    def without_depth(d: dict[str, Any]) -> None:
        prior(d)
        for arrival in d["forecast"]["transect_arrivals"]:
            arrival["peak_stage_m"] = None

    with pytest.raises(UnusableLossInputError, match="design prior"):
        _loss(prior)
    assert _loss(without_depth).determined_asset_ids == []


def test_a_small_depth_and_a_small_share_are_not_printed_as_zero() -> None:
    depth = Range(low=0.0, high=0.004, best=None, unit="m", source_refs=["made-up"])
    assert _shown_range(depth, 2) == "0.00 to <0.01 m"
    assert _fraction(0.0, 0.0004) == "0.0% to <0.1%"
    assert _fraction(0.5, 1.0) == "50.0% to 100.0%"


def test_a_deeply_nested_request_is_refused_with_a_reason(tmp_path: Path) -> None:
    result = _run(tmp_path, "[" * 100_000 + "]" * 100_000)
    assert result.exit_code == 2
    assert result.stderr.strip()
