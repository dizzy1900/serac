# ADR-0038 — What launch condition L2 could take for solver faults without a measured effect

- Status: **Proposed.** Nothing of it is decided, and nothing of it is built. It waits for the owner's answer to Q5 of `docs/OWNER_DECISIONS.md`.
- Date: 2026-12-31. It would add to ADR-0026, which set the launch conditions. ADR-0026 is not touched.
- Written by an AI agent from runs that the same agent planned and made. A second agent tried to break the results; what it found is in section 10 of the result page. No person has reviewed any of it, and no specialist has signed it (Q1).

> `reports/runout_v2/PREREGISTRATION.md`, `src/serac/models/runout/launch.py` and every threshold are as they were. The amendment below is a **draft inside this ADR** and has no force.

## Context

Condition L2 wants, for every test case that the solver misses, the effect of the fault on arrival time. Solver v0.7.0 misses 38. For 24 at 60 m cells and 22 at 30 m a number exists. For the rest none does, and L2 refuses the ensemble. Option B of Q5 would take the whole measured error for ten of them and a written argument for three. A specialist was to judge that. The owner goes on without one for now.

The evidence that option B asks for was gathered on made-up beds: the plan in `reports/runout/L2_EVIDENCE_PLAN.md`, written and pushed before any run, and the results in `reports/runout/L2_EVIDENCE.md`. In short:

- **The ten (twelve at 30 m).** In seven the whole error is no smaller than the fault's part on the bed of the case, by three ways of measuring. In two it is smaller (the run-up along a diagonal channel by 2 to 3 points, the first pool at 30 m by 5). In one the ways disagree about the sign (fast flow over a cliff in a staircase). In one it depends on how wide the place is where an arrival is read (surge into still water).
- **The parts do not keep their signs** when slope, depth, speed and friction are varied, and between 60 and 30 m cells.
- **A pass higher than the flow's head.** The solver crosses it up to 77 % early, at every cell size, and no per cent bounds that.
- **The three without an arrival.** The argument for the two slab cases holds on a plane and breaks on every bed with a drop next to the slab. The argument for the flow that stops gives no bound.
- **The pool without a reference** has one 105 m downstream. There the solver is 40 to 47 % early at 60 m cells.
- **Eight cases that L2 already takes** hold a number smaller than the fault's part: the sills and the higher drops.
- **Errors do not add up in general.** On a made-up valley with several faults the whole error was earlier than the sum of the separate ones in 12 of 12, by 2 to 13 points. In one valley of the checking agent they did add up.

**A rule loosened after its failures were seen is weaker than one fixed before.** L2 was written before the effects of these cases were measured. Every text below was written with all 38 results on the table. It cannot be blind again.

## Proposal

If, and only if, the owner chooses option B, L2 could be changed in four ways. Each stands alone; the owner may take some and not others.

1. **A case may carry its whole arrival error in place of an isolated effect**, where the evidence shows for that case and cell size that no way of measuring puts the fault's part above the whole error. The record names it "whole error, not isolated".
2. **Where the whole error is known to hide the fault, the case carries the largest estimate of the fault's part** and not the whole error. That also raises eight numbers that L2 holds today.
3. **A case that cannot be excused is not given a number.** It is written into every forecast as a limit of use, with the condition under which it bites. Whether the ensemble may start with such limits is the owner's choice, and the draft leaves it open.
4. **L2's list is not a bound on the error of a forecast.** The draft says so in the condition itself, because the separate errors did not add up.

What this ADR does **not** propose: any number as "enough", any change of the 1-cell creep bound, any choice between the four ways of counting creep, and any statement that the solver is fit for the corridor.

## DRAFT amendment (not in force, not numbered, not in `PREREGISTRATION.md`)

