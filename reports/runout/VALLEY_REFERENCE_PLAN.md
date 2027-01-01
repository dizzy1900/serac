# A reference for flow in valleys with sides: the plan

1 January 2027. Written by an AI agent (Claude) **before any program of this work existed and
before any comparison was made**. Solver `serac-swe-voellmy` v0.7.0. **NOT r.avaflow.** **No person
has reviewed this plan, and no specialist has seen it.**

> Every bed will be made up. Nothing is run on real ground or on any bed of the Langtang corridor,
> and no Langtang arrival or reach is read, computed or written. `solver.py`, `solver_kernel.py`,
> `params.py`, every contract, bound, default and registered plan stay as they are. What is built
> is research code that nothing uses. The stored ensemble is from solver v0.2.0 and plays no part.

## 1. The question

In a valley with sides the solver has only ever been compared with itself on finer cells, and that
has not converged in three V-shaped valleys at 2.5 m (gap 208). The rows of
`SOLVER_ERRORS.md` for smooth valleys and gorges say so in their reference column: "this solver
... not independent". The independent scheme that exists (`scripts/runout_independent_1d.py`) runs
along a strip and has no sides. So nobody can say how wrong an arrival in a valley is.

This plan builds a second program for the same equations in two dimensions, on a mesh that follows
the valley, shows on cases with known answers that it is right, and only then compares.

## 2. The equations

The same as the solver's (`solver.py`, "Governing equations"), without entrainment:

    d(h)/dt  + div(h U)               = 0
    d(hU)/dt + div(h U U)             = - g k h grad(h + b) - h a_f U / |U|
    a_f = mu g cos(theta) + g |U|^2 / (xi h)

`h` is the vertical depth, `U` the horizontal velocity, `b` the ground, `theta` the steepest slope
of the ground, `cos(theta) = 1 / sqrt(1 + |grad b|^2)`. `k` is the factor on gravity and pressure,
and it also stands in the wave speed `sqrt(g k h)`.

**The factor `k` is the one thing on which the equations are in doubt, so the reference carries
three forms and each result names its form.**

| Form | `k` | Why it is there |
|---|---|---|
| `ground` | `cos(theta)` of the ground at the point, sides included | What `solver.py` means to solve. As the cells get small the solver's rule (the gentler one-sided slope along each axis) becomes this everywhere but on the lowest line. **Solver against `ground` measures the solver's numerics and nothing else.** |
| `surface` | `1 / sqrt(1 + max(0, grad s . grad b))`, `s = h + b` | What `SIDE_SLOPE_PLAN.md` derives and ADR-0042 (proposed) holds to be right for the drive: the ground's cosine on an open sheet, no loss in a valley that the flow fills. **`ground` against `surface` measures the factor and nothing else.** The `max(0, .)` is mine: where the surface falls against the ground the derivation gives a factor above 1, which I do not trust at a front. |
| `valley` | the cosine of the fall of the valley line only | The limit of `surface` for a level surface across the valley, and the form of the model along the line (gap 206). A control: it needs no gradient of the moving surface. |

The friction is v0.7.0's in all three: `cos(theta)` of the ground in the Coulomb part, the depth in
the turbulent part. **Whether friction on a steep side is larger is open (gap 273) and this work
does not answer it.** A reference for these equations is therefore not a reference for nature: it
can say how far the solver is from what it means to solve, and how much the factor moves that.

## 3. The scheme

A finite-volume scheme on a structured mesh of four-sided cells that follow the valley: lines
along the valley line and lines across it. The valley line is a line of cell edges, so a V has its
kink on edges and the ground is smooth inside every cell. A straight valley has no angle to such a
mesh, and the reference is run once per valley whatever the angle of the solver's grid.

1. **Unknowns** `h`, `hU` as cell means, `U` in map components. Velocities from `hU / h` by the
   desingularised quotient of Kurganov and Petrova (2007), so a film has a bounded speed.
2. **Second order in space.** Limited linear reconstruction (van Leer 1979) of `h`, of the level
   `h + b` and of both velocities, along each of the two families of mesh lines; the ground at an
   edge is level minus depth. A minmod limiter with a parameter between 1 and 2, so a depth at an
   edge is never negative. Beside a dry cell the slope is zero.
