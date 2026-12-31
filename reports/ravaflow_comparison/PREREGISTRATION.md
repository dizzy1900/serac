# serac's runout solver against r.avaflow: pre-registration

**Status: REGISTERED.** Registered on 31 December 2026 by an AI agent that was told to do so (section 8). Before that nothing here was run, and no r.avaflow result on these cases was seen. The grid maker, the reader and the programs that start both solvers are written (section 6); r.avaflow is not built. Written on the same day
by an AI agent; a second AI agent tried to refute it and found 20 faults, which this text corrects (section 9). Writing the tools showed more, and section 10 lists what was changed then. **No person has reviewed it.** It is rank 5 of `docs/STATE_OF_THE_ART.md`. No event, no real valley, nothing about Langtang.

## 1. The question
> On made-up ground, with the same equations as nearly as the two programs allow, where is serac's solver right, where is r.avaflow right, and who is wrong where they differ?

**What it cannot answer:**
- Whether either model describes a real avalanche. **Two models can agree and both be wrong.** This is no validation on an event, and must never be quoted as one.
- Whether r.avaflow's two- and three-phase physics is better. It is switched off here.
- Much that is new about serac where an exact answer exists: its tests cover those cases. There the news is about r.avaflow. News about serac can come from case H, and from r.avaflow being right where serac is wrong.

**Known beforehand.** All stored serac results used in section 7. Cases A to F come from serac's own tests, and version 0.7.0 was built to pass those of C, so **these favour serac**. G is a fault of both versions,
found after 0.7.0 was built. H has never been run with either.

## 2. The licence inside r.avaflow
Read on 31 December 2026 by range requests, without the 328 MB package: about 0.35 MB of Zenodo record 14005917 (its directory, the licence, two readmes, two help pages), plus the paper and the online manual, 15.4 MB in all. **No source file or script was opened.**
- `r.avaflow.40G/LICENSE` is the full text of the **GNU General Public License, version 3** (sha256 `3972dc97…36986`). The same bytes lie in revision 7 on the author's site. Whether the source says "or any later version" is not known, because the source was not read.
- The Zenodo record as a whole says CC BY 4.0. For the code we go by the stricter file that lies beside it.

**For serac (Apache-2.0), if r.avaflow stays a separate program that exchanges files:** running it is free, and section 2 of the licence covers its output only if the output's content is itself a covered work. Grids of depth and speed
are not, as we read it. So results may be stored here. **Not allowed here:** copying, translating or linking its code, or committing its source, patches to it, or start scripts taken from its package or made by its web page. A container image that holds it must not be published
unless its source is offered with it. Whoever opens its source to settle section 3 does not write serac's solver. This is an agent's reading, not legal advice.

## 3. The same physics in both
r.avaflow 4.0G with one phase (`phases=1`) has a "Voellmy-type model: Coulomb term and turbulent friction" (paper, doi:10.5194/gmd-18-9879-2025, Table 1). serac: docstring of `src/serac/models/runout/solver.py`.

| Quantity | serac | r.avaflow option | Unit in r.avaflow | Value |
|---|---|---|---|---|
| Coulomb friction | `mu` | basal angle δ in `friction` | degrees | δ = atan(mu): 0.005 → 0.2865°, 0.1 → 5.7106° |
| internal friction | none (pressure equal in all directions) | internal angle φ in `friction` | degrees | φ = δ. A smaller φ is raised to δ. In the usual formula the pressure factor is then 1 + 2 mu², at most 1.02 |
| turbulent friction | `xi_m_s2`; slowing = g u² / (xi h) | third value of `friction`, **negative** (positive means Manning-like) | not stated | −xi, **if probe P1 confirms it** |
| gravity | 9.80665 | `gravity` | m/s² | 9.80665 (its default is 9.81) |
| depth | vertical | `ctopo=0` | m, vertical | same grid of depths |
| no friction | mu 1e-9, xi 1e12 | φ = δ = 0, third value 0 (off) | | case F |
| entrainment | `entrainment_coefficient` 0 | `centrainment=0` | | off |
| stopping | `stop_kinetic_fraction` 0, `stop_when_dry` false | `cstopping=0` | | off |
| all other physics | none | `cohesion`, `ambient`, `shearing`, `fragmentation`, `cdispersion`, `clayers`, `csurface` = 0; `deformation=1`; no `tslide` | | plain flow |
| time step | CFL 0.45 | `cfl=0.4,0.001` | –, s | each program's default |
| limiter | minmod, depth only | `limiter=1` (minmod) | | |
| least depth | 0.02 m (speed 0 below) | fifth value of `thresholds`, 1e-6 (depth set to 0 below) | m | each default |
| least depth at which a speed is *shown* | 0.02 m | fourth value of `thresholds` | m | 0.02; its default of 1 m might blank speeds that are read. **Whether it acts on the flow is not known** |
| first step | at most √(0.45 cells / g): 1.7 s at 60 m | second value of `cfl` | s | each default; r.avaflow's is 0.001, used wherever its CFL rule does not apply |
| bounds of its own | speed at most 120 m/s, step at least 1e-4 s | none in the manual | | serac's defaults; its row says if one was reached |