> **DRAFT. Amendment N: what L2 takes where no effect on arrival could be isolated.**
>
> Written after the results of all 38 missed cases were known, and after the evidence of `reports/runout/L2_EVIDENCE.md`. It loosens L2. A rule loosened after its failures were seen is weaker than one fixed before; every forecast made under it says so.
>
> 1. For each missed case, at the cell size of the ensemble, `launch_evidence.json` holds one of:
>    - (a) an isolated effect, as before;
>    - (b) the **whole arrival error** on the bed of the case, marked `whole error, not isolated`, allowed only for the cases that the evidence lists as "the whole error bounds the fault" at that cell size, and only with the range of beds for which that was found;
>    - (c) the **largest estimate of the fault's part**, marked `hidden by the whole error`, for the cases the evidence lists as hidden, the cases of class A among them;
>    - (d) `cannot be excused`, with the condition under which the fault bites, and no number.
> 2. A case under (d) does not count as evidence. **[Owner's choice, left open: either]** L2 is not met while any case is under (d), **[or]** L2 is met if every case under (d) is written into each forecast as a limit of use, in words that a reader without training understands.
> 3. The pool "3 m every 400 m" is read at the hollow 105 m downstream of the test's station, by the rule for channels of `ARRIVAL_EFFECTS.md`.
> 4. Creep: **[Owner's choice, left open]** which of the four ways of counting in section 7 of the evidence is meant by "a layer below its friction angle on a slope moves less than one cell in six simulated hours". The bound of one cell stays.
> 5. The numbers of this list are not to be added, and their largest is not a bound on the error of a forecast. On a made-up valley with several faults the whole error was larger than their sum.
> 6. Every forecast made under this amendment states: that the evidence is a set of runs on made-up beds, planned, made and checked by AI agents; that no specialist and no other person has reviewed it; and the date on which one does.

As the evidence stands, the cases would fall like this. This table is what the draft would do, not a decision:

| Cases | At 60 m | At 30 m |
|---|---|---|
| 25 to 30 (climbs, step, run-up along the grid), 33 (noise) | (b), for a release 900 m long, a pass at half the flow's head and `mu` up to 0.02 | (b), for the same range; from a pass at 0.95 of the head it is hidden |
| 23 (slow slug) | (a), as today | (b) |
| 31 (run-up along a diagonal channel) | (c): 8.4 points | (c): 5.4 points |
| 24 (first pool) | (a), as today | (c): 4.6 points at the test's place; the sign changes with the place of the grid |
| 38 (second pool) | (a): 40 to 47 % early | (a): 27 to 30 % early |
| The five sills and the three higher drops | (c): 14.1, and 25.5 to 49.7 | (c): 12.8, and 15.9 to 26.2 |
| 32 (fast flow over a cliff in a staircase) | (d): the sign of the fault's part is not known | (d) |
| 34 (surge into still water) | (d) for a place read in one cell or over 60 m | the same |
| 35, 36 (slab edges) | (d): a body at rest with a drop within about a cell of its edge, or a face of 10 m or more | (d): a body at rest with a drop within about a cell of its edge |
| 37 (the flow that stops) | (d): a deposit below a long slope, on friction that barely holds, or in a hollow | the same |
| Not a case, found on the way | (d): any arrival beyond a pass that is higher than the flow's head | the same |

## Alternatives considered

- **Keep L2 as it is (option A).** Nothing is loosened. No solver of this kind can launch: three cases have no arrival to measure, and the evidence now shows that for two of them no argument bounds the fault either.
- **Mend the solver (option C).** The pass near the top, the slab beside a drop and the pools are faults of the solver that no rule about evidence removes. This ADR cannot say what mending them costs.
- **Take the whole error for all ten, as option B reads today.** Refused by the evidence for cases 31 and 32, and for 34 at narrow stations.
- **One number for the whole solver**, such as the largest error seen. Refused: the errors did not add up, some faults have no per cent at all, and the largest error seen depends on which beds were tried.
- **Wait for a specialist.** It keeps the rule as strong as it was. It is the owner's Q1, answered for now.

## Consequences

If accepted with the second reading of point 2, L2 could be met at 60 m with five limits of use written into every forecast. Nobody has shown that a real valley stays clear of those limits: a pass higher than the flow's head, a deposit beside a drop and a hollow are ordinary things in a gorge.

If accepted with the first reading, L2 stays refused, for reasons that are now named.

Either way `launch.py` would need the three new marks, `launch_evidence.json` a field for the range of beds, and the forecast a place for limits of use, which is a change of a published contract. None of that is written.

The other launch conditions are not touched, and ten of twelve were not met on 31 December 2026.

## What is not known

- Whether any of this holds on a real valley. Nothing here was compared with a measured flow or with another program.
- Whether the fault's part stays below the whole error with the friction of real debris. It grew with friction, and nothing above `mu` 0.02 was tried.
- How far from a drop a body at rest has to be. "About a cell" is read from five beds.
- Which further beds break the "bounds" verdicts. One agent looked for about 18 minutes of processor time and broke them just beside the tested range: with a pass at 0.95 of the flow's head at 30 m, with `mu` 0.05 at 60 m, and with a short release, where the reference itself may be the one that is wrong.
