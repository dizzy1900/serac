"""The v2 gates of `validate-runout` (`reports/runout_v2/PREREGISTRATION.md`, section 4).

Two rules, both learned from v0:

* **A verdict is worked out here, from numbers.** The outcome tables are read again and every rank,
  miss, share and score is recomputed with code written apart from the forecaster's. The forecaster
  is called only to obtain the forecast it would really publish. A stored number that differs from
  the recomputed one is an error, and no stored flag is read.
* **Thresholds are constants of this file.** Changing one is a visible change to a gate.

Until an ensemble exists there is nothing to score. The suite then warns that the statistical gates
are unscored. What can be checked before launch is checked: the pre-registration, the frozen design
and the v0.2.0 evidence.

This module must not run torch (`serac.models.runout.assumptions`).
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
from typing import Any

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
from numpy.typing import NDArray

from serac.domain.forecast import CascadeForecast
from serac.domain.manifest import Provenance
from serac.models.runout.bed_check import (
    MAP_SHA256,
    map_sha256,
    mapped_corridor,
    measure,
)
from serac.models.runout.bed_choice import BED_SHA256, WrongBedError, tree_bed
from serac.models.runout.calibration_page import RENDERED_FILENAME, render
from serac.models.runout.calibration_v2 import (
    REFERENCE_FILENAME,
    forecast_latency_s,
    reference_forecast,
)
from serac.models.runout.corridor import load_frame, transect_chainages
from serac.models.runout.design_v2 import (
    BLOCKS,
    DESIGN_V2_DIR,
    DESIGN_V2_FILENAME,
    PRIORS,
    block,
    block_indices,
    design_hash,
    design_text,
    member,
    member_values,
)
from serac.models.runout.ensemble_forecast import (
    CALIBRATION_FILENAME,
    EnsembleForecaster,
    VerificationFailedError,
)
from serac.models.runout.errors import SolverVersionMismatchError
from serac.models.runout.library import (
    LIBRARY_MANIFEST,
    Library,
    LibraryError,
    LibraryManifest,
    solver_source_sha256,
)
from serac.models.runout.params import (
    SOLVER_VERSION,
    SUPERSEDED_SOLVER_VERSIONS,
)
from serac.models.runout.preregistration import (
    PREREGISTRATION_FILENAME,
    amendments,
    history_problems,
    recorded,
    text_problems,
)
from serac.models.runout.terrain import DEFAULT_AOI
from serac.validation.result import Suite

F64 = NDArray[np.float64]
BOOL = NDArray[np.bool_]

EVIDENCE_FILENAME = "evidence_v0.2.0.json"

COVERAGE = (0.85, 0.95)
MISS_RATE = (0.02, 0.08)
MIN_ARRIVED = 100
MIN_SHARE_TO_NEED_ARRIVALS = 0.10
MASS_ERROR_MAX = 1e-9
CLIP_FREE_AFTER_S = 300.0
FLAGGED_MAX = 0.05
FAILED_MAX = 0.02
PAIRED_MEDIAN_MAX = 0.10
PAIRED_P90_MAX = 0.20
PAIRED_DISAGREE_MAX = 3
DEPTH_MEDIAN_MAX = 0.20
DEPTH_P90_MAX = 0.40
STEP_MAX = 0.05
CUT_OFF_MAX = 0.10
SLAB_HALF_WIDTH_M = 125.0
ARRIVAL_DEPTH_M = 0.5
RETRY_CFL = 0.5
LATENCY_MAX_S = 2.0
IOU_MIN = 0.70
MAE_MAX_S = 90.0
DISTINCT_BOUNDS_FROM = 59
FOLDS = 8
REGION_TAIL = Fraction(1, 200)
WET_M = 1.0
SPLIT_MU = 0.02
VOLUME_CLASSES = 4
CLASS_MEMBERS = 128
WIDENING = 1.05
TOO_FEW_FOR_TAIL = 19
OPEN_END = "The upper end is the horizon: read it as 'at least'."
"""Said of the published bound itself. The notes also say "at least" of a single regime."""
SAMPLING_LIMITS = re.compile(r"Sampling limits (\d\.\d\d) to (\d\.\d\d)\.")
SOURCE = "serac-swe-voellmy-ensemble-v2"
REGIME_MEANS = {"A": "mu below 0.02", "B": "mu from 0.02"}
FIXED_SENTENCES = (
    "The chance of arrival in transect_reach is a share of the simulations, not a proven "
    "probability. A transect listed under transect_arrivals is one that at least one member "
    "reached, however unlikely, and one that no member reached is not shown to be safe.",
    "A class without numbers is not ruled out, and one with many members is not supported by "
    "that. Each class is an equal part of the logarithm of the range that the simulations were "
    "drawn from. No class is called likely: how many members fall in one is a convention of the "
    "design, and no evidence about the size of the slide. Whether the classes are needed, and "
    "whether their bounds hold, has not been tested (test A of the preregistration, amendment "
    "18).",
)
"""What a forecast has to say of the chances, and of the classes. Written out here a second time, so
that a change of the forecaster's words is noticed."""


@dataclass(frozen=True)
class _Table:
    """One parquet table, read without the forecast module's own reader."""

    seed: NDArray[np.int64]
    index: NDArray[np.int64]
    parameters: dict[str, F64]
    status: NDArray[np.str_]
    arrival: F64
    outflow: F64
    lateral: F64
    on_added_ground: F64
    mass_error: F64
    last_clip: F64
    end_status: NDArray[np.str_]
    depth_bins: F64
    peak_depth: F64
    runout: F64
    runout_open: BOOL
    release_entry: F64
    final_advance: F64
    cfl: F64
    first_2cm: F64
    first_2m: F64
    stored: pa.Table
    """Every column as it is on disk."""

    def cut_off(self, which: BOOL) -> F64:
        """At each transect, the share cut off of the members that arrive or still might."""
        censored = (self.status[which] == "censored").sum(axis=0)
        possible = censored + self.arrived[which].sum(axis=0)
        out: F64 = censored / np.maximum(possible, 1)
        return out

    @property
    def failed(self) -> BOOL:
        out: BOOL = (self.status == "failed").all(axis=1)
        return out

    @property
    def arrived(self) -> BOOL:
        out: BOOL = self.status == "arrived"
        return out

    def regime(self, name: str) -> BOOL:
        low: BOOL = self.parameters["mu"] < SPLIT_MU
        return {"all": np.ones_like(low), "A": low, "B": ~low}[name]


def _read(path: Path, ids: list[str]) -> _Table:
    stored = pq.read_table(path)

    def numbers(name: str) -> F64:
        values = stored[name].to_pylist()
        return np.asarray([math.nan if v is None else v for v in values], dtype=np.float64)

    return _Table(
        seed=np.asarray(stored["seed"].to_pylist(), dtype=np.int64),
        index=np.asarray(stored["index"].to_pylist(), dtype=np.int64),
        parameters={p.name: numbers(p.name) for p in PRIORS},
        status=np.stack([np.asarray(stored[f"status:{t}"].to_pylist()) for t in ids], axis=1),
        arrival=np.stack([numbers(f"arrival_s:{t}") for t in ids], axis=1),
        outflow=numbers("outflow_m3"),
        lateral=numbers("lateral_outflow_m3"),
        on_added_ground=numbers("added_ground_m3"),
        mass_error=numbers("mass_error"),
        last_clip=numbers("last_clip_s"),
        end_status=np.asarray(stored["end_status"].to_pylist()),
        depth_bins=np.asarray(stored["max_depth_bins_m"].to_pylist(), dtype=np.float64),
        peak_depth=np.stack([numbers(f"peak_depth_m:{t}") for t in ids], axis=1),
        runout=numbers("runout_m"),
        runout_open=np.asarray(stored["runout_open"].to_pylist(), dtype=bool),
        release_entry=numbers("release_entry_m"),
        final_advance=numbers("final_advance_m"),
        cfl=numbers("cfl"),
        first_2cm=np.stack([numbers(f"first_2cm_s:{t}") for t in ids], axis=1),
        first_2m=np.stack([numbers(f"first_2m_s:{t}") for t in ids], axis=1),
        stored=stored,
    )


# -- arithmetic of this module's own ---------------------------------------------------------------


def _bounds(times: F64, failed: int) -> tuple[float, float, int]:
    """`(low, high, rank)`; infinite where the failed members could hide the bound."""
    ordered = np.sort(times)
    rank = (len(ordered) + failed + 1) // 20
    place = max(rank, 1) - failed
    if place < 1:
        return -math.inf, math.inf, rank
    return float(ordered[place - 1]), float(ordered[len(ordered) - place]), rank


def _region(weights: list[int]) -> tuple[int, int]:
    """Equal-tailed 99 % region of a law given as integer weights."""
    total, running, low, high = sum(weights), 0, None, len(weights) - 1
    for x, weight in enumerate(weights):
        running += weight
        if low is None and Fraction(running, total) > REGION_TAIL:
            low = x
        if Fraction(running, total) >= 1 - REGION_TAIL:
            high = x
            break
    return low or 0, high


def _miss_region(known: int, place: int, fresh: int) -> tuple[int, int]:
    """Where the `place`-th smallest of `known` falls among `fresh` more, counted exactly."""
    return _region(
        [
            math.comb(x + place - 1, x) * math.comb(fresh - x + known - place, fresh - x)
            for x in range(fresh + 1)
        ]
    )


def _arrival_region(of: int, fresh: int, together: int) -> tuple[int, int]:
    return _region(
        [
            math.comb(fresh, x) * math.comb(of, together - x) if x <= together else 0
            for x in range(fresh + 1)
        ]
    )


def _at_least(k: int, n: int, p: float) -> float:
    """`P(Binomial(n, p) >= k)` by summing the smaller side."""
    if p <= 0.0 or p >= 1.0:
        return float(p >= 1.0 or k <= 0)
    ratio, base = math.log(p), math.log1p(-p)
    return math.fsum(
        math.exp(
            math.lgamma(n + 1)
            - math.lgamma(i + 1)
            - math.lgamma(n - i + 1)
            + i * ratio
            + (n - i) * base
        )
        for i in range(k, n + 1)
    )


def _is_exact_interval(low: float, high: float, count: int, n: int, failed: int = 0) -> bool:
    """Whether two limits satisfy the equations that define a 95 % Clopper-Pearson interval.

    For the upper one, `failed` more are taken to have arrived.
    """
    most = count + failed
    lower = low == 0.0 if count == 0 else abs(_at_least(count, n, low) - 0.025) < 1e-6
    upper = high == 1.0 if most == n else abs(_at_least(most + 1, n, high) - 0.975) < 1e-6
    return lower and upper


