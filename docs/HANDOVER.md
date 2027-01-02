# Handover, 2 January 2027

This page is for whoever picks the project up next: its owner after a break, or another AI agent. `main` is clean and its checks pass.
One draft pull request waits for the owner: see "What is still open".
Everything needed to continue is in this repository and its pull requests. **Start with
["What to do next"](#what-to-do-next-in-order).**

> **If you will draw the source outlines, stop here** and read `docs/SOURCE_OUTLINES.md` and nothing else.
> If you are the owner and still have blind questions to answer, go to `docs/OWNER_DECISIONS.md` instead.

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
| M2, force and mass (L2) | not usable | a filter damages its Green's functions; the version that repairs it failed 5 of its 13 rules; refuses every recent event by default (gaps 24, 82, 100). Two newer plans are written, and neither has been run. The one for 0.6.0 gives no direction and is expected to fail its own mass rule (gaps 128, 131, 138). The one for 0.7.0 is not registered: it advises not to run it and to give M2 no mass (gap 143) |
| M4, runout (L3) | not usable | the frozen runs stop short, and their solver slowed flow in narrow channels; none exist with its replacement, now 0.7.0 (gaps 40, 74, 84, 109) |
| M5, loss and alerts (L3) | works on paper | nothing usable reaches it; 0 of 14 assets costed, no alert produced (gaps 50, 52); 7 have a published cost (`docs/ASSET_VALUES.md`), but no flow depth is known |

What can be relied on more: 14 sourced event records, the provenance ledger, the refusal rules, the
alert format checks, and gates that go red when a target is missed. `RELEASE_STATUS.md` is the full
ledger, and `docs/KNOWN_GAPS.md` has every known gap in one line, with the ten that matter most on top.

## What was merged on 24 December

Langtang's volume estimates and sourced arrival times, and a study of why the runout stops short ([9](https://github.com/dizzy1900/serac/pull/9)); loss without lead time is zero, and dam-breach peaks from a published relation ([10](https://github.com/dizzy1900/serac/pull/10));
rules for alerts, ADR-0020 ([11](https://github.com/dizzy1900/serac/pull/11)); the slope watch repaired and its first results withdrawn ([12](https://github.com/dizzy1900/serac/pull/12)); the runout benchmark, **on which no model has been run** ([16](https://github.com/dizzy1900/serac/pull/16)), with outlines traced by two AI agents ([17](https://github.com/dizzy1900/serac/pull/17)); the L0 design ([21](https://github.com/dizzy1900/serac/pull/21)).

## What was merged on 26 December

| Pull request | What it gives |
|---|---|
| [18](https://github.com/dizzy1900/serac/pull/18) | v0's published detections withdrawn. Its replacement, v2, failed its own rule in development: no setting within the false-alarm limits found more than 2 of 6 landslide groups, and 3 were needed. **serac still has no working detector.** The owner accepted seven failing detector criteria by name, so CI allows them; they are still not met. A better detector needs a new registration |
| [19](https://github.com/dizzy1900/serac/pull/19) | Two opt-in versions of the force inversion that read broadband stations. 0.2.1 does worse than the default on published events; 0.3.0 broke 2 of its 6 rules and was not accepted. **The default, 0.1.0, is unchanged**, and the kernel fault is in all three |
| [29](https://github.com/dizzy1900/serac/pull/29) | Failures that were ignored in silence are now logged: a live channel that cannot be processed, station metadata, unreadable rasters |
| [13](https://github.com/dizzy1900/serac/pull/13) | Runout solver 0.6.0, which moves water at the right speed in narrow and slanting channels. The owner accepted it with its known losses: over level floors broken by drops, flow arrives 6 to 19 % early at 30 m cells and 9 to 43 % at 60 m (so it said then; corrected on 31 December to 4 to 22 % and 7 to 46 %, gap 211), and 41 test cases miss, each an expected failure (gap 84). The stored runs are still from solver 0.2.0, and the owner accepted the three red checks that say so |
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
| [49](https://github.com/dizzy1900/serac/pull/49) | This page and the status pages, brought up to 31 December |
| [50](https://github.com/dizzy1900/serac/pull/50) | A plan for M2's config 0.7.0, with a mass from momentum and fall (`reports/m2/PREREGISTRATION_v07.md`, gap 143). **It is registered as nothing, nothing in it has been run, and it advises not to run it** |
| [51](https://github.com/dizzy1900/serac/pull/51) | The open findings of the September audit gone through. The mends change no model, score or stored report; `reports/AUDIT_2026-09-04.md` ends with a verdict on each (gaps 144 to 148) |
| [52](https://github.com/dizzy1900/serac/pull/52) | serac beside published methods and systems that really run, with a ranked list of work (`docs/STATE_OF_THE_ART.md`, gaps 160 to 165). It found that r.avaflow is public, which serac's documents had denied. The living ones were corrected afterwards; gap 171 lists what still says it |
| [53](https://github.com/dizzy1900/serac/pull/53) | A study: nothing gives the runout forecast a volume in time, so it proposes to answer by volume class (`docs/VOLUME_OPTIONS.md`, ADR-0035, proposed; gaps 149 to 152). Nothing was run. The owner said yes to the classes (Q22), not to its other two rules |
| [40](https://github.com/dizzy1900/serac/pull/40) | **Runout solver 0.7.0** (ADR-0030, gap 109), accepted with its known losses. It mends most of two faults that stop the benchmark, G8 and G5, and opens it for neither. Pools in narrow diagonal channels got worse. Timed on a quiet machine the benchmark costs 74 core-hours (36 to 149) against 120, or 115 with the expected top-ups |
| [65](https://github.com/dizzy1900/serac/pull/65) | What was not measured when solver 0.7.0 was accepted (`reports/runout/SOLVER_CHECKS.md`; 180 and 186 closed, 211 and 212 new). The plain and the compiled step are equal on the corridor. The often quoted "9 to 43 % early over drops" came from a late reference: over four places of the grid it is 7 to 46 % at 60 m cells and 4 to 22 % at 30 m |

Of these only 40 makes a model better. None meets another criterion.

## What is still open

As of 1 January 2027. `gh pr list` has the current state.

| Pull request | What it is | What it waits for |
|---|---|---|
| [43](https://github.com/dizzy1900/serac/pull/43) | Why flow is late in V-shaped valleys that cross the grid: false pits in the terrain (ADR-0032, gaps 125 to 127). The advice is to build nothing and state the limit | the owner (Q11) |

If `main` moves on, expect small conflicts in `docs/HANDOVER.md` and `RELEASE_STATUS.md`: keep the gaps of both sides, in order of number.

**At work on 2 January 2027: no agent.** Everything that was begun in the night is on `main`. Only the week of listening to live stations goes on by itself until 7 January (see below), and nothing may disturb it.

Nobody may run the solver on the Langtang corridor, accept a bed, move a limit or answer a question for the owner.

**Landed on 2 January 2027:**

- **the runout solver against a measured flood as long as the corridor** ([108](https://github.com/dizzy1900/serac/pull/108), `reports/runout/LONG_FLOOD.md`, gaps 324 to 326). **It does not validate the solver.** Water from Teton Dam, 1976, over a plain and down a river for 180 km by river miles: with friction from the survey's own estimates the front was a little late after 14 km, early after 50 and 7.0 h late (32 %) at the end. A check over 20 km would have foretold neither. A river that already flows, friction and the size of the cells each move the last arrival by hours, and the peak came 14 to 24 h too early and nearly twice too large. Water can now be let into a run by a hydrograph (`src/serac/models/runout/inflow.py`, off by default).
- **one candidate for a next solver version, judged on one scoreboard** ([114](https://github.com/dizzy1900/serac/pull/114), [`reports/runout/CANDIDATE.md`](../reports/runout/CANDIDATE.md), ADR-0057, proposed; gaps 330 to 332). Made-up beds and one measured flood. **Not ready, by limits fixed before it was built:** it mends sills and takes a tenth to a fifth of the lateness in valleys with sides, but its noise grows in fast flow (a second agent found that; the solver's own test is too short to show it), the measured flood comes 8 to 19 points earlier, passes move late, pools are not mended and seven of the solver's tests are lost. At 30 m cells along the grid no scheme for momentum helps a valley with sides. `scripts/runout_scoreboard.py` stays: it judges any set of switches on everything at once. The reviewing agent found the gain at sills again on three sills of its own, and that a second stage in time takes the growth of waves away, at 2.5 times the cost of a step; the other faults stay. Whoever goes on starts there.
- **the four-day trial of the listening chain, rehearsed on a real Redis** ([115](https://github.com/dizzy1900/serac/pull/115), [`docs/CHAIN_REHEARSAL.md`](CHAIN_REHEARSAL.md); gaps 300, 317 and 337 partly closed, 341 to 343 new). Made-up servers and signal, a stub for a detector. **The chain is ready to be started after 7 January by [`docs/CHAIN_TRIAL_START.md`](CHAIN_TRIAL_START.md), on a computer with 10 GB of free disk.** Three hours with four kills lost and doubled nothing, and no harm made it say `listening` beyond the plan's bounds. A stopped feed that read as alive is mended: the reviewing agent stopped the old program at 6,553 random moments and it failed to write its end 1,040 times, the new one at 6,557 and it failed never. Left: after a Redis lost its data, a detection can get a second alert.
- **a mesh that follows the valley, tried as another way to compute the runout** ([116](https://github.com/dizzy1900/serac/pull/116), [`reports/runout/VALLEY_MESH.md`](../reports/runout/VALLEY_MESH.md), ADR-0058, proposed; gaps 333 to 335). Made-up valleys only, and nothing uses the program. **Keep it as a judge of other solvers, not as the solver.** Sharp bends are no obstacle, and on 13 valleys it is within 5 % where v0.7.0 on 30 m cells is 10 % off in the middle case and far more in the worst. It costs more than its plan allowed, and it is only as good as the line drawn down the valley: a line that wanders by 10 m brings most of the error back. The reviewing agent found that turning the map moves its arrivals by up to 0.9 points, which changes no conclusion. Whether a program can draw that line from 30 m heights is the next question, if the owner wants it asked.
- **what today's solver error does to the forecast's own promise** ([112](https://github.com/dizzy1900/serac/pull/112), [`reports/runout/FORECAST_WORTH.md`](../reports/runout/FORECAST_WORTH.md), ADR-0059, proposed; gaps 338 to 340). Made-up valleys only. **The forecast would not keep its promise with solver v0.7.0 where a valley has sides or drops:** the early time, which should be wrong 5 % of the time, is wrong about 15 % of the time at 30 m cells, and at 60 m the runs mostly do not arrive. It gives a target for a better solver: every arrival within 5 % (3 % is safer), no run that never arrives, the limit of a rise within 3 %. The reviewing agent repeated the main figures in a world of its own. It found that the forecast restricted by an arrival seen upstream had been judged only in its worst case.
- **a dress rehearsal of the first runout forecast, on a made-up valley of the real size** ([103](https://github.com/dizzy1900/serac/pull/103), `reports/runout_v2/rehearsal/REPORT.md`; gap 258 partly closed, gaps 309 to 311). **The chain works with real members, and it costs more than the plan allows**: about 136 core-hours at 60 m against a stop of 40, so Q4 has to settle the stop too. Twelve faults of the launcher and the library were mended, and `docs/FROM_ANSWER_TO_RUN.md` was corrected. No bed was accepted and nothing ran on the corridor. The reviewing agent added the cost up in another way and got 119 to 132 core-hours.
- **an attack on the alert and the loss figure** ([113](https://github.com/dizzy1900/serac/pull/113), [`docs/ALERT_AUDIT.md`](ALERT_AUDIT.md), ADR-0061, proposed; gap 289 closed, 251 and 287 partly closed, 344 to 346 new). 17 sentences that must always hold were written first, and most could be broken; two words changed in a file made a public order to evacuate out of a made-up forecast. Both doors now refuse what would make them say something false. **No model may say `Actual`, and no new forecaster is taken, until a person puts its name on a list in the code.** The published loss figures did not change. Two findings are for the owner (Q31). A forecaster's name can still be forged, and no person has reviewed this.
- **the owner's questions on one page** ([110](https://github.com/dizzy1900/serac/pull/110), [`docs/OWNER_SHEET.md`](OWNER_SHEET.md); gap 279 closed, 336 and 337 new). Every open question in sittings of a few minutes, where yes always means the recommendation. Five are new, Q26 to Q30, and none is answered. **Q26 comes before 7 January and Q28 before NASA's heights are fetched.** The reviewing agent reworded two: Q27 asks only whether the output should warn where the valley floor rises, because work on a better solver goes on anyway, and the sheet no longer gives the computed cost beside Q12, which could steer the answer. Ask one question at a time, in chat.

**Landed on 1 January 2027:**

- **why the solver errs where a flow meets a rise in the floor, and whether a switch mends it** ([109](https://github.com/dizzy1900/serac/pull/109), landed on 2 January; `reports/runout/SILL_MEND.md`, ADR-0054, proposed; gaps 318 to 320). **A sill is late because the surge is smeared on its way, pools are early partly because the flux's diffusion carries water over crests, and the early pass is not a fault of coarse cells.** Three switches of `solver_mend.py` together bring sills within 3 % and pools within 8 % at 30 m on made-up strips, and held-back beds agree, but the setting loses twelve of the solver's own tests and is no solver version. The recommendation is a warning at places behind a rise; a new version is the owner's to ask for. A second agent overturned one conclusion of the first draft. Next, if the owner wants it: the sound two-stage step with that setting through the solver's tests. The reviewing agent repeated 171 runs, all equal, and tried three new sills with a scheme of its own: the solver was late there too, and the setting helped less than on the sills of the plan;

- **a second program for valleys with sides** ([99](https://github.com/dizzy1900/serac/pull/99), `reports/runout/VALLEY_REFERENCE.md`, ADR-0050, proposed; gaps 306 to 308). It is of different make from the solver and follows the valley with its mesh. **Against it the solver is late against its own equations in every valley tried:** 9 to 100 % at 30 m cells along the grid, 4.4 to 19 % at 7.5 m, more across the grid; only at 45 degrees and coarse cells is it early. The run "along the grid at 10 m" that the error table uses as reference is itself 5 to 7 % late. By the letter of its own plan the second program is not a reference, because three meshes that agree within 0.5 % give an order in one case of sixteen; a person has to say whether that is enough. In a steep valley the right arrival is not known within a quarter, since the friction on a side is open (gap 273). The reviewing agent wrote a third program (`scripts/runout_valley_third.py`), which agrees with the second within 0.5 to 1.1 % in four valleys. A second agent could not refute the result, and found a fault in how arrivals were read, after which every run was made again. Nothing in the solver was changed, and nothing uses the program;
- **late, repeated and overlapping records in the detector stub** ([106](https://github.com/dizzy1900/serac/pull/106), ADR-0056, proposed; gap 316 partly closed, 327 and 328). No record makes a stream forget that it fired, and a late record is put where its time says. The reviewing agent ran 3,376 made-up feeds of its own, shuffled, with copies and with restarts: no detection came twice and none was lost. It is still a stub, no real station took part, and several of its numbers are guesses (328). The chain trial can start from it;
- **the open laser scans of the corridor, as evidence for the river bed** ([107](https://github.com/dizzy1900/serac/pull/107), section 14 of `reports/bed_evidence/RESULTS.md`; gap 292 partly closed, 321 to 323). **They say nothing about the bed.** All four are refused by the rule that was written before a height was seen: the gorge scan lies about 4 m lower than the radar's ground, and the others have too little ground to check. A separate calculation by the reviewing agent, with other code, refuses the gorge scan too (6 to 8 m low, 16 to 19 m sideways). All 115 places stay without a finding, and Q3 is unchanged. **Before NASA's heights are fetched the owner should settle gap 321:** the plan judges nothing near mapped waterworks, and counts an underground tunnel as one, which closes places that matter to any finer data;
- **the first comparison of the runout solver with flows that somebody measured** ([104](https://github.com/dizzy1900/serac/pull/104), `reports/runout/MEASURED_FLOWS.md`, ADR-0052, proposed; gaps 312 to 314). **It does not validate the solver.** A dam-break flood of 1959 in a real valley came 8 to 22 % early at a point in the flood plain with the friction that others use, at 60, 30 and 20 m cells alike; at the edge of the flood the depth that counts as arrival decides. Small debris flows in a test channel came too early where the ground flattens, and mostly ran too far. The pages say "fitted", which a check bars elsewhere: the owner allowed it in these three (Q25);
- **known faults of the listening and alert chain, before its first real trial** ([102](https://github.com/dizzy1900/serac/pull/102), ADR-0053, proposed; gaps 288, 301 and 302 partly closed, 315 to 317). A detector that is started again now decides as one that never stopped: 3,600 made-up sequences with late, repeated and missing records gave the same detections. The trial of four days can be gone on with after its own program died, and is then not passed. **`docs/CHAIN_TRIAL_START.md` is the one page for whoever starts it.** Tried with made-up servers only;
- **whether a forecast can carry the error of its own solver** ([94](https://github.com/dizzy1900/serac/pull/94), `reports/runout/NOT_BEFORE.md`, ADR-0048, proposed; gaps 297 to 299). **It cannot today: no "not before" time held on any ground that was tried**, and the earliest time of a run is usually later than that of the same equations on finer cells. The table of every measured arrival error of solver 0.7.0 is `reports/runout/SOLVER_ERRORS.md`, and a test ties it to the records. What a forecast should say about this is the owner's Q24;
- **whether the slow start of the solver can be cured** ([95](https://github.com/dizzy1900/serac/pull/95), `reports/runout/FIRST_STEPS.md`, ADR-0047, proposed; gaps 294 to 296). **The error in speed can; the arrival gains about a second, and every mend tried loses a test, so the advice is to leave the solver.** In smooth made-up valleys the long steps are worth 1.2 to 2.4 s at 2 km at 60 m cells and under 0.5 % from 5 km on; further down most of the error is the cells. On the one bed with pools that was tried, the step moves an arrival by 14 to 85 % (294). A second agent overturned several of the first reasons;
- **finer elevation data for the river beds were looked for** ([97](https://github.com/dizzy1900/serac/pull/97), `docs/BED_EVIDENCE.md`, gaps 290 to 293), because the owner asked for more evidence (Q3). NASA's 8 m models cover the corridor and need a free account that only the owner can make. No height was compared with a bed. One command fetches them with a token. A second one, `scripts/bed_evidence_answer.py`, lays them on the river and gives a finding for each place; it was written before any real height was held and tried with made-up strips only, on made-up valleys and on the real river line ([101](https://github.com/dizzy1900/serac/pull/101), gaps 303 to 305). Both commands wait for the owner's free NASA account;
- **the services of the listening chain** ([96](https://github.com/dizzy1900/serac/pull/96), `docs/CHAIN_TRIAL.md`, ADR-0049, proposed; gap 285 closed, gaps 300 to 302). The detector stage (a stub) and the alert stage are started again when they die or hang, and `serac stream trial` tries the whole chain for four days with one command, from 7 January 2027 (`scripts/chain_trial.sh`). Tried with made-up servers only;
- **signs of life along the whole chain**, so that nobody takes a dead feed for a quiet valley ([89](https://github.com/dizzy1900/serac/pull/89), `docs/SILENCE.md`, ADR-0044, proposed; gap 277 closed, 276 partly; gaps 284 to 286). `serac stream chain-status` says whether the chain listens. Two new contracts, `sign-of-life` and `chain-state`; the owner approved their field names. Tried with made-up links and clocks only, and nobody is told of a dead chain unless somebody asks;
- **the comparison with r.avaflow was run by its registered plan and ended as "comparison not done"** ([64](https://github.com/dizzy1900/serac/pull/64), `reports/ravaflow_comparison/README.md`; 160, 178, 179, 182, 183 and 187 closed; gaps 216 to 218). r.avaflow broke the plan's limit on volume in 80 of 86 runs, for the reason that 90 found. It recommends nothing about serac's solver. Its one verdict is a fault of serac: on a steep slope at 60 m cells flow starts about 7 % too slowly, because the first time steps are long (gap 218);
- **why r.avaflow lost or gained most of its water** ([90](https://github.com/dizzy1900/serac/pull/90), `reports/ravaflow_comparison/VOLUME_RESULT.md`, gaps 281 to 283). r.avaflow never computes the three outermost rings of cells of its grid, and the plan's rim is two cells wide. So its runs say very little yet about its physics. Whether the rim may be widened is the owner's Q23. The pull request also brought in the registered plan, the container recipe and the first rows of 64;
- **steep valley sides** ([84](https://github.com/dizzy1900/serac/pull/84), `reports/runout/SIDE_SLOPE.md`, ADR-0042, proposed; gaps 271 to 273). In a valley that the flow fills, steep sides should not weaken the drive along it, and solver 0.7.0 lets them. Arrivals on made-up valleys move by 0 to 12 % at 60 and 30 m cells. The advice is to change nothing yet, because the friction on a steep side is not settled and weighs as much the other way;
- **the cost and gain of smaller cells** ([86](https://github.com/dizzy1900/serac/pull/86), ADR-0041, proposed; gaps 267 to 270): the evidence for Q4;
- **river levels from satellites against every bed** ([91](https://github.com/dizzy1900/serac/pull/91), `docs/RIVER_LEVELS.md`, gaps 244 to 248, 98 partly closed): the evidence for Q3. No bed passes R3a at both grids and none is recommended; the levels speak against `patch-breach` where the two beds differ most;
- **bounds and a version test for the published contracts** ([88](https://github.com/dizzy1900/serac/pull/88), ADR-0045; gaps 54, 78, 237 and 249 closed, 192 partly; gaps 287 to 289). A changed contract now needs a line in `tests/contract/versions.json`.

**Landed in the night to 1 January 2027:**

- a supervisor for the live feed, tried with made-up servers only ([85](https://github.com/dizzy1900/serac/pull/85), `docs/UNATTENDED_FEED.md`, ADR-0043, proposed; gap 199 closed; gaps 274 to 277). Its trial at real servers has to wait until the week of measurement ends;
- the attempt to mend the solver ([82](https://github.com/dizzy1900/serac/pull/82), `reports/runout/SOLVER_MEND.md`, ADR-0040, proposed; gaps 262 to 266). **Nothing that was tried mends any of its four faults at 60 or 30 m cells.** Pools and drops come from the size of the cells. No solver version came of it;
- a test of these pages by readers who knew nothing, and a gate on the retired v0 commands ([83](https://github.com/dizzy1900/serac/pull/83), gap 256 closed; gaps 278 to 280);
- a lock: alerts and avoided loss refuse the new forecast until the owner has decided how to speak of a chance ([78](https://github.com/dizzy1900/serac/pull/78), gaps 234 to 236 and 249 to 251);
- a fast model along the valley line, which misses its own plan's exact test and is not taken up ([80](https://github.com/dizzy1900/serac/pull/80), ADR-0037, proposed; gaps 204 to 208);
- the evidence for Q5 ([81](https://github.com/dizzy1900/serac/pull/81), `reports/runout/L2_EVIDENCE.md`, ADR-0038, proposed; gaps 252 to 254). **The solver crosses a pass higher than the flow can just climb up to 77 % early, at every cell size.** Two of the three written arguments that option B of Q5 asks for cannot be given.

**Landed on 31 December:** the owner's answers to Q6, Q7, Q8 and Q22 ([67](https://github.com/dizzy1900/serac/pull/67), [71](https://github.com/dizzy1900/serac/pull/71)); the corrected figures for flow over drops, with the two missed pools counted ([69](https://github.com/dizzy1900/serac/pull/69), gaps 211 and 212); and the forecast's chance of arrival and four volume classes ([72](https://github.com/dizzy1900/serac/pull/72), `CascadeForecast` 0.4.0, amendments 18 and 19, gaps 234 to 237), tried on made-up runs only.

**A sixth river bed, `patch-breach`, is built and judged** ([75](https://github.com/dizzy1900/serac/pull/75); option B of Q3; gaps 239 to 241; section 13 of `reports/runout_bed/RESULTS.md`). It is `glo-breach` with longer cuts through patched ground. It meets L11 at both grids, which was expected and is weak evidence, and fails nine of its own rules at 60 m. **The owner has accepted no bed.** The solver was not run on it.

**The launcher is ready for either bed that meets L11** ([79](https://github.com/dizzy1900/serac/pull/79), gaps 255 to 258). It builds `lower-of-two` and `patch-breach` by name and runs on neither: today's bed stays in force and refused until an amendment, the code and the owner's own entry all name another. `docs/FROM_ANSWER_TO_RUN.md` has the steps after the answer to Q3.

**Arrival times of past flows down their valleys** were collected that day ([70](https://github.com/dizzy1900/serac/pull/70), `docs/ARRIVAL_TIMES.md`, gaps 229 to 233). No band can be given; the table waits for a person's check. A second search read sources left unread and changed no verdict of a kind ([77](https://github.com/dizzy1900/serac/pull/77), gaps 259 to 261).

The night before, a live feed landed that goes on after a break, asks for what it missed and can turn to a second server ([63](https://github.com/dizzy1900/serac/pull/63); 194 closed, 195 partly; 199 and 200 are new). It is not shown to be reliable.

**A week of live seismic reception is being measured,** from 31 December 2026 to **7 January 2027, 19:12 UTC**, by one program on one computer (`reports/live_reception/PLAN_WEEK.md`, merged in pull request [66](https://github.com/dizzy1900/serac/pull/66); new gaps 221 to 225). It ends by itself, and no program of serac starts it again if it dies. It stopped itself four times on 1 January because the disk was nearly full: from 09:18 to 09:53 UTC, from 20:37 to 21:26, and twice for 2 to 4 minutes before 21:45. Each time it was started again as its plan says; that time counts as ours. On 2 January it stopped ten more times until 15:03 UTC for the same reason, for 1 to 21 minutes each and some 75 in all; a small watch on that computer starts it again once 5 GB are free. Its log has every stop. Look at it each time you pass by. The owner has the place of its log and
the commands to look, to go on after a crash and to stop. **While it runs, open no other connection to EarthScope's, GEOFON's or RESIF's live servers.** When it is over: (1) `scripts/live_reception.py week --log LOG.csv --out reports/live_reception/week` makes the figures in a few minutes; (2) check `counts_as_a_week` and whose the breaks were; (3) write them into
`docs/LIVE_RECEPTION.md` by the plan's rules, with what they do to the 15 s and to the "live" stations (gaps 193, 196, 197); (4) try the feed's restart once at a real server (gap 221); (5) look at the servers again for the 43 stations that were not measured. The figures change no budget and no gate: that is for whoever plans a detector, with the owner (Q18).

**Also done that day:** every known gap in one line, with six small mends ([58](https://github.com/dizzy1900/serac/pull/58)). Then nine small gaps were taken: six closed, two partly, one left open ([60](https://github.com/dizzy1900/serac/pull/60), new gaps 192 and 193). One of them was a real fault: serac's client for live seismic data could not connect to any server.

**The comparison with r.avaflow was made ready to start.** Pull request [64](https://github.com/dizzy1900/serac/pull/64) has registered its plan and run it since, and it gave no verdict (gap 216). Its grids and reader are in ([59](https://github.com/dizzy1900/serac/pull/59), gaps 182 to 186), and so are the programs that start both solvers ([61](https://github.com/dizzy1900/serac/pull/61), gaps 187 to 191), which refuse until the plan is registered.

**Two more pieces from the ranked list are done.** What a warning should say (`docs/WARNING_MESSAGE.md`, pull request [56](https://github.com/dizzy1900/serac/pull/56), gaps 172 to 175), with a slot for texts that people write and check: ADR-0036 is proposed, the option is off unless a file is given, and it works in `Test` messages only. Whether to keep it is the owner's choice. And the rules for a comparison with r.avaflow (`reports/ravaflow_comparison/PREREGISTRATION.md`, pull request [57](https://github.com/dizzy1900/serac/pull/57), gaps 177 to 181): proposed, not registered, nothing run.

**The valley study is done** (`docs/VALLEY_ALARM.md`, pull request [55](https://github.com/dizzy1900/serac/pull/55), gaps 166 to 169). It takes the Seti Khola above Pokhara and finds that upkeep comes before new instruments. The next step is a person's: put its questions to the operator of the gauges. Nobody was contacted.

**The second timing of solver 0.7.0 is done** (31 December, 17:46 UTC). All 357 runs count under rule D21 of the benchmark's amendments, and 159 more did not, because the machine was not quiet. The result is
**74 core-hours (36 to 149) against a budget of 120**, and 115 (56 to 218) with the expected top-ups: under the budget by the middle value, with the high end over it. With every extra run of the new analyses it is 195, so
the open question whether top-ups count still matters. It replaces the 145 of the first timing. D22 of the amendments has it in full, and `reports/runout_benchmark/cost_v0.7.0.json` every run that counts. The runs that did
not count are only on the owner's Mac mini, in `build/cost_quiet/not_quiet` of the worktree `solver-g8-g5-40456d`. Do not time it again unless `solver.py`, `solver_kernel.py` or `params.py` changes.

[8](https://github.com/dizzy1900/serac/pull/8), a plan for rented compute, was closed on 26 December without merging: its script reported success after a
failed build, half of it was for another project, and its serac runs used a withdrawn solver. Its branch `ops/vultr-compute-plan` is kept.

## What to do next, in order

**Most of it waits for people, not for code.** `docs/NEXT_WORKFLOWS.md` has the steps, commands, conditions and stopping points of the numbered workflows.

For the owner:

1. **No runout specialist is asked for now** (Q1, 31 December 2026). So no person who knows the field has checked the runout model, and every page has to go on saying so. The invitation stays ready (`docs/SPECIALIST_INVITATION.md`). The river bed (Q3) was put to the owner again on 1 January 2027. The answer is to wait for more evidence, so **no bed is accepted**.
2. **Answer the questions marked "now"** in `docs/OWNER_DECISIONS.md`. Nobody draws the source outlines for now (Q9), so the benchmark stands still. If that changes, it has to be somebody else than the specialist.

For an agent, without waiting for anybody:

1. **Bring the open pull requests to an end**: keep 43 free of conflicts until the owner decides.
2. **From the ranked list** of `docs/STATE_OF_THE_ART.md`, rows 1 to 3 now need a person. The comparison with r.avaflow (row 5) was run in pull request 64 and gave no verdict; another try needs the owner (gap 216). `docs/NEXT_WORKFLOWS.md` shows what the others wait for. The list is an AI agent's advice, and the owner has not chosen from it.
3. **After 7 January 2027, 19:12 UTC**: read out the week of listening, then start the four-day trial of the chain by `docs/CHAIN_TRIAL_START.md`. It needs a Redis of its own and 10 GB of free disk.
4. **The runout solver, if anything of it is worth more work.** Four studies of 2 January say the same: v0.7.0 is late by more than a forecast can bear where a valley has sides or a sill (gap 338), and better momentum alone does not cure that at 30 m cells (gap 332).
   Two things are open that need no owner: the candidate with a second stage in time, run on the whole scoreboard (`reports/runout/CANDIDATE.md`, section 12b), and a program that draws the line of a valley from 30 m heights, which the valley mesh stands or falls with (gap 333). Either ends in a page, not in a new version: accepting one is the owner's.
5. **Nothing else is worth starting blind.** The timing test (2) starts over after a change of solver or bed, so it waits for Q3. M2 rests until the owner answers Q14.

After the owner's answers: settle the river bed (3), time the grid (2), meet the launch conditions and run the ensemble (4), and freeze the benchmark once the outlines are drawn (5).
The slope watch (7) needs about 11.7 GB for Langtang: ask first.

Before anybody relies on any of it, **a person who knows the field should review it**, starting with the
benchmark rules and the solver.

## Decisions only the owner can make

**[`docs/OWNER_DECISIONS.md`](OWNER_DECISIONS.md) has every open one**, with options, evidence, a recommendation, the order, and a form to copy. It is the only list: this page no longer repeats it.
Q1, Q2, Q6 to Q9 and Q22 are answered: Q1 is to go on without a review for now; Q3 was answered twice and accepts no bed: first build and test another one, then wait for more evidence; Q6 is 10 to 200 million m³ (amendment 16 of `reports/runout_v2/PREREGISTRATION.md`), Q7 and Q22 are yes, and their two fields of the forecast format are built (`transect_reach`, `volume_classes`; amendments 18 and 19). They were filled from made-up runs only, and no alert reads them (gaps 234 to 237). ADR-0035's rules for warnings and for sources of a volume are **not** accepted. Q8 is yes too: the two old accuracy targets go on guarding promotion. Q9 is "nobody, for now": no agent may draw the outlines, or freeze the benchmark's rules without asking the owner again. An agent must not answer for the owner, and must not write `owner_decisions.json`. Whoever draws the source outlines must not read that page, nor this one.

Already decided, so do not ask again:

| Date | Decision |
|---|---|
| 26 December | CI may allow ten more unmet criteria, by name: seven of the detector and the three `*_solver_version_matches`, until a new ensemble exists |
| 26 December | Solver 0.6.0 accepted with its known losses. Numba may be a dependency (ADR-0028). The plan for rented compute (8) is closed |
| 27 December | AW3D30 elevation data may be used under JAXA's general terms. Credit JAXA, and tell them before any commercial use. JAXA's own page for the dataset was offline and has not been read (`docs/DATA_SOURCES.md`) |
| 27 December | CI may allow `arrival_interval_coverage` and `each_side_of_the_intervals_is_missed_as_stated`, until the old surrogate is taken out |
| 27 December | No second copy of the large files that git ignores |
| 31 December | Solver 0.7.0 accepted with its known losses. The owner told an AI agent to accept it if it is of high quality and serves the project, and the agent judged so (ADR-0030) |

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
- **Read first:** `CLAUDE.md` (the rules), `docs/KNOWN_GAPS.md` (one line for each gap), then the Deferred and
  Known gaps sections of `RELEASE_STATUS.md` (which prints arrival times at Langtang: not for whoever is
  choosing a grid, a bed or a parameter, nor for the owner while blind questions are open), then the model card of the part you work on.
- **Ask before** any download above 5 GB or anything that costs money.

## Notes for the next agent

**Free numbers.** The next free ones are gap 347, ADR-0062 and Q32. Held by open work: 43 has gaps 125 to 127 and ADR-0032. ADR-0039, ADR-0046, ADR-0051, ADR-0055 and ADR-0060 were never used. Gaps 89, 105, 106, 110 to 114, 119, 124, 153 to 159, 170, 176, 198, 201 to 203, 209, 210, 213 to 215, 219, 220, 222 to 228, 238, 242, 243 and 329 were never used.

**What has to be measured again after a change.** Each of these records names the code it was measured with, and is refused after a change:

| If this changes | Measure again |
|---|---|
| `solver.py` or `params.py` | arrival effects, benchmark conditions, benchmark cost. Correct the comment of `solver.py` that still gives the old figures over drops too (gap 211) |
| `solver_kernel.py` | benchmark conditions, benchmark cost |
| `terrain.py`, `release.py`, `connectivity.py` or `bed.py` | arrival effects |
| `bed_check.py` | L11 on the river beds |

- arrival effects, about 5 minutes: `uv run python scripts/runout_arrival_effects.py run --work DIR --minutes 18`, then `write --work DIR`;
- benchmark conditions, about an hour: `scripts/runout_benchmark_gates.py --work DIR`. Benchmark cost, about three processor-hours, one process at a time on a quiet machine: `scripts/runout_benchmark_cost.py`, `measure` then `report`;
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
