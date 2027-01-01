# Can the solver faults that no evidence excuses be mended? The plan

1 January 2027. Solver `serac-swe-voellmy` v0.7.0. **NOT r.avaflow.**

This plan was committed and pushed before any program for it was written and before any run for it was made.
Its results go to `reports/runout/SOLVER_MEND.md` and to ADR-0040, which will be *proposed* and no more.

**Read this first.**

- An AI agent wrote this plan. AI agents will write the programs, the beds and the results. No person has reviewed any of it.
- Every bed is made up. No run is made on the Langtang corridor or on an event of the benchmark. No Langtang arrival or reach is
  read, computed or written.
- Solver v0.7.0 stays the default and its results stay the same, value for value. No version number, contract, bound, registered
  plan or default is changed. A candidate is a switch that is off.
- Accepting a new solver version is the owner's, and so is question Q5. This work answers neither. It says what option C of Q5,
  "mend the solver first", would take.
- This is not blind. The stored errors of every case named here were known when the plan was written. Only the beds of
  section 6.3 are held back.
- "It cannot be mended at a cost that is worth it" is an allowed result, for one fault or for all.

## 1. The four faults

From [`L2_EVIDENCE.md`](L2_EVIDENCE.md), sections 4.1, 5.1 and 6, and gaps 84, 212, 252 and 253. All errors are in points: per cent
of the reference arrival, minus is early.

| | Fault | Size on the evidence beds | Shrinks with the cells? |
|---|---|---|---|
| P | A pass higher than the flow's head is crossed too early | -1 to -77 at 60 m; -7 to -77 at 7.5 m, with the pass at 1.05 to 1.15 of the head | **No, it grows** |
| W | Pools are crossed too early | -40 to -47 at 60 m, -27 to -30 at 30 m | by about a third per halving |
| D | Flow over level floors broken by drops is early | -16 to -50 at 60 m, about half that at 30 m | by about half per halving |
| S | A slab at rest beside a drop slumps over it | 62 to 150 m² in the trough at 60 and 30 m, where 7.5 m cells give 0.3 to 14 | yes |

An error that grows as the cells shrink cannot come from the grid. Either the scheme solves other equations than the reference, or
the reference is not settled. Both are tried (section 3, P0).

## 2. What published schemes do at steps and on steep ground

**What was read and what was only looked up.** Every DOI below was resolved through the Crossref API in this session, on
1 January 2027, and its title, authors and year were compared with what is written here. Two DOIs that the agent remembered were
wrong and were corrected from Crossref's own search. For the eleven papers marked *(abstract)* the abstract that Crossref holds was read.
**No full text was read in this session.** What is said about the content of each paper beyond its abstract is what the agent
remembers of it, and may be wrong in detail. Nothing was copied from any program, and no program of these authors was opened.

*Steps and steep slopes.*

- Audusse, Bouchut, Bristeau, Klein & Perthame 2004, doi:10.1137/S1064827503431090 *(abstract)*. Hydrostatic reconstruction: at a face
  each side keeps only the water that stands above the higher bed. Keeps a lake at rest and the depth positive with any flux for
  flat ground. The independent scheme of this repository is this one; the solver uses its interface depths for advection only.
- Delestre, Cordier, Darboux & James 2012, doi:10.1016/j.crma.2012.08.004 *(abstract)*. Proves that the reconstruction behaves
  abnormally for some combinations of slope, cell size and depth: where the bed falls by more than the depth in one cell, the drive
  is cut to `g h^2 / 2`. This is why the solver does not use it for pressure.
- Morales de Luna, Castro Díaz & Parés 2013, doi:10.1016/j.amc.2013.03.033 *(looked up)*. First-order schemes over abrupt steps can
  converge to answers that depend on the scheme; a variant asks whether the flow has the energy to pass a step. The solver's
  "velocity head helps over a step" is of this kind, in a form of its own.
- Chen & Noelle 2017, doi:10.1137/15M1053074 *(abstract)*, and 2022, doi:10.1016/j.jcp.2022.111463 *(looked up)*. A reconstruction in
  thin layers at the face that takes its form from the wet and dry front. The abstract says in so many words that over a step
  "solutions may be nonunique" and that a scheme there "also determines how to model the physics", and that down a hill Audusse's
  scheme "converges slowly or fails". The solver's "a slope is not a flight of steps" follows this idea in a simpler form.
