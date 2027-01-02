# One candidate for the next solver version, and one scoreboard to judge it: the plan

2 January 2027. Solver `serac-swe-voellmy` v0.7.0. **NOT r.avaflow.** Written by an AI agent before any program for it
existed and before any run. No person has reviewed it.

> Nothing here comes from the stored ensemble or its surrogate, which were made with solver v0.2.0 and are superseded.

## 1. The question

Two studies found the same cause for the solver being late. Across a valley, one velocity per cell and the averaging of
momentum at a face slow the deep middle (`VALLEY_REFERENCE.md`, gap 306). Along a valley, speed carried without a slope
flattens a surge before a sill (`SILL_MEND.md`, gap 318). Each tried its own switch on its own beds. This work builds **one**
scheme with second-order transport of momentum, and judges it on everything at once with one program.

The start is the setting of `SILL_MEND.md` (`velocity slopes`, `slopes at rest`, `wide slopes`). It is refused as it stands:
it loses twelve of the solver's tests, a stopped deposit creeps, noise on a fast flow decays slowly, flow slanting across the
grid gets worse in two cases, and one slab beside a drop sends twice as much over.

The answer is one of two: "ready to be put to the owner as the next version" with what acceptance would cost, or "not ready" with
what stands in the way. Accepting a version is the owner's. Both answers are good results.

## 2. What is not touched

`solver.py`, `solver_kernel.py`, `params.py`, every bound, default, stored record, test limit and registered plan. No run on
the Langtang corridor or on an event of the benchmark; no Langtang arrival or reach is read, computed or written. The
candidate is a set of switches of `solver_mend.py` that are off by default, on the reference step only.