def _same(stored: Any, found: Any) -> bool:
    if found is None or isinstance(found, str):
        return bool(stored == found)
    if isinstance(stored, bool) or not isinstance(stored, int | float):
        return False
    return math.isclose(stored, found, rel_tol=1e-9, abs_tol=1e-9)


def differences(stored: Any, found: Any, where: str = "report") -> list[str]:
    """Where the stored numbers are not the recomputed ones. A verdict is not a number we made."""
    if isinstance(found, dict):
        if not isinstance(stored, dict):
            return [f"{where}: missing"]
        out = [f"{where}.{k}: not recomputed" for k in stored if k not in found]
        return out + [
            d for k, v in found.items() for d in differences(stored.get(k), v, f"{where}.{k}")
        ]
    if isinstance(found, list):
        if not isinstance(stored, list) or len(stored) != len(found):
            return [f"{where}: {stored} is not {len(found)} entries"]
        return [
            d
            for k, (a, b) in enumerate(zip(stored, found, strict=True))
            for d in differences(a, b, f"{where}[{k}]")
        ]
    return [] if _same(stored, found) else [f"{where}: file says {stored}, tables say {found}"]


def _listed(problems: list[str], fine: str) -> str:
    if not problems:
        return fine
    more = f"; and {len(problems) - 4} more" if len(problems) > 4 else ""
    return "; ".join(problems[:4]) + more


# -- before launch ---------------------------------------------------------------------------------


def _check_before_launch(suite: Suite, repo: Path) -> None:
    directory = repo / DESIGN_V2_DIR
    path = directory / PREREGISTRATION_FILENAME
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    wrong = text_problems(text)
    suite.check(
        "v2.preregistration_unchanged",
        not wrong,
        _listed(wrong, f"as first committed, with {len(amendments(text))} amendments appended"),
    )
    history = history_problems(repo, DESIGN_V2_DIR, text)
    if history is None:
        suite.warn(
            "v2.preregistration_history",
            False,
            "git is missing or does not hold the commit of the pre-registration, so the file was "
            "checked only against itself",
        )
    else:
        suite.check(
            "v2.preregistration_history",
            not history,
            _listed(history, "every committed version is a beginning of this one"),
        )
    design = directory / DESIGN_V2_FILENAME
    suite.check(
        "v2.design_matches_code",
        design.exists() and design.read_text(encoding="utf-8") == design_text(),
        f"{design.name} must be exactly what `write_design` writes",
    )

    evidence = directory / EVIDENCE_FILENAME
    problems = []
    try:
        listed = json.loads(evidence.read_text(encoding="utf-8"))["sha256"]
    except (OSError, ValueError, KeyError) as exc:
        listed, problems = {}, [f"{evidence}: {exc!r}"]
    for name, expected in listed.items():
        file = repo / name
        actual = hashlib.sha256(file.read_bytes()).hexdigest() if file.exists() else "missing"
        if actual != expected:
            problems.append(f"{name} is {actual}")
    suite.check(
        "v2.v020_evidence_unchanged",
        not problems and bool(listed),
        _listed(problems, f"{len(listed)} files as committed"),
    )


def _check_bed(suite: Suite, repo: Path) -> None:
    """The constants must be the map in this tree and the bed that is built from it."""
    try:
        found_map = map_sha256(repo)
    except OSError as exc:
        found_map = f"unreadable ({exc})"
    suite.check(
        "v2.map_is_the_named_one",
        found_map == MAP_SHA256,
        f"the corridor, centreline and transects in data/aoi are {found_map[:80]} and the code "
        f"names {MAP_SHA256}",
    )
    try:
        bed = tree_bed(repo, 60.0)
        found = measure(bed, mapped_corridor(repo, bed))
    except WrongBedError as exc:
        suite.check("v2.bed_is_the_named_one", False, str(exc))
        return
    except (OSError, ValueError, RuntimeError) as exc:
        suite.warn(
            "v2.bed_is_the_named_one",
            False,
            f"the corridor elevation model cannot be read here ({type(exc).__name__}), so the bed "
            f"was not built and BED_SHA256 {BED_SHA256[:12]} was not checked",
        )
        return
    suite.check(
        "v2.bed_is_the_named_one",
        found.fingerprint == BED_SHA256,
        f"the tree builds bed {found.fingerprint[:12]} and the code names {BED_SHA256[:12]}; "
        f"{found.edge_fill_volume_m3:.3g} m3 of fill in basins at the corridor's edge, "
        f"{found.river_fill_max_m:.1f} m deepest in the river; fit for an ensemble: "
        f"{found.acceptable}" + "".join(f"; {problem}" for problem in found.problems),
    )


# -- the library -----------------------------------------------------------------------------------


