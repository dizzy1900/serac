# Can the solver be cured of its slow start on steep slopes? The plan

1 January 2027. Solver `serac-swe-voellmy` v0.7.0. **NOT r.avaflow.**

Written and committed before any program for it existed and before any run. An AI agent wrote it. No person has reviewed it.

**Question.** On a 20 % slope at 60 m cells v0.7.0 is 7 to 8 % too slow ten seconds after the start (gap 218). The cause is
known: long time steps while the flow gathers speed, and friction that is first order in time. Not known: what that does to an
arrival far down a valley, and whether a cheap mend exists.

**Rules.** Every bed is made up. Nothing is run on real ground or on a bed of the Langtang corridor, and no Langtang arrival or
reach is read, computed or written. `solver.py`, `solver_kernel.py`, `params.py`, every bound, stored record and registered plan
stay as they are. Mends are switches in `src/serac/models/runout/solver_mend.py`, all off. Nothing is adopted here.

## 1. What is expected, worked out on paper

**One column.** A wide sheet of depth `h` on an even slope obeys `u' = G - K u^2` while it moves, with
`G = g cos(theta) (tan(theta) - mu)` and `K = g / (xi h)`. From rest `u = U tanh(t / T)`, `U = sqrt(G / K)`, `T = 1 / sqrt(G K)`.

v0.7.0 adds the drive, takes off the Coulomb part, and takes the turbulent part at the new speed. In one column that is the
backward Euler rule, `u1 = u0 + dt (G - K u1^2)`. To first order in the step it solves `u' = f + (dt / 2) f f'` with
`f = G - K u^2`, and the error this leaves is, for a constant step,

    e(t) = (dt / 2) u'(t) * integral of f' = -dt G sech^2(t / T) ln cosh(t / T)

For the case A2 (slope 0.2, `mu` 0.1, `xi` 500, 2 m deep) `U` = 9.90 m/s and `T` = 10.3 s, so at 10 s the error is 2.3 % for each
second of step. The error goes to nothing as the sheet reaches its full speed.

**How far behind it falls.** The integral of `e` is `-(1 - ln 2) U dt = -0.31 U dt`. The fluxes carry mass with the speed from the
start of the step, which loses `dt (u_end - u_start) / 2` more, `-0.5 U dt` from rest to full speed. Together **about
`0.8 U dt`, once, and it does not grow with distance.** As a time it is 0.8 of a step, and early steps are longer than later ones,
because they are set by `dx` over the speed of that moment. At 60 m cells that is of the order of one to a few seconds. So the
expectation, to be tested and not assumed: **a few seconds late at every station, so per cents at 2 km and a few thousandths at
40 km.** It can be wrong, because a front is not a column: it thins, it takes up water at rest, and the steps are set by the
fastest cell and not by the front.

## 2. First: the known numbers

On the ground of A2, without its reader, solver v0.7.0 must again be 6.9 % slow at 60 m and 3.4 % at 30 m after 10 s with a CFL
number of 0.45, and 0.8 and 0.4 % with 0.05 (to 0.1 point). **If it is not, the work stops here and says so.**

## 3. What is measured

### 3.1 One column, against closed formulas

| | Case | Exact |
|---|---|---|
| E1 | From rest on 3, 5, 10, 20 and 30 % with `mu` at a tenth and at a half of the slope, `xi` 500, depth 2 and 10 m; speed at 10, 20 and 40 s | `U tanh(t / T)` |
| E2 | The same without turbulent friction (`xi` 1e12), slope 20 %, `mu` 0.1 | `G t` |
| E3 | Coming to rest: 5 and 15 m/s, 2 m deep, on level ground with `mu` 0.05 and 0.2 and on 5 % with `mu` 0.1, `xi` 500; when it stops, and how far it went | `u = U' tan(a - t / T')`, and its integral |
| E4 | A film 5 cm deep from rest on 20 % with `mu` 0.1 and 0.02 | as E1 |

