# M2 force-history runs

**Do not rely on any force, mass or bearing in this folder or below it**, in the JSON files as well as
the reports. In 0.1.0, 0.2.1 and 0.3.0 the band-pass damages the Green's
functions. How far this shifts the results of recorded events is not known. See known gap 82 in
`RELEASE_STATUS.md`, and `v0.3.0/README.md` for the measurements. 0.4.0 repairs that, and was not accepted
for other reasons.

- `*.json`, `*.md`: runs of config 0.2.1, listed in `seal.json`. **Not validated.** The Langtang and
  Blatten runs are among them; Langtang, Taan Fiord and Chamoli are refusals.
- `PREREGISTRATION_v03.md`, `v0.3.0/`: config 0.3.0, tested and not accepted.
- `PREREGISTRATION_v04.md`, `v0.4.0/`: config 0.4.0, with whole kernels, tested and not accepted.
- `superseded/`: the seal of config 0.1.0 and the first multiband runs, kept unchanged. The fault
  applies to them too.

The warning in each report was added by hand on 2026-12-24, in the words `serac lfh invert` now prints.
