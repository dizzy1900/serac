# serac's runout solver against r.avaflow: proposed pre-registration

**Status: PROPOSED.** Nothing here is registered, built or run, and no r.avaflow result on these cases has been seen. The owner or a later session registers it (section 8). Written on 31 December 2026
by an AI agent; a second AI agent tried to refute it (section 9). **No person has reviewed it.** It is rank 5 of `docs/STATE_OF_THE_ART.md`. No event, no real valley, nothing about Langtang.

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

**The trap.** The paper prints the turbulent term as u|u| / (h ζ), **without g**. Read literally, ζ = xi / g. But the manual's example is 1000, which is usual for xi, and the Manning term is printed without g as well. The two readings differ by a factor of 3.13 in speed.
Neither is assumed: P1 decides. The order of the three values for one phase is also inferred, from the nine-value form of the manual.

**Differences that remain**
1. *Curvature.* r.avaflow adds it to the weight that carries Coulomb friction; serac does not. Zero on even slopes; small in D, where mu is 0.004.
2. *Slope.* If r.avaflow works with thickness across the slope, its speed is lower by √cos θ: 0.02 % on 3 %, 1 % on 20 %.
3. *Scheme.* r.avaflow: central differences on a staggered grid (TVD-NOC), which its authors say smooths fine detail. serac: HLL fluxes, a centred surface gradient, links across corners.
4. *Order.* serac limits the slope of depth only, and is first order at fronts.
5. *Banks.* serac treats a dry bank above the flow as a wall. How r.avaflow does is not in what was read.
6. *Drag between phases, virtual mass, viscosity:* do not act with one phase and the fast-flow model. *Grid edge:* not documented as far as read, so every bed has a closed rim and is measured before the edge matters.

**Probes, run first, never scored, serac not involved.** Even slopes or level ground, 60 m cells, 1,200 m wide.
- **P3** (δ and g): slope 10 %, 4 m, mu 0.02, third value 0, from rest. Exact: 15.61 m/s after 20 s.
- **P1** (ζ): the same with 500, for 100 s. Exact: 12.62 m/s if ζ = xi, and about 38 m/s if ζ = xi / g.
- **P2** (both): mu 0.06, 100 s. Exact: 8.92 m/s, or about 25.
- **P4** (directions): a 4 m block, no friction, level ground, given 10 m/s east, then north. Its centre must move 200 m that way in 20 s.

Each must be within 5 % of one reading, P1 and P2 of the same one. If ζ = xi / g, that value is entered and P1 and P2 are repeated. **If a probe fits neither, stop:** the source is read, an amendment says what was found, and nothing is scored before it.

## 4. The cases

Both programs get **the same depth, speed and bed grids**. Cells 60 and 30 m for all; 15 m too for C, F and H. Banks stand 30 m above the channel (150 m in D). h = depth, W = width, T = time measured. *Rest*: starts at rest. *Speed*: starts at the exact speed.

| Case | Ground | Start and friction | Read | Truth |
|---|---|---|---|---|
| **A1** even slope | 3 %, 7,200 × 1,500 m | 8 m, rest; mu 0.005, xi 1000 | speed at 58 and 150 s | exact: 14.139 tanh(t / 57.70) m/s |
| **A2** steep slope | 20 %, 3,000 × 1,500 m | 2 m, rest; mu 0.1, xi 500 | speed at 10 and 40 s | exact: 9.902 tanh(t / 10.30) m/s |
| **B1–B3** straight channel | 3 %, 6,000 m; W 60, 120, 240 m | as A1; two runs, S and R below | S, R | S exact; R below |
| **C1** slanting | as B, W 240 m, 5.711° to the grid | the same | S, R | the same as B: turning the grid changes nothing |
| **C2, C3, C4** | 14.036° and W 240 m; 14.036° and 120 m; 45° and 240 m (a control) | the same | S, R | the same |
| **D1** low drops | level floors, 4 m down over the last 60 m of every 240; W 240 m, 9 km | 15 m at x 300–1,140, rest; mu 0.004, xi 500 | arrival at 5,000 m | 688.1 s ± 0.6 % |
| **D2** | 12 m over the last 60 m of every 600 | the same | the same | 1,140.3 s ± 0.7 % |
| **D3** cliffs | 60 m over the last 30 m of every 600; grid moved 45 m | 10 m at x 240–960, rest; same friction | arrival at 2,850 m | 586.6 s ± 1.2 % |
| **F** dam break | level, 6,000 × 300 m | 10 m on one half, rest, no friction | depth at 72 s | exact (Ritter) |
| **G** V valley across the grid | sides 0.3, slope 5 %, 6,000 m; at 0° and 20° | water level 24 m above the axis, 200–1,200 m; mu 0.03, xi 800 | arrival at 4,500 m, up to 900 s | each program's own arrival at 0°, same cells |
| **H** winding valley | axis y = 300 sin(2πx / 2,400) m, falling 5 % in x; sides d² / 400, d = distance across | as G, x 200–1,200 | arrival and greatest depth at x = 2,400, 3,600, 4,800 m, up to 900 s | **none** |

