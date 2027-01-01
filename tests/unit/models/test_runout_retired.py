"""Gap 256: the older v0 commands refuse without an explicit flag, and say what they are.

Nothing here runs the solver on the corridor: every function behind a command is replaced.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

import pytest
from tests.unit.models.test_runout_side_outflow import _parameters, _with_side_valley
from typer.testing import CliRunner

from serac.cli import app
from serac.models.runout import driver, study
from serac.models.runout.params import SolverSettings
from serac.models.runout.retired import FLAG, NOTICE
from serac.models.runout.summary import summarise_ensemble


@pytest.fixture
def scripts(repo_root: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Any]:
    """`scripts/` is not a package, and some of its scripts import each other by name."""
    monkeypatch.syspath_prepend(str(repo_root / "scripts"))
    before = set(sys.modules)

    def load(name: str) -> ModuleType:
        path = repo_root / "scripts" / f"{name}.py"
        spec = importlib.util.spec_from_file_location(f"{name}_retired_test", path)
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    yield load
    for name in set(sys.modules) - before:
        if name.startswith("runout_"):
            del sys.modules[name]


def _forbidden(*_: object, **__: object) -> Any:
    raise AssertionError("ran without the flag")


def test_the_notice_says_what_the_output_is() -> None:
    for words in ("NOT A FORECAST", "retired", "refused", "L11"):
        assert words in NOTICE


@pytest.mark.parametrize("command", ["run", "study"])
def test_the_command_refuses_without_the_flag(
    repo_root: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, command: str
) -> None:
    monkeypatch.setattr(study, "run_study", _forbidden)
    monkeypatch.setattr(driver, "run_ensemble", _forbidden)
    args = ["runout", command, "--repo", str(repo_root), "--reports-dir", str(tmp_path)]
    result = CliRunner().invoke(app, args)
    assert result.exit_code == 1
    assert NOTICE in result.stderr and FLAG in result.stderr
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("command", ["run", "study"])
def test_with_the_flag_the_command_warns_first_and_passes_the_notice_on(
    repo_root: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, command: str
) -> None:
    seen: list[object] = []

    def record(*_: object, **kwargs: object) -> tuple[Path, Path]:
        sys.stderr.write("started\n")
        seen.append(kwargs["notice"])
        return tmp_path, tmp_path

    monkeypatch.setattr(study, "run_study", record)
    monkeypatch.setattr(driver, "run_ensemble", record)
    args = ["runout", command, "--repo", str(repo_root), FLAG]
    result = CliRunner().invoke(app, args)
    assert result.exit_code == 0, result.output
    assert seen == [NOTICE]
    assert 0 <= result.stderr.index(NOTICE) < result.stderr.index("started")


@pytest.mark.parametrize(
    ("name", "argv", "inner"),
    [
        ("runout_range_study", ["run"], "run"),
        ("runout_range_study", ["verify"], "verify"),
        ("runout_range_cos_probe", [], "channel"),
        ("runout_cascade_report", [], "build_payload"),
        ("runout_dclaw_case", ["inputs", "x"], "inputs"),
        ("runout_dclaw_case", ["read", "x", "water"], "read"),
    ],
)
def test_the_script_refuses_without_the_flag(
    scripts: Any, monkeypatch: pytest.MonkeyPatch, name: str, argv: list[str], inner: str
) -> None:
    module = scripts(name)
    monkeypatch.setattr(module, inner, _forbidden)
    if name == "runout_range_cos_probe":
        monkeypatch.setattr(module.study, "simulate", _forbidden)
    with pytest.raises(SystemExit) as refused:
        module.main(argv)
    assert NOTICE in str(refused.value) and FLAG in str(refused.value)


def test_the_range_study_runs_with_the_flag_and_warns(
    scripts: Any, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    module = scripts("runout_range_study")
    ran: list[str] = []
    monkeypatch.setattr(module, "run", lambda _workers: ran.append("run"))
    monkeypatch.setattr(module, "verify", lambda: ran.append("verify"))
    module.main(["run", FLAG])
    module.main(["verify", FLAG])
    assert ran == ["run", "verify"]
    assert capsys.readouterr().err.count(NOTICE) == 2


def test_the_cascade_report_writes_the_notice(
    repo_root: Path, scripts: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    module = scripts("runout_cascade_report")
    reports = tmp_path / "reports" / "runout"
    committed = repo_root / "reports" / "runout"
    old = (committed / module.SUPERSEDED).read_text(encoding="utf-8")
    (reports / module.SUPERSEDED).parent.mkdir(parents=True)
    (reports / module.SUPERSEDED).write_text(old, encoding="utf-8")
    payload = json.loads((committed / "cascade_v0.json").read_text(encoding="utf-8"))
    monkeypatch.setattr(module, "build_payload", lambda *_: payload)
    module.main([str(tmp_path), FLAG])
    assert json.loads((reports / "cascade_v0.json").read_text())["notice"] == NOTICE
    page = (reports / "CASCADE_V0.md").read_text(encoding="utf-8")
    assert page.index(NOTICE) < page.index(payload["disclaimer"])


def test_every_index_row_carries_the_notice() -> None:
    task = driver.MemberTask(
        index=0,
        run_id="m0000",
        resolution_m=90.0,
        parameters=None,  # type: ignore[arg-type]
        settings=None,  # type: ignore[arg-type]
        notice=NOTICE,
    )

    class Outcome:
        run_id, input_hash, cached, valid, directory = "m0000", "h", False, True, Path("d")
        flag_reasons: tuple[str, ...] = ()
        run_json = {
            "solver": {"version": "x"},
            "terrain": {"dem_sha256": "d"},
            "parameters": {},
            "mass_balance": {},
            "results": {},
            "timing": {"solver_wall_s": 0.0},
        }

    row = driver.summarise(task, Outcome())  # type: ignore[arg-type]
    assert row["notice"] == NOTICE


def test_the_study_writes_the_notice(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    class Result:
        terrain = SimpleNamespace(grid=SimpleNamespace(epsg=32645))

        def as_dict(self) -> dict[str, Any]:
            return {}

    monkeypatch.setattr(study, "run_one", lambda *_, **__: Result())
    monkeypatch.setattr(study, "load_frame", lambda *_: None)
    monkeypatch.setattr(study, "transect_chainages", lambda *_: [])
    paths = study.run_study(tmp_path, resolutions=(90.0,), reports_dir=tmp_path, notice=NOTICE)
    assert [json.loads(path.read_text())["notice"] for path in paths] == [NOTICE, NOTICE]


def test_a_member_and_its_ledger_rows_say_the_notice_first(tmp_path: Path) -> None:
    """A made-up valley, not the corridor."""
    ground = _with_side_valley(tmp_path)
    runner = driver._NoticedRunner(tmp_path, ground, aoi_id="open", notice=NOTICE)
    settings = SolverSettings(resolution_m=30.0, max_time_s=60.0)
    outcome = runner.run("m0000", _parameters(), settings)
    assert outcome.run_json["assumptions"][0] == NOTICE
    ledger = (tmp_path / "data" / "manifest.jsonl").read_text(encoding="utf-8").splitlines()
    assert ledger
    assert all(json.loads(row)["notes"].startswith(NOTICE) for row in ledger)


def test_a_summary_of_noticed_members_says_so(tmp_path: Path) -> None:
    row = {"index": 0, "valid": False, "flag_reasons": [], "notice": NOTICE}
    (tmp_path / driver.INDEX_FILENAME).write_text(json.dumps(row) + "\n", encoding="utf-8")
    assert summarise_ensemble(tmp_path, tmp_path, write=False)["notice"] == NOTICE
