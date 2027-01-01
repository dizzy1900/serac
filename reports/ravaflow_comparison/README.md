# serac against r.avaflow: what came out

**Comparison not done.** That is the verdict of the plan's own rule, and not a shortcut: r.avaflow was built and run on all 86 runs, and failed in all 15 cases at 30 m cells. So nothing here says which solver is better, and **nothing is recommended, neither keeping serac's solver nor dropping it.**
Made-up ground, one phase, no event: a comparison of two programs and no validation. AI agents wrote the plan, the code and this page. A fresh agent looked for departures from the plan and for numbers that the rows do not give, and found seven things, which were corrected here and elsewhere; nobody has checked the corrections. No person has reviewed any of it.

| File | What |
|---|---|
| `PREREGISTRATION.md` | the plan, registered on 31 December 2026 before anything was built, with three amendments (section 11). All three were made before any case was run |
| `RESULT.md` | the verdicts, written by the program from `rows.jsonl`, unedited |
| `rows.jsonl`, `parameters/`, `probes.json` | every run but the three of r.avaflow that cannot be read, what r.avaflow prints of its parameters, and what the probes decided |
| `HOWTO.md` | the steps |
| `VOLUME_PLAN.md`, `VOLUME_RESULT.md`, `volume/` | another agent's search for why the volume was not kept |

## What was measured
- **The probes agree with the formulas.** r.avaflow's speeds in a wide sheet are within 5 % of the exact ones: 15.57 m/s for 15.61 (no turbulent friction), 13.06 for 12.62 and 9.10 for 8.92. So its third friction value is ξ in m/s², with a minus sign, and not ξ / g. A pushed block moved the right way, to within 1 m.
- **r.avaflow did not keep the volume on this ground.** The plan allows 2 %. Of its 86 runs 3 kept it, 80 did not, and 3 cannot be read (below). The errors go both ways: from −58 to −98 % on the drops (D), up to +294 % where a straight channel starts partly full (B, R), and +5 to +19 % in the dam break (F).
  Each of the 80 was repeated once and gave the same error. serac kept the volume in every run, to one part in ten million.
- **Its own summary does not always agree with our sum, and the difference is the edge.** The files of eight runs are still there. In P1, P2 and P3 our sum over its grids ends at +5.5, +9.0 and +3.1 %, and its summary at −6.3, −2.8 and −8.7 % of the water that was given. The summary is the sum without the three outermost rings of cells, where 11.8 % of the water of these probes starts.
  In P1 to P3 the third ring ends with exactly the depth it began with: that water stands still. In the other five (P4 twice, G twice, H, all at 60 m), where no water starts in those rings, both sums agree to 0.1 %. At 60 m the rings hold 9.5 % of the water at the start in A1, 11.7 % in A2 and 41 % in F. So for the cases that start wet at the edge the volume errors say as much about the plan's grids as about the flow.
- **One pair of 25 has a verdict.** On the steep slope (A2) at 60 m cells r.avaflow is right (1.9 % slow) and **serac is wrong, in both versions: 7.8 % slow after 10 s**, limit 5 %. After 40 s it is 0.2 % slow, and at 30 m cells 3.7 % slow after 10 s, which is right. So serac starts too slowly there when cells are large. Why was not examined (gap 218).
  The two were not read at the same moment: r.avaflow's steps gave outputs at 11.5 and 41.0 s, serac was read at 10 and 40 s, and each is compared with the formula at its own time, as the plan allows. r.avaflow had gained 1.6 % of volume in this run, close to the limit.
- **serac alone, against the exact answers:** 0.6.0 is wrong in the slanting channels C1 to C3 at 60 and 30 m, and 0.7.0 is right in all of them. Both are wrong on the cliffs (D3, 19 % early) and in the turned V valley (G, 20 degrees later by 21 % at 30 m and 68 to 73 % at 60 m). The kinds of fault were known before (section 7 of the plan); the speeds of 0.6.0 in C1 to C3 at 30 m were not stored when it was written.
  Both are right in the straight channels (B), in C4, on the lower drops (D1 and D2 at 30 m, 7 and 9 % early, which the plan allows), in the dam break (F) and in A otherwise. H has no truth and no verdict.

## What it does not say
- **Not that r.avaflow is a bad model.** The ground was made for this plan, with a closed rim of two cells and at least 100 m high. Another agent's work (`VOLUME_RESULT.md`, gaps 281 to 283) finds that r.avaflow computes nothing in its three outermost rings of cells, so that this rim is no wall for it.
- **Not that our build is sound.** It was made for an arm64 processor, with one small library of ours that mends a fault in GRASS. No result of r.avaflow's author was reproduced with it (gap 217).
- **Nothing about speed.** Step 10 was left out: the plan times case H at 15 m only after it has worked, and it failed; the machine was also too busy. By the plan an unknown time rules out either recommendation.

## Departures and things to know
- `RESULT.md` says "3 runs were not made". They were made, once each, and not repeated: G at 60 m (both angles) and H at 60 m. They have no row in `rows.jsonl`; their files are not in git. Steps of r.avaflow were longer there than the 4 s that the plan allows between outputs for an arrival: 4.1, 4.9 and 4.2 s in G at 0°, 4.1 s in G at 20°, 4.2 s in H.
  By section 6 what cannot be read in the end counts as failed, so the result was written with `--unfinished`. By r.avaflow's own table they also broke the 2 %: −58.8, −47.9 and −72.5 % at the end.
- Not run: C3 at 60 m with another limiter, which section 6 wanted afterwards and unscored. The programs refuse once the result is written.
- Section 3 says that the source is read when a probe fits neither reading. P3 did not, and the source was not read: the grids themselves showed what they hold (amendment 3). That is a departure.
- The two times that the probes said "stop", under amendments 1 and 2, were not committed. Their words are quoted in the amendments and cannot be checked.
- The `log` of the ten rows before amendment 1 holds r.avaflow's banner and not its error, which was seen in the whole log only. That banner and the labels in `parameters/` are output that r.avaflow printed. Nothing else of it is stored.
- The probes had gained 3 to 9 % of volume before any case was run. The program would have stopped there, because it used the limit for the cases on the probes as well. Amendment 3 says why it went on. Somebody stricter would have stopped.
- The two versions of serac ran at the same time, at low priority, on a shared machine. That does not touch the readings. The processor times in the rows are not a fair timing and must not be used as one.
- r.avaflow used 17.0 of its 20 core-hours, half of them for the repeats; serac 0.10 (0.7.0) and 0.08 (0.6.0).

## What could come next
Another rim changes the ground that was registered, after failures were seen. That needs a new plan or an amendment that somebody other than the agent who wants a result agrees to. It is the owner's to say: question Q23 of `docs/OWNER_DECISIONS.md`. That question was written before this result, and says that no speeds had been seen. They have been now: serac's in every case, and r.avaflow's in A2 at 60 m.
