# From the owner's answer to the first member

The owner decides in Q3 which river bed may carry the new ensemble. This page lists what follows, who does it and how long it takes. **It answers nothing for the owner, and no bed is accepted.**
An AI agent wrote it on 31 December 2026, and no person has reviewed it. The steps were tried on made-up valleys only. The solver was not run at Langtang.

**In short:** carrying out the answer to Q3 is an hour of work. The first member still has to wait, because four other conditions are not met. Two of them need more answers from the owner (Q4 and Q5).

## Two acts, and one change of code

Nothing runs on a bed until three things name it, and each is committed in git:

| | What | Who |
|---|---|---|
| 1 | an amendment of the plan, `reports/runout_v2/PREREGISTRATION.md` | an agent, after the owner's answer |
| 2 | `IN_FORCE` in `src/serac/models/runout/bed_choice.py`, in the same commit | an agent |
| 3 | the owner's own entry in `owner_decisions.json`, beside the plan | **the owner, and nobody else** |

With one or two of them, the launcher, the timing scripts and the stability run all refuse. There is no option and no environment variable for it. Today's bed is refused in the same way. The program checks that a name and a date are there. **It cannot tell who wrote the file.**

Both beds that meet L11 can be built by name, `lower-of-two` and `patch-breach`, and each is checked against its recorded hash. Any other ground is refused.

## The steps

Times of the solver are estimates, explained below. The others are an agent's guess, unless it says "measured".

