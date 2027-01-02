"""Fetch the measurements that solver 0.7.0 is compared with, and ledger every one of them.

    python scripts/measured_flows_fetch.py            # everything
    python scripts/measured_flows_fetch.py malpasset  # one of: malpasset, laboratory, flume
    python scripts/measured_flows_fetch.py flume 2016_06_21  # one day again, if the host failed

Plan: `reports/runout/MEASURED_FLOWS_PLAN.md`. Needs the network and no account.

What is kept where:

* **Malpasset** (no licence found): `data/raw/measured_flows/malpasset/`, which git ignores. Nothing
  of it is committed. The ledger has the address and the sha256, so whoever fetches it can see
  whether it is the same file.
* **Laboratory dam break** (CC BY 4.0): the dataset and the data paper's text go to `data/raw`,
  because they carry their authors' email addresses. The two tables that are used are copied out as
  text, value for value, into `data/fixtures/measured_flows/vosoughi_2021/`.
* **USGS flume, June 2016** (public domain): each table is 17 to 18 MB at 1,000 Hz. It is hashed as
  it arrives and only the time, the gate angle and the five thicknesses are kept, as means of ten
  samples (100 Hz) from 2 s before the gate opens to 40 s after. The ledger row has the sha256 of
  the kept file, and the sha256 and size of what the server sent in `params`.

Written by an AI agent; no person has reviewed it.
"""

from __future__ import annotations

import csv
import hashlib
import io
import re
import sys
import urllib.request
import zipfile
from datetime import UTC, datetime
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
if str(REPO / "src") not in sys.path:
    sys.path.insert(0, str(REPO / "src"))

from serac.adapters.storage.manifest_ledger import JsonlManifestLedger, sha256_of_file  # noqa: E402
from serac.domain.manifest import (  # noqa: E402
    DataSource,
    ManifestEntry,
    ManifestStatus,
    Provenance,
)

ADAPTER = "scripts/measured_flows_fetch.py"
VERSION = "0.1.0"
AGENT = "serac-measured-flows/0.1"
RAW = "data/raw/measured_flows"
FIXTURES = "data/fixtures/measured_flows"

TELEMAC = "https://gitlab.pam-retd.fr/otm/telemac-mascaret/-/raw/main/examples/telemac2d/malpasset/"
MALPASSET_LICENCE = (
    "None stated for these files. They lie in the examples of TELEMAC-MASCARET, whose programs "
    "are under the GPL; the heights were digitised by EDF from an IGN map of 1931. Not committed."
)
MALPASSET = {
    "geo_malpasset-small.slf": "The mesh of 13,541 points with their heights (Selafin, binary)",
    "doc/malpasset.tex": "TELEMAC's validation text: places, measured times and depths",
}

SCIENCEBASE = "https://www.sciencebase.gov/catalog/file/get/58a77bdee4b025c464286deb?f=__disk__"
FLUME_DOI = "https://doi.org/10.5066/F7N58JKH"
FLUME_LICENCE = (
    "Public domain (U.S. Geological Survey). The metadata says: data are unclassified and no "
    "legal restrictions pertain to their use."
)
FLUME = {
    "2016_06_14": "d2%2F35%2Fdb%2Fd235db9e1ce2d531d948c2b2e3b1d3fa274fe48a",
    "2016_06_15": "67%2Fab%2F46%2F67ab46854e3dd4898e7bc8cd002f8ce7002cb6de",
    "2016_06_16": "94%2Fd0%2F89%2F94d089f8fcc1b1131c779d41b88a9367a64ae452",
    "2016_06_21": "98%2Fff%2Fbe%2F98ffbeccbaa05c8f5bd9ee72ad91018d3fdb6c2a",
    "2016_06_22": "d4%2Fb6%2Fc1%2Fd4b6c1f9e8dce2c1af63264299b6e883789ac02b",
    "2016_06_23": "37%2F20%2F2b%2F37202bd7d232ac946effc22c25d4cc6b6a0558e3",
}
FLUME_MAPS = {
    "2016_06_14": "4d%2Fe3%2Fe0%2F4de3e0e477630a26b221e384bc37428d9eb9f6cc",
    "2016_06_15": "72%2Fe4%2F0b%2F72e40bc35240ef0a223c67fb29e4b5421749fc3c",
    "2016_06_16": "8c%2F88%2F17%2F8c88179f2892657b1310045690642e0bfb017b9e",
    "2016_06_21": "99%2Fdf%2F71%2F99df7133e7d6d716aa1acaee8a82b459cddbdd76",
    "2016_06_22": "36%2F19%2F3b%2F36193bff9231d920f9645fa00f86219ed4756eab",
    "2016_06_23": "71%2F72%2Faf%2F7172afce524e10a9b81a0463d5cf5ce48bb9f421",
}
"""Maps of the deposits on the pad, as PDF. Kept in `data/raw` only."""
FLUME_METADATA = "5f%2F30%2Fc5%2F5f30c5eefea767e5829a87a19fae650e4ef5ed2d"
KEPT_FROM_S, KEPT_TO_S, BLOCK = -2.0, 40.0, 10

