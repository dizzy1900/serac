# Next workflows

Each section can be picked up on its own by somebody who has not seen the earlier work. Updated on 1 January 2027; what agents are at work on right now is in `docs/HANDOVER.md`, "At work".
Solver v0.7.0 was accepted on 31 December 2026 (pull request 40); numbers of v0.6.0 are marked as such. `docs/HANDOVER.md` has the background and `CLAUDE.md` the rules.

**The shortest way to a first usable result of a model is the runout model: 2, 3, 4, then 5.** Without a runout forecast there is no arrival
time, no alert and no avoided loss. Number 1 was done on 26 December.
Numbers such as 14 and 15 in the text are merged pull requests. `docs/HANDOVER.md` lists the open ones.

| | Workflow | Waits for | Can start now? |
|---|---|---|---|
| 2 | Time the compiled solver and choose the grid | the choice of bed (3), because a new one starts it again; a quiet machine. The solver is settled | not usefully |
| 3 | Settle which river bed the ensemble may run on | more evidence, by the owner's answer of 1 January 2027 (Q3); then the owner | the search is done (`docs/BED_EVIDENCE.md`): the next step is an Earthdata account, which only the owner can make |
| 4 | Meet the launch conditions of the new ensemble, then run it | 2, 3, and four owner decisions | no |
| 5 | Get the hindcast benchmark ready | a person to draw outlines, and a specialist: nobody is asked for now (Q1, Q9) | no: what an agent could do is done |
| 6 | Build and test the next force inversion (M2) | the owner: a new plan is proposed, and advises not to run it | no |
| 7 | Run the corrected slope watch (M3) | the owner: 275 jobs and 11.7 GB | no |

**Once the work of 1 January 2027 has landed**, an agent can take these without the owner: the same three measured flows in r.avaflow, if the owner says yes to Q23 and its image is built again;
the trial of the whole chain for four days, from 7 January ([how to start it](CHAIN_TRIAL_START.md)); and the finer elevation data, as soon as the owner has made an Earthdata account ([two commands](BED_EVIDENCE.md)).

Later, and nothing waits for them: a third detector plan, which waits for three live stations within 200 km of one Himalayan valley, or a choice to test elsewhere first (`docs/DETECTOR_OPTIONS.md`, `docs/DETECTOR_STATIONS.md`), and
part 1 of L0 (ADR-0023).

## Another order of work: by lives

