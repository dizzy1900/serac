"""Fetch the one new noise record `reports/m2/PREREGISTRATION_v04.md` needs, section 4.3.

A week of public 1 sps data on twelve stations 6 to 12 degrees around a point in the western
United States where nothing happened: the second far-range geometry, and a network no version of
M2 has seen. About 20 MB, into git-ignored `data/interim/`, with a ledger row per file.

    python scripts/fetch_lfh_noise_v04.py
"""

# ruff: noqa: T201  (a script; progress goes to stdout)
from __future__ import annotations

import gzip
import warnings
from pathlib import Path

from fetch_lfh_records import HOSTS, LH_ONLY, NULLS, WEEK_SPAN, Fetcher
from obspy import UTCDateTime

from serac.models.lfh.acceptance_v04 import VIRTUAL, VIRTUAL_ORIGIN_UTC, VIRTUAL_STATIONS

warnings.simplefilter("ignore")
BUDGET_MB = 60.0


def main() -> None:
    assert VIRTUAL not in LH_ONLY
    fetcher = Fetcher(Path(".").resolve(), BUDGET_MB)
    origin = UTCDateTime(VIRTUAL_ORIGIN_UTC.timestamp())
    start, end = origin + WEEK_SPAN[0], origin + WEEK_SPAN[1]
    folder = fetcher.repo / NULLS / "week" / VIRTUAL
    folder.mkdir(parents=True, exist_ok=True)
    span = f"{start.strftime('%Y-%m-%dT%H:%M:%S')} {end.strftime('%Y-%m-%dT%H:%M:%S')}"
    lines = [f"{s.replace('.', ' ')} * LH? {span}" for s in VIRTUAL_STATIONS]

    waveforms = folder / "a.mseed"
    if not waveforms.exists():
        waveforms.write_bytes(fetcher.request("EARTHSCOPE", lines))
    metadata = folder / "stations.xml.gz"
    if not metadata.exists():
        answer = fetcher.client.post(
            f"{HOSTS['EARTHSCOPE']}/fdsnws/station/1/query",
            content="\n".join(["level=response", "format=xml", *lines]).encode(),
        )
        answer.raise_for_status()
        metadata.write_bytes(gzip.compress(answer.content, mtime=0))
    for path, level, service in (
        (waveforms, "miniseed", "dataselect"),
        (metadata, "stationxml", "station"),
    ):
        fetcher.record(
            path,
            product_id=f"lfh_nulls/week/{VIRTUAL}/{path.name}",
            level=level,
            url=f"{HOSTS['EARTHSCOPE']}/fdsnws/{service}/1/query",
            start=start,
            end=end,
            params={"method": "POST bulk request", "stations": list(VIRTUAL_STATIONS)},
            notes="Noise around a point where no landslide is claimed.",
        )
        print(f"{path}: {path.stat().st_size / 1e6:.1f} MB", flush=True)


if __name__ == "__main__":
    main()
