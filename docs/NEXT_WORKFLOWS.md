# Next workflows

Each section can be picked up on its own by somebody who has not seen the earlier work. Written on 26 December 2026 and
checked that day against the code and the branches. `docs/HANDOVER.md` has the background and `CLAUDE.md` the rules.

**The shortest way to a first usable result is the runout model: 2, 3, 4, then 5.** Without a runout forecast there is no arrival
time, no alert and no avoided loss. Workflow 1 is quick, needs nobody, and clears the open pull requests.

| | Workflow | Waits for | Can start now? |
|---|---|---|---|
| 1 | Bring 20 and 27 up to date and merge them | nobody | yes |
| 2 | Time the compiled solver and choose the grid | a quiet machine; then the owner picks | yes |
| 3 | Make a river bed the ensemble may run on | the owner's licence answer, before 14 merges | yes, on 14's branch |
| 4 | Meet the launch conditions of the new ensemble, then run it | 2, 3, and three owner decisions | in part |
| 5 | Get the hindcast benchmark ready | a person to draw outlines | in part |
| 6 | Plan the next force inversion (M2) | 1 | after 1 |
| 7 | Run the corrected slope watch (M3) | the owner: 275 jobs and 11.7 GB | no |

Later, and nothing waits for them: a third detector plan, which only makes sense with a design that decides within 180 s, and
part 1 of L0 (ADR-0023).

## Before any of them

- Set up as in `docs/HANDOVER.md`, "How to resume". Run `uv sync --all-extras` again in an old checkout: the solver needs Numba since 28.
- Work on a branch and open a pull request. Merge with a merge commit only.
- The corridor elevation file is not in git, and workflows 2 to 4 need it. This fetches it (13 MB, free, no account):

  ```bash
  uv run serac ingest dem --aoi lhende-khola-trishuli --bbox 84.9280486,27.7609171,85.5605864,28.3711058 --buffer-m 1000 --yes
  ```

  Its sha256 must be `c00e9032e81ea932b6b6a46a519f7b7da0399b8e559905435c486d9e879fddc3`. The box gives the recorded window exactly;
  the download itself was not repeated. The command adds a ledger row, which is right on a new machine.
- Never read an arrival time or a reach at Langtang while choosing a grid, a bed or a parameter. The plans were registered on that promise.

## 1. Bring 20 and 27 up to date and merge them

**Why.** Both are finished as records, but were cut before 19 made config 0.1.0 the default again.

1. On `feat/m2-himalayan-path-calibration` (20), merge `origin/main`. Expect conflicts in `RELEASE_STATUS.md`,
   `docs/ARCHITECTURE.md`, `docs/DATA_SOURCES.md`, `docs/HANDOVER.md` and `reports/MODEL_CARD_lfh.md`. Take `main`'s text and add
   20's own findings (gaps 90 to 94).
2. Two scripts there read `langtang-lhende-2026.json` from `reports/m2/`: `explore_lfh_paths.py` (line 408) and
   `record_lfh_path_fixture.py` (line 111). They need the 0.2.1 run, now in `reports/m2/v0.2.1/multiband/`. This does not show up as a conflict.
3. Correct every sentence that calls 0.2.1 the default. Run the tests in `tests/unit/models/lfh/`, push, and set the pull request's base to `main`.
4. On `feat/m2-lfh-v04` (27), merge 20. Conflicts also come in `README.md`, `reports/m2/README.md`, `src/serac/cli_lfh.py`,
   `src/serac/models/lfh/config.py`, `src/serac/models/lfh/gsf.py` and `tests/unit/models/lfh/test_noise_config.py`.
   **`LfhConfig()` must stay 0.1.0**, with 0.4.0 chosen by version like 0.2.1 and 0.3.0. 27 was written when it meant 0.2.1.

**Done when** both are merged, `uv run serac validate lfh` shows only `lfh.reproductions_within_stated_uncertainty` and
`lfh.duration_within_stated_uncertainty` unmet, and `main`'s records in `reports/m2/` have not changed.
**Stop if** another criterion is unmet. Do not add it to CI's list.

