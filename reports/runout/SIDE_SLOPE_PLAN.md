# Should steep valley sides weaken the drive along the valley? The plan, with the derivation

1 January 2027. Solver `serac-swe-voellmy` v0.7.0. **NOT r.avaflow.**

> Nothing here comes from the stored ensemble or its surrogate, which were made with solver v0.2.0 and are superseded. This line was added after the runs, because the runout suite asks for it; nothing else in this plan was changed after it was pushed.

This plan was committed and pushed before any program for it was written and before any run for it was made.
Its results go to `reports/runout/SIDE_SLOPE.md` and to ADR-0042, which will be *proposed* and no more.

**Read this first.**

- An AI agent wrote this plan and derived what is in it. AI agents will write the programs and the results. **No person has
  reviewed any of it, and no specialist has seen it.** A second agent will derive the same terms on its own before it reads
  section 2, and what it finds will be worked in (section 9).
- Every bed is made up. No run is made on the Langtang corridor or on an event of the benchmark. No Langtang arrival or reach is
  read, computed or written.
- Solver v0.7.0 stays the default and its results stay the same, byte for byte. No version number, contract, bound, registered
  plan or default is changed. Every other form is a switch that is off. No constant is set to match a result: the forms below
  hold no free number.
- Accepting a new solver version is the owner's. This work says which form the equations support and what a change would cost.
- This is not blind. The agent knew the stored results of gaps 109, 125 to 127, 204 to 208 and 263 when it wrote this.
  The numbers of section 3 are predictions made from the derivation before any run.
- "It cannot be settled on paper, and this measurement would settle it" is an allowed result, for one term or for all.

## 1. The question, and where `cos(theta)` enters today

The solver multiplies gravity by `cos(theta)`. It takes `theta` from the ground alone: along each grid axis the gentler of the two
one-sided slopes, zero where they differ in sign, and the two axes added in squares (`_bed_cos_theta`). On the side of a V-shaped
valley that is the slope of the side. With sides of 45 degrees and a valley that falls by 5 %, `cos(theta)` is 0.706.

It multiplies, in v0.7.0:

| | Term | Form in v0.7.0 |
|---|---|---|
| 1 | gravity and pressure, one source | `-g cos(theta) h grad(h + b)` |
| 2 | pressure that the centred source leaves out at a face | with `g cos(theta)` of each side |
| 3 | Coulomb friction | `mu g cos(theta)` |
| 4 | turbulent friction | `g U^2 / (xi h)`, **no** cosine, `h` vertical |
| 5 | wave speed, in the flux and in the time step | `sqrt(g cos(theta) h)` |
| 6 | velocity head that lifts water over a step | `un^2 / (2 g cos(theta))` |
| 7 | what a climb costs, and what a fall gives | with `g cos(theta)` |
| 8 | shear stress that starts entrainment | `rho g h cos(theta)` |

One thing follows from the rule for `theta` and matters below. In the cells along the lowest line of a V the two one-sided
slopes across the valley differ in sign, or one of them is level, so the sides do not count there: `cos(theta)` is that of the
valley's own fall. A V that is one or two cells wide therefore has almost no side cosine at all, and a V drawn with many cells has
it nearly everywhere. **How much the sides weaken the drive depends on the cell size.**

## 2. The derivation

Symbols: `x, y` horizontal, `z` up. The ground is `z = b(x, y)`, the free surface `z = s = b + h`, and `h` is the depth measured
**vertically**. `u = (u, v)` is the horizontal velocity, the same over the depth, and `w` the vertical one. `rho` is constant.
`J = sqrt(1 + |grad b|^2)`; the steepest slope of the ground is `psi`, with `cos(psi) = 1 / J`. `n = (-grad b, 1) / J` is the unit
normal of the ground. A dot over a letter is the rate of change following the material.

### 2.1 From three dimensions to a column, with nothing left out yet

Take a column of the flow with vertical sides over a small piece `dA` of the map. Its mass is `rho h dA`. The ground under it has
the area `J dA`. Three kinds of force act on it.

