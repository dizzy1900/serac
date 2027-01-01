# Steep valley sides and the drive along the valley: what was found

1 January 2027. Solver `serac-swe-voellmy` v0.7.0. **NOT r.avaflow.**

> Nothing here comes from the stored ensemble or its surrogate, which were made with solver v0.2.0 and are superseded.

The plan, with the derivation, is [`SIDE_SLOPE_PLAN.md`](SIDE_SLOPE_PLAN.md); it was committed and pushed before any program or
run. The records are `side_slope_v0.7.0.json` (584 runs of the solver, 385 minutes of processor time) and
`side_slope_exact.json` (a program apart from the solver). The decision record is ADR-0042, proposed.

**Read this first.**

- AI agents wrote the derivation, the programs and this page. **No person has reviewed any of it, and no specialist has seen it.**
  A second agent derived the terms on its own and tried to break the tests; section 9 says what it found.
- Every bed is made up. Nothing was run on the Langtang corridor or on an event of the benchmark, and no Langtang arrival or
  reach was read, computed or written.
- Solver v0.7.0 is the default and gives the same bytes as before. Every other form is a switch that is off. No version,
  contract, bound, default or registered plan was changed, and no number was set to match a result.
- Nothing here was compared with a flow that was measured. The exact cases are for a fluid without friction.

## 1. The answer in short

1. **Steep sides should not weaken the drive along a valley that the flow fills. v0.7.0 weakens it, and that is wrong.** The
   ground can only push at right angles to itself, and in a straight valley that is at right angles to the valley. So the pull
   along the valley is the weight times the valley's fall, whatever the sides. A slug in a V with sides of 45 degrees, without
   friction, must gain speed at `g sin(alpha)` by Newton's law. v0.7.0 gives 14 % less on 7.5 m cells and 21 % less on 3.75 m,
   and is heading for 29 %. A small wave in a level V-shaped canal runs 13 to 14 % too slowly on 3.75 m cells.
2. **The sides should count for what runs down them.** A sheet on an open slope is driven as v0.7.0 drives it. The factor
   that covers both is not a property of the ground: it is `1 / sqrt(1 + grad s . grad b)`, the slope of the ground as far as
   the free surface slopes with it. As a switch (`surface cosine`) it meets every exact case here within 3.3 % on 7.5 m cells
   and 1.5 % on 3.75 m, and leaves the open slope as it is.
3. **On the cells that serac runs, it hardly matters.** Where a valley is one to three cells wide, the cells beside its lowest
   line do not count the sides even in v0.7.0. In the V-shaped valleys of gap 109 the arrival moves by 0 to 1 % at 60 m
   cells when the factor is changed, and by 0 to 3 % at 30 m where no false pit holds the flow. **On fine cells it does
   matter**: along the grid the steep V arrives 3, 7, 11 and 14 % sooner at 15, 10, 7.5 and 5 m, and it has not stopped growing.
   The 18 to 25 % of gap 206 belongs to a model in which every cell of the side counts, and that is where fine cells lead.
4. **The cosine explains none of the lateness of gap 109.** It hides a little of it: the reference on fine cells is the
   run that the cosine slows. With the factor changed, the lateness against the reference grows, by up to 14 points. What makes
   the flow late there is, as gaps 125 to 127 say, false pits first (268 % late becomes 37 %) and the staircase of a narrow
   valley second.
5. **What is not settled is the friction on a steep side, and it matters more than the drive.** The derivation says that a
   side bears the weight over more ground, so both parts of Voellmy's friction are larger there. Every published model that
   was read takes `mu g cos(theta)`, as v0.7.0 does. In the steep V at 7.5 m cells with `mu = 0.03` the steady speed is 11.6 m/s
   in v0.7.0, 13.6 with the drive mended and the friction left, and 9.8 with both as derived. **Mending the drive alone would
   make the flow faster than either v0.7.0 or the derivation.** No open measurement was found that decides it. A flume with
   sloping sides would.
6. **A second finding, apart from the sides:** on a steep open slope the solver moves the flow over the map with its speed
   along the slope. That is too fast by `1 / cos(theta)`: 15 % at 30 degrees, 0.1 % in a valley that falls by 5 %.

## 2. The derivation, and where the plan was wrong

Section 2 of the plan stands, with these corrections, all found after it was committed:

