# Handover, 25 December 2026

serac is paused. This page is for whoever picks it up next: its owner after a break, or another AI agent.
Everything needed to continue is in this repository and its pull requests.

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
| M2, force and mass (L2) | not usable | a filter damages its Green's functions; refuses every recent event (gaps 24, 82) |
| M4, runout (L3) | not usable | the frozen runs stop short, and their solver slowed flow in narrow channels; none exist with its replacement, now 0.5.0 (gaps 40, 74, 84) |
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

## What is still open

| Pull request | Why it is open | What would close it |
|---|---|---|
| [13](https://github.com/dizzy1900/serac/pull/13) runout solver 0.4.0 | much better than v0.2.0, the solver it replaces, but not ready for an ensemble. It misses 41 of its 350 test cases, each recorded as an expected failure. Over level floors broken by short drops, flow arrives 22 to 29 % early at 60 m cells on three test beds and 12 to 58 % early on others. Flow climbing a winding one-cell valley gets less far than it should, and that has no test yet | the misses closed or accepted by the owner, a finer grid or a sub-grid channel, a compiled kernel (a step costs 3.6 times v0.3.0's), a review by a person, then a new ensemble |
| [24](https://github.com/dizzy1900/serac/pull/24) runout solver 0.5.0 | builds on 13 and gives the depth a slope in each cell (ADR-0025). Arrivals over drops improve on all seven test beds, from 16 to 60 % early to 13 to 47 % at 60 m cells, and from 14 to 36 % to 9 to 22 % at 30 m. Of the older test cases it misses 37, not 41; its reviews added one more that it misses. Flow over a sill and run-up on coarse cells got worse, and so did how far rounding can move the depth in single cells | as for 13, plus the owner's word on what got worse. Three AI agents reviewed it on 25 December, the third checking the answers to the first two; no person has. If it is accepted, merge it into 13, then 13 into 14 and 15 |
| [14](https://github.com/dizzy1900/serac/pull/14) river bed | none of its four beds passes every rule. The main failure: at 60 m a channel carries about 1.5 times the cross-section it has at 30 m, and the limit is 1.25. The beds are off by default | runs at 30 m or a channel width below the grid size. Also confirm that JAXA's general data terms cover AW3D30, which one bed uses |
| [15](https://github.com/dizzy1900/serac/pull/15) forecast v2 | retires the old surrogate, but no ensemble member has been run. Its launcher refuses to start: 2 of its 12 conditions hold | 13 and 14 merged; the launcher asking for the effect of all 41 solver misses, not four (gap 85); a timing test; the owner's choices below; then the ensemble |
| [18](https://github.com/dizzy1900/serac/pull/18) detector | withdraws v0's detections. Its replacement, v2, failed its own rule in development: no setting within the false-alarm limits found more than 2 of 6 landslide groups, and 3 were needed | merge `main` in, then the owner accepts its extra red criteria by name (below). A better detector needs a new registration |
| [19](https://github.com/dizzy1900/serac/pull/19) force inversion | config 0.3.0 broke 2 of its 6 rules and was not accepted; the kernel fault is not repaired there | the repair in step 4 below. Until then it stays open as a record |
| [20](https://github.com/dizzy1900/serac/pull/20) wave paths | its registered verdict is "unresolved" and no correction was adopted. PREM is about 20 to 27 s early at 40 s period on these paths, and half of Langtang's stations have no usable calibration | nothing more to run. It builds on 19, so it waits for 19 |

Except for 13 and solver 0.5.0, nothing on these branches is part of this tree. 14 and 15 build on 13, and 20 builds on 19. Pull request 8, a
plan for rented compute, is separate and is not covered here.

## What to do next, in order

1. **Keep 13, 14, 15, 18, 19 and 20 up to date with `main`.** They touch the same documents, so they
   conflict easily, and GitHub runs no tests on a branch that conflicts.
2. **Finish 13, then settle the grid for 14.** Every runout number waits for a solver that moves water at the
   right speed in a narrow valley, and a 60 m grid is too coarse for the gorge. Start with the early
   arrivals over drops: they are the largest known error, and filled terrain is full of such drops.
   Solver 0.5.0 reduces them and does not remove them: 13 to 47 % at 60 m cells, 9 to 22 % at 30 m (ADR-0025).
   First decide whether its losses (ADR-0025, "What got worse") are a fair price. Then there are two ways on, and
   both are open. A finer grid helps: every bed is less early at 30 m. A better scheme would help too: at the same
   30 m cells the independent second-order one is 2 to 4 % off. The one attempt at a two-stage version of this
   solver did not get there and broke more than it fixed.
3. **Run the new ensemble (15), then the benchmark.** The ensemble gives the first forecast worth
   testing. The benchmark then says whether it beats simple laws at places it was not fitted to. It also
   needs the items listed in `RELEASE_STATUS.md` under M4.
4. **Repair M2 under a new plan.** Fix the kernels and the wave direction, and choose the smoothing again,
   together and with rules written first. Test with forces of 30, 60 and 120 s, and leave out station
   IN.SHL, whose vertical channel is faulty (20).
   `tests/unit/models/lfh/test_kernel_filter.py` must then pass.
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
| Who reviews this work | Find one runout specialist and one seismologist before spending on compute |
| Compute for the new ensemble | Approve it only after 13, 14 and a timing test. The cost is not measured |
| Does a forecast carry the chance that the flow arrives at all (15)? | Yes. An arrival time alone hides the runs that never arrive |
| Do the two old surrogate gates, overlap and arrival error, stay as conditions for promotion (15)? | Keep them until measured replacements exist |
| The range of release volumes (15) | Cover the published estimates, about 10 to 490 million m³, and say it is a choice |
| The limits on leftover false lakes (15): 0.5 million m³, 10 m | Confirm them before the launch. They were chosen without data |
| Order satellite data for Chamoli, above the 5 GB limit | Not yet. Run Langtang first |
| The slope watch's own settings: coherence 0.30, 5 pixels, 15 dates | Keep them for this run. Changing them after a result would spoil it |
| A third detector plan (18) | Only with a design that decides sooner. Keep the unopened test set closed until then |
| May 18 add its red criteria to CI's allowed list? | Yes, by name and with the reason. They are red because it measures false alarms that `main` does not |
| May 19 add its two? | No. They are red because the results got worse. Wait for the repair |
| Records of M2's ten validation events, downloaded to see which stations had data (19) | Delete them, and say so in the plan. A later run should fetch them again with ledger rows |
| Does AW3D30 elevation data fall under JAXA's general terms (14)? | Ask JAXA, or open the dataset's own page: it was unavailable on 24 December. The credit is already given |
| May the solver gain a compiler dependency such as numba (13)? | Yes, once its scheme is settled. The plain version is too slow for an ensemble |
| Item 2 of "never claim" in `CLAUDE.md` says the stub fires on noise in both fixtures | Correct it. On Langtang it first fires 45 s after the origin (gap 57) |

## How to resume

```bash
git clone https://github.com/dizzy1900/serac && cd serac
brew install libomp                 # macOS only
uv sync --all-extras
make lint typecheck test            # offline; green on main
uv run serac validate all           # exit code 3 is expected: seven criteria are not met
gh pr list                          # the open work
```

- **Merge with a merge commit only. Never squash or rebase.** Several plans were committed before their
  results. The git history proves the order, `validate-watch` checks it, and squashing destroys it.
- **CI was green on `main` before solver 0.4.0 although two suites were red.** It allows four unmet criteria by name:
  `forced_groups_detected[loro_hma]`, `forced_groups_detected[time_forward]`,
  `lfh.reproductions_within_stated_uncertainty` and `lfh.duration_within_stated_uncertainty`. It fails on
  any other. Nobody but the owner should add to that list.
- **CI is red by design on some open branches:**
  - 13, 14 and 24: `frozen_solver_version_matches`, `ensemble_solver_version_matches` and
    `surrogate_solver_version_matches`. The frozen runs and the surrogate used the old solver.
  - 15: those three, `arrival_interval_coverage` and `each_side_of_the_intervals_is_missed_as_stated`.
  - 18: further detector criteria, because it measures false alarms and v0 fails.
  - 19: `lfh.reproductions_overlap` and `lfh.peak_force_within_stated_uncertainty`.
  - 20: the same two as 19.
  - Each pull request says what is red on it and why.
- **Read first:** `CLAUDE.md` (the rules), then the Deferred and Known gaps sections of
  `RELEASE_STATUS.md`, then the model card of the part you work on.
- **Ask before** any download above 5 GB or anything that costs money.

## Notes for the next agent

**How the branches fit together.** 13 is the base of 14, 15 and 24, and 19 is the base of 20. A change to 13 has
to be merged into 14 and 15, and a change to 19 into 20. All six contained `main` at `275bed7` when work
stopped.

**Numbers already taken**, so that branches do not collide:

| | `main` | 13 | 14 | 15 | 18 | 19 | 20 |
|---|---|---|---|---|---|---|---|
| Known gaps | 1 to 82 | 83, 84 | 95 to 99 | 85 | 86 to 88 | shares 82 | 90 to 94 |
| ADRs | to 0017, 0020, 0023 | 0022, 0024 | | 0019 | | 0018, 0021 | |

Solver 0.5.0 takes ADR-0025 and rewrites gap 84. The next free numbers are gap 100 and ADR-0026.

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
- The whole suite takes GitHub 2 to 7 minutes. On a laptop with little memory, run named test files.

**What is not in the repository.** Nothing that a next step needs is missing, but these have to be fetched or
rebuilt: raw waveforms, elevation tiles and Green's functions (the ledger has each URL and checksum), and the
large intermediate files of the wave-path study (the report on 20 ends with the commands).
The elevation model of the frozen ensemble is the ledger row whose checksum starts with `c00e9032`.
