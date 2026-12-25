# Handover, 24 December 2026

serac is paused. This page is for whoever picks it up next, including its owner after a break.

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
| M4, runout (L3) | not usable | the frozen runs stop short, and their solver slowed flow in narrow channels; none exist with its replacement, 0.4.0 (gaps 40, 74) |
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
| [13](https://github.com/dizzy1900/serac/pull/13) runout solver 0.4.0 | its code is part of this tree, but no Langtang run exists with it; its known misses are recorded as expected failures (gap 84) | a review by a person, then a new ensemble |
| [14](https://github.com/dizzy1900/serac/pull/14) river bed | none of its four beds passes every rule. The main failure: at 60 m a channel carries about 1.5 times the cross-section it has at 30 m, and the limit is 1.25. The beds are off by default | runs at 30 m or a channel width below the grid size. Also confirm that JAXA's general data terms cover AW3D30, which one bed uses |
| [15](https://github.com/dizzy1900/serac/pull/15) forecast v2 | its code is part of this tree and retires the old surrogate, but no ensemble member has been run. Its launcher refuses to start | 13 and 14 merged, a timing test, the owner's choices below, then the ensemble |
| [18](https://github.com/dizzy1900/serac/pull/18) detector | withdraws v0's detections. Its replacement, v2, failed its own rule in development: no setting within the false-alarm limits found more than 2 of 6 landslide groups, and 3 were needed | merge `main` in, then the owner accepts its extra red criteria by name (below). A better detector needs a new registration |
| [19](https://github.com/dizzy1900/serac/pull/19) force inversion | config 0.3.0 broke 2 of its 6 rules and was not accepted; the kernel fault is not repaired there | the repair in step 4 below. Until then it stays open as a record |
| [20](https://github.com/dizzy1900/serac/pull/20) wave paths | its registered verdict is "unresolved" and no correction was adopted. PREM is about 20 to 27 s early at 40 s period on these paths, and half of Langtang's stations have no usable calibration | nothing more to run. It builds on 19, so it waits for 19 |

Except for 13 and 15, nothing on these branches is part of this tree. 14 and 15 build on 13, and 20
builds on 19. Pull request 8, a plan for rented compute, is separate and is not covered here.

## What to do next, in order

1. **Keep 13, 14, 15, 18, 19 and 20 up to date with `main`.** They touch the same documents, so they
   conflict easily, and GitHub runs no tests on a branch that conflicts.
2. **Review solver 0.4.0 (13), then settle the grid for 14.** Every runout number waits for a solver that moves
   water at the right speed in a narrow valley, and a 60 m grid is too coarse for the gorge.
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
| Item 2 of "never claim" in `CLAUDE.md` says the stub fires on noise in both fixtures | Correct it. On Langtang it first fires 45 s after the origin (gap 57) |

## How to resume

```bash
git clone https://github.com/dizzy1900/serac && cd serac
brew install libomp                 # macOS only
uv sync --all-extras
make lint typecheck test            # offline; green on main
uv run serac validate all           # exit code 3 is expected: nine criteria are not met
gh pr list                          # the open work
```

- **Merge with a merge commit only. Never squash or rebase.** Several plans were committed before their
  results. The git history proves the order, `validate-watch` checks it, and squashing destroys it.
- **CI was green on `main` before solver 0.4.0 although two suites were red.** It allows four unmet criteria by name:
  `forced_groups_detected[loro_hma]`, `forced_groups_detected[time_forward]`,
  `lfh.reproductions_within_stated_uncertainty` and `lfh.duration_within_stated_uncertainty`. It fails on
  any other. Nobody but the owner should add to that list.
- **CI is red by design on some open branches:**
  - 13 and 14, and any tree that holds solver 0.4.0: `frozen_solver_version_matches`,
    `ensemble_solver_version_matches` and `surrogate_solver_version_matches`. The frozen runs used the
    old solver. A new ensemble clears the first two. The third stays until the surrogate, which 15
    retires, is trained again or the owner decides to take it out.
  - 15, and any tree that holds it: those three, `arrival_interval_coverage` and
    `each_side_of_the_intervals_is_missed_as_stated`.
  - 18: further detector criteria, because it measures false alarms and v0 fails.
  - 19: `lfh.reproductions_overlap` and `lfh.peak_force_within_stated_uncertainty`.
  - 20: the same two as 19.
  - Each pull request says what is red on it and why.
- **Read first:** `CLAUDE.md` (the rules), then the Deferred and Known gaps sections of
  `RELEASE_STATUS.md`, then the model card of the part you work on.
- **Ask before** any download above 5 GB or anything that costs money.