- Xia, Liang, Ming & Hou 2017, doi:10.1002/2016WR020055 *(abstract)*. Reconstructs the surface, not the bed, to get the slope source
  right in thin flow; friction implicit.
- Bouchut & Morales de Luna 2010, doi:10.1137/090758416 *(abstract)*. Keeps all subcritical steady flows, not only rest.
- Berthon & Foucher 2012, doi:10.1016/j.jcp.2012.02.031 *(looked up)*. A hydrostatic upwind form.
- Murillo & García-Navarro 2012, doi:10.1016/j.jcp.2012.06.031, and Navas-Montilla & Murillo 2015, doi:10.1016/j.jcp.2015.03.002
  *(both looked up)*. The bed step goes into the Riemann solver itself; the second balances energy across it.
- Alcrudo & Benkhaldoun 2001, doi:10.1016/S0045-7930(01)00013-5; Bernetti, Titarev & Toro 2008, doi:10.1016/j.jcp.2007.11.033;
  LeFloch & Thanh 2007, doi:10.4310/CMS.2007.v5.n4.a7 *(all looked up)*. Exact solutions of a dam break over one step. They need a
  rule for what the step does to the flow, and differ in it. **So "the right answer at a step" is a choice of model, not a fact of
  the shallow-water equations.** That limits what any reference here can prove for fault D.

*Wet and dry faces.*

- Kurganov & Petrova 2007, doi:10.4310/CMS.2007.v5.n1.a6; Bollermann, Chen, Kurganov & Noelle 2013, doi:10.1007/s10915-012-9677-5
  *(both looked up)*. Second order with the depth kept positive by correcting the surface at a front.

*Energy.*

- Fjordholm, Mishra & Tadmor 2011, doi:10.1016/j.jcp.2011.03.042 *(looked up)*. Fluxes that keep energy exactly, with just enough
  viscosity added to lose it at jumps, over discontinuous ground.
- Audusse, Bouchut, Bristeau & Sainte-Marie 2016, doi:10.1090/mcom/3099 *(abstract)*. Hydrostatic reconstruction does **not** obey the
  energy inequality exactly in a full step; the error goes to zero with the cells.

*Run-up.*

- Shen & Meyer 1963, doi:10.1017/S0022112063000628 *(abstract)*. In the shallow-water equations the tip of a flow up a slope is a
  thin sheet that climbs like a thrown stone. For a block of depth `h` and speed `u` its tip starts at `u + 2 sqrt(g h)`, so it
  climbs to `(u + 2 sqrt(g h))^2 / 2g`, which is **more than the head `h + u^2 / 2g`**. For the 5 m at 40 m/s of the evidence
  beds that is 148 m against a head of 86.5 m. So in the exact equations some water does cross a pass at 1.15 of the head. The
  question is how much and when, and the cell size of a scheme decides how thin a sheet it can carry. This bears on P0.

*Rest under yield friction.*

- Mangeney-Castelnau, Vilotte, Bristeau, Perthame & Bouchut 2003, doi:10.1029/2002JB002024 *(abstract)*; Mangeney, Bouchut, Thomas,
  Vilotte & Bristeau 2007, doi:10.1029/2006JF000469 *(abstract)*; Bouchut & Westdickenberg 2004, doi:10.4310/CMS.2004.v2.n3.a2;
  Fernández-Nieto, Bouchut, Bresch, Castro Díaz & Mangeney 2008, doi:10.1016/j.jcp.2008.04.039 *(both looked up)*. A mass stops when
  the driving force is below the Coulomb threshold; the schemes put friction into the face so that rest is a steady state.
  The solver's "what friction holds does not flow" is of this family.
- Chertock, Cui, Kurganov & Wu 2015, doi:10.1002/fld.4023 *(abstract)*. Steady states with friction kept exactly.

*Beyond the hydrostatic equations.*

- Denlinger & Iverson 2004, doi:10.1029/2003JF000085 *(abstract)*; Castro-Orgaz, Hutter, Giraldez & Hager 2015,
  doi:10.1002/2014JF003279 *(looked up)*. Vertical acceleration changes the weight of the flow on steep and curved ground. At a free
  fall the hydrostatic equations are simply not the physics. Nothing of this kind is a candidate here: it is a new model, not a mend.

**What follows for the plan.** (1) At a step the published schemes disagree among themselves, so a mend of fault D can be judged only
against a stated reference, and the one here is one scheme on a ramp. (2) The tip of a run-up passes the head in the exact equations, so
fault P may be partly in the reference. (3) None of these papers gives a scheme that is at once exact on slopes steeper than the
depth per cell, energy-true at steps and at rest under yield. A mend will be a trade, and section 5 says how a trade is judged.

