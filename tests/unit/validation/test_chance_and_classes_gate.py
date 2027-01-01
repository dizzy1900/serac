"""`transect_reach` and `volume_classes` of a stored forecast, worked out again from the members.

SYNTHETIC. The libraries are made up (`runout_synthetic.py`). A right forecast has to pass, and a
wrong one has to fail, also when the forecaster itself is wrong and agrees with its own file.
"""

from __future__ import annotations

import dataclasses
import json
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from tests.unit.models.runout_synthetic import library, paired_blocks, volume_law

from serac.domain.manifest import Provenance
from serac.models.runout import calibration_v2, ensemble_forecast, orderstats
from serac.models.runout.ensemble_forecast import EnsembleForecaster
from serac.models.runout.library import Library, LibraryManifest
from serac.validation import runout_v2
from serac.validation.result import Check, Suite

CHECK = runout_v2.CHANCE_CHECK


def _store(directory: Path, lib: Library) -> tuple[LibraryManifest, dict[str, Any]]:
    blocks = {k: v for k, v in paired_blocks().items() if k in ("grid30", "bed_alt")}
    used = {
        k: v
        for k, v in blocks.items()
        if (lib.manifest.grid if k == "grid30" else lib.manifest.bed)
    }
    saved = lib.save(directory, used)
    calibration_v2.write_reference(EnsembleForecaster(lib), directory)
    ids = saved.manifest.transect_ids
    tables = {
        name: runout_v2._read(directory / entry.file, ids)
        for name, entry in saved.manifest.blocks.items()
    }
    return saved.manifest, tables


def _stored(directory: Path) -> dict[str, Any]:
    text = (directory / "reference_forecast.json").read_text(encoding="utf-8")
    out: dict[str, Any] = json.loads(text)
    return out


def _problems(directory: Path, lib: Library) -> list[str]:
    manifest, tables = _store(directory, lib)
    return runout_v2.chance_and_class_problems(manifest, tables, _stored(directory))


def _few_large(keep: int, **options: Any) -> Library:
    """A library whose largest class holds only `keep` members."""
    lib = library(640, with_grid=False, with_bed=False, **options)
    large = lib.members.parameters["release_volume_m3"] >= ensemble_forecast.volume_class_edges()[3]
    return Library(lib.manifest, lib.members.take(~large | (np.cumsum(large) <= keep)))


LIBRARIES: dict[str, Callable[[], Library]] = {
    "as designed": lambda: library(640),
    "without other grids and beds": lambda: library(640, with_grid=False, with_bed=False),
    "with failed runs": lambda: library(640, failed=tuple(range(0, 60, 7))),
    "with many failed runs": lambda: library(640, failed=tuple(range(0, 640, 11))),
    "arrivals set by volume": lambda: library(640, volume_law, with_grid=False, with_bed=False),
    "a class widened a little": lambda: _few_large(100),
    "a class widened far": lambda: _few_large(3),
    "every class widened": lambda: library(300, with_grid=False, with_bed=False),
    "a class without numbers": lambda: library(128, with_grid=False, with_bed=False),
    "too small for any class": lambda: library(40, with_grid=False, with_bed=False),
    "of another design": lambda: library(
        640, with_grid=False, with_bed=False, design_hash="0" * 64
    ),
}


@pytest.mark.parametrize("name", LIBRARIES)
def test_a_right_forecast_passes(name: str, tmp_path: Path) -> None:
    lib = LIBRARIES[name]()
    assert _problems(tmp_path, lib) == []
    classes = _stored(tmp_path).get("volume_classes") or []
    if "widened" in name:
        assert any(c["widened"] for c in classes)
    if name in ("a class without numbers", "too small for any class"):
        assert any(c["runs_used"] == 0 for c in classes)


@pytest.fixture(scope="module")
def made(tmp_path_factory: pytest.TempPathFactory) -> tuple[Any, Any, dict[str, Any]]:
    directory = tmp_path_factory.mktemp("fields")
    manifest, tables = _store(directory, library(640, failed=tuple(range(0, 60, 7))))
    return manifest, tables, _stored(directory)


def _leaves(node: Any, path: tuple[Any, ...] = ()) -> list[tuple[Any, ...]]:
    if isinstance(node, dict):
        return [leaf for k, v in node.items() for leaf in _leaves(v, (*path, k))]
    if isinstance(node, list):
        return [leaf for k, v in enumerate(node) for leaf in _leaves(v, (*path, k))]
    return [path] if isinstance(node, int | float) else []


def test_every_number_of_the_two_fields_is_compared(made: tuple[Any, Any, dict[str, Any]]) -> None:
    """Move each in turn by a hundred-thousandth, flip each flag, and it is noticed."""
    manifest, tables, forecast = made
    assert runout_v2.chance_and_class_problems(manifest, tables, forecast) == []
    leaves = [
        (field, *leaf)
        for field in ("transect_reach", "volume_classes")
        for leaf in _leaves(forecast[field])
    ]
    assert len(leaves) > 250
    unnoticed = []
    for leaf in leaves:
        node: Any = forecast
        for key in leaf[:-1]:
            node = node[key]
        before = node[leaf[-1]]
        if isinstance(before, bool):
            node[leaf[-1]] = not before
        else:
            node[leaf[-1]] = before + 1 if isinstance(before, int) else before * 1.00001 + 1e-5
        if not runout_v2.chance_and_class_problems(manifest, tables, forecast):
            unnoticed.append(leaf)
        node[leaf[-1]] = before
    assert not unnoticed