- **The hydraulic radius.** The plan called the steady speed of v0.7.0 on a side "the formula of Voellmy and Salm with the
  hydraulic radius". The two papers of Salm that were read write it with the depth (section 3). Unconfirmed.
- **P9 was wrong in size.** A cosine taken along the motion was predicted to pull a slab sent along a contour 15 % too hard.
  It does so only while the slab still moves along the contour. Over 10 s the fall is 3 % too long at 7.5 m cells, and growing
  with finer cells (section 5). By the rule of the plan that form is not refuted by this test. It stays a form that nothing
  supports: the derivation does not lead to it.
- **E6 rested on a premise that does not hold in the solver.** Columns were taken not to drag each other. In the solver they
  do, through the flux across the valley, and the steady speed of a section is 1 to 8 % below the sum over columns for every
  form. E6 is therefore not judged.

## 3. What published models do

**What was read and what was only looked up.** A second AI agent did this on 1 January 2027. Every DOI below was resolved through
the Crossref API in that session, and title, first author and year were compared. *(read)* means that the full text was opened and
the equations named here were read in an open copy; *(abstract)* that only the abstract was read; *(entry)* that only the Crossref
entry was seen. What is said about a paper marked *(entry)* or *(abstract)* comes from another paper that was read, and says so.
Nothing was copied from any program. The agent that wrote this page read none of these papers itself in this session.

| Model | How read | Coordinates | Factor on gravity and pressure | Do steep sides weaken the drive along a filled valley? |
|---|---|---|---|---|
| Bouchut and Westdickenberg 2004 (doi:10.4310/cms.2004.v2.n3.a2); Peruzzetto et al. 2021 (doi:10.1029/2020jf005657) | read | thickness normal to the bed, velocity by its horizontal part | not a number but a projection: `(I - s s^T) grad(g (h c + b))`, `c` the cosine of the steepest slope, `s = c grad b` (their eq. 2.10; Peruzzetto eq. 15) | **No**, by the reading agent's own algebra, which the papers do not state: the projection takes `cos^2` off the part of the gradient along the steepest slope only. Neither paper poses the question |
| Hergarten and Robl 2015 (doi:10.5194/nhess-15-671-2015) | read | vertical depth, horizontal velocity, as here | `g cos^2(phi)` with `phi` the slope of the **free surface**, and only the part along the velocity is kept (eqs 7 to 14) | **No.** With a surface level across, nothing is lost |
| Juez, Murillo and García-Navarro 2013 (doi:10.1016/j.jcp.2013.08.002) | read | vertical depth | `g cos^2(psi)` on pressure, bed slope and Coulomb friction alike (eqs 73 to 78), argued from a plane | As written, yes. In their scheme `psi` is taken at each cell edge from the slope *across that edge*, so an edge that faces along the valley sees the valley's fall only |
| Xia and Liang 2018 (doi:10.1016/j.enggeo.2018.01.011) | read | vertical depth | `(g + v H v) / (1 + |grad b|^2)` for all directions alike (eqs 1 to 5); they hold that the factor must not depend on the direction | **Yes: by half at 45 degrees.** Tested by them on chutes, not on a valley with steep sides |
| Denlinger and Iverson 2004 (doi:10.1029/2003jf000085) | abstract | vertical | gravity changed by the vertical acceleration; the formula was not read | not known |
| Iverson and George 2014 (doi:10.1098/rspa.2013.0819), George and Iverson 2014 (doi:10.1098/rspa.2013.0820) | read | normal to a plane; slope varies along the flow only | `g cos(theta)` of that plane | the question does not arise: upright flume walls, which carry no friction |
| Mergili et al. 2017 (doi:10.5194/gmd-10-553-2017) | read, the prose of its section 2.3 | following the ground | components of gravity from the terrain by central differences; no formula is given | not known from the paper |
| Savage and Hutter 1989 (doi:10.1017/s0022112089000340), 1991 (doi:10.1007/bf01175958); Gray, Wieland and Hutter 1999 (doi:10.1098/rspa.1999.0383); Christen, Kowalski and Bartelt 2010 (doi:10.1016/j.coldregions.2010.04.005); Fischer, Kowalski and Pudasaini 2012 (doi:10.1016/j.coldregions.2012.01.005) | entry | | | not read. Pudasaini and Hutter 2003 (doi:10.1017/s0022112003006141, abstract) build their coordinates on the valley line, for channels that curve gently |