LAB_LICENCE = "CC-BY-4.0"
LAB = {
    "Dataset.docx": (
        "https://data.mendeley.com/public-files/datasets/nc573y67tp/files/"
        "10b97bf4-27f1-4ad3-ae32-0296c36b4f80/file_downloaded",
        "https://doi.org/10.17632/nc573y67tp.3",
        "Vosoughi, Nikoo, Rakhshandehroo and Gandomi: water levels at 20 places and 15 times, "
        "12 dam breaks (Mendeley Data, version 3)",
    ),
    "data_paper_PMC8134713.xml": (
        "https://www.ebi.ac.uk/europepmc/webservices/rest/PMC8134713/fullTextXML",
        "https://doi.org/10.1016/j.dib.2021.107082",
        "The data paper (Data in Brief 2021), full text with its tables of front speeds",
    ),
}


def _open(url: str) -> io.BufferedIOBase:
    request = urllib.request.Request(url, headers={"User-Agent": AGENT})
    return urllib.request.urlopen(request, timeout=300)  # type: ignore[no-any-return]


def _ledger(entry: ManifestEntry) -> None:
    JsonlManifestLedger(REPO / "data" / "manifest.jsonl").append(entry)
    sys.stdout.write(f"ledgered {entry.path} {entry.sha256} {entry.size_bytes} B\n")


def _whole(url: str, path: str) -> tuple[str, int, datetime]:
    """Fetch `url` to `path`. Returns the sha256 and size of what the server sent, and when."""
    target = REPO / path
    target.parent.mkdir(parents=True, exist_ok=True)
    with _open(url) as response:
        sent = response.read()
    when = datetime.now(tz=UTC)
    target.write_bytes(sent)
    return hashlib.sha256(sent).hexdigest(), len(sent), when


def fetch_malpasset() -> None:
    for name, what in MALPASSET.items():
        path = f"{RAW}/malpasset/{name.rsplit('/', 1)[-1]}"
        digest, size, when = _whole(TELEMAC + name, path)
        _ledger(
            ManifestEntry(
                source=DataSource.source_document,
                product_id=f"measured_flows/malpasset/{name.rsplit('/', 1)[-1]}",
                product_level=what,
                path=path,
                url=TELEMAC + name,
                params={"stored": "as received", "branch": "main, which moves"},
                sha256=digest,
                size_bytes=size,
                retrieved_at=when,
                licence=MALPASSET_LICENCE,
                provenance=Provenance.real,
                status=ManifestStatus.fetched,
                adapter=ADAPTER,
                adapter_version=VERSION,
            )
        )


def _cells(row: str, cell: str, text: str, table: str) -> list[list[str]]:
    return [
        ["".join(re.findall(text, c)).strip() for c in re.findall(cell, r, flags=re.S)]
        for r in re.findall(row, table, flags=re.S)
    ]


def laboratory_tables(docx: Path, paper: Path) -> dict[str, list[list[str]]]:
    """Table 1 of the dataset (levels, clear water, dry bed) and table 2 of the data paper (front
    speeds on a dry bed), as rows of text."""
    document = zipfile.ZipFile(docx).read("word/document.xml").decode("utf-8")
    first = re.findall(r"<w:tbl>.*?</w:tbl>", document, flags=re.S)[0]
    rows = _cells(r"<w:tr[ >].*?</w:tr>", r"<w:tc>.*?</w:tc>", r"<w:t[^>]*>([^<]*)</w:t>", first)
    times = next(r for r in rows if r[0].startswith("Time"))
    levels = [["place_cm \\ time_s", *times[1:]]] + [r for r in rows if r[0].isdigit()]
    text = paper.read_text(encoding="utf-8")
    wraps = re.findall(r"<table-wrap.*?</table-wrap>", text, flags=re.S)
    second = next(w for w in wraps if "<label>Table 2</label>" in w)
    rows = _cells(r"<tr.*?</tr>", r"<t[hd][^>]*>.*?</t[hd]>", r">([^<]*)<", second)
    speeds = [["reservoir_sediment_m \\ stretch_m", *rows[0][1:]]] + [
        r for r in rows if r[0] == "0"
    ]
    return {"levels_clear_water_dry_bed.csv": levels, "front_speed_dry_bed.csv": speeds}


