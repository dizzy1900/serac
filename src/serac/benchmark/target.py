"""Langtang, the target: what its event record says, in the harness's own terms (section 15).

Langtang is forecast last and is not blind: its outcome was known when the protocol was written. It
is used twice, and neither use can touch the six sites' own results, which are complete before
anything here is read:

* rule R8 asks whether the forecast learned from the six sites excludes what happened there;
* friction conditioned on its arrivals is tried on the six sites, and decides nothing.

It has no `observations.json`. What happened is in `data/events/langtang-lhende-2026.json`, whose
hash is part of the freeze. The runs themselves need an event pack, like any other event.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path

from pydantic import ValidationError

from serac.benchmark.inference import Box, ln_volume_bounds
from serac.benchmark.packs import (
    Basis,
    EventInputs,
    Observation,
    PackError,
    Quantity,
    Release,
    Role,
    Shape,
)
from serac.benchmark.protocol import TARGET_EVENT
from serac.domain.events import MassMovementEvent
from serac.models.runout.observed import record_path, targets_from_record


@dataclass(frozen=True)
class TargetRecord:
    arrivals: list[Observation]
    """In seconds after the event's origin time, in the record's order."""
    volume_m3: tuple[float, float]
    """The attributed public range: from the lowest published figure to the highest."""


def load_target_record(root: Path) -> TargetRecord:
    """Read the target's outcome from the event library."""
    path = record_path(root, TARGET_EVENT)
    record = MassMovementEvent.model_validate_json(path.read_bytes())
    arrivals = []
    for target in targets_from_record(record):
        low, high = target.arrival_low_min, target.arrival_high_min
        if low is None or high is None:
            continue
        transect = pack_transect_id(target.transect_id)
        # Built without the checks of an event pack. The event library has checked these sources by
        # its own rules, which do not ask for the words a figure was read from.
        arrivals.append(
            Observation.model_construct(
                id=f"arrival_{transect}",
                quantity=Quantity.arrival_s,
                role=Role.secondary,
                shape=Shape.interval,
                low=60.0 * low,
                high=60.0 * high,
                value_basis=Basis.published,
                uncertainty_basis=Basis.published,
                uncertainty_note="the interval of the event record",
                transect_id=transect,
                sources=[],
            )
        )
    known = record.source_volume_m3
    if known is not None:
        return TargetRecord(arrivals, (known.low, known.high))
    note = record.field_notes.get("source_volume_m3")
    if note is None or not note.public_estimates:
        raise PackError(f"{path.name} attributes no public estimate of the volume")
    estimates = note.public_estimates
    return TargetRecord(arrivals, (min(e.low for e in estimates), max(e.high for e in estimates)))


def pack_transect_id(record_id: str) -> str:
    """Packs allow no hyphen in a transect's name."""
    return record_id.replace("-", "_")


def target_box(box: Box, release: Release) -> Box:
    """The design ranges, with the release volume drawn from the target's own public range.

    A quarter to four times the middle would leave out part of a range this wide. The points are
    the same sequence as everywhere else.
    """
    return replace(box, ln_volume_factor=ln_volume_bounds(release))


def check_target_pack(inputs: EventInputs, record: TargetRecord) -> None:
    """Refuse a pack that was not made from this record."""
    volume = inputs.release.volume_m3
    if (volume.low, volume.high) != record.volume_m3:
        raise PackError(
            f"{inputs.event_id}: the pack's volume, {volume.low:g} to {volume.high:g} m3, is not "
            f"the record's public range, {record.volume_m3[0]:g} to {record.volume_m3[1]:g} m3"
        )
    for obs in record.arrivals:
        inputs.transect(str(obs.transect_id))


def pack_against_record(
    root: Path, inputs: EventInputs, wanted: int
) -> tuple[list[str], list[str]]:
    """Where the pack contradicts the event record, and what the record itself lacks, in words.

    For a freeze, which must not go ahead on a pack that the evaluation would refuse after all the
    runs. Nothing of what happened is returned beyond the sentence.
    """
    path = record_path(root, TARGET_EVENT)
    if not path.is_file():
        return [], [f"{path.name} is not in the event library"]
    try:
        record = load_target_record(root)
        check_target_pack(inputs, record)
    except (PackError, ValidationError) as exc:
        return [str(exc)], []
    found = len(record.arrivals)
    return [], [] if found == wanted else [f"the event record has {found} arrivals, not {wanted}"]


def last_transect(inputs: EventInputs, record: TargetRecord) -> Observation:
    """The one furthest down the path."""
    return max(
        record.arrivals, key=lambda obs: inputs.transect(str(obs.transect_id)).chainage_km.middle
    )
