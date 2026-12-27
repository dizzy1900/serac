# Handover, 27 December 2026

Nothing is running and `main` is clean. This page is for whoever picks it up next: its owner after a break, or another AI agent.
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
| M2, force and mass (L2) | not usable | a filter damages its Green's functions; the version that repairs it failed 5 of its 13 rules; refuses every recent event by default (gaps 24, 82, 100) |
| M4, runout (L3) | not usable | the frozen runs stop short, and their solver slowed flow in narrow channels; none exist with its replacement, now 0.6.0 (gaps 40, 74, 84) |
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
| [13](https://github.com/dizzy1900/serac/pull/13) | Runout solver 0.6.0, which moves water at the right speed in narrow and slanting channels. The owner accepted it with its known losses: over level floors broken by drops, flow arrives 6 to 19 % early at 30 m cells and 9 to 43 % at 60 m, and 41 test cases miss, each an expected failure (gap 84). The stored runs are still from solver 0.2.0, and the owner accepted the three red checks that say so |
| [28](https://github.com/dizzy1900/serac/pull/28) | The solver's step compiled with Numba, 3 to 5 times faster with equal values (ADR-0028). The plain step stays as the reference (`compiled=False`) |
| [20](https://github.com/dizzy1900/serac/pull/20) | How well the Earth model fits wave paths to Langtang's stations. It is tens of seconds early at short periods, but the registered verdict is "unresolved", so no correction was adopted (gaps 90 to 94) |
| [27](https://github.com/dizzy1900/serac/pull/27) | A third opt-in version of the force inversion, 0.4.0. It repairs the damaged kernels, but broke 5 of its 13 rules and was not accepted: some directions come out reversed (gaps 100 to 103). Merged as a record; the default is still 0.1.0 |

## What was merged on 27 December

| Pull request | What it gives |
|---|---|
| [33](https://github.com/dizzy1900/serac/pull/33) | The solver, the terrain and the runner count water that leaves sideways apart from what flows downstream (ADR-0029). Without side outlets the results are unchanged, bit for bit. No bed on `main` has side outlets yet |
| [34](https://github.com/dizzy1900/serac/pull/34) | What the solver's 41 known misses do to an arrival time: 28 have a number at 60 m cells and 27 at 30 m (gap 107). Its benchmark conditions were measured too, and three still stop every event (gap 108) |
| [35](https://github.com/dizzy1900/serac/pull/35) | The benchmark's five missing analyses, its cost (about 65 core-hours against a budget of 120), and a stricter freeze. **Still no model has been run on it** |

## What is still open

Both are finished as far as an AI agent can take them, and each waits for one answer from the owner. AI agents reviewed both, and the faults they found are fixed. No person has reviewed either.

| Pull request | State | What would close it |
|---|---|---|
| [14](https://github.com/dizzy1900/serac/pull/14) river beds | CI is green. Five beds, all off by default. One, `lower-of-two`, is the first to meet both limits of launch condition L11 at 60 m and at 30 m. It fails nine other rules of its own at 60 m, and rests on one elevation source where two others disagree. No bed passes every rule | **The owner's answer on the AW3D30 licence.** If yes, merge it. If no, take out the 33 pond depths, the floor statistics, the comparisons in metres and the two beds built from AW3D30 (`multi-source`, `lower-of-two`), then merge |
| [15](https://github.com/dizzy1900/serac/pull/15) forecast v2 | It retires the old surrogate. No ensemble member has been run. Its plan has twelve amendments, all made before any run. Since amendments 11 and 12 it can count beds with side outlets. Its launcher refuses to start: 2 of 12 conditions hold | **The owner's answer on its two red checks**, `arrival_interval_coverage` and `each_side_of_the_intervals_is_missed_as_stated`. Both are about the old surrogate. If they are accepted, add the two names to CI's list and merge |

Nothing in this table is part of `main`. Merging both does not give a forecast: that needs the ensemble.

[8](https://github.com/dizzy1900/serac/pull/8), a plan for rented compute, was closed on 26 December without merging: its script reported success after a
failed build, half of it was for another project, and its serac runs used a withdrawn solver. Its branch `ops/vultr-compute-plan` is kept.

## What to do next, in order

**`docs/NEXT_WORKFLOWS.md` has the steps, commands, conditions and stopping points of each**, under the numbers 2 to 7. In short:

1. **Get the owner's two answers, and merge 14 and 15.** Whichever merges second takes over the first. "How the branches fit together" below says what then has to be measured again.
2. **Time the compiled solver on a quiet machine** (2), so that the owner can choose a 30 or 60 m grid.
3. **Settle which river bed may carry the ensemble** (3). It is a choice of the owner's, not a missing piece of code.
4. **Meet the other launch conditions, then run the ensemble** (4).
5. **Get the hindcast benchmark ready** (5). It says whether the model beats simple laws at places it was not fitted to. It needs a person to draw outlines.
6. **Plan the next force inversion, M2** (6). Some bearings come out reversed.
7. **Run the corrected slope watch, M3** (7). The first run's files are lost, so Langtang needs 275 jobs and about 11.7 GB. Ask first.

Later: a third detector plan, and part 1 of L0.

Before anybody relies on any of it, **a person who knows the field should review it**, starting with the
benchmark rules and the solver.

## Decisions only the owner can make

| Decision | Recommendation |
|---|---|
| **May AW3D30 elevation data be used under JAXA's general terms (14)?** | Yes. They allow use, change and redistribution with a credit, which is given, and ask for notice before commercial use. The dataset's own pages were offline from 24 to 27 December. Google's catalogue says it is free to use and links the same terms. `docs/DATA_SOURCES.md` on 14 has the links |
| **May CI allow the two red checks of 15?** | Yes. They describe the old surrogate, which 15 retires. They stay reported as not met |
| May a bed that meets L11 but fails its own rules carry the ensemble (14, 15)? | Not before a person has looked at it. L11 does not see fill above ground that was first lowered, and at 30 m the pass depends on AW3D30 alone |
| What evidence is enough for the missed solver cases without a number, and does the creep at 30 m count (15, gap 107)? | Decide together with the grid. More runs of the same kind will not settle it |
| Do the top-up runs count towards the benchmark's 120 core-hours? | Yes, and raise the budget if every new analysis should be topped up (about 168) |
| Does the centre or the front of a slab count in benchmark condition G3 (gap 108)? | Ask the person who reviews the rules |
| May CI allow the three `*_solver_version_matches` checks? | **Decided on 26 December: yes**, until a new ensemble exists |
| The grid of the new ensemble: 30 or 60 m (15)? | Decide after the timing test. 30 m is more accurate and does not fit the plan's 40 core-hours |
| A check case that no stored run explains now counts as a miss (15, amendment 10) | Keep it. It is the strict reading |
| Close the plan for rented compute (8)? | **Done on 26 December.** Reopen it if you want it back |
| Who reviews this work | Find one runout specialist and one seismologist before spending on compute |
| Compute for the new ensemble | Approve it only after a bed is chosen and a timing test is done. The cost is only roughly measured |
| Does a forecast carry the chance that the flow arrives at all (15)? | Yes. An arrival time alone hides the runs that never arrive |
| Do the two old surrogate gates, overlap and arrival error, stay as conditions for promotion (15)? | Keep them until measured replacements exist |
| The range of release volumes (15) | Cover the published estimates, about 10 to 490 million m³, and say it is a choice |
| The limits on leftover false lakes (15): 0.5 million m³, 10 m | Confirm them before the launch. They were chosen without data |
| Order satellite data for the slope watch: 275 jobs and 11.7 GB for Langtang, 267 and 11 to 13 GB for Chamoli. Both are above the 5 GB limit | Not yet. The runout work gives more for the effort. If it is run, Langtang first |
| The slope watch's own settings: coherence 0.30, 5 pixels, 15 dates | Keep them for this run. Changing them after a result would spoil it |
| A third detector plan (18) | Only with a design that decides sooner. Keep the unopened test set closed until then |
| Records of M2's ten validation events, downloaded to see which stations had data (19) | Delete them, and say so in the plan. A later run should fetch them again with ledger rows |
| May the solver gain a compiler dependency such as numba (28)? | **Decided on 26 December: yes**, Numba (28, ADR-0028) |
| Item 2 of "never claim" in `CLAUDE.md` says the stub fires on noise in both fixtures | Correct it. On Langtang it first fires 45 s after the origin (gap 57) |

## How to resume

```bash
git clone https://github.com/dizzy1900/serac && cd serac
brew install libomp                 # macOS only
uv sync --all-extras
make lint typecheck test            # offline; green on main
uv run serac validate all           # exit code 3 is expected: fourteen criteria are not met
gh pr list                          # the open work
```

- **Merge with a merge commit only. Never squash or rebase.** Several plans were committed before their
  results. The git history proves the order, `validate-watch` checks it, and squashing destroys it.
- **CI allows fourteen unmet criteria, so a green `main` does not mean the models work: three suites are red.**
  Four are of the brief: `forced_groups_detected[loro_hma]`, `forced_groups_detected[time_forward]`,
  `lfh.reproductions_within_stated_uncertainty` and `lfh.duration_within_stated_uncertainty`. The owner
  accepted ten more on 26 December: seven for the detector, which `RELEASE_STATUS.md` lists, and
  `frozen_solver_version_matches`, `ensemble_solver_version_matches` and `surrogate_solver_version_matches`, because the
  stored runout results are from the old solver. Take those three off when a new ensemble exists. CI fails on any other. Nobody but the owner should add to that list.
- **CI is red by design on 15:**
  `arrival_interval_coverage` and `each_side_of_the_intervals_is_missed_as_stated`.
- **Read first:** `CLAUDE.md` (the rules), then the Deferred and Known gaps sections of
  `RELEASE_STATUS.md`, then the model card of the part you work on.
- **Ask before** any download above 5 GB or anything that costs money.

## Notes for the next agent

**How the branches fit together.** 14 and 15 both build on `main` and conflict with each other in `RELEASE_STATUS.md`,
`docs/ARCHITECTURE.md` and `runner.py`. Keep both sides. When both are in:

- The arrival effects of gap 107 need nothing: 14 changes `terrain.py` and already carries them measured with it. Every value was the same. If one of
  the files they depend on changes again, L2 calls them another solver's until they are measured again (about 5 minutes):
  `uv run python scripts/runout_arrival_effects.py run --work DIR --minutes 18`, then `write --work DIR`.
- `scripts/runout_bed_l11.py` of 14 names an old hash of `bed_check.py` and a field that is now called `problems`. Update both and measure the beds again:
  15's rules became stricter.
- The solver itself does not change, so the benchmark's gates and cost stay valid. After any change to `solver.py`, `solver_kernel.py` or `params.py`,
  both have to be measured again (`docs/NEXT_WORKFLOWS.md`, section 5).

**Numbers already taken**, so that branches do not collide:

| | `main` | 14 | 15 |
|---|---|---|---|
| Known gaps | 1 to 84, 86 to 88, 90 to 94, 100 to 104, 107, 108 | 95 to 99 | 85 |
| ADRs | to 0018, 0020 to 0029 | | 0019 |

The next free numbers are gap 109 and ADR-0030.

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

**What is not in the repository.** These have to be fetched or
rebuilt: raw waveforms, elevation tiles and Green's functions (the ledger has each URL and checksum), and the
large intermediate files of the wave-path study (`reports/lfh_paths/RESULTS.md` ends with the commands).
The elevation model of the frozen ensemble is the ledger row whose checksum starts with `c00e9032`;
`docs/NEXT_WORKFLOWS.md` has the command that fetches it. v1's satellite crops and job list for the slope watch
are lost: they were never in git, and the owner has no backup.

The owner's own checkout also holds about 1.4 GB of files that git ignores, kept from worktrees that were removed on 27 December:
`data/interim/` has the Green's functions and M2's null tests, and `data/raw/` the waveforms of M1, its unfinished v2 and the wave-path study. There is no other copy, so
do not run `git clean -x` there. Some belong to test sets that must stay unopened.
