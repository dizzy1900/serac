# Handover, 26 December 2026

serac is paused. This page is for whoever picks it up next: its owner after a break, or another AI agent.
Everything needed to continue is in this repository and its pull requests. **Start with "What to do next".**

**AI agents (Claude) wrote this code, these documents and the reviews of both. No person has reviewed
any of it.** Treat every "reviewed" in this repository as "another AI agent looked at it".

## Where the project stands

serac models rock and ice avalanches that turn into floods, such as the Langtang disaster of 26 August
2026. **No model in it works well enough to use, and none is validated against events.**

| Part | Stands at | Main reason |
|---|---|---|
| L0, slope inventory | a design (ADR-0023) | nothing is built. Its test will probably end "not settled" |
| M3, slope watch (L1) | no current result | the old results came from faulty code and are withdrawn; the repaired code has not been run |
| M1, detector (L2) | not usable | 29 false alarms in 6 hours of background; calls Langtang an earthquake (gaps 15, 20) |
| M2, force and mass (L2) | not usable | a filter damages its Green's functions; refuses every recent event by default (gaps 24, 82) |
| M4, runout (L3) | not usable | a solver fault slows flow in narrow channels; the frozen runs stop short (gaps 40, 74) |
| M5, loss and alerts (L3) | works on paper | nothing usable reaches it; 0 of 14 assets costed, no alert produced (gaps 50, 52) |

What can be relied on more: 14 sourced event records, the provenance ledger, the refusal rules, the
alert format checks, and gates that go red when a target is missed. `RELEASE_STATUS.md` is the full
ledger.

## What was merged on 24 December

