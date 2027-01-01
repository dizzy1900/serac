"""What `drops_reference.json` says about T4 of ADR-0032. No flow is run."""

from __future__ import annotations

import json
from pathlib import Path


def test_only_the_valley_that_friction_nearly_holds_is_over_18_percent_early(
    repo_root: Path,
) -> None:
    path = repo_root / "reports" / "v_valleys" / "drops_reference.json"
    record = json.loads(path.read_text(encoding="utf-8"))
    assert record["provenance"] == "simulated"
    earliest: dict[float, float] = {}
    for row in record["rows"]:
        if row["cells_m"] == 30.0:
            found = row["pits_filled"]["10 m"]
            earliest[row["mu"]] = min(found, earliest.get(row["mu"], 0.0))
    assert earliest == {0.005: -0.15, 0.03: -0.33}


def test_each_effect_follows_from_its_reference(repo_root: Path) -> None:
    folder = repo_root / "reports" / "v_valleys"
    record = json.loads((folder / "drops_reference.json").read_text(encoding="utf-8"))
    names = ("valley", "mu", "drop_m")
    references = {tuple(r[n] for n in names): r for r in record["references_s"]}
    for row in record["rows"]:
        r = references[tuple(row[n] for n in names)]
        at_20, at_10 = (1.0 + row["pits_filled"][k] for k in ("20 m", "10 m"))
        assert abs(at_20 * r["20 m"] / r["10 m"] - at_10) < 0.02