- **S**: the whole channel starts full at the exact speed. Read at 150 s, over cells within 1.5 cells of 4,500 m: Σ h (speed along the channel) / Σ h, over 14.139 m/s.
- **R**: the first 1,800 m start full at that speed. When is the front 3,000 m farther? Truth 201.2 s (independent one-dimensional scheme, 3.75 m cells, ± 0.02 %).
- **Arrival**: first time deeper than 0.5 m. In R, the line through the arrivals of cells within 120 m of the station; in D, the mean over 60 m from the station; in G and H, the earliest cell within one cell of the station.
- Output every 2 s for arrivals, so ± 1 s; every 10 s otherwise. C at 15 m is reported without a verdict.
- The truth of R and D comes from `scripts/runout_independent_1d.py`, stored in `reports/runout/arrival_effects_v0.6.0.json`. It shares no code with the solver, but **the same project wrote it**, and it solves serac's equations without cos θ.

**Why these.** A: a program that ignores friction and gravity would pass S by coasting, and fails A. A, B, C4, F: serac 0.6.0 is right. C1–C3, D, G: it is **known to be wrong**. A, B, C, F have an exact answer. H is the only one whose outcome nobody can guess.
**Left out:** a one-cell channel joined only at corners. serac has special links for it, a four-neighbour scheme sees a dam, and the true ground is not defined.

## 5. Measures, limits and verdicts

For one program, one case, one cell size. Limits are the same for both programs.

| Case | Right | Wrong | Reason for the limit |
|---|---|---|---|
| A | both times off by ≤ 5 % | either > 5 % | 5 % of speed is 3 minutes in an hour of travel. serac's tests have used it since before this plan. It is 5 times the largest known difference in the equations |
| B, C | S **and** R off by ≤ 5 % | S **and** R > 5 % | the same. S sees one place and R the way there; one fault should show in both |
| D | arrival off by ≤ 10 % − e | > 10 % + e | twice 5 %, because the truth is computed. The bound of the solver's own tests. e = the ± of the table plus 1 s |
| F, at 15 m | depth error (L1) ≤ 5 % **and** falling at each finer grid | > 5 %, or not falling | the wave is then 143 cells long |
| G | 20° off its own 0° by ≤ 10 % − e | > 10 % + e, or nothing arrives | as D; e = 1 s for each arrival |

F's error is Σ|h − exact| / Σ exact between −0.9 and 2.2 wave speeds times 72 s. Between "right" and "wrong", or if B and C split, the program is **unclear** there. A run that loses or gains more than 2 % of its volume cannot be right.

**Verdict per case and cell size** (A, B, C, D, G at 60 and 30 m; F at 15 m), for each serac version:

| serac | r.avaflow | Verdict |
|---|---|---|
| right | right | **serac's solver agrees here** |
| wrong | right | **serac's is wrong here** |
| right | wrong | **r.avaflow is wrong here** |
| wrong | wrong | **both are wrong here**, with the sign of each |
| unclear, failed or not run in either | | **cannot tell** |