**The trap.** The paper prints the turbulent term as u|u| / (h ζ), **without g**. Read literally, ζ = xi / g. But the manual's example is 1000, which is usual for xi, and the Manning term is printed without g as well. The two readings differ by a factor of 3.13 in speed.
Neither is assumed: P1 decides. The order of the three values for one phase is also inferred, from the nine-value form of the manual.

**Differences that remain**
1. *Curvature.* r.avaflow adds it to the weight that carries Coulomb friction; serac does not. Zero on even slopes. It can count at cliffs (D3) and in bends, so mu is only 0.005 in H.
2. *Slope.* If r.avaflow works with thickness across the slope, its speed is lower by √cos θ; `ctopo=0` may also give the level part of the speed, lower by cos θ. Together 0.1 % on a 3 % slope, 0.7 % on the probes, 3 % on 20 % (A2).
3. *Scheme.* r.avaflow: central differences on a staggered grid (TVD-NOC), which its authors say smooths fine detail. serac: HLL fluxes, a centred surface gradient, links across corners; it limits the slope of depth only, and is first order at fronts.
4. *Banks.* serac treats a dry bank above the flow as a wall. How r.avaflow does is not in what was read.
5. *Solid or fluid.* The paper says that r.avaflow takes a material with φ = 0 for a fluid, and one with φ > 0 for a solid. So F and P4 run as a fluid and all else as a solid. By the paper's Table 1 the pressure of a fluid has no earth-pressure factor, which is what F needs.
6. *Drag between phases, virtual mass, viscosity:* do not act with one phase and the fast-flow model. *Grid edge:* not documented as far as read, so every bed has a closed rim and is measured before the edge matters.

**Probes, run first, never scored, serac not involved.** 60 m cells, 1,200 m wide, 6,000 m long, all of it covered, read at 4,500 m as the speed in A is.
- **P3** (δ and g): slope 10 %, 4 m, mu 0.02, third value 0, from rest. Exact: 15.61 m/s after 20 s.
- **P1** (ζ): the same with 500, for 100 s. Exact: 12.62 m/s if ζ = xi, and about 38 m/s if ζ = xi / g.
- **P2** (both): mu 0.06, 100 s. Exact: 8.92 m/s, or about 25.
- **P4** (directions): a block 600 × 600 m, 4 m deep, no friction, in the middle of level ground 3,600 m square, given 10 m/s east, then north. The centre of its water must move 200 m that way in 20 s, and be within 5 % (10 m) of that point. The speeds that come out must agree: all the water together keeps 10 m/s that way, within 5 %.
- **P3 is also the clock.** Its speed grows evenly, so each grid from 4 s on shows its time. This must be within 0.25 s of the time in r.avaflow's summary file or, failing that, of the time that was asked for. If it fits neither, stop.
- **Empty cells, in all probes:** none; or "dry ground" fits, if the volume is right without them (2 %) and no speed is empty where water is deeper than 0.02 m. If neither, stop.

Each must be within 5 % of one reading, P1 and P2 of the same one. If ζ = xi / g, that value is entered and P1 and P2 are repeated. **If a probe fits neither, stop:** the source is read, an amendment says what was found, and nothing is scored before it.

## 4. The cases
Both programs get **the same grids of bed, depth and speed**, made once. Every case at 60 and 30 m cells; C, D, F and H also at 15 m. Which sizes get a verdict is in section 5; the others are printed. h depth, W width. *Rest*: starts at rest. *Full speed*: starts at 14.139 m/s down the channel (computed, not rounded).

