# Can the solver be mended where a flow meets a rise in the valley floor? The plan

1 January 2027. Solver `serac-swe-voellmy` v0.7.0. **NOT r.avaflow.**

Written, committed and pushed before any program for it existed and before any run. An AI agent (Claude Fable 5.2) wrote it.
**No person has reviewed it.**

> Note added on 2 January 2027, after the runs: the stored ensemble is from solver v0.2.0, is superseded and plays no part here. Nothing else was changed.

**Question.** Solver v0.7.0 crosses a pass that the flow can just climb up to 77 % too early at every cell size (gap 252). It
crosses a low sill late or never at 60 and 30 m cells (gap 298). It lets water through pools too early on coarse cells (gaps
212 and 264), and on a bed with pools the length of the time step alone moves an arrival by 14 to 85 % (gap 294). Late or never
is the dangerous side of a warning. Where does each error arise, which term of the step makes it, and does a mend follow?

**Rules.** Every bed is made up. Nothing is run on real ground, on a bed of the Langtang corridor or on an event of the
benchmark, and no Langtang arrival or reach is read, computed or written. `solver.py`, `solver_kernel.py`, `params.py`, every
bound, default, stored record and registered plan stay as they are. A mend is a switch of
`src/serac/models/runout/solver_mend.py`, off by default, without a compiled form. Nothing is adopted here: accepting a solver
version is the owner's. At most 3 processes and 20 core-hours.

**Already tried, and not tried again alone** (`SOLVER_MEND.md`, `FIRST_STEPS.md`): the twelve rules of the step taken away one
at a time as a mend, friction exact for one column, a drive centred on the step, a limit on the growth of the step. The old
switches are used here only to find a cause, or together with something new.

## 1. What is known, and what it suggests

- **Pass.** The volume that crosses is right to 1 % with the equations of the reference (`SOLVER_MEND.md`, 3.1). What differs is
  the front beyond the crest: the reference has a thin sheet ahead, the solver a wall about as high as the 0.5 m that counts. So
  the 66 to 77 % are an arrival at a threshold of depth.
- **Sill.** The seven strips of `not_before_refuted_v0.7.0.json` have a release 34 to 76 m deep and a sill of 7 to 13 m. Worked out
  on paper for the first of them: the pool behind the sill holds about 4,900 m² per metre and the release 28,900, so water
  alone would cross easily. What holds the flow is Coulomb friction: `mu` is 0.012 and the floor falls 0.5 %, so a deposit whose
  surface falls by 1.2 % rests, and such a wedge between the upper wall and the crest holds about 40,000 m². The flow crosses
  only by the speed it still has. **So the sill beds are about how a flow comes to rest, at a rise.**
- **Pools.** On the floor "4 m, 560 m" the waves are steeper than the fall over 84 m in every 560, and the hollows are 0.27 m
  deep. Over 43 % of each wave the floor is flatter than `mu` (0.03), so the flow slows there. The independent scheme lets
  nothing through, and this solver on 7.5 m cells needs over an hour. So here too the question is whether a slowing flow
  stops, and every wave is a new threshold.
- **The three have one thing in common: the arrival is decided at a threshold.** A small error in depth, speed or energy then
  gives any error in time, or "never". So a time ratio is a poor measure, and section 3 adds a measure that is continuous.

## 2. Beds

All are strips along the grid, uniform across, three cells wide, closed by walls, cells holding the mean of the ground over
each cell as everywhere in this work. The place of the grid is moved by 0, 1/4, 1/2 and 3/4 of a cell.