def _edit(forecast: dict[str, Any], what: str) -> None:
    group = forecast["volume_classes"][3]
    if what == "a place dropped":
        del forecast["transect_reach"][2]
    elif what == "a place dropped from a class":
        del group["transect_reach"][2]
    elif what == "an arrival dropped from a class":
        del group["transect_arrivals"][0]
    elif what == "the chances dropped":
        del forecast["transect_reach"]
    elif what == "the classes dropped":
        del forecast["volume_classes"]
    elif what == "a class dropped":
        del forecast["volume_classes"][3]
    elif what == "two classes swapped":
        first, second = forecast["volume_classes"][:2]
        first["transect_arrivals"], second["transect_arrivals"] = (
            second["transect_arrivals"],
            first["transect_arrivals"],
        )
    elif what == "a warning dropped":
        group["shortfalls"] = ["nothing is missing"]
    elif what == "a central value given":
        group["volume_m3"]["best"] = 1.2e8
    elif what == "another number in the words":
        notes = group["transect_arrivals"][0]["arrival_time_min"]["notes"]
        group["transect_arrivals"][0]["arrival_time_min"]["notes"] = notes.replace(
            "Rank ", "Rank 1"
        )
    elif what == "other sampling limits":
        p = forecast["transect_reach"][0]["probability"]
        p["notes"] = p["notes"].replace("Sampling limits 0.", "Sampling limits 0.0")
    elif what == "something nobody worked out":
        group["transect_arrivals"][0]["peak_discharge_m3s"] = {"low": 1.0, "high": 2.0}
    else:
        raise AssertionError(what)


@pytest.mark.parametrize(
    "what",
    [
        "a place dropped",
        "a place dropped from a class",
        "an arrival dropped from a class",
        "the chances dropped",
        "the classes dropped",
        "a class dropped",
        "two classes swapped",
        "a warning dropped",
        "a central value given",
        "another number in the words",
        "other sampling limits",
        "something nobody worked out",
    ],
)
def test_an_edited_forecast_is_noticed(made: tuple[Any, Any, dict[str, Any]], what: str) -> None:
    manifest, tables, forecast = made
    changed = json.loads(json.dumps(forecast))
    _edit(changed, what)
    assert changed != forecast
    assert runout_v2.chance_and_class_problems(manifest, tables, changed)


def _one_rank_in(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        orderstats, "tail_rank", lambda known, failed=0: (known + failed + 1) // 20 + 1
    )


def _failed_runs_forgotten(monkeypatch: pytest.MonkeyPatch) -> None:
    right = orderstats.order_bounds
    monkeypatch.setattr(ensemble_forecast, "order_bounds", lambda values, failed=0: right(values))


def _narrow_limits(monkeypatch: pytest.MonkeyPatch) -> None:
    right = orderstats.clopper_pearson
    monkeypatch.setattr(
        ensemble_forecast, "clopper_pearson", lambda count, n: right(count, n, confidence=0.9)
    )


def _other_edges(monkeypatch: pytest.MonkeyPatch) -> None:
    low, *_, high = ensemble_forecast.volume_class_edges()
    edges = tuple(float(v) for v in np.linspace(low, high, 5))
    monkeypatch.setattr(ensemble_forecast, "volume_class_edges", lambda: edges)


