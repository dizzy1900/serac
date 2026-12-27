"""Fetch again files that `data/manifest.jsonl` records and git does not hold.

Every raw file serac has used has a ledger row with its URL, size and sha256. On a new machine this
downloads the rows under one or more path prefixes to the paths the ledger names, and keeps a file
only if its sha256 is the recorded one. No ledger row is written: the row is already there.

    uv run python scripts/fetch_ledgered.py data/raw/dem_aw3d30              # says what it would do
    uv run python scripts/fetch_ledgered.py data/raw/dem_aw3d30 --yes        # does it

It cannot fetch a file that serac made itself. A GLO-30 crop has no URL of its own: use
`serac ingest dem`. Read the licence of each row before using or sharing a file.
"""

# ruff: noqa: T201  (a script; progress goes to stdout)
from __future__ import annotations

import argparse
import hashlib
import sys
from collections.abc import Callable, Iterable, Iterator
from pathlib import Path

import httpx

from serac.adapters.storage.manifest_ledger import JsonlManifestLedger, sha256_of_file
from serac.domain.manifest import ManifestEntry, ManifestStatus

ASK_ABOVE_BYTES = 5_000_000_000
"""CLAUDE.md: ask the owner before any download above 5 GB."""

Download = Callable[[str], Iterator[bytes]]


def over_http(url: str) -> Iterator[bytes]:
    with httpx.stream("GET", url, follow_redirects=True, timeout=180) as response:
        response.raise_for_status()
        yield from response.iter_bytes(1 << 20)


def wanted(entries: Iterable[ManifestEntry], prefixes: list[str]) -> list[ManifestEntry]:
    """The latest fetched row of each path under a prefix. A prefix ends at a folder or a file."""
    latest: dict[str, ManifestEntry] = {}
    for entry in entries:
        path = entry.path or ""
        if entry.status != ManifestStatus.fetched:
            continue
        if any(path == p or path.startswith(p.rstrip("/") + "/") for p in prefixes):
            latest[path] = entry
    return [latest[path] for path in sorted(latest)]


def why_not(entry: ManifestEntry) -> str | None:
    """Why the recorded URL cannot give this file, or None."""
    if entry.url is None:
        return "no URL is recorded: serac made this file"
    if (entry.params or {}).get("mode") == "window":
        return "a crop, made by `serac ingest dem`"
    if not str(entry.url).startswith("https://"):
        return f"not an https URL: {entry.url}"
    return None


def fetch(repo: Path, entry: ManifestEntry, download: Download = over_http) -> str:
    """Put one file where the ledger says, or raise. An existing file is never overwritten."""
    assert entry.path is not None
    root = (repo / "data").resolve()
    path = (repo / entry.path).resolve()
    if not path.is_relative_to(root):
        raise ValueError(f"{entry.path} is outside data/")
    if path.exists():
        if sha256_of_file(path) != entry.sha256:
            raise ValueError(f"{entry.path} exists with another sha256; move it away first")
        return "already here"
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(path.name + ".part")
    digest = hashlib.sha256()
    try:
        with part.open("wb") as handle:
            for chunk in download(str(entry.url)):
                digest.update(chunk)
                handle.write(chunk)
        if digest.hexdigest() != entry.sha256:
            raise ValueError(f"{entry.path}: the source now gives {digest.hexdigest()}")
        part.replace(path)
    finally:
        part.unlink(missing_ok=True)
    return "fetched"


def main(argv: list[str] | None = None, download: Download = over_http) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("prefix", nargs="+", help="a folder or file under data/, as in the ledger")
    parser.add_argument("--repo", type=Path, default=Path("."))
    parser.add_argument("--yes", action="store_true", help="download; without it nothing is")
    args = parser.parse_args(argv)
    rows = wanted(JsonlManifestLedger(args.repo / "data/manifest.jsonl").entries(), args.prefix)
    if not rows:
        print("no fetched row under", ", ".join(args.prefix))
        return 1
    failed = 0
    can = []
    for row in rows:
        if (reason := why_not(row)) is not None:
            print(f"cannot fetch {row.path}: {reason}")
            failed += 1
        elif not (args.repo / str(row.path)).exists():
            can.append(row)
    total = sum(row.size_bytes or 0 for row in can)
    print(f"{len(rows)} rows, {len(can)} files missing here, {total / 1e6:.0f} MB")
    for licence in sorted({str(row.licence) for row in rows}):
        print("licence:", licence)
    if total > ASK_ABOVE_BYTES:
        print("that is above 5 GB: ask the owner, then fetch it in smaller parts")
        return 1
    if not args.yes:
        print("nothing was downloaded; add --yes")
        return 1 if failed else 0
    for row in rows:
        if why_not(row) is None:
            try:
                print(fetch(args.repo, row, download), row.path)
            except (ValueError, httpx.HTTPError) as problem:
                print("FAILED", problem)
                failed += 1
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