| | Bed | From |
|---|---|---|
| P1 to P3 | Pass on an even slope: "even 10%", "even 20%", "run-up". Block of 5 m at 40 or 30 m/s, no friction, pass at a share of the block's head | `scripts/runout_arrival_effects.py`, `CLIMBS` |
| P4 | A pass at half the head of a block 10 m deep at 40 m/s on a 20 % slope, with `mu` 0.05 and `xi` 1,000: late side. Made after the description of a second agent (`L2_EVIDENCE.md`, section 10); its own bed was not kept | new |
| S1, S2 | Sill of 7 m on a floor falling 0.5 % (`mu` 0.012) and sill of 10 m on 2 % (`mu` 0.03); climb of 150 m, level crest of 120 m | `scripts/runout_not_before_refuted.py`, `sill_bed` |
| S3, S4 | Drawn valleys "ESPE" with a sill of 13 m (`mu` 0.05) and of 12 m (`mu` 0.03), pools after the sill | the same, `drawn_bed` |
| W1 to W3 | Wavy floors "4 m, 560 m", "3 m, 400 m" and "2 m, 250 m" on a fall of 4 % with `mu` 0.03 and `xi` 800, along the grid | `tests/unit/models/test_runout_solver_pools.py` |
| W4 | W1 and W2 in the diagonal channel two cells wide, 60 m cells, for a candidate only (gap 212) | the same |
| H | Held back: four passes, six sills and four wavy floors drawn by the program from the ranges below with the seed 2027010103, **made and run only after a candidate is frozen by a commit**, or, with no candidate, once with v0.7.0 | new |

Ranges for H. Sills: floor falling 0.5 to 3 %, `mu` between 1.5 and 3 times the fall, `xi` 800 to 1,500, sill 5 to 15 m, climb
60 to 300 m, crest 30 to 240 m, 1,000 to 2,000 m below the release. Passes: slope 8 to 25 %, block 4 to 8 m deep at 25 to 45
m/s, no friction. Wavy floors: fall 3 to 5 %, `mu` 0.6 to 0.9 of the fall, `xi` 600 to 1,000, wave 2 to 5 m high, 200 to 600 m
long, so steep that every bed has hollows.

## 3. What is measured

**Arrival** as in the earlier work: the mean depth over the 60 m that start at the station passes 0.5 m (the wavy floors by
their own rule, 0.3 m in a cell at or beyond the station). A run gives up after 6,000 s.

**The limit, new here.** For each bed one number of the water is moved until the flow only just arrives, by halving an interval:

