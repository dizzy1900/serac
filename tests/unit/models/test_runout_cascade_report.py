"""`scripts/runout_cascade_report.py`: the committed page is what the committed numbers say.

No DEM and no ensemble is needed: rendering is a function of the JSON, and the site assessment
runs on the synthetic valley of `test_runout_valley.py`.
"""

from __future__ import annotations

import copy
import importlib.util
import json
from types import ModuleType
from typing import Any

import pytest
from tests.conftest import REPO_ROOT
from tests.unit.models.test_runout_valley import _valley

REPORTS = REPO_ROOT / "reports" / "runout"


@pytest.fixture(scope="module")
def report() -> ModuleType:
    path = REPO_ROOT / "scripts" / "runout_cascade_report.py"
    spec = importlib.util.spec_from_file_location("runout_cascade_report", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def payload() -> dict[str, Any]:
    loaded: dict[str, Any] = json.loads((REPORTS / "cascade_v0.json").read_text(encoding="utf-8"))
    return loaded


@pytest.fixture(scope="module")
def old(report: ModuleType) -> dict[str, Any]:
    loaded: dict[str, Any] = json.loads((REPORTS / report.SUPERSEDED).read_text(encoding="utf-8"))
    return loaded


def test_the_committed_page_is_the_committed_json_rendered(
    report: ModuleType, payload: dict[str, Any], old: dict[str, Any]
) -> None:
    committed = (REPORTS / "CASCADE_V0.md").read_text(encoding="utf-8")
    assert report.render(payload, old) == committed


def test_rewording_a_note_cannot_drop_a_hazard_qualifier(
    report: ModuleType, payload: dict[str, Any], old: dict[str, Any]
) -> None:
    """ "At least" and `*` used to be found by searching the notes for two phrases."""
    reworded = copy.deepcopy(payload)
    for site in reworded["sites"]:
        site["breach_at_p95_deposit"]["peak_discharge_m3s"]["notes"] = "reworded"
        for surge in site["secondary_surges"]:
            surge["peak_discharge_m3s"]["notes"] = "reworded"
    page = report.render(reworded, old)
    assert page == report.render(payload, old)
    assert "| at least 8,700 (at least 810 to at least 95,000) |" in page
    assert "| 52 (3 to 850) * |" in page


@pytest.mark.parametrize("key", ["chainage_m", "deposit_depth_p95_m"])
def test_the_old_report_is_compared_only_at_its_own_sites_and_deposits(
    report: ModuleType, payload: dict[str, Any], old: dict[str, Any], key: str
) -> None:
    """With new sites the table emptied, and the text still said the deposits were the same."""
    assert "## What changed from the superseded report" in report.render(payload, old)
    payload["sites"][0][key] += 1.0
    page = report.render(payload, old)
    assert "What changed" not in page
    assert "the deposits themselves are the same" not in page


def test_a_site_whose_deposit_is_zero_is_listed_with_the_reason(
    report: ModuleType, payload: dict[str, Any], old: dict[str, Any]
) -> None:
    """It used to appear nowhere, which cannot be told from a reach nobody looked at."""
    valley = _valley(0.02, left_bank_m=100.0, right_bank_m=100.0)
    sites, unmeasured, without_deposit = report.assess_sites(
        valley, {3000.0: (0.0, 0.0), 4500.0: (5.0, 20.0)}, []
    )
    assert [s["chainage_m"] for s in sites] == [4500.0]
    assert unmeasured == []
    assert [s["chainage_m"] for s in without_deposit] == [3000.0]
    assert "95th-percentile deposit is zero" in without_deposit[0]["notes"]

    payload["sites_without_deposit"] = without_deposit
    assert "No dam is assessed at km 3.0" in report.render(payload, old)