3. **Water at rest stays at rest; wet and dry edges.** Hydrostatic reconstruction (Audusse,
   Bouchut, Bristeau, Klein and Perthame 2004) at every edge, with its second-order form for
   general cells (Audusse and Bristeau 2005): the depths either side are cut to what stands above
   the higher of the two grounds, and the pressure is **inside** the flux. With a factor `k` that
   varies from cell to cell the momentum balance is not a conservation law, and the sum of
   pressures round a cell no longer cancels at rest. I write the same scheme edge by edge:

       cell i, edge f, outward normal n, length L:
       d(hU)_i = - L [ (F_n - g k_f h*_i^2 / 2) n + F_t t ] - L g k_i (h_if + h_i)(s_if - s_i) n / 2

   `F` is the flux of the cut states, `h*_i` the cut depth, `h_if`, `s_if` the values of cell `i`
   at the edge. Each bracket is zero at rest by itself, whatever `k` is. For constant `k` the sum
   over the edges is the scheme of Audusse and Bristeau exactly, because the normals of a closed
   cell add to zero. This rearrangement is my own algebra and is tested (section 4, T1 and T9).
4. **The flux**: HLL (Harten, Lax and van Leer 1983) for mass and normal momentum, with the
   momentum along the edge carried by the mass flux from its upwind side (the contact wave of
   Toro, Spruce and Speares 1994).
5. **Time**: the two-stage strong-stability-preserving method (Gottlieb, Shu and Tadmor 2001).
6. **Friction that is stable when the flow is thin**: apart from the flux, by Strang's splitting
   (Strang 1968): half a step of friction, a step of flow, half a step of friction. In each half
   step the speed follows the exact solution of `dV/dt = -(A + B V^2)`, `A = mu g cos(theta)`,
   `B = g / (xi h)`: `V = sqrt(A/B) tan(atan(V0 sqrt(B/A)) - sqrt(A B) t)`, zero once the angle is
   spent, and `V0 / (1 + B V0 t)` without a Coulomb part. It cannot reverse the flow and has no
   limit on the step as `h` goes to zero.
7. **Edges of the mesh**: closed walls at the sides and the upper end, free outflow at the lower
   end. A run in which water touches a side of the mesh is void.

**What makes it independent of `solver.py`.** No line is shared or copied: the module imports
nothing from `serac.models.runout` but the constant of gravity. The discretisation differs in
every part that gaps 43, 84, 109 and 208 blame: the pressure is in the flux (the solver has it as a
surface-gradient source), all variables have slopes (the solver: depth only), there are no corner
links, no bank widths, no slope taken out of a step, no climb toll, no fall gain, no yield rule,
no room factor; the friction is integrated exactly in a split step (the solver: subtract, then
an implicit quadratic); two stages a step (the solver: one). The mesh is another: it follows the
valley, is finer (0.5 to 2 m across), and never crosses the valley at an angle. It shares the
equations, the friction law and the author's make: **an AI agent wrote both, and both can hold the
same misreading of the equations.** It is also not the scheme of `runout_independent_1d.py`, whose
author is another agent; that one shares the hydrostatic reconstruction and the HLL flux.

**Literature.** Each DOI below was resolved through the Crossref API on 1 January 2027 in this
session, and title, first author and year were compared. **I opened none of these papers in this
session.** The scheme is written from what I know of them and from the algebra above, and it is
the tests of section 4 that show it right, not the citations. No code was copied from anywhere.

- Audusse, Bouchut, Bristeau, Klein, Perthame 2004, doi:10.1137/s1064827503431090
- Audusse, Bristeau 2005, doi:10.1016/j.jcp.2004.12.016
- Harten, Lax, van Leer 1983, doi:10.1137/1025002
- Toro, Spruce, Speares 1994, doi:10.1007/bf01414629
- van Leer 1979, doi:10.1016/0021-9991(79)90145-1
- Gottlieb, Shu, Tadmor 2001, doi:10.1137/s003614450036757x
- Strang 1968, doi:10.1137/0705041
- Kurganov, Petrova 2007, doi:10.4310/cms.2007.v5.n1.a6
- Thacker 1981, doi:10.1017/s0022112081001882; Delestre et al. 2013, doi:10.1002/fld.3865 (the bowl)
- Mangeney, Heinrich, Roche 2000, doi:10.1007/s000240050018 (dam break on a slope with friction)
- Wang et al. 2020, doi:10.1061/(asce)hy.1943-7900.0001808 (dam break in a triangular channel)
- Delestre et al. 2012, doi:10.1016/j.crma.2012.08.004 (where hydrostatic reconstruction fails)

