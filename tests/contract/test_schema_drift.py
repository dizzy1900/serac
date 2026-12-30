"""The committed contracts/ files must equal what the registered models generate."""

from __future__ import annotations

import json
from pathlib import Path

from jsonschema import Draft202012Validator

from serac.domain.schema_export import (
    SCHEMA_DIALECT,
    check_contracts,
    contract_filename,
    discover_contracts,
)


def test_committed_contracts_match_models(repo_root: Path) -> None:
    drift = check_contracts(repo_root / "contracts")
    assert drift == [], f"contract drift: {drift}; run `serac schema export` and commit"


def test_every_contract_is_a_valid_2020_12_schema(repo_root: Path) -> None:
    for name in discover_contracts():
        path = repo_root / "contracts" / contract_filename(name)
        schema = json.loads(path.read_text(encoding="utf-8"))
        assert schema["$schema"] == SCHEMA_DIALECT
        assert schema["$id"].endswith(f"/contracts/{contract_filename(name)}")
        Draft202012Validator.check_schema(schema)


def test_public_avoided_loss_contract_versions_are_pinned(repo_root: Path) -> None:
    """Both are at 0.2.0 (units enforced; one row of totals per currency) and admit 0.1.0."""
    schema = json.loads((repo_root / "contracts" / "avoided-loss.v0.json").read_text())
    version = schema["properties"]["contract_version"]
    assert version["enum"] == ["0.1.0", "0.2.0"]
    assert version["default"] == "0.2.0"
    response = json.loads((repo_root / "contracts" / "avoided-loss-response.v0.json").read_text())
    version = response["properties"]["contract_version"]
    assert version["enum"] == ["0.1.0", "0.2.0"]
    assert version["default"] == "0.2.0"