- Its weight, `-rho g h dA` along `z`.
- The ground. It pushes along `n` with a normal stress `N` (force per area of ground, never negative), and it drags against the
  motion with a shear stress `T` along the ground. Over the area `J dA` the normal push is `N J dA n = N dA (-grad b, 1)`.
- Its neighbours, through the vertical faces. If the stress in the flow is a pressure `p`, alike in all directions, the faces
  carry only horizontal pushes, and their sum is `-grad P dA` with `P` the pressure summed over the depth.

Newton's law for the column, horizontal and vertical:

    rho h du/dt = - grad P - N grad b + J T_h                                    (1)
    rho h dw/dt = - rho g h + N + J T_z                                          (2)

(1) and (2) are exact for a flow whose velocity does not change over the depth and whose inner stress is a pressure. Nothing has
been said yet about shallow or steep. **The unknowns are `N` and `P`.** Everything about the cosine is in how they are closed.

Two things are left out on purpose and come back in section 2.7: shear between neighbouring columns (they sum to nothing over a
cross-section), and a stress in the flow that is not alike in all directions (the earth pressure of Savage and Hutter).

### 2.2 The closure: the ground carries the weight and the vertical acceleration

The flow cannot go through the ground. A column that moves with `u` over ground that slopes is moved up or down with

    w = u . grad b                                                                (3)

at its foot, and in the mean over its depth as long as the surface runs about parallel to the ground along the path. (2) then
gives the normal stress without any assumption about the stress inside the flow:

    N = rho h (g + dw/dt) - J T_z                                                 (4)

Without friction, `N = rho h g_e` with an *effective gravity* `g_e = g + dw/dt`. **The ground presses back with the weight of the
column, changed by how fast the column is being lowered or lifted.** The same argument, layer by layer, gives the pressure
inside, `p = rho g_e (s - z)`, so

    P = rho g_e h^2 / 2                                                           (5)

Put (4) and (5) into (1), without friction:

    du/dt = - g_e grad s - (h / 2) grad g_e,        g_e = g + d(u . grad b)/dt    (6)

The second term is small where `g_e` changes slowly along the map, and is dropped from here on. With (3),
`d(u . grad b)/dt = du/dt . grad b + u . H u`, where `H` holds the second derivatives of `b`: the last part is the centripetal
one. Solving (6) for `g_e`:

    g_e = (g + u . H u) / (1 + grad s . grad b)                                   (7)
    du/dt = - g_e grad s

**(7) is the result of this plan.** The factor on gravity is not a property of the ground. It is `1 / (1 + grad s . grad b)`:
the slope of the ground counts as far as the free surface slopes with it.

### 2.3 (a) A plane that falls with the flow

`b = -x tan(theta)`, a sheet of even depth: `grad s = grad b`, so `g_e = g / (1 + tan^2) = g cos^2(theta)`, and

    du/dt = g sin(theta) cos(theta)        N = rho g h cos^2(theta)

That is the known answer: the sheet gains speed `U` along the plane at `g sin(theta)`, and its horizontal part is `U cos(theta)`.
Where the depth changes along the fall, (6) and (7) give to first order in `dh/dx`

    du/dt = g sin(theta) cos(theta) - g cos^4(theta) dh/dx

which is what the equations of Savage and Hutter give for a plane when they are written with horizontal distance and vertical
depth (their thickness is `h cos(theta)`, their distance `x / cos(theta)`, their speed `u / cos(theta)`). So the speed of a long
wave over the map is `sqrt(g h) cos^2(theta)`.

**What the solver does on a plane.** It has `du/dt = -g cos(theta) d(h + b)/dx`, that is `g sin(theta) - g cos(theta) dh/dx`.
Those are the equations of Savage and Hutter with `x` read as distance along the plane, `u` as speed along the plane and `h` as
thickness. The solver then moves the flow over the *map* with that speed. On a plane of 30 degrees the speed over the map is
too high by `1 / cos(theta)`, 15 %; on a valley that falls by 5 % the difference is 0.1 % and does not matter. This is a second
finding of the derivation, apart from the sides. It makes flow early on steep open slopes and does nothing in a valley.

