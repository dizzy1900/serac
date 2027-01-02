"""A contract whose content changes gets a new version (gap 237).

`versions.json` beside this file holds, for each published contract, each version since 1 January
2027 with the digest
of its *shape*: the schema without the words for people (`description`, `title`). A schema holds the
contracts nested in it under `$defs`, so a change inside a nested one changes the outer digest
too.

To change a contract: bump its version, export, and append `{"version", "shape"}` to its list, with
the digest that the failing test prints. Never edit an earlier entry.

That is checked against git, without the network: every list that `main` ever held has to be the
beginning of today's. It needs the history, which CI checks out whole. **In a clone of depth one it
cannot be seen,** by this or by anything else kept in the tree; the test skips there, and fails
in CI. It sees what reached `main`: a branch may still put right what it has not merged. Somebody
who rewrites `main` itself, or this test, gets past it. So does somebody who edits an entry inside
a merge of `main` into a branch and then moves `main` forward to that branch without a merge of its
own: a pull request with a merge commit, as `main` takes them, is seen.
"""

from __future__ import annotations

import itertools
import json
import os
import subprocess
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


def _no_git_variables() -> dict[str, str]:
    """`GIT_DIR` and its like, which git sets for hooks, would send every command elsewhere."""
    return {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}


def _asked(repo: Path, *words: str) -> str | None:
    """What git says, or None if it says nothing of use."""
    try:
        done = subprocess.run(
            ["git", "-C", str(repo), *words],
            capture_output=True,
            text=True,
            check=False,
            env=_no_git_variables(),
        )
    except OSError:
        return None
    return done.stdout.strip() if done.returncode == 0 else None


def edited_since(lock: Path) -> list[str] | None:
    """The entries that `main` has held and `lock` no longer holds in their place, each with the
    commit that had them. None if the history cannot be asked."""
    repo = lock.parent
    top = _asked(repo, "rev-parse", "--show-toplevel")
    if top is None or _asked(repo, "rev-parse", "--is-shallow-repository") != "false":
        return None
    name = lock.resolve().relative_to(Path(top).resolve()).as_posix()
    # What this branch shares with main; without such a remote, all that HEAD has behind it.
    base = _asked(repo, "merge-base", "HEAD", "origin/main") or "HEAD"
    commits = _asked(repo, "log", "--first-parent", "--format=%H", base, "--", f":(top){name}")
    if not commits:
        return None
    today = json.loads(lock.read_text(encoding="utf-8"))
    found: dict[str, str] = {}
    for commit in commits.split():
        written = _asked(repo, "show", f"{commit}:{name}")
        if written is None:
            continue  # the commit that took the file away
        for contract, entries in json.loads(written).items():
            if today.get(contract, [])[: len(entries)] != entries:
                found[contract] = commit[:12]
    return [f"{contract}, as it was in {commit}" for contract, commit in sorted(found.items())]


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


# ---------------------------------------------------------------- an edited past (gap 288)


def _git(repo: Path, *words: str) -> None:
    who = ["-c", "user.name=test", "-c", "user.email=test@example.invalid"]
    command = ["git", "-C", str(repo), *who, *words]
    subprocess.run(command, check=True, capture_output=True, env=_no_git_variables())


def _made_up(repo: Path, *lists: list[tuple[str, str]]) -> Path:
    """A repository with one commit for each list of entries of one contract."""
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "main")
    lock = repo / "versions.json"
    for number, entries in enumerate(lists):
        held = {"aoi": [{"version": v, "shape": s} for v, s in entries]}
        lock.write_text(json.dumps(held), encoding="utf-8")
        _git(repo, "add", "versions.json")
        _git(repo, "commit", "-q", "-m", str(number))
    return lock


OLD = ("0.1.0", "aaa")
NEW = ("0.2.0", "bbb")


def test_an_appended_version_is_no_edit_of_the_past(tmp_path: Path) -> None:
    lock = _made_up(tmp_path / "r", [OLD], [OLD, NEW])
    assert edited_since(lock) == []


@pytest.mark.parametrize(
    "now",
    [[("0.1.0", "zzz"), NEW], [NEW], [("0.1.1", "aaa"), NEW], [OLD]],
    ids=["shape", "dropped", "number", "taken back"],
)
def test_an_edited_entry_is_seen_committed_or_not(
    tmp_path: Path, now: list[tuple[str, str]]
) -> None:
    lock = _made_up(tmp_path / "r", [OLD], [OLD, NEW])
    held = {"aoi": [{"version": v, "shape": s} for v, s in now]}
    lock.write_text(json.dumps(held), encoding="utf-8")
    assert edited_since(lock)
    _git(lock.parent, "commit", "-q", "-am", "edited")
    assert edited_since(lock), "the commits before it still say what it was"


def test_what_a_branch_wrote_before_it_was_merged_may_still_change(tmp_path: Path) -> None:
    lock = _made_up(tmp_path / "r", [OLD])
    _git(lock.parent, "update-ref", "refs/remotes/origin/main", "HEAD")
    _git(lock.parent, "switch", "-q", "-c", "work")
    for shape in ("first try", "second try"):
        held = {"aoi": [{"version": e[0], "shape": e[1]} for e in (OLD, ("0.2.0", shape))]}
        lock.write_text(json.dumps(held), encoding="utf-8")
        _git(lock.parent, "commit", "-q", "-am", shape)
    assert edited_since(lock) == []


def test_a_clone_of_depth_one_cannot_see_an_edit(tmp_path: Path) -> None:
    """Nothing in it says what an entry was. Whatever the tree holds for that can be edited with
    the entry. So such a clone says that it cannot tell, and never that all is well."""
    lock = _made_up(tmp_path / "r", [OLD], [("0.1.0", "zzz")])
    assert edited_since(lock), "with its history the repository sees it"
    subprocess.run(
        ["git", "clone", "-q", "--depth", "1", f"file://{lock.parent}", str(tmp_path / "s")],
        check=True,
        capture_output=True,
    )
    assert edited_since(tmp_path / "s" / "versions.json") is None


def test_no_listed_version_was_ever_edited() -> None:
    edited = edited_since(LOCK)
    if edited is None:
        # CI checks out all of the history (fetch-depth: 0). If that is ever taken away, this
        # must not turn into a quiet skip there.
        assert not os.environ.get("CI"), "CI has no history: this cannot be checked"
        pytest.skip("no history here: an edit of an old entry cannot be seen")
    assert edited == [], "never edit an earlier entry of versions.json; append one"


def test_the_repository_asked_is_the_one_of_the_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Git sets `GIT_DIR` for hooks. The made-up commits of these tests may not go there."""
    lock = _made_up(tmp_path / "r", [OLD])
    other = _made_up(tmp_path / "other", [NEW])
    before = _asked(other.parent, "rev-parse", "HEAD")
    monkeypatch.setenv("GIT_DIR", str(other.parent / ".git"))
    _git(lock.parent, "commit", "-q", "--allow-empty", "-m", "more")
    assert edited_since(lock) == []
    monkeypatch.delenv("GIT_DIR")
    assert _asked(other.parent, "rev-parse", "HEAD") == before
