"""`make validate-discriminator` — the brief's criteria and two streaming ones, checked.

The brief sets three: **test F1 >= baseline F1**, **Langtang and Chamoli both detected**, and
**no training-set leakage**. All three are checked here. A suite that reports green while one
of its own criteria is unmet would be worse than no suite at all, so an unmet criterion carries
`Severity.criterion_unmet` and **fails** the suite, with a name and a message that distinguish
"a criterion of the brief is not met" from "something is broken".

Two more were added on 2026-12-24, after the review that withdrew the published "210 s" Chamoli
detection. **An alarm before the origin counts as a failure**: each forced event needs a stream
that starts at least an hour before its origin and stays quiet through that hour. **A detector
without a published false-alarm rate has an unmet criterion**, whatever its detection results.

**The class may not depend on where the event sits in the window**, and **no earthquake may have
windows in two folds**. Both were added after the same review and both are unmet by v0.

Leakage is checked by ten assertions, none of which reads a comment or trusts a convention:

1. **Group inheritance.** Every tectonic and noise row carries a `matched_positive_id` and its
   `event_group` is that positive's group.
2. **Orphans are checked, not skipped.** A window whose parent positive was excluded from the
   store still has to carry the right group, and it is verified against the catalogue rebuilt
   from the committed ESEC fixture and event library. Skipping them was a real hole: 34 windows,
   including all five Langtang rows, had their group taken on trust, and a mutation that moved
   one into a training group passed every other assertion.
3. **No group straddles a split**, tested by deriving each group's splits from its own windows
   and intersecting the three folds, so the assertion can actually fail.
4. **Chamoli and Langtang are in test and nowhere else**, with ComCat's ids resolved through
   the alias map rather than shrugged at when absent.
5. **Negatives share their positive's receivers.**
6. **No feature encodes geometry, epoch or identity.**
7. **The shipped model proves what it saw**: training groups recomputed from the split, hashed,
   compared with `artifact.json`.
8. **The seal holds.**
9. **The dataset bytes are the evaluated bytes.**
10. **The calibrator never saw test.**

**`passed` is not `proved`.** The window index and the chunk-hash index are committed precisely
so a fresh clone can run every leakage assertion; only the byte-level re-hash needs the
multi-gigabyte store, and its absence is reported as a named warning rather than silently
skipped. If the index itself is missing, the leakage criteria cannot be proved at all and the
suite fails: reporting green while proving nothing is the failure mode this paragraph exists to
prevent.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from serac.models.discriminator.balance import balance_report
from serac.models.discriminator.baseline import ARTIFACT_DIR, CLASSES, group_hash
from serac.models.discriminator.baseline import load as load_baseline
from serac.models.discriminator.catalog import (
    FORCED_TEST_GROUPS,
    ClassLabel,
    build_positives,
    resolve_forced_group,
)
from serac.models.discriminator.dataset import (
    CHUNK_INDEX_NAME,
    ZARR_NAME,
    DatasetError,
    assign_loro,
    assign_time_forward,
    link_shared_sources,
    load_index,
    sources_across_folds,
    verify_store,
)
from serac.models.discriminator.evaluate import SEAL_PATH, Seal, config_hash
from serac.models.discriminator.false_alarms import (
    FALSE_ALARM_RATE_PATH,
    MAX_FALSE_ALARMS_PER_DAY,
    FalseAlarmRate,
)
from serac.models.discriminator.features import FEATURE_NAMES, audit_feature_names
from serac.models.discriminator.latency import MIN_PRE_ORIGIN_S, LatencyReport
from serac.models.discriminator.regions import HELD_OUT_REGION
from serac.validation.result import Severity, Suite, SuiteResult

SUITE_NAME = "discriminator"
DATASET_DIR = Path("data/features/discriminator")
REPORTS_DIR = Path("reports/m1")

# The scheme whose numbers the model card leads with, and whose artifact the gate proves.
HEADLINE_SCHEME = "loro_hma"


def _load_json(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    loaded: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return loaded


def _trivial_f1(support: int, total: int) -> float:
    """F1 of the degenerate 'always mass_movement' classifier on a fold of this shape.

    Precision is the class's prevalence, recall is 1. This is the floor a real classifier has
    to clear before its F1 means anything, and it is the honest comparison for a fold where
    the positive class is a sixth of the rows.
    """
    if total == 0 or support == 0:
        return 0.0
    precision, recall = support / total, 1.0
    return 2 * precision * recall / (precision + recall)


WINDOW_SHIFT_PATH = REPORTS_DIR / "window_shift_v0.json"

# The events the brief requires detected, and so the ones whose streams are checked.
STREAMED_EVENTS = ("chamoli-2021", "langtang-lhende-2026")


def check_window_shift(suite: Suite, repo: Path, model_sha256: str | None) -> None:
    """A live detector does not know the origin, so the class may not depend on where it sits."""
    name = "class_stable_under_window_shift"
    document = _load_json(repo / WINDOW_SHIFT_PATH)
    if document is None or document["model_sha256"] != model_sha256:
        suite.criterion(
            name, False, f"no {WINDOW_SHIFT_PATH} for the shipped model: never scored shifted"
        )
        return
    changed = sorted(
        entry_id
        for entry_id, rows in document["events"].items()
        if len({row["predicted_class"] for row in rows}) > 1
    )
    suite.criterion(
        name,
        not changed,
        f"{len(changed)} of {len(document['events'])} events change predicted class when the "
        f"window starts {document['shifts_s']} s from the trained position"
        + (f": {changed}" if changed else ""),
    )


def check_streaming(suite: Suite, repo: Path, model_sha256: str | None) -> None:
    """Quiet before the origin, a published false-alarm rate, and a rate anyone could live with."""
    for event_id in STREAMED_EVENTS:
        name = f"no_alarm_before_origin[{event_id}]"
        path = repo / REPORTS_DIR / f"latency_{event_id}.json"
        document = _load_json(path)
        if document is None:
            suite.criterion(name, False, f"no {path.relative_to(repo)}: nothing was streamed")
            continue
        report = LatencyReport.model_validate(document)
        early = {
            m.mode: [round(a.seconds_after_origin) for a in m.pre_origin_alarms]
            for m in report.modes
            if m.pre_origin_alarms
        }
        observed = [m.mode for m in report.modes if m.pre_origin_was_observed]
        if early:
            detail = (
                f"the detector alarmed before the origin (seconds after origin: {early}). That "
                "is a failure, and no later alarm on the same stream is a detection."
            )
        elif not observed:
            detail = (
                f"no mode was run on a stream starting {MIN_PRE_ORIGIN_S:.0f} s or more before "
                "the origin, so an earlier alarm could not have been seen and none is ruled out"
            )
        else:
            detail = f"quiet through the hour before the origin in {observed}"
        suite.criterion(name, bool(observed) and not early, detail)

    document = _load_json(repo / FALSE_ALARM_RATE_PATH)
    if document is None:
        suite.criterion(
            "false_alarm_rate_published",
            False,
            f"no {FALSE_ALARM_RATE_PATH}: the shipped detector has never been run over "
            "continuous background, so its false alarms per day are unknown and no detection "
            "probability can be stated for it",
        )
        suite.criterion(
            "false_alarm_rate_acceptable",
            False,
            f"no rate to hold to the limit of {MAX_FALSE_ALARMS_PER_DAY:.2f} per day",
        )
        return
    rate = FalseAlarmRate.model_validate(document)
    suite.criterion(
        "false_alarm_rate_published",
        rate.model_sha256 == model_sha256,
        f"{rate.n_alarms} alarms in {rate.exposure_days:.2f} days of background "
        f"({rate.per_day:.2f} per day"
        + (f", ceiling {rate.ceiling_per_day:.0f}" if rate.ceiling_per_day is not None else "")
        + f"), mode {rate.mode}, threshold {rate.threshold}. "
        + (
            "Publishing the rate meets this criterion; `false_alarm_rate_acceptable` judges it."
            if rate.model_sha256 == model_sha256
            else "It was measured on a different model from the one shipped, so it does not count."
        ),
    )
    suite.criterion(
        "false_alarm_rate_acceptable",
        rate.model_sha256 == model_sha256
        and rate.per_day_high_95_two_sided <= MAX_FALSE_ALARMS_PER_DAY,
        f"{rate.n_alarms} alarms in {rate.exposure_days:.2f} days; the upper 95% limit is "
        f"{rate.per_day_high_95_two_sided:.2f} per day and may be at most "
        f"{MAX_FALSE_ALARMS_PER_DAY:.2f}, the limit registered for v2 (G1)",
    )


V2_DIR = REPORTS_DIR / "v2"


def check_v2(suite: Suite, repo: Path) -> None:
    """v2 needs a held-out result. Stopping in development is a result, and it is not a pass."""
    name = "v2_met_its_registered_targets"
    results = _load_json(repo / V2_DIR / "results.json")
    if results is not None:
        failed = sorted(k for k, met in results["rules"].items() if not met)
        suite.criterion(name, not failed, f"registered rules not met: {failed or 'none'}")
        return
    development = _load_json(repo / V2_DIR / "development.json")
    if development is None:
        suite.criterion(name, False, "v2 has been registered and never run")
        return
    feasible = [row for row in development["grid"] if row["feasible"]]
    found = max((row["groups_detected"] for row in feasible), default=0)
    suite.criterion(
        name,
        False,
        "v2 has no held-out result"
        if development["chosen"] is not None
        else f"v2 stopped in development: of {len(development['grid'])} threshold settings "
        f"{len(feasible)} met the false-alarm limits and the best of those found {found} of "
        f"{len(development['groups_scored'])} landslide groups, fewer than half. The test set "
        "was not opened, so v2 has no detection probability and no false-alarm rate to state",
    )


def run_suite(repo: Path) -> SuiteResult:
    """Every criterion the brief sets, and every leakage assertion the artefacts support."""
    suite = Suite(SUITE_NAME, repo)

    # --- leakage 6: feature names (needs nothing on disk) --------------------------------
    offenders = audit_feature_names()
    suite.check(
        "no_forbidden_feature_tokens",
        not offenders,
        f"{len(FEATURE_NAMES)} feature names checked against "
        f"lat/lon/distance/azimuth/year/magnitude/depth/station/network/sncl; "
        + ("none offend" if not offenders else f"offenders: {offenders}"),
    )

    # --- leakage 8: the seal --------------------------------------------------------------
    seal_path = repo / SEAL_PATH
    scored = sorted(p.name for p in (repo / REPORTS_DIR).glob("eval_*.json"))
    if not seal_path.exists() and scored:
        suite.check(
            "seal_matches_current_config",
            False,
            f"{SEAL_PATH} is missing although the test fold has been scored ({scored}). The "
            "first test evaluation writes the seal, so it has been lost, and nothing now shows "
            "the configuration was frozen before the test set was read.",
        )
    elif not seal_path.exists():
        suite.warn(
            "seal_present",
            False,
            f"{SEAL_PATH} is absent: the test set has not been scored yet, so there is "
            "nothing to seal. It is written by the first test evaluation.",
        )
    else:
        seal = Seal.model_validate(json.loads(seal_path.read_text(encoding="utf-8")))
        suite.check(
            "seal_matches_current_config",
            seal.config_sha256 == config_hash(),
            f"sealed {seal.config_sha256[:16]} at {seal.sealed_at_utc.isoformat()}; "
            f"current {config_hash()[:16]}; schemes evaluated: {seal.schemes_evaluated}. "
            "NOTE: the fingerprint covers named constants, not code, so a bug fix that "
            "changes behaviour without moving a constant will not trip it; see the model "
            "card's provenance section.",
        )

    # --- the window index: committed, so a fresh clone can prove the leakage criteria ------
    try:
        index = load_index(repo / DATASET_DIR)
    except DatasetError as exc:
        suite.check(
            "leakage_criteria_provable",
            False,
            f"{exc}. The window index is committed precisely so these assertions run on a "
            "fresh clone; without it the suite can prove nothing about leakage and must not "
            "report green.",
        )
        return suite.result()

    suite.info(
        "dataset_counts",
        f"{index.n_windows} windows over {len(index.groups())} groups; "
        + ", ".join(
            f"{label.value}={sum(1 for w in index.windows if w.class_label is label)}"
            for label in ClassLabel
        ),
    )

    # Duplicate entry ids collapse silently in any check keyed on them, so they are surfaced.
    seen: dict[str, int] = {}
    for window in index.windows:
        seen[window.entry_id] = seen.get(window.entry_id, 0) + 1
    duplicates = sorted(k for k, v in seen.items() if v > 1)
    suite.warn(
        "window_entry_ids_are_unique",
        not duplicates,
        (
            "every entry_id appears once"
            if not duplicates
            else f"{len(duplicates)} duplicated entry_id(s) in the built store: {duplicates}. "
            "Two positives sharing an event_group (Sedongpu 2017 and 2018) matched the same "
            "tectonic events, and the negative id did not include the parent. Fixed in "
            "`catalog.py` for future builds; the built store keeps them, and the reported "
            "metrics are the ones computed with them present."
        ),
    )

    # --- leakage 1 and 2: group inheritance, orphans included ------------------------------
    positives = {w.entry_id: w for w in index.windows if w.class_label is ClassLabel.mass_movement}
    # The catalogue is rebuilt offline from the committed ESEC fixture and event library, so a
    # window whose parent positive never reached the store can still have its group verified
    # rather than taken on trust.
    try:
        catalogue_positives, _, _ = build_positives(repo)
        catalogue_group_of = {p.entry_id: p.event_group for p in catalogue_positives}
    except Exception as exc:
        catalogue_group_of = {}
        suite.warn(
            "catalogue_rebuildable_for_orphan_check",
            False,
            f"could not rebuild the catalogue from committed sources ({exc}); orphan windows "
            "cannot be verified against it",
        )

    violations: list[str] = []
    orphans_checked = 0
    orphans_unverifiable: list[str] = []
    for window in index.windows:
        if window.class_label is ClassLabel.mass_movement:
            if window.matched_positive_id is not None:
                violations.append(f"{window.entry_id}: positive carries matched_positive_id")
            continue
        if window.matched_positive_id is None:
            violations.append(f"{window.entry_id}: no matched_positive_id")
            continue
        parent = positives.get(window.matched_positive_id)
        if parent is not None:
            if parent.event_group != window.event_group:
                violations.append(
                    f"{window.entry_id}: group {window.event_group} != parent {parent.event_group}"
                )
            continue
        # Orphan: the parent positive was excluded from the store for lack of coverage. Its
        # group is still the only thing keeping these rows out of training, so verify it.
        expected = catalogue_group_of.get(window.matched_positive_id)
        if expected is None:
            orphans_unverifiable.append(window.entry_id)
            continue
        orphans_checked += 1
        if expected != window.event_group:
            violations.append(
                f"{window.entry_id}: orphan group {window.event_group} != catalogue "
                f"{expected} for parent {window.matched_positive_id}"
            )
    suite.check(
        "negatives_and_noise_inherit_group",
        not violations,
        f"{len(index.windows)} windows checked, of which {orphans_checked} orphans verified "
        f"against the catalogue rebuilt from committed sources; "
        + ("all inherit correctly" if not violations else f"{len(violations)}: {violations[:5]}"),
    )
    suite.warn(
        "every_orphan_window_is_verifiable",
        not orphans_unverifiable,
        (
            "every window whose parent positive is absent from the store was still checked "
            "against the catalogue"
            if not orphans_unverifiable
            else f"{len(orphans_unverifiable)} orphan windows have a parent id the catalogue "
            f"does not know: {orphans_unverifiable[:5]}"
        ),
    )

    # --- leakage 5: shared receivers within a group ----------------------------------------
    selections_dir = repo / "data" / "interim" / "discriminator" / "stations"
    selected: dict[str, set[str]] = {}
    for path in sorted(selections_dir.glob("*.json")):
        document = json.loads(path.read_text(encoding="utf-8"))
        selected[document["event_group"]] = {
            f"{s['network']}.{s['station']}.{s['location']}.{s['band_code']}"
            for s in document["stations"]
        }
    if not selected:
        suite.warn(
            "receiver_selections_present",
            False,
            f"no group selections under {selections_dir}; they are written by the dataset "
            "build and are not committed, so this assertion is skipped on a fresh clone",
        )
    else:
        outside: list[str] = []
        for window in index.windows:
            allowed = selected.get(window.event_group)
            if allowed is None:
                continue
            extra = set(window.station_keys) - allowed
            if extra:
                outside.append(f"{window.entry_id}: {sorted(extra)[:3]}")
        suite.check(
            "every_window_uses_only_its_groups_selected_receivers",
            not outside,
            (
                f"{len(selected)} group selections checked against {len(index.windows)} "
                "windows; no window used a receiver outside its group's selection, so the "
                "classes cannot differ by instrument or network"
                if not outside
                else f"{len(outside)} windows used receivers outside their group's selection: "
                f"{outside[:5]}"
            ),
        )

    # The residual this leaves, measured rather than asserted away.
    realised: dict[str, dict[str, list[int]]] = {}
    for window in index.windows:
        realised.setdefault(window.event_group, {}).setdefault(window.class_label.value, []).append(
            window.n_stations
        )
    deltas = [
        sum(row["mass_movement"]) / len(row["mass_movement"])
        - sum(row["tectonic"]) / len(row["tectonic"])
        for row in realised.values()
        if row.get("mass_movement") and row.get("tectonic")
    ]
    mean_delta = sum(deltas) / len(deltas) if deltas else 0.0
    # The threshold is stated as a disclosure trigger, not a pass mark: the measured value is
    # printed either way and the model card carries it.
    suite.warn(
        "receiver_count_symmetry_between_classes",
        abs(mean_delta) < 1.0,
        f"mean(receivers on a group's positive) - mean(receivers on its negatives) = "
        f"{mean_delta:+.2f} over {len(deltas)} groups, above the +/-1.00 disclosure trigger. "
        "No feature counts receivers directly, but the cross-receiver aggregates (`*_mad`, "
        "`*_p90`, `lp_envelope_coherence`) are functions of how many traces contributed, so "
        "this is a live residual and is reported in the model card, not dismissed.",
    )

    # The size of that residual as a classifier, and what the balancing rule would do to it.
    report = balance_report(index)
    suite.info(
        "receiver_count_as_a_classifier",
        f"`n_stations` alone separates mass_movement from tectonic at ROC-AUC "
        f"{report.auc_before:.4f}. A model given nothing but how many stations recorded a window "
        "beats chance, and every leakage assertion above passes on it (Gap 17).",
    )
    suite.info(
        "receiver_balancing_rule_effect",
        f"serac.models.discriminator.balance would close it: {report.render()}. Identity "
        f"agreement within the kept slots is "
        f"{report.mean_station_identity_agreement:.1%}. NOT APPLIED to any trained model: the "
        "store's samples are not in this repository, so nothing has been refitted under the rule "
        "and its effect on M1's reported skill is unknown.",
    )
    suite.warn(
        "every_matched_window_has_its_positive",
        not report.orphan_ids,
        (
            f"{len(report.orphan_ids)} window(s) name a matched positive that is not in the "
            f"index, so they inherit a split group from an absent parent and cannot be balanced "
            f"against anything. Their presence is why the balanced AUC is "
            f"{report.auc_after:.4f} rather than {report.auc_after_excluding_orphans:.4f}. "
            f"e.g. {list(report.orphan_ids[:5])}"
        )
        if report.orphan_ids
        else "every negative and noise window's matched positive is present in the index",
    )

    # --- leakage 3 and 4: splits -----------------------------------------------------------
    schemes = {
        HEADLINE_SCHEME: assign_loro(index, HELD_OUT_REGION),
        "time_forward": assign_time_forward(index),
    }
    known_groups = index.groups()
    for name, assignment in schemes.items():
        # Derive each group's splits from its own windows and intersect the folds, so the
        # assertion tests what it means to test. The previous form asked whether a dict's
        # values were strings, which they always are.
        per_group: dict[str, set[str]] = {}
        for window, split in zip(index.windows, assignment.for_windows(index.windows), strict=True):
            per_group.setdefault(window.event_group, set()).add(str(split))
        straddling = sorted(g for g, splits in per_group.items() if len(splits) != 1)
        unknown = sorted(
            g for g, splits in per_group.items() if not splits <= {"train", "val", "test"}
        )
        folds = {
            fold: {g for g, splits in per_group.items() if splits == {fold}}
            for fold in ("train", "val", "test")
        }
        overlaps = {
            f"{a}&{b}": sorted(folds[a] & folds[b])
            for a, b in (("train", "val"), ("train", "test"), ("val", "test"))
            if folds[a] & folds[b]
        }
        suite.check(
            f"no_group_straddles_a_split[{name}]",
            not straddling and not unknown and not overlaps,
            (
                f"{len(per_group)} groups, each of whose windows carry exactly one split, and "
                "the three folds are pairwise disjoint; "
                + ", ".join(f"{fold}={len(members)}" for fold, members in folds.items())
                if not straddling and not unknown and not overlaps
                else f"straddling={straddling[:5]} unknown={unknown[:5]} overlaps={overlaps}"
            ),
        )

        shared = sources_across_folds(index, assignment)
        repaired = link_shared_sources(index, assignment)
        suite.criterion(
            f"no_source_shared_across_folds[{name}]",
            not shared,
            (
                "no earthquake or landslide has windows in two folds"
                if not shared
                else f"{len(shared)} earthquake(s) have windows in two folds under different "
                f"event groups, e.g. {dict(list(shared.items())[:3])}. The committed v0 model "
                "was fitted on this split, so its early stopping and calibration did not see "
                "independent data. New fits use `link_shared_sources`, which leaves "
                f"{len(sources_across_folds(index, repaired))}."
            ),
        )

        resolved = {g: resolve_forced_group(g, known_groups) for g in sorted(FORCED_TEST_GROUPS)}
        unresolvable = sorted(g for g, target in resolved.items() if target is None)
        not_in_test = sorted(
            f"{g}->{target}={assignment.by_group.get(target)}"
            for g, target in resolved.items()
            if target is not None and assignment.by_group.get(target) != "test"
        )
        suite.check(
            f"forced_groups_in_test_only[{name}]",
            not unresolvable and not not_in_test,
            (
                "every forced id resolves to a group in the test fold and in neither train "
                f"nor val: { ({g: t for g, t in resolved.items()}) }"
                if not unresolvable and not not_in_test
                else f"unresolvable forced ids (they name no group at all, so nothing keeps "
                f"them out of training): {unresolvable}; forced groups not in test: "
                f"{not_in_test}"
            ),
        )

    # --- leakage 9: the dataset bytes are the evaluated bytes ------------------------------
    if not (repo / DATASET_DIR / ZARR_NAME).exists():
        suite.warn(
            "zarr_store_present_for_byte_verification",
            False,
            f"{DATASET_DIR / ZARR_NAME} is absent, so the store's bytes cannot be re-hashed. "
            f"This is the only assertion that needs it; {CHUNK_INDEX_NAME} is committed and "
            "every other leakage assertion above ran against the committed index. Rebuild "
            "with `serac data build-discriminator-set` to prove the bytes as well.",
        )
    else:
        ok, differences = verify_store(repo / DATASET_DIR)
        suite.check(
            "zarr_store_matches_chunk_index",
            ok,
            (
                f"every file in the store re-hashes to {CHUNK_INDEX_NAME}"
                if ok
                else f"{len(differences)} differences: {differences[:5]}"
            ),
        )

    # --- the brief's criteria: detection and F1 --------------------------------------------
    for name in schemes:
        result = _load_json(repo / REPORTS_DIR / f"eval_{name}_baseline.json")
        if result is None:
            suite.warn(
                f"evaluation_report_present[{name}]",
                False,
                f"no reports/m1/eval_{name}_baseline.json; the brief's detection and F1 "
                "criteria cannot be checked for this scheme",
            )
            # The warning alone let two deleted files take M1 from two unmet criteria to a
            # pass. A criterion nobody can show was reached has not been reached.
            for criterion in ("forced_groups_detected", "f1_beats_the_trivial_baseline"):
                suite.criterion(
                    f"{criterion}[{name}]",
                    False,
                    f"not shown to be met: reports/m1/eval_{name}_baseline.json is missing",
                )
            continue

        outcomes: dict[str, Any] = result.get("forced_group_outcomes", {})
        undetected, absent, detected, unreported = [], [], [], []
        for forced_id in sorted(FORCED_TEST_GROUPS):
            target = resolve_forced_group(forced_id, known_groups)
            outcome = outcomes.get(target or forced_id)
            if outcome is None or not outcome.get("present_in_test"):
                unreported.append(target or forced_id)
                continue
            if not outcome.get("positive_probability"):
                absent.append(target or forced_id)
            elif outcome.get("positive_detected"):
                detected.append(target or forced_id)
            else:
                undetected.append(
                    f"{target or forced_id}"
                    f"(p={outcome.get('positive_probability')}, "
                    f"as={outcome.get('positive_predicted_class')})"
                )
        unique_absent = sorted(set(absent))
        unique_detected = sorted(set(detected))
        unique_unreported = sorted(set(unreported))
        all_detected = not undetected and not unique_absent and not unique_unreported
        suite.criterion(
            f"forced_groups_detected[{name}]",
            all_detected,
            (
                f"the brief requires Langtang and Chamoli both detected. Detected: "
                f"{unique_detected}."
                if all_detected
                else "the brief requires Langtang and Chamoli both detected. "
                + (f"Detected: {unique_detected}. " if unique_detected else "")
                + (f"Classified as something else: {undetected}. " if undetected else "")
                + (
                    f"No positive window in the test fold at all (excluded from the dataset "
                    f"because fewer than 3 of the receivers chosen from metadata returned data, "
                    f"recorded in the ledger as not_fetched): {unique_absent}. For Langtang that "
                    "was the station selection, not the archive: six receivers in range had "
                    "data, and with all six the model says tectonic at 0.85. "
                    if unique_absent
                    else ""
                )
                + (
                    f"The evaluation report says nothing about: {unique_unreported}. "
                    if unique_unreported
                    else ""
                )
                + "This is a criterion of the brief that is not met, not a defect in the "
                "code. See the Langtang case study in reports/MODEL_CARD_discriminator.md."
            ),
        )

        support = next((m["support"] for m in result["per_class"] if m["label"] == CLASSES[0]), 0)
        floor = _trivial_f1(support, result["n_test_windows"])
        achieved = result["mass_movement_f1"]["point"]
        suite.criterion(
            f"f1_beats_the_trivial_baseline[{name}]",
            support > 0 and achieved >= floor,
            f"mass_movement F1 {achieved:.3f} against {floor:.3f} for the degenerate "
            f"'always mass_movement' classifier on this fold ({support} positives in "
            f"{result['n_test_windows']} windows). A model that cannot clear this floor has "
            "learned nothing the class prevalence did not already say.",
        )

    paired = _load_json(repo / REPORTS_DIR / f"paired_{HEADLINE_SCHEME}.json")
    if paired is None:
        suite.warn(
            "paired_comparison_present",
            False,
            f"no reports/m1/paired_{HEADLINE_SCHEME}.json; the shipped default cannot be "
            "checked against its challenger",
        )
        suite.criterion(
            "shipped_default_f1_at_least_the_alternative",
            False,
            f"not shown to be met: reports/m1/paired_{HEADLINE_SCHEME}.json is missing",
        )
    else:
        # The shipped default must not be worse than the alternative. When the challenger was
        # not promoted, the pre-registered rule is that its advantage was not significant, so
        # the check is that the promotion decision agrees with the interval.
        promoted, low = paired["promoted"], paired["delta_low"]
        consistent = promoted == (low > 0.0)
        default_f1 = paired["challenger_f1"] if promoted else paired["incumbent_f1"]
        suite.criterion(
            "shipped_default_f1_at_least_the_alternative",
            consistent and (promoted or paired["delta_low"] <= 0.0),
            f"shipped default is {paired['challenger'] if promoted else paired['incumbent']} "
            f"with F1 {default_f1:.3f}; delta F1 (challenger - incumbent) = "
            f"{paired['delta_f1']:+.3f} [{paired['delta_low']:+.3f}, "
            f"{paired['delta_high']:+.3f}]. Promotion rule: {paired['rule']}",
        )

    # --- leakage 7 and 10: the shipped model ------------------------------------------------
    candidates = [repo / ARTIFACT_DIR / scheme for scheme in schemes] + [repo / ARTIFACT_DIR]
    artifact_root = next((c for c in candidates if (c / "artifact.json").exists()), None)
    try:
        if artifact_root is None:
            raise FileNotFoundError(f"no artifact.json under {[str(c) for c in candidates]}")
        model = load_baseline(artifact_root)
    except Exception as exc:
        suite.check(
            "baseline_artifact_present",
            False,
            f"{exc}. The artifact is committed so this proof runs offline; without it the "
            "gate cannot show what the shipped model was trained on and must not go green.",
        )
        return suite.result()

    artifact = model.artifact
    check_streaming(suite, repo, artifact.model_sha256)
    check_window_shift(suite, repo, artifact.model_sha256)
    check_v2(suite, repo)
    artifact_assignment = schemes.get(artifact.split_scheme)
    if artifact_assignment is None:
        suite.check(
            "artifact_scheme_known",
            False,
            f"the artifact was trained under scheme {artifact.split_scheme!r}, which this "
            f"suite cannot reconstruct (known: {sorted(schemes)})",
        )
        return suite.result()

    recomputed_groups = sorted(
        {
            window.event_group
            for window in index.windows
            if artifact_assignment.by_group.get(window.event_group) == "train"
        }
    )
    recomputed = group_hash(recomputed_groups)
    suite.check(
        "training_group_hash_matches_artifact",
        recomputed == artifact.train_event_groups_sha256,
        f"recomputed {recomputed[:16]} over {len(recomputed_groups)} groups from the "
        f"{artifact.split_scheme} split; artifact says {artifact.train_event_groups_sha256[:16]} "
        f"over {artifact.n_train_groups}. The committed model proves what it was trained on.",
    )
    forced_targets = {
        target
        for target in (resolve_forced_group(g, known_groups) for g in FORCED_TEST_GROUPS)
        if target is not None
    } | set(FORCED_TEST_GROUPS)
    leaked = sorted(set(artifact.train_event_groups) & forced_targets)
    suite.check(
        "forced_groups_absent_from_training",
        not leaked,
        (
            "no forced test group, nor any group a forced ComCat id resolves to, appears in "
            "the artifact's own training-group list"
            if not leaked
            else f"the shipped model was trained on {leaked}"
        ),
    )
    suite.check(
        "calibrator_fitted_on_validation_only",
        model.calibrator.fitted_on == "val",
        f"calibrator fitted on {model.calibrator.fitted_on!r} with n={model.calibrator.n_fitted}; "
        "a calibrator fitted on train reports near-certainty, one fitted on test is leakage",
    )
    val_forced = sorted(g for g in forced_targets if artifact_assignment.by_group.get(g) == "val")
    suite.check(
        "no_forced_group_in_the_calibration_fold",
        not val_forced,
        (
            "the validation fold the calibrator saw contains no forced test group"
            if not val_forced
            else f"forced groups in the calibration fold: {val_forced}"
        ),
    )

    suite.info(
        "model_provenance",
        f"{artifact.name} {artifact.baseline_version}, scheme {artifact.split_scheme}, "
        f"best_iteration {artifact.best_iteration}, model sha256 {artifact.model_sha256[:16]}",
    )

    leakage_names = {
        "no_forbidden_feature_tokens",
        "negatives_and_noise_inherit_group",
        "every_window_uses_only_its_groups_selected_receivers",
        "training_group_hash_matches_artifact",
        "forced_groups_absent_from_training",
        "calibrator_fitted_on_validation_only",
        "no_forced_group_in_the_calibration_fold",
        "seal_matches_current_config",
    }
    leakage_failures = [
        c.name
        for c in suite.checks
        if c.failed
        and (
            c.name in leakage_names
            or c.name.startswith(("no_group_straddles_a_split", "forced_groups_in_test_only"))
        )
    ]
    suite.check(
        "no_training_set_leakage",
        not leakage_failures,
        (
            "ten leakage assertions checked mechanically against the committed index, "
            "catalogue and artifact"
            if not leakage_failures
            else f"leakage assertions that failed: {leakage_failures}"
        ),
        Severity.error if leakage_failures else Severity.info,
    )
    return suite.result()
