# serac against r.avaflow: what came out

**Comparison not done.** That is the verdict of the plan's own rule, and not a shortcut: r.avaflow was built and run on all 86 runs, and failed in all 15 cases at 30 m cells. So nothing here says which solver is better, and **nothing is recommended, neither keeping serac's solver nor dropping it.**
Made-up ground, one phase, no event: a comparison of two programs and no validation. AI agents wrote the plan, the code and this page. No person has reviewed it.

| File | What |
|---|---|
| `PREREGISTRATION.md` | the plan, registered on 31 December 2026 before anything was built, with three amendments (section 11). All three were made before any case was run |
| `RESULT.md` | the verdicts, written by the program from `rows.jsonl`, unedited |
| `rows.jsonl`, `parameters/`, `probes.json` | every run, what r.avaflow says it was told, and what the probes decided |
| `HOWTO.md` | the steps |

## What was measured
- **The probes agree with the formulas.** r.avaflow's speeds in a wide sheet are within 5 % of the exact ones: 15.57 m/s for 15.61 (no turbulent friction), 13.06 for 12.62 and 9.10 for 8.92. So its third friction value is ξ in m/s², with a minus sign, and not ξ / g. A pushed block moved the right way, to within 1 m.
- **r.avaflow did not keep the volume on this ground.** The plan allows 2 %. Of its 86 runs 3 kept it, 80 did not, and 3 cannot be read (below). The errors go both ways: from −58 to −98 % on the drops (D), up to +294 % where a straight channel starts partly full (B, R), and +5 to +19 % in the dam break (F).
  Every failed run was repeated once and gave the same error. In the three runs whose files are still there its own summary has the same volume as our reading, to 0.1 %. serac kept the volume in every run, to one part in ten million.
- **One pair of 25 has a verdict.** On the steep slope (A2) at 60 m cells r.avaflow is right (1.9 % slow) and **serac is wrong, in both versions: 7.8 % slow after 10 s**, limit 5 %. After 40 s it is 0.2 % slow, and at 30 m cells 3.7 % slow after 10 s, which is right. So serac starts too slowly there when cells are large. Why was not examined (gap 218).
- **serac alone, against the exact answers:** 0.6.0 is wrong in the slanting channels C1 to C3 at 60 and 30 m, and 0.7.0 is right in all of them. Both are wrong on the cliffs (D3, 19 % early) and in the turned V valley (G, 20 degrees later by 21 % at 30 m and 68 to 73 % at 60 m). These faults were known before (section 7 of the plan).

## What it does not say
- **Not that r.avaflow is a bad model.** The ground was made for this plan, with a closed rim of two cells and at least 100 m high. Another agent's work, not merged when this was written (branch `claude/ravaflow-volume`, gaps 281 to 283), finds that r.avaflow computes nothing in its three outermost rings of cells, so that this rim is no wall for it.
- **Not that our build is sound.** It was made for an arm64 processor, with one small library of ours that mends a fault in GRASS. No result of r.avaflow's author was reproduced with it (gap 217).
- **Nothing about speed.** Step 10 was left out: the plan times case H at 15 m only after it has worked, and it failed; the machine was also too busy. By the plan an unknown time rules out either recommendation.

## Departures and things to know
- `RESULT.md` says "3 runs were not made". They were made: G at 60 m (both angles) and H at 60 m. One step of r.avaflow was 4.1 to 4.9 s long there, and the plan reads an arrival only if outputs are at most 4 s apart. By section 6 what cannot be read in the end counts as failed. By r.avaflow's own table all three also broke the 2 %.
- The probes had gained 3 to 9 % of volume before any case was run. The program would have stopped there, because it used the limit for the cases on the probes as well. Amendment 3 says why it went on. Somebody stricter would have stopped.
- The two versions of serac ran at the same time, at low priority, on a shared machine. That does not touch the readings. The processor times in the rows are not a fair timing and must not be used as one.
- r.avaflow used 17.0 of its 20 core-hours, half of them for the repeats; serac 0.10 (0.7.0) and 0.08 (0.6.0).

## What could come next
Another rim changes the ground that was registered, after failures were seen. That needs a new plan or an amendment that somebody other than the agent who wants a result agrees to. It is the owner's to say.