**The factor `cos(theta)` and the friction on a steep side stay as v0.7.0 has them** (ADR-0042, gap 273: open physics for a
specialist). The reference in a valley is the second program in its form `ground`, which has the same factor and the same
friction, so neither can flatter the candidate. Valley B, where `VALLEY_REFERENCE.md` showed two errors that offset, is
marked in every table, and the closed answer for a uniform flow in a V (the plan's case T6 there) is on the scoreboard so
that a discharge that is right for the wrong reason can be seen.

## 3. The scoreboard

One program, `scripts/runout_scoreboard.py`, takes a scheme (`v0.7.0`, or a named set of switches) and a part, and writes one
table for that scheme. Every part can be run alone; the part `screen` is a cut of the others that finishes in a few minutes
on three processes. v0.7.0's row is made first, by its compiled step as it ships. Plus is late.

| Part | What is measured | Against | Screen |
|---|---|---|---|
| `valleys` | arrival (first 0.02 m) 4,500 m down valleys with sides, at 30 and 15 m cells, the valley along the grid (0 degrees, and with the grid moved half a cell), across it (14 and 31 degrees) and at 45 degrees; in per cent; runs that never arrive are counted | the second program (`valley_reference.py`, form `ground`) on its finest mesh | two building valleys, 30 m, 0, 31 and 45 degrees |
| `valleys` | discharge of a uniform flow in a V with sides 0.3, 0.6 and 1.0 at 15 and 7.5 m cells, over the exact one | a closed answer | none |
| `rises` | sills, pools and passes: the limit (the least release, or the highest pass, that just arrives) at 60 and 30 m cells with the grid at two places, and the arrival at fixed amounts beyond the limit (1.05, 1.10, 1.25 times; a pass 0.10 and 0.05 lower and 0.05 higher) | the independent scheme of `scripts/runout_independent_1d.py` on 3.75 m cells | arrivals on two sills, two pools and one pass, one place |
| `flood` | Malpasset 1959 with the friction other modellers use (Strickler 30 at 10 m of water; 40 in the full part), nothing adjusted to the measurements: the two measured intervals between the three transformers, and the highest water at the nine gauges | the measurements of `MEASURED_FLOWS.md` | 60 m cells, Strickler 30 |
| `harm` | rest (lake, sheets and a slab below yield: greatest speed and change of depth in an hour); mass (greatest relative change, depths repaired) over every run of the scoreboard | zero | lake and one sheet at 60 m |
| `harm` | stopping: a sheet under Coulomb friction (exact: it stops after 12.2 s), and the deposit of a flow that stopped by itself (change of depth afterwards) | exact; zero | the deposit |
| `harm` | noise on a uniform flow at Froude numbers 0, 0.6, 1.2, 2 and 4: the share left at the end of the test's own case, and the greatest share at any moment | the test's 10 %; growth | Froude 0.6 and 4 |
| `harm` | flights of drops at 60 and 30 m, two places; slabs beside a drop (what collects below, m² per metre); smooth strips without sides at 2, 5 and 10 km | the independent scheme; near zero; v0.7.0 | one flight, two slabs |
| `tests` | `tests/unit/models/test_runout_solver*.py` with `--runxfail` under the switches: met, missed, lost (met by v0.7.0 compiled), gained | v0.7.0 | the twelve tests the start loses |
| `cost` | time of a step on fields of 60 and 200 cells a side, median of five, over the plain reference step | the plain reference step | 60 cells |

The program keeps its runs in a work folder outside the repository and writes a small record,
`reports/runout/candidate_v0.7.0.json`. Every table of the report is made from that record by the program, and a test fails
if one is not. Arrivals are read as the earlier studies read them, by their own functions, so that v0.7.0's row can be
checked against their stored records.

## 4. Limits, fixed now

Errors are against the references of section 3. "Never" is a run that does not arrive where the reference does.

**Better** than v0.7.0 means all of:

- B1, valleys. At each cell size the mean size of the error over all runs falls by a third or more; the worst late error is
  no larger than v0.7.0's; no more runs never arrive.
- B2, sills. The limit is within 5 % at 60 m and 3 % at 30 m at every place of the grid, and the arrival at 1.10 times the
  limit is within 15 %.
- B3, pools. The error of the limit is halved on two of three beds or more at each cell size.
- B4, passes. Not worse: no limit for arriving at all moves to the late side by more than 0.02 of the head.

**Harm** is any of:

- H1. A test that v0.7.0 meets is lost **through a fault of the scheme**. Each lost test is put in one of two classes by what
  the equations do in the test's own case (an exact answer, or the independent scheme or the solver on fine cells): (a) a
  fault of the scheme; (b) a limit that only a scheme that smears can meet. Class (b) is no harm; it is listed as a cost of
  acceptance, because the test's limit would have to change and only the owner can decide that. No test is changed here.
- H2. Rest: a speed above 1e-9 m/s or a change of depth above 1e-9 m in an hour where v0.7.0 has none; a stopped deposit
  that changes by more than 1 mm anywhere.
- H3. Mass: a relative change above 1e-12, or any depth repaired.
- H4. Noise: it grows at any moment at any Froude number, or more than half is left at the end. Between the test's 10 % and
  a half is "damped more weakly": reported, and judged under H1.
- H5. Drops: the mean error of a flight over the places is worse than v0.7.0's by more than 2 points.
- H6. Slabs: on any bed and place, more than v0.7.0 by over 10 m² per metre and over a quarter.
- H7. The other side: a run that v0.7.0 has within 5 % of its reference, or late, becomes more than 5 % early.
- H8. Smooth strips without sides: an arrival moves by more than 1 % against v0.7.0.
- H9. The flood: the error of either interval against the measurement grows by more than 3 points.
- H10. Cost: a step takes more than 2.2 times the plain reference step. (A two-stage step costs two steps; more than that
  buys nothing that was asked for.)

**Ready to be put to the owner** means: B1 and B2 hold, B3 or B4 does not fail, no limit of harm is passed, on the building
beds **and** on the held-back beds; and what the refuting agent finds is corrected. One limit missed anywhere is "not ready",
and the report says which. No limit is moved after a result; if one turns out to be ill-defined, the report says so and
gives both readings.

## 5. Building beds and held-back beds

Seed `2027010207`, used with `numpy.random.default_rng` in the order given here. The program prints what it drew.

- **Valleys.** Of the eight valleys A to H of `VALLEY_REFERENCE.md` the seed draws four for building; the other four are held
  back. Three more, HV1 to HV3, are drawn and held back: a V with sides uniform in 0.3 to 1.0, a fall uniform in 4 to 7 %,
  a release 20 to 36 m deep, and bends of 60 m (yes or no, drawn). Their reference is run on two meshes of the second
  program; the spread between the two is reported, and a valley whose meshes differ by more than 1 % is marked.
- **Rises.** Building: P1 to P3, S1 to S4, W1 to W3 of `SILL_MEND.md`, with its stored reference limits. Held back: four sills,
  three passes and three wavy floors drawn from the ranges of `SILL_MEND_PLAN.md` with this seed, their reference on 7.5 and
  3.75 m cells, "settled" if the two differ by less than 1 %. The fourteen held-back beds of `SILL_MEND.md` are not used for
  building; the candidate is run on them at the end as a third group, named apart, because the start was seen on them.
- **Drops and slabs.** Building: the seven flights and five slabs of the earlier studies. Held back: three flights (drop 5 to
  80 m, every 300 to 900 m) and four slabs (height 4 to 20 m, slope 0.15 to 0.3, brink moved within a cell), drawn.
- **Noise.** Building: the test's own case. Held back: Froude numbers 0.8, 1.6 and 3 with another seed for the noise, and the
  same on 30 m cells.
- **The flood.** There is one. Building sees 60 m cells. Held back: 30 m cells, and the grid turned by 30 degrees.
- **Tests.** The solver's tests are all "building": they are run as often as needed.

Held-back beds are run once, after the candidate is frozen by a commit that is named in the report, for v0.7.0 and for the
frozen candidate. Every row is reported, the worst too. Where a held-back bed is run with the grid at fewer places than a
building bed, the report says so. If a drawn bed cannot be run by the existing programs (for example a flow that reaches no
station), it is listed as not used, with the reason, and not replaced.

## 6. The candidate: ideas, to be tried on building beds only

1. `velocity slopes` as it is: both velocities get a limited slope along the axis of a face. That includes the velocity
   along a valley as it changes across it.
2. **Momentum along a face goes with the mass that crosses** (new): the momentum across the face's axis is taken from the
   side the water comes from, in place of HLL's average. This is the half of the cause in a valley that `velocity slopes`
   does not touch; the second agent of `VALLEY_REFERENCE.md` tried it in memory and it was never kept.
3. **A limiter that gives a slope only where the values rise or fall over five cells in a row** (new): noise from cell to
   cell then keeps the smearing of first order, and a surge keeps its slope. It holds no number.
4. **No slope of the depth in a cell that friction holds**, and `slopes at rest` otherwise (new): a pool keeps its slope,
   a deposit under its yield slope does not creep.
5. A sound step of second order in time (`gravity before` with `two stages`), only if it pays for its doubled cost.
6. The wide limiter, only if a building bed shows that it is needed.

Any number that a switch holds is given with its reason. None is set to suit a result. The order of work: the scoreboard and
v0.7.0's row; then single ideas on the screen; then combinations; then the lost tests one by one; then the freeze.

## 7. What I expect

| | Prediction | Chance |
|---|---|---|
| 1 | v0.7.0's row gives the stored numbers of the two earlier records where the same run is in both | 9 in 10 |
| 2 | Ideas 1 and 2 together take 40 to 60 % of the lateness along the grid at 15 m in the V-shaped valleys and about a third in the gorge; at 30 m less, a quarter to a half | 3 in 5 |
| 3 | Across the grid at 14 and 31 degrees the gain is smaller than along it, and the steep valleys that never arrive at 30 m still do not | 3 in 5 |
| 4 | At 45 degrees and 30 m, where v0.7.0 is already early in straight valleys, the candidate is earlier still and passes H7 | 2 in 5 that it does **not** pass H7 |
| 5 | Sills: B2 holds, as in `SILL_MEND.md` | 4 in 5 |
| 6 | Pools: without idea 4 nothing is gained; with it at least half of the start's gain is kept and the deposit does not creep | 1 in 2 |
| 7 | Noise: with idea 3 less than 10 % is left up to a Froude number of 2 | 1 in 2; at 4: 1 in 3 |
| 8 | Passes: not mended; B4 fails by one or two hundredths on one bed or more | 3 in 5 |
| 9 | The flood moves by less than 3 points at the third transformer | 7 in 10 |
| 10 | The second-order step in time does not pay and is left out | 7 in 10 |
| 11 | The frozen candidate is "ready to be put to the owner" | 1 in 4. The likeliest obstacles: tests of flow that is not along the grid (corners at a dam, pools in a diagonal channel), and H7 at 45 degrees |

## 8. Cost and order

At most three processes, everything that computes at the lowest priority, 25 core-hours in all: about 1 for v0.7.0's row, 5
for screens while building, 5 for the candidate on the building beds, 2 for references of held-back beds, 4 for the held-back
runs, 3 for the solver's tests under switches, 2 for the refuting agent, 3 in reserve. If the budget runs short the held-back
runs keep their place and the building runs are cut, and the report says what was cut.

One fresh agent of the model `opus` gets this plan, the diff and the rules and tries to refute the result. What it finds is
corrected and listed. The report is `reports/runout/CANDIDATE.md`, with ADR-0057 (proposed) and gaps 330 to 332.