- sills: the depth of the release, `D*`, found to 0.5 %;
- passes: the height of the pass as a share of the block's head, `S*`, found to 0.005. Two limits are found: the share up to which
  the flow arrives in its first surge (before water has run back from the pass and come again; read as: within twice the
  time the block's own speed needs for the way), and the share up to which it arrives at all within the give-up time;
- wavy floors: the depth of the release, `D*`, found to 1 %, for arrival within 6,000 s.

The error of a limit is `D*` of the run over `D*` of the reference less 1, or the difference of the two `S*`. **Plus means that the
solver needs more water, or a lower pass, than the reference: the late side.** Beside it, arrivals are given at fixed amounts of
water: 1.02, 1.05, 1.10 and 1.25 times the reference's limit (and 0.95, where nothing should arrive).

**Where the error arises.** (a) Arrival at a station at every crest and foot on the way, fine against coarse. (b) Handing over: the
state of the fine reference, averaged over the coarse cells with its mass and momentum kept, is given to the coarse solver at a
chosen moment (front at the foot of the rise; front at the crest; crossing over). If the error is gone after a hand-over it
arose before that moment. The same the other way round where it helps. (c) The total head `z + h + u^2 / 2g` and the discharge
at the foot and on the crest over time, in both schemes.

**Which term**, one thing switched at a time, at 60 and 30 m:

| Suspect | How it is switched |
|---|---|
| The height of the face between two cells | ground of a cell by its mean, its centre, its highest point; the rise counted as slope or as step (`all slope`, `no slope part`) |
| The cut at a dry or nearly dry cell | `dry 0.001`; the arrival read at 0.1, 0.5 and 1 m |
| Loss of energy at the step | `no toll`, `toll always`, `no lift`, `no pressure left out`; energy budget of a twin run without friction |
| The fluxes' smearing | `first order`, `velocity slopes`; a new switch that scales the viscosity of the flux; the length of the front measured between depths of 0.1 and 2 m |
| The split of fluxes and friction | `exact friction` with `centred drive`; the rule that holds cells at rest taken away (new switch) |
| The number of steps | CFL numbers 0.45, 0.3, 0.2, 0.1 and 0.05; a new switch that takes two stages a step (Heun) |
| The cells and not this scheme | the independent scheme itself on 60 and 30 m cells |

A cause counts as **proved** when switching it removes at least two thirds of the error of the limit at both cell sizes, at
three of four places of the grid, and the hand-over puts the error in the same place. It counts as **a part** from one third.
Anything less is reported as not proved, with what was seen.

## 4. The reference is checked before it is leaned on

The reference is `scripts/runout_independent_1d.py` (hydrostatic reconstruction, pressure in the flux, minmod slopes, Heun)
on 3.75 m cells. It has no rule for rest, and its equations carry no `cos(theta)`.

1. **Exact: steady flow over a bump, critical on the crest, no friction.** With the discharge `q` fed in upstream, the depth on
   the crest is `(q^2 / g)^(1/3)` and the pool stands `1.5` of that above the crest, less its own velocity head. Both schemes,
   on the sill shape of S1 and on a smooth hump, on cells of 60 to 3.75 m; the solver with `cos(theta)` as shipped and set to 1.
2. **Exact: energy to climb.** A long sheet sent up an even slope without friction keeps `h + z + u^2 / 2g` where it is steady: the
   depth and speed on a level top follow. Its tip climbs to `(u + 2 sqrt(g h))^2 / 2g`. With Coulomb friction alone the middle of a
   sheet stops at the height `u^2 / (2 g (1 + mu / slope))`. Both schemes against each.
3. **Exact: what rests must pass nothing.** A wedge of material behind a sill whose surface falls by 0.8 of `mu`, at rest. The
   right discharge over the crest is zero for ever. The reference has no rule for rest, so it may creep. If in the give-up time
   it carries more than 3 m² per metre over the crest, a tenth of what an arrival needs, **its "arrives" near a limit is not
   trusted**, and the sill and pool results are then judged against this solver on 7.5 and 3.75 m cells instead, and said to be so.
4. **How it converges at a limit.** `D*` and `S*` of the reference on 15, 7.5, 3.75 and 1.875 m cells, and of this solver on 15,
   7.5 and 3.75 m where time allows. A limit counts as **settled** when it moves by less than 1 % (0.01 of a share) from 3.75
   to 1.875 m. A bed whose limit is not settled is shown and does not count for or against a mend.
5. Where two right schemes may differ, at the limit itself, no arrival time is compared: only the limit.

## 5. Mends

A mend is built only if a cause of section 3 points to it. Named beforehand, so that none is invented to suit a result:

- **a. Two stages a step at wet fronts or everywhere** (Heun, with what friction stopped kept at rest), if the number of steps
  or the smearing is a cause.
- **b. A shorter step only where water meets a rise or fills a hollow**: the CFL number lowered while a wet, moving cell has
  higher ground ahead of it than its own surface can be carried over as slope.
- **c. The ground at a face from finer data than the cell**: the highest ground between two cell centres stands in the face, if
  the height of the face is a cause.
- **d. A rise that is a ramp in the fine data is not a flight of steps**: the slope part of a face taken from the fine ground.
- **e. Smaller cells only around a rise.** Not built as a switch: the solver has one cell size, and nested cells failed their
  test in `CELL_SIZE.md`. What it could give at best is shown by the hand-over runs of section 3.
- **f. A rule for rest at a face changed**, if the holding of cells at rest is a cause.

No mend may hold a number chosen to make a bed of section 2 come out right. A number in a mend is either derived, or the mend is
shown over a range of it.

## 6. Limits, fixed now

Each mend is measured on every bed of section 2 at 60 and 30 m with the grid at four places. No single place proves anything:
a limit is met only if it is met at all four.

**Mended, sill (late side).** The error of `D*` is at most 5 % at 60 m and 3 % at 30 m, and at most half of that of v0.7.0;
at 1.05 and 1.10 times the reference's limit the flow arrives at every place, at most 25 % later than the reference.

**Mended, pass.** The two `S*` are within 0.05 of the reference's at 60 m and 0.03 at 30 m; at no share where the reference
never arrives on its three finest cell sizes does the run arrive.

**Mended, pools.** The error of `D*` as for the sill. Between CFL numbers of 0.45 and 0.1 the arrival at 1.10 times the
reference's limit moves by at most 10 %. Where the reference arrives, the run is within 15 % at 60 m and 10 % at 30 m.

**Partly mended**: the error of the limit at least halved at every place at one cell size, and no limit of harm passed.

**Harm.** Any one of these refuses a mend as it stands; it is reported with what it means:

1. A test of the solver's own files (`tests/unit/models/test_runout_solver*.py`, without the 15 that compare the compiled step)
   that v0.7.0 meets is missed.
2. Rest: a lake over uneven ground, or a sheet at 0.5 and at 0.99 of its yield, changes at all in an hour.
3. Mass: the volume of any run changes by more than 1e-9 of itself, or depth is mended below zero where v0.7.0 mends none.
4. Smooth valleys: on the five valleys of `FIRST_STEPS.md` at 2, 5 and 10 km the arrival moves by more than 1 % against v0.7.0.
5. The slab beside a drop: more than 10 m² per metre more go over than with v0.7.0 on the five beds of `SOLVER_MEND.md`, section 7.
6. The other faults: on the drops of `FLIGHTS`, on sills and passes far from the limit (1.25 times, and half the head), an error
   against the reference grows by more than 2 points, or an arrival appears or vanishes.
7. The other side: a mend for the late side makes a limit of the early side worse by more than 1 % (0.01 of a share), or the
   reverse.
8. Cost: more than 1.25 times the time of the plain step, median of five on fields of 60 and of 200 cells a side; or more
   than 1.25 times the steps on a smooth valley. A mend that costs `k` times more is compared with v0.7.0 at a CFL number of
   `0.45 / k`, which costs the same: it has to beat that.

## 7. What I expect

Written before any run. Each may be wrong, and the report says which were.

1. **The reference.** Its limits settle on S1, S2 and the passes. On the wavy floors and the drawn valleys I give it an even
   chance. It creeps over a crest from a wedge at rest, by less than 3 m² in the give-up time on 3.75 m cells.
2. **Pass.** Handing over at the crest leaves more than four fifths of the early arrival: it arises on the level reach beyond
   the crest and not in the climb. The first-surge `S*` of v0.7.0 is within 0.05 of the reference's at every cell size, although
   the arrival differs by 70 %. No mend will be found for 60 and 30 m.
3. **Sill.** `D*` of v0.7.0 is 4 to 10 % too high at 60 m and 2 to 6 % at 30 m, at every place of the grid. The independent scheme
   on 60 m cells is late as well, by less than half as much. The cause is, as likely as not, at the rise and not on the way to
   it: a ramp of two and a half cells has no face that counts as slope, and cells that stop are held. I give each of "at the
   rise" and "on the way" two chances in five.
4. **Pools.** The error grows wave by wave. Two stages a step take away more than two thirds of what the CFL number does. A twin
   run without friction gains energy with long steps. The independent scheme on 60 m cells lets water through too, so most of
   it is the cells.
5. **Over all.** Three chances in five that no mend meets its limit at four places of the grid at 60 m. One in four that two
   stages a step mend the step's part on pools at twice the cost, so that it is no better than a halved CFL number. If so, the
   recommendation will be a warning at places behind a rise, and not a new version.

## 8. The order of work, and what is written

1. This plan, committed and pushed.
2. The reference checks of section 4. If check 3 fails, what follows changes as said there.
3. Causes: pass, sill, pools, separately.
4. Mends as switches, each with a unit test that a run before and after a block is equal to v0.7.0.
5. Each mend on all beds, and against harm. A candidate is frozen by a commit before the held-back beds are made.
6. One fresh agent of the model `opus`, given this plan, the diff and the rules, tries to refute it. What it finds is
   corrected and listed.
7. `reports/runout/SILL_MEND.md`, with its record `sill_mend_v0.7.0.json` made by a program, and every table of the page made
   from the record. ADR-0054, proposed, with a plain recommendation: a new solver version, a warning at places behind a rise, or
   nothing. Gaps 318 to 320.

Every departure from this plan is listed in the report. Sentences of this plan are not changed after the first run; what is
added later stands below a line that says so.