So the published forms disagree on exactly this point. The two that derive the factor from the motion (the projection of Bouchut
and Westdickenberg, and the surface slope of Hergarten and Robl) lose nothing along a filled valley, as (7) of the plan. The one
that takes it from the ground alone for all directions (Xia and Liang) loses half at 45 degrees, as v0.7.0 loses 0.71 with its
single cosine. **No paper that was read tests any of these in a straight channel with steep sides.**

*Friction.* Every model read takes the normal stress from the pressure normal to the bed, which per unit of mass is
`mu g cos(theta)` with the local slope, as v0.7.0 does, and adds a centripetal part where the path is concave (Peruzzetto eqs 23
and 32; George and Iverson eq. 2.28). **None has the Coulomb form (9) of the plan, which is larger on a side.** Hergarten and Robl
divide the bed stress by the cosine of the slope (eq. 9), which is the factor for the area of ground. For upright side walls Jop,
Forterre and Pouliquen 2005 (doi:10.1017/s0022112005005987, read) take the pressure on the wall as that in the flow, alike in all
directions, and get a friction `mu_w z / W` that grows with depth over width (their eqs 4.4 and 4.5); that is the limit of (9)
for an upright side. Taberlet et al. 2003 (doi:10.1103/physrevlett.91.264301) was seen as an entry only.

*The hydraulic radius.* **The plan said that the steady speed of v0.7.0 on a side "is also the formula of Voellmy and Salm with
the hydraulic radius". That could not be confirmed.** Salm 1993 (doi:10.3189/s0260305500011551, read in a poor scan) and Bartelt,
Salm and Gruber 1999 (doi:10.3189/s002214300000174x, read) write the formula with the flow depth. The form with a hydraulic
radius is said to be in the Swiss guideline of 1990, which was not found in an open copy. The sentence of the plan stands as
what the agent remembered, not as a citation.

*Long waves in a canal.* Peregrine 1968 (doi:10.1017/s0022112068000777, abstract), Kelland 1840
(doi:10.1017/s0080456800021712, entry) and Lamb's Hydrodynamics (doi:10.5962/bhl.title.18729, entry): `sqrt(g A / B)` was not
read in any of them. It is confirmed here in two ways that do not need them: by the dam break below, and by section 4.