| Pull request | What it gives |
|---|---|
| [9](https://github.com/dizzy1900/serac/pull/9) | Langtang evidence: 13 attributed volume estimates (the value stays `null`) and sourced arrival times at four river points. A study of why the runout stops short: `reports/runout_range/REPORT.md` |
| [10](https://github.com/dizzy1900/serac/pull/10) | A warning with no lead time now avoids exactly zero loss. Dam-breach peaks use a published relation, with its wide range |
| [11](https://github.com/dizzy1900/serac/pull/11) | Rules for what an alert says and when it ends (ADR-0020), commands to update or cancel one, and several holes closed in the gates |
| [12](https://github.com/dizzy1900/serac/pull/12) | The slope watch repaired, its first results withdrawn, corrected rules registered |
| [16](https://github.com/dizzy1900/serac/pull/16) | A benchmark for the runout model on six past sites, with rules fixed first. **No model has been run on it** |
| [17](https://github.com/dizzy1900/serac/pull/17) | Deposit outlines for three of those sites, traced by two AI agents, and the last scoring fixes |
| [21](https://github.com/dizzy1900/serac/pull/21) | The L0 design and its test plan |

## What was merged on 26 December

| Pull request | What it gives |
|---|---|
| [18](https://github.com/dizzy1900/serac/pull/18) | v0's published detections withdrawn. Its replacement, v2, failed its own rule in development: no setting within the false-alarm limits found more than 2 of 6 landslide groups, and 3 were needed. **serac still has no working detector.** The owner accepted seven failing detector criteria by name, so CI allows them; they are still not met. A better detector needs a new registration |
| [19](https://github.com/dizzy1900/serac/pull/19) | Two opt-in versions of the force inversion that read broadband stations. 0.2.1 does worse than the default on published events; 0.3.0 broke 2 of its 6 rules and was not accepted. **The default, 0.1.0, is unchanged**, and the kernel fault is in all three |
| [29](https://github.com/dizzy1900/serac/pull/29) | Failures that were ignored in silence are now logged: a live channel that cannot be processed, station metadata, unreadable rasters |

## What is still open

An independent AI agent reviewed 14, 15, 19, 20, 27 and 28 on 26 December. What it found in 14, 15, 19 and 28 is fixed, and it found
nothing wrong in the own changes of 20 and 27. No person has reviewed any of them.

| Pull request | State | What would close it |
|---|---|---|
| [13](https://github.com/dizzy1900/serac/pull/13) runout solver | solver 0.6.0, which the owner accepted on 26 December with its known losses. Over level floors broken by drops, flow arrives 6 to 19 % early at 30 m cells and 9 to 43 % at 60 m. It misses 41 test cases, each an expected failure (gap 84) | the owner accepts three red checks by name (first row of the decisions below), or a new ensemble |
| [28](https://github.com/dizzy1900/serac/pull/28) compiled solver, on 13 | done. Equal values, 3 to 5 times faster (ADR-0028). Adds Numba, which the owner approved | merge after 13 |
| [14](https://github.com/dizzy1900/serac/pull/14) river bed, on 13 | none of its four beds passes every rule. At 60 m a channel carries about 1.5 times the cross-section it has at 30 m; the limit is 1.25. The beds are off by default | merge after 13, as unfinished work; then judge the beds at 30 m. The licence of AW3D30 is an owner's question |
| [15](https://github.com/dizzy1900/serac/pull/15) forecast v2, on 13 | retires the old surrogate. No ensemble member has been run, and its launcher refuses to start. The plan has ten amendments, all made before any run | five red checks (below); 13 and 14 merged; a timing test; the effect on arrival of each of the 41 solver misses; the owner's choices; then the ensemble |
| [20](https://github.com/dizzy1900/serac/pull/20) wave paths | the registered verdict is "unresolved", and no correction was adopted. Nothing more to run | step 1 below, then merge |
| [27](https://github.com/dizzy1900/serac/pull/27) force inversion 0.4.0, on 20 | repairs the damaged kernels, but breaks 5 of its 13 rules and is not accepted. It would stay opt-in | step 1 below, then merge after 20, as a record |
| [8](https://github.com/dizzy1900/serac/pull/8) rented compute | do not merge as it stands: its script reports success after a failed build, and half of the plan is for another project | the owner closes it, or has it cut down to serac |

Nothing in this table is part of `main`.

## What to do next, in order

1. **Finish 20 and 27. This needs no decision.** Merge `main` into 20, then 20 into 27. 19 changed under them: config 0.1.0 is the
   default again, and 0.2.1 is opt-in with its records in `reports/m2/v0.2.1/`. On 20, point the scripts `explore_lfh_paths.py` and
   `record_lfh_path_fixture.py` at `reports/m2/v0.2.1/multiband/`. On 27, expect conflicts in `models/lfh/config.py` and
   `validation/lfh.py`. Afterwards `validate-lfh` should show only `main`'s two unmet criteria on both. Correct what their
   documents say about the default.
2. **Get 13 merged, then 28 and 14.** The owner has to decide on three red checks. Merge `main` into 13 first, then 13 into 14, 15
   and 28: all four were cut before 19 and 29 were merged, and all touch the same documents. Then time several ensemble members on a quiet
   machine with the compiled solver, to settle the grid. One member of four simulated hours took 984 s at 30 m and 103 s
   at 60 m on a busy laptop. For the 640 runs in the plan that is roughly 175 and 18 core-hours, and the plan stops at 40.
3. **Run the new ensemble (15), then the benchmark.** The ensemble gives the first forecast worth
   testing. The benchmark then says whether it beats simple laws at places it was not fitted to. It also
   needs the items listed in `RELEASE_STATUS.md` under M4.
4. **Plan the next M2 version.** 0.4.0 (27) repaired the kernels, and synthetic forces come back at the right size. But some
   bearings are reversed, and Taan Fiord's is 120° off for a reason not known. The next plan needs a check that refuses an
   undecided direction, an explanation of Taan Fiord, and more margin against earthquakes. The README of config 0.4.0's reports on 27 has the list.
5. **Run the corrected slope watch.** Langtang is the cheaper one (19 satellite jobs). Chamoli needs 267
   jobs and 11 to 13 GB, and its labelled slope cannot be scored from any allowed track (gap 32).
6. **Decide on a third detector plan.** The 180 s target needs a detector that decides sooner. v2 needs 14
   to 18 minutes.
7. **Build part 1 of L0.** It is small (under 400 MB, no cost), but nothing else waits for it.

Before anybody relies on any of it, **a person who knows the field should review it**, starting with the
benchmark rules and the solver.

## Decisions only the owner can make

| Decision | Recommendation |
|---|---|
| May CI allow 13's three red checks: `frozen_solver_version_matches`, `ensemble_solver_version_matches`, `surrogate_solver_version_matches`? | Yes. They say only that the stored runs are from an older solver, which is true and stays reported. Without this, 13, 14 and 28 wait for a new ensemble, and that needs them |
| The grid of the new ensemble: 30 or 60 m (15)? | Decide after the timing test. 30 m is more accurate and does not fit the plan's 40 core-hours |
| A check case that no stored run explains now counts as a miss (15, amendment 10) | Keep it. It is the strict reading |
| Close the plan for rented compute (8)? | Yes, or cut it down to serac |
| Who reviews this work | Find one runout specialist and one seismologist before spending on compute |
| Compute for the new ensemble | Approve it only after 13, 14 and a timing test. The cost is not measured |
| Does a forecast carry the chance that the flow arrives at all (15)? | Yes. An arrival time alone hides the runs that never arrive |
| Do the two old surrogate gates, overlap and arrival error, stay as conditions for promotion (15)? | Keep them until measured replacements exist |
| The range of release volumes (15) | Cover the published estimates, about 10 to 490 million m³, and say it is a choice |
| The limits on leftover false lakes (15): 0.5 million m³, 10 m | Confirm them before the launch. They were chosen without data |
| Order satellite data for Chamoli, above the 5 GB limit | Not yet. Run Langtang first |
| The slope watch's own settings: coherence 0.30, 5 pixels, 15 dates | Keep them for this run. Changing them after a result would spoil it |
| A third detector plan (18) | Only with a design that decides sooner. Keep the unopened test set closed until then |
| Records of M2's ten validation events, downloaded to see which stations had data (19) | Delete them, and say so in the plan. A later run should fetch them again with ledger rows |
| Does AW3D30 elevation data fall under JAXA's general terms (14)? | Ask JAXA, or open the dataset's own page: it was unavailable on 24 December. The credit is already given |
| May the solver gain a compiler dependency such as numba (13)? | **Decided on 26 December: yes**, Numba (28, ADR-0028) |
| Item 2 of "never claim" in `CLAUDE.md` says the stub fires on noise in both fixtures | Correct it. On Langtang it first fires 45 s after the origin (gap 57) |

## How to resume

```bash
git clone https://github.com/dizzy1900/serac && cd serac
brew install libomp                 # macOS only
uv sync --all-extras
make lint typecheck test            # offline; green on main
uv run serac validate all           # exit code 3 is expected: eleven criteria are not met
gh pr list                          # the open work
```

- **Merge with a merge commit only. Never squash or rebase.** Several plans were committed before their
  results. The git history proves the order, `validate-watch` checks it, and squashing destroys it.
- **CI allows eleven unmet criteria, so a green `main` does not mean the models work: two suites are red.**
  Four are of the brief: `forced_groups_detected[loro_hma]`, `forced_groups_detected[time_forward]`,
  `lfh.reproductions_within_stated_uncertainty` and `lfh.duration_within_stated_uncertainty`. The owner
  accepted seven more, all for the detector, on 26 December; `RELEASE_STATUS.md` lists them. CI fails on
  any other. Nobody but the owner should add to that list.
- **CI is red by design on some open branches:**
  - 13, 14 and 28: `frozen_solver_version_matches`, `ensemble_solver_version_matches` and
    `surrogate_solver_version_matches`. The frozen runs and the surrogate used the old solver.
  - 15: those three, `arrival_interval_coverage` and `each_side_of_the_intervals_is_missed_as_stated`.
  - 20 and 27: `lfh.reproductions_overlap` and `lfh.peak_force_within_stated_uncertainty`, until step 1 above is done.
  - Each pull request says what is red on it and why.
- **Read first:** `CLAUDE.md` (the rules), then the Deferred and Known gaps sections of
  `RELEASE_STATUS.md`, then the model card of the part you work on.
- **Ask before** any download above 5 GB or anything that costs money.

## Notes for the next agent

**How the branches fit together.** 13 is the base of 14, 15 and 28. 20 is the base of 27; 20 itself was cut from 19, which is now in
`main`. A change to a base has to be merged into the branches on it. On GitHub, 20 still names 19's branch as its base: change that
to `main` after step 1.

**Numbers already taken**, so that branches do not collide:

| | `main` | 13 | 14 | 15 | 20 | 27 | 28 |
|---|---|---|---|---|---|---|---|
| Known gaps | 1 to 82, 86 to 88 | 83, 84 | 95 to 99 | 85 | 90 to 94 | 100 to 103 | |
| ADRs | to 0018, 0020, 0021, 0023 | 0022, 0024, 0025, 0026 | | 0019 | | 0027 | 0028 |

The next free numbers are gap 104 and ADR-0029.

**Things that cost time before:**

- Rebuild generated files with their own command, never by hand: `serac events build-index` for
  `data/events/events.parquet`, the scripts in `scripts/` for `reports/runout/`, `serac cascade e2e` for
  `reports/e2e/`, and `serac models write-model-card` for the M1 card.
- `data/manifest.jsonl` only grows. In a merge, keep every row of both sides.
- `serac validate watch` fails in the middle of a merge, because it reads git history. Commit first.
- Tests must not import from `scripts/` as a package: GitHub runs plain `pytest`.
- A new field name in a contract or in `reports/watch/` must be on the list in
  `src/serac/validation/reviewed_names.py`.
- A pre-registration is changed only by adding an amendment that says what had been seen. Never open a
  sealed test set to look.
- Read a dataset's licence before pushing anything made from it.
- The whole suite takes GitHub 2 to 7 minutes. On a laptop with little memory, run named test files,
  or push to a draft pull request and let GitHub run it.
- A test that replaces a function of `solver.py` must run the reference step (`compiled=False`), or it tests nothing (28).
- Results can differ between a Mac and Linux by about one part in a million. Compare with 1e-5, not 1e-6.

**What is not in the repository.** Nothing that a next step needs is missing, but these have to be fetched or
rebuilt: raw waveforms, elevation tiles and Green's functions (the ledger has each URL and checksum), and the
large intermediate files of the wave-path study (the report on 20 ends with the commands).
The elevation model of the frozen ensemble is the ledger row whose checksum starts with `c00e9032`.