| Case | Ground | Start and friction | Read | Truth |
|---|---|---|---|---|
| **A1** even slope | 3 %, 7,200 × 1,500 m | 8 m, rest; mu 0.005, xi 1000 | speed at 58 and 150 s | exact: 14.139 tanh(t / 57.70) m/s |
| **A2** steep slope | 20 %, 3,000 × 1,500 m | 2 m, rest; mu 0.1, xi 500 | speed at 10 and 40 s | exact: 9.902 tanh(t / 10.30) m/s |
| **B1, B2, B3** straight channel | 3 %, 6,000 m; W 60, 120, 240 m; banks 30 m high | 8 m, full speed; friction of A1 | S and R | S exact; R 201.2 s ± 0.02 % |
| **C1–C4** slanting | as B; 5.711° and W 240 m; 14.036° and 240; 14.036° and 120; 45° and 240 (a control) | as B | S and R | as B: turning the grid changes nothing |
| **D1** low drops | level floors, 4 m down over the last 60 m of every 240; 9,000 m; W 240, banks 150 m | 15 m at 300–1,140 m, rest; mu 0.004, xi 500 | arrival at 4,980 m, up to 1,400 s | 688.1 s ± 0.6 % |
| **D2** | 12 m over the last 60 m of every 600 | as D1 | same, up to 2,300 s | 1,140.3 s ± 0.7 % |
| **D3** cliffs | 60 m over the last 30 m of every 600; the ground begins 45 m into its first floor | 10 m at 240–960 m, rest; as D1 | arrival at 2,820 m, up to 1,200 s | 586.6 s ± 1.2 % |
| **F** dam break | level, 6,000 × 300 m | 10 m in the upper half, rest, no friction | depth at 72 s | exact (Ritter) |
| **G** V valley | sides 0.3, slope 5 %, 6,000 m; at 0° and 20° | 24 m on the axis at 200–1,200 m, rest; mu 0.03, xi 800 | arrival at 4,500 m, up to 900 s | its own arrival at 0°, same cells |
| **H** winding valley | axis y = 300 sin(2πx / 2,400) m, falling 5 % in x, 6,000 m; sides d² / 400 m | as G at x 200–1,200; mu 0.005, xi 800 | arrival and greatest depth at x = 2,400, 3,600, 4,800 m, up to 900 s | **none** |
- **S**: the whole channel starts full. At 150 s, over channel cells within 1.5 cells of 4,500 m: Σ h (speed along the channel) / Σ h, over 14.139 m/s.
- **R**: the first 1,800 m start full. When is the front 3,000 m farther on? Up to 400 s. The straight line through the arrivals of the channel's cells within 120 m of the station, read at the station. If fewer than four fifths of them have an arrival, there is no front.
- **Speed in A**: the part down the slope, weighted by depth, over the middle 500 m of the width, within 1.5 cells of half way down.
- **Arrival**: first deeper than 0.5 m. In D that is the mean depth over the 60 m that begin at the station and the whole width, in G and H the earliest cell within one cell of the station. **Greatest depth** in H: over the same cells and the whole run. Output is every 2 s, and an arrival is the middle of the interval in which it happened, so it is known to ± 1 s. If a program's steps do not stop at those times, its grids are taken straight between the two steps around them. If only grids at other times can be had, each keeps its true time: the nearest may lie up to 2 s, one interval, from a time at which A, F, S or a probe is read, and is compared with the formula at its own time; arrivals stay the middle of the interval, which may not exceed 4 s.
- **D** is run at four places of the grid, because the place changes the answer by up to 14 points: the grid begins 0, ¼, ½ or ¾ of a cell down the ground. Ground, water and station stay where they are, so there is one truth. A cell that the water covers in part gets that part of the depth. **The median counts**; all four are printed.
- R and D have their truth from the independent one-dimensional scheme `scripts/runout_independent_1d.py` at 3.75 m cells. It shares no code with the solver, but **the same project wrote it**, and it solves serac's equations without cos θ.

**Building the grids.** Cell centres at (i + ½, j + ½) cells. B, C: `straight_channel()` in `scripts/runout_arrival_effects.py`, a cell is channel if its centre is. D: the bed of `flight_of_flats()` in `tests/unit/models/test_runout_solver_acceptance.py` (mean of 8 points a cell), with three cells of bank on each side.
G: `valley()` in `scripts/runout_oblique_channels.py` on the branch of pull request 40, 420 m to each side; the sides go on rising to the edge of the grid. H: y from −900 to 900 m, d = |y − axis| × cos(angle of the axis at x). All others: value at the cell centre. In G and H the water surface follows the slope of the axis.
In G the turned grid therefore holds 3 % (60 m) and 2 % (30 m) more water at the start; C4 at 60 m holds 12 % less in R than the drawn channel would. Both programs get the same.
**Rim:** two more cells all round, all at one height, 100 m above the highest ground of the case. serac gets no outlet and no mask. By arithmetic, neither end is felt where and when S and A are read.

**Why these.** A program that ignores friction and gravity would pass S by coasting; it fails A. serac 0.6.0 is right in A, B, C4 and F, and **known to be wrong** in C1–C3, D3 and G. H is the only one whose outcome nobody can guess.
**Left out:** a one-cell channel joined only at corners. serac has special links for it, a four-neighbour scheme sees a dam, and the true ground is not defined.

## 5. Measures, limits and verdicts
**Step 1: each program alone,** for each case and cell size, with the same limits for both but for the two excused misses below. The first line that fits counts:
1. Crash, time limit, or more than 2 % of the volume lost or gained at any output, against the depth grid that was given: **failed**. Output that stops early, or holds a value that is not a number or an empty cell in depth or speed, is a crash. If the probes show that r.avaflow writes dry ground as empty cells, an amendment says so before anything is scored. A case fails if one of its runs at that cell size fails.
2. No arrival by the end time: **wrong (late)**. In G at 0°: unclear, whatever happens at 20°. In D the median counts, and an arrival that is missing is later than any other: one may be missing, two may not.
3. The table. Whatever is neither right nor wrong is **unclear**.