## 3. For each fault: suspected cause, and the experiment that would show it

One at a time. An experiment changes one thing and is run on the bed of the fault at 60, 30, 15 and 7.5 m. "Switch off" means the
reference step (`compiled=False`) with one function of `solver.py` replaced in the measuring program; the solver's file is not
edited. A cause counts as **shown** if removing it takes away at least half of the error at 60 and at 30 m on every bed of the
fault's family in section 6.2, and **not the cause** if the error moves by less than 2 points. In between it is a part, and is
reported with its share. Every experiment is reported, also those that show nothing.

### P. The pass

- **P0, first: is the reference settled, and do the two schemes go to the same answer?** The independent scheme at 7.5, 3.75, 1.875,
  0.94 and 0.47 m, and the solver at 60 down to 1.875 m, on the nine beds "near the top". Read: the arrival, and the volume beyond
  the crest against time, which does not depend on a threshold of 0.5 m. If the reference still moves by more than 5 % per
  halving at the finest cells, the fault is **not measurable** against it there, and the page says so. If both go to one limit,
  the fault is "in the cells of the reference".
- **P1, a bound that no program gives.** The volume that can pass the crest in the first surge, from the run-up of Shen & Meyer
  and the conservation of mass: an upper bound by hand, compared with both schemes. Stated as a bound, not as the answer.
- **P2, suspect: the velocity head added at a face** (`lift` in `_reconstructed_depths`). It is added at every face the water
  crosses, and what pays for it is the source or `_climb_toll`, by rules that switch on the depth against the step. Experiment:
  no lift; and lift with the toll always charged.
- **P3, suspect: the part of the bed's rise that counts as slope** (`_slope_part`), which is zero at a front and whole behind it.
  Experiment: none of it (every rise a step); all of it.
- **P4, suspect: pressure as a source and not as a flux.** Where the climbing flow turns back, a jump forms and travels
  down the slope. A source form can give a jump the wrong speed. Experiment: `_pressure_left_out` off and on; the slopes of the
  depth off (`_limited_slope`); gravity from the depth before the fluxes.
- **P5, suspect: the front.** A dry cell ahead and higher takes no part in the surface gradient. Experiment: the energy of the
  front cells against that of the body, cell by cell, on the 20 % bed.
- `cos(theta)` is known not to be the cause (less than 3 points); it is run once more as a check.

### W. The pools

- **W0:** the solver at 15 and 7.5 m against the reference at 3.75 and 1.875 m at the station of the evidence page, along the
  grid. Does it go to the reference?
- **W1, suspect: the cells, through the bed.** The mean of the ground over a cell lowers every crest between two pools. Experiment:
  the same cells with the crests at their true height (the highest ground in a cell), and with the ground read at the cell centre.
- **W2, suspect: the velocity head at a face**, as P2: thin fast water crosses a crest that it should first fill up to.
- **W3, suspect: the slope taken out of the step**, as P3, on the rising side of each pool.
- **W4, suspect: first order at the front**: on a level floor the front is smeared and a thin sheet runs ahead. Experiment: the
  arrival read at thresholds of 0.1, 0.3, 0.5 and 1 m; if the error falls steeply with the threshold it is the sheet.

### D. The drops

- **D0:** as W0 on the seven beds of the drop tests, with the walled reference.
- **D1, suspect: `_fall_gain`**, which gives what falls the speed of half the drop, where the reference on its ramp gives the
  whole and loses it again in a jump. Experiment: none; the whole.
- **D2, suspect: the bare-face rules** (`_bare_step`, the water that has fallen in and is not driven until the next step).
  Experiment: each off.
- **D3, suspect: the cells.** A ramp shorter than a cell becomes a ramp one cell long, and the flow is on it a whole step early.
  Experiment: the place of the grid moved in eighths of a cell; the drop put on a face and in the middle of a cell.
- **D4:** is it one cause with W? The experiments W1 to W4 on one drop bed, and D1 to D3 on one pool bed.
- **The reference's own share.** Section 2 says the answer at a step is a choice. The ramp of the reference is run at half and at
  twice its length. If the reference's arrival moves by more than the solver's error, fault D has no settled size.

### S. The slab beside a drop

- **S1, suspect: the cells, not the scheme.** A coarse cell that holds the slab's edge and the top of the drop has a mean bed far
  below the slab. Experiment: the same bed with the drop on a cell face, and moved through a cell in eighths; the bed read at
  the cell centre and at its highest point instead of its mean.