## 4. How it is shown to be right, before it judges anything

Each test has its pass mark here, before the program exists. A test that misses is reported as
missed, with its size; no mark is moved.

| | Case | Exact answer | Pass mark |
|---|---|---|---|
| T1 | Water at rest over a V with sides of 1.0, on a straight and on a bent mesh, all three forms of `k`, a dry bank above it | nothing moves | speed below 1e-10 m/s after 500 steps |
| T2 | Dam break on a level dry floor, no friction | Ritter: front at `2 sqrt(g h0) t`, depth `(2 c0 - x/t)^2 / 9g` | L1 error of depth falls with the mesh; place where depth is 0.05 h0 within 1 % on the finest mesh |
| T3 | Dam break onto still water | Stoker's bore: its speed and height from the jump conditions, solved in the test | bore speed and height within 1 % |
| T4 | Dam break on a plane of 20 % with Coulomb friction, `k = cos(theta)` | Ritter in a frame that gains speed at `g cos(theta) (tan(theta) - mu)` (Mangeney et al. 2000) | the place where depth is 0.05 h0, and the upstream edge, within 1 % of the distance run |
| T5 | Thacker's flat surface swinging round a bowl, three periods | exact at all times | L1 error of depth falls with the mesh at an order above 1; mass kept |
| T6 | Uniform flow in a V with sides of 0.3 and of 1.0 that falls by 5 %, Voellmy friction | column by column `sqrt(xi h (k S - mu cos(theta)))`; discharge by the integral over the known section | discharge within 1 % on the finest mesh, for `ground` and `valley` |
| T7 | A slug from rest in a V, no friction, 20 s | `g k sin`-type gain: `g S k` with `k = cos` of the side for `ground` (0.707 at sides of 1.0), `g S / sqrt(1 + S^2)`-close for `surface` and `valley` | speed within 1 % |
| T8 | A small hump on still water in a V-shaped canal | `sqrt(g k A / B)`: `sqrt(g h / 2)` for `surface`, less by `sqrt(cos)` for `ground` | within 1 % |
| T9 | Dam break in a dry level V, no friction | front at `4 sqrt(g h0 / 2) t`, wave upstream at `sqrt(g h0 / 2) t`, depth at the dam 16/25 (Wang et al. 2020; exact for the section, approached by a long wave) | upstream wave and depth at the dam within 2 % |
| T10 | Mass | kept | relative change below 1e-12 in every run of the comparison; depth made up by clipping is counted and must be zero |
| T11 | A smooth wave over a smooth bed, three meshes | none; the order from three meshes | measured order above 1.5 in L1 |
| T12 | A straight valley on a mesh that bends under it, and the same valley on a straight mesh | the same flow | arrival within 1 % |

T6 to T9 are the tests that matter for a valley. T7 and T8 are the exact cases E5 and E2 of
`SIDE_SLOPE_PLAN.md`, here with the answer for each form of `k`. The closed forms are written in
the tests from my own algebra, and the tests check them against each other where they can.

**Where I expect it to fail, said now:** at rest under friction (it has no rule for material that
friction holds, as the strip scheme has none, gap 253); at a vertical drop (hydrostatic
reconstruction under-drives a bed that falls by more than the depth in one cell, Delestre et al.
2012), so the drops here are steep ramps that the mesh draws; at a front on a steep side, where
the slopes are off and the order is one; in a bend sharper than the mesh can follow. The report
will say where it did fail.

## 5. When it may be called a reference

For one valley and one form of `k`, and only for the arrival of a moving flow, when **all** hold:

1. T1 to T12 are met, or what is missed cannot touch that valley and the report says why.
2. The arrival at every station moves by less than 1 % between the two finest meshes, and the
   three meshes give an order from which the arrival on an endless mesh is within 2 % of the
   finest. The report gives that difference as the reference's own uncertainty.
3. Mass is kept, no depth was clipped, and no water touched a side of the mesh.
4. The fresh agent of section 8 has tried to refute it and what it found is corrected or listed.

Where one fails, the page says "no reference here" for that valley. **It is a reference for the
equations of section 2, with the friction of v0.7.0, on made-up smooth valleys. It is not a
measured flow, and it does not settle the friction on a side.** It is no reference for material at
rest, for a deposit, for a vertical drop, for a side branch or for real ground.