| Case | Right | Wrong | Reason for the limit |
|---|---|---|---|
| A (60, 30 m) | both times off by ≤ 5 % | either > 5 % | 5 % of speed is 3 minutes in an hour of travel. serac's own tests used it before this plan. The equations differ by 3 % at most (A2): there r.avaflow between 5 and 8 % slow, and never more than 5 % fast, is "unclear" |
| B, C (60, 30 m) | S **and** R off by ≤ 5 % | S > 5 % | as A. S is exact, so S alone convicts. R tells what the fault does to the front, and can only withhold "right", unless there is no front by 400 s, twice the true time (line 2) |
| D (30 m) | median off by ≤ 10 % − e | > 10 % + e | twice 5 %, because the truth is computed; the bound of the solver's tests. e = ± of the truth plus 1 s |
| F (15 m) | depth error ≤ 5 %, falling at each finer grid | > 5 %, or not falling | the fan is then 143 cells long, and a first-order scheme can do it. If a coarser run failed and nothing else is wrong: unclear |
| G (60, 30 m) | 20° off its own 0° by ≤ 10 % − e | > 10 % + e | as D; e = 1 s for each arrival, so 2 s over the arrival at 0°. "Right" here means only **unchanged by turning** |

F's error is Σ|h − exact| / Σ exact, from 0.9 wave lengths behind the dam to 2.2 ahead (one is 713 m). Sizes that the table does not name are printed and not scored: C and D at 15 m, F at 60 and 30 m, H at 60 m. **So is D at 60 m**: the independent scheme itself is then 10, 10 and 24 % early (at 30 m 3 to 4 %, which uses up part of the 10 %), so a miss says that the cells are too large and not who is wrong.
In **D3** a miss by r.avaflow, also one by line 2, is "unclear", because its equations differ there (curvature, path down the cliff). The truth solves serac's equations, so a miss by serac stays a miss. These two, in A2 and D3, are the only *excused* misses.

**Step 2: the pair,** for each serac version:

| serac | r.avaflow | Verdict |
|---|---|---|
| right | right | **serac's solver agrees here** |
| wrong | right | **serac's is wrong here** |
| right | wrong | **r.avaflow is wrong here** |
| wrong | wrong | **both are wrong here**, with the sign of each. If in D both miss to the same side, say that the truth may share the blame |
| any other pair | | **cannot tell**; each program's own result is still printed |

If a program is wrong in B at the same width and cells, its "wrong" in C is marked "the banks may be why".

**H** has no truth. Six readings (three arrivals, three depths), each judged at 15 m. They *agree* if they differ by ≤ 10 % of their mean (5 % for each program). If not, a program is *to blame* if its own change from 30 to 15 m goes towards the other and is at least half the difference, while the other's is under a quarter
(in a first-order scheme the error left is about as large as the last change). **Agrees**: all six agree. **One is wrong**: at least four readings blame it and none the other. **Cannot tell**: anything else, also if an arrival is missing or a run failed, at 30 or 15 m, or if the program that would be cleared is itself wrong in C or G at 30 m.
*Why the last:* H asks which program still moves. An error that does not shrink with the cells stands still, and serac's in slanting channels is of that kind (section 7); the axis of H lies at up to 38° to the grid. What is left of this weakness: a program near the truth that still moves can be blamed if the other's steady error shows in neither C nor G.

**How to say it.** One sentence for each of A, B, C, D, F, G and H, never a share of cases passed. Stored results already show that no sentence can say that 0.6.0 or 0.7.0 is right everywhere.

**What would speak for dropping serac's own solver.** A recommendation to the owner, not a decision, for each serac version. "Right" and "wrong" are the verdicts of step 1, so only scored sizes count, but a failed run counts at any size:
- **Recommend dropping it** if r.avaflow is right, or excused, wherever serac is right, **and** it is *better*: right in at least one of C, D, G at cells where serac is wrong, **and** H does not find r.avaflow wrong, **and** no r.avaflow run failed, **and** r.avaflow takes ≤ 10 times serac's processor time.
- **Recommend keeping it** if r.avaflow is wrong, where serac is right at the same cells, in at least two of the families A, B, C, D, F, **and** r.avaflow is not *better* in the sense above, **and** H does not find serac wrong, **and** no serac run failed. C and D count only where r.avaflow is right in B at that width and cell size: bad banks are one fault, not two.
- **Otherwise no recommendation.** If all conditions for dropping hold but the second (time aside), say where r.avaflow is better without deciding, and where serac failed; only if there is neither, say that it is as good and no better. If only the time is too long, advise r.avaflow as the reference.
- **D3 counts for neither side**, because a miss by r.avaflow is excused there. **G** makes r.avaflow *better* only if the two arrive within 10 % of their mean at 0° at the same cells: else being unchanged by turning may be being wrong at every angle.
- *Not alike, on purpose:* dropping asks r.avaflow to be right wherever serac is, so one "unclear" stops it; keeping asks for two faults. Dropping changes the project and keeping does not. **This makes "drop" harder to reach than "keep".**