Below, "the solver's convention" means: speed along the path, and a factor `k` in place of `cos(theta)` that is the square
root of `g_e / g`. On a plane `k = cos(theta)`, as today.

### 2.4 (b) A channel whose sides are steep across the flow

`b = -S x + f(y)`, with `S = tan(alpha)` the fall of the valley and `f` any cross-section. The flow runs along the valley and
does not change along it. Then `v = 0` and, by (3), `w = -S u`: **the column is lowered at the rate of the valley's fall, however
steep the side it stands on.** (2) and (1), with friction along the path:

    dU/dt = g sin(alpha) - J T / (rho h)                                         (8)

with `U = u / cos(alpha)` the speed along the valley.

- **The drive is `g sin(alpha)`. The side does not enter.** There is a second way to see it that needs no closure at all: the
  ground pushes along `n`, and `n` is at right angles to the direction of the valley everywhere in such a channel. So the ground
  can never push along the valley. Summed over a cross-section the pushes between columns cancel, and what is left is the weight,
  `rho g A sin(alpha)` per metre of valley for a section of area `A`. That holds for any material.
- **The normal stress is `N = rho g h cos^2(alpha)`**, the weight of what stands above, as in still water. Across the valley (1)
  reads `0 = -dP/dy - N f'`, and with (5) that is `ds/dy = 0`: the surface is level across, and that is what holds the column
  up on the side. Its neighbours towards the middle push it against the side.
- **Friction is the stress on the ground times the area of ground**, and a side has more ground than map: the factor `J`.
  With Voellmy's law, `T = mu N + rho g U^2 / xi` per area of ground, and with the `N` above, (8) gives, with `h` vertical,

      dU/dt = g sin(alpha) - mu g cos^2(alpha) / cos(psi) - g U^2 / (xi h cos(psi))          (9)

  Both parts of the friction are **larger** on a steep side, by `1 / cos(psi)`; the Coulomb part as a block in a V-shaped groove
  is held harder than one on a flat floor. In the limit of an upright wall, `h J dy` summed over the wall is `H^2 / 2`, so the
  Coulomb part goes over into friction on a side wall under the pressure of the flow.
- **Pressure along the valley.** If the depth changes along the valley and slowly, the surface is still level across, `P` is
  (5) with `g_e = g cos^2(alpha)`, and the sum over a section is the equation of Saint-Venant for a channel of any shape:

      dU/dt = g sin(alpha) - g cos(alpha) d(depth)/d(distance)        c^2 = g cos(alpha) A / B      (10)

  with `B` the width of the surface. The speed of a long wave along a canal is `sqrt(g A / B)` whatever the sides: `sqrt(g H / 2)`
  in a V that is `H` deep, at any angle of its sides. For water this is a classical exact result of the full equations in the
  limit of long waves.

**What the solver does in such a channel**, in every cell where the side counts (`psi` is the steepest slope, side and fall):

| Term | Derived, in the solver's convention | v0.7.0 | v0.7.0 over derived |
|---|---|---|---|
| drive | `g sin(alpha)` | `g cos(psi) S` | `cos(psi) / cos(alpha)`: 0.71 at 45 degrees |
| pressure along the valley | `g cos(alpha) dh/dx` | `g cos(psi) dh/dx` | the same |
| wave speed | `sqrt(g cos(alpha) h)` | `sqrt(g cos(psi) h)` | `sqrt` of it: 0.84 |
| Coulomb friction | `mu g cos^2(alpha) / cos(psi)` | `mu g cos(psi)` | `cos^2(psi) / cos^2(alpha)`: 0.50 |
| turbulent friction | `g U^2 / (xi h cos(psi))` | `g U^2 / (xi h)` | `cos(psi)`: 0.71. On an open plane v0.7.0 leaves the same factor out, which is reading `h` as thickness |

