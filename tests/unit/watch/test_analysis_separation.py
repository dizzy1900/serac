"""v2 output must land beside the v1 evidence, never on it, and must use one track's products."""

from __future__ import annotations

import inspect
from pathlib import Path

import pytest

from serac.errors import SeracError
from serac.models.watch import watch_reports_dir
from serac.models.watch.aggregate import watch_cube_path
from serac.models.watch.mintpy_prep import mintpy_inputs_dir, product_dirs
from serac.models.watch.mintpy_run import _heading_from_products, mintpy_dir
from serac.models.watch.plan import network_plan_path

AOI = "fictional"


def test_nothing_the_pipeline_writes_can_land_on_v1_evidence(tmp_path: Path) -> None:
    assert watch_reports_dir(tmp_path) == tmp_path / "watch" / "v2"
    for path in (
        network_plan_path(tmp_path, AOI),
        mintpy_inputs_dir(tmp_path, AOI),
        mintpy_dir(tmp_path, AOI),
        watch_cube_path(tmp_path, AOI),
    ):
        assert "v2" in path.relative_to(tmp_path).parts, path


def test_no_watch_module_builds_a_v1_report_path_by_hand() -> None:
    """Every report path goes through `watch_reports_dir`; a literal would overwrite v1."""
    import serac.cli_watch
    import serac.models.watch as package

    sources = [Path(inspect.getfile(serac.cli_watch))]
    sources += sorted(Path(inspect.getfile(package)).parent.glob("*.py"))
    for source in sources:
        if source.name == "__init__.py":
            continue
        assert 'reports_dir / "watch"' not in source.read_text(encoding="utf-8"), source.name
        assert '(reports_dir) / "watch"' not in source.read_text(encoding="utf-8"), source.name


def test_products_of_another_track_are_not_mixed_into_the_stack(tmp_path: Path) -> None:
    """The v1 crops stay on disk under the same AOI; a v2 stack must not swallow them.

    Path 56 sorts first, so taking "the first product" would also hand a path-129 run the
    heading of the wrong orbit.
    """
    root = tmp_path / "raw" / "hyp3_burst_insar" / AOI
    for product, heading in (
        ("S1_056_20200101_20200113", "-12.7"),
        ("S1_129_20200106_20200118", "-10.0"),
    ):
        (root / product).mkdir(parents=True)
        (root / product / f"{product}.txt").write_text(f"Heading: {heading}\n", encoding="utf-8")
    assert [p.name for p in product_dirs(tmp_path, AOI, 129)] == ["S1_129_20200106_20200118"]
    assert _heading_from_products(tmp_path, AOI, 129) == pytest.approx(350.0)
    with pytest.raises(SeracError, match="path 19"):
        product_dirs(tmp_path, AOI, 19)