The time is that of H at 15 m with one output at the end, both on the same machine and not emulated, without starting GRASS or converting grids. For serac that is its solver alone. For r.avaflow it is the whole command, as the shell counts it, with the little that it writes itself. It is one extra run of each program, after H at 15 m has worked. Of r.avaflow's it is only checked that a flow with the right volume came out; serac's has no time limit. Without it this condition is "not known" and nothing is recommended, neither dropping nor keeping. Why 10: the 884 runs of the planned ensemble take about 25 core-hours at 60 m (103 s each); ten times that is a few days on one machine.

**Both 0.6.0 and 0.7.0 are run and reported apart.** 0.7.0 was accepted on 31 December 2026 and is the solver of `main`; 0.6.0 is the one that is not in this tree. Nothing here asks to take that back, though the table may bear on it.

## 6. The run
**When.** After registration, and after the timing run of 0.7.0 has ended or been reported as unfinished (3 January 2027, 00:16 UTC at the latest). Manifest: `infra/jobs/ravaflow-comparison.yaml`.

**Recipe, as text. Not built; every line is unverified.**
1. Base `debian:trixie`, which lists GRASS 8.4.1. Install `grass`, `grass-dev`, `grass-doc`, `build-essential`, `python3-numpy`, `python3-pil`.
2. Fetch **revision 7** (`https://www.landslidemodels.org/r.avaflow/software/r.avaflow.40G.zip`, 152,294 bytes, 2 September 2025) and put its sha256 in the ledger. The author discourages older revisions, and it mends a fault with GRASS 8.4.1. Fallback: revision 6 from Zenodo with an older GRASS, and an amendment.
3. Unpack in an empty folder. Read its licence and install script first, and do not run that script, which wants administrator rights. In a GRASS location with plain XY coordinates: `g.extension extension=r.avaflow.40G url=<folder>`.
4. Run as an ordinary user, **without network**, with one work folder mounted, at most 2 processors and 4 GB of memory. Do not pass `v` (pictures). Pass `a` (speed grids) for A, S and P only; serac writes its speeds in every run, and they are read in the same ones. Write our own start scripts.

**Needs, all estimated.** Disk 15 GB: about 3 for the image, and for the raw files of one run, deleted once read, perhaps 5: r.avaflow writes more kinds of grid than are read, and how many is not known. **The machine used today has less free.** Memory 4 GB: the largest grid has about 100,000 cells. Processor: 86 runs make 3.8 × 10⁹ cell-steps (cells × time × a wave speed of 15 to 40 m/s / 0.4 cells). r.avaflow's rate is **not known**; 10⁵ to 10⁷ a second is assumed: 0.1 to 11 core-hours, more if emulated. serac: 1 to 2 core-hours for each version, assuming 1 µs a cell-step.

**Order.** (1) Write the grid maker and the reader; test the reader on exact fields and on fields spoiled by 4 and 6 %. **Done:** `scripts/runout_comparison_grids.py write` makes the 364 grids (40 MB, about a second, ASCII grids for `r.in.ascii`), whose checksums are in `grids.sha256` beside this file; the cases are in `src/serac/models/runout/comparison_cases.py` and the reader in `comparison_reader.py`. `scripts/runout_comparison_run.py` starts both solvers and refuses before registration. (2) Commit both. (3) Probes. (4) All serac runs. (5) r.avaflow: A, B, F, C, D, G, H, coarse cells first. (6) Judge everything in one go. The grids of a run are read when it ends, because they are too large to keep; the readings go into its row, and only its status is shown.
**Stopping.** At a probe that fits no reading; at 4 hours by the clock for one run; at 20 core-hours for each program and version. Never because of a result. What is left is reported as not run, and counts as failed. **Failed runs.** A run fails when the solver was reached. If the container, GRASS or serac's own program fails before or after it, that is mended, and nothing is counted. The same holds, for both, when the machine runs out of memory or disk, as far as that can be seen: if only a part of r.avaflow is killed, it looks like a crash. Output that is there and cannot be read is kept, and the reader is mended, without a new start; what cannot be read in the end counts as failed. Repeat a failed run once, unchanged. If it fails again, print "failed" and the last lines of its log. Settings are not changed to rescue it. If either program fails in more than 3 of the 15 cases at 30 m, the result is "comparison not done".
**Stored** in `reports/ravaflow_comparison/`: one row for each run (case, cells, program, version, readings, volume error, steps, processor time, status), the parameters as r.avaflow echoes them, checksums, versions, and our own scripts. Every r.avaflow row says "one phase, made-up ground". Not stored: raw grids, or anything of r.avaflow's. *Afterwards, never scored:* C3 at 60 m with `limiter=4`.