- **S2, suspect: the rule for rest** (`held`, and the slope part beside a cell at rest, which is at most `mu dx`). Experiment: the
  face between slab and drop shut while both cells are at rest and the slab's own surface is within what friction holds.
- If S1 is shown, the mend is in how a bed is put on cells, not in the solver, and is stated as that.

## 4. Candidate mends

Named before the experiments, so that none is invented to fit. Which are built depends on section 3. A candidate is built only
for a cause that was shown, or a part of at least a quarter.

| | Mend | For | Known price before any run |
|---|---|---|---|
| a | The velocity head at a face only as far as the crossing water pays for it in the same step (toll on every climbing flux) | P, W | may bring back the stall on adverse slopes of v0.3.0 |
| b | Interface depths by subcell reconstruction after Chen & Noelle (2017), written from the paper's idea, in place of slope part and lift | P, W, D | a new face rule: every channel and corner test has to be measured again |
| c | Slopes for the velocity too, with two stages a step | W, D (front) | about twice the time a step; ADR-0025 tried two stages and found speed left where friction had stopped the flow |
| d | Fall gain by the energy of the drop, lost again where the water lands in water | D | may raise energy on rough ground, which is why it is half today |
| e | A rule for rest at a face: no flux from a cell at rest whose own surface friction holds, whatever lies below | S | a real overhang of a pile then holds |
| f | The bed on cells by another rule than the mean, at crests and brinks | W, S | not a change of the solver: it changes every bed, and L11 on the river beds |
| g | Nothing | any | the fault stays and is stated |

A candidate may combine mends. **No constant may be set to match a result.** A candidate may hold only numbers that are in the equations or are in
v0.7.0 already. Any other number has to be derived on paper from the cell and the flow, and the ADR lists each one with its
derivation. No number is chosen by trying values and looking at which cases pass. If a candidate needs such a number to work, it
is reported as "works only with a number set to match a result" and is not frozen.

## 5. The limits by which a mend counts

Fixed here. They are the bounds the tests already hold, and no new ones.

**A fault is mended** by a candidate if all of these hold:

1. every solver test that catches the fault today is met by its own unchanged bound;
2. on every evidence bed of the fault's family (section 6.2), at 60 and at 30 m, the error against the reference is within 10 points,
   the bound of the drop and pool tests, or within the spread of the reference over its cell sizes where that is larger;
3. the error at 7.5 m is no larger than at 30 m by more than one point (it does not grow with finer cells);
4. for S: what collects in the trough at 60 and 30 m is below the 30 m² an arrival needs on every bed where 7.5 m cells stay below it;
5. no arrival where the reference has none at any of its cell sizes, and the reverse.

**Partly mended**: the error at least halved at 60 and at 30 m on every bed of the family, and 5 holds. **Not mended** otherwise.

**A candidate is refused**, whatever it mends, if any of these holds:

- a solver test that is met today is missed. Each such test is listed by name; none is explained away;
- a missed test gets worse by more than one point of its own measure (the rule of `test_runout_solver_pools.py`);
- a lake at rest moves, mass is not conserved to rounding, or depth goes negative more often than in v0.7.0 on the same run;
- on a control bed (level, or an even slope) the arrival error grows by more than one point at 60 or 30 m;
- it needs a number set to match a result (section 4).

**What got worse is reported first**, before what got better, for every candidate, refused or not.

**Cost** is measured and reported, and is not a limit: time per step against v0.7.0, plain step against plain step on the same
machine in the same hour, three repeats, median; and compiled against compiled only if a candidate is frozen and a compiled form is
written. The timing is rough: the machine is shared. Also counted: the records that name the solver's code and would have to be
measured again, with the time each takes (`docs/HANDOVER.md`, "What has to be measured again after a change").

## 6. The test set

### 6.1 Every solver test there is

`tests/unit/models/test_runout_solver.py`, `test_runout_solver_acceptance.py`, `test_runout_solver_channels.py`,
`test_runout_solver_compiled.py` and `test_runout_solver_pools.py`: every test and every parameter of each, the cases in their
`UNMET` lists included, run plainly so that a missed test shows as failed and a met one as passed. Before (v0.7.0, plain step)
and after (each candidate, plain step). The compiled tests compare the plain step with the compiled one and say nothing about a
candidate that has no compiled form; they are run to show that v0.7.0 is untouched.
The table of results names every test whose outcome changes, both ways. Tests marked `slow` are included.