*Dam break in a triangular channel.* Wang et al. 2020 (doi:10.1061/(asce)hy.1943-7900.0001808, read in the authors' manuscript):
on a dry bed the wave runs upstream at `sqrt(g h / 2)` and the front downstream at `2 sqrt(2) sqrt(g h)`, and the depth at the dam
is 16/25 of the depth behind it. Those are the values of the plan's E4 for `m = 2`. The form for any power `m` is the plan's
own algebra; Zanuttigh and Lamberti 2001 (doi:10.1061/(asce)0733-9429(2001)127:4(322)), which has power-law sections in its
title, was seen as an entry only.

*Experiments with open data.* **None was found** for a dam break or a granular or debris flow in a flume with sloping sides.
Wang et al. 2020 ran an 18 m flume with one upright wall and one at 45 degrees; their data are "available from the corresponding
author by request", and nobody was asked. Searches of open archives gave rectangular flumes only.

*The period of a basin.* Thacker 1981 (doi:10.1017/s0022112081001882, abstract); the formulae were read in Delestre et al. 2013
(doi:10.1002/fld.3865, read). They are exact for the shallow-water equations without any cosine, so they test a program and not
the question. The test used here is the canal of section 4, whose answer holds for the full equations.

## 4. The full equations in a cross-section

`scripts/runout_side_slope_exact.py`, finite elements on triangles, no line shared with the solver.

**Small waves on still water 40 m deep, in three dimensions.** In a rectangle the program gives the exact
`sqrt(g tanh(k H) / k)` to 0.003 % at every length from 150 m to 12 km. Speed of a wave along the canal over `sqrt(g A / B)`:

| Section | `sqrt(g A / B)`, m/s | 12 km | 3 km | 1200 m | 600 m | 300 m |
|---|---|---|---|---|---|---|
| rectangle 120 m | 19.81 | 1.000 | 0.999 | 0.993 | 0.972 | 0.904 |
| V, sides 1.0 | 14.01 | 1.000 | 0.999 | 0.996 | 0.986 | 0.947 |
| V, sides 0.3 | 14.01 | 1.000 | 0.998 | 0.987 | 0.948 | 0.807 |
| parabola | 16.18 | 1.000 | 0.999 | 0.994 | 0.976 | 0.915 |
| trough 60 m, sides 1.0 | 16.74 | 1.000 | 0.999 | 0.993 | 0.975 | 0.911 |

**A long wave runs at `sqrt(g A / B)` whatever the sides**: `sqrt(g H / 2)` in a V at 45 degrees and at 17 degrees alike. With
half as many triangles the numbers for the steep V are the same to 0.0001. Shorter waves are slower, as real water is and as no
shallow-water solver can show; a wave 600 m long in the wide V is 5 % slower. As a further check the program gives, for water
swinging *across* the V with sides of 45 degrees, `sigma^2 H / g = 1.0009`; the agent remembers 1 as the classical exact value
and did not look it up.

**Steady flow along a channel that falls by 5 %, 24 m deep**, a fluid that slides on the bed by Voellmy's law under the pressure
of the flow (`xi = 800`). The friction summed over the bed equals the weight along the valley to six figures in all 16 cases,
and with a stiff fluid the whole section moves at `sqrt(xi (A sin(alpha) - mu cos(alpha) sum(d dl)) / P)` to 0.01 %: 18.4 m/s in
the steep V without Coulomb friction and 7.2 m/s with `mu = 0.03`. With a viscosity of 50 m²/s the mean is 3 to 9 % higher.
This checks the algebra of the plan's section 2.4. It shares the closure (a pressure alike in all directions), so it says
nothing on whether debris presses on a side like that.

## 5. The exact cases through the solver

All errors are against the exact value for the true section, in per cent. The compiled step and the reference step gave the
same values in every case, so "v0.7.0" below is the solver as it ships. Cells of 30, 15, 7.5 and 3.75 m.

**E1, still water, 600 s:** nothing moves, in any section, with any form. Exactly zero.

**E2, a small hump on still water: its speed against `sqrt(g A / B)`.**

| Section | v0.7.0 | `surface cosine` | v0.7.0, against the section as the cells hold it | `surface cosine`, the same |
|---|---|---|---|---|
| rectangle | -0.5, -0.1, +0.1, +0.2 | the same | | |
| V, sides 1.0 | +11.2, -12.1, -7.3, **-14.0** | +11.2, -6.6, +3.3, -1.3 | -0.5, -6.1, -10.0, **-12.7** | -0.5, -0.2, +0.2, +0.3 |
| V, sides 0.3 | +2.9, -3.9, -4.6, -4.3 | +4.2, -2.2, -2.7, -2.3 | -1.9, -3.3, -4.0, -3.7 | -0.6, -1.6, -2.1, -1.7 |
| parabola | -8.8, +0.2, -5.2, -3.0 | -6.8, +3.1, -1.7, +0.9 | -3.1, -2.9, -3.7, -3.7 | -1.0, -0.1, -0.1, +0.1 |
| trough | +3.9, -7.8, -3.0, -6.5 | +6.1, -4.1, +1.8, -0.9 | -2.6, -4.3, -4.7, -5.6 | -0.5, -0.4, +0.1, 0.0 |

`no cosine` gives the same as `surface cosine` here, to the last digit printed. On coarse cells most of the error is that a
narrow section is drawn badly, which is why the last two columns are there. The prediction for the steep V was 16 % too slow
once the sides are drawn; it is 13 to 14 % at 3.75 m and still growing.

**E3, a closed canal 3 km long: the period of its swing**, against the section as the cells hold it, at 30 and 15 m: v0.7.0 is
0.0 and +6.1 % in the steep V, +1.3 and +1.8 in the wide V, +2.0 and +2.9 in the parabola, +2.1 and +3.7 in the trough;
`surface cosine` and `no cosine` are within 0.1 % everywhere. Cells of 7.5 m were left out for their cost before any result.

**E4, dam break on a dry level floor at 60 s: how far upstream the depth has fallen by 5 %**, at 7.5 and 3.75 m.

| Section | v0.7.0 | `surface cosine` |
|---|---|---|
| rectangle | +2.4, +1.3 | the same |
| V, sides 1.0 | -6.5, **-11.0** | +3.1, +1.5 |
| V, sides 0.3 | +0.7, -0.5 | +2.5, +1.4 |
| parabola | -0.9, -2.0 | +2.1, +1.3 |

The depth at the dam is within 2 % of `(2m / (2m + 1))^2` for every form on these cells; it does not depend on the factor.

**E5, a slug from rest in a valley that falls by 5 %, no friction: its speed at 20 s against `g sin(alpha) t`.**

| Section | v0.7.0 | `no cosine`, `surface cosine`, `path cosine` |
|---|---|---|
| V, sides 1.0 | 0.0, -2.4, **-13.8, -20.9** | within 0.5 |
| V, sides 0.3 | -1.6, -2.8, -3.5, -3.9 | within 0.2 |
| parabola | -2.1, -3.3, -4.2, -4.6 | within 0.1 |
| trough | -2.9, -3.3, -5.5, -6.9 | within 0.1 |

**This is the test that decides.** Its answer needs no theory of the flow. v0.7.0 misses it by more than 10 % on the two finest
cells and moves away from it, which by the rule of the plan refutes the ground's cosine for a filled valley with steep sides.
The prediction was 29 % for sides drawn fully, and 4 % for sides of 0.3.

**E6 and E7, the same slug with `xi = 800`, its speed after 150 s**, in m/s on 7.5 m cells. Not judged (section 2).

| Section | `mu` | v0.7.0 | `no cosine` | `surface cosine` | `surface cosine` with `side friction` |
|---|---|---|---|---|---|
| V, sides 1.0 | 0 | 19.2 | 20.6 | 20.5 | 18.8 |
| | 0.03 | 11.6 | 12.5 | 13.6 | 9.8 |
| V, sides 0.3 | 0 | 22.9 | 23.3 | 23.2 | 22.9 |
| | 0.03 | 13.5 | 13.7 | 14.1 | 13.1 |
| parabola | 0 | 24.8 | 25.4 | 25.3 | 24.8 |
| | 0.03 | 14.5 | 14.9 | 15.4 | 14.0 |
| trough | 0 | 26.0 | 26.8 | 26.7 | 25.7 |
| | 0.03 | 15.3 | 15.9 | 16.5 | 14.3 |

Without Coulomb friction v0.7.0 and the derived form agree within 2.3 %, as predicted: v0.7.0 has the wrong drive and the
wrong friction, and in steady flow the two cancel. With `mu = 0.03` they do not. Against v0.7.0 the steep V is 17 % faster with
the drive mended alone and 16 % slower with the friction mended too.

**E8, a slab sent along the contour of an open plane of 30 degrees: how far it falls in 10 s**, against `g sin(theta) t^2 / 2`,
at 30, 15 and 7.5 m: v0.7.0 -8.5, -4.6, -2.6; `surface cosine` the same within 0.1; `path cosine` -2.3, +1.4, +3.2;
`no cosine` +6.0, +10.4, **+12.5**. `no cosine` is refuted on an open slope, as was known. On the map the slab should fall
`cos(theta)` of that distance, 212 m and not 245: v0.7.0 puts it 12 % too far at 7.5 m cells (finding 6 above).

### By the rule of the plan

| Form | Verdict |
|---|---|
| A. The ground's cosine, sides included (v0.7.0) | **refuted for a filled valley with steep sides** by E5. In E2 and E4 it misses by 14 and 11 % on the finest cells and by 7 % on the next, so by the letter of the rule those two are not decided; both move away from the exact value |
| B. No cosine | refuted on an open slope by E8; right in every filled valley here |
| C. The surface cosine | **met**: within 5 % on the finest cells in every case, and the open slope is left as it is |
| D. The cosine along the motion | not decided by E8 (3 %, growing); nothing supports it |
| E. Friction by the area of ground | not tested, as the plan said |

## 6. Arrival in the V-shaped valleys of gap 109

Release 24 m deep (sides 0.3) or 36 m (sides 1.0), a fall of 5 %, `mu = 0.03`, `xi = 800`, arrival 3.3 km down, in seconds on
these made-up valleys. "-" is no arrival within 900 s.

**Along the grid.**

| Valley | Cells | v0.7.0 | `surface cosine` | with `side friction` |
|---|---|---|---|---|
| V, sides 0.3 | 60 m | 262 | 262 | 262 |
| | 30 m | 244 | 243 | 245 |
| | 15 m | 236 | 231 | 238 |
| | 10 m | 232 | 226 | 235 |
| V, sides 1.0 | 60 m | 384 | 384 | 384 |
| | 30 m | 233 | 232 | 232 |
| | 15 m | 210 | 204 | 213 |
| | 10 m | 213 | 198 | 222 |
| | 7.5 m | 212 | 188 | 226 |
| | 5 m | 210 | 180 | 232 |

The last two rows were added after the rows above had been seen, to learn whether the forms go on parting as the sides
are drawn better. They do: against v0.7.0 the changed factor is 3, 7, 11 and 14 % earlier at 15, 10, 7.5 and 5 m, and with
`side friction` too it is 1, 4, 7 and 10 % later.

**Across the grid, and with the false pits filled.** Lateness in per cent of the 10 m reference along the grid *of the same
form*.

| Valley | Angle | Cells | v0.7.0 | `surface cosine` | v0.7.0, pits filled | `surface cosine`, pits filled |
|---|---|---|---|---|---|---|
| V, sides 0.3 | 0 | 60 m | +13 | +16 | +13 | +16 |
|  | 0 | 30 m | +5 | +7 | +5 | +7 |
|  | 0 | 15 m | +1 | +2 |  |  |
|  | 14 | 60 m | +47 | +50 | +36 | +40 |
|  | 14 | 30 m | +21 | +22 | +17 | +19 |
|  | 14 | 15 m | +10 | +11 |  |  |
|  | 31 | 60 m | +37 | +39 | +11 | +14 |
|  | 31 | 30 m | +9 | +9 | +4 | +6 |
|  | 31 | 15 m | +5 | +5 |  |  |
|  | 45 | 60 m | -6 | -4 | -6 | -4 |
|  | 45 | 30 m | +1 | +2 | +1 | +2 |
|  | 45 | 15 m | +11 | +11 |  |  |
| V, sides 1.0 | 0 | 60 m | +80 | +94 | +80 | +94 |
|  | 0 | 30 m | +9 | +18 | +9 | +18 |
|  | 0 | 15 m | -2 | +3 |  |  |
|  | 14 | 60 m | - | - | +53 | +65 |
|  | 14 | 30 m | +268 | +251 | +37 | +45 |
|  | 14 | 15 m | +43 | +41 |  |  |
|  | 31 | 60 m | - | - | +2 | +10 |
|  | 31 | 30 m | - | - | +18 | +24 |
|  | 31 | 15 m | +48 | +29 |  |  |
|  | 45 | 60 m | -22 | -16 | -22 | -16 |
|  | 45 | 30 m | -16 | -12 | -16 | -12 |
|  | 45 | 15 m | +3 | +1 |  |  |

What this says:

- **The cosine is not what makes these valleys late.** Changing the factor moves the arrival of a run at 60 or 30 m by 0 to
  3 % where the pits are filled or absent. The lateness against the reference *grows* with the changed factor in 30 of the 37
  pairs of numbers above, is the same in 3 and smaller in 4, because the reference is 3 and 7 % earlier.
- **The pits are most of it in the steep V**: 268 % late becomes 37 %, and flow that never came arrives. That is gap 125, found
  again by another program for filling. The pits filled here were up to 22 m deep at 60 m cells and 11 m at 30 m with sides of
  1.0, and 2 and 1 m with sides of 0.3.
- **What is left with the pits filled** is up to 53 % at 60 m and 37 % at 30 m (65 and 45 % against the reference of the
  changed factor). That is the narrow valley on a staircase of gap 127, and along the grid at 60 m (80 %) simply a valley
  narrower than its cells.
- Where the pits are not filled, a stronger drive gets through them sooner: at 31 degrees and 15 m cells the steep V is 48 %
  late in v0.7.0 and 29 % with the changed factor, and at 14 degrees and 30 m the arrival itself is 12 % sooner.
- With `side friction` too, the arrivals are **later** than v0.7.0, not earlier: by 0 to 2 % at 60 to 15 m along the grid, by
  up to 8 % across it at 15 m, and by 4 to 10 % at 10 to 5 m. One run, the steep V at 14 degrees and 30 m, is 1 % sooner.

## 7. The solver's own tests, before and after

The 535 tests of `test_runout_solver.py`, `_acceptance`, `_channels` and `_pools`, with `--runxfail`, so that a case that
v0.7.0 is known to miss shows as missed. The file that compares the compiled step with the reference step means nothing
under a switch and is left out. The lists are in the record.

| Setting | Met | Missed | Met in v0.7.0 and missed here | Missed in v0.7.0 and met here |
|---|---|---|---|---|
| v0.7.0, compiled step | 497 | 38 | | |
| v0.7.0, reference step | 497 | 38 | 0 | 0 |
| `surface cosine` | 498 | 37 | **0** | 1 |
| `surface cosine` with `side friction` | 498 | 37 | **1** | 2 |
| `no cosine` | 478 | 57 | **23** | 4 |

**Those that get worse.**

- `surface cosine` with `side friction`: `test_the_deposit_of_a_stopped_flow_does_not_creep`. A deposit at the foot of a 20 %
  slope stands 3.06 m high where the test allows 3.00.
- `no cosine`: 23, all of them tests of speed on an open slope: the terminal speed, the gain of speed from rest, the time and
  distance to a stop, and the test that a steep slope keeps its cosine. That is form B refuted by the solver's own tests.
- `surface cosine`: none.

**Those that get better.** With both switches, fast flow over a cliff in a staircase channel no longer gains energy on 15 m
cells (one case of three that v0.7.0 misses). With `side friction`, a flow that stops stays where it stopped.

**A fault of the first run, and its mend.** In the first run `surface cosine` missed five cases of
`test_climbing_never_adds_energy` that v0.7.0 meets. Those tests set the solver's `cos(theta)` to 1 themselves, and the switch
took the ground's slopes past that setting, so they were tested with a cosine they had not asked for. The switch now takes
the ground as level wherever the solver's own `cos(theta)` is 1, which is the same thing on every bed of section 5 and 6, and
the acceptance tests were run again under both settings. The table holds the second run. The 584 runs of sections 5 and 6
were made before that mend and not repeated; on their beds the two are equal, since a cosine of 1 there means no slope.

By the plan's rule for form C (the missed tests must not grow by more than they shrink) `surface cosine` passes. That says
that the switch breaks nothing the tests look at. It does not make it a solver version: it runs in the reference step only.

## 8. Predictions against results

| | Predicted in the plan | Found |
|---|---|---|
| P1, P2 | v0.7.0 gains speed at 0.71 (sides 1.0) and 0.96 (0.3) of `g sin(alpha)` where the sides are drawn | 0.79 at 3.75 m, still falling; 0.96 |
| P3 | a small wave at 0.84 and 0.98 of its speed | 0.86 to 0.87 at 3.75 m, still falling; 0.96 to 0.98 |
| P4 | the dam-break wave upstream at 0.84 | 0.89 at 3.75 m, against a control that is 1 % fast |
| P5 | steady speed without Coulomb friction the same in v0.7.0 and as derived | within 2.3 % |
| P6 | with `mu = 0.03`, the derived form at 0.62 of v0.7.0 where the side counts | 0.84 at 7.5 m cells, where half the cells count it |
| P7 | still water at rest | exactly |
| P8 | `surface cosine` alone 1.43 times v0.7.0 in steady flow where the side counts | 1.17 at 7.5 m |
| P9 | `path cosine` 15 % off on an open slope | **wrong**: 3 % |
| P10 | the cosine explains none of gap 109 and hides a part | as predicted |
| the cell size | a V one or two cells wide has almost no side cosine | as predicted: at most 1 % at 60 m and 3 % at 30 m without pits; 14 % at 5 m |

## 9. What the independent agent found

@@CHECK@@

## 10. What this does not show

- Nothing was compared with an event or a measured flow. No open data for a flume with sloping sides were found.
- The exact cases are for water or a fluid without friction. The drive along a filled valley needs no more than that, by the
  argument of the plan's section 2.4. The friction on a side needs much more, and is open (gap 273).
- `surface cosine` was run by the reference step only. There is no compiled form, its cost was not measured, and it was not
  tried on real ground, at a front over rough ground, or with erosion.
- The valleys are straight and smooth. Bends, where the centripetal term of the plan's section 2.6 acts, were not run.
- The valley arrivals have no reference but this solver on finer cells, and gap 208 says that it has not converged there.
- Two AI agents of the same make derived and checked this. Both can be wrong in the same way.