- *Banks or slant?* A program that is wrong in B at the same width and cells gets "wrong, the banks may be why" in C, and "cannot tell" in D.
- *Cliffs.* In D3 the equations differ (curvature, path over the cliff), so a miss by r.avaflow there is "cannot tell". The truth solves serac's equations, so a miss by serac stays a miss.
- *Suspect truth.* If in D both miss the truth to the same side and lie within 5 % of each other, the verdict is "cannot tell": the truth may be at fault.
- *H.* **Agree** if all three arrivals and depths differ by ≤ 10 % at 30 **and** 15 m (5 % for each program). If not, one program is wrong only if from 60 to 15 m it moves towards the other by more than half of their difference at 60 m, while the other moves < 5 %. Otherwise cannot tell.

**In one sentence.** "serac's solver agrees with r.avaflow" may be written only if A, B, C, F and H all agree and serac is wrong nowhere. **Stored results already rule that out for 0.6.0 (C, D, G) and for 0.7.0 (D, G).** Report the table, never a share of cases passed.

**What would speak for dropping serac's own solver.** A recommendation to the owner, not a decision, made for each serac version:
- **Recommend dropping it** if r.avaflow is right wherever serac is right, H does not find r.avaflow wrong, no r.avaflow run failed, and its processor time over all scored 30 m runs is ≤ 10 times serac's. (At 60 m one long corridor run took 103 s, so 884 runs take about 25 core-hours. Ten times that is a few days on one machine; more is not.)
- **Recommend keeping it** if r.avaflow is wrong in two or more of the families A, B, C, D, F, G where serac is right at the same cells.
- **Otherwise no recommendation.** If only the time is too long, recommend r.avaflow as the reference and serac's as the fast one.

**Q2 stays open.** Both 0.6.0 (`main`) and 0.7.0 (branch of pull request 40, if not merged) are run and reported apart. Nothing here says which to accept. The owner should know that the table may bear on Q2.

## 6. The run

**When.** After the timing run of 0.7.0 has ended or been reported as unfinished (3 January 2027, 00:16 UTC at the latest), and after registration. The manifest is `infra/jobs/ravaflow-comparison.yaml`.

**Recipe, as text. Not built; every line is unverified.**
1. Base `debian:trixie`, which lists GRASS 8.4.1. Install `grass`, `grass-dev`, `build-essential`, `python3-numpy`.
2. Fetch **revision 7** (`https://www.landslidemodels.org/r.avaflow/software/r.avaflow.40G.zip`, 152,294 bytes, 2 September 2025). Record its sha256 in the ledger. The author discourages older revisions, and revision 7 mends a fault with GRASS 8.4.1. Fallback: revision 6 from Zenodo, with an older GRASS and an amendment.
3. Unpack in an empty folder. Read its licence and install script before running anything. Do not run the install script, which asks for administrator rights.
4. In a GRASS location with plain XY coordinates: `g.extension extension=r.avaflow.40G url=<folder>`.
5. Run as an ordinary user, **without network**, with only one work folder mounted. Visualisation off (flag `v`); speed grids (flag `a`) only for A and S. Write our own start scripts.

**Needs, all estimated.** Disk 15 GB: about 3 for the image and at most 2 for the grids of one run, deleted once read. **The machine used today has less than that free.** Memory 4 GB: the largest grid has about 100,000 cells.
Processor: all cases and cells make 2.2 × 10⁹ cell-steps (cells × T × a wave speed of 14 to 40 m/s / 0.4 cells). r.avaflow's rate is **not known**; 10⁵ to 10⁷ cell-steps a second is assumed, which gives 0.1 to 6 core-hours. An emulated processor may be several times slower. serac: under 1 core-hour for each version, assuming 1 µs a cell-step.

**Order.** (1) Write the program that makes the grids and the one that reads results; test the reader on exact fields and on grids spoiled by 4 and 6 %. (2) Commit both. (3) Probes. (4) All serac runs. (5) r.avaflow: A, B, F, C, D, G, H, coarse cells first. (6) Read everything in one go.

