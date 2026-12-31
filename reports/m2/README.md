# M2 force-history runs

**Do not rely on any force, mass or bearing in this folder or below it**, in the JSON files as well as
the reports. In 0.1.0, 0.2.1 and 0.3.0 the band-pass damages the Green's
functions. How far this shifts the results of recorded events is not known. See known gap 82 in
`RELEASE_STATUS.md`, and `v0.3.0/README.md` for the measurements. 0.4.0 repairs that, and was not accepted
for other reasons.

- `*.json`, `*.md`, `seal.json`: the default, config 0.1.0. `validate-lfh` judges these. Chamoli,
  Langtang and Blatten are refusals.
- `v0.2.1/`: the opt-in broadband config, with its own seal. **It does worse on the published events**:
  Taan Fiord is refused, and neither median mass that computes lies inside the published interval. Its
  Blatten mass is exploratory and must not feed M4 or M5. See ADR-0018.
- `PREREGISTRATION_v03.md`, `v0.3.0/`: config 0.3.0, tested and not accepted.
- `PREREGISTRATION_v04.md`, `v0.4.0/`: config 0.4.0, with whole kernels, tested and not accepted.
- `PREREGISTRATION_v05.md`, `v0.5.0/`: the plan of config 0.5.0, **withdrawn before it was built or any held-out record was fetched**. The folder holds why directions come out reversed, and the review that led to the withdrawal.
- `PREREGISTRATION_v06.md`, `v0.6.0/`: the plan of config 0.6.0, which gives a force and a mass and no direction, and the exploration behind it. Not built. The owner decides first whether to run it.
- `mass/`: why the two mass estimators disagree, and which formula does better on synthetic slides of known mass. It advises not to run the 0.6.0 plan before the mass is replaced (ADR-0034, Proposed).
- `PREREGISTRATION_v07.md`: a **proposed** plan for config 0.7.0, a force and a mass from the largest momentum and the height fallen. Not registered, not built, nothing run. It advises not to run it and to give M2 no mass.
- `superseded/`: the first 0.2.1 runs, before its amplitude cut was changed, kept unchanged.

The warning in each report was added by hand on 2026-12-24. The committed JSON files carry none. A new
run of 0.2.1 or 0.3.0 writes it into `ForceHistory.notes`.