[`docs/STATE_OF_THE_ART.md`](STATE_OF_THE_ART.md#what-to-do-ranked) compares serac with systems that really run and ranks work by lives, then by proof. **It is an AI agent's advice and not a decision: the owner has not chosen from it.** First steps, and what each waits for:

| | Work | First step | Who can take it |
|---|---|---|---|
| 1 | An alarm in one valley | put the questions of [`docs/VALLEY_ALARM.md`](VALLEY_ALARM.md) to the operator of the gauges on the Seti Khola | the owner. The desk study is **done**; it says when not to build one |
| 2 | What a message says, and where people go | put the questions of [`docs/WARNING_MESSAGE.md`](WARNING_MESSAGE.md) to one authority or municipality in Nepal | the owner. The desk study is **done** |
| 3 | Time bands from past events for that valley | a person checks the table in [`docs/VALLEY_ALARM.md`](VALLEY_ALARM.md), section 4 | **done** for the Seti Khola, up to 25 km. Not for planning, and not for Langtang's valley |
| 4 | A specialist's review and the source outlines, then the benchmark | none for now | nobody. The owner's answers of 31 December 2026: no reviewer (Q1) and nobody for the outlines (Q9), **for now**. The benchmark stands still |
| 5 | r.avaflow as a second model | follow [the plan](../reports/ravaflow_comparison/PREREGISTRATION.md), which was **registered** on 31 December 2026; its grids, its reader and the programs that start both solvers are done, and [the steps](../reports/ravaflow_comparison/HOWTO.md) are written | run in pull request 64, by the registered plan, and ended as "comparison not done" ([what came out](../reports/ravaflow_comparison/README.md)). r.avaflow is under the GPL: a separate program, no code copied. **Its r.avaflow runs fail by volume because the plan's rim lies where r.avaflow computes nothing** ([what was found](../reports/ravaflow_comparison/VOLUME_RESULT.md), gaps 281 to 283): the owner decides whether the drafted amendment with a wider rim is made (Q23), before more is computed |
| 6 | Live stations near one valley | send the letter in `docs/DETECTOR_STATIONS.md` | the owner (Q18) |
| 7 | A list of exposed places under hanging ice | check whether the outlines of the Alaknanda study are open | an agent, once 1 has named the valley; building L0 is the owner's (Q19) |
| 8 | A better dam-breach relation | score three relations on dams outside all three fits | whoever has access to both newer papers. It needs the ensemble to feed it |

**After 7 January 2027:** try the unattended live feed at real servers, by the written trial in [`docs/UNATTENDED_FEED.md`](UNATTENDED_FEED.md) (gap 274). It takes four days on a Linux computer, which somebody has to provide, and it must wait until the week of measurement has ended. It needs nothing from the workflows above. `scripts/chain_trial.sh` runs feed, detector stage and alert stage together for those four days, kills each once and judges by [`docs/CHAIN_TRIAL.md`](CHAIN_TRIAL.md) (gaps 284, 300 to 302).

**The owner:** whether the operator and the public are told when the system is blind ([ADR-0044](adr/ADR-0044-who-is-told-that-the-system-is-blind.md), proposed).

## Before any of them

- Set up as in `docs/HANDOVER.md`, "How to resume". Run `uv sync --all-extras` again in an old checkout: the solver needs Numba since 28.
- Work on a branch and open a pull request. Merge with a merge commit only.
- The corridor elevation file is not in git, and workflows 2 to 4 need it. This fetches it (13 MB, free, no account):

  ```bash
  uv run serac ingest dem --aoi lhende-khola-trishuli --bbox 84.9280486,27.7609171,85.5605864,28.3711058 --buffer-m 1000 --yes
  ```

  Its sha256 must be `c00e9032e81ea932b6b6a46a519f7b7da0399b8e559905435c486d9e879fddc3`. The box gives the recorded window exactly;
  the download itself was not repeated. The command adds a ledger row, which is right on a new machine.
- The river beds of workflow 3 also need 24 tiles of AW3D30, SRTM and GLO-30's own quality layers (380 MB, free, no account). This puts them where the
  ledger says and checks each hash. Without `--yes` it only says what it would do. The addresses answered on 27 December with the recorded sizes:

  ```bash
  uv run python scripts/fetch_ledgered.py data/raw/dem_aw3d30 data/raw/dem_srtm_gl1 data/raw/dem_glo30_aux --yes
  ```

- The same script fetches any other raw file whose ledger URL is the file itself: give it the folder under `data/raw/`. A row whose URL is a query, an archive or a whole tile fails
  the hash check, and nothing is kept.
- Never read an arrival time or a reach at Langtang while choosing a grid, a bed or a parameter. The plans were registered on that promise.

## 2. Time the compiled solver and choose the grid

**Why.** The registered plan (`reports/runout_v2/PREREGISTRATION.md`) runs its 640 main members at 60 m and only 32 at 30 m. At 60 m, flow over drops arrives 7 to 46 % early in tests, on seven beds with the grid at four places on each,
against an independent scheme; at 30 m, 4 to 22 %. But the plan stops at 40 core-hours.

1. **A bed has to be accepted first** (workflow 3). Every command of this plan that runs the solver on the corridor refuses until then, and so do the older cost reports, `scripts/runout_compiled_report.py` among them.
2. What is on record is one member with one friction, for four simulated hours with v0.6.0 (`reports/runout/compiled_v0.6.0.json`), and without the recorder that every member of the ensemble carries. So, on a machine doing nothing else, time five library
   members across the plan's range of friction, each to the plan's six hours, at both grids, one at a time:

   ```bash
   uv run python scripts/runout_bed_runs.py timing --bed NAME --work DIR
   ```

   `DIR` is a folder outside the repository. Stop it at any time: the same command goes on where it was, and `--minutes 60` starts no further run after an hour. It keeps
   processor time, steps and the load of the machine, never an arrival or a reach, and says so when the machine was busy. Expect some hours. After a change to the solver or the bed
   it times everything again.
3. Project the whole design, every block and not only the 640, and put 30 m, 60 m and the two mixes (low or high friction at 30 m) before the owner:

   ```bash
   uv run python scripts/runout_timing_sweep.py report --work DIR
   ```

   Until then there is an estimate for each bed and grid: `uv run python scripts/runout_bed_runs.py estimate`, explained in [`docs/FROM_ANSWER_TO_RUN.md`](FROM_ANSWER_TO_RUN.md#time-and-disk).
   The report writes `timing_sweep_v<solver version>.json` into `reports/runout/`, with each plan against the stop at 40 core-hours, and the share of the members that could run at 30 m within it.
   It also sets the plan's own figures for storage against its cap of 512 MB: every plan with main members at 30 m is above it, unless the pilot finds smaller members than the plan assumes.
   The design has **884 runs**: section 5.5 of the plan says 852, and amendment 1 added the 32 of `bed_alt`. What may be added later, a larger library or a second verification block, is listed apart.

**What is known:** with solver v0.6.0 **four** simulated hours of one member took 984 s at 30 m and 103 s at 60 m, on a busy laptop. For 640 members of four hours that is about 175 and 18 core-hours.
**The plan runs six hours**, so its library costs more: about 262 and 28 if each further hour costs the same as the first four did on average, which nobody has measured. The other 244 runs come on top.
A step of v0.7.0 took 1.3 to 1.4 times as long on a made-up valley (ADR-0030), and no corridor member has been timed with it, so expect more than these figures.
**Measured on 1 January 2027, on a made-up valley with the size of the corridor** ([`CELL_SIZE.md`](../reports/runout/CELL_SIZE.md), ADR-0041, proposed): about 94 core-hours as registered, 640 with everything at 30 m, 5,600 at 15 m, on a busy laptop (a quiet one: about two thirds).
These figures replace the scaled ones above. 60 m missed the plan's limit for arrivals on made-up beds with 30 m data, 30 m is at it, and finer cells gained nothing on such data unless the ground between the heights is drawn by a curve, which fails beside high walls (gap 268). The corridor itself is still not timed. A job file for rented machines is in `infra/jobs/runout-ensemble-v2.yaml`.
**Done when** the owner has chosen. Changing the main grid from 60 m changes the design: write an amendment to it first, which is allowed because no member has run.
Rented compute costs money, so ask.

## 3. Settle which river bed the ensemble may run on

**Why.** Condition L11 of the plan refuses even the timing pilot unless the bed, at 60 m *and* at 30 m, has at
most 0.5 million m³ of fill in basins that touch the corridor's edge, and no fill deeper than 10 m within 90 m of the river. Today's bed has 85.6 and
76.3 million m³, and 67.3 and 78.5 m. Neither limit can be excused, and neither may be moved to fit a bed.

**Done:**

- The solver, the terrain and the runner count side outflow apart (ADR-0029), and the river beds use it.
- The new ensemble counts such beds too, and its plan says how (amendments 11 to 13). No member had been run.
- L11 was measured on all six beds, at both grids, with the stricter rules of amendment 12 (`reports/runout_bed/l11.json`). **`lower-of-two` and, since 31 December, `patch-breach` meet both limits.** `fill-open` meets neither. `glo-breach`, `multi-source` and `kept-barriers` keep the
  limit at the edge and miss the one in the river.

- Option B of Q3 is carried out: `patch-breach`, which is `glo-breach` with longer cuts through ground that GLO-30 patched (Amendment 4 of the design, section 13 of the results).

- Option C of Q3 is carried out as far as it goes without an account: satellite levels from before 26 August 2026 were compared with every bed, by rules written first (`docs/RIVER_LEVELS.md`, `reports/river_levels/RESULTS.md`). **R3a is evaluated and no bed passes it at both grids, so no bed is recommended.**
  `patch-breach` fails at both; `lower-of-two` fails at 60 m by one place in 89 and passes at 30 m. Where the two differ most, km 12.3 to 14.2, a laser found the floor 32 to 68 m below `patch-breach` on three days. No person has reviewed this.

**What is wrong with `lower-of-two`** (`reports/runout_bed/RESULTS.md`):

- it fails nine of its own rules at 60 m, and one more at 30 m (at 30 m alone: seven). A channel's size still depends on the grid;
- counted from its own floor, after false ground was taken away, its fill breaks the river limit at both grids. L11 counts from the raw elevation and does not see that;
- it cuts the river ground by up to 204 m at 60 m and 222 m at 30 m;
- it rests on AW3D30 where GLO-30 and SRTM agree with each other. If their ground is kept there, it fails at 30 m.

**What is wrong with `patch-breach`:**

- it fails nine of its own rules at 60 m, and one more at 30 m (at 30 m alone: four), among them the old limits on the length and depth of a cut. A channel's size depends on the grid as much as before;
- a pass of L11 was expected and is weak evidence;
- it runs at the level of pits that are too deep, and cuts 61 cells at 30 m that all three sources show. With patches spared that SRTM agrees with, it fails L11 at 30 m;
- the solver has never run on it, and on `lower-of-two` only twice, for 300 s at 60 m with v0.6.0. **That check needs the owner's acceptance of the bed**, because it is a run on the corridor: `scripts/runout_bed_runs.py stability --bed NAME`, 300 simulated seconds twice, no arrival reported. It refuses before.

**What is left, in order:**

1. On 1 January 2027 the owner answered: wait for more evidence. It was looked for: NASA's 8 m models need an account ([`docs/BED_EVIDENCE.md`](BED_EVIDENCE.md)), which the owner makes or not. Then the owner decides whether `lower-of-two` or `patch-breach` may carry the ensemble. The answer is written down in step 2 of workflow 4, once the code builds that bed.
2. If yes, follow [`docs/FROM_ANSWER_TO_RUN.md`](FROM_ANSWER_TO_RUN.md). The launcher can build both beds by name and checks their hashes, and the amendment for each is drafted in `reports/runout_v2/drafts/`.
   The amendment and the constant `IN_FORCE` in `src/serac/models/runout/bed_choice.py` go into one commit. The owner's entry in `owner_decisions.json` is a second act. With one or two of the three, nothing runs.
3. If neither, what is left of option C: more laser crossings and GEDI with an Earthdata account, levels from the hydropower operators, or a survey (gaps 244 to 248). Do not adjust either bed until it passes more rules or fits the levels: both designs say that they get one attempt.

**Done when** the owner has named a bed that meets L11 at both grids, and its failed rules are written down.
**Stop if** no bed can pass. Say so to the owner.

## 4. Meet the launch conditions of the new ensemble, then run it

`serac runout launch-v2 --check` lists every condition and runs nothing. On 27 December 2 of 12 held: L7 and L10.
There is no override, and there must not be one.

| Condition | What it needs |
|---|---|
| L2 | **measured, and still refused** (`reports/runout/ARRIVAL_EFFECTS.md`, gap 107). 24 of the 38 missed cases have a number at 60 m cells and 22 at 30 m. More runs of this kind will not give the rest one: the owner or an amendment has to say what evidence is enough for them, and which layer counts for creep at 30 m. What can be shown about them on made-up beds is in `reports/runout/L2_EVIDENCE.md` (gaps 252 to 254), with a draft of a changed rule in ADR-0038, proposed; neither is an answer to Q5, and two of the three written arguments could not be given. Whether the solver can be mended of those faults was tried on made-up beds (`reports/runout/SOLVER_MEND.md`, ADR-0040, proposed; gaps 262 to 266): nothing tried mends any of them at 60 or 30 m cells, pools and drops lie in the cell size and the slab at least in how a bed is made, no solver version came of it, and the one mend with evidence behind it, a fall's speed by its energy, is not built. The four numbers of `solver_verification` are measured too, under `criteria` in `reports/runout/arrival_effects_v0.7.0.json`: copy the 60 m values, because the main block runs at 60 m |
| L4 | the compiled and the plain step compared on at least eight members, with the two commands below. Not measured yet. The plain step is slow, so plan for hours |
| L6, L9 | the owner's four answers, below. L6 holds since 31 December: the owner chose 10 to 200 million m³ (Q6), and the two public estimates outside it are named as left out |
| L11 | workflow 3 |
| L3, L5 | the pilot: `launch-v2 --pilot`. It is refused until **everything else** holds, the launch record included |
| record, L1, L8 | section 10 of the pre-registration, filled in **before the pilot**, from the commit that will be run |

**The order that works.** All these files are in `reports/runout_v2/`, and each has to be committed.

1. Write what L2 and L4 need into `launch_evidence.json`. No command writes that file: `launch_evidence_template` in `launch.py` gives its form. For L4, once the solver, the grid and the bed are settled:

   ```bash
   uv run python scripts/runout_kernel_check.py measure --work DIR
   uv run python scripts/runout_kernel_check.py report --work DIR
   ```

   The first runs library members 0 to 7 with both steps, on the launcher's own bed, grid and horizon. Stopped, it loses only the member it was on; the same command goes on, and `--minutes 60` works here too.
   The second writes `kernel_check_v<solver version>.json` into `reports/runout/`. Copy the three entries of its `launch_evidence` by hand. Only differences are kept, never an arrival or a reach.
2. The owner answers the four questions in `owner_decisions.json`, below, after the code builds the chosen bed.
3. Fill in section 10, all but two rows: the timing pilot and the library's hash. The L2 row repeats the numbers of `launch_evidence.json`. The row "Corridor elevation model sha256"
   takes the hash of the 60 m **bed** (`BED_SHA256`), not of the elevation file. After this no file under `src/` may change.
4. Run the pilot: `serac runout launch-v2 --pilot`, eight members. Then `serac runout record-pilot-v2` writes what it measured into `launch_evidence.json` (L3, L5) and prints the value for the timing row. On a bed of a candidate's size it will project more than the 40 core-hours that L5 allows (gap 309), so Q4 comes first.
5. `serac runout launch-v2 --check` must now say that all twelve hold.

**`owner_decisions.json` is written by the owner. No program or agent may write it.** Its form, with every answer left open:

```json
{
  "decided_by": null,
  "decided_on": null,
  "contract_change_accepted": null,
  "iou_and_mae_stay_promotion_criteria": null,
  "release_volume_m3": null,
  "bed": {"sha256": null, "may_carry_the_ensemble": null}
}
```

- `decided_by` is a name, and `decided_on` a date such as `2027-01-15`.
- `contract_change_accepted`: may the forecast contract gain the chance that the flow arrives at all? `true` or `false`. The owner said yes on 31 December and the field is built, but this file still needs the owner's own entry.
- `iou_and_mae_stay_promotion_criteria`: do the old overlap and arrival-error gates stay as conditions for promotion? `true` or `false`.
- `release_volume_m3`: the lowest and highest volume, as `[low, high]`. It must equal the range in the design, now 10 to 200 million m³ (`[1.0e7, 2.0e8]`), as the owner chose. Another range changes the design, so it needs an
  amendment first.
- `bed`: may this bed carry the ensemble (section 3)? The hash must be `BED_SHA256` in `bed_choice.py`, that of the 60 m bed in force, so an answer about another bed does not count.

Then: `launch-v2` for each block, commit the library's table **before** the verification block runs, and `assemble-v2`.
Then count **test A** of amendment 18, once: do the bounds of the four volume classes hold, and are the classes needed? The code is `judge` in `src/serac/models/runout/class_trial.py`; nothing calls it, and it runs once, after the calibration report (gap 234).
**Done when** the library passes its verification. A library that fails twice is refused for good. Then take the three `*_solver_version_matches`
names off CI's list, as far as they are met.

## 5. Get the hindcast benchmark ready

**Why.** It is the only test of whether the runout model beats simple laws at places it was not fitted to. `uv run serac benchmark status` says what stops it.

1. **Get the solver past its gates.** They are measured for v0.7.0 (`scripts/runout_benchmark_gates.py`, gap 108), and three still stop every event.
   G8 (energy at a cliff) is left in one flow only, fast water in a channel that steps up a row every six columns. It comes from `cos(theta)` in the equations and not from the corners (ADR-0030). G3 needs a decision in `AMENDMENTS.md` on whether the centre or the
   front of a slab counts. G12 needs the outlines of item 3. Two more do not stop a freeze, but make it count events as misses: G5 (speed in a channel oblique to the
   grid; its number holds, and four expected failures behind it still count) for Chamoli and Kolka, and G9 (run-up on a slope) for Blatten. So settle them before the freeze. After any change to `solver.py` or `solver_kernel.py`, run the script again.
   **A gate can hold and a valley still be wrong**: V-shaped valleys that cross the grid are far too slow (gap 109), and no condition looks at them.
2. **Finish the event pack for Langtang.** Terrain, traced path and the four transects are there (C17 of `reports/runout_benchmark/AMENDMENTS.md`). Only the source
   outline of item 3 is missing. If the freeze is made without it, rule R8 and the friction conditioned on Langtang stay "not evaluated" for good.
3. **Source outlines** for Bondo, Kolka, Aru, Flat Creek and Langtang, drawn by a person who has seen no model output. An agent that has read model results must not draw them.
   **The owner's answer of 31 December 2026 is "nobody, for now" (Q9).** So items 4 to 6 wait, and nobody freezes the rules without asking the owner again.
   Give that person `docs/SOURCE_OUTLINES.md` as a file and nothing else. A link leads to the project's front page, which states model results.
4. **Decide whether the top-ups count towards the budget** (the owner, Q12 of `docs/OWNER_DECISIONS.md`). On made-up valleys the measured cost with solver v0.7.0 is 74 core-hours
   (36 to 149) against 120, and 115 (56 to 218) with the expected top-ups, so the cost does not stop `freeze`. With all those of the new analyses it is 195. The protocol does not say whether top-ups count.
   This is the second timing, on a quiet machine (D22); the first gave 145 on a busy one (D20). For v0.6.0 it was 65, or 100 with the top-ups.
   If `solver.py`, `solver_kernel.py` or `params.py` changes, measure again: `uv run python scripts/runout_benchmark_cost.py measure --work DIR`, then `report --work DIR`
   (about three processor-hours). After a change to the design alone, `report` is enough.
5. **Fetch what the packs leave out.** Some inputs are not in git because of their licences: `serac benchmark fetch-terrain kolka-karmadon-2002` for Kolka, and for
   Chamoli the Zenodo record named in `data/benchmark/runout/README.md`, then `scripts/build_benchmark_terrain.py chamoli DIR`.
6. A person reviews the rules. Then `serac benchmark shakedown`, `freeze`, `run` and `evaluate`, in that order. `freeze` refuses while the solver gates, a source
   outline or a matching cost record is missing. It does not check the shakedown, the review, or that whoever drew an outline had seen no model output:
   `serac benchmark status` lists all of it.

Pull request 40 (solver v0.7.0, merged) worked on G8 and G5: do not start that work again. It mends most of both, and neither condition is met.

Whether steep valley sides should weaken the drive was asked on 1 January 2027 (ADR-0042, proposed; gaps 271 to 273): in a filled valley they should not, and v0.7.0 lets them: the drive is up to 25 % low where the flow is several cells wide or crosses the grid, and arrivals move by 0 to 12 % at 60 and 30 m cells (14 % at 5 m). Do not change the factor on gravity without the friction on a side, which is open (gap 273). The exact cases are a program now: `scripts/runout_side_slope.py`.

## 6. Build and test the next force inversion (M2)

Config 0.4.0 (`reports/m2/v0.4.0/README.md`) reported some slides backwards. Why is mostly known (`reports/m2/v0.5.0/README.md`), but no test found so far tells a reversed slide from a right one safely
(`reports/m2/v0.6.0/README.md`). So the next config, 0.6.0, gives a force and a mass and **no direction**. Its plan is `reports/m2/PREREGISTRATION_v06.md`, with ADR-0033 (Proposed). The plan of 0.5.0 is withdrawn: do not follow it.

- **Do not run this plan as it stands.** Its mass rule is judged on slides already seen, and fails there at Lamplugh (8 to 10 against a limit of 3), so new records cannot save it. A study of 30 December (`reports/m2/mass/README.md`, pull request [47](https://github.com/dizzy1900/serac/pull/47)) says why and proposes another mass, from the largest momentum and the height fallen.
  An independent review confirmed its numbers and corrected its claims (section 6 there).
- **The new plan is written: `reports/m2/PREREGISTRATION_v07.md`, a proposal for config 0.7.0.** It is not registered, and nothing in it has been run. It answers the ten points of ADR-0034, and **it advises not to run it and to give M2 no mass**: the mass needs a height fallen that nobody has in the first days, the runout model needs
  a volume and not a mass, and the plan very probably fails its own test on slow slumps. M2 then rests, and its force stays untested. Pull request [50](https://github.com/dizzy1900/serac/pull/50) holds the review.
- If the owner wants the mass tried all the same: its part 1 only, which opens no held-out record. Start with its section 10. It needs somebody named who gives the fall.
- **Ask the owner before running any plan** (Q14). The likeliest result of the 0.6.0 one is a force without a mass, and publishing that needs a contract change.
- If the owner wants the 0.6.0 plan run in spite of the advice against it, follow it as it stands, from step 2 of its section 9. Do not edit it: only a dated amendment that makes serac refuse more is allowed. Do not open Langtang, Blatten or the ten validation events.
- **Still to write:** the config block, the weights, test R7, the wider intervals, the fixed warning in `notes`, `acceptance_v06.py`, and scripts to fetch the new noise and earthquake records and to drop windows that hold a catalogued landslide.
- `scripts/diagnose_lfh_v05.py` has the weights in a quick form that solves on a 5 s basis at a fixed place, and `scripts/diagnose_lfh_v06.py` has the synthetic slides. Neither is the implementation.
- **Inputs, not in git.** All are public and need no account. These commands fetch what 0.4.0 used and open only the four development events. The records of the new plan come on top, about 280 MB:

  ```bash
  uv run python scripts/run_lfh_acceptance.py greens
  uv run python scripts/fetch_lfh_records.py raw pre week quakes
  uv run python scripts/fetch_lfh_noise_v04.py
  ```

- **Do not run `serac lfh greens plan` or `greens build` without `--target`.** They go through every event, Langtang and Blatten included. Without `--cache data/interim/greens`,
  `build` also downloads into the committed fixtures.
- `quakes` rewrites the committed `data/references/lfh_null_windows.json`: check `git diff` afterwards. It is not confirmed that the first command covers the made-up network
  of 0.4.0. If a Green's function is missing, the run stops and says so.

## 7. Run the corrected slope watch (M3)

**The first run's satellite files are lost.** The owner confirmed on 26 December 2026 that there is no backup of v1's crops or of its job list. So Langtang needs
**275 satellite jobs and about 11.7 GB of downloads**, not the 19 jobs and 0.8 GB that `reports/watch/PREREGISTRATION_v2.md` hoped for. The plan foresaw this and allows ordering
all of them again. Chamoli needs 267 jobs and 11 to 13 GB, so the two now cost about the same.

1. **Ask the owner first.** It is above the 5 GB limit, and it has not been approved. It needs a free NASA Earthdata login (`docs/CREDENTIALS.md`), and each job uses one HyP3 credit:
   check that the account's allowance covers them.
2. The plan counts one more pair, 2026-02-13 to 2026-03-21, only because v1 had left it on disk. It is gone too. Before ordering, add an amendment that says whether it is ordered or left out.
   The check "the dry run must say 19" no longer applies: expect 275, or a few more or fewer if the catalogue has changed.
3. See what would be ordered. The first three commands fetch or make what the last one reads. Only `submit-insar --yes` orders anything:

   ```bash
   uv run serac ingest dem --aoi lhende-khola-trishuli --bbox 84.9280486,27.7609171,85.5605864,28.3711058 --buffer-m 2000 --yes
   uv run serac watch select-track --aoi lhende-khola-trishuli --from 2022-01-01 --to 2026-08-26 --online
   uv run serac watch plan-network --aoi lhende-khola-trishuli --from 2022-01-01 --to 2026-08-26
   uv run serac watch submit-insar --aoi lhende-khola-trishuli
   ```

   This elevation crop is not the one of workflows 2 to 4: its sha256 must be `6d3bdb40f5c6727ffba4fa1037ef45dcfab5ebb56fd8a97e7b81bc1bf0123248`, and the slope watch refuses any
   other. The first three have not been run again since the first run's files were lost. `select-track` writes a new
   file, `reports/watch/v2/track_selection_lhende-khola-trishuli.json`, which `plan-network` reads. The committed one a level up is the first run's.
   For Chamoli use `--aoi chamoli-rishiganga`, from 2016-01-01 to 2021-02-07.
4. The other inputs (elevation, glacier outlines, Sentinel-2 bands) have to be fetched again as well, about 520 MB for Langtang.
5. **Keep the new crops and the job list this time.** They are not in git, and no DVC remote is set up. Copy them somewhere safe before analysing them (`make dvc-remote` sets a remote).

**What it can give:** a re-analysis of an event that is already known. It is not a prediction, and never a failure date.
