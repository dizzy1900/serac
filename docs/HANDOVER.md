# Handover, 31 December 2026

This page is for whoever picks the project up next: its owner after a break, or another AI agent. `main` is clean and its checks pass.
Two draft pull requests wait for the owner, one timing run is going, and a new plan for M2 is being written: see "What is still open".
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
| M2, force and mass (L2) | not usable | a filter damages its Green's functions; the version that repairs it failed 5 of its 13 rules; refuses every recent event by default (gaps 24, 82, 100). The next plan gives no direction (gap 128), and should not be run yet: its two ways of working out the mass disagree by up to a factor of 10 on a slide used for development |
| M4, runout (L3) | not usable | the frozen runs stop short, and their solver slowed flow in narrow channels; none exist with its replacement, now 0.6.0 (gaps 40, 74, 84) |
| M5, loss and alerts (L3) | works on paper | nothing usable reaches it; 0 of 14 assets costed, no alert produced (gaps 50, 52); 7 have a published cost (`docs/ASSET_VALUES.md`), but no flow depth is known |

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
| [33](https://github.com/dizzy1900/serac/pull/33) | The solver, the terrain and the runner count water that leaves sideways apart from what flows downstream (ADR-0029). Without side outlets the results are unchanged, bit for bit. The river beds of 14 use it |
| [34](https://github.com/dizzy1900/serac/pull/34) | What the solver's 41 known misses do to an arrival time: 28 have a number at 60 m cells and 27 at 30 m (gap 107). Its benchmark conditions were measured too, and three still stop every event (gap 108) |
| [35](https://github.com/dizzy1900/serac/pull/35) | The benchmark's five missing analyses, its cost (about 65 core-hours against a budget of 120), and a stricter freeze. **Still no model has been run on it** |
| [14](https://github.com/dizzy1900/serac/pull/14) | Five river beds with fewer false lakes, all off by default. No bed passes every rule. One, `lower-of-two`, meets both terrain limits of launch condition L11 and fails nine other rules of its own at 60 m (gaps 95 to 99). The owner accepted the AW3D30 licence |
| [15](https://github.com/dizzy1900/serac/pull/15) | The old surrogate is retired, and a forecast is to be read off a stored ensemble (ADR-0019, gap 85). **No ensemble member has been run**, so there is still no forecast. The plan has thirteen amendments, all made before any run. The launcher refuses to start: 2 of 12 conditions hold. The owner accepted the two failing checks of the old surrogate |

## What was merged on 30 December

| Pull request | What it gives |
|---|---|
| [38](https://github.com/dizzy1900/serac/pull/38) | Two scripts for the ensemble: one times five of its members at 60 and 30 m, the other compares the compiled and the plain step for launch condition L4. **Nothing has been measured with them.** The design has 884 runs, not 852 |
| [39](https://github.com/dizzy1900/serac/pull/39) | Langtang's pack for the runout benchmark: terrain, path and four transects. Only the source outline is missing, and a person has to draw it (`docs/SOURCE_OUTLINES.md`) |
| [41](https://github.com/dizzy1900/serac/pull/41) | Published costs for 7 of the 14 Langtang assets, each with its source (`docs/ASSET_VALUES.md`). The other 7 stay `null`. No loss can be costed until a forecast gives a depth |
| [45](https://github.com/dizzy1900/serac/pull/45) | A brief for an outside runout specialist (`docs/SPECIALIST_REVIEW.md`), and for the owner an invitation and the commands that make the folder to send (`docs/SPECIALIST_INVITATION.md`). Nobody has been contacted |
| [44](https://github.com/dizzy1900/serac/pull/44) | One page with every decision that waits for the owner (`docs/OWNER_DECISIONS.md`) |
| [42](https://github.com/dizzy1900/serac/pull/42) | The plan for M2's config 0.6.0: a force and a mass, no direction (ADR-0033, gaps 128 to 132). **Merged as a record. Nothing has been run**, and the advice is not to run it as it stands |

## What was merged on 31 December

| Pull request | What it gives |
|---|---|
| [48](https://github.com/dizzy1900/serac/pull/48) | This page and the status pages, brought up to 30 December |
| [46](https://github.com/dizzy1900/serac/pull/46) | A study of whether a detector can decide within 180 s. Its answer: not in the Himalaya with today's open live stations, while the Tien Shan and Pamir partly have them. Ask for live data from three stations near one valley first (draft letter in `docs/DETECTOR_STATIONS.md`, gaps 133 to 137). A second AI session reviewed and corrected it. What to do with it is the owner's Q18 |
| [47](https://github.com/dizzy1900/serac/pull/47) | A study of M2's mass, reviewed and corrected by a second AI session on 30 December. A mass from momentum and height fallen is possible: within a factor of 3 on most made-up slides, 4 if the fall is known within about a factor 2. It probably reads low, and its proposed second estimator is no check (ADR-0034, gaps 138 to 142). Nothing is built, and the 0.6.0 plan stays unrun |

None of the three makes a model better or meets another criterion.

## What is still open

As of 31 December. `gh pr list` has the current state.

| Pull request | What it is | What it waits for |
|---|---|---|
| [40](https://github.com/dizzy1900/serac/pull/40) | Runout solver 0.7.0 (ADR-0030, gap 109). It mends most of two faults that stop the benchmark, G8 and G5, and opens it for neither. Measured cost of the benchmark: 145 core-hours against 120, timed on a busy machine and probably too high | the second timing below, then the owner (Q2 of the owner's page). Merging it accepts the solver |
| [43](https://github.com/dizzy1900/serac/pull/43) | Why flow is late in V-shaped valleys that cross the grid: false pits in the terrain (ADR-0032, gaps 125 to 127). The advice is to build nothing and state the limit | 40, whose branch it is built on, then the owner (Q11) |

`main` was merged into both on 31 December. If it moves on, expect small conflicts in `docs/HANDOVER.md` and `RELEASE_STATUS.md`: keep the gaps of both sides, in order of number.

**A new plan for M2's mass** is being written on the branch `claude/m2-mass-plan`, after the ten points at the end of ADR-0034. On the morning of 31 December (UTC) the branch was not on GitHub yet. Nothing of it has been run, and running it needs the owner.

**The second timing of solver 0.7.0** started on 31 December at 00:16 UTC on the owner's Mac mini, in the worktree `solver-g8-g5-40456d` (log: `build/quiet_run.log`), under rule D21 of the benchmark's amendments on the branch of 40. It counts a run only when the machine
was quiet before and after it: 36 of 357 counted after four hours, because other projects keep that machine busy. It stops by itself after 72 hours, on 3 January at 00:16 UTC.

- **If it finishes**, it starts an agent that writes the result as D22 and updates 40. If 40 has a D22, that has happened.
- **If it does not**, the 145 stands and the repeat has to be reported as unfinished: that is the rule. Nobody writes this by itself, so do it.
- The runs so far are only on that computer. On another machine, start again on the branch of 40, in a new folder, with nothing else running. It takes about three hours:
  `uv run python scripts/runout_benchmark_cost_quiet.py --work DIR`, then `uv run python scripts/runout_benchmark_cost.py report --work DIR`. Its limit for "quiet" was set for that computer:
  another one needs an amendment with its own limit first. Never add up or look at a cost before all runs count.

[8](https://github.com/dizzy1900/serac/pull/8), a plan for rented compute, was closed on 26 December without merging: its script reported success after a
failed build, half of it was for another project, and its serac runs used a withdrawn solver. Its branch `ops/vultr-compute-plan` is kept.

## What to do next, in order

**Most of it waits for people, not for code.** `docs/NEXT_WORKFLOWS.md` has the steps, commands, conditions and stopping points of the numbered workflows.

For the owner:

1. **Find a runout specialist** and send the invitation (`docs/SPECIALIST_INVITATION.md`). Several decisions rest on that person's judgement: the benchmark's conditions, the solver's known faults and the river bed.
2. **Answer the questions marked "now"** in `docs/OWNER_DECISIONS.md`, and look for a person to draw the source outlines. It has to be somebody else than the specialist.

For an agent, without waiting for anybody:

1. **Bring the open pull requests to an end**: record the second timing in 40, and keep both free of conflicts.
2. **Finish the new plan for M2** on `claude/m2-mass-plan`, with the mass of 47 and the ten points at the end of its ADR-0034 (workflow 6). Do not start a second one. Writing opens no held-out record; running it needs the owner.
3. **Nothing else is worth starting blind.** The timing test (2) starts over after a change of solver or bed, so it waits for Q2 and Q3.

After the owner's answers: settle the solver and the river bed (3), time the grid (2), meet the launch conditions and run the ensemble (4), and freeze the benchmark once the outlines are drawn (5).
The slope watch (7) needs about 11.7 GB for Langtang: ask first.

Before anybody relies on any of it, **a person who knows the field should review it**, starting with the
benchmark rules and the solver.

## Decisions only the owner can make

**[`docs/OWNER_DECISIONS.md`](OWNER_DECISIONS.md) has every open one**, with options, evidence, a recommendation, the order, and a form to copy. It is the only list: this page no longer repeats it.
No answer has been given yet. An agent must not answer for the owner, and must not write `owner_decisions.json`. Whoever draws the source outlines must not read that page, nor this one.

Already decided, so do not ask again:

| Date | Decision |
|---|---|
| 26 December | CI may allow ten more unmet criteria, by name: seven of the detector and the three `*_solver_version_matches`, until a new ensemble exists |
| 26 December | Solver 0.6.0 accepted with its known losses. Numba may be a dependency (ADR-0028). The plan for rented compute (8) is closed |
| 27 December | AW3D30 elevation data may be used under JAXA's general terms. Credit JAXA, and tell them before any commercial use. JAXA's own page for the dataset was offline and has not been read (`docs/DATA_SOURCES.md`) |
| 27 December | CI may allow `arrival_interval_coverage` and `each_side_of_the_intervals_is_missed_as_stated`, until the old surrogate is taken out |
| 27 December | No second copy of the large files that git ignores |

## How to resume

```bash
git clone https://github.com/dizzy1900/serac && cd serac
brew install libomp                 # macOS only
uv sync --all-extras
make lint typecheck test            # offline; green on main
uv run serac validate all           # exit code 3 is expected: sixteen criteria are not met
gh pr list                          # the open work
```

- **Merge with a merge commit only. Never squash or rebase.** Several plans were committed before their
  results. The git history proves the order, `validate-watch` checks it, and squashing destroys it.
- **CI allows sixteen unmet criteria, so a green `main` does not mean the models work: three suites are red.**
  Four are of the brief: `forced_groups_detected[loro_hma]`, `forced_groups_detected[time_forward]`,
  `lfh.reproductions_within_stated_uncertainty` and `lfh.duration_within_stated_uncertainty`. The owner
  accepted ten more on 26 December: seven for the detector, which `RELEASE_STATUS.md` lists, and
  `frozen_solver_version_matches`, `ensemble_solver_version_matches` and `surrogate_solver_version_matches`, because the
  stored runout results are from the old solver. Take those three off when a new ensemble exists. On 27 December the owner accepted two more, `arrival_interval_coverage` and
  `each_side_of_the_intervals_is_missed_as_stated`, which describe the retired surrogate. CI fails on any other. The plan of the new ensemble forbids adding any of its own gates. Nobody but the owner should add to that list.
- **Read first:** `CLAUDE.md` (the rules), then the Deferred and Known gaps sections of
  `RELEASE_STATUS.md`, then the model card of the part you work on.
- **Ask before** any download above 5 GB or anything that costs money.

## Notes for the next agent

**Free numbers.** The next free ones are gap 143 and ADR-0035. The open pull requests hold these: 40 has gap 109 and ADR-0030, and 43 has gaps 125 to 127 and ADR-0032. The new M2 plan may take the next ones, so look at its branch first. Gaps 89, 105, 106, 110 to 114, 119 and 124 were never used.

**What has to be measured again after a change.** Each of these records names the code it was measured with, and is refused after a change:

| If this changes | Measure again |
|---|---|
| `solver.py` or `params.py` | arrival effects, benchmark conditions, benchmark cost |
| `solver_kernel.py` | benchmark conditions, benchmark cost |
| `terrain.py`, `release.py`, `connectivity.py` or `bed.py` | arrival effects |
| `bed_check.py` | L11 on the river beds |

- arrival effects, about 5 minutes: `uv run python scripts/runout_arrival_effects.py run --work DIR --minutes 18`, then `write --work DIR`;
- benchmark conditions, about an hour: `scripts/runout_benchmark_gates.py --work DIR`. Benchmark cost, about two processor-hours: `scripts/runout_benchmark_cost.py`, `measure` then `report`;
- L11, about ten minutes: with `--dem CROP --work DIR` on each, run `scripts/runout_bed_report.py layers --res R`, then `scripts/runout_bed_l11.py measure --res R` and
  `evidence --res R`, for `R` 60 and 30, then `scripts/runout_bed_l11.py write`. `CROP` is the corridor elevation file. `docs/NEXT_WORKFLOWS.md`, "Before any of them", fetches it and the tiles.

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
- The whole suite takes GitHub 7 to 10 minutes. On a laptop with little memory, run named test files,
  or push to a draft pull request and let GitHub run it.
- A test that replaces a function of `solver.py` must run the reference step (`compiled=False`), or it tests nothing (28).
- Results can differ between a Mac and Linux by about one part in a million. Compare with 1e-5, not 1e-6.

**What is not in the repository.** These have to be fetched or
rebuilt: raw waveforms, elevation tiles and Green's functions (the ledger has each URL and checksum), and the
large intermediate files of the wave-path study (`reports/lfh_paths/RESULTS.md` ends with the commands).
The elevation model of the frozen ensemble is the ledger row whose checksum starts with `c00e9032`;
`docs/NEXT_WORKFLOWS.md` has the command that fetches it. `scripts/fetch_ledgered.py` fetches any other raw file whose ledger URL is the file itself, and checks it. v1's satellite crops and job list for the slope watch
are lost: they were never in git, and the owner has no backup.

The owner's own checkout also holds about 1.7 GB of files that git ignores, kept from worktrees that were removed on 27 December:
`data/interim/` has the Green's functions and M2's null tests, and `data/raw/` the waveforms of M1, its unfinished v2 and the wave-path study, and the elevation files of the river beds and the benchmark. There is no other copy, so
do not run `git clean -x` there. Some belong to test sets that must stay unopened.
