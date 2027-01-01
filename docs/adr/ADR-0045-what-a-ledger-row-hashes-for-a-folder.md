# ADR-0045: What a ledger row hashes for a folder

Date: 2027-01-01

## Status

**Proposed. Nothing of it is built.** Written by an AI agent. No person has reviewed it.

## Context

Nothing may be written under `data/` without a ledger row, and a row holds the path, size and
SHA-256 of bytes. Three things serac writes are folders: the feature cube and the watch cube (Zarr
stores, gap 146 and gap 192), and MintPy's working folder. `validate-ingest` reads the newest row
of each path and hashes the file at that path. It cannot hash a folder.

## Proposed decision

1. **A folder is recorded by one index file written beside it**, `<folder>.index.jsonl`, and the row
   is the row of that file. One line for each file of the folder: its path inside the folder with `/`,
   its size and its SHA-256, sorted by path in Unicode code point order. UTF-8, a newline after each
   line. No times, so the same bytes give the same index.
2. The index is an ordinary file: the row's `sha256` is its digest, and `size_bytes` its size. A new
   parameter `params.folder` names the folder. `ManifestEntry` does not change.
3. `validate-ingest` rebuilds the index of each recorded folder that is on disk and compares it. A
   file that was added, removed or changed makes it differ, and the message names the file.
4. A link inside the folder is refused and not followed. A folder that holds anything synthetic is not
   recorded under `data/`: it does not belong there at all.
5. A working folder that a run throws away (MintPy's scratch files) is recorded by what the run
   keeps from it, and the proposal is that only `inputs/`, the configuration and the time series are
   kept. **Which files those are needs somebody who runs MintPy**, and is not decided here.

## Alternatives considered

- **One digest over all files, in the row.** Needs no second file, and says nothing about which file
  changed.
- **One row for each file.** A Zarr store holds hundreds of chunk files, and a rebuild would append
  hundreds of lines to a ledger that is kept in git.
- **The digest of a zip of the folder.** Zip files hold times and an order, so equal folders give
  different bytes.

## Consequences

- The index is written under `data/` and is itself what the row covers, so it needs no row of its own.
- Zarr writes the same array in different chunk bytes with another library version. A folder's index
  then differs although the numbers do not: it records bytes, not numbers, as every other row does.
- Open still: whether a Chamoli cube that holds the synthetic Sentinel-1 pair is refused or written
  elsewhere (gap 146).