| | Step | Who | Time |
|---|---|---|---|
| 1 | Answer Q3: `lower-of-two`, `patch-breach`, or neither. An answer in words is enough to start steps 2 to 4 | owner | |
| 2 | Fetch the elevation data, if they are not there: [the two commands](NEXT_WORKFLOWS.md#before-any-of-them) | agent | minutes, 400 MB |
| 3 | Print the finished amendment, read it, correct the sentence that says what had been seen of outcomes before this choice, if it is no longer true, and put it before "## 12. References" in the plan: `uv run python scripts/runout_bed_runs.py amendment --bed NAME > FILE`. Its number, its date and the hash of the plan before it are filled in. Print it again if the plan changed meanwhile | agent | 15 min |
| 4 | Set `IN_FORCE = "NAME"`, and change the one test that says that today's bed is in force, so that it expects NAME (below). CI runs the whole suite. Commit both with the amendment, and open a pull request. **After this commit the amendment can never be changed** | agent | 30 min, and 10 for CI |
| 5 | Write `owner_decisions.json` and commit it: name, date, the 60 m hash of the bed (`BED_SHA256`) and an answer to each of the other four fields. [The form](NEXT_WORKFLOWS.md#4-meet-the-launch-conditions-of-the-new-ensemble-then-run-it) | **owner** | 10 min |
| 6 | Look at L11: `uv run serac runout launch-v2 --check`. It runs no flow. **L11 is still "NOT MET" here, and the only reason may be that "the launch record" does not name the bed yet**: step 11 does that. The fill must be within its limits at both grids | agent | 2 to 4 min |
| 7 | The stability run, at both grids: `uv run python scripts/runout_bed_runs.py stability --bed NAME --res 60 --work DIR`, then `--res 30`. **The first runs on the bed** with this solver (`lower-of-two` had two short ones with v0.6.0). DIR is a folder outside the repository, here and below. Both flows must say "stable, volume kept"; nothing is committed. If one fails, stop: the bed or the solver has a fault, and no member may run. **No program checks that this step was done** | agent | under 10 min |
| 8 | The timing, for Q4: `uv run python scripts/runout_bed_runs.py timing --bed NAME --work DIR`, then `uv run python scripts/runout_timing_sweep.py report --work DIR`. On a quiet machine | agent | 0.5 to 6 h |
| 9 | Answer Q4 (grid and computing) and Q5 (evidence for L2). An answer that changes the plan needs its own amendment | **owner** | |
| 10 | Compare the two steps of the solver, for L4: `uv run python scripts/runout_kernel_check.py measure --work DIR`, then `report` | agent | hours, not measured |
| 11 | Write the evidence for L2 and L4 into `launch_evidence.json` ([how](#the-evidence)), and fill in section 10 of the plan ([how](#filling-in-section-10)). Commit both. **From here on no file under `src/` may change** | agent | 1 h |
| 12 | The pilot, eight members: `uv run serac runout launch-v2 --pilot`. Then `uv run serac runout record-pilot-v2`, which writes its rows into `launch_evidence.json` and prints the line for "Timing pilot" in section 10. Put that line in, and commit both. This gives L3 and L5 | agent | about 1 h on a busy laptop at 60 m (measured on a made-up valley) |
| 13 | When `launch-v2 --check` says that all twelve hold (the plan's record, and L1 to L11): `uv run serac runout launch-v2`. Without `--block` it runs the library. **Start it again when it ends:** if too few members arrived somewhere, the plan makes the library larger, and only the next start sees that. Go on when a start runs nothing new | agent | see below |
| 14 | The library: `uv run serac runout assemble-v2`. Put the sha256 of `library.parquet` into the row "Library outcome table" of section 10, and commit it with the files that the command wrote into `reports/runout_v2/` (`library.json`, `library.parquet`). **The verification block is refused until this is committed** | agent | 10 min |
| 15 | The other blocks, one after another: `launch-v2 --block` with `grid30`, `bed_alt`, `no_entrainment`, `half_cfl`, `dry_5mm`, `repeat`, and then `verification`. For example `uv run serac runout launch-v2 --block grid30`. A block is done when it says "N of N members". Nothing is committed in between, and no file under `src/` may change | agent | see below |
| 16 | `assemble-v2` again. It adds the paired blocks to the library and writes the calibration report and the reference forecast. Commit all it wrote into `reports/runout_v2/` | agent | 10 min |
| 17 | `uv run serac runout validate`. It says whether the library passes its verification. If G-ver, G-cov or G-twin fails, run the second block once, `launch-v2 --block verification2`, and do steps 16 and 17 again. **A library that fails twice is refused for good** | agent | 5 min |
| 18 | Count test A of amendment 18, **once** ([workflow 4](NEXT_WORKFLOWS.md#4-meet-the-launch-conditions-of-the-new-ensemble-then-run-it)). No command does it (gap 234). `judge(Path("reports/runout_v2"))` in `src/serac/models/runout/class_trial.py` does, and stores its outcome beside the library. Commit that file. It refuses while a second verification block could still change the outcome | agent | 10 min |

Step 12 is the first member. Steps 14 to 18 were missing here until 1 January 2027. Step 5 may also come before step 4, but it counts only once the code builds that bed.

**A forecast of this ensemble may not feed an alert or a loss.** `serac alerting cap` and `serac cascade avoided-loss` both refuse it, and that is meant.

**If the owner answers "neither":** change nothing. Today's bed stays in force and refused.

**Tests that step 4 has to change:** `test_todays_bed_is_in_force_and_refused_in_this_repository` in `tests/unit/models/test_runout_bed_choice.py`. Tried on 31 December 2026 on a scratch copy of the code with `patch-breach`, with ten test files of the ensemble and not the whole suite: no other test there has to change.

## The evidence

`launch_evidence.json` does not exist at first. Write its empty form into `reports/runout_v2/` with:

```bash
uv run python -c "import json; from serac.models.runout.launch import launch_evidence_template as t; print(json.dumps(t(), indent=2))" > reports/runout_v2/launch_evidence.json
```

| Field | What goes in |
|---|---|
| `solver_version`, `solver_source_sha256` | the values that the command of the next section prints. Without them L2 to L5 all fail |
| `solver_verification` | the four 60 m numbers under `criteria` in `reports/runout/arrival_effects_v0.7.0.json`. To pass: creep below 1 cell, mass error at most 1e-9, speed ratio at least 0.95, and any number for the diagonal loss |
| `missed_criteria_effect_on_arrival` | `{"case": effect}` for each case that the solver misses, from the same file. Fourteen have no number yet, and L2 fails until the owner has answered Q5 |
| `kernel_against_solver` | the eight rows that `runout_kernel_check.py report` wrote |
| `pilot` | leave it. `record-pilot-v2` writes it in step 12 |

## Filling in section 10

Every value goes between backticks. Print the values with:

```bash
uv run python -c "
from serac.models.runout.bed_choice import BED_SHA256
from serac.models.runout.design_v2 import design_hash
from serac.models.runout.launch import statistics_source_sha256
from serac.models.runout.library import solver_source_sha256
from serac.models.runout.params import SOLVER_VERSION
from serac.models.runout.preregistration import PREREGISTRATION_SHA256
print('SOLVER_VERSION', SOLVER_VERSION); print('Solver source', solver_source_sha256())
print('Forecast statistics', statistics_source_sha256()); print('This file', PREREGISTRATION_SHA256)
print('Design, library', design_hash('library')); print('Design, verification', design_hash('verification'))
print('Corridor elevation', BED_SHA256)"
```

"Launch commit" is the commit before this one (`git rev-parse HEAD`). Two rows stay empty at first: "Timing pilot" (step 12) and "Library outcome table" (step 14).

The row "v0.4 verification criteria missed" takes `none`, or the same cases and numbers as `missed_criteria_effect_on_arrival`, written as `case=0.012, other-case=0.3`. "Launch date (UTC)" is the day on which you fill it in.
A row that was filled in wrongly may be corrected in a later commit. **Only "Library outcome table" may never change.**

## When something breaks

- **A stopped or killed run:** start the same command again. Finished members are kept. The one that was running starts again from its beginning.
- **"another launcher is at work":** only one may run, for all blocks together. The lock goes when its process ends.
- **"may not be written to", or too little disk:** nothing was run. Mend it and start again.
- **"is changed since it was stored":** the member is not used and nothing is deleted. Find out why. Then move its folder (`data/interim/runout_v2/v0.7.0/BLOCK/MEMBER`) out of the repository.
- The budget counts finished members only. Time spent on a killed member is not in it.

## What still stops the first member

The four other conditions are L2 to L5. The table also lists L9, which step 5 meets, and Q4, which is a question and not a condition.

| | What is missing | Who |
|---|---|---|
| L2 | 14 of the 38 test cases that the solver misses have no measured effect at 60 m. More runs will not give one | owner, Q5 |
| L3 | the pilot has to show where a release enters the river | agent, step 12 |
| L4 | the fast and the plain step were never compared on a full member. The evidence has to be of the bed in force: the report names its bed, but the launcher does not check it (gap 258) | agent, step 10 |
| L5 | the pilot has to project at most 40 core-hours and 512 MB | agent, step 12, and owner, Q4, if it projects more |
| L9 | the owner's entry: two questions beside the volume range and the bed | owner |
| Q4 | the grid. 60 m is registered; 30 m needs an amendment and breaks both limits | owner |

## Time and disk

From `uv run python scripts/runout_bed_runs.py estimate`. **Nothing of this was measured on either bed.** All 884 registered runs, one process:

| Bed | Main grid | Cells | Core-hours: low, central, high | MB |
|---|---|---|---|---|
| today's | 60 m | 900,096 | 13, 33, 73 | 165 to 389 |
| either candidate | 60 m | 1,203,579 | 13, 35, 98 | 165 to 520 |
| today's | 30 m | 3,572,040 | 83, 264, 633 | 578 to 1,291 |
| either candidate | 30 m | 4,812,210 | 83, 282, 854 | 578 to 1,739 |

- **So at 60 m the plan's stop at 40 core-hours may or may not hold, and at 30 m it does not.** Q4 gives 60 to 75 hours for 60 m: it scales one member (friction 0.05) on the corridor to all. That lies in the range.
- **The table is too low** (1 January 2027). Its members stop when the flow rests, and the registered ones do not. Timed as registered on the same made-up valley, all 884 runs take about 94 core-hours at 60 m and 640 at 30 m on a busy laptop, and about two thirds of that on a quiet one ([`CELL_SIZE.md`](../reports/runout/CELL_SIZE.md), gap 267).
- **Seconds of a member**, on today's grid: 40, 96 and 209 at 60 m, and 345, 1,100 and 2,644 at 30 m. They are from a made-up valley of Langtang's size with solver v0.7.0 (`reports/runout_benchmark/cost_v0.7.0.json`). The 209 is not. The valley gives 184 there. One member of four hours on
  the corridor with v0.6.0, times 1.5 for six hours and 1.35 for the newer solver, gives more, so the larger figure is used. Members with very low friction may cost more than that.
- **The larger grid.** A candidate has 1.34 times (30 m: 1.35) the cells, because it needs the whole area and not the window that today's bed is cropped to. Low: no dearer, because the solver steps only round the water.
  Central: the recorder alone is dearer, a fifth of a step, timed on a made-up valley on a busy machine. High: everything is dearer in proportion.
- **Disk.** Low is the average member of the v0 ensemble, 168 kB, and four times that at 30 m. High is the plan's upper figure times the cells. On a made-up valley a grid twice as large made a member less than 15 % larger.
- **Memory.** Building a candidate took up to 2.1 GB at 60 m and 3.4 GB at 30 m, and 18 to 33 s (measured). Today's bed took 0.5 and 0.9 GB. So run one process at a time on a machine with 8 GB.