def run_checks(
    suite: Suite,
    repo: Path,
    directory: Path | None = None,
    *,
    provenance: Provenance = Provenance.derived,
) -> None:
    """Every v2 gate that has something to judge. Tests pass `Provenance.synthetic`."""
    _check_before_launch(suite, repo)
    _check_bed(suite, repo)
    directory = directory or repo / DESIGN_V2_DIR
    path = directory / LIBRARY_MANIFEST
    if not path.exists():
        _check_no_stray_forecast(suite, directory)
        suite.warn(
            "v2.library_present",
            False,
            f"{path} missing: no v2 ensemble has been run, so no v2 forecast can be made and the "
            "statistical gates are unscored",
        )
        return
    try:
        manifest = LibraryManifest.model_validate_json(path.read_text(encoding="utf-8"))
        tables = {}
        for name, entry in manifest.blocks.items():
            file = directory / entry.file
            found = hashlib.sha256(file.read_bytes()).hexdigest()
            if found != entry.sha256:
                raise LibraryError(f"{entry.file} has sha256 {found}, manifest {entry.sha256}")
            tables[name] = _read(file, manifest.transect_ids)
        reference = (directory / REFERENCE_FILENAME).read_text(encoding="utf-8")
        forecaster = EnsembleForecaster.load(directory, allow_superseded=True)
    except (OSError, ValueError, KeyError) as exc:
        suite.check("v2.library_loads", False, f"{type(exc).__name__}: {exc}")
        return
    rebuilt = reference_forecast(forecaster)
    suite.check(
        "v2.library_loads",
        rebuilt.model_dump_json(indent=2) + "\n" == reference,
        f"{len(tables)} tables match their sha256; the forecast from disk must equal "
        f"{REFERENCE_FILENAME}, made from the library in memory, byte for byte",
    )
    suite.check(
        "v2.provenance",
        manifest.provenance == provenance,
        f"the library says it is {manifest.provenance}",
    )
    if provenance == Provenance.derived:
        text = (repo / DESIGN_V2_DIR / PREREGISTRATION_FILENAME).read_text(encoding="utf-8")
        named = recorded(text, "Library outcome table")
        suite.check(
            "v2.library_is_the_recorded_one",
            named == manifest.blocks["library"].sha256,
            f"the launch record names {named or 'no library'}",
        )
    _check_solver(suite, manifest, forecaster.library)
    _check_manifest(suite, repo, manifest)
    _check_design(suite, tables)
    _check_fronts(suite, tables)
    _check_volumes(suite, manifest, tables)
    _check_members(suite, manifest, tables["library"])
    _check_chance_and_classes(suite, manifest, tables, reference)
    if "verification" not in tables:
        _check_library_alone(suite, directory, manifest)
        return

    _check_no_stray_table(suite, directory, manifest)
    missing = {b.name for b in BLOCKS if not b.only_after_failure} - set(tables)
    suite.check(
        "v2.every_block_present", not missing, _listed(sorted(missing), "all blocks present")
    )
    try:
        report = json.loads((directory / CALIBRATION_FILENAME).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        suite.check("v2.report_loads", False, f"{type(exc).__name__}: {exc}")
        return
    _check_rendering(suite, directory, report)
    if missing:
        return
    _check_paired(suite, manifest, tables)
    _check_ranks(suite, manifest, tables, rebuilt)
    _check_report(
        suite, directory, manifest.transect_ids, tables, recompute(manifest, tables), report
    )
    _check_statements(suite, manifest, rebuilt)
    times = sorted(forecast_latency_s(directory))
    p95 = times[math.ceil(0.95 * len(times)) - 1]
    suite.criterion(
        "v2.latency", p95 <= LATENCY_MAX_S, f"p95 {p95:.3f} s to load and forecast (gate <= 2 s)"
    )


def _check_rendering(suite: Suite, directory: Path, report: dict[str, Any]) -> None:
    """The page people read must hold the numbers that are checked, and nothing else."""
    path = directory / RENDERED_FILENAME
    try:
        same = path.read_text(encoding="utf-8") == render(report)
        found = f"{path.name} must be exactly what {CALIBRATION_FILENAME} renders to"
    except (OSError, KeyError, TypeError, ValueError, AttributeError, IndexError) as exc:
        same, found = False, f"{type(exc).__name__}: {exc}"
    suite.check("v2.report_is_rendered", same, found)


def _check_no_stray_table(suite: Suite, directory: Path, manifest: LibraryManifest) -> None:
    """A second verification block that failed must not be dropped from the manifest."""
    known = {entry.file for entry in manifest.blocks.values()}
    stray = [f"{b.name}.parquet" for b in BLOCKS if f"{b.name}.parquet" not in known]
    stray = [name for name in stray if (directory / name).exists()]
    suite.check(
        "v2.no_table_outside_the_manifest",
        not stray,
        _listed([f"{name} is here and not listed" for name in stray], "every table is listed"),
    )


def _check_library_alone(suite: Suite, directory: Path, manifest: LibraryManifest) -> None:
    """The library has to be committed before the verification block may run (amendment 5)."""
    blocks = (f"{b.name}.parquet" for b in BLOCKS if b.name != "library")
    names = (CALIBRATION_FILENAME, RENDERED_FILENAME, *blocks)
    known = {entry.file for entry in manifest.blocks.values()}
    stray = [name for name in names if name not in known and (directory / name).exists()]
    suite.check(
        "v2.nothing_left_out_of_the_manifest",
        not stray,
        _listed([f"{name} is here and not listed" for name in stray], "no other table or report"),
    )
    suite.warn(
        "v2.verification_present",
        False,
        "the library is there and its verification block has not been run, so the statistical "
        "gates are unscored",
    )


def _check_solver(suite: Suite, manifest: LibraryManifest, library: Library) -> None:
    version = manifest.solver_version
    current = version == SOLVER_VERSION and manifest.solver_source_sha256 == solver_source_sha256()
    details = f"library of solver v{version}, tree has v{SOLVER_VERSION}; source hash compared too"
    if not current and version in SUPERSEDED_SOLVER_VERSIONS:
        suite.criterion(
            "v2.solver_is_current", False, f"{details}. {SUPERSEDED_SOLVER_VERSIONS[version]}"
        )
    else:
        suite.check("v2.solver_is_current", current, details)
    suite.check(
        "v2.bed_is_current",
        manifest.bed_sha256 == BED_SHA256,
        f"library run on bed {manifest.bed_sha256[:12]}, the tree has {BED_SHA256[:12]}",
    )

    problems = []
    for change in (
        {"solver_version": "0.2.0"},
        {"solver_source_sha256": "0" * 64},
        {"bed_sha256": "0" * 64},
    ):
        stale = Library(manifest.model_copy(update=change), library.members)
        try:
            EnsembleForecaster(stale)
            problems.append(f"a library with {change} was accepted")
        except SolverVersionMismatchError:
            pass
        forced = reference_forecast(EnsembleForecaster(stale, allow_superseded=True))
        if forced.confidence_tier != "unqualified" or not any(
            a.startswith("SUPERSEDED") for a in forced.assumptions
        ):
            problems.append(f"the override with {change} does not say SUPERSEDED and unqualified")
    suite.check("v2.refuses_another_solver", not problems, _listed(problems, "refused"))


def _check_manifest(suite: Suite, repo: Path, manifest: LibraryManifest) -> None:
    """What the manifest says of its runs must be what the design and the AOI say.

    The forecaster and the other gates take the horizon, the velocity cap and the chainages from the
    manifest, so a wrong one there would be wrong everywhere and disagree with nothing.
    """
    settings = member(block("library"), 0)[2]
    pairs: list[tuple[str, Any, Any]] = [
        ("design hash", manifest.design_hash, design_hash("library")),
        ("AOI", manifest.aoi_id, DEFAULT_AOI),
        ("resolution", manifest.resolution_m, settings.resolution_m),
        ("horizon", manifest.horizon_s, settings.max_time_s),
        ("velocity cap", manifest.velocity_cap_m_s, settings.max_velocity_m_s),
    ]
    problems = [f"{what} {is_}, not {ought}" for what, is_, ought in pairs if is_ != ought]
    aoi = repo / "data" / "aoi" / DEFAULT_AOI
    try:
        epsg = int(json.loads((aoi / "grid.json").read_text(encoding="utf-8"))["epsg"])
        placed = {
            t.transect_id: t.frame_chainage_m
            for t in transect_chainages(aoi, load_frame(aoi, epsg))
        }
    except (OSError, ValueError, KeyError) as exc:
        placed = {}
        problems.append(f"the transects of the AOI cannot be read: {type(exc).__name__}: {exc}")
    stated = {t.transect_id: t.chainage_m for t in manifest.transects}
    if placed and set(stated) != set(placed):
        problems.append(f"transects {sorted(stated)}, not {sorted(placed)}")
    problems += [
        f"{tid} at {at:.1f} m, not {placed[tid]:.1f} m"
        for tid, at in stated.items()
        if tid in placed and not math.isclose(at, placed[tid], rel_tol=1e-6)
    ]
    length, bins = manifest.corridor_length_m, manifest.bin_chainage_m
    if length < max(stated.values()) or differences(
        bins, [(k + 0.5) * length / len(bins) for k in range(len(bins))]
    ):
        problems.append(f"its bins do not divide a corridor of {length:g} m that holds them all")
    suite.check(
        "v2.manifest_is_the_design",
        not problems,
        _listed(problems, "design, AOI, grid, horizon, velocity cap, transects and bins"),
    )


def _check_design(suite: Suite, tables: dict[str, _Table]) -> None:
    problems = []
    for name, table in tables.items():
        which = block(name)
        expected = block_indices(which)
        if name == "library" and len(table.index) > len(expected):
            extra = len(table.index) - len(expected)
            if extra % 128 or extra > 640:
                problems.append(f"library has {extra} members beyond the design")
            for size in range(len(expected), len(table.index), 128):
                if not _thin(table, size):
                    problems.append(f"library was extended although {size} members were enough")
                    break
            expected = list(range(len(table.index)))
        if table.index.tolist() != expected or set(table.seed.tolist()) != {which.seed}:
            problems.append(f"{name}: members are not the design's")
            continue
        usual = member(which, expected[0])[2].cfl
        retried = table.cfl == usual * RETRY_CFL
        if not (retried | (table.cfl == usual)).all() or not retried[table.failed].all():
            problems.append(f"{name}: a member was not run at its CFL number, or failed untried")
        for row, i in enumerate(expected):
            drawn = member_values(which.seed, i)
            wrong = [p for p, v in table.parameters.items() if v[row] != drawn[p]]
            if wrong:
                problems.append(f"{name} member {i}: {wrong} are not what the seed gives")
    suite.check(
        "v2.members_are_the_design",
        not problems,
        _listed(problems, f"{sum(len(t.index) for t in tables.values())} redrawn from their seeds"),
    )


def _thin(table: _Table, size: int) -> list[int]:
    """Transects that a tenth of the first `size` members reach, and fewer than 100 of them."""
    arrived = table.arrived[:size].sum(axis=0)
    needs = arrived / size >= MIN_SHARE_TO_NEED_ARRIVALS
    return [int(j) for j in np.flatnonzero(needs & (arrived < MIN_ARRIVED))]


def _check_fronts(suite: Suite, tables: dict[str, _Table]) -> None:
    """Decide again, from how far each front moved, whether it had stopped."""
    wrong = []
    for name, table in tables.items():
        which = block(name)
        cell = member(which, block_indices(which)[0])[2].resolution_m
        for row, i in enumerate(table.index.tolist()):
            status = set(table.status[row].tolist()) - {"arrived"}
            if table.end_status[row] == "failed" or "failed" in status:
                fine = table.end_status[row] == "failed" and set(table.status[row]) == {"failed"}
            else:
                moving = table.final_advance[row] >= cell
                end = "moving" if moving else "stopped"
                if table.outflow[row] > 0.0:  # by the downstream end, and not sideways
                    end = "left_corridor"
                fine = (
                    math.isfinite(table.final_advance[row])
                    and status <= {"censored" if moving else "stopped_short"}
                    and table.end_status[row] == end
                    and table.runout_open[row] == (moving or table.outflow[row] > 0.0)
                )
            if not fine:
                wrong.append(
                    f"{name} member {i}: advanced {table.final_advance[row]:.0f} m at the end, and "
                    f"is called {sorted(status)}, {table.end_status[row]}"
                )
    suite.check("v2.fronts_are_as_stated", not wrong, _listed(wrong, "every status worked out"))


def _check_volumes(suite: Suite, manifest: LibraryManifest, tables: dict[str, _Table]) -> None:
    """What left sideways, and what stood on added ground, for every member or for none.

    Null says that the bed has no such opening, and zero that nothing went there. A null read as a
    zero would hide a bed that was never counted rightly.
    """
    wrong = []
    for name, table in tables.items():
        ran = ~table.failed
        for what, values, cells in (
            ("side outlets", table.lateral, manifest.side_outlet_cells),
            ("added ground", table.on_added_ground, manifest.added_cells),
        ):
            known = np.isfinite(values)
            expected = ran if cells else np.zeros_like(ran)
            if (known != expected).any() or (values[known] < 0.0).any():
                wrong.append(
                    f"{name}: {int(known.sum())} of {int(ran.sum())} completed members have a "
                    f"volume for {what}, and the manifest gives the bed {cells} cells of it"
                )
        if (np.isfinite(table.outflow) != ran).any() or (table.outflow[ran] < 0.0).any():
            wrong.append(f"{name}: a completed member has no volume for the downstream end")
    suite.check(
        "v2.side_outflow_is_counted_apart",
        not wrong,
        _listed(
            wrong,
            f"{manifest.side_outlet_cells} side outlets and {manifest.added_cells} cells of added "
            "ground, and the volumes of every member agree with that",
        ),
    )


def _check_members(suite: Suite, manifest: LibraryManifest, library: _Table) -> None:
    n = len(library.index)
    at = np.asarray([t.chainage_m for t in manifest.transects])
    way = at[None, :] - SLAB_HALF_WIDTH_M - library.release_entry[:, None]
    with np.errstate(invalid="ignore"):
        too_fast = (library.arrival < way / manifest.velocity_cap_m_s * (1.0 - 1e-9)).any(axis=1)
    late_clip = library.last_clip > CLIP_FREE_AFTER_S  # False for NaN, which means never
    order = np.where(library.arrived, library.arrival, np.inf)
    with np.errstate(invalid="ignore"):
        disordered = ~library.failed & (
            (order[:, 1:] <= order[:, :-1]) & np.isfinite(order[:, 1:])
        ).any(axis=1)
    heavy = ~library.failed & ~(np.abs(library.mass_error) <= MASS_ERROR_MAX)
    unnamed = library.end_status == ""
    flagged = heavy | late_clip | disordered | unnamed | too_fast
    suite.check(
        "v2.members_trustworthy",
        flagged.mean() <= FLAGGED_MAX,
        f"{int(flagged.sum())} of {n} flagged ({int(heavy.sum())} mass, {int(late_clip.sum())} "
        f"late clipping, {int(disordered.sum())} out of order, {int(too_fast.sum())} faster than "
        f"the cap); at most {FLAGGED_MAX:.0%}. "
        "Flagged members stay in",
    )
    shares = {r: float(library.failed[library.regime(r)].mean()) for r in ("all", "A", "B")}
    arrived = library.arrived.sum(axis=0)
    failed = int(library.failed.sum())
    # the lowest miss rate a bound could have, if every failed member would have arrived beyond it
    least = [
        (int(r), ((int(r) + failed + 1) // 20 - failed) / (int(r) + failed + 1))
        for r in arrived
        if r >= MIN_ARRIVED
    ]
    suite.check(
        "v2.few_members_failed",
        max(shares.values()) <= FAILED_MAX and all(rate >= MISS_RATE[0] for _, rate in least),
        f"failed shares {shares}, at most {FAILED_MAX:.0%} of each; with {failed} failed the "
        f"lowest miss rate at each transect with {MIN_ARRIVED} arrivals is "
        f"{[round(rate, 4) for _, rate in least]}, at least {MISS_RATE[0]}",
    )
    cut_off = library.cut_off(np.ones(n, dtype=bool))
    suite.criterion(
        "v2.horizon_long_enough",
        bool((cut_off <= CUT_OFF_MAX).all()),
        f"share of the possible arrivals still under way at the horizon "
        f"{[round(float(c), 3) for c in cut_off]}; at most {CUT_OFF_MAX}",
    )
    suite.criterion(
        "v2.enough_arrivals",
        not _thin(library, n),
        f"arrivals {arrived.tolist()}; at least {MIN_ARRIVED} where the share is at least "
        f"{MIN_SHARE_TO_NEED_ARRIVALS}",
    )


def _log_ratios(base: _Table, other: _Table, j: int, what: str = "arrival") -> tuple[F64, int]:
    """`ln(base / other)` over pairs where both arrive, and how many pairs disagree on reach."""
    row = {int(i): k for k, i in enumerate(base.index)}
    mine, theirs = getattr(base, what), getattr(other, what)
    out, disagree = [], 0
    for k, i in enumerate(other.index):
        b = row[int(i)]
        if base.failed[b] or other.failed[k]:
            continue
        one, two = bool(base.arrived[b, j]), bool(other.arrived[k, j])
        disagree += one != two
        if one and two:
            out.append(math.log(mine[b, j] / theirs[k, j]))
    return np.asarray(out, dtype=np.float64), disagree


Factors = tuple[float, float, float, float]
"""Log allowances on arrival (early, late) and on peak depth (shallower, deeper)."""
NO_FACTORS: Factors = (0.0, 0.0, 0.0, 0.0)
PAIRED = {"grid30": "grid", "bed_alt": "bed"}


def _measured(tables: dict[str, _Table], name: str, n_transects: int) -> list[Factors | None]:
    """The factors of one paired block, measured again. None when no transect has ten pairs."""
    out: list[Factors | None] = []
    for j in range(n_transects):
        found: list[float] = []
        for what in ("arrival", "peak_depth"):
            ratio, _ = _log_ratios(tables["library"], tables[name], j, what)
            place = math.ceil(Fraction(9, 10) * (len(ratio) + 1))
            if len(ratio) >= 10:
                found += [max(0.0, sorted((s * ratio).tolist())[place - 1]) for s in (1.0, -1.0)]
        out.append((found[0], found[1], found[2], found[3]) if found else None)
    known = [a for a in out if a is not None]
    if not known:
        return out
    widest = (
        max(a[0] for a in known),
        max(a[1] for a in known),
        max(a[2] for a in known),
        max(a[3] for a in known),
    )
    return [widest if a is None else a for a in out]


def _allowance(tables: dict[str, _Table], n_transects: int) -> list[Factors]:
    """The factors of the grid and of the bed, added."""
    out = []
    for pair in zip(*(_measured(tables, name, n_transects) for name in PAIRED), strict=True):
        a, b = (one or NO_FACTORS for one in pair)
        out.append((a[0] + b[0], a[1] + b[1], a[2] + b[2], a[3] + b[3]))
    return out


def _centre_and_p90(ratio: F64) -> tuple[float, float]:
    size = np.sort(np.abs(ratio))
    if not len(size):
        return math.inf, math.inf
    place = min(math.ceil(Fraction(9, 10) * (len(size) + 1)), len(size))
    return float(np.median(size)), float(size[place - 1])


def _check_paired(suite: Suite, manifest: LibraryManifest, tables: dict[str, _Table]) -> None:
    library = tables["library"]
    problems: list[str] = []
    shallow: list[str] = []
    for name, field in PAIRED.items():
        unresolved: list[str] = []
        factors = _measured(tables, name, len(manifest.transects))
        for j, tid in enumerate(manifest.transect_ids):
            stored, found = getattr(manifest, field).get(tid), factors[j]
            if stored is None or found is None:
                if stored is not None or found is not None:
                    problems.append(f"{tid}: {field} factors stored {stored}, measured {found}")
                unresolved.append(f"{tid} not measured")
                continue
            held = (stored.early, stored.late, stored.shallower, stored.deeper)
            if not all(_same(a, b) for a, b in zip(held, found, strict=True)):
                problems.append(f"{tid}: {field} factors {held}, tables say {found}")
            ratio, disagree = _log_ratios(library, tables[name], j)
            median, p90 = _centre_and_p90(ratio)
            if median > PAIRED_MEDIAN_MAX or p90 > PAIRED_P90_MAX or disagree > PAIRED_DISAGREE_MAX:
                unresolved.append(f"{tid}: median {median:.3f}, p90 {p90:.3f}, {disagree} disagree")
            median, p90 = _centre_and_p90(_log_ratios(library, tables[name], j, "peak_depth")[0])
            if median > DEPTH_MEDIAN_MAX or p90 > DEPTH_P90_MAX:
                shallow.append(f"{tid} by the {field}: median {median:.3f}, p90 {p90:.3f}")
        suite.criterion(
            f"v2.{field}_resolves_arrival",
            not unresolved,
            _listed(unresolved, "every transect")
            + f"; limits {PAIRED_MEDIAN_MAX}, {PAIRED_P90_MAX}, {PAIRED_DISAGREE_MAX}",
        )
    suite.criterion(
        "v2.depth_is_resolved",
        not shallow,
        _listed(shallow, "every transect") + f"; limits {DEPTH_MEDIAN_MAX}, {DEPTH_P90_MAX}",
    )
    suite.check("v2.allowances_are_the_measured_ones", not problems, _listed(problems, "all"))
    worst = 0.0
    for name in ("half_cfl", "dry_5mm"):
        for j in range(len(manifest.transects)):
            ratio, disagree = _log_ratios(library, tables[name], j)
            worst = max(worst, math.inf if disagree else 0.0, *np.abs(ratio).tolist())
    suite.criterion(
        "v2.step_and_dry_depth_do_not_matter",
        worst <= STEP_MAX,
        f"largest log ratio of arrival {worst:.4f}; at most {STEP_MAX}",
    )
    repeat = tables["repeat"]
    rows = [int(np.flatnonzero(library.index == i)[0]) for i in repeat.index]
    once = library.stored.take(rows)
    moved = [n for n in once.column_names if not once[n].equals(repeat.stored[n])]
    suite.check(
        "v2.solver_repeats_itself",
        not moved,
        f"{len(rows)} members run twice; columns that differ: {', '.join(moved) or 'none'}",
    )


def _check_ranks(
    suite: Suite,
    manifest: LibraryManifest,
    tables: dict[str, _Table],
    published: CascadeForecast,
) -> None:
    """The published interval against the members it should have come from."""
    library = tables["library"]
    problems, degenerate, depths = [], [], []
    arrivals = {a.transect_id: a.arrival_time_min for a in published.transect_arrivals}
    stages = {a.transect_id: a.peak_stage_m for a in published.transect_arrivals}
    allowance = _allowance(tables, len(manifest.transects))
    cut_off = library.cut_off(np.ones(len(library.index), dtype=bool))
    failed = int(library.failed.sum())
    for j, (tid, transect) in enumerate(
        zip(manifest.transect_ids, manifest.transects, strict=True)
    ):
        times = library.arrival[library.arrived[:, j], j]
        if len(times) == 0:
            if tid in arrivals:
                problems.append(f"{tid} is published and no member arrives")
            continue
        if tid not in arrivals:
            problems.append(f"{tid} is not published and {len(times)} members arrive")
            continue
        window = arrivals[tid]
        early, late, shallower, deeper = allowance[j]
        floor = transect.chainage_m / manifest.velocity_cap_m_s
        # undo the factors, and count the members outside what is left
        low, high = window.low * 60 * math.exp(early), window.high * 60 * math.exp(-late)
        rank = (len(times) + failed + 1) // 20
        expected = max(rank, 1) - failed - 1
        slack = 1e-9
        beneath = int((times < low * (1 - slack)).sum())
        above = int((times > high * (1 + slack)).sum())
        clipped_low = math.isclose(window.low * 60, floor)
        clipped_high = math.isclose(window.high * 60, manifest.horizon_s)
        open_end = clipped_high and OPEN_END in (window.notes or "")
        if cut_off[j] > CUT_OFF_MAX and not open_end:
            problems.append(f"{tid}: {cut_off[j]:.0%} cut off, and the upper bound is not open")
        if beneath != expected and not (clipped_low and beneath <= max(expected, 0)):
            problems.append(f"{tid}: {beneath} members below the lower bound, not {expected}")
        if above != expected and not (clipped_high and above <= max(expected, 0)):
            problems.append(f"{tid}: {above} members above the upper bound, not {expected}")
        if not window.low * 60 >= floor * (1 - slack):
            degenerate.append(f"{tid}: {window.low} min is faster than the velocity cap")
        shallowest, deepest, _ = _bounds(library.peak_depth[library.arrived[:, j], j], failed)
        stage = stages[tid]
        wanted = (
            None
            if math.isinf(shallowest)
            else [
                max(shallowest * math.exp(-shallower), ARRIVAL_DEPTH_M),
                deepest * math.exp(deeper),
            ]
        )
        if differences(None if stage is None else [stage.low, stage.high], wanted):
            depths.append(f"{tid}: published {stage}, the tables give {wanted}")
        if len(times) >= DISTINCT_BOUNDS_FROM and not (
            window.best is not None and window.low < window.best < window.high
        ):
            degenerate.append(f"{tid}: {window.low}, {window.best}, {window.high} min")
    suite.check("v2.bounds_are_order_statistics", not problems, _listed(problems, "every rank"))
    suite.check("v2.bounds_are_possible", not degenerate, _listed(degenerate, "every bound"))
    suite.check("v2.depth_bounds_are_order_statistics", not depths, _listed(depths, "every depth"))
    wanted_km = _runout_km(library, manifest.corridor_length_m)
    runout = published.runout_km
    given = None if runout is None else [runout.low, runout.best, runout.high]
    wrong = differences(given, wanted_km)
    suite.check(
        "v2.runout_bounds_are_order_statistics",
        not wrong,
        _listed(wrong, f"{wanted_km} km, from the ranks of the furthest chainages"),
    )


# -- the chance of arrival and the volume classes --------------------------------------------------

CHANCE_CHECK = "v2.chance_and_classes_are_the_members"


def _check_no_stray_forecast(suite: Suite, directory: Path) -> None:
    """Without a library there is nothing to work a forecast out from, and that is said."""
    path = directory / REFERENCE_FILENAME
    if path.exists():
        suite.check(
            CHANCE_CHECK,
            False,
            f"{path.name} is here without its library, so none of its numbers can be checked",
        )
        return
    suite.warn(
        CHANCE_CHECK,
        False,
        "NOT CHECKED: no v2 forecast is stored, so no transect_reach and no volume_classes were "
        "worked out again",
    )


def _check_chance_and_classes(
    suite: Suite, manifest: LibraryManifest, tables: dict[str, _Table], stored: str
) -> None:
    """`transect_reach` and `volume_classes` of the stored forecast, worked out again from the
    members (amendments 18 and 19). Nothing of the forecaster is called."""
    try:
        forecast = json.loads(stored)
        problems = chance_and_class_problems(manifest, tables, forecast)
        classes = forecast.get("volume_classes")
    except (ValueError, KeyError, TypeError, IndexError, AttributeError) as exc:
        suite.check(CHANCE_CHECK, False, f"cannot be read: {type(exc).__name__}: {exc}")
        return
    suite.check(
        CHANCE_CHECK,
        not problems,
        _listed(
            problems,
            f"every number for {len(manifest.transects)} places, over the whole range and in "
            f"{len(classes or [])} volume classes",
        ),
    )


@dataclass(frozen=True)
class _Places:
    """What a selection of members gives at each place, and words its notes have to hold."""

    reach: list[dict[str, Any]]
    regimes: list[list[tuple[int, int, int]]]
    """For each place, `(members, arrived, failed)` of each regime: what the limits rest on."""
    arrivals: list[dict[str, Any]]
    shortfalls: list[str]
    said: list[str]
    """For each arrival, what its notes say after the chance of it."""
    said_of_depth: list[str]


def chance_and_class_problems(
    manifest: LibraryManifest, tables: dict[str, _Table], forecast: dict[str, Any]
) -> list[str]:
    """Every number of the two fields that the tables do not support.

    `forecast` is the file as it was read, for a forecast without a volume and without observations.
    A key in it that is not worked out here is a problem too.
    """
    library = tables["library"]
    allowance = _present_allowance(tables, len(manifest.transects))
    everyone = np.ones(len(library.index), dtype=bool)
    source_problems = [
        f"{field}: a range names the sources {refs}, not {SOURCE}"
        for field in ("transect_reach", "volume_classes", "transect_arrivals")
        for refs in _sources(forecast.get(field))
        if refs != [SOURCE]
    ]
    whole = _places(manifest, library, everyone, allowance)
    problems = _reach_problems("transect_reach", forecast.get("transect_reach"), whole, manifest)
    problems += source_problems
    if not problems:
        problems += _arrival_words(
            "the whole range", forecast["transect_arrivals"], forecast["transect_reach"], whole, ""
        )
    if FIXED_SENTENCES[0] not in text_of(forecast):
        problems.append("assumptions: they do not say what the chances are, word for word")
    text = text_of(forecast)
    for row in forecast.get("transect_reach") or []:
        said = _reach_sentence(row)
        if said not in text:
            problems.append(f"assumptions: {said!r} is not there")

    stored = forecast.get("volume_classes")
    if manifest.design_hash != design_hash("library"):
        if stored is not None:
            problems.append("volume_classes: given for an ensemble of another design")
        return problems
    if not isinstance(stored, list) or len(stored) != VOLUME_CLASSES:
        return [*problems, f"volume_classes: not a list of {VOLUME_CLASSES}"]
    if FIXED_SENTENCES[1] not in text:
        problems.append("assumptions: they do not say what the classes are, word for word")
    for number, group in enumerate(stored, start=1):
        problems += _class_problems(number, group, manifest, library, allowance)
        edges = _class_edges()[number - 1 : number + 1]
        runs = group.get("runs_used")
        summary = f"{number}: {_in_millions(*edges)}, " + (
            f"{runs} members" if runs else "NO NUMBERS GIVEN"
        )
        if summary not in text:
            problems.append(f"assumptions: {summary!r} is not there")
    return problems


def text_of(forecast: dict[str, Any]) -> str:
    return "\n".join(forecast["assumptions"])


def _sources(node: Any) -> list[Any]:
    """What each range names as its source."""
    if isinstance(node, dict):
        own = [node["source_refs"]] if "source_refs" in node else []
        return own + [refs for value in node.values() for refs in _sources(value)]
    if isinstance(node, list):
        return [refs for value in node for refs in _sources(value)]
    return []


def _class_edges() -> list[float]:
    """Each inner edge is the geometric mean of its neighbours: equal parts of the logarithm."""
    prior = next(p for p in PRIORS if p.name == "release_volume_m3")
    middle = math.sqrt(prior.low * prior.high)
    return [
        prior.low,
        math.sqrt(prior.low * middle),
        middle,
        math.sqrt(middle * prior.high),
        prior.high,
    ]


def _in_millions(low: float, high: float) -> str:
    return f"{low / 1e6:.3g} to {high / 1e6:.3g} million m3"


def _class_problems(
    number: int,
    stored: dict[str, Any],
    manifest: LibraryManifest,
    library: _Table,
    allowance: list[Factors],
) -> list[str]:
    edges = _class_edges()
    low, high = edges[number - 1], edges[number]
    volume = library.parameters["release_volume_m3"]
    which = (volume >= low) & ((volume < high) | (number == VOLUME_CLASSES))
    held, steps, window = int(which.sum()), 0, (low, high)
    while which.sum() < CLASS_MEMBERS and window != (edges[0], edges[-1]):
        steps += 1
        window = (max(low / WIDENING**steps, edges[0]), min(high * WIDENING**steps, edges[-1]))
        which = (volume >= window[0]) & (volume <= window[1])

    where = f"volume_classes[{number}]"
    label = f"class {number} of {VOLUME_CLASSES}, volume not known"
    silent = window == (edges[0], edges[-1])
    withheld = (
        f"{label}: no chance and no arrival time is given, because it holds only {held} members, "
        f"and widening it to {CLASS_MEMBERS} ends at the whole range. This does not rule the class "
        "out"
    )
    found: dict[str, Any] = {
        "class_number": number,
        "class_count": VOLUME_CLASSES,
        "label": label,
        "volume_m3": _interval(low, None, high, "m3"),
        "used_volume_m3": _interval(
            *((low, None, high) if silent else (window[0], None, window[1])), "m3"
        ),
        "widened": _yes(steps > 0 and not silent),
        "runs_used": 0 if silent else int(which.sum()),
        "transect_arrivals": [],
        "shortfalls": [withheld],
    }
    places = None
    if not silent:
        places = _places(manifest, library, which, allowance)
        widened = (
            f"{label}: only {held} members, fewer than {CLASS_MEMBERS}, so it was widened past its "
            f"edges to {_in_millions(*window)}"
        )
        found["transect_arrivals"] = places.arrivals
        found["shortfalls"] = [*([widened] if steps else []), *places.shortfalls]
    rest = {k: v for k, v in stored.items() if k != "transect_reach"}
    problems = differences(_plain(rest), found, where)
    problems += _unlike(
        f"{where}.volume_m3",
        stored["volume_m3"],
        f"{label}. The edges of the class: a convention, no estimate.",
    )
    used = f"{label}: members of {_in_millions(low, high)}, a class and not an estimate."
    if steps and not silent:
        used += (
            f" It held only {held} members and was widened past its edges to "
            f"{_in_millions(*window)}, to hold at least {CLASS_MEMBERS}. Its numbers also describe "
            "volumes outside the class."
        )
    if silent:
        used = f"{withheld}."
    problems += _unlike(f"{where}.used_volume_m3", stored["used_volume_m3"], used)
    if places is None:
        if stored.get("transect_reach") is not None:
            problems.append(f"{where}: a chance is given, and the class can have none")
        return problems
    problems += _reach_problems(
        f"{where}.transect_reach", stored.get("transect_reach"), places, manifest, label
    )
    if problems:  # the rows may not be the ones the words belong to
        return problems
    return _arrival_words(
        where, stored["transect_arrivals"], stored["transect_reach"], places, f"{label}. "
    )


def _arrival_words(
    where: str,
    stored: list[dict[str, Any]],
    reaches: list[dict[str, Any]],
    places: _Places,
    before: str,
) -> list[str]:
    """The notes of each arrival and depth, whole. `reaches` has been compared already."""
    if [row["transect_id"] for row in stored] != [row["transect_id"] for row in places.arrivals]:
        return [f"{where}: its arrivals are not at the places that a member reached"]
    problems = []
    for row, said, of_depth in zip(stored, places.said, places.said_of_depth, strict=True):
        tid = row["transect_id"]
        reach = next(r for r in reaches if r["transect_id"] == tid)
        limits = SAMPLING_LIMITS.search(reach["probability"]["notes"])
        assert limits is not None  # `_reach_problems` has found them
        sentence = f"{_reach_sentence(reach)} sampling limits {limits[1]} to {limits[2]})"
        words = f"{before}Minutes after the origin time, given arrival; {sentence}. {said}"
        problems += _unlike(f"{where}: arrival at {tid}", row["arrival_time_min"], words)
        if row["peak_stage_m"] is not None:
            problems += _unlike(f"{where}: depth at {tid}", row["peak_stage_m"], before + of_depth)
    return problems


def _unlike(where: str, value: dict[str, Any], wanted: str) -> list[str]:
    notes = value.get("notes") or ""
    return [] if notes == wanted else [f"{where}: its notes are {notes!r}, not {wanted!r}"]


def _yes(value: bool) -> str:
    """`differences` takes a flag for a verdict, and this one is a fact."""
    return "yes" if value else "no"


def _interval(low: float, best: float | None, high: float, unit: str) -> dict[str, Any]:
    return {
        "low": low,
        "best": best,
        "high": high,
        "unit": unit,
        "disputed": "no",
        "estimates": [],
    }


def _plain(node: Any) -> Any:
    """As it is stored, without the notes and sources, which are compared apart."""
    if isinstance(node, dict):
        return {k: _plain(v) for k, v in node.items() if k not in ("notes", "source_refs")}
    if isinstance(node, list):
        return [_plain(v) for v in node]
    return _yes(node) if isinstance(node, bool) else node


def _present_allowance(tables: dict[str, _Table], n_transects: int) -> list[Factors]:
    """The factors of each paired block that has been run. None is published without its table."""
    totals = [list(NO_FACTORS) for _ in range(n_transects)]
    for name in PAIRED:
        if name in tables:
            for j, factors in enumerate(_measured(tables, name, n_transects)):
                for k, factor in enumerate(factors or NO_FACTORS):
                    totals[j][k] += factor
    return [(t[0], t[1], t[2], t[3]) for t in totals]


def _reach_sentence(row: dict[str, Any]) -> str:
    p = row["probability"]
    return (
        f"{row['transect_id']}: share of members arriving within {row['horizon_min'] / 60:g} h "
        f"is {p['best']:.2f}, limits {p['low']:.2f} to {p['high']:.2f} ({row['runs_arrived']} of "
        f"{row['runs_used']} members arrived, {row['runs_stopped_short']} stopped short, "
        f"{row['runs_still_moving']} still moving, {row['runs_failed']} failed;"
    )


def _reach_problems(
    where: str, stored: Any, found: _Places, manifest: LibraryManifest, label: str = ""
) -> list[str]:
    """The rows against the counts. The limits have to solve the equations that define them."""
    if not isinstance(stored, list):
        return [f"{where}: missing"]
    bare = [_plain(row) for row in stored]
    for row in bare:
        row["probability"] = {
            k: v for k, v in row["probability"].items() if k not in ("low", "high")
        }
    problems = differences(bare, found.reach, where)
    if problems:
        return problems
    for row, regimes in zip(stored, found.regimes, strict=True):
        place, p = f"{where}: {row['transect_id']}", row["probability"]
        problems += _regime_limit_drift(place, float(p["low"]), float(p["high"]), regimes)
        n, arrived, failed = row["runs_used"], row["runs_arrived"], row["runs_failed"]
        limits = SAMPLING_LIMITS.search(p.get("notes") or "")
        if limits is None or not _rounds_an_exact_interval(
            float(limits[1]), float(limits[2]), arrived, n
        ):
            problems.append(f"{place}: its sampling limits are not those of {arrived} of {n}")
            continue
        words = (
            f"{label}. " if label else ""
        ) + f"The share of the members that arrive within {manifest.horizon_s / 3600:g} h, not a "
        words += "proven probability. "
        if failed:
            words += (
                f"{failed} failed: they count as not arrived in the central value, which can only "
                "be too low, and as arrived in the upper limit. "
            )
        words += f"{limits[0]} "
        filled = [name for name, (size, _, _) in zip("AB", regimes, strict=True) if size]
        words += (
            "The limits are what the share could be if the flow were known to be in one mobility "
            "regime or the other, each at 95%."
            if len(filled) == 2
            else f"Every member used is in mobility regime {filled[0]}, so the limits hold for "
            "that regime only, at 95%. Nothing is known about the other."
        )
        problems += _unlike(place, p, words)
    return problems


def _rounds_an_exact_interval(low: float, high: float, count: int, n: int) -> bool:
    """Whether the exact limits lie within half a hundredth of these two."""
    half = 0.005 + 1e-9
    lower = (
        low == 0.0
        if count == 0
        else (_at_least(count, n, low - half) <= 0.025 <= _at_least(count, n, low + half))
    )
    upper = (
        high == 1.0
        if count == n
        else (_at_least(count + 1, n, high - half) <= 0.975 <= _at_least(count + 1, n, high + half))
    )
    return lower and upper


def _places(
    manifest: LibraryManifest, library: _Table, which: BOOL, allowance: list[Factors]
) -> _Places:
    """The rules of 2.4 and 2.5 once more, for the members `which`."""
    out = _Places([], [], [], [], [], [])
    none_arrive = []
    groups = [(name, which & library.regime(name)) for name in ("all", "A", "B")]
    n, failed = int(which.sum()), int((which & library.failed).sum())
    for j, transect in enumerate(manifest.transects):
        tid, status = transect.transect_id, library.status[:, j]
        count = {
            s: int((status[which] == s).sum())
            for s in ("arrived", "stopped_short", "censored", "failed")
        }
        best = _interval(0.0, count["arrived"] / n, 1.0, "probability")
        out.reach.append(
            {
                "transect_id": tid,
                "probability": {k: v for k, v in best.items() if k not in ("low", "high")},
                "horizon_min": manifest.horizon_s / 60,
                "runs_used": n,
                "runs_arrived": count["arrived"],
                "runs_stopped_short": count["stopped_short"],
                "runs_still_moving": count["censored"],
                "runs_failed": count["failed"],
            }
        )
        out.regimes.append(
            [
                (
                    int(group.sum()),
                    int((status[group] == "arrived").sum()),
                    int((status[group] == "failed").sum()),
                )
                for _, group in groups[1:]
            ]
        )
        if count["arrived"] == 0:
            none_arrive.append(
                f"{tid}: none of the {n} members used is known to arrive"
                + (f", and {failed} failed" if failed else "")
                + ", so no arrival time is given"
            )
            continue
        early, late, shallower, deeper = allowance[j]
        floor = transect.chainage_m / manifest.velocity_cap_m_s
        said: list[str] = []
        for name, group in groups:
            times = library.arrival[group & library.arrived[:, j], j]
            if len(times) == 0:
                said.append(
                    f"No member of regime {name} ({REGIME_MEANS[name]}) "
                    + (
                        "is known to arrive."
                        if group.any()
                        else "is left in the selection, so nothing is known about it."
                    )
                )
                continue
            lost = int((group & library.failed).sum())
            low, high, rank = _bounds(times, lost)
            cut = float(library.cut_off(group)[j])
            place = tid if name == "all" else f"{tid} in regime {name}"
            if math.isinf(low):
                out.shortfalls.append(f"{place}: {lost} failed members leave no bound")
                first, last = floor, manifest.horizon_s
            else:
                if len(times) < TOO_FEW_FOR_TAIL:
                    out.shortfalls.append(
                        f"{place}: {len(times)} arrivals are too few for a 5 % bound"
                    )
                first = min(low, max(low * math.exp(-early), floor))
                last = min(high * math.exp(late), manifest.horizon_s)
            if cut > CUT_OFF_MAX:
                last = manifest.horizon_s
                out.shortfalls.append(
                    f"{place}: {cut:.0%} of the possible arrivals were still under way at the "
                    "horizon"
                )
            if name != "all":
                least = "at least " if cut > CUT_OFF_MAX else ""
                said.append(
                    f"If regime {name} ({REGIME_MEANS[name]}): {first / 60:.1f} to "
                    f"{least}{last / 60:.1f} min ({len(times)} members)."
                )
                continue
            median = (
                float(np.sort(times)[(len(times) - 1) // 2]) / 60
                if len(times) >= TOO_FEW_FOR_TAIL
                else None
            )
            ranked = _ranked(len(times), lost, rank, unbounded=math.isinf(low))
            said.append(ranked)
            hours = f"{manifest.horizon_s / 3600:g} h"
            under_way = f"{cut:.0%} of the members that could arrive were still under way"
            said.append(
                f"{OPEN_END} {under_way} after {hours}."
                if cut > CUT_OFF_MAX
                else f"The upper end holds for a flow that arrives within {hours}. {under_way} "
                "then."
            )
            depths = library.peak_depth[group & library.arrived[:, j], j]
            least_depth, most_depth, _ = _bounds(depths, lost)
            stage = None
            if not math.isinf(least_depth):
                stage = _interval(
                    max(least_depth * math.exp(-shallower), ARRIVAL_DEPTH_M),
                    float(np.sort(depths)[(len(depths) - 1) // 2])
                    if len(depths) >= TOO_FEW_FOR_TAIL
                    else None,
                    most_depth * math.exp(deeper),
                    "m",
                )
            out.arrivals.append(
                {
                    "transect_id": tid,
                    "arrival_time_min": _interval(first / 60, median, last / 60, "min"),
                    "peak_stage_m": stage,
                    "peak_discharge_m3s": None,
                    "lead_time_min": None,
                }
            )
            out.said_of_depth.append(
                f"Largest depth within {SLAB_HALF_WIDTH_M:g} m of the transect, given arrival. "
                f"{ranked} Then widened by factors of {math.exp(-shallower):.2f} and "
                f"{math.exp(deeper):.2f} for the grid and the bed."
            )
        out.said.append(" ".join(said))
    out.shortfalls.extend(none_arrive)
    return out


def _ranked(known: int, failed: int, rank: int, *, unbounded: bool) -> str:
    who = f"{known} members" + (f" and {failed} failed" if failed else "")
    if unbounded:
        return (
            f"Not bounded by {who}: the failed members could hold every rank up to the bound, so "
            "the interval is the physical limits."
        )
    if known < TOO_FEW_FOR_TAIL:
        return (
            f"Smallest and largest of {who}. Too few for a 5 % bound: a new draw could miss each "
            f"end with probability {(failed + 1) / (known + failed + 1):.2f}."
        )
    return (
        f"Rank {rank} from each end of {who}. A new draw from the same volumes, and consistent "
        "with the same observations if there are any, misses each end with probability at most "
        "0.05."
    )


def _runout_km(library: _Table, corridor_m: float) -> list[float | None]:
    """The runout interval again. An open runout is at least what was recorded, so for the upper
    bound and for the median it lies beyond every other."""
    failed = int(library.failed.sum())
    reached = library.runout[~library.failed]
    beyond = np.where(library.runout_open[~library.failed], math.inf, reached)
    low, _, _ = _bounds(reached, failed)
    _, high, _ = _bounds(beyond, failed)
    middle = (len(reached) - 1) // 2
    centre, centre_beyond = float(np.sort(reached)[middle]), float(np.sort(beyond)[middle])
    settled = len(reached) > 18 and centre == centre_beyond
    return [
        max(low, 0.0) / 1000.0,
        centre / 1000.0 if settled else None,
        (corridor_m if math.isinf(high) else high) / 1000.0,
    ]


def recompute(manifest: LibraryManifest, tables: dict[str, _Table]) -> dict[str, Any]:
    """The calibration report, worked out again. `_LIMITS` are left out: they are checked by the
    equations that define them instead of by solving those a second time."""
    library, fresh = tables["library"], tables["verification"]
    allowance = _allowance(tables, len(manifest.transects))
    again = tables.get("verification2")
    return {
        "provenance": str(manifest.provenance),
        "solver_version": manifest.solver_version,
        "solver_source_sha256": manifest.solver_source_sha256,
        "library_sha256": manifest.blocks["library"].sha256,
        "verification_sha256": manifest.blocks["verification"].sha256,
        "selection": "whole prior: predict() with its defaults",
        "rows": _rows(manifest, library, fresh, allowance),
        "unreached": _unreached(manifest, library, fresh),
        "twins": _twins(manifest, library, fresh, allowance[0]),
        "scores": {
            name: _scores(manifest, library, fresh, allowance[0], conditioned=conditioned)
            for name, conditioned in (("default", False), ("after_first_arrival", True))
        },
        "entrainment": _entrainment(manifest, tables),
        "definition": _definition(manifest, library),
        "second": None
        if again is None
        else {
            "verification_sha256": manifest.blocks["verification2"].sha256,
            "rows": _rows(manifest, library, again, allowance),
            "unreached": _unreached(manifest, library, again),
            "twins": _twins(manifest, library, again, allowance[0]),
        },
    }


def _entrainment(
    manifest: LibraryManifest, tables: dict[str, _Table]
) -> list[dict[str, Any]] | None:
    """What the entrainment closure does at each transect. Reported, and judged by nothing."""
    if "no_entrainment" not in tables:
        return None
    library, without = tables["library"], tables["no_entrainment"]
    at = [library.index.tolist().index(i) for i in without.index.tolist()]
    ran = ~library.failed[at] & ~without.failed
    out = []
    for j, tid in enumerate(manifest.transect_ids):
        mine, theirs = library.arrived[at, j] & ran, without.arrived[:, j] & ran
        row: dict[str, Any] = {
            "transect": tid,
            "pairs": int(ran.sum()),
            "both_arrive": int((mine & theirs).sum()),
            "only_with": int((mine & ~theirs).sum()),
            "only_without": int((theirs & ~mine).sum()),
        }
        for what, name in (("arrival", "arrival"), ("peak_depth", "depth")):
            ratio, _ = _log_ratios(library, without, j, what)
            row[f"{name}_median_log_ratio"] = float(np.median(ratio)) if len(ratio) else None
            row[f"{name}_p90_abs_log_ratio"] = _centre_and_p90(ratio)[1] if len(ratio) else None
        out.append(row)
    return out


def _definition(manifest: LibraryManifest, library: _Table) -> list[dict[str, Any]]:
    """Arrival at 2 cm and at 2 m against the definition in use. Reported, and judged by nothing."""
    out = []
    for j, tid in enumerate(manifest.transect_ids):
        row: dict[str, Any] = {"transect": tid, "arrived": int(library.arrived[:, j].sum())}
        for name, column in (("2cm", library.first_2cm), ("2m", library.first_2m)):
            pairs = zip(column[:, j].tolist(), library.arrival[:, j].tolist(), strict=True)
            ratios = [math.log(a / b) for a, b in pairs if not math.isnan(a) and not math.isnan(b)]
            row[f"reach_{name}"] = sum(not math.isnan(a) for a in column[:, j].tolist())
            row[f"{name}_median_log_ratio"] = float(np.median(ratios)) if ratios else None
        out.append(row)
    return out


def _rows(
    manifest: LibraryManifest, library: _Table, fresh: _Table, allowance: list[Factors]
) -> list[dict[str, Any]]:
    return [
        row
        for j in range(len(manifest.transects))
        for name in ("all", "A", "B")
        if (row := _row(manifest, library, fresh, allowance[j], j, name)) is not None
    ]


def _unreached(manifest: LibraryManifest, library: _Table, fresh: _Table) -> list[dict[str, Any]]:
    """Transects without a row above, because no library member arrives. Fresh ones still may."""
    ours, theirs = library.arrived.sum(axis=0).tolist(), fresh.arrived.sum(axis=0).tolist()
    n, new = len(library.index), len(fresh.index)
    return [
        {
            "transect": tid,
            "selected": n,
            "members": new,
            "arrived": theirs[j],
            "arrived_region": list(_arrival_region(n, new, theirs[j])),
        }
        for j, tid in enumerate(manifest.transect_ids)
        if ours[j] == 0
    ]


_LIMITS = ("miss_limit", "reach", "reach_sampling")


def _row(
    manifest: LibraryManifest,
    library: _Table,
    fresh: _Table,
    allowance: Factors,
    j: int,
    name: str,
) -> dict[str, Any] | None:
    transect, which, new = manifest.transects[j], library.regime(name), fresh.regime(name)
    times = library.arrival[which & library.arrived[:, j], j]
    if len(times) == 0:
        return None
    n = len(times)
    low, high, rank = _bounds(times, int((which & library.failed).sum()))
    place = max(rank, 1) - int((which & library.failed).sum())
    truth = fresh.arrival[new & fresh.arrived[:, j], j]
    floor = transect.chainage_m / manifest.velocity_cap_m_s
    cut_off = float(library.cut_off(which)[j])
    latest = math.inf if cut_off > CUT_OFF_MAX else high * math.exp(allowance[1])
    widened = min(low, max(low * math.exp(-allowance[0]), floor)) if place >= 1 else floor
    return {
        "transect": transect.transect_id,
        "population": name,
        "selected": int(which.sum()),
        **{
            s: int((library.status[which, j] == s).sum())
            for s in ("arrived", "stopped_short", "censored", "failed")
        },
        "rank": rank,
        "low_s": low if place >= 1 else None,
        "high_s": high if place >= 1 else None,
        "best_s": float(np.sort(times)[(n - 1) // 2]) if n > 18 else None,
        "cut_off": cut_off,
        "published_low_min": widened / 60,
        "published_high_min": min(latest, manifest.horizon_s) / 60,
        "folds": _folds(library, which, j),
        "verification": {
            "members": int(new.sum()),
            "arrived": len(truth),
            "below_low": int((truth < low).sum()),
            "above_high": int((truth > high).sum()),
            "miss_region": list(_miss_region(n, place, len(truth))) if place >= 1 else None,
            "arrived_region": list(
                _arrival_region(int(which.sum()), int(new.sum()), n + len(truth))
            ),
        },
    }


def _check_report(
    suite: Suite,
    directory: Path,
    ids: list[str],
    tables: dict[str, _Table],
    found: dict[str, Any],
    report: dict[str, Any],
) -> None:
    """Compare the stored report with the recomputed one, and judge the recomputed one."""
    drift = report_problems(tables["library"], ids, found, report)
    suite.check(
        "v2.report_is_what_the_tables_say", not drift, _listed(drift, "every number recomputed")
    )
    coverage = coverage_failures(found["rows"])
    suite.criterion(
        "v2.coverage_each_side",
        not coverage,
        _listed(coverage, "every transect with 100 arrivals")
        + f"; two-sided in {COVERAGE}, each side missed {MISS_RATE}",
    )
    # The verdict is the last block's. Whatever the first one showed is still said.
    disagree, missed = fresh_failures(found), twin_failures(found["twins"])
    second = found["second"]
    before = ""
    if second is not None:
        suite.check(
            "v2.second_block_had_a_reason",
            bool(coverage or disagree or missed),
            "a second verification block is run only after a failure of the first",
        )
        before = f". First block: {_listed(disagree + missed, 'passed')}"
        disagree, missed = fresh_failures(second), twin_failures(second["twins"])
        if disagree or missed:
            _check_failed_library_is_refused(suite, directory)
    suite.check(
        "v2.fresh_members_agree",
        not disagree,
        _listed(disagree, "inside every 99 % region") + before,
    )
    suite.criterion(
        "v2.conditioning_keeps_coverage", not missed, _listed(missed, "all transects") + before
    )

    default, after = found["scores"]["default"], found["scores"]["after_first_arrival"]
    iou = default["median_iou"]
    suite.criterion(
        "v2.inundation_iou",
        iou is not None and iou >= IOU_MIN,
        f"median IoU at 1 m {iou} by default, {after['median_iou']} after a first arrival "
        f"(gate >= {IOU_MIN})",
    )
    worst = [v for v in default["arrival_mae_s"].values() if v is not None]
    suite.criterion(
        "v2.arrival_mae",
        bool(worst) and max(worst) <= MAE_MAX_S,
        f"arrival MAE {default['arrival_mae_s']} s by default, {after['arrival_mae_s']} s after a "
        f"first arrival (gate <= {MAE_MAX_S} s at each)",
    )


def _check_failed_library_is_refused(suite: Suite, directory: Path) -> None:
    """Amendment 2: if the second block fails, this library is not used."""
    try:
        EnsembleForecaster.load(directory)
        refused = False
    except (VerificationFailedError, SolverVersionMismatchError):
        refused = True
    suite.check(
        "v2.refuses_a_library_that_failed_twice",
        refused,
        "the second block of fresh members fails, and the forecaster must refuse this library",
    )


def coverage_failures(rows: list[dict[str, Any]]) -> list[str]:
    """G-cov: how often each side is missed inside the library."""
    out = []
    for row in rows:
        folds = row["folds"]
        if row["population"] != "all" or row["arrived"] < MIN_ARRIVED:
            continue
        sides = [folds[side] / folds["arrived"] for side in ("below_low", "above_high")]
        if not COVERAGE[0] <= 1 - sum(sides) <= COVERAGE[1] or not all(
            MISS_RATE[0] <= s <= MISS_RATE[1] for s in sides
        ):
            out.append(f"{row['transect']}: missed {sides[0]:.3f} below, {sides[1]:.3f} above")
    return out


def fresh_failures(block: dict[str, Any]) -> list[str]:
    """G-ver: counts among the fresh members outside their 99 % region."""
    out = [
        f"{row['transect']}: arrived {row['arrived']}, region {row['arrived_region']}, and no "
        "library member does"
        for row in block["unreached"]
        if not row["arrived_region"][0] <= row["arrived"] <= row["arrived_region"][1]
    ]
    for row in block["rows"]:
        if row["population"] != "all":
            continue
        new = row["verification"]
        for what, region in (
            ("below_low", new["miss_region"]),
            ("above_high", new["miss_region"]),
            ("arrived", new["arrived_region"]),
        ):
            if region is not None and not region[0] <= new[what] <= region[1]:
                out.append(f"{row['transect']}: {what} {new[what]}, region {region}")
    return out


def twin_failures(twins: list[dict[str, Any]]) -> list[str]:
    """G-twin: the same after conditioning on a volume and a first arrival.

    A twin that arrives where none of its members does is counted as missed on each side, as a
    failed member is counted against each bound.
    """
    out = []
    for twin in twins:
        none, region = twin["no_member_arrives"], twin["miss_region"]
        counts = (twin["below_low"] + none, twin["above_high"] + none)
        if region is None or not all(region[0] <= c <= region[1] for c in counts):
            out.append(f"{twin['transect']}: {counts} of {twin['twins'] + none}, region {region}")
    return out


def first_verification_failures(directory: Path) -> list[str]:
    """Which of G-ver, G-cov and G-twin the first verification block fails, from the tables."""
    manifest = LibraryManifest.model_validate_json(
        (directory / LIBRARY_MANIFEST).read_text(encoding="utf-8")
    )
    tables = {
        name: _read(directory / entry.file, manifest.transect_ids)
        for name, entry in manifest.blocks.items()
        if name != "verification2"
    }
    if missing := {"verification", *PAIRED} - set(tables):
        raise LibraryError(f"the first verification cannot be judged without {sorted(missing)}")
    found = recompute(manifest, tables)
    failures = {
        "G-ver": fresh_failures(found),
        "G-cov": coverage_failures(found["rows"]),
        "G-twin": twin_failures(found["twins"]),
    }
    return [name for name, wrong in failures.items() if wrong]


def report_problems(
    library: _Table, ids: list[str], found: dict[str, Any], report: dict[str, Any]
) -> list[str]:
    """Every number of the stored report that the tables do not support."""
    pairs = [(report.get("rows") or [], found["rows"])]
    bare = {**report, "rows": _without_limits(pairs[0][0])}
    second = report.get("second")
    if isinstance(second, dict) and found["second"] is not None:
        pairs.append((second.get("rows") or [], found["second"]["rows"]))
        bare["second"] = {**second, "rows": _without_limits(pairs[1][0])}
    problems = differences(bare, found)
    for stored, recomputed in pairs:
        if len(stored) != len(recomputed):
            return problems
        for one, row in zip(stored, recomputed, strict=True):
            limit = one.get("miss_limit")
            if not isinstance(limit, float) or not (
                abs(_at_least(max(row["rank"], 1), row["arrived"], limit) - 0.95) < 1e-6
            ):
                problems.append(f"{row['transect']}: {limit} is not the Beta 95 % miss limit")
            if row["population"] == "all":
                arrived = library.arrived[:, ids.index(row["transect"])]
                problems += _reach_drift(one, library, arrived, row)
            else:
                problems += _regime_reach_drift(one, row)
    return problems


def _regime_reach_drift(stored: dict[str, Any], row: dict[str, Any]) -> list[str]:
    """The reach of one regime. Its upper limit counts a failed member as a possible arrival."""
    reach, n, a = stored.get("reach"), row["selected"], row["arrived"]
    where = f"{row['transect']} in regime {row['population']}"
    if not isinstance(reach, list) or len(reach) != 3 or "reach_sampling" in stored:
        return [f"{where}: reach {reach} is not three numbers, or sampling limits are there too"]
    if not all(isinstance(v, float) for v in reach):
        return [f"{where}: reach {reach} is not three numbers"]
    low, best, high = reach
    if _same(best, a / n) and _is_exact_interval(low, high, a, n, row["failed"]):
        return []
    return [f"{where}: reach {best} ({low} to {high}) is not {a} of {n}"]


def _without_limits(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [{k: v for k, v in row.items() if k not in _LIMITS} for row in rows]


def _reach_drift(
    stored: dict[str, Any], library: _Table, arrived: BOOL, row: dict[str, Any]
) -> list[str]:
    """The reach limits must solve the equations that define them."""
    problems = []
    tid, n, a = row["transect"], row["selected"], row["arrived"]
    reach, sampling = stored.get("reach"), stored.get("reach_sampling")
    try:
        low, best, high = (float(v) for v in reach or [])
        s_low, s_high = (float(v) for v in sampling or [])
    except (TypeError, ValueError):
        return [f"{tid}: reach {reach}, {sampling} is not three and two numbers"]
    if not _same(best, a / n) or not _is_exact_interval(s_low, s_high, a, n):
        problems.append(f"{tid}: reach {best} ({s_low} to {s_high}) is not {a} of {n}")
    counts = []
    for name in ("A", "B"):
        which = library.regime(name)
        counts.append(
            (
                int(which.sum()),
                int((which & arrived).sum()),
                int((which & library.failed).sum()),
            )
        )
    return problems + _regime_limit_drift(tid, low, high, counts)


def _regime_limit_drift(
    where: str, low: float, high: float, regimes: list[tuple[int, int, int]]
) -> list[str]:
    """Whether the limits are the widest of the regimes', given `(members, arrived, failed)`."""
    lows, highs, problems = [], [], []
    for size, count, failed in regimes:
        if size == 0:
            continue
        upper = count + failed
        # a limit is the regime's when it solves the regime's equation
        lows.append(low if count == 0 else _at_least(count, size, low) - 0.025)
        highs.append(high - 1.0 if upper == size else _at_least(upper + 1, size, high) - 0.975)
    # The published lower limit is the smaller of the two: it solves one regime's equation, and in
    # the other the observed count is even less likely. The same for the upper limit.
    if min(abs(v) for v in lows) > 1e-6 or max(lows) > 1e-6:
        problems.append(f"{where}: lower reach limit {low} is not the lower of the regimes' limits")
    if min(abs(v) for v in highs) > 1e-6 or min(highs) < -1e-6:
        problems.append(
            f"{where}: upper reach limit {high} is not the higher of the regimes' limits"
        )
    return problems


def _folds(library: _Table, which: BOOL, j: int) -> dict[str, int]:
    counts = {"arrived": 0, "below_low": 0, "above_high": 0}
    for held in range(FOLDS):
        out = library.index % FOLDS == held
        kept = library.arrival[which & ~out & library.arrived[:, j], j]
        if len(kept) == 0:
            continue
        low, high, _ = _bounds(kept, int((which & ~out & library.failed).sum()))
        truth = library.arrival[which & out & library.arrived[:, j], j]
        counts["arrived"] += len(truth)
        counts["below_low"] += int((truth < low).sum())
        counts["above_high"] += int((truth > high).sum())
    return counts


def _noise(seed: int, index: int) -> tuple[float, float]:
    draw = np.random.default_rng(np.random.SeedSequence([seed, index, 1]))
    volume, arrival = draw.uniform(-1.0, 1.0, size=2).tolist()
    return volume * math.log(1.5), arrival * 0.13


def _matching(library: _Table, fresh: _Table, i: int, allowance: Factors, *, volume: bool) -> BOOL:
    """The members a forecast conditioned on fresh member `i` should use."""
    volume_noise, arrival_noise = _noise(int(fresh.seed[i]), int(fresh.index[i]))
    volumes = library.parameters["release_volume_m3"]
    chosen = np.ones(len(volumes), dtype=bool)
    if volume:
        prior = next(p for p in PRIORS if p.name == "release_volume_m3")
        seen = fresh.parameters["release_volume_m3"][i] * math.exp(volume_noise)
        low, high = max(seen / 1.5, prior.low), min(seen * 1.5, prior.high)
        chosen = (volumes >= low) & (volumes <= high)
        while chosen.sum() < 128 and (low, high) != (prior.low, prior.high):
            low, high = max(low / 1.05, prior.low), min(high * 1.05, prior.high)
            chosen = (volumes >= low) & (volumes <= high)
    at = fresh.arrival[i, 0] * math.exp(arrival_noise)
    earliest = at * math.exp(-0.13) * math.exp(-allowance[1])
    latest = at * math.exp(0.13) * math.exp(allowance[0])
    first = library.arrival[:, 0]
    near = library.arrived[:, 0] & (first >= earliest) & (first <= latest)
    if not (chosen & near).any():
        return chosen
    out: BOOL = chosen & (near | library.failed)
    return out


def _twins(
    manifest: LibraryManifest, library: _Table, fresh: _Table, allowance: Factors
) -> list[dict[str, Any]]:
    seen = np.flatnonzero(fresh.arrived[:, 0])
    chosen = {int(i): _matching(library, fresh, int(i), allowance, volume=True) for i in seen}
    out = []
    for j, tid in enumerate(manifest.transect_ids[1:], start=1):
        ranks, sizes, expected, none, below, above = [], [], [], 0, 0, 0
        for i, which in chosen.items():
            if not fresh.arrived[i, j]:
                continue
            times = library.arrival[which & library.arrived[:, j], j]
            failed = int((which & library.failed).sum())
            if len(times) == 0:
                none += 1
                continue
            low, high, rank = _bounds(times, failed)
            if math.isinf(low):
                continue
            sizes.append(len(times))
            ranks.append(max(rank, 1) - failed)
            expected.append(max(rank, 1) / (len(times) + failed + 1))
            below += bool(fresh.arrival[i, j] < low)
            above += bool(fresh.arrival[i, j] > high)
        n = len(sizes)
        size = sorted(sizes)[(n - 1) // 2] if n else None
        place = sorted(ranks)[(n - 1) // 2] if n else None
        out.append(
            {
                "transect": tid,
                "twins": n,
                "no_member_arrives": none,
                "expected_misses": math.fsum(expected),
                "below_low": below,
                "above_high": above,
                "median_arrived": size,
                "median_rank": place,
                "miss_region": list(_miss_region(size, place, n + none))
                if size and place
                else None,
            }
        )
    return out


def _scores(
    manifest: LibraryManifest,
    library: _Table,
    fresh: _Table,
    allowance: Factors,
    *,
    conditioned: bool,
) -> dict[str, Any]:
    """The brief's overlap and arrival error of the most likely outcome."""
    ids = manifest.transect_ids
    overlaps: list[float] = []
    errors: dict[str, list[float]] = {t: [] for t in ids}
    for i in np.flatnonzero(~fresh.failed & (fresh.arrived[:, 0] | (not conditioned))):
        which = np.ones(len(library.index), dtype=bool)
        if conditioned:
            which = _matching(library, fresh, int(i), allowance, volume=False)
        flooded = library.depth_bins[which & ~library.failed] > WET_M
        likely = 2 * flooded.sum(axis=0) >= len(flooded)
        truth = fresh.depth_bins[i] > WET_M
        if (truth | likely).any():
            overlaps.append(int((truth & likely).sum()) / int((truth | likely).sum()))
        for j in range(int(conditioned), len(ids)):
            times = np.sort(library.arrival[which & library.arrived[:, j], j])
            if fresh.arrived[i, j] and len(times) >= 19:
                centre = float(times[(len(times) - 1) // 2])
                errors[ids[j]].append(abs(centre - float(fresh.arrival[i, j])))
    return {
        "median_iou": float(np.median(overlaps)) if overlaps else None,
        "members": len(overlaps),
        "arrival_mae_s": {t: float(np.mean(e)) if e else None for t, e in errors.items()},
    }


def _check_statements(suite: Suite, manifest: LibraryManifest, published: CascadeForecast) -> None:
    said = published.assumptions
    text = "\n".join(said)
    problems = []
    if not any("NOT r.avaflow" in a and f"v{manifest.solver_version}" in a for a in said):
        problems.append("no NOT r.avaflow naming the solver version")
    for prior in PRIORS:
        if f"{prior.name} {prior.low:g} to {prior.high:g}" not in text:
            problems.append(f"the prior of {prior.name} is not stated")
    n = manifest.blocks["library"].rows
    if f"Members used: {n} of {n}" not in text:
        problems.append("the selection and its member count are not stated")
    if f"Horizon: {manifest.horizon_s:g} s" not in text:
        problems.append("the horizon is not stated")
    count = sum(a.startswith(("No model-error term.", "Model-error term:")) for a in said)
    if count != 1:
        problems.append(f"{count} model-error sentences instead of one")
    if published.confidence_tier != "unqualified" or not any(
        a.startswith("Unqualified: ") for a in said
    ):
        problems.append("it is not unqualified with its reasons")
    if f"Bed: sha256 {manifest.bed_sha256}" not in text:
        problems.append("the bed is not named")
    if manifest.provenance == Provenance.synthetic and "SYNTHETIC" not in text:
        problems.append("a synthetic library is not called synthetic")
    CascadeForecast.model_validate(published.model_dump())
    suite.check("v2.forecast_says_what_it_is", not problems, _listed(problems, "all stated"))
