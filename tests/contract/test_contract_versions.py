"""A contract whose content changes gets a new version (gap 237).

`versions.json` beside this file holds, for each published contract, each version since 1 January
2027 with the digest
of its *shape*: the schema without the words for people (`description`, `title`). A schema holds the
contracts nested in it under `$defs`, so a change inside a nested one changes the outer digest
too.

To change a contract: bump its version, export, and append `{"version", "shape"}` to its list, with
the digest that the failing test prints. Never edit an earlier entry. This test cannot see that
somebody did: a reviewer has to, in the diff.
"""

from __future__ import annotations

import itertools
import json
from pathlib import Path
from typing import Any

import pytest
from pydantic import BaseModel

from serac.domain.avoided_loss import AvoidedLossRequest
from serac.domain.forecast import CascadeForecast, TransectArrival
from serac.domain.schema_export import (
    discover_contracts,
    export_schema,
    schema_shape,
    schema_version,
)

LOCK = Path(__file__).parent / "versions.json"


def _history() -> dict[str, list[dict[str, str]]]:
    loaded: dict[str, list[dict[str, str]]] = json.loads(LOCK.read_text(encoding="utf-8"))
    return loaded


def _numbers(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in version.split("."))


def test_every_contract_is_listed_and_no_other() -> None:
    assert sorted(_history()) == sorted(discover_contracts())


@pytest.mark.parametrize("name", sorted(discover_contracts()))
def test_the_content_of_a_contract_has_the_version_it_is_listed_under(name: str) -> None:
    schema = export_schema(name, discover_contracts()[name])
    last = _history()[name][-1]
    assert last["shape"] == schema_shape(schema), (
        f"{name} changed. Bump its version and append "
        f'{{"version": "<new>", "shape": "{schema_shape(schema)}"}}'
    )
    version = schema_version(schema)
    # Eight contracts carry no version of their own (gap 288): the list is then all there is.
    assert version is None or version == last["version"]


@pytest.mark.parametrize("name", sorted(discover_contracts()))
def test_versions_only_go_up_and_stay_in_the_major_version(name: str) -> None:
    versions = [_numbers(entry["version"]) for entry in _history()[name]]
    assert versions == sorted(set(versions))
    assert {v[0] for v in versions} == {0}, "a new major version is the owner's to decide"
    shapes = [entry["shape"] for entry in _history()[name]]
    assert all(a != b for a, b in itertools.pairwise(shapes)), "a version with nothing new"


class _WiderArrival(TransectArrival):
    new_field: int | None = None


class _WiderForecast(CascadeForecast):
    transect_arrivals: list[_WiderArrival] = []  # type: ignore[assignment]


class _Request(AvoidedLossRequest):
    forecast: _WiderForecast


def _shape(model: type[BaseModel]) -> str:
    return schema_shape(export_schema("avoided-loss", model))


def test_a_change_two_contracts_down_changes_the_shape_of_the_outer_one() -> None:
    assert _shape(_Request) != _shape(AvoidedLossRequest)


def test_words_for_people_are_not_content_and_a_property_of_that_name_is() -> None:
    schema: dict[str, Any] = {
        "title": "A",
        "properties": {"title": {"type": "string", "description": "one"}},
    }
    reworded = {
        "title": "B",
        "properties": {"title": {"type": "string", "description": "two"}},
    }
    assert schema_shape(schema) == schema_shape(reworded)
    assert schema_shape(schema) != schema_shape({"title": "A", "properties": {}})