## 2. Time the compiled solver and choose the grid

**Why.** The registered plan (on 15) runs its 640 main members at 60 m and only 32 at 30 m. At 60 m, flow over drops arrives 9 to 43 % early in tests;
at 30 m, 6 to 19 %. But the plan stops at 40 core-hours.

1. On a machine doing nothing else, run `uv run python scripts/runout_compiled_report.py`. It writes `reports/runout/compiled_v0.6.0.json`.
2. That is one member with one friction. Low friction runs longer, so also time a few members across the plan's
   range of friction, each to six simulated hours, which is the plan's horizon. This needs a small script. Record processor time and steps only.
3. Project the whole design, all blocks and not only the 640, and put 30 m, 60 m and a mix before the owner.

**What is known:** four simulated hours took 984 s at 30 m and 103 s at 60 m, on a busy laptop. That is about 175 and 18 core-hours for 640 members.
**Done when** the owner has chosen. Changing the main grid from 60 m changes the design: write an amendment on 15 first, which is allowed because no member has run.
Rented compute costs money, so ask.

## 3. Make a river bed the ensemble may run on

**Why. This is the hardest thing in the way of the ensemble.** Condition L11 of the plan refuses even the timing pilot unless the bed, at 60 m *and* at 30 m, has at
most 0.5 million m³ of fill in basins that touch the corridor's edge, and no fill deeper than 10 m within 90 m of the river. Today's bed has 85.6 and
76.3 million m³, and 67.3 and 78.5 m. Neither limit can be excused.

**The beds on 14 do not fit the plan on 15 yet.** All four open the edge of the corridor with side outlets. An amendment in 15's pre-registration (section
"Side outlets and added ground") says that such a bed does not meet L11 at all, because water leaving sideways, or a flow in a side valley, would be counted as if it were
in the river. So merging 14 does not clear L11 by itself. In order:

1. On `feat/m4-channel-bed` (14), give the solver a second outflow mask, so that side outflow is counted apart from the downstream outlet. Do it in both the
   plain and the compiled step, which must stay equal. Keep the added ground out of every profile binned along the river. Then lift the refusal in `RunoutRunner`. Gap 99 on 14 lists the parts.
2. On 15, do the same for its slabs, front and bins, and **write the amendment that says how before any member runs**. L11 may then be measured on such a bed.
3. Measure the two fill limits of L11 on each of the four beds, at 60 m and 30 m. Neither branch records those numbers. They decide whether any bed can be used.
4. 14's own rules are judged at 60 m, and no bed passes them all. If the owner picks 30 m, amend the rules first, then judge again: more pass there, but not all.
5. The main failure is the change with grid size: 1.5 times the cross-section at 60 m, against a limit of 1.25. 30 m cells or a channel width below the grid size are the two ways out.

**The licence.** 14 commits 33 pond depths and some floor statistics derived from JAXA's AW3D30. Do not merge it until the owner has confirmed the licence.
If they would rather not, take those values out: `multi-source` and the barrier classes depend on them.
**Done when** one bed passes the amended L11 at both grids, its failed rules are written down, and the runner accepts it.
**Stop if** no bed can pass. Say so to the owner: the limits must not be moved to fit a bed.

## 4. Meet the launch conditions of the new ensemble, then run it

On `feat/m4-forecast-v2` (15). `serac runout launch-v2 --check` lists every condition and runs nothing. On 26 December 2 of 12 held: L7 and L10.
There is no override, and there must not be one.

| Condition | What it needs |
|---|---|
| L2 | four measurements of the solver, and the effect on arrival of each of the 41 test cases it misses (gap 84). **The largest piece of work here** |
| L4 | the compiled and the plain step compared on at least eight members. The plain step is slow, so plan for hours |
| L6, L9 | the owner's three answers, below. L6 fails because one public estimate, 100 to 200 million m³, lies outside the design's 10 to 160 |
| L11 | workflow 3 |
| L3, L5 | the pilot: `launch-v2 --pilot`. It is refused until everything else holds |
| record, L1, L8 | fill in section 10 of the pre-registration, last, from the commit that will be run |