def _no_allowance(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(EnsembleForecaster, "_allowance", lambda self, tid: (0.0, 0.0))


def _horizon_ignored(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ensemble_forecast, "CUT_OFF_MAX", 1.0)


def _words(change: Callable[[str], str]) -> Callable[[pytest.MonkeyPatch], None]:
    """A forecaster whose numbers are right and whose notes are not."""

    def patch(monkeypatch: pytest.MonkeyPatch) -> None:
        right = ensemble_forecast._range

        def wrong(*args: Any) -> Any:
            *numbers, notes = args if len(args) == 5 else (*args, None)
            return right(*numbers, notes and change(notes))

        monkeypatch.setattr(ensemble_forecast, "_range", wrong)

    return patch


def _regimes_swapped(notes: str) -> str:
    return re.sub(
        r"(If regime A [^:]*: )(.*?\))(\. If regime B [^:]*: )(.*?\))", r"\1\4\3\2", notes
    )


def _constant(name: str, text: Any) -> Callable[[pytest.MonkeyPatch], None]:
    return lambda monkeypatch: monkeypatch.setattr(ensemble_forecast, name, text)


WRONG_WORDS = {
    "the regimes swapped": _words(_regimes_swapped),
    "a claim added": _words(lambda notes: f"{notes} This class is the most likely one."),
    "another count held": _words(lambda notes: notes.replace("It held only 1", "It held only 2")),
    "another range": _words(lambda notes: notes.replace("its edges to ", "its edges to 1")),
    "the classes called likely": _constant("CLASSES_ARE_A_CONVENTION", "Class 4 is most likely."),
    "the share called proven": _constant("REACH_IS_A_SHARE", "The chances are proven."),
    "another source": _constant("MODEL_SOURCE_REF", "somebody-else"),
    "what the limits mean": _constant("_what_limits_mean", lambda regimes: "They cover it all."),
}


@pytest.mark.parametrize("what", WRONG_WORDS)
def test_a_forecaster_with_right_numbers_and_wrong_words_is_noticed(
    what: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    lib = _few_large(100)
    WRONG_WORDS[what](monkeypatch)
    assert _problems(tmp_path, lib)


def test_a_library_of_one_regime_passes_and_has_to_say_so(tmp_path: Path) -> None:
    lib = library(1200, with_grid=False, with_bed=False)
    lib = Library(lib.manifest, lib.members.take(lib.members.parameters["mu"] < 0.02))
    assert _problems(tmp_path, lib) == []
    assert "Nothing is known about the other" in json.dumps(_stored(tmp_path)["transect_reach"])


@pytest.mark.parametrize(
    "fault",
    [
        _one_rank_in,
        _failed_runs_forgotten,
        _narrow_limits,
        _other_edges,
        _no_allowance,
        _horizon_ignored,
    ],
)
def test_a_forecaster_that_is_wrong_is_noticed_though_it_agrees_with_its_file(
    fault: Callable[[pytest.MonkeyPatch], None], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fault(monkeypatch)
    assert _problems(tmp_path, library(640, failed=tuple(range(0, 60, 7))))


# -- what the suite says ---------------------------------------------------------------------------


def _run(repo_root: Path, directory: Path) -> Check:
    suite = Suite("runout", repo_root)
    runout_v2.run_checks(suite, repo_root, directory, provenance=Provenance.synthetic)
    [found] = [c for c in suite.result().checks if c.name == CHECK]
    return found


def test_without_a_stored_forecast_it_says_that_nothing_was_checked(
    repo_root: Path, tmp_path: Path
) -> None:
    check = _run(repo_root, tmp_path)
    assert not check.ok and not check.failed and check.details.startswith("NOT CHECKED")


def test_a_forecast_without_its_library_is_an_error(repo_root: Path, tmp_path: Path) -> None:
    (tmp_path / "reference_forecast.json").write_text("{}", encoding="utf-8")
    assert _run(repo_root, tmp_path).failed


def test_the_suite_checks_the_file_and_not_the_rebuilt_forecast(
    repo_root: Path, tmp_path: Path
) -> None:
    """Already while the library waits for its verification block."""
    _store(tmp_path, library(640, with_grid=False, with_bed=False))
    sound = _run(repo_root, tmp_path)
    assert sound.ok and "4 volume classes" in sound.details
    forecast = _stored(tmp_path)
    forecast["volume_classes"][0]["transect_reach"][0]["runs_arrived"] -= 1
    (tmp_path / "reference_forecast.json").write_text(json.dumps(forecast), encoding="utf-8")
    assert _run(repo_root, tmp_path).failed
    (tmp_path / "reference_forecast.json").write_text("[1, 2]", encoding="utf-8")
    assert _run(repo_root, tmp_path).failed


def test_allowances_without_their_table_are_noticed(tmp_path: Path) -> None:
    lib = library(640)
    manifest, tables = _store(tmp_path, lib)
    del tables["grid30"]
    assert runout_v2.chance_and_class_problems(manifest, tables, _stored(tmp_path))


def test_the_gate_calls_nothing_of_the_forecaster(
    made: tuple[Any, Any, dict[str, Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    def no(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("the forecaster was called")

    for name in ("order_bounds", "clopper_pearson", "volume_class_edges", "class_label"):
        monkeypatch.setattr(ensemble_forecast, name, no)
    for name in ("select", "forecast", "_reach", "_arrival"):
        monkeypatch.setattr(EnsembleForecaster, name, no)
    for name in ("order_bounds", "tail_rank", "binomial_upper_tail"):
        monkeypatch.setattr(orderstats, name, no)
    manifest, tables, forecast = made
    assert runout_v2.chance_and_class_problems(manifest, tables, forecast) == []


def test_members_moved_over_an_edge_change_the_answer(tmp_path: Path) -> None:
    """The forecast is of the members as they were drawn."""
    lib = library(640, with_grid=False, with_bed=False)
    manifest, tables = _store(tmp_path, lib)
    volume = tables["library"].parameters["release_volume_m3"].copy()
    volume[0] = 1.9e8 if volume[0] < 9.0e7 else 1.1e7
    moved = dataclasses.replace(
        tables["library"],
        parameters={**tables["library"].parameters, "release_volume_m3": volume},
    )
    assert runout_v2.chance_and_class_problems(manifest, {"library": moved}, _stored(tmp_path))
