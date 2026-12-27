# Next workflows

Each section can be picked up on its own by somebody who has not seen the earlier work. Updated on 27 December 2026 and
checked against the code and the branches. `docs/HANDOVER.md` has the background and `CLAUDE.md` the rules.

**The shortest way to a first usable result is the runout model: 2, 3, 4, then 5.** Without a runout forecast there is no arrival
time, no alert and no avoided loss. Before them come
the owner's two answers that let 14 and 15 merge (`docs/HANDOVER.md`, "What is still open"). Number 1 was done on 26 December.

| | Workflow | Waits for | Can start now? |
|---|---|---|---|
| 2 | Time the compiled solver and choose the grid | a quiet machine; then the owner picks | yes |
| 3 | Settle which river bed the ensemble may run on | the owner: the licence, then the bed | in part |
| 4 | Meet the launch conditions of the new ensemble, then run it | 2, 3, and four owner decisions | in part |
| 5 | Get the hindcast benchmark ready | a person to draw outlines | in part |
| 6 | Plan the next force inversion (M2) | nobody | yes |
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

## 3. Settle which river bed the ensemble may run on

**Why.** Condition L11 of the plan on 15 refuses even the timing pilot unless the bed, at 60 m *and* at 30 m, has at
most 0.5 million m³ of fill in basins that touch the corridor's edge, and no fill deeper than 10 m within 90 m of the river. Today's bed has 85.6 and
76.3 million m³, and 67.3 and 78.5 m. Neither limit can be excused, and neither may be moved to fit a bed.

**Done:**

- The solver, the terrain and the runner count side outflow apart (ADR-0029), and 14's beds use it.
- 15 counts such beds too, and its plan says how (amendments 11 and 12). No member had been run.
- L11 was measured on all five beds of 14, at both grids. **Only `lower-of-two` meets both limits.** `fill-open` meets neither. `glo-breach`, `multi-source` and `kept-barriers` keep the
  limit at the edge and miss the one in the river.

**What is wrong with the bed that passes** (`reports/runout_bed/RESULTS.md` on 14):

- it fails nine of 14's own rules at 60 m, and one more at 30 m. A channel's size still depends on the grid;
- counted from its own floor, after false ground was taken away, its fill breaks the river limit at both grids. L11 counts from the raw elevation and does not see that;
- it rests on AW3D30 where GLO-30 and SRTM agree with each other. If their ground is kept there, it fails at 30 m.

**What is left, in order:**

1. The owner answers on the AW3D30 licence, and 14 merges, with or without what was made from it.
2. With 14 and 15 in one tree, measure L11 again on each bed. 15's check became stricter after 14 measured: a bed may not leave out any part of the mapped corridor.
   `docs/HANDOVER.md`, "How the branches fit together", says what to change in the script.
3. The owner decides whether `lower-of-two` may carry the ensemble. The answer goes into `owner_decisions.json`, which only the owner writes.
4. If the answer is no, or AW3D30 is refused, the option left is `glo-breach` with longer cuts. Write the amendment to `reports/runout_bed/DESIGN.md` first, and say in it which results had been seen.

**Done when** the owner has named a bed that meets L11 at both grids, and its failed rules are written down.
**Stop if** no bed can pass. Say so to the owner.

## 4. Meet the launch conditions of the new ensemble, then run it

On `feat/m4-forecast-v2` (15). `serac runout launch-v2 --check` lists every condition and runs nothing. On 27 December 2 of 12 held: L7 and L10.
There is no override, and there must not be one.

| Condition | What it needs |
|---|---|
| L2 | **measured, and still refused** (`reports/runout/ARRIVAL_EFFECTS.md`, gap 107). 28 of the 41 missed cases have a number at 60 m cells and 27 at 30 m. More runs of this kind will not give the rest one: the owner or an amendment has to say what evidence is enough for them, and which layer counts for creep at 30 m |
| L4 | the compiled and the plain step compared on at least eight members. The plain step is slow, so plan for hours |
| L6, L9 | the owner's four answers, below. L6 fails because one public estimate, 100 to 200 million m³, lies outside the design's 10 to 160 |
| L11 | workflow 3 |
| L3, L5 | the pilot: `launch-v2 --pilot`. It is refused until everything else holds |
| record, L1, L8 | fill in section 10 of the pre-registration, last, from the commit that will be run |

L2 to L5 go into `launch_evidence.json`; `launch_evidence_template` in `launch.py` gives its form. **`owner_decisions.json` is written by the owner. No
program or agent may write it.** The four questions are: may this bed carry the ensemble (section 3); may the forecast contract gain the chance that the flow arrives at all; do the old overlap and arrival-error gates
stay as conditions for promotion; and what range of release volumes. A new volume range changes the design, so it needs an amendment before launch.

15 is also red on `arrival_interval_coverage` and `each_side_of_the_intervals_is_missed_as_stated`. Both belong to the old surrogate, which it retires. Ask the
owner to accept them by name, or leave it open. Then: `launch-v2` for each block, commit the library's table **before** the verification block runs, and `assemble-v2`.
**Done when** the library passes its verification. A library that fails twice is refused for good. Then take the three `*_solver_version_matches`
names off CI's list, as far as they are met.

## 5. Get the hindcast benchmark ready

**Why.** It is the only test of whether the runout model beats simple laws at places it was not fitted to. `uv run serac benchmark status` says what stops it.

1. **Get the solver past its gates.** They are measured for v0.6.0 (`scripts/runout_benchmark_gates.py`, gap 108), and three still stop every event.
   G8 (energy at a cliff in a narrow diagonal channel) needs a change to the solver. G3 needs a decision in `AMENDMENTS.md` on whether the centre or the
   front of a slab counts. G12 needs the outlines of item 3. After any change to `solver.py` or `solver_kernel.py`, run the script again.
2. **Make the event pack for Langtang.** The five analyses that were missing are written (A36 to A41 of `reports/runout_benchmark/AMENDMENTS.md`), but two of
   them, rule R8 and the friction conditioned on Langtang, need this pack: terrain, a source outline drawn as item 3 asks, the traced path and its four
   transects. If the freeze is made without it, both stay "not evaluated" for good.
3. **Source outlines** for Bondo, Kolka, Aru and Flat Creek, drawn by a person who has seen no model output. An agent that has read model results must not draw them.
4. **Decide whether the top-ups count towards the budget.** The cost is measured on made-up valleys (D18): about 65 core-hours (32 to 128), or 100 with the
   expected top-ups, against 120. With every extra run of the new analyses it is about 168, and the protocol does not say whether those count.
   If `solver.py`, `solver_kernel.py` or `params.py` changes, measure again: `uv run python scripts/runout_benchmark_cost.py measure --work DIR`, then `report --work DIR`
   (about two processor-hours). After a change to the design alone, `report` is enough.
5. A person reviews the rules. Then `serac benchmark shakedown`, `freeze`, `run` and `evaluate`, in that order. `freeze` refuses while the solver gates, a source
   outline or a matching cost record is missing. It does not check the shakedown, the review, or that whoever drew an outline had seen no model output:
   `serac benchmark status` lists all of it.

G8, and every part of the Langtang pack except its outline, can start now.

## 6. Plan the next force inversion (M2)

Config 0.4.0 (`reports/m2/v0.4.0/README.md`) repaired the kernels, but 57 of 744 synthetic cases come out with the direction reversed and nothing notices. Write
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