L2 to L5 go into `launch_evidence.json`; `launch_evidence_template` in `launch.py` gives its form. **`owner_decisions.json` is written by the owner. No
program or agent may write it.** The three questions are: may the forecast contract gain the chance that the flow arrives at all; do the old overlap and arrival-error gates
stay as conditions for promotion; and what range of release volumes. A new volume range changes the design, so it needs an amendment before launch.

15 is also red on `arrival_interval_coverage` and `each_side_of_the_intervals_is_missed_as_stated`. Both belong to the old surrogate, which it retires. Ask the
owner to accept them by name, or leave it open. Then: `launch-v2` for each block, commit the library's table **before** the verification block runs, and `assemble-v2`.
**Done when** the library passes its verification. A library that fails twice is refused for good. Then take the three `*_solver_version_matches`
names off CI's list, as far as they are met.

## 5. Get the hindcast benchmark ready

**Why.** It is the only test of whether the runout model beats simple laws at places it was not fitted to. `uv run serac benchmark status` says what stops it.

1. **Measure the solver gates again for v0.6.0.** `reports/runout_benchmark/solver_gates.json` is for v0.3.0, so every later solver is refused.
   No script writes that file: write one. G8, G12 and G13 were not met.
2. **Write the five missing analyses** listed under D12 in `reports/runout_benchmark/AMENDMENTS.md`. After the freeze it is too late.
3. **Source outlines** for Bondo, Kolka, Aru and Flat Creek, drawn by a person who has seen no model output. An agent that has read model results must not draw them.
4. Measure the cost. The estimate's upper end, 344 core-hours, is past its budget of 120; the compiled step should lower it.
5. A person reviews the rules. Then `serac benchmark shakedown`, `freeze`, `run` and `evaluate`, in that order. `freeze` checks only the first item, so check the others yourself.

1, 2 and 4 can start now.

## 6. Plan the next force inversion (M2)

After workflow 1. Config 0.4.0 repaired the kernels, but 57 of 744 synthetic cases come out with the direction reversed and nothing notices. Write
the pre-registration first, with bounds chosen on synthetic forces. It needs: a test that refuses an undecided direction; an explanation of Taan Fiord's bearing, 120° off;
more margin against ordinary earthquakes; and weights that follow each channel's noise. Leave out station IN.SHL, whose vertical is faulty.
Do not open Langtang, Blatten or the ten validation events.

## 7. Run the corrected slope watch (M3)

**The first run's satellite files are lost.** The owner confirmed on 26 December 2026 that there is no backup of v1's crops or of its job list. So Langtang needs
**275 satellite jobs and about 11.7 GB of downloads**, not the 19 jobs and 0.8 GB that `reports/watch/PREREGISTRATION_v2.md` hoped for. The plan foresaw this and allows ordering
all of them again. Chamoli needs 267 jobs and 11 to 13 GB, so the two now cost about the same.

1. **Ask the owner first.** It is above the 5 GB limit, and it has not been approved. It needs a free NASA Earthdata login (`docs/CREDENTIALS.md`), and each job uses one HyP3 credit:
   check that the account's allowance covers them.
2. The plan counts one more pair, 2026-02-13 to 2026-03-21, only because v1 had left it on disk. It is gone too. Before ordering, add an amendment that says whether it is ordered or left out.
   The check "the dry run must say 19" no longer applies: expect 275, or a few more or fewer if the catalogue has changed.
3. Run `serac watch submit-insar` without `--yes`: it sends nothing and says how many jobs it would order.
4. The other inputs (elevation, glacier outlines, Sentinel-2 bands) have to be fetched again as well, about 520 MB for Langtang.
5. **Keep the new crops and the job list this time.** They are not in git, and no DVC remote is set up. Copy them somewhere safe before analysing them (`make dvc-remote` sets a remote).

**What it can give:** a re-analysis of an event that is already known. It is not a prediction, and never a failure date.