## 7. Would the limits catch what is known?
Arithmetic and **stored results only**: in `reports/runout/`, `verification_v*.json`, `arrival_effects_v*.json`, `independent_1d_v0.6.0.json` and `oblique_channels_v*.json` (the files of 0.7.0 and the last kind are on the branch of 40). In S, − is slow; in R, D and G, + is late.

| Case | 0.6.0, stored | Verdict on 0.6.0 | 0.7.0, stored |
|---|---|---|---|
| C1, C2, C3 at 60 m | S −18.2, −10.6, −19.2 %; R +7.2, +6.1, +12.0 % | **wrong, wrong, wrong** (limit 5 %) | S −3.1, −1.4, −3.9 %; R not stored |
| the same at 30 m | S not stored; R +6.5, +6.1, +14.9 % | cannot be "right"; "wrong" if S > 5 % | not stored |
| B, C4 | S −0.2 to 0.0 %; R (B3 only) ± 0.2 % | right | S the same |
| D1, D2, D3 at 30 m, median | −6.7, −8.5, −16.4 % | right, right, **wrong** (limits 9.3, 9.2, 11.4 %) | the same |
| F | 8.5, 4.9, 2.7 % at 60, 30, 15 m | right | the same |
| G at 60, 30 m | +73, +21 % | **wrong** | +67, +21 % |
- **So yes: the known error in slanting channels is caught at 60 m,** by at least twice the limit. **At 30 m that is not shown.** A limit of 10 % on arrival would have missed C1 and C2, because the front loses less than the flow behind it.
- *How the stored runs differ:* open lower end and no rim; R with banks of 150 m (S is equal at 30 and 150 m); G with first wetting at 2 cm; F at 10, 5 and 2.5 m cells and 12 s, the same problem six times smaller; D with the bed moved while water and station stayed, each place against its own reference.
- **The limits can fail another program:** D-Claw's stored speeds (`reports/runout_range/dclaw.json`) are 12 % too high in a straight channel two cells wide, and 2 to 10 % of the true speed in diagonal ones.
- **Wrong translations:** ζ without g changes the speed 3.13 times. δ entered as 0.005 degrees gives +10 to +15 % in A1. No Coulomb term gives +41 % or more in A2. All caught.
- **What slips through:** about 10 % in xi, and 6 % in mu. In F, gravity wrong by 10 % (error about 3 %); 20 % is caught (5.4 %). For H there is no check of power.

## 8. Before registering
(1) Pull request 40 is settled, or its commit named. (2) The reader and the grids exist and are tested (done, section 6). (3) 15 GB are free. (4) A commit changes the word PROPOSED at the top to REGISTERED and writes this file's hash into `PREREGISTRATION.sha256`, which a test and the programs compare. Later changes are amendments that say what had been seen; they change the hash too.
**Looked at when it was registered, 31 December 2026:** (1) Pull request 40 is merged, and the solver in this tree is 0.7.0. Solver 0.6.0 is that of commit `917f30d2c2eba5cc60967c44a2ef669bbfb39ce9`. The timing run of 0.7.0 has ended.
(2) The tests of the grid maker, the reader and the starting programs passed, and all 364 grids came out with their listed checksums. (3) 16.1 GB (10⁹ bytes) were free. (4) By the commit that holds this sentence.
**After registering, before any case of either program:** the probes are run, section 3 is checked against the parameter file that r.avaflow writes, and the probes decide what the friction value means, which time a grid carries and what an empty cell is. The steps are in `HOWTO.md`.

## 9. What the second agent found
It read the plan, the stored files, the manual and the paper, and ran nothing. The main faults of the first draft: serac could have been dropped for a program that is never better; H could not find r.avaflow wrong; D was scored at 60 m, where its own reference misses; D3 used the worst place of the grid without saying so;
some pairs of results had no verdict or two; and two people could not have built the same grids. It confirmed most quoted numbers. **Nobody has checked this corrected text again.**

## 10. Changes before registration
Made on 31 December 2026 by the agent that wrote the grid maker and the reader, when the text could not be carried out as written. **No solver had been run on these grids, and no result of r.avaflow existed.** The results of serac in section 7 were known. No limit was changed, except that a miss of 5 to 8 % by r.avaflow in A2 is now excused (19).

**Corrected, because a number was wrong**
1. *Stations of D.* 5,000 and 2,850 m became 4,980 and 2,820 m. The stored truths were computed there (`flight_bed()` in `scripts/runout_arrival_effects.py`).
2. *Places of the grid in D.* The bed was to be moved while water and station stayed. That is another problem at each place, and the plan has one truth. The stored references at the other places are not in any file, and finding them needs a run. So the grid moves, and everything else stays.
3. *Ground of D3.* Its stored truth belongs to a bed that begins 45 m into its first floor, which the plan did not say.

**Settled, because a sentence had two readings**

