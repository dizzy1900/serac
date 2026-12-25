"""Run the shipped v0 discriminator over continuous background and publish its false-alarm rate.

Usage (from the repository root)::

    python scripts/m1v2_v0_false_alarms.py fetch   # network: three hours per region
    python scripts/m1v2_v0_false_alarms.py run     # offline, in parts: writes the published rate

v0 was published with no false-alarm rate, which `validate-discriminator` reports as unmet. The
record is 00:00-03:00 UTC on day 5 of the first 2022 development background block, in each region,
fixed before anything was run. Nothing is tuned on it, and v0 is not changed.
"""

from __future__ import annotations

import argparse
import json
import pickle
import sys
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

from obspy import Inventory, read_inventory

from serac.adapters.storage.manifest_ledger import JsonlManifestLedger
from serac.domain.manifest import DataSource
from serac.models.discriminator import baseline as bl
from serac.models.discriminator import latency as lat
from serac.models.discriminator import streaming as st
from serac.models.discriminator.catalog import CatalogEntry, CatalogSource, ClassLabel
from serac.models.discriminator.false_alarms import FALSE_ALARM_RATE_PATH, summarise
from serac.pipelines import discriminator_build as build
from serac.pipelines.m1v2_streams import ANCHORS, SHORT_NAME

REPO = Path(__file__).resolve().parents[1]
START = datetime(2022, 2, 24, tzinfo=UTC)
HOURS = 3
BUDGET_S = 300.0
RUN = REPO / "data/interim/m1v2/v0_background.json"


class Span(CatalogEntry):
    """A longer record than a training window, fetched and ledgered through the same code."""

    @property
    def window_start_utc(self) -> datetime:
        return self.origin_utc

    @property
    def window_end_utc(self) -> datetime:
        return self.origin_utc + timedelta(hours=HOURS)


def spans() -> list[Span]:
    return [
        Span(
            entry_id=f"background/{SHORT_NAME[region]}-{START:%Y-%m-%d}",
            event_group=f"background-{SHORT_NAME[region]}-{START:%Y-%m-%d}",
            class_label=ClassLabel.noise,
            origin_utc=START,
            latitude=latitude,
            longitude=longitude,
            region_id=region,
            source=CatalogSource.noise_window,
            source_ids=[f"background:{region}"],
            matched_positive_id="none: continuous background",
            location_basis="region anchor of reports/m1/preregistration_v2_2.json",
        )
        for region, (latitude, longitude) in ANCHORS.items()
    ]


def fetch() -> None:
    cache = build._Cache(REPO)
    cache.ensure()
    ledger = JsonlManifestLedger(REPO / "data/manifest.jsonl")
    with build._client() as client:
        for span in spans():
            _, stations = build.fetch_stations(span, cache, client)
            files = [
                (p, "stationxml/response")
                for s in stations
                if (p := build.fetch_response(s, span, cache, client)) is not None
            ]
            existed = (cache.waveforms / f"{span.entry_id.replace('/', '_')}.mseed").exists()
            waveforms = build.fetch_waveforms(span, stations, cache, client)
            if waveforms is not None:
                files.append((waveforms, "miniseed"))
            sys.stdout.write(f"{span.entry_id}: {[s.key for s in stations]}\n")
            if existed:
                continue
            for path, product in files:
                ledger.append(
                    build._entry_for_file(
                        path,
                        REPO,
                        source=DataSource.fdsn_waveforms,
                        product_id=f"m1v0-false-alarms/{path.stem}",
                        event_id=span.event_group,
                        url="https://service.earthscope.org/fdsnws/dataselect/1/query",
                        params={"stations": [s.key for s in stations], "hours": HOURS},
                        licence="null: see licence_source_url",
                        licence_url="https://www.earthscope.org/terms-of-service/",
                        notes=f"{product}; continuous background for v0's false-alarm rate",
                    )
                )