Speed is read at the solver's own output times against the formula at those times, in the middle of a sheet that is too long for
its ends to be felt. Cells 60 and 30 m.

### 3.2 Arrival down smooth valleys

Ground along the flow, uniform across it: even slopes of 3, 5, 10 and 20 %, and one that flattens from 20 % at the head to 2.5 %
over 10 km and stays there. A block 1,000 m long and 20 m deep, at rest at the start. Friction: on 3 % `mu` 0.01, on 5 % 0.02, on
10 % 0.05, on 20 % 0.1, on the flattening one 0.02; `xi` 500 everywhere. Stations 2, 5, 10, 20 and 40 km below the lower edge of
the block. Arrival is when the mean depth over the 60 m from the station passes 0.5 m, as `ARRIVAL_EFFECTS.md` reads it.

- Solver at 60 and 30 m with its CFL number at 0.45, 0.2, 0.1, 0.05 and 0.025, and with short steps (0.05) for the first 30, 60 and
  120 s only, which separates the start from the rest of the way.
- **Two references.** (1) The solver at 15, 7.5 and 3.75 m cells with CFL number 0.05 (0.1 at 3.75 m). (2) The independent scheme
  of `scripts/runout_independent_1d.py` at 7.5, 3.75 and 1.875 m. On an even slope it is given the solver's equations exactly, by
  `g cos(theta)` for gravity and `xi cos(theta)` for `xi`. On the flattening valley both are run without the cosine. If the two
  differ by more than 1 % at a station, that station is called not settled there and both are given.
- As a check on both: far from the start the front of a finite volume `V` (m2) on an even slope obeys
  `dX/dt = C sqrt(3 V / X)`, `C = sqrt(xi (sin - mu cos))`, when inertia and pressure are small. Time between two far stations is
  set beside it. It is a check of size and not a reference.

For every station: **whole error** = arrival at CFL 0.45 against the reference; **from the steps** = arrival at 0.45 less arrival
at 0.025 on the same cells; **what stays** = the rest. In seconds and per cent.

## 4. The mends, each with its derivation

**Exact friction (`exact friction`).** `u' = G - K u^2` with constant `G` and `K` has a closed answer over any step. With
`z = dt sqrt(|G| K)` and `r = tanh(z) / z` for `G > 0`, `1` for `G = 0`, `tan(z) / z` for `G < 0`:

    u1 = (u0 + G dt r) / (1 + K u0 dt r)

which is the addition rule of `tanh` and of `tan` in one line. For `G < 0` motion ends within the step when `u0 + G dt r <= 0` or
`z >= pi / 2`, and `u1 = 0`. `U` is a fixed point. For small `z` it is the rule of v0.7.0 to first order. A sheet at rest whose drive
is below `mu` stays at rest under exactly the same condition as today. With velocity as a vector: the solver hands friction the
velocity `V` after fluxes and drive, and the change `D` that the drive made in this step. Along the direction of `V` the speed
before the drive is `s = max(0, (V - D) . V / |V|)`, the drive is `(|V| - s) / dt`, and the rule is used with these. The direction
stays that of `V`, as today. If drive and velocity lie on one line it is exact; otherwise it is first order, as today. It holds no
number.

**Centred drive (`centred drive`).** The solver moves mass with the old speed, then changes the speed with the new depth. That is
the symplectic Euler rule, and it differs from the second-order kick-drift-kick rule (Strang 1968, Stoermer-Verlet) only by where
half of the first kick goes. So: half the drive and friction, `dt / 2`, on the state at the start of the step, with the surface
gradient found at the end of the step before (it belongs to the same depth, so it costs nothing); the fluxes for `dt`; then the
gradient of the new depth and the other half. In the first step the gradient is taken from the water at rest. This needs a friction
rule of second order to give second order, so it is tried with the exact friction and alone. Fluxes stay first order in time. It
holds no number.