So v0.7.0 weakens the drive on a side, which the derivation says is wrong, and it weakens the friction there, which is wrong the
other way. **In steady flow without Coulomb friction the two cancel exactly**: both give `U^2 = xi h cos(psi) sin(alpha)`. That
is also the formula of Voellmy and Salm with the hydraulic radius in place of the depth, which for a column on a side is
`h cos(psi)`. They do not cancel while the flow gains speed, in any wave, or with Coulomb friction.

### 2.5 (c) Both: a side that the flow runs down, and a valley that it fills

A thin sheet on a valley side, with its surface parallel to the side, is case (a) with the steepest slope: `g_e = g cos^2(psi)`,
sides included. It falls towards the valley line, and its push along the valley is weak, because a column that is falling presses
less on the ground: by (1) the push along the valley is `N S`, and `N` is small. Once the flow is held between the sides and its
surface is level across, it is case (b), and the sides are gone from `g_e`. (7) covers both and what lies between:

    k^2 = g_e / g = 1 / (1 + grad s . grad b)

with `grad s . grad b` between 0 (surface level: still water, a filled valley) and `|grad b|^2` (surface parallel to the ground).
**So neither "the sides count" nor "the sides do not count" is right for every flow on the same ground.** The sides count for what
runs down them. They do not count for what they hold.

(7) assumes that the depth changes slowly from column to column. It does not hold at a front, and not where the flow is as deep
as the valley is wide and moves *across* it: water swinging from side to side in a V is not shallow in any coordinates, and (6)
keeps a term there that (7) drops.

### 2.6 (d) Flow round a bend

Along any path on the ground the ground's push does no work, so the drive along the path is still `g` times the rate of fall:
`g sin(beta)`, with `beta` the slope of the path. What a bend adds is the centripetal term of (7), `u . H u`. It raises the normal
stress on the outer side by `rho h U^2 / R` for a path of radius `R` in the plane of the normal, tilts the surface across the
valley by about `U^2 / (g R_h)` for a bend of radius `R_h` on the map, and with it raises the Coulomb friction. v0.7.0 has no such
term. The tilt it gets, because it solves the momentum across the valley too; the added normal stress and friction it does not.
No cosine of any form supplies that, and this plan does not test it beyond stating it. At 30 m/s in a bend of 500 m the tilt is
18 %, so it is not small against a valley side of 0.3.

### 2.7 What the derivation does not settle

1. **The normal stress on a side under a flow that is not a fluid.** (4) came from the vertical balance of a column and needs no
   law for the material, as long as neighbouring columns do not carry each other's weight through shear on their common face.
   A fluid in shear along the valley has no such shear across it. A granular mass that has stopped, or moves as a block, has,
   and then the sides may carry more or less than (4) says. With an earth-pressure coefficient `K` across the valley the surface
   is no longer level across, but `N` and the drive stay as they are. **So the drive is settled on paper, and the size of the
   friction on a steep side is not.** Three forms are in use or possible for the Coulomb part in a channel:
   `mu g cos(psi)` (v0.7.0), `mu g cos(alpha)` (Voellmy and Salm with a hydraulic radius) and
   `mu g cos^2(alpha) / cos(psi)` (this derivation). At `S = 0.05`, `mu = 0.03` and sides of 45 degrees, with the turbulent part
   by the area of ground in all three, the first two give the same steady speed and the third 0.62 of it.
2. **Flow that is deep against its width and moves across the valley**, as at the end of 2.5.
3. **What `xi` means on a side.** The turbulent part was taken per area of ground. That is how a hydraulic radius comes about,
   but `xi` is a number set from events and carries whatever the model it was set with left out.
4. **Fronts.** Every form here is for depth that changes slowly.

What would settle item 1 is a measurement: a granular or debris flow of known friction in a flume with sloping sides, its speed
against the same material in a flume with a flat floor. Section 5 says what is looked for.

## 3. Predictions, written before any run

For a V with sides of `t` (rise over run) on a fall of 5 %, in cells where the side counts: `cos(psi)` is 0.706 for `t = 1.0`
and 0.957 for `t = 0.3`.