4. *Arrival:* the middle of the output interval. The first output after it would be up to 2 s late, not ± 1 s.
5. *Output times:* serac's steps do not stop at even seconds, and whether r.avaflow's do is not known. Both are treated alike.
6. *R:* the text did not say what happens when some cells near the station stay dry. Four fifths is the rule of the script that made the stored values. "Can only withhold" and "no arrival is wrong" contradicted each other; the second wins.
7. *Rim:* outside the ground, and one height. "The highest ground beside them" could also mean a height for each cell.
8. *Banks of D, ground of G beyond 420 m, speed in A and in the probes, centre in P4, greatest depth in H:* said nowhere, or not fully.
9. *Failed:* one failed run fails its case; what the volume is compared with; early end and values that are not numbers.
10. *A missing arrival* in D (median) and G (0° first), and in D3 for r.avaflow (excused like any other miss there).
11. *F* when a coarser run failed: it cannot be seen to fall, so it is not "right".
12. *G:* what e is a share of.
13. *H:* 10 % of the mean of the two, so that neither program is the measure. A run missing at 30 m matters as much as one at 15 m.
14. *Sizes that are run but were not named as unscored:* C and D at 15 m, F at 60 and 30 m.
15. *Recommendation:* "two families" is at least two; "at that width" is also at that cell size; what "as good and no better" means; and that an unknown time stops both recommendations.

**Found by a fresh agent**, which was given the plan, the code and the rules, and ran no solver. Its arithmetic was tried on made-up readings.

16. *Places of the grid in D, again.* 0, 15, 30 and 45 m are only two different places at 30 m cells, and one at 15 m. Quarters of a cell are four at every size, and the same as before at 60 m. The stored medians in section 7 have the old places.
17. *Keeping was too easy; this favoured serac.* serac could be wrong in C, D and G and blamed in H, and still be "kept" for two faults of r.avaflow. What stops dropping on one side now stops keeping on the other: being beaten, H, and a failed run. Bad banks are now counted once in D too.
18. *"As good and no better" was said when serac had crashed or was wrong only in A, B or F; this favoured serac.* So did "comparison not done" and the 20 core-hours, which looked at r.avaflow only.
19. *A2 favoured serac:* section 3 says that r.avaflow's equations may make it 3 % slow there.
20. *D3 and G favoured r.avaflow:* a hit counted and a miss did not (D3), and "unchanged by turning" counted as right (G).
21. *H favoured the program whose error stands still.* It can no longer clear one that is wrong in C or G.
22. *Empty cells* were read as dry, which only r.avaflow's grids could have gained from. *Output times* that are not even seconds had no rule, and in A2 one second is 5 %.
23. *Said more fully:* what the processor time includes, that the timing run is extra, and how much water G and C4 hold.

**Changed by the agent that wrote the programs that start the solvers**, on 31 December 2026, still before any run. The manual (the text of its page) and the paper were read again; the package was not. No limit was changed.

24. *When the probes run.* Section 8 wanted to know before registering what only the probes show, and section 6 runs them after. They run after. Both programs wait for their decision, serac too.
25. *"Read everything in one go"* could not be done, because the raw grids of a run are deleted before the next.
26. *Speeds that r.avaflow does not show.* By default it shows none in water under 1 m. The value is now 0.02 m. The manual calls it the least depth "for the display of velocities and the computation of maximum velocities". That it does not act on the flow is an assumption.
27. *Named as differences for the first time:* the first step, serac's bounds on speed and step, solid and fluid, and that serac always writes its speeds.
28. *The probes decide more:* the time on a grid, empty cells, and the direction of the speeds that come out. The plan asked for the first two and gave no rule. The last was not tested, and S in the slanting channels reads it. The decision holds for the image and the translation it was made with. 0.25 s is half of what A2 could bear at its first reading.
29. *Processor time of r.avaflow:* the whole command, because nothing finer can be relied on. This is slightly against r.avaflow.
30. *Disk for one run:* 2 GB counted only the grids that are read.
31. *What a failed run is,* and which clock the 4 hours are on.
32. *Solver 0.7.0* is run as three files (`params.py`, `solver.py`, `solver_kernel.py`) of the commit that section 8 must name, with everything else as it is here.

**Found by a second fresh agent**, which was given the plan, the manual's address, the code and the rules, and ran no solver.

33. *An output may lie 2 s from the time that is read,* not 1 s, and the limit of 4 s between outputs holds for arrivals only. In A2 at 60 m r.avaflow's step from rest may take 5.4 s and later ones 1.9 s. The run would have had no verdict, for a reason that is no fault: the speed is compared with the formula at its own time.
34. *A full machine, unreadable output and the timing run* had rules that differed between the programs or none.
35. *The fourth threshold:* item 26 first claimed that the manual rules out an effect. It does not.
36. *In the programs, not in this text:* the probes' decision was tied to nothing, a second release of r.avaflow would have started everything afresh, running could go on after the result was written, and lost rows went unnoticed. All four now refuse.