def fetch_laboratory() -> None:
    """The published files go to `data/raw`, which git ignores: they carry their authors' email
    addresses. The two tables that are used are written out as text and committed."""
    kept: dict[str, Path] = {}
    rows: dict[str, ManifestEntry] = {}
    for name, (url, doi, what) in LAB.items():
        path = f"{RAW}/vosoughi_2021/{name}"
        digest, size, when = _whole(url, path)
        kept[name] = REPO / path
        rows[name] = ManifestEntry(
            source=DataSource.source_document,
            product_id=f"measured_flows/vosoughi_2021/{name}",
            product_level=what,
            path=path,
            url=url,
            params={"stored": "as received", "doi": doi},
            sha256=digest,
            size_bytes=size,
            retrieved_at=when,
            licence=LAB_LICENCE,
            licence_source_url=doi,
            provenance=Provenance.real,
            status=ManifestStatus.fetched,
            adapter=ADAPTER,
            adapter_version=VERSION,
        )
        _ledger(rows[name])
    tables = laboratory_tables(kept["Dataset.docx"], kept["data_paper_PMC8134713.xml"])
    origin = {
        "levels_clear_water_dry_bed.csv": ("Dataset.docx", "table 1, free surface level in cm"),
        "front_speed_dry_bed.csv": (
            "data_paper_PMC8134713.xml",
            "table 2, row of clear water, m/s",
        ),
    }
    for name, table in tables.items():
        source, what = origin[name]
        parent = rows[source]
        path = f"{FIXTURES}/vosoughi_2021/{name}"
        target = REPO / path
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("w", encoding="utf-8", newline="") as out:
            out.write(
                f"# Vosoughi, Nikoo, Rakhshandehroo and Gandomi (2021), {what}. CC BY 4.0.\n"
                f"# {parent.params['doi']} ; copied out of {source} without change of any value.\n"
            )
            csv.writer(out, lineterminator="\n").writerows(table)
        _ledger(
            ManifestEntry(
                source=DataSource.source_document,
                product_id=f"measured_flows/vosoughi_2021/{name}",
                product_level=f"Vosoughi et al. (2021), {what}",
                path=path,
                url=parent.url,
                params={
                    "stored": "one table copied out as text, values unchanged",
                    "fetched_sha256": parent.sha256,
                    "fetched_bytes": parent.size_bytes,
                    "doi": parent.params["doi"],
                },
                sha256=sha256_of_file(target),
                size_bytes=target.stat().st_size,
                retrieved_at=parent.retrieved_at,
                licence=LAB_LICENCE,
                licence_source_url=str(parent.params["doi"]),
                provenance=Provenance.real,
                status=ManifestStatus.fetched,
                adapter=ADAPTER,
                adapter_version=VERSION,
            )
        )


def reduce_flume_table(lines: io.TextIOBase, out: io.TextIOBase) -> int:
    """Keep the time, the gate angle and the thicknesses of one table, as means of `BLOCK` rows.

    A column with no value in a block stays empty there: on 14 June the sensor at 2.5 m gave
    nothing. Returns the number of rows written."""
    reader = csv.reader(lines)
    header = [name.strip() for name in next(reader)]
    wanted = [
        i
        for i, name in enumerate(header)
        if name == "Time(s)" or name.startswith(("GateAngle", "Thickness_"))
    ]
    if header[wanted[0]] != "Time(s)" or not header[wanted[1]].startswith("GateAngle"):
        raise ValueError(f"unexpected columns: {[header[i] for i in wanted]}")
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(["Time(s)", "GateAngle(deg)", *(header[i] for i in wanted[2:])])
    block: list[list[float | None]] = []
    written = 0
    for row in reader:
        if len(row) <= wanted[-1] or not row[0].strip():
            continue
        when = float(row[0])
        if not KEPT_FROM_S <= when <= KEPT_TO_S:
            continue
        block.append([float(row[i]) if row[i].strip() else None for i in wanted])
        if len(block) == BLOCK:
            means: list[str] = []
            for k, column in enumerate(zip(*block, strict=True)):
                have = [v for v in column if v is not None]
                digits = 2 if k == 1 else 4
                means.append(f"{sum(have) / len(have):.{digits}f}" if len(have) == BLOCK else "")
            writer.writerow(means)
            written += 1
            block = []
    return written