| | Exact or derived | v0.7.0, cells fine against the width | v0.7.0, V one or two cells wide |
|---|---|---|---|
| P1 gain of speed from rest, no friction | `g sin(alpha)` | 0.71 of it (`t = 1`), 0.96 (`t = 0.3`) | nearly all of it |
| P2 time over a given distance, no friction | | 19 % and 2.2 % longer | nearly right |
| P3 speed of a small long wave in a level V | `sqrt(g H / 2)` | 0.84 and 0.98 of it | nearly right |
| P4 dam break in a level V, depth at the dam | 0.64 of the depth behind it | lower; the wave leaving upstream at 0.84 of its speed | nearly right |
| P5 steady speed, `mu = 0` | `sqrt(xi h cos(psi) sin(alpha))` per column | the same | higher, by up to `1 / sqrt(cos(psi))` |
| P6 steady speed, `mu = 0.03`, `t = 1` | by form 3 of 2.7, 0.62 of v0.7.0; by form 2, as v0.7.0 | `sqrt(xi h cos(psi)(S - mu))` | higher |
| P7 still water | at rest | at rest, with any factor | at rest |

And for the switches of section 6:

- **P8.** With the surface cosine and friction as in v0.7.0, steady flow in the steep V is faster than v0.7.0 by the factor
  `sqrt((S cos(alpha) - mu cos(psi)) / (cos(psi)(S - mu)))`, which is 1.43 at `t = 1` and 1.05 at `t = 0.3`. With `cos(theta) = 1`
  everywhere it is `1 / sqrt(cos(psi))`, 1.19 and 1.02; the model along the valley line was 18 to 25 % earlier that way (gap 206).
- **P9.** A thin slab sent along the contour of a plane of 30 degrees, without friction, is pulled down the plane at
  `g sin(theta)` in the solver's convention whatever its direction. A cosine taken from the slope *along the motion* gives
  `g tan(theta)` there, 15 % too much. That form is built as a switch in order to be refuted.
- **P10, on gap 109.** The lateness of gap 109 is measured against this solver on 10 m cells. If the sides should not count, that
  reference is itself late, and the coarse runs, where the side cosine hardly acts, are not. **So the cosine is expected to
  explain none of the lateness of gap 109. It is expected to hide a part of it.** With the surface cosine the reference should
  arrive sooner and the coarse runs about as before, so the measured lateness should grow.

## 4. What would prove each form wrong

| Form | Refuted if |
|---|---|
| **A. The ground's cosine, sides included** (v0.7.0) | A long body of water in a level V-shaped canal carries a small wave at `sqrt(g A / B)`, as classical theory and the solver of section 5.4 say, and v0.7.0 on fine cells carries it 10 % or more slower at sides of 45 degrees. Or: a long slug in a V on a slope, without friction, gains speed at `g sin(alpha)` by Newton's law and v0.7.0 on fine cells gives 10 % or more less |
| **B. No cosine at all** (`cos(theta) = 1`) | On an open plane of 30 degrees a sheet gains speed at `g sin(theta)` along the plane; `k = 1` gives `g tan(theta)`, 15 % more. This is known, and the solver's own test of terminal speed shows it |
| **C. The surface cosine**, (7) | It misses P1 to P4 or P9 by more than 5 % on the finest cells, or still water moves, or the missed tests of the solver's own set grow by more than they shrink. It would also be refuted for debris by the flume of section 2.7, if the drive in a filled V were found weaker than `g sin(alpha)`: that cannot be, by the argument of 2.4, so such a finding would mean an error here |
| **D. The cosine along the motion** | P9 |
| **E. Friction by the area of ground, with the supported normal stress**, (9) | A flume with sloping sides in which a granular flow runs as fast as on a flat floor of the same fall. No test of this plan can refute it or support it, because every exact case here is without Coulomb friction or uses the very closure in question. The runs with it show what it would do and no more |

