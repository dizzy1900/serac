"""The M4 hindcast benchmark's pre-registration cannot drift without a test failing.

`reports/runout_benchmark/PREREGISTRATION.md` fixes, before any benchmark event is simulated,
which events are held out, what the priors are, how forecasts are scored and what counts as
failure. A pre-registration that can be edited quietly after the results are in is worth
nothing, so three things are held here:

1. `protocol.json`, the machine-readable copy of the frozen numbers, has a pinned hash. Changing
   it means changing `PROTOCOL_SHA256` in the same commit, where a reviewer sees it, alongside an
   entry in `reports/runout_benchmark/AMENDMENTS.md`.
2. Every 64-character hash and every DOI the protocol cites is in one of the fetch ledgers under
   `reports/runout_benchmark/evidence/`, so no source can be cited that was not retrieved, and no
   DOI that Crossref did not resolve (the citation rule in CLAUDE.md).
3. The probabilities the acceptance rules are justified by are recomputed, so the thresholds and
   the reasoning given for them cannot part company.

None of this runs a runout model, and none of it reads an observation of any event.
"""

from __future__ import annotations

import hashlib
import json
import re
from math import comb
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[2]
BENCH = ROOT / "reports" / "runout_benchmark"
PROTOCOL = BENCH / "protocol.json"
TEXT = BENCH / "PREREGISTRATION.md"
EVIDENCE = BENCH / "evidence"

# sha256 of protocol.json: registered 2026-12-24, amended to versions 1.1.0, 1.2.0,
# 1.3.0 and 1.4.0 on 2026-12-25 UTC and to 1.5.0 on 2026-12-27 UTC, before any run.
PROTOCOL_SHA256 = "f7f635427969a5801e44fd0cfd668b461ad68407cafad6509dbbcae0c50caff3"

# Hashes the protocol quotes for files that live on other branches of this repository. They
# cannot be recomputed here; the protocol names the branch and commit beside each.
OTHER_BRANCH_HASHES = {
    "c6db1d94ac02fbb45d7f3812f5c9619bb522e00c6b2f9c42aa1dada669a8652a",
    "e3b6470c1103ed3bc611887a7e5ec58389ec870a74b9d6cd7729bcf247ba001c",
}


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _tail(n: int, p: float, k: int) -> float:
    """P(K >= k) for K ~ Binomial(n, p)."""
    return sum(comb(n, i) * p**i * (1 - p) ** (n - i) for i in range(k, n + 1))


@pytest.fixture(scope="module")
def protocol() -> dict[str, Any]:
    loaded: dict[str, Any] = json.loads(PROTOCOL.read_text(encoding="utf-8"))
    return loaded


@pytest.fixture(scope="module")
def text() -> str:
    return TEXT.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def ledgers() -> str:
    return "\n".join(
        path.read_text(encoding="utf-8") for path in sorted(EVIDENCE.iterdir()) if path.is_file()
    )


def test_protocol_has_not_been_edited_since_registration() -> None:
    assert _sha256(PROTOCOL) == PROTOCOL_SHA256, (
        "reports/runout_benchmark/protocol.json differs from the registered protocol. An "
        "amendment must be written to reports/runout_benchmark/AMENDMENTS.md before the run it "
        "affects, and PROTOCOL_SHA256 updated in the same commit."
    )


def test_every_quoted_hash_is_in_a_fetch_ledger(text: str, ledgers: str) -> None:
    quoted = set(re.findall(r"\b[0-9a-f]{64}\b", text))
    assert quoted, "the protocol quotes no source hashes at all"
    in_tree = {_sha256(ROOT / "reports" / "runout" / "timing.json")}
    unknown = sorted(
        h for h in quoted if h not in ledgers and h not in in_tree | OTHER_BRANCH_HASHES
    )
    assert not unknown, f"hashes cited without a fetch on record: {unknown}"


def test_every_cited_doi_was_resolved_on_crossref(text: str, ledgers: str) -> None:
    resolved: set[str] = set()
    for line in ledgers.splitlines():
        if "NOT CITED" in line:
            continue
        match = re.match(r"(10\.\d{4,9}/\S+)[\t ]+200\b", line)
        if match:
            resolved.add(match.group(1).lower())
    cited = {doi.lower() for doi in re.findall(r"https://doi\.org/(10\.\d{4,9}/[^\s)]+)\)", text)}
    assert cited, "the protocol cites no DOIs at all"
    unresolved = sorted(cited - resolved)
    assert not unresolved, f"DOIs cited without a Crossref resolution on record: {unresolved}"


def test_sites_marked_as_in_the_event_library_are_in_it(protocol: dict[str, Any]) -> None:
    sites = protocol["sites"]
    assert len(sites) == protocol["acceptance"]["n_sites"] == 6
    for key, site in sites.items():
        if site["in_event_library"]:
            for event_id in site["events"]:
                assert (ROOT / "data" / "events" / f"{event_id}.json").is_file(), (key, event_id)
    for event_id in protocol["other_events"]:
        assert (ROOT / "data" / "events" / f"{event_id}.json").is_file(), event_id


def test_the_target_event_never_calibrates(protocol: dict[str, Any]) -> None:
    held_out = {event for site in protocol["sites"].values() for event in site["events"]}
    assert "langtang-lhende-2026" not in held_out
    assert "never calibrates" in protocol["other_events"]["langtang-lhende-2026"]
    assert protocol["design"]["target_stage2_members"] == 0


def test_acceptance_thresholds_match_the_reasoning_given_for_them(protocol: dict[str, Any]) -> None:
    rules = protocol["acceptance"]
    n = rules["n_sites"]
    miss = 1.0 - protocol["definitions"]["central_interval"]

    # R2: rejecting honest intervals should be rare; the inconclusive band should not be.
    reject_at = rules["R2_calibration"]["rejected_min_misses"]
    assert _tail(n, miss, reject_at) == pytest.approx(0.0159, abs=5e-4)
    assert _tail(n, miss, rules["R2_calibration"]["inconclusive_misses"]) == pytest.approx(
        0.1143, abs=5e-4
    )

    # R3: only a clean sweep clears 5% under a coin flip, which is why five wins is not a pass.
    assert _tail(n, 0.5, rules["R3_skill"]["supported_wins"]) == pytest.approx(1 / 64)
    assert _tail(n, 0.5, rules["R3_skill"]["suggestive_wins"]) > 0.05

    # R8: four transects, at most one outside.
    allowed = rules["R8_target"]["max_transects_outside_interval"]
    assert _tail(4, miss, allowed + 1) == pytest.approx(0.0523, abs=5e-4)


def test_the_text_and_the_machine_copy_agree_on_the_design(
    protocol: dict[str, Any], text: str
) -> None:
    design = protocol["design"]
    assert f"seed {design['seed']}" in text
    per_site = design["stage1_members"] + design["stage2_members"]
    assert (
        f"{per_site} is {design['stage1_members']} forecast members plus {design['stage2_members']}"
        in text
    )
    for key in protocol["sites"]:
        assert f"| {key} |" in text, key
    box = design["box"]
    assert f"| `mu` | {box['mu']['low']} to {box['mu']['high']} |" in text
    for name, sigma in protocol["structural_error_sigma_ln"].items():
        if isinstance(sigma, float):
            assert f"| {sigma:.2f} |" in text, name