class _Hashing(io.RawIOBase):
    """Passes bytes through and hashes them."""

    def __init__(self, inner: io.BufferedIOBase) -> None:
        self.inner, self.digest, self.size = inner, hashlib.sha256(), 0

    def readable(self) -> bool:
        return True

    def readinto(self, buffer: bytearray) -> int:  # type: ignore[override]
        data = self.inner.read(len(buffer))
        self.digest.update(data)
        self.size += len(data)
        buffer[: len(data)] = data
        return len(data)


def fetch_flume(only: tuple[str, ...] = ()) -> None:
    """`only`: days to fetch again after the host failed, without the metadata."""
    folder = f"{FIXTURES}/usgs_flume_2016"
    (REPO / folder).mkdir(parents=True, exist_ok=True)
    if not only:
        path = f"{RAW}/usgs_flume_2016/metadata.xml"  # not committed: it has a person's address
        digest, size, when = _whole(SCIENCEBASE + FLUME_METADATA, path)
        _ledger(
            ManifestEntry(
                source=DataSource.source_document,
                product_id="measured_flows/usgs_flume_2016/metadata.xml",
                product_level="Metadata of the data release: columns, stations, units",
                path=path,
                url=SCIENCEBASE + FLUME_METADATA,
                params={"stored": "as received", "doi": FLUME_DOI},
                sha256=digest,
                size_bytes=size,
                retrieved_at=when,
                licence=FLUME_LICENCE,
                licence_source_url=FLUME_DOI,
                provenance=Provenance.real,
                status=ManifestStatus.fetched,
                adapter=ADAPTER,
                adapter_version=VERSION,
            )
        )
    for day, disk in FLUME.items():
        if only and day not in only:
            continue
        path = f"{folder}/{day}_thickness_100hz.csv"
        with _open(SCIENCEBASE + disk) as response:
            hashing = _Hashing(response)
            text = io.TextIOWrapper(io.BufferedReader(hashing), encoding="latin-1")
            with (REPO / path).open("w", encoding="utf-8", newline="") as out:
                rows = reduce_flume_table(text, out)
        when = datetime.now(tz=UTC)
        kept = REPO / path
        _ledger(
            ManifestEntry(
                source=DataSource.source_document,
                product_id=f"measured_flows/usgs_flume_2016/{day}",
                product_level=(
                    "Iverson and Logan (2017), sensor data of one debris flow: time, gate angle "
                    "and five thicknesses, reduced"
                ),
                path=path,
                url=SCIENCEBASE + disk,
                params={
                    "stored": (
                        f"columns Time, GateAngle and Thickness_*; means of {BLOCK} samples; "
                        f"{KEPT_FROM_S} to {KEPT_TO_S} s; {rows} rows"
                    ),
                    "fetched_sha256": hashing.digest.hexdigest(),
                    "fetched_bytes": hashing.size,
                    "doi": FLUME_DOI,
                },
                sha256=sha256_of_file(kept),
                size_bytes=kept.stat().st_size,
                retrieved_at=when,
                licence=FLUME_LICENCE,
                licence_source_url=FLUME_DOI,
                provenance=Provenance.real,
                status=ManifestStatus.fetched,
                adapter=ADAPTER,
                adapter_version=VERSION,
            )
        )


def fetch_flume_maps() -> None:
    for day, disk in FLUME_MAPS.items():
        path = f"{RAW}/usgs_flume_2016/{day}_FC_archive.pdf"
        digest, size, when = _whole(SCIENCEBASE + disk, path)
        _ledger(
            ManifestEntry(
                source=DataSource.source_document,
                product_id=f"measured_flows/usgs_flume_2016/{day}_FC_archive.pdf",
                product_level="Map of the deposit on the pad after one debris flow",
                path=path,
                url=SCIENCEBASE + disk,
                params={"stored": "as received", "doi": FLUME_DOI},
                sha256=digest,
                size_bytes=size,
                retrieved_at=when,
                licence=FLUME_LICENCE,
                licence_source_url=FLUME_DOI,
                provenance=Provenance.real,
                status=ManifestStatus.fetched,
                adapter=ADAPTER,
                adapter_version=VERSION,
            )
        )


CASES = {
    "malpasset": fetch_malpasset,
    "laboratory": fetch_laboratory,
    "flume": fetch_flume,
    "maps": fetch_flume_maps,
}


def main(argv: list[str]) -> int:
    days = tuple(a for a in argv if a in FLUME)
    for name in [a for a in argv if a not in FLUME] or list(CASES):
        if name == "flume":
            fetch_flume(days)
        else:
            CASES[name]()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