A form counts as refuted by a test of section 5 when it misses the exact value by more than **10 %** on the two finest cell
sizes and does not come nearer between them. It counts as met within **5 %** on the finest. Between the two it is not decided.
These two numbers are fixed here and will not be moved.

## 5. Tests whose answer does not come from this project

### 5.1 Exact cases, run by the grid solver along the grid

Cross-sections: a V with sides of 1.0, a V with sides of 0.3, a parabola as deep as half its half-width, a trough with a level
floor 60 m wide and sides of 1.0, and a rectangle between walls as the control on which no form differs. Cells of 30, 15, 7.5 m
and, where the machine allows, 3.75 m.

| | Case | Exact answer, and where it comes from |
|---|---|---|
| E1 | Still water in each section, level, for 600 s | it stays at rest |
| E2 | A small hump, 1 % of the depth and 600 m long, on still water 40 m deep in a level canal 6 km long | it parts in two that run at `sqrt(g A / B)`; classical theory of long waves in canals, and section 5.4 |
| E3 | The same canal closed at both ends, its surface tilted by 0.5 % of the depth | it swings with the period `2 L / sqrt(g A / B)` |
| E4 | Dam break on a level dry floor, 40 m of water behind the dam, no friction | for a section with `A` as `h^m` (V: 2, parabola: 1.5, rectangle: 1): `c = sqrt(g h / m)`, `u + 2 m c` constant; depth at the dam `(2m / (2m + 1))^2` of the depth behind; the wave runs upstream at `c_0`. The dry front at `2 m c_0` is not judged: schemes do not meet it |
| E5 | A slug 3 km long and 24 m deep in a V on a fall of 5 %, no friction, from rest | the middle gains speed at `g sin(alpha)`; Newton's law |
| E6 | The same with `mu = 0`, `xi = 800`, run to a steady speed | `sqrt(xi h cos(psi) sin(alpha))` in each column, if columns do not drag each other; judged on the discharge of the section |
| E7 | The same with `mu = 0.03` | not judged: the three forms of 2.7 are printed beside what is found |
| E8 | A thin slab on an open plane of 30 degrees, sent along the contour at 10 m/s, no friction | its centre falls down the plane at `g sin(theta)` in the solver's convention, as a point on a frictionless plane does |

### 5.2 Published models

How the equations of these handle steep ground, vertical depth and channel sides is read and set beside section 2: Savage and
Hutter, and the forms for curved beds and curved channels that followed; Denlinger and Iverson; Bouchut and Westdickenberg, and
the work on curvature that builds on it; the forms in horizontal coordinates with `cos^2`; Voellmy and Salm with the hydraulic
radius; what is written on friction at side walls of granular flows; the manuals and papers of open codes, read as papers and
never copied as code. **No DOI is written here.** Each is resolved through Crossref before it is written anywhere, and the result
page says for each paper whether its text was read, only its abstract, or only its entry.

### 5.3 Published experiments

Sought: a dam break or a granular or debris flow in a flume with sloping sides, with data that are open. If none is found with
open data, that is written, and the measurement of section 2.7 stays the one that would settle the friction.

### 5.4 A program of this agent's own for the full equations

`scripts/runout_side_slope_exact.py`, which shares no line with the solver:

- **Small waves on still water in a canal, in three dimensions.** The potential of the flow in the cross-section, by finite
  elements on triangles that follow the sides, for a wave of given length along the canal. It gives the wave's speed without any
  assumption that the water is shallow, so it checks `sqrt(g A / B)` for long waves and shows at what wavelength it stops
  holding. It is checked against the exact `sqrt(g tanh(k H) / k)` in a rectangle.
- **Steady flow along a channel, in the cross-section.** The balance of 2.4 for a fluid of given viscosity that slides on the
  ground by Voellmy's law under the pressure of the flow: the drive summed over the section must be `rho g A sin(alpha)`, and
  with a high viscosity the whole section must move at the speed that (9) gives when summed over the section. This checks the
  algebra of 2.4. It cannot check the closure, which it shares.

Minutes of computing. If either cannot be made sound in the time there is, that is written and the test is dropped.

