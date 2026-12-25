"""Write the machine-readable half of M1 v2's second registration, from the code's own constants.

Usage (from the repository root, offline)::

    python scripts/m1v2_registration_2.py            # rewrite reports/m1/preregistration_v2_2.json
    python scripts/m1v2_registration_2.py --check    # exit 1 if the committed file differs

The split of events into development and test is copied unchanged from registration 1. Everything
else is read from the modules that use it, so a constant that moves after registration shows up as
a difference here. No timestamp, no waveform, no network.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

from serac.models.discriminator import longperiod, lp_detector, lp_evaluate, lp_sites
from serac.models.discriminator.regions import REGION_BOXES
from serac.pipelines import m1v2_streams

FIRST = Path("reports/m1/preregistration_v2.json")
OUTPUT = Path("reports/m1/preregistration_v2_2.json")
MODULES = (lp_sites, longperiod, lp_detector, lp_evaluate, m1v2_streams)
LATTICE_DEG = 2 * longperiod.LATTICE_HALF_WIDTH_DEG


def _plain(value: Any) -> Any:
    if isinstance(value, re.Pattern):
        return value.pattern
    if isinstance(value, dict):
        return {str(k): _plain(v) for k, v in value.items()}
    if isinstance(value, tuple | list):
        return [_plain(v) for v in value]
    if isinstance(value, int | float | str | bool) or value is None:
        return value
    return str(value)


def constants(module: ModuleType) -> dict[str, Any]:
    """Every upper-case name the module itself defines."""
    names = [
        line.split(":", 1)[0]
        for line in Path(str(module.__file__)).read_text(encoding="utf-8").splitlines()
        if re.match(r"[A-Z][A-Z0-9_]+: Final", line)
    ]
    return {name: _plain(getattr(module, name)) for name in sorted(names)}


def hma_lattices() -> int:
    """Lattices needed to tile the High Mountain Asia box: the regional false-alarm multiplier."""
    box = next(b for b in REGION_BOXES if b.region_id == "high_mountain_asia")
    across = -(-(box.east - box.west) // LATTICE_DEG)
    up = -(-(box.north - box.south) // LATTICE_DEG)
    return int(across * up)


def build(repo: Path) -> dict[str, Any]:
    first = json.loads((repo / FIRST).read_text(encoding="utf-8"))
    frozen = {m.__name__.removeprefix("serac."): constants(m) for m in MODULES}
    groups = [
        {
            "group_id": g["group_id"],
            "split": g["split"],
            "region": g["region"],
            "events": g["events"],
            "scoring_order": {
                name: m1v2_streams.group_order(g, population)
                for name, population in (("P1", "in_p1"), ("P2", "in_p2"))
            },
        }
        for g in first["groups"]
    ]
    return {
        "registration_id": "serac-m1-v2-prereg-2",
        "document": "reports/m1/PREREGISTRATION_v2_2.md",
        "supersedes": first["registration_id"],
        "supersedes_sha256": hashlib.sha256((repo / FIRST).read_bytes()).hexdigest(),
        "constants": frozen,
        "constants_sha256": hashlib.sha256(json.dumps(frozen, sort_keys=True).encode()).hexdigest(),
        "background_block_starts": {
            split: first["frozen"]["streams"][f"{split}_background_block_starts"]
            for split in ("development", "test")
        },
        "high_mountain_asia_lattices": hma_lattices(),
        "acceptance": {
            "G1_max_false_alarm_upper_bound_per_day": 0.10,
            "G1_min_days": {"total": 90, "high_mountain_asia": 30},
            "G2_min_detection_lower_bound": 0.50,
            "G2_min_groups": {"P1": 15, "P2": 10},
            "G3_max_alarming_streams_per_stratum_mask_off": 2,
            "G4_max_pre_origin_alarms": 2,
            "G8_max_dead_fraction": 0.40,
            "confidence_one_sided": lp_evaluate.CONFIDENCE,
        },
        "descriptive_library_events": first["descriptive_library_events"],
        "non_blind_library_events": first["non_blind_library_events"],
        "groups": groups,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="fail if the committed file differs")
    args = parser.parse_args()
    repo = Path(__file__).resolve().parents[1]
    text = json.dumps(build(repo), indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    target = repo / OUTPUT
    if args.check:
        if not target.exists() or target.read_text(encoding="utf-8") != text:
            sys.stderr.write(f"{OUTPUT} is missing or differs from the registered derivation\n")
            return 1
        sys.stdout.write(f"{OUTPUT} matches the registered derivation\n")
        return 0
    target.write_text(text, encoding="utf-8")
    sys.stdout.write(f"wrote {OUTPUT}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