## 6. The comparison

**Valleys**, each a line in the map with `b = fall along the line + side(distance across)`, length
5 km, release at rest from 200 to 1,200 m filled to a level across, `mu = 0.03`, `xi = 800`:

| | Shape | Fall | Release | Line |
|---|---|---|---|---|
| A | V, sides 0.3 | 5 % | 24 m | straight (a valley of gap 109) |
| B | V, sides 1.0 | 5 % | 36 m | straight (a valley of gap 109) |
| C | V, sides 0.6 | 5 % | 30 m | straight |
| D | gorge: floor 20 m wide, sides 1.0 | 6 % | 20 m | straight |
| E | V, sides 0.3 | 5 % | 24 m | bends: 60 m to either side every 1,500 m |
| F | V, sides 1.0 | 5 % | 36 m | the same bends |
| G | V, sides 0.6, with a smooth drop of 30 m over 100 m at 2,400 m | 5 % | 30 m | straight |
| H | V, sides 0.6, with a smooth sill 8 m high at 2,400 m | 5 % | 30 m | straight |

**The reference**: each valley with `ground` and `surface` on three meshes (across 2, 1 and 0.5 m
where the cost allows, along four times that), `valley` on the middle mesh.

**The solver**: v0.7.0 as it ships, cells of 60, 30, 15 and 7.5 m, the valley at 0, 14, 31 and 45
degrees to the grid. The bed is the same function, read at the solver's cell centres.

**What is compared**, at 1,800, 2,700, 3,600 and 4,500 m along the line:

- arrival: the first time the depth passes 0.02 m (the solver's own rule in these studies) and
  0.5 m, in the cells within 60 m of the line (or 0.8 of a cell), read between cell centres along
  the line so that a coarse cell is not early or late by its own size;
- the largest section of flow (volume in a band of 120 m along the line, over 120 m), its time,
  and the mean speed along the line in that band at that time. A depth in a cell of 60 m is not a
  depth in a V, so sections are compared and not depths; the depth on the valley line is given for
  the reference alone.

A run ends at 2.5 times the reference's arrival at the last station; later than that is written
"not within the window".

**The three parts.** For each valley, cell size and angle:

- **cells** = solver along the grid against `ground`;
- **angle** = solver at the angle against the solver along the grid, same cells;
- **factor** = `ground` against `surface`, both on the reference's mesh.

The sum of the three is the solver against `surface`: how wrong it is against the equations that
the derivation holds right, with the friction left as it is.

**Predictions, before any run.** (1) `ground` will arrive later than `surface` by more in the
steep V than in the gentle one: of the order of 10 to 20 % with sides of 1.0 and 1 to 3 % with
0.3, because `ground` loses 29 % and 4 % of the drive. (2) The solver along the grid at 7.5 m will
be earlier than `ground` in the steep V, because its rule does not count the sides beside the
lowest line, and the 210 to 213 s that `SIDE_SLOPE.md` calls two errors that offset will lie
between the two forms. (3) Against `surface` the solver at 60 and 30 m across the grid will be
late everywhere but at 45 degrees. I may be wrong in each, and the report says which.

## 7. What is concluded, and what is not touched

The report names, row by row, the rows of `SOLVER_ERRORS.md` whose reference is "this solver on
the same valley along the grid" and says for each whether the new reference confirms its sign and
size, changes it, or cannot judge it. The stored records and `SOLVER_ERRORS.md` are not changed:
the page is written by a script from stored records, and a new reference is a new record.

Nothing is changed in the solver, and no number is moved to make two programs agree. If the
reference and the solver disagree and I cannot show which is right, the page says that.

## 8. The independent check

One fresh agent, model `opus`, is given this plan, the diff and the rules of the run. It is asked
to refute the work, above all that the reference is right where it disagrees with the solver. What
it finds is corrected or listed in the report.

## 9. Cost and limits of the run

At most 3 processes, 20 core-hours and 60 MB on disk in all; everything at `nice -n 19`. If the
finest mesh does not fit, it is run for fewer valleys and the report says for which the second
condition of section 5 then rests on two meshes only, which is "no reference" by that condition.

## 10. What this cannot show

- Whether debris presses on a side as these equations say. No measured flow is used.
- Anything about real ground, a corridor of 100 km, entrainment, a dam, a branch, or rest.
- That two programs by AI agents of the same make do not share an error of thought.
