"""`make validate-lfh`: does M2 earn the right to be called validated?

The suite is built around the ways this component could look validated without being so:

* **Published numbers recalled rather than fetched.** Every reference must have been fetched,
  hashed and DOI-resolved in session. Fewer than three clearing that bar and the suite fails
  with `published_refs_fetched=False`. It does not pass on two.
* **Overlap achieved by a vacuously wide interval.** The brief's criterion is reproduction
  *within stated uncertainty*, so the pass criterion is mutual containment of the two stated
  intervals (`reproductions_within_stated_uncertainty`, `peak_force_within_stated_uncertainty`),
  not the intersection of them. Bare overlap is still reported, because a comparison that does
  not even overlap is a different and larger failure, and a magnitude sanity check still warns
  when the median is more than a factor of three from the published centre.
* **A point mass.** `MassEstimate` forbids one; the suite proves the validator actually fires
  rather than trusting that it exists.
* **A location the geometry cannot support.** The suite constructs a sparse, wide-gap station
  set and asserts serac refuses it.
* **Fixtures quietly regenerated.** Every committed waveform and Green's-function fixture is
  re-hashed against its recorded checksum.
* **Tuning between the reproductions and the new events.** The seal's config hash must match
  the hash every run recorded.

A refusal is not a failure here. Taan Fiord, Chamoli and Langtang all refuse, for reasons the
suite checks are *stated*; what would fail the suite is a refusal that quietly carried a
location or a mass anyway.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from serac.adapters.storage.manifest_ledger import JsonlManifestLedger, sha256_of_file
from serac.domain.force_history import ForceHistory, MassEstimate
from serac.domain.manifest import DataSource, Provenance
from serac.models.lfh.config import (
    CANDIDATE_CONFIG_VERSION,
    REPAIRED_CONFIG_VERSION,
    LfhConfig,
    config_for_version,
    read_seal,
)
from serac.models.lfh.references import LfhReferences, LfhTarget, load_references
from serac.validation.result import Severity, Suite, SuiteResult

SUITE_NAME = "lfh"
REPORTS_DIR = Path("reports/m2")
#: Configurations tried after the sealed one, with the number of pre-seal rules each must meet.
CANDIDATES = {CANDIDATE_CONFIG_VERSION: 6, REPAIRED_CONFIG_VERSION: 13}
GREENS_FIXTURE_DIR = Path("data/fixtures/greens")
WAVEFORM_FIXTURE_DIR = Path("data/fixtures/lfh")

#: How many published reproductions must agree within stated uncertainty for the gate to pass.
REQUIRED_REPRODUCTIONS = 3
#: Fewer sources than this clearing the citation bar and the suite fails outright.
REQUIRED_REFERENCES = 3
#: Magnitude sanity bands: overlap alone is not evidence if the median is this far out.
MASS_SANITY = (1.0 / 3.0, 3.0)
FORCE_SANITY = (0.5, 2.0)


@dataclass(frozen=True)
class Agreement:
    """Does serac's interval agree with a published one *within the stated uncertainty*?

    The brief's criterion for M2 is "reproduction of >= 3 published force histories **within
    stated uncertainty**". Interval *intersection* -- what this suite used to pass on -- is a
    weaker statement than that, and weaker in the direction that matters: two intervals
    intersect whenever `|c_serac - c_published| <= h_serac + h_published`, so a serac interval
    spanning a decade and a half clips the end of a published interval it centres nowhere
    near, and the gate goes green on a number that disagrees. Lamplugh Glacier is exactly that
    case: 1.9e11 kg against a published 1.34-1.41e11, overlapping only because serac's p95 is
    1.2e12.

    "Within stated uncertainty" is read here as mutual containment of the two *stated*
    intervals, which is the only reading that uses the uncertainties as published rather than
    a tolerance chosen here:

    * serac's central estimate must lie inside the published interval -- the reproduced value
      is within the uncertainty the publication stated; and
    * the published central value must lie inside serac's own 5-95 % interval -- serac's
      stated uncertainty admits the published number.

    Neither leg alone is enough. The first alone would pass an interval so wide it says
    nothing; the second alone would pass a serac interval whose centre sits far outside what
    the publication allows.

    The published centre is the published `best` when one was printed, and otherwise the
    geometric mean of the published interval, because these masses span decades and the
    geometric mean is the centre in the space the quantity actually varies in. It is the same
    centre the magnitude ratio already uses.

    When a publication stated *no* uncertainty (`low == high`, e.g. Higman's "about 2 x 10^11
    N"), the first leg is dropped: there is no stated interval to lie inside, and demanding
    that a point estimate equal a published point is a criterion no measurement can meet. That
    is recorded in `published_has_width` so the evidence line says which rule was applied,
    rather than the gate silently applying a weaker one.
    """

    published_centre: float
    published_has_width: bool
    median_inside_published: bool
    published_centre_inside_serac: bool

    @property
    def ok(self) -> bool:
        return (
            self.median_inside_published or not self.published_has_width
        ) and self.published_centre_inside_serac

    def reason(self) -> str:
        if self.ok:
            return (
                "agrees within stated uncertainty"
                if self.published_has_width
                else "agrees: the published point lies inside serac's stated interval "
                "(publication stated no uncertainty)"
            )
        problems = []
        if self.published_has_width and not self.median_inside_published:
            problems.append("serac's median is outside the published interval")
        if not self.published_centre_inside_serac:
            problems.append("the published centre is outside serac's 5-95 % interval")
        return "NOT within stated uncertainty: " + " and ".join(problems)


def agreement(
    published_low: float,
    published_high: float,
    published_best: float | None,
    p05: float,
    p50: float,
    p95: float,
) -> Agreement:
    """Apply the within-stated-uncertainty rule to one published/serac interval pair."""
    has_width = published_high > published_low
    centre = (
        published_best
        if published_best is not None
        else (published_low * published_high) ** 0.5
        if published_low > 0 and published_high > 0
        else 0.5 * (published_low + published_high)
    )
    return Agreement(
        published_centre=centre,
        published_has_width=has_width,
        median_inside_published=published_low <= p50 <= published_high,
        published_centre_inside_serac=p05 <= centre <= p95,
    )


@dataclass(frozen=True)
class Reproduction:
    """One reproduction target's comparison, pass or fail."""

    target_id: str
    status: str
    published_low: float | None
    published_high: float | None
    published_provenance: str | None
    serac_p05: float | None
    serac_p50: float | None
    serac_p95: float | None
    overlaps: bool
    ratio: float | None
    variance_reduction: float | None
    published_best: float | None = None
    agreement: Agreement | None = None

    @property
    def sanity_ok(self) -> bool:
        if self.ratio is None:
            return True
        return MASS_SANITY[0] <= self.ratio <= MASS_SANITY[1]

    @property
    def within_stated_uncertainty(self) -> bool:
        """The brief's criterion. Absent a comparison at all, it is not met."""
        return self.agreement is not None and self.agreement.ok

    def row(self) -> str:
        if self.status != "computed":
            return f"{self.target_id}: {self.status.upper()} (no comparison possible)"
        assert self.serac_p05 is not None and self.serac_p95 is not None
        published = (
            f"{self.published_low:.3g}-{self.published_high:.3g}"
            if self.published_low is not None
            else "none"
        )
        return (
            f"{self.target_id}: published {published} kg vs serac "
            f"{self.serac_p05:.3g}-{self.serac_p95:.3g} kg -> "
            f"{'overlap' if self.overlaps else 'NO OVERLAP'}"
            + (f", ratio {self.ratio:.2f}" if self.ratio is not None else "")
        )

    def uncertainty_row(self) -> str:
        """One line of evidence for the within-stated-uncertainty criterion."""
        if self.status != "computed":
            return f"{self.target_id}: {self.status.upper()} (no comparison possible)"
        if self.agreement is None:
            return f"{self.target_id}: no published mass or convertible volume to compare against"
        assert self.serac_p05 is not None
        assert self.serac_p50 is not None
        assert self.serac_p95 is not None
        assert self.published_low is not None and self.published_high is not None
        return (
            f"{self.target_id}: published {self.published_low:.3g}-{self.published_high:.3g} kg "
            f"(centre {self.agreement.published_centre:.3g}) vs serac "
            f"{self.serac_p05:.3g}/{self.serac_p50:.3g}/{self.serac_p95:.3g} kg -> "
            f"{self.agreement.reason()}"
        )


def _load_run(repo: Path, target_id: str, reports_dir: Path) -> dict[str, Any] | None:
    path = repo / reports_dir / f"{target_id}.json"
    if not path.exists():
        return None
    payload: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return payload


def compare(target: LfhTarget, payload: dict[str, Any] | None) -> Reproduction:
    """serac's interval against the published one: within stated uncertainty, plus overlap.

    `agreement` carries the brief's criterion; `overlaps` and `ratio` are kept because a
    comparison that does not even overlap, or whose median is a decade out, is worth naming
    separately in the evidence.
    """
    comparison = target.comparison_mass_kg()
    if payload is None:
        return Reproduction(
            target.target_id, "not_run", None, None, None, None, None, None, False, None, None
        )
    history = payload["force_history"]
    if history["status"] != "computed" or history.get("mass") is None:
        return Reproduction(
            target.target_id,
            history["status"],
            comparison[0] if comparison else None,
            comparison[1] if comparison else None,
            comparison[2] if comparison else None,
            None,
            None,
            None,
            False,
            None,
            history.get("variance_reduction"),
        )
    mass = history["mass"]
    p05, p50, p95 = mass["mass_kg_p05"], mass["mass_kg_p50"], mass["mass_kg_p95"]
    if comparison is None:
        return Reproduction(
            target.target_id,
            "computed",
            None,
            None,
            None,
            p05,
            p50,
            p95,
            False,
            None,
            history.get("variance_reduction"),
        )
    low, high, provenance = comparison
    # A converted interval (a published volume times a density range) has no published best
    # value: the publication printed a volume, not a mass, so the centre is derived below.
    best = target.published_mass_kg.best if target.published_mass_kg is not None else None
    agreed = agreement(low, high, best, p05, p50, p95)
    centre = agreed.published_centre
    return Reproduction(
        target_id=target.target_id,
        status="computed",
        published_low=low,
        published_high=high,
        published_provenance=provenance,
        serac_p05=p05,
        serac_p50=p50,
        serac_p95=p95,
        overlaps=p05 <= high and p95 >= low,
        ratio=(p50 / centre) if centre > 0 else None,
        variance_reduction=history.get("variance_reduction"),
        published_best=best,
        agreement=agreed,
    )


def _check_references(suite: Suite, references: LfhReferences) -> bool:
    clearing = references.sources_clearing_bar
    ok = len(clearing) >= REQUIRED_REFERENCES
    suite.check(
        "lfh.published_refs_fetched",
        ok,
        (
            f"published_refs_fetched={ok}: {len(clearing)} of {len(references.sources)} sources "
            f"were fetched, hashed and DOI-resolved in session "
            f"({', '.join(s.id for s in clearing)}); the gate requires "
            f"{REQUIRED_REFERENCES}"
        ),
    )
    missing_excerpt = [
        f"{target.target_id}.{name}"
        for target in references.targets
        for name, quantity in (
            ("published_mass_kg", target.published_mass_kg),
            ("published_peak_force_n", target.published_peak_force_n),
            ("published_volume_m3", target.published_volume_m3),
        )
        if quantity is not None and not quantity.excerpt.strip()
    ]
    suite.check(
        "lfh.published_numbers_carry_a_verbatim_excerpt",
        not missing_excerpt,
        "; ".join(missing_excerpt) or "every published figure carries the sentence it came from",
    )
    conversions = [
        f"{t.target_id}: {t.mass_conversion.from_quantity} -> {t.mass_conversion.to_quantity} "
        f"at {t.mass_conversion.factor_low:g}-{t.mass_conversion.factor_high:g} "
        f"{t.mass_conversion.factor_units}"
        for t in references.targets
        if t.mass_conversion is not None
    ]
    if conversions:
        suite.info("lfh.derived_comparison_intervals", "; ".join(conversions))
    return ok


def _check_reproductions(
    suite: Suite, references: LfhReferences, repo: Path, reports_dir: Path
) -> list[Reproduction]:
    rows = [
        compare(target, _load_run(repo, target.target_id, reports_dir))
        for target in references.reproductions
    ]
    overlapping = [r for r in rows if r.status == "computed" and r.overlaps]
    # Overlap is necessary but not sufficient, and it is not the brief's criterion, so it is
    # reported as a criterion of its own rather than as the gate's pass condition. Its
    # severity is `criterion_unmet` for the same reason the check below is: a reproduction
    # that does not overlap means the physics disagreed with the literature, not that the
    # suite is broken.
    suite.criterion(
        "lfh.reproductions_overlap",
        len(overlapping) >= REQUIRED_REPRODUCTIONS,
        f"{len(overlapping)} of {len(rows)} published reproductions overlap by interval "
        f"(need {REQUIRED_REPRODUCTIONS}; overlap alone does not meet the brief -- see "
        f"lfh.reproductions_within_stated_uncertainty): " + " | ".join(r.row() for r in rows),
    )
    agreeing = [r for r in rows if r.within_stated_uncertainty]
    suite.criterion(
        "lfh.reproductions_within_stated_uncertainty",
        len(agreeing) >= REQUIRED_REPRODUCTIONS,
        (
            f"the brief requires >= {REQUIRED_REPRODUCTIONS} published reproductions within "
            f"stated uncertainty; {len(agreeing)} of {len(rows)} meet it "
            f"({', '.join(r.target_id for r in agreeing) or 'none'}). Within stated uncertainty "
            "means serac's median lies inside the published interval AND the published centre "
            "lies inside serac's 5-95 % interval -- mutual containment of the two stated "
            "uncertainties, not intersection. "
            + " | ".join(r.uncertainty_row() for r in rows)
            + (
                ". This is a criterion of the brief that is not met, not a defect in the code: "
                "the inversion ran, and its answer disagrees with the published one by more "
                "than the published uncertainty allows."
                if len(agreeing) < REQUIRED_REPRODUCTIONS
                else ""
            )
        ),
    )
    unsane = [r for r in overlapping if not r.sanity_ok]
    suite.check(
        "lfh.magnitude_sanity",
        not unsane,
        (
            "; ".join(
                f"{r.target_id}: median/published = {r.ratio:.2f}, outside "
                f"[{MASS_SANITY[0]:.2f}, {MASS_SANITY[1]:.2f}] -- the overlap comes from the "
                "width of serac's interval, not from agreement"
                for r in unsane
                if r.ratio is not None
            )
            or "every overlapping reproduction also agrees in magnitude"
        ),
        Severity.warning,
    )
    _check_published_scalars(suite, references, repo, reports_dir)
    refused = [r for r in rows if r.status == "failed"]
    if refused:
        suite.info(
            "lfh.reproductions_refused",
            "; ".join(
                f"{r.target_id} refused"
                + (f" (VR {r.variance_reduction:.3f})" if r.variance_reduction else "")
                for r in refused
            ),
        )
    return rows


#: The other published scalars serac reports an interval for: `(check suffix, reference field,
#: run-artefact field)`. Mass is not here because it is the reproduction count and because it
#: can also come from a converted volume; these two are read straight off the run.
_PUBLISHED_SCALARS = (
    ("peak_force", "published_peak_force_n", "peak_force_n"),
    ("duration", "published_duration_s", "duration_s"),
)


def _check_published_scalars(
    suite: Suite, references: LfhReferences, repo: Path, reports_dir: Path
) -> None:
    """Published peak force and duration, against the uncertainty each publication stated.

    The brief's quantity is the *force history*, not the mass alone, so every published scalar
    serac reports an interval for is held to the same within-stated-uncertainty rule. Before
    this, peak force was compared only against a factor-of-two band invented here and duration
    was not compared at all -- so the one published quantity serac is known to disagree with
    outright (296 s against Higman's 90 s, see reports/MODEL_CARD_lfh.md) was documented in
    prose and invisible to the gate.
    """
    for suffix, reference_field, artefact_field in _PUBLISHED_SCALARS:
        disagreements: list[str] = []
        evidence: list[str] = []
        # Counted separately so an empty comparison can say *why* it is empty, and so the
        # criterion cannot pass on no evidence at all. `not disagreements` is True when nothing
        # was compared, which would make this check green precisely when it knows least --
        # the failure mode this suite was audited for, reintroduced one level up.
        n_published = 0
        n_uncomputed = 0
        for target in references.targets:
            published = getattr(target, reference_field)
            if published is None:
                continue
            n_published += 1
            payload = _load_run(repo, target.target_id, reports_dir)
            if payload is None:
                n_uncomputed += 1
                continue
            history = payload["force_history"]
            if history["status"] != "computed" or history.get(artefact_field) is None:
                n_uncomputed += 1
                continue
            serac = history[artefact_field]
            agreed = agreement(
                published.low,
                published.high,
                published.best,
                serac["p05"],
                serac["p50"],
                serac["p95"],
            )
            evidence.append(
                f"{target.target_id}: published {published.low:.3g}-{published.high:.3g} "
                f"{published.units} (centre {agreed.published_centre:.3g}) vs serac "
                f"{serac['p05']:.3g}/{serac['p50']:.3g}/{serac['p95']:.3g} -> {agreed.reason()}"
            )
            if not agreed.ok:
                disagreements.append(target.target_id)
        quantity = suffix.replace("_", " ")
        if not evidence:
            # Undecidable, and undecidable is not met. Which of the two causes it is matters:
            # "nobody published this number" is a fact about the literature, "we never computed
            # it" is a fact about this tree, and the old message said the first when it meant
            # either.
            detail = (
                f"no publication in the reference set states a {quantity}, so the brief's "
                "within-stated-uncertainty rule has nothing to bind"
                if n_published == 0
                else (
                    f"{n_published} publication(s) state a {quantity} and none has a computed "
                    f"run to compare against ({n_uncomputed} missing or refused), so the "
                    "criterion could not be evaluated"
                )
            )
            suite.criterion(f"lfh.{suffix}_within_stated_uncertainty", False, detail)
            continue
        coverage = f"{len(evidence)} of {n_published} published {quantity} value(s) compared"
        if n_uncomputed:
            coverage += f", {n_uncomputed} without a computed run"
        suite.criterion(
            f"lfh.{suffix}_within_stated_uncertainty",
            not disagreements,
            f"{coverage}. "
            + "; ".join(evidence)
            + (
                ". This is a criterion of the brief that is not met, not a defect in the code."
                if disagreements
                else ""
            ),
        )
    _check_peak_force_sanity(suite, references, repo, reports_dir)


def _check_peak_force_sanity(
    suite: Suite, references: LfhReferences, repo: Path, reports_dir: Path
) -> None:
    """The factor-of-two band on peak force, kept as a warning underneath the criterion.

    The band is a tolerance invented here rather than one any publication stated, so it may
    flag a suspicious comparison but it must never be what the gate passes on. That confusion
    -- an invented tolerance standing in for a published uncertainty -- is the defect this
    suite was audited for.
    """
    problems: list[str] = []
    checked = 0
    for target in references.targets:
        if target.published_peak_force_n is None:
            continue
        payload = _load_run(repo, target.target_id, reports_dir)
        if payload is None:
            continue
        history = payload["force_history"]
        if history["status"] != "computed" or history.get("peak_force_n") is None:
            continue
        checked += 1
        published = target.published_peak_force_n
        centre = (published.low * published.high) ** 0.5
        ratio = history["peak_force_n"]["p50"] / centre if centre > 0 else float("nan")
        if not FORCE_SANITY[0] <= ratio <= FORCE_SANITY[1]:
            problems.append(
                f"{target.target_id}: peak force median/published = {ratio:.2f}, outside "
                f"[{FORCE_SANITY[0]}, {FORCE_SANITY[1]}]"
            )
    suite.check(
        "lfh.peak_force_magnitude_sanity",
        not problems,
        "; ".join(problems)
        or (
            f"{checked} published peak force(s) within a factor of two"
            if checked
            else "no computed run to compare; see lfh.peak_force_within_stated_uncertainty"
        ),
        Severity.warning,
    )


def _check_runout_bearing(
    suite: Suite, references: LfhReferences, repo: Path, m2_dir: Path
) -> None:
    """serac's inverted direction of motion against a published bearing.

    The strongest independent check available. Nothing in the inversion is fitted to a
    direction, and the two ways the force convention could be wrong -- a mirrored
    `F_north = -Ft` or a flipped transverse sign -- both move this quantity conspicuously. It
    is compared as the force azimuth rotated by 180 degrees, because a slide pushes the ground
    opposite the way it travels.
    """
    problems: list[str] = []
    evidence: list[str] = []
    uncomputed: list[str] = []
    for target in references.targets:
        published = target.published_runout_bearing_deg
        if published is None:
            continue
        payload = _load_run(repo, target.target_id, m2_dir)
        if payload is None:
            uncomputed.append(target.target_id)
            continue
        history = payload["force_history"]
        if history["status"] != "computed" or history.get("force_azimuth_deg") is None:
            uncomputed.append(target.target_id)
            continue
        azimuth = history["force_azimuth_deg"]
        low, mid, high = (
            (azimuth["p05"] + 180.0) % 360.0,
            (azimuth["p50"] + 180.0) % 360.0,
            (azimuth["p95"] + 180.0) % 360.0,
        )
        # `published.best or published.low` inside an arithmetic expression is a precedence
        # trap: `or` binds looser than `-`, so the subtraction happens on the wrong operand
        # and every bearing reads as outside its interval. Bind it once, first.
        target_bearing = published.best if published.best is not None else published.low
        span = (high - low) % 360.0
        offset = (target_bearing - low) % 360.0
        inside = offset <= span
        separation = abs((mid - target_bearing + 180.0) % 360.0 - 180.0)
        evidence.append(
            f"{target.target_id}: published {target_bearing:.0f} deg vs serac "
            f"{low:.0f}-{high:.0f} deg (median {mid:.0f}), "
            f"{'inside' if inside else 'OUTSIDE'} the interval, {separation:.0f} deg from the "
            "median"
        )
        if separation > 45.0:
            problems.append(
                f"{target.target_id}: inverted bearing is {separation:.0f} deg from the "
                "published one"
            )
    if uncomputed and not evidence:
        # Nothing compared is not agreement. Without this the check is green when the only
        # event with a published bearing refuses.
        problems.append(
            f"the published bearing of {', '.join(uncomputed)} could not be compared: "
            "no computed run"
        )
    suite.check(
        "lfh.runout_bearing_matches_published",
        not problems,
        "; ".join(problems) or ("; ".join(evidence) or "no published bearing to compare"),
        Severity.warning if problems else Severity.error,
    )


def _check_no_point_mass(
    suite: Suite, repo: Path, references: LfhReferences, reports_dir: Path
) -> None:
    """The contract must make a point mass unconstructible, and every run must obey it."""
    rejected = False
    try:
        MassEstimate(
            mass_kg_p05=1.0e11,
            mass_kg_p50=1.0e11,
            mass_kg_p95=1.0e11,
            method="combined",
            assumptions=["a point mass must not be constructible"],
        )
    except ValueError:
        rejected = True
    suite.check(
        "lfh.no_point_mass_is_constructible",
        rejected,
        "MassEstimate rejects p05 == p50 == p95"
        if rejected
        else "MassEstimate accepted a point mass; the validator is not doing its job",
    )

    offenders: list[str] = []
    validated = 0
    for target in references.targets:
        payload = _load_run(repo, target.target_id, reports_dir)
        if payload is None:
            continue
        try:
            history = ForceHistory.model_validate(payload["force_history"])
        except ValueError as exc:
            offenders.append(f"{target.target_id}: force history fails its own contract ({exc})")
            continue
        validated += 1
        if history.status == "computed":
            assert history.mass is not None
            if not history.mass.mass_kg_p05 < history.mass.mass_kg_p50 < history.mass.mass_kg_p95:
                offenders.append(f"{target.target_id}: mass is not a strict interval")
            if not history.mass.assumptions:
                offenders.append(f"{target.target_id}: mass carries no assumptions")
        elif history.source_location is not None or history.mass is not None:
            offenders.append(
                f"{target.target_id}: a {history.status} history carries a location or a mass"
            )
    suite.check(
        "lfh.no_point_mass",
        not offenders,
        "; ".join(offenders) or f"{validated} force histories validate and none is a point mass",
    )


def _check_refusals(suite: Suite, repo: Path, references: LfhReferences, reports_dir: Path) -> None:
    """The geometry refusal, exercised directly and then checked in the committed runs."""
    from serac.models.lfh.waveforms import Geometry, refusal_reason

    config = LfhConfig()
    wide_gap = Geometry(
        n_stations=6,
        n_channels=18,
        azimuthal_gap_deg=250.0,
        min_distance_deg=2.0,
        max_distance_deg=9.0,
        station_keys=[f"XX.S{i}" for i in range(6)],
    )
    too_few = Geometry(
        n_stations=3,
        n_channels=9,
        azimuthal_gap_deg=40.0,
        min_distance_deg=2.0,
        max_distance_deg=9.0,
        station_keys=["XX.S0", "XX.S1", "XX.S2"],
    )
    good = Geometry(
        n_stations=8,
        n_channels=24,
        azimuthal_gap_deg=90.0,
        min_distance_deg=1.0,
        max_distance_deg=10.0,
        station_keys=[f"XX.S{i}" for i in range(8)],
    )
    gap_reason = refusal_reason(wide_gap, config)
    few_reason = refusal_reason(too_few, config)
    ok_reason = refusal_reason(good, config)
    suite.check(
        "lfh.refuses_on_large_gap",
        gap_reason is not None and few_reason is not None and ok_reason is None,
        (
            f"250 deg gap -> {gap_reason!r}; 3 stations -> {few_reason!r}; "
            f"8 stations at 90 deg -> {ok_reason!r}"
        ),
    )

    unstated: list[str] = []
    refusals: list[str] = []
    for target in references.targets:
        payload = _load_run(repo, target.target_id, reports_dir)
        if payload is None:
            continue
        history = payload["force_history"]
        if history["status"] == "computed":
            continue
        notes = history.get("notes", "")
        refusals.append(target.target_id)
        if "REFUSED" not in notes:
            unstated.append(f"{target.target_id}: refusal does not say so in its notes")
        if history.get("source_location") is not None:
            unstated.append(f"{target.target_id}: refused but published a location")
        report = repo / reports_dir / f"{target.target_id}.md"
        if report.exists() and "## Refusal" not in report.read_text(encoding="utf-8"):
            unstated.append(f"{target.target_id}: report has no Refusal section")
    suite.check(
        "lfh.refusals_state_their_geometry",
        not unstated,
        "; ".join(unstated)
        or (
            f"{len(refusals)} refusal(s) ({', '.join(refusals) or 'none'}) each state the "
            "geometry and carry no location"
        ),
    )


def _check_fixture_hashes(suite: Suite, repo: Path) -> None:
    """Committed Green's functions and waveforms must still be the bytes that were recorded."""
    ledger = JsonlManifestLedger(repo / "data" / "manifest.jsonl")
    by_path: dict[str, str] = {}
    for entry in ledger.entries():
        if entry.path and entry.sha256:
            by_path[entry.path] = entry.sha256

    for label, directory in (
        ("greens", GREENS_FIXTURE_DIR),
        ("waveforms", WAVEFORM_FIXTURE_DIR),
    ):
        root = repo / directory
        mismatched: list[str] = []
        unrecorded: list[str] = []
        checked = 0
        for path in sorted(root.rglob("*")):
            if not path.is_file() or path.name == "manifest.json":
                continue
            relative = path.relative_to(repo).as_posix()
            expected = by_path.get(relative)
            if expected is None:
                unrecorded.append(relative)
                continue
            checked += 1
            if sha256_of_file(path) != expected:
                mismatched.append(relative)
        suite.check(
            f"lfh.{label}_fixture_hashes",
            not mismatched and not unrecorded,
            (
                "; ".join(
                    [f"changed: {p}" for p in mismatched]
                    + [f"no ledger row: {p}" for p in unrecorded]
                )
                or f"{checked} {label} fixture file(s) re-hashed and matching"
            ),
        )

    modelled = [entry for entry in ledger.entries() if entry.source is DataSource.iris_syngine]
    wrong = [
        f"{e.product_id}: provenance={e.provenance.value}, modelled={e.params.get('modelled')}"
        for e in modelled
        if e.provenance is not Provenance.derived or e.params.get("modelled") is not True
    ]
    suite.check(
        "lfh.greens_are_derived_not_synthetic",
        not wrong and bool(modelled),
        "; ".join(wrong)
        or (
            f"{len(modelled)} Syngine row(s) recorded as provenance=derived with modelled=true "
            "(ADR-0016)"
        ),
    )


#: Modules that must never import the Green's-function machinery. `domain/manifest.py` names
#: `iris_syngine` as a `DataSource`, which is the point -- the ledger has to be able to record
#: modelled data -- so the check looks for *imports*, not for the string.
_BUS_ISOLATED_DIRS = ("streaming", "adapters/bus", "domain")
_FORBIDDEN_IMPORTS = re.compile(
    r"^\s*(?:from\s+serac\.(?:models\.lfh|adapters\.seismic\.syngine)|"
    r"import\s+serac\.(?:models\.lfh|adapters\.seismic\.syngine))",
    re.MULTILINE,
)


def _check_greens_never_on_the_bus(suite: Suite, repo: Path) -> None:
    """Nothing in the streaming, bus or domain layer may import the Green's machinery.

    A Green's function published as a `SeismicTrace` would have to claim `synthetic`
    provenance and would be indistinguishable from a recording downstream (ADR-0016). The
    isolation is structural: if those layers cannot import the code that produces Green's
    functions, they cannot publish one.
    """
    offenders: list[str] = []
    scanned = 0
    for directory in _BUS_ISOLATED_DIRS:
        root = repo / "src" / "serac" / directory
        if not root.exists():
            continue
        for path in sorted(root.rglob("*.py")):
            scanned += 1
            for match in _FORBIDDEN_IMPORTS.finditer(path.read_text(encoding="utf-8")):
                offenders.append(f"{path.relative_to(repo).as_posix()}: {match.group(0).strip()}")
    codec = repo / "src" / "serac" / "domain" / "codec.py"
    if codec.exists() and "greens" in codec.read_text(encoding="utf-8").lower():
        offenders.append("domain/codec.py registers a Green's-function schema on the wire")
    suite.check(
        "lfh.greens_never_published_on_the_bus",
        not offenders,
        "; ".join(offenders)
        or (
            f"{scanned} streaming, bus and domain module(s) scanned; none imports the "
            "Green's-function machinery and no Green's schema is registered on the wire"
        ),
    )


def _check_seal(suite: Suite, repo: Path, references: LfhReferences, reports_dir: Path) -> None:
    try:
        seal = read_seal(repo)
    except ValueError as exc:
        # `Seal` re-hashes its own embedded config on load, so a seal written before a config
        # field changed raises here. Letting that propagate aborts the whole suite with a
        # traceback and writes no report at all -- every other check, passing or failing,
        # becomes invisible. A gate must report its findings even when one artefact is
        # unreadable, so the unreadable artefact is itself a finding.
        suite.check(
            "lfh.seal_present",
            False,
            f"reports/m2/seal.json does not validate ({exc}). The seal records a config hash "
            "that is not the hash of the config it carries, so it cannot be used to show the "
            "reproductions and the new events ran under one configuration. Re-record it with "
            "`serac lfh seal` and re-run the affected events.",
        )
        return
    if seal is None:
        suite.check(
            "lfh.seal_present",
            False,
            "no reports/m2/seal.json: the config was never sealed, so nothing stops it being "
            "changed between the published reproductions and the new-event runs",
        )
        return
    suite.check(
        "lfh.seal_present",
        True,
        f"sealed {seal.config_hash[:16]}... at {seal.sealed_at_utc.isoformat()} "
        f"(git {seal.git_sha[:8] if seal.git_sha else 'unknown'}) covering "
        f"{', '.join(seal.reproductions) or 'no recorded reproductions'}",
    )
    current = LfhConfig().config_hash()
    suite.check(
        "lfh.seal_matches_current_config",
        current == seal.config_hash,
        f"current config hashes to {current[:16]}..., seal records {seal.config_hash[:16]}..."
        if current != seal.config_hash
        else "the working configuration is the sealed one",
    )
    drifted: list[str] = []
    checked = 0
    for target in references.targets:
        payload = _load_run(repo, target.target_id, reports_dir)
        if payload is None:
            continue
        checked += 1
        if payload.get("config_hash") != seal.config_hash:
            drifted.append(
                f"{target.target_id} ran under {str(payload.get('config_hash'))[:16]}..."
            )
    suite.check(
        "lfh.runs_share_the_sealed_config",
        not drifted,
        "; ".join(drifted)
        or (
            f"all {checked} run(s), reproductions and new events alike, carry the sealed "
            "config hash"
        ),
    )


def _check_new_events(
    suite: Suite, repo: Path, references: LfhReferences, reports_dir: Path
) -> None:
    """New-event reports must carry a Disagreement section, whatever the outcome."""
    missing: list[str] = []
    for target in references.new_events:
        report = repo / reports_dir / f"{target.target_id}.md"
        if not report.exists():
            missing.append(f"{target.target_id}: no report written")
            continue
        text = report.read_text(encoding="utf-8")
        if "## Disagreement" not in text:
            missing.append(f"{target.target_id}: report has no Disagreement section")
        if target.public_statements and not any(
            statement[:40] in text for statement in target.public_statements
        ):
            missing.append(f"{target.target_id}: public figures not quoted in the report")
    suite.check(
        "lfh.new_events_report_disagreement",
        not missing,
        "; ".join(missing)
        or (
            f"{len(references.new_events)} new-event report(s) quote the public figures with "
            "attribution and state the numeric relationship"
        ),
    )


#: Which target the offline re-inversion runs on. It was Taan Fiord until 2026-12-24, when Taan
#: Fiord refused on the multiband inputs and so recorded no location to re-invert at. That
#: refusal is reported by the reproduction criteria, not here.
OFFLINE_TARGET = "bingham-canyon-2013-1"


def _check_offline_reinversion(
    suite: Suite, repo: Path, references: LfhReferences, m2_dir: Path
) -> None:
    """Re-run the physics offline from committed bytes and reproduce the committed number.

    Everything else in this suite reads artefacts that a previous run produced. This check
    actually inverts: it loads the committed waveforms and the committed Green's subset with
    the network refused, solves at the location the grid search recorded, and compares the
    peak force with the one in the report. A regression in the design matrix, the filter, the
    rotation or the geocentric distance would move that number.

    The committed Green's subset covers one location at one depth, which is why this
    re-inverts rather than re-searching: the full grid and bootstrap requirement is one to two
    megabytes per event.
    """
    import numpy as np

    from serac.adapters.seismic.syngine import (
        SyngineGreensLibrary,
    )
    from serac.models.lfh.gsf import GreensCache, TrialLocation, kernels_for
    from serac.models.lfh.inversion import invert
    from serac.models.lfh.waveforms import (
        prepare_channels,
        read_event_waveforms,
        select_channels,
        station_weights,
    )

    payload = _load_run(repo, OFFLINE_TARGET, m2_dir)
    if payload is None:
        suite.check("lfh.offline_reinversion", False, f"no committed run for {OFFLINE_TARGET}")
        return
    history = payload["force_history"]
    location = history.get("source_location")
    if location is None or history.get("peak_force_n") is None:
        suite.check(
            "lfh.offline_reinversion", False, f"{OFFLINE_TARGET} recorded no location to re-use"
        )
        return

    config = LfhConfig()
    target = references.target(OFFLINE_TARGET)
    fixture_cache = repo / "data" / "fixtures" / "greens" / "lfh"
    library = SyngineGreensLibrary(fixture_cache, repo_root=repo, allow_network=False)
    ledger = JsonlManifestLedger(repo / "data" / "manifest.jsonl")
    try:
        stream, inventory = read_event_waveforms(repo / target.fixture_dir)
        prepared, _ = prepare_channels(
            stream,
            inventory,
            origin_utc=target.origin_utc,
            source_lat=target.source_latitude,
            source_lon=target.source_longitude,
            config=config,
        )
        channels, _ = select_channels(prepared, config)
        node = TrialLocation(
            float(location["latitude"]),
            float(location["longitude"]),
            float(location["depth_km"]) * 1000.0,
        )
        cache = GreensCache(library, ledger, config)
        kernels = kernels_for(channels, node, cache, station_weights(channels))
        result = invert(
            kernels,
            n_basis=config.n_source_samples,
            stride=1,
            shift=config.greens_shift_samples,
            dt=config.dt_s,
            zero_endpoints=config.regularisation.zero_endpoints,
            lambda_value=history["lambda_value"],
        )
    except Exception as exc:  # a failure here is the finding, not a crash to hide
        suite.check(
            "lfh.offline_reinversion",
            False,
            f"re-inverting {OFFLINE_TARGET} offline failed: {type(exc).__name__}: {exc}",
        )
        return
    finally:
        library.close()

    recomputed = float(np.linalg.norm(result.forces, axis=0).max())
    reported = float(history["peak_force_n"]["p50"])
    # The report's peak is the bootstrap median; the deterministic single solve is compared
    # against the same solve's own scale, so what is checked is that the physics reproduces a
    # peak of the recorded magnitude, not the bootstrap median to five figures.
    ratio = recomputed / reported if reported > 0 else float("inf")
    ok = 0.5 <= ratio <= 2.0
    suite.check(
        "lfh.offline_reinversion",
        ok,
        (
            f"re-inverted {OFFLINE_TARGET} from committed fixtures with the network refused: "
            f"peak {recomputed:.3e} N against the reported bootstrap median {reported:.3e} N "
            f"(ratio {ratio:.3f}), variance reduction {result.variance_reduction:.3f}"
        ),
    )


def _check_candidate(suite: Suite, repo: Path, references: LfhReferences) -> None:
    """A successor config may be sealed, or meet a withheld event, only if it was accepted.

    Both pre-registrations say so: if any pre-seal rule fails, the config is not accepted and
    nothing else is run under it. This is a check on the order of work, not on how good the
    candidate is, so an honest rejection passes it.
    """
    problems: list[str] = []
    statuses: list[str] = []
    for version, n_rules in CANDIDATES.items():
        found, status = _candidate_problems(repo, references, version, n_rules)
        problems += found
        statuses.append(status)
    suite.check(
        "lfh.candidate_config_respects_its_pre_registration",
        not problems,
        "; ".join(problems) or "; ".join(statuses),
    )


def _candidate_problems(
    repo: Path, references: LfhReferences, version: str, n_rules: int
) -> tuple[list[str], str]:
    folder = repo / REPORTS_DIR / f"v{version}"
    path = folder / "acceptance_pre_seal.json"
    accepted, status = False, f"config {version} has no recorded acceptance run"
    problems: list[str] = []
    if path.exists():
        record: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
        broken = [str(rule["rule"]) for rule in record["rules"] if not rule["holds"]]
        accepted = bool(record["accepted_for_sealing"])
        status = f"config {version} " + (
            "met every pre-seal rule"
            if accepted
            else f"was not accepted: {', '.join(broken)} broken"
        )
        if accepted and (broken or len(record["rules"]) != n_rules):
            problems.append(f"the {version} record says accepted, but its own rules do not")
        if record["config_hash"] != config_for_version(version).config_hash():
            problems.append(
                f"the {version} acceptance run was made under a different configuration"
            )
    try:
        seal = read_seal(repo)
    except ValueError:
        seal = None  # reported by lfh.seal_present
    if seal is not None and seal.config.config_version == version and not accepted:
        problems.append(f"{version} is sealed without having been accepted")
    withheld = {t.target_id for t in references.targets if t.role == "new_event"}
    ran = sorted(p.stem for p in folder.glob("**/*.json") if p.stem in withheld)
    if ran and not accepted:
        problems.append(f"{', '.join(ran)} ran under config {version}, which was not accepted")
    return problems, status


def run_suite(repo: Path, m2_dir: Path = REPORTS_DIR) -> SuiteResult:
    """Every check the force-history component must survive to count as validated."""
    suite = Suite(SUITE_NAME, repo)
    try:
        references = load_references(repo)
    except (FileNotFoundError, ValueError) as exc:
        suite.check("lfh.references_load", False, f"{exc}")
        return suite.result()
    suite.check(
        "lfh.references_load",
        True,
        f"{len(references.sources)} sources, {len(references.targets)} targets",
    )

    _check_references(suite, references)
    _check_reproductions(suite, references, repo, m2_dir)
    _check_runout_bearing(suite, references, repo, m2_dir)
    _check_no_point_mass(suite, repo, references, m2_dir)
    _check_refusals(suite, repo, references, m2_dir)
    _check_fixture_hashes(suite, repo)
    _check_greens_never_on_the_bus(suite, repo)
    _check_offline_reinversion(suite, repo, references, m2_dir)
    _check_seal(suite, repo, references, m2_dir)
    _check_new_events(suite, repo, references, m2_dir)
    _check_candidate(suite, repo, references)
    return suite.result()