## 6. The switches, all off

In `src/serac/models/runout/solver_mend.py`, for the reference step only, as the switches that are there:

| Switch | What it does |
|---|---|
| `no cosine` | there already: `cos(theta) = 1` everywhere |
| `surface cosine` | `k = 1 / sqrt(1 + q)` in terms 1, 2, 5, 6 and 7, with `q = grad s . grad b` held between 0 and `|grad b|^2`, so `k` lies between today's `cos(theta)` and 1. `grad b` is the solver's own (the gentler one-sided slope along each axis); `grad s` is the centred difference of the surface over wet neighbours, one-sided beside a dry cell. Friction and entrainment keep today's `cos(theta)`. The time step takes `k = 1`, which is the safe side |
| `path cosine` | `k` from the slope of the ground along the velocity, today's `cos(theta)` at rest. Built to be refuted (P9) |
| `side friction` | with either of the two above: Coulomb friction `mu g k^2 / cos(theta)` and turbulent friction times `k / cos(theta)`. That is (9), but for the `cos(alpha)` that v0.7.0 leaves out of the turbulent part on a plane too: on a plane, where `k = cos(theta)`, the switch changes nothing |

No switch holds a number. With all of them off the solver is v0.7.0: `solver.py`, `solver_kernel.py` and `params.py` are not
edited, and the test that a run before and after a block of switches is equal, value for value, is extended to the new ones.

## 7. The runs

Everything computes with `nice -n 19` on at most two processes.

1. **Section 5.1**, E1 to E8, with v0.7.0 by the compiled step and by the reference step, `no cosine`, `surface cosine`,
   `surface cosine` with `side friction`, and `path cosine` for E5 and E8.
2. **Arrival in V-shaped valleys**, as gap 109 measured them (`scripts/runout_oblique_channels.py`): sides of 0.3 with 24 m of
   release and sides of 1.0 with 36 m, a fall of 5 %, `mu = 0.03`, `xi = 800`, arrival 3.3 km down. Along the grid and at 14, 31
   and 45 degrees to it, at cells of 60, 30 and 15 m, and the reference along the grid at 10 m; each of v0.7.0, `surface cosine`
   and `surface cosine` with `side friction`, each against the reference **of its own form** and against that of v0.7.0.
3. **The same with the false pits filled** (gap 125), for v0.7.0 and `surface cosine` at 60 and 30 m: closed hollows of the
   bed on cells filled to their lip through faces and corners, by a short program written here.
   That separates what the pits do, what the staircase of a narrow valley does (gap 127) and what the cosine does.
4. **Every test of the solver** (`tests/unit/models/test_runout_solver*.py`, but not the file that compares the compiled step)
   with `--runxfail`, before and with `surface cosine`, and with `surface cosine` and `side friction`: which tests change, those
   that get worse first.

If the machine does not allow all of it, the runs at 15 m across the grid and item 3 go first, and the result page names what
was dropped. Nothing is dropped after its result was seen.

## 8. What goes into ADR-0042

Which form the derivation and the tests support for which ground and which flow; how sure that is, term by term; what a change
would cost in records to measure again (`docs/HANDOVER.md`); and one recommendation. Proposed, not decided.

## 9. The independent check

One fresh agent gets this plan, the diff and the rules of the run. It is told to derive the terms of the table in section 2.4 for
cases (a) to (d) on its own **before** it reads section 2, to write its result down, and only then to compare. After that it
tries to break the tests: a test that passes for the wrong reason, an "exact" answer that is not exact, a switch that is not
off, a number in a page that the record does not hold. What it finds is corrected and listed in the result page.

## 10. What this cannot show

- Nothing here is compared with an event or with a flow that was measured, unless section 5.3 finds one.
- The exact cases are for water or for a fluid without friction. Debris is neither.
- Section 2 is the work of one AI agent in one day, checked by another. A derivation of this kind can be wrong in ways that two
  agents of the same make both miss.
- One phase, no erosion in any run, no real ground.
