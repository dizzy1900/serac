"""The outlines the M4 benchmark is scored against cannot change without a test failing.

They were traced before any runout model was run on these events. If one could be adjusted after a
result is seen, the benchmark would show nothing. `SHA256SUMS` lists every frozen file, and its own
hash is pinned here, so a change needs an edit to this file as well.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[2]
OBS = ROOT / "data" / "benchmark" / "observations"
SUMS = OBS / "SHA256SUMS"
SUMS_SHA256 = "438da8914c531631228847b707ce1377714fe53302a16be94d91ad0a3d0ddb5e"
RULE_SHA256 = "6c52db374977fb36febcb67c3f8620b48587c50d24912fe94b733db1b795a692"
"""The freeze rule as it was committed before any overlap was computed (`a7a7611`)."""
NOT_FROZEN = {"SHA256SUMS", "README.md"}


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _listed() -> dict[str, str]:
    rows = (line.split("  ", 1) for line in SUMS.read_text(encoding="utf-8").splitlines())
    return {name: digest for digest, name in rows}


@pytest.fixture(scope="module")
def objects() -> list[dict[str, Any]]:
    loaded: list[dict[str, Any]] = json.loads((OBS / "comparison.json").read_text())["objects"]
    return loaded


def test_the_list_itself_is_pinned() -> None:
    assert _sha256(SUMS) == SUMS_SHA256


def test_the_rule_is_as_committed_and_only_a_note_follows_it() -> None:
    rule, note = (OBS / "FREEZE_RULE.md").read_bytes().split(b"\n---\n")
    assert hashlib.sha256(rule).hexdigest() == RULE_SHA256
    assert b"AI agents" in note


def test_no_frozen_file_has_changed() -> None:
    changed = [name for name, digest in _listed().items() if _sha256(OBS / name) != digest]
    assert not changed


def test_every_file_is_on_the_list() -> None:
    here = {p.relative_to(OBS).as_posix() for p in OBS.rglob("*") if p.is_file()}
    assert {n for n in here if not n.endswith(".DS_Store")} - NOT_FROZEN == set(_listed())


def test_every_file_is_in_the_ledger() -> None:
    prefix = "data/benchmark/observations/"
    latest: dict[str, str] = {}
    for line in (ROOT / "data" / "manifest.jsonl").read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        if (row.get("path") or "").startswith(prefix):
            latest[row["path"]] = row["sha256"]
    for path in OBS.rglob("*"):
        if path.is_file() and path.name != ".DS_Store":
            assert latest.get(path.relative_to(ROOT).as_posix()) == _sha256(path), path


@pytest.mark.parametrize(
    ("prefix", "landsat", "sentinel"),
    [("kolka", True, False), ("flat", True, False), ("bondo", False, True), ("aru", True, True)],
)
def test_previews_carry_the_terms_of_their_own_scenes(
    prefix: str, landsat: bool, sentinel: bool
) -> None:
    latest: dict[str, dict[str, Any]] = {}
    for line in (ROOT / "data" / "manifest.jsonl").read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        if (row.get("path") or "").startswith(f"data/benchmark/observations/images/{prefix}"):
            latest[row["path"]] = row
    assert latest
    for path, row in latest.items():
        assert "Apache" not in row["licence"], path
        for text in (row["licence"], row["notes"]):
            assert ("Landsat" in text, "Sentinel" in text) == (landsat, sentinel), path


def test_status_follows_the_rule(objects: list[dict[str, Any]]) -> None:
    for record in objects:
        expected = "single_tracing"
        if "iou" in record:
            expected = "resolved" if record["iou"] >= 0.7 else "unresolved"
        assert record["status"] == expected, record["object"]
        has_outline = (OBS / "outlines" / f"{record['object']}.geojson").exists()
        assert has_outline == (expected == "resolved"), record["object"]


def test_a_frozen_outline_file_holds_one_line_only(objects: list[dict[str, Any]]) -> None:
    """The harness reads every shape in the file, so a band in it would be scored as deposit."""
    for path in (OBS / "outlines").glob("*.geojson"):
        features = json.loads(path.read_text())["features"]
        assert [f["properties"]["line"] for f in features] == ["best"], path.name


def test_best_area_lies_inside_the_disagreement_band(objects: list[dict[str, Any]]) -> None:
    for record in objects:
        if record["status"] == "resolved":
            f = record["frozen"]
            assert f["band_inner_km2"] <= f["best_km2"] <= f["band_outer_km2"], record["object"]
