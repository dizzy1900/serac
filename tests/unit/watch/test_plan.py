"""Which track the network plan takes when nobody names one. The burst listing is fictional."""

from __future__ import annotations

import inspect
import json
import re
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

import serac.models.watch.plan as plan_module
from serac.cli_watch import plan_network_cmd
from serac.models.watch.network import DEFAULT_MAX_BT_DAYS, DEFAULT_N_CONN, PLANNED_LOOKS
from serac.models.watch.plan import (
    REGISTERED_PATHS,
    REGISTERED_WINDOWS,
    NetworkPlan,
    build_network_plan,
)

AOI = "lhende-khola-trishuli"
START = datetime(2022, 1, 1, tzinfo=UTC)


def _feature(path: int, when: datetime) -> dict[str, object]:
    ring = [[85.0, 27.5], [86.0, 27.5], [85.96, 28.6], [84.96, 28.6], [85.0, 27.5]]
    return {
        "geometry": {"type": "Polygon", "coordinates": [ring]},
        "properties": {
            "pathNumber": path,
            "flightDirection": "DESCENDING",
            "startTime": when.isoformat(),
            "polarization": "VV",
            "sceneName": f"S1_{path}_IW3_{when:%Y%m%d}T001122_VV_ABCD-BURST",
            "burst": {"subswath": "IW3", "fullBurstID": f"{path:03d}_{path}_IW3"},
        },
    }


@pytest.fixture
def plan_for(
    tmp_path: Path, repo_root: Path, monkeypatch: pytest.MonkeyPatch
) -> Callable[[int | None], NetworkPlan]:
    """A selection report that prefers path 19, as a later listing or rule change could."""
    (tmp_path / "aoi").symlink_to(repo_root / "data" / "aoi")
    dates = [START + timedelta(days=12 * i) for i in range(10)]
    features = [_feature(path, d) for path in (19, 121) for d in dates]
    listing = tmp_path / "listing.json"
    listing.write_text("{}", encoding="utf-8")
    monkeypatch.setattr(plan_module, "read_listing", lambda _: features)
    report = tmp_path / "reports" / "watch" / "v2" / f"track_selection_{AOI}.json"
    report.parent.mkdir(parents=True)
    report.write_text(json.dumps({"selected_path": 19, "burst_listing": str(listing)}))

    def build(path_number: int | None) -> NetworkPlan:
        return build_network_plan(
            data_dir=tmp_path,
            reports_dir=tmp_path / "reports",
            aoi_id=AOI,
            window_start=START,
            window_end=dates[-1],
            path_number=path_number,
            n_conn=2,
            max_bt_days=36.0,
            looks="20x4",
        )

    return build


def test_the_registered_track_wins_over_a_fresh_selection(
    plan_for: Callable[[int | None], NetworkPlan],
) -> None:
    assert REGISTERED_PATHS[AOI] == 121
    assert plan_for(None).path_number == 121


def test_the_registered_windows_are_the_ones_the_v2_rules_state(repo_root: Path) -> None:
    text = (repo_root / "reports/watch/PREREGISTRATION_v2.md").read_text(encoding="utf-8")
    row = next(line for line in text.splitlines() if line.startswith("| window |"))
    stated = [cell.strip() for cell in row.split("|")[2:4]]
    assert [f"{a:%Y-%m-%d} to {b:%Y-%m-%d}" for a, b in REGISTERED_WINDOWS.values()] == stated


def test_the_published_studies_use_the_network_that_is_run(repo_root: Path) -> None:
    """Both scripts used to carry their own copy of the windows, and one of the pair rules."""
    defaults = inspect.signature(plan_network_cmd).parameters
    for option, value in (
        ("n_conn", DEFAULT_N_CONN),
        ("max_bt_days", DEFAULT_MAX_BT_DAYS),
        ("looks", PLANNED_LOOKS),
    ):
        assert defaults[option].default == value
    for name in ("watch_network_gap", "watch_track_rescore"):
        source = (repo_root / "scripts" / f"{name}.py").read_text(encoding="utf-8")
        assert "REGISTERED_WINDOWS" in source
        assert not re.search(r"20160101|20220101|n_conn=\d|max_bt_days=\d", source)


def test_an_explicit_path_is_still_the_operators_choice(
    plan_for: Callable[[int | None], NetworkPlan],
) -> None:
    assert plan_for(19).path_number == 19