### 6.2 The beds of the evidence page

All at 60, 30, 15 and 7.5 m, solver against the reference of the evidence page, built by the functions of
`scripts/runout_l2_evidence.py` and `scripts/runout_arrival_effects.py` unchanged:

- **P:** the nine beds "near the top" (cases 25, 26 and 30 with the pass at 1.05, 1.1 and 1.15 of the head); the same three
  cases at 0.5 (the tests' own) and at 1.2, where the stored reference never arrives; the level control of each.
- **W:** the second pool at the station 3,164.5 m, diagonal at the four places of the grid and along the grid; the first pool
  at its four places; the control without waves.
- **D:** the seven beds of the drop tests with the walled reference; the even slope of each as control.
- **S:** the six beds with a drop and a trough of section 5.1 of the evidence page; the slab of the tests on a plane, and the
  nine held layers, which must still move 0 cells.
- **The valley** of section 8 of the evidence page, three orders and two frictions, as a check of what a candidate does to
  several faults in a row. It is not a limit.

### 6.3 Beds held back

A separate agent designs a set of new made-up beds and the measuring agent does not open its file until a candidate is frozen by
a commit, or until it is decided that none will be. The file is committed unread before that, so that its hash proves when it was
made. The designing agent is given this plan and the rules and nothing about any candidate, because none exists when it starts.

What it is asked for: between 12 and 20 beds, at least three for each of P, W, D and S, and at least two with more than one fault
in a row; none a copy of a bed of 6.2 with one number moved by less than a quarter; friction from none up to `mu` 0.1 in at least
four of them; at least two in two dimensions. Each bed is an `ae.Row` (arrival beds) or a ground function with the water laid on
it at rest and a trough (rest beds), with the station fixed in the file. For every arrival bed the designer itself checks that
the independent scheme arrives at 3.75 and at 7.5 m and that the two differ by less than 5 %, or marks the bed "no arrival in the
reference". It may run v0.7.0 on its beds to see that they run. It reports to the measuring agent only the file's name and hash
and the count of beds by family.

The held-back beds are run **once**, with v0.7.0 and with the frozen candidate, at 60 and 30 m, and judged by the limits of
section 5. Whatever comes out is written down. The candidate is not changed afterwards. If it fails there, that is the result.

## 7. Order of work, and what is written

1. This plan, committed and pushed.
2. The designing agent starts. The measuring program `scripts/runout_solver_mend.py` is written: experiments of section 3, one
   small file per job, restartable. Results of each fault committed as they are found.
3. Candidates in `src/serac/models/runout/solver_mend.py`, beside the solver and switched off. `solver.py`, `solver_kernel.py` and
   `params.py` are not edited, so every stored record still names the code it was measured with. A test shows that v0.7.0 gives
   the same values with the new file present, and after a candidate has run in the same process.
4. Each candidate measured by sections 5 and 6.1, 6.2. At most one frozen by commit. Then 6.3, once.
5. `reports/runout/SOLVER_MEND.md` with a record `solver_mend_v0.7.0.json`; ADR-0040, proposed; what was found under option C of Q5
   in `docs/OWNER_DECISIONS.md`, in plain words, without answering; gaps 262 to 266; `RELEASE_STATUS.md`, `docs/KNOWN_GAPS.md` and
   `docs/NEXT_WORKFLOWS.md` in line.
6. One fresh agent, given this plan, the diff and the rules, tries to refute the result: a constant set to match a result, a case left out, a
   worse case played down, a reference that is the same program. What it finds is corrected and reported.

## 8. Limits of the method, known before any run

- The reference for P, W and D is one scheme, `scripts/runout_independent_1d.py`, in one dimension, without `cos(theta)`. A fault
  that it shares with the solver is invisible. P0 and P1 are the only checks on it, and P1 is a bound, not an answer.
- For material at rest there is no independent reference at all (gap 253). S is judged against this solver, or the candidate,
  on 7.5 m cells: the same program.
- A candidate is judged on beds in one dimension and a few in two. The channel tests of 6.1 are the only check on what a new face
  rule does in a real channel, and they are made-up beds too.
- Nothing is compared with a real flow, with another program or with a measurement. Nothing here says anything about the stored
  ensemble, which is from solver v0.2.0.
- The machine is shared and busy; timings are rough. At most three processes are used.
- If the work is cut off, the pull request says what was done and what is next.
