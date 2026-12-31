"""Why `contracts/README.md` says: update every reader before the writer (RELEASE_STATUS gap 151)."""

from __future__ import annotations

import json
from pathlib import Path

from jsonschema import Draft202012Validator

from serac.alerting.example import check_forecast
from serac.domain.forecast import CascadeForecast
from serac.domain.schema_export import discover_contracts, export_schema


class NextForecast(CascadeForecast):
    """The forecast contract with one more optional field, as a minor version would add it."""

    fictional_new_field: list[str] | None = None


def test_an_old_schema_refuses_a_new_optional_field_even_when_it_is_empty(repo_root: Path) -> None:
    old = json.loads((repo_root / "contracts" / "cascade-forecast.v0.json").read_text("utf-8"))
    before = json.loads(check_forecast().model_dump_json())
    after = json.loads(NextForecast.model_validate(before).model_dump_json())
    assert after["fictional_new_field"] is None

    assert Draft202012Validator(old).is_valid(before)
    [error] = Draft202012Validator(old).iter_errors(after)
    assert error.validator == "additionalProperties" and "fictional_new_field" in error.message

    # The other way round works, which is why readers can go first.
    new = export_schema("cascade-forecast", NextForecast)
    assert Draft202012Validator(new).is_valid(after) and Draft202012Validator(new).is_valid(before)


def test_every_contract_forbids_unknown_fields_and_the_readers_are_told(repo_root: Path) -> None:
    contracts = repo_root / "contracts"
    for name in discover_contracts():
        schema = json.loads((contracts / f"{name}.v0.json").read_text(encoding="utf-8"))
        assert schema["additionalProperties"] is False, name
    page = (contracts / "README.md").read_text(encoding="utf-8")
    assert "Update every reader before the writer" in page
    for pointer in ("README.md", "CONTRIBUTING.md", "docs/adr/ADR-0002-pydantic-contracts.md"):
        assert "contracts/README.md" in (repo_root / pointer).read_text(encoding="utf-8"), pointer