**Limit on growth (`growth <f>`).** `dt <= f S / (dS/dt)`, with `S` the largest `|U| + c` of the flow and `dS/dt` its growth over the
step before, and no limit while `S` does not grow. In the first step, where nothing is known, `g` stands for `dS/dt`. By section 1
the error of a step is `dt f'(u) / 2` and `dt` is then `f u / u'`, so the error falls with `f`. The number `f`: the only one that the
solver already has is its CFL number (the state may change by no more than that share of itself); 0.1 and 0.05 are run to show what
a smaller one costs and gains. They are choices, and will be called so. No value is picked by which cases pass.

**Short steps throughout** (CFL number 0.2 and 0.1) for comparison: it needs no new code.

**Together**: exact friction with centred drive; exact friction with the limit on growth; all three. Anything better that is found
on the way is added and marked as added after the plan.

Every switch runs the reference step. A mend that only sets the step runs with the compiled step too. Steps are counted and the
time per step is measured against the same step of v0.7.0, three repeats, the median. The machine is shared, so times are rough and
step counts are not.

## 5. What counts as mended

All of these, by one setting:

1. E1, E2 and E4: within 1 % of the formula at every time read, at 60 and 30 m.
2. E3: the stopping time and distance are no further from the formula than in v0.7.0 by more than 1 % of it.
3. Valleys: at every station where the steps change the arrival by more than 0.5 %, that part is at least halved; nowhere does it
   grow by more than 0.5 points.

**Partly mended**: 1 holds for the 20 % slopes only, or 3 holds and 1 does not.

## 6. What counts as harm

Reported first and before anything that got better. Nothing is explained away.

- **A solver test that v0.7.0 meets is missed.** All tests of the five files `test_runout_solver.py`, `_acceptance`, `_channels`,
  `_pools` and `_compiled` are run with known misses shown as misses, before and after, by the reference step. Every test whose
  outcome changes is named, in both directions. For a test that stays missed, the number in its message is compared where it has
  one, and named if it is worse by more than one point.
- **The four faults of `SOLVER_MEND.md`** (pass, pools, drops, slab beside a drop), on its beds at 60 and 30 m: the error grows by
  more than one point, an arrival appears or vanishes, or more than 30 m2 collects in a trough that got less before.
- **Rest.** A lake over uneven ground moves, or a slab below its yield slope does. Bound: what v0.7.0 does, which is nothing.
- **Stopping.** A slug that runs out on level ground stops more than one cell from where v0.7.0 with CFL number 0.025 stops it, if
  v0.7.0 with 0.45 does not.
- **Thin films.** A film of 1 cm to 10 cm on a slope, started at rest and started faster than it can go, gains speed above the
  larger of its start and its full speed, or reaches the clip of 120 m/s where v0.7.0 does not.
- **Water that swings** in a smooth bowl without friction gains energy beyond what v0.7.0 allows (1 %).
- **Mass** is not kept to rounding, or depth is mended below zero more often than in v0.7.0.

A mend that makes a pass pass and a failure fail somewhere else is named as that. A mend that harms by this list is not recommended
for adoption as it stands, whatever it mends; the recommendation says what it does.

## 7. Recommendation, and the independent check

ADR-0047 (proposed) says: adopt one as a new solver version, or leave it. The owner decides. Weighed are the size in an arrival, the
harm, the cost in steps, and what would have to be measured again. One fresh agent of another model gets this plan, the diff and the
rules, and tries to refute the result. What it finds is corrected and listed.

## 8. Limits known before any run

- One dimension, smooth ground, one shape of release, one arrival threshold. A real valley bends, narrows and has steps.
- The independent scheme has the same friction rule, first order in time, but at steps some 50 to 100 times shorter.
- The solver's fine-cell runs are the same program, and share its faults.
- The switches have no compiled form.
- Nothing here says that a modelled arrival is right for a real flow. Nothing is compared with a measurement.

**Resources.** At most three processes, 15 core-hours and 500 MB.

---

*Added after the runs, 1 January 2027, and nothing above changed: nothing in this plan uses the stored ensemble, which is from solver
v0.2.0. `validate-runout` asks every page in this folder to say so.*