**Nobody has checked the text or the programs again after 33 to 36.**

**Changed by the agent that registered the plan**, before registration and before anything was run or built.

37. *Bounds on the container:* 2 processors, 4 GB and the lowest priority, because the machine is shared. 4 GB is what section 6 already estimated. If memory runs out, that is the machine's fault, as before. No limit, case or setting was changed.

## 11. Amendments after registration
**Amendment 1, 31 December 2026,** by the agent that registered the plan, before any probe had given a grid.
*Seen until then:* r.avaflow refused all five probes, twice each ("Please revise the definition of flow release"; ten rows in `rows.jsonl`). After that it was tried on small made-up grids that are not in the plan, to learn what it accepts and why it ended with an error. Seen there: whether it ended, which files it writes, and its summary table. In one of them the volume fell by a fifth within 1 s; its water lay against a steep rim. Nothing was changed because of that.
No case and no serac run had been made. No limit, case, measure or friction value was changed.
1. *Name of the release.* The option is `hrelease`, from the program's own list of options. The manual says `hrelease1`, which revision 7 refuses for one phase. The names of the speeds, `vinx1` and `viny1`, stay.
2. *Flag `e`* ("Model execution") is given. With neither `e` nor `v` it also draws pictures, and ends with an error where R is missing.
3. *Recipe, section 6.* It builds, as `infra/docker/ravaflow/Dockerfile`: also `git` and `ca-certificates`, without which `g.extension` stops, and one small library of our own. GRASS 8.4.1 keeps small maps in memory, and its function `Segment_release` fails for them, which r.avaflow calls at its end. The program then stopped with a memory fault after all its work,
with its summary file empty. This is a fault around the solver, which section 6 allows to mend: `segment_release_guard.c` gives such memory back as GRASS's own `Segment_close` does. Nothing of r.avaflow was opened or changed for it. The place was found from a stack trace, and the cause in GRASS's source.

**Amendment 2, 31 December 2026,** by the same agent, after the five probes had run once and `decide` had stopped without looking at a speed ("its corner is at (-30.0, -30.0), not at (0, 0)").
*Seen until then:* the parameters that r.avaflow repeats, the headers of its grids, and its grids at the start. No case and no serac run had been made. No limit, case, measure or friction value was changed.
1. *Place of the grid.* r.avaflow writes `xllcenter 0.00`, which is the corner of the grid under the name of the first cell's centre. The grid itself is not shifted: in all five probes its copy of the bed and the depth at the start are equal to the given ones in every cell.
The reader now takes both meanings, and refuses a run whose copy of the bed is not the given one, cell by cell.
2. *Parameters compared* (step 6 of `HOWTO.md`): all are what was told, and pictures are off. Angles and gravity are shown with two decimals (1.15 for 1.1457628, 9.81 for 9.80665). On a small grid outside the plan 1.1457628 and 1.1499 degrees gave different depths, as did gravity 9.80665 and 9.81: more digits are used than are shown.
3. *Speeds at the start* are shown as 0 also where a speed was given (P4). Nothing is read at that time. Whether the given speed acts is what P4 tests.

**Amendment 3, 31 December 2026,** by the same agent, after the probes had run under amendment 2 and `decide` had said stop: "P3: its speed fits neither clock".
*Seen until then:* everything in the grids of the probes. No case and no serac run had been made. No limit, case or friction value was changed. **Item 2 was written after its need was seen.**
1. *What the grids of speed hold.* The manual says that `vflowx` and `vflowy` are speeds in x and y, in m/s. They are not. In every cell of the five probes with more than 0.5 m of water faster than 0.5 m/s the two together are 0.994 to 1.001 times `hflow` times `vflow`, while they are 0.5 to 6.6 times `vflow` alone: they hold depth times speed.
P4 shows the directions: `vflowy` points east, and `vflowx` south. The speeds that go in point east and north as section 3 took it: the block moved as pushed, to within 1 m. The reader now divides by the depth and turns the axes. The third grid, `vflow`, is a speed; it is not used, because it has no direction. No source was read for this.
2. *Volume in a probe.* It grew by 3.1 % (P3), 5.5 % (P1) and 9.0 % (P2), along the cliffs of the rim; in the middle of P3 the depth stayed 4 m. In P4, where no water touches the rim, it kept to 0.01 %. Section 3 asks nothing of the volume of a probe unless it has empty cells, and there were none. The 2 % of section 5 are "for each case".
The program that decides had used them for the probes too, and would have stopped there. The text wins over the code, so it now reports the number and goes on. **For every case the 2 % stand unchanged**, and what was seen here makes it likely that r.avaflow fails them wherever water runs along a steep bank.
3. *Output times.* Its steps do not stop at the times that were asked for, and one step may be longer than 2 s. The nominal time is therefore wrong, and the summary file has the true one to 0.1 s.