**Stopping.** At a probe that fits no reading; at 4 hours for one run; at 20 core-hours for r.avaflow in all. No other reason, and never because of a result. What is left is reported as not run.

**Failed runs.** A crash, no output, a value that is not a number, or the time limit. Repeat once, unchanged. If it fails again it is "failed" in the table, with the last lines of its log. Settings are not changed to rescue it. If more than 3 of the 15 cases (A1, A2, B1–B3, C1–C4, D1–D3, F, G, H) fail at 30 m in r.avaflow, the result is "comparison not done".

**Stored** in `reports/ravaflow_comparison/`: one row for each run (case, cells, program, version, readings, volume error, steps, processor time, status), the parameters as r.avaflow echoes them, checksums of inputs and package, versions, and our own scripts.
Every r.avaflow row says "r.avaflow 4.0G revision 7, one phase, made-up ground". Not stored: raw grids, or anything of r.avaflow's.

**After the scored runs only, never scored:** C3 at 60 m with `limiter=4`, to see how much the limiter matters.

## 7. Would the limits catch what is known?

Arithmetic and **stored results only**. Sources in `reports/runout/`: `verification_v0.6.0.json`, `arrival_effects_v0.6.0.json`, `independent_1d_v0.6.0.json`; on the branch of 40 the files for 0.7.0 and `oblique_channels_v*.json`. + is late.

| Case | 0.6.0, stored | Limit | Verdict on 0.6.0 | 0.7.0, stored |
|---|---|---|---|---|
| C1 | S −18.2 %; R +7.2 % (60 m), +6.5 % (30 m) | 5 % | **caught** at 60 m | S −3.1 % |
| C2 | S −10.6 %; R +6.1 %, +6.1 % | 5 % | **caught**, R by one point only | S −1.4 % |
| C3 | S −19.2 %; R +12.0 %, +14.9 % | 5 % | **caught** | S −3.9 % |
| C4, B | S 0.0 to −0.2 %; R (B3) ± 0.2 % | 5 % | right, as it should be | S 0.0 to −0.2 % |
| D1 | −19.2 %, −7.3 % | 10 % | caught at 60 m, right at 30 m | the same |
| D2 | −14.1 %, −7.3 % | 10 % | caught at 60 m, right at 30 m | the same |
| D3 | −43.4 %, −22.0 % | 10 % | caught at both | the same |
| F | 8.5, 4.9, 2.7 % at 60, 30, 15 m | 5 % at 15 m | right | the same |
| G | +73 %, +21 % | 10 % | caught at both | +67 %, +21 % |

- **So yes: the known error in slanting channels is caught at 60 m**, by both measures in all three. At 30 m S is not stored; R alone says so.
- **An arrival limit of 10 % would have missed it** in C1 and C2: the front loses less than the flow behind it. That is why S is there and the limit is 5 %.
- *From what the stored numbers differ:* R was stored with banks of 150 m (S is equal at 30 and 150 m), and G with first wetting at 2 cm instead of 0.5 m. F was stored at 10, 5 and 2.5 m cells and 12 s, which is the same problem six times smaller, apart from the least depth.
- **Can the limits fail another program?** Yes. D-Claw's stored speeds (`reports/runout_range/dclaw.json`) are 12 % too high in a straight channel two cells wide, and 2 to 10 % of the true speed in diagonal ones.
- **What a wrong translation does.** ζ without g: speed × 3.13. δ entered as 0.005 degrees: +9 % in A1. No Coulomb term: +41 % in A2. All caught.
- **What slips through.** An error of up to 10 % in xi (5 % in speed), or in mu in A2. In F, gravity wrong by 10 % (error 2.8 %); 20 % is caught (5.4 %). H has no check of its power.

## 8. Before registering

1. Pull request 40 is settled or its commit named. 2. The reader and the grids exist and are tested. 3. Somebody confirms that 15 GB are free. 4. Section 3 is checked against the parameter file that r.avaflow writes. 5. The registration is a commit that changes PROPOSED to REGISTERED and pins this file's hash in a test.
Later changes are amendments that say what had been seen.