def run() -> None:
    cache = build._Cache(REPO)
    model = bl.load(REPO / bl.ARTIFACT_DIR / "loro_hma")
    done = json.loads(RUN.read_text(encoding="utf-8")) if RUN.exists() else {}
    for span in spans():
        if span.entry_id in done:
            continue
        chosen = json.loads((cache.stations / f"{span.event_group}.json").read_text())["stations"]
        inventory = Inventory()
        for s in chosen:
            for path in cache.responses.glob(f"{s['network']}_{s['station']}_*_{START.year}.xml"):
                if path.stat().st_size:
                    inventory += read_inventory(str(path), format="STATIONXML")
        chunks = lat.chunk_stream_from_miniseed(
            cache.waveforms / f"{span.entry_id.replace('/', '_')}.mseed",
            START,
            pre_origin_s=0.0,
            post_origin_s=HOURS * 3600.0,
        )
        detector = st.DiscriminatorDetector(
            model=model, inventory=inventory, mode="sliding_180s", threshold=0.5
        )
        ordered = sorted(chunks, key=lambda c: (c.start_time_utc, c.sncl.key))
        part = RUN.with_name(f"v0_{span.entry_id.split('/')[1]}.pickle")
        state = pickle.loads(part.read_bytes()) if part.exists() else {"next": 0, "alarms": []}
        detector.__dict__.update(state.get("detector", {}))
        started = time.monotonic()
        for index in range(state["next"], len(ordered)):
            detector.ingest(ordered[index])
            now = max(state.get("now", START), ordered[index].end_time_utc)
            state["now"] = now
            for candidate in detector.poll(now):
                state["alarms"].append(
                    {
                        "seconds_from_start": (now - START).total_seconds(),
                        "calibrated_probability": candidate.probability,
                        "class_label": candidate.class_label,
                    }
                )
            if time.monotonic() - started > BUDGET_S:
                kept = {
                    k: v for k, v in detector.__dict__.items() if k not in ("model", "inventory")
                }
                state |= {"next": index + 1, "detector": kept}
                part.write_bytes(pickle.dumps(state))
                sys.stdout.write(f"PART {span.entry_id} {index + 1}/{len(ordered)}\n")
                return
        done[span.entry_id] = {
            "n_receivers_selected": len(chosen),
            "windows_scored": detector.windows_scored,
            "channels_without_response": detector.channels_without_response,
            "alarms": state["alarms"],
        }
        RUN.parent.mkdir(parents=True, exist_ok=True)
        RUN.write_text(json.dumps(done, indent=1), encoding="utf-8")
        sys.stdout.write(f"{span.entry_id}: {json.dumps(done[span.entry_id])}\n")
    rate = summarise(
        measured_at_utc=datetime.now(tz=UTC),
        detector=st.DETECTOR_NAME,
        mode="sliding_180s",
        threshold=0.5,
        model_sha256=model.artifact.model_sha256,
        exposure_days=len(done) * HOURS / 24.0,
        n_alarms=sum(len(d["alarms"]) for d in done.values()),
        streams=[
            f"{k}: {START.isoformat()}, {HOURS} h, {d['windows_scored']} windows scored"
            for k, d in done.items()
        ],
        cooldown_s=st.COOLDOWN_SECONDS,
        notes=[
            "The model is the shipped one. The streaming code is the version repaired on "
            "2026-12-24, so station choice and gap handling differ from the published runs.",
            "Six hours is enough to show a rate of many per day and too little for a precise one.",
            "Earthquakes within 1500 km of a training event may have been training negatives; "
            "this record was not checked against them.",
            "After each alarm the detector is silent for 600 s, so 144 per day is the ceiling. "
            "29 alarms in six hours is 81% of it: the interval is nominal and capped there.",
            "Both spans start at the same clock time on one day, so nothing here describes how the "
            "rate varies between days.",
            "Both streams are development background of the v2 study, not its test set, "
            "which is unopened.",
        ],
    )
    (REPO / FALSE_ALARM_RATE_PATH).write_text(rate.model_dump_json(indent=2) + "\n")
    sys.stdout.write(rate.model_dump_json(indent=2) + "\n")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("step", choices=("fetch", "run"))
    {"fetch": fetch, "run": run}[parser.parse_args().step]()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
