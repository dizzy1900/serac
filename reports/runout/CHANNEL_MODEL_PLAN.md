# Plan: a fast model along the valley line, and when to call it useful

> **NOT r.avaflow.** The grid solver here is `serac-swe-voellmy` v0.7.0, and the model along the valley is research code of this repository.
> Nothing here comes from the stored ensemble or its surrogate, which were made with solver v0.2.0 and are superseded.

Committed before any code of the model was written. Written by an AI agent (Claude), 31 December 2026; **no person has reviewed it.**
What changes after this commit is listed at the end, with the reason. No limit moves.

The question: can a model along the valley, with the real cross-section in each reach, give arrival times where the
grid solver (`serac-swe-voellmy` v0.7.0) cannot (gaps 109, 125, 127)? "It does not help" is a full answer.

**What was known when the limits were set.** The grid solver's errors in these valleys (`oblique_channels_v0.7.0.json`) and on the beds with drops
(`independent_1d_v0.6.0.json`, `grid_convergence_v0.6.0.json`). Nothing of the new model: it did not exist.

**No benchmark event, no Langtang ground, no arrival or reach there is read, run or used.** All ground is made up.

## Equations

`A(x, t)` is the wetted area, `Q` the discharge, `U = Q / A`, `H` the depth at the deepest point, `b` the bed there, `eta = b + H` the surface, level across the valley.

    dA/dt + dQ/dx = 0
    dQ/dt + d(Q U)/dx = -g Ac d(eta)/dx - sign(Q) (mu g Ac + g Ac Q^2 / (xi K^2))

    A  = integral of h dy         I  = integral of c h^2 / 2 dy
    Ac = integral of c h dy       K  = integral of c^(1/2) h^(3/2) dy

`h(y)` is the depth across the section and `c` the cosine of the steepest slope of the ground there. The grid solver uses the same `cos(theta)`, sides included.

- **Friction** is Voellmy's, as in the solver. `K` makes it the same law strip by strip: in steady uniform flow each strip of the solver runs at `sqrt(xi h c (S - mu))`, and the sum of the strips is
  `K sqrt(xi (S - mu))`. For a rectangle it is the solver's law exactly. No constant is new, and none is adjusted to a result.
- One velocity for the section in the momentum flux (momentum coefficient 1; for a V it would be 1.04).
- One phase, no entrainment.

Two other forms are run as a sensitivity and **not judged**: the mean depth `A / B` in place of `(K / A)^2`, and `c` from the slope along the valley only.

## Scheme

Finite volumes along the line, cells of 10 m. Hydrostatic reconstruction at the faces ([Audusse et al. 2004](https://doi.org/10.1137/s1064827503431090)) carried over to sections: at each face the higher of the two beds counts,
both sides use one face section, the flux is HLL with the pressure `g I`, and what the pressure does on the step is given back to the cell. With `eta` level every term cancels, whatever the sections, so a lake stays at rest.
Minmod slopes of `H`, `eta` and `U`, Heun's method, friction implicit, outflow never more than a cell holds. CFL number 0.4.
A section is a polygon; its integrals are exact per segment, tabulated at depths in geometric steps and read between them on logarithms, which is exact for rectangles, V shapes and parabolas.

Where this comes from: finite volumes for natural sections ([Vázquez-Cendón 1999](https://doi.org/10.1006/jcph.1998.6127); [Capart et al. 2003](https://doi.org/10.1061/(asce)0733-9429(2003)129:5(385));
[Balbás and Hernández-Dueñas 2014](https://doi.org/10.1051/m2an/2013106), wet and dry states). One-dimensional models for debris flows and slides are old practice ([Hungr 1995](https://doi.org/10.1139/t95-063); [Brufau et al. 2000](https://doi.org/10.1080/00221680009498297);
[Naef et al. 2006](https://doi.org/10.5194/nhess-6-155-2006), with Voellmy friction among others). For dam breaks in mountain valleys [Pilotti 2016](https://doi.org/10.1002/2015wr017017) treats the step from an elevation model to sections.
Titles, authors and years were resolved through Crossref on 31 December 2026; **only titles, abstracts or search summaries were read, not the papers.** So the scheme here is written from the equations and not copied from one of them.

## What it cannot do, whatever comes out

Spreading over a fan; run-up and superelevation at bends, and the momentum lost there; a flow that leaves its valley or splits; two flows that meet; the start of the slide itself (it needs a volume lying in the valley);
a surface that is not level across; a solid front ahead of a fluid tail; erosion and deposition. A side valley only counts as width.

## Cases

Arrival is when 0.3 m of flow stands at the deepest point of the section at the station. 0.02 m, the limit of the older records, is reported beside it. The greatest depth at the station is reported and not judged.
Unless said otherwise: 6 km of valley, release from 200 to 1200 m at rest with a level surface across, station at 4500 m, `mu` 0.03, `xi` 800, 900 s. This is `scripts/runout_oblique_channels.py`.

| | Case | Reference |
|---|---|---|
| **E1** | Water at rest over an uneven bed whose section changes, with a dry island; 1 h | exact: nothing moves |
| **E2** | Mass, in every run of this plan | exact |
| **E3** | Dam break on a dry level bed without friction: rectangle, V, parabola. 20 m deep, front read at 1000 m | exact: for `A ~ H^m`, `c = sqrt(g H / m)`, `U + 2 m c` constant, front at `2 m c0` |
| **E4** | Dam break onto water 2 m deep, rectangle | exact (Stoker): shock place and speed |
| **E5** | Uniform flow with friction: rectangle, V, trough, parabola | exact: `K sqrt(xi (S - mu))` |
| **E6** | Steady frictionless flow through a narrowing, below critical speed | exact: Bernoulli |
| **S1 to S5** | The five straight valleys of that script: V 0.3, V 1.0, trough 120 m, trough 200 m, parabola | grid solver along the grid |
| **B1 to B6** | V 0.3, V 1.0 and trough 120 m, each with gentle bends (20 degrees left, 40 right, 20 left, radius 600 m) and with sharp ones (90 degrees left, then 90 right, radius 200 m), between 1500 and 4300 m | grid solver on the bent valley, fine cells |
| **D1 to D7** | The seven level floors with drops of the solver tests, one row wide | grid solver in one row, **and** the independent scheme of `scripts/runout_independent_1d.py` |
| **D8 to D10** | V 0.3 and trough 120 m with 20 m drops every 450 m, V 0.3 with 50 m every 750 m; level between, ramps 30 m long; `mu` 0.005, `xi` 1000 | grid solver along the grid |
| **P1 to P3** | Pools: slope 4 % with waves of 4 m amplitude and 300 m length, in V 0.3 and trough 120 m; slope 4 % with one hollow 15 m deep and 600 m long at 2500 to 3100 m, trough 120 m. `mu` 0.01, `xi` 1000 | grid solver along the grid |
| **W1** | Trough whose floor widens from 120 to 360 m between 2500 and 2800 m and narrows again between 3300 and 3600 m, slope 5 % | grid solver along the grid |
| **W2** | Trough 120 m, slope 5 %, with a side valley 120 m wide and 600 m long at a right angle at 3000 m, its floor rising 2 % | grid solver along the grid |
| **X** | Sections read from an elevation grid, see below | the reference of the same valley with true sections |

**Reference of the grid solver.** Runs at 20, 10 and 5 m cells. If the last halving moves the arrival by more than 2 %, one at 2.5 m is added. The finest run is the reference and the last change is its uncertainty.
**Above 3 % it has not converged, and the case is "not decided", which is not a pass.** In D1 to D7 the cells go to 1.875 m and the independent scheme to 3.75 m; the model is judged against the reference it is farther from.

**Beside it**: the grid solver at 60 and 30 m on the same ground, and the time of each run, on a busy machine, one process each.

The model gets the true sections and the true valley line in all cases but X, so what is judged there is the model alone.

## From an elevation grid to a line and sections (X)

This is the weak point, so it is measured apart. The five straight valleys at 0, 6, 11, 14, 20, 31, 37 and 45 degrees, the bends B1 and B3, the drops D8 and the pools P1 at 20 degrees, on a grid of **30 m cells that hold the mean of the ground**. 60 m is reported, not judged.
Given are the grid, a start and an end point in the valley. The method is fixed here:

1. **Line**: the way water would drain from the start to the end over the grid with its hollows filled (priority flood from the end). Smoothed twice by a running mean over 7 points.
2. **Sections** every cell size along the line, at right angles to it, 420 m to each side, read bilinearly every third of a cell. From the lowest point outwards the ground is the highest passed so far, so nothing behind a ridge counts.
3. **Shape**: the mean over 7 sections of the height above their own lowest points.
4. **Bed**: the lowest points, made to fall downstream by isotonic regression. That removes the false pits of gap 125, **and real pools too**. The bed as it was read is run as well, and reported.

To see where an error comes from, each case is run three ways: true line and true sections; true line, sections from the grid; both from the grid. The grid solver runs on the same grids of means.

## Limits

An arrival error is `found / reference - 1`. A case is met if the size of its error **plus the uncertainty of its reference** is within the limit. Nothing arriving is a miss.

| | Limit | Why this number |
|---|---|---|
| **L1** exact | E1: speed below 1e-6 m/s. E2: mass to 1e-9. E3, E4: arrival within 3 %, and the error falls when cells go from 20 to 10 to 5 m. E5: within 1 %. E6: depth within 1 % | a scheme that misses these is wrong |
| **L2** smooth straight valleys, S1 to S5 | 10 % | the benchmark takes a grid error of 0.10 as it is (rule R1) |
| **L3** broken, bent and widening valleys, B, D, P, W | 15 % | between that and the 18 % too early that ADR-0032 allows |
| **L4** grid to sections, straight valleys at 30 m, all 40 | 20 % in each | the most rule R1 gives to the grid |
| **L5** beside the grid solver at 30 m on the same crossing valleys | in the two V shapes the smaller error in at least 12 of 14 crossing cases (angles above 0) | otherwise it adds nothing where it is needed |
| **L6** cost | a made-up valley of 100 km, 3 h of flow, in under 10 minutes on one process | "seconds instead of core-hours" |

- **Useful in place of the grid solver in the valley**: L1 to L6 all met.
- **Useful beside it**: L1, L2, L5 and L6 met, and at least 75 % of L3 and of L4, each counted by case with "not decided" as a miss.
- **Does not help**: anything else.

Whatever comes out, it is research code on made-up ground. It is not tested against any event, and gives nothing that may be used for a warning.

## Changes after the commit

No limit, case or reference was changed.

1. **The slopes in the cells are not minmod** but the mean of the two differences, at most twice the smaller and 0 where they differ in sign, and `H` and `eta` keep theirs in the last wet cell of a front.
   Made while only the exact cases E1 to E6 had a reference to look at. The dry front in a V (E3) was 22 % late at 10 m cells with minmod; it is 15 % late in the same test now. A flux with the exact answer beside a dry cell gained one point more and was left out.
2. **E3 still misses its limit of 3 % in the V and the parabola**, known before the valley runs were made. By the rules above that alone rules out both "useful" answers. The limit stays, and the other cases are run and reported all the same.
3. In E1 the lower end has a bank. The model lets water out there, so an open lake would not be at rest.
4. In the 100 km valley of L6 no two sections are alike, because equal ones are worked out only once.

**After the first full run.** Its record is kept as it was, in `channel_model_first.json`. It gave "does not help", with 3 of 40 valleys from a grid and 3 of 21 broken valleys missed. Looking at the misses showed two faults of the code, and both mends go back to the text above:

5. **Point 1 is taken back: the slopes are minmod, as planned.** The steeper ones made flow over 60 m drops (D6) arrive 57 % late; with minmod it is within 2 %. They had been chosen on the exact cases alone, and E3 in the V gets worse again without them.
   `H` and `eta` keep their slopes in the last wet cell of a front.
6. **Sections are averaged at the same distance from the line**, as point 3 of the method for X says. The code had moved each one to its own lowest point first. On a level floor any point can be the lowest, so the mean floor came out at half its width.
   The height by which the lowest point of a mean shape stands above 0 is added to the bed.
7. Added, not judged: each case of X once more with the release as deep as it takes to hold the volume that lies on the grid. In a V drawn in cells the bottom is raised, and the same depth then holds up to 1.8 times the water.

These changes were made knowing the first results. No limit, case or reference was changed by them, and the runs of the references were not repeated.

**After main was merged in, 31 December 2026, in the evening:**

8. **The independent scheme, one of the two references of D1 to D7, was mended by another agent** (gap 211). Without a wall at its upper end it was up to 12 % late. Its 14 runs were made again with the mended one. D1 to D7 were met before and after; D7 went from 11 % to 0.4 % early.
   `channel_model_first.json` keeps the old reference. No other run was repeated.

**After a fresh agent had tried to break it, 31 December 2026, late evening.** No verdict changed. What it found wrong in this list or missing from it:

9. The sentence "no limit, case or reference was changed" above was true when written. Since then point 8 changed a reference, and points 3 and 4 add to the cases E1 and L6. No limit has changed.
10. Point 5 names D6 only. The steeper slopes also spoiled D7 (57 % late) and D9 (25 % late). Point 7 names the V only: **the troughs read from a 30 m grid hold 12 to 17 % too little water.**
11. E3 to E6 ran with `c` from the slope along the valley only, which is the form "not judged". E5 was run again with the sides counted, as in the valleys, and is met either way. In E3, E4 and E6 the exact answers need one `c` for the whole section, so they stay as they were.
12. **All drops lie at multiples of 10 m, and so do the cells.** That flatters the errors at 10 m. Every valley was run again at eight cell sizes from 7.5 to 15 m; the spread is in the record and is not judged.
13. "The last change is its uncertainty" is too kind where the steps shrink slowly. In S1 they shrink 1.5 times a halving, so about 3 % may be left and not 1.5 %. The rule stays as it was written. The model lies on the side to which the references move.
14. D1 to D7 have no arrival at 0.02 m and no greatest depth, because the two reference programs give neither. Mass (E2) was checked in the runs of the model and not in those of the grid solver.
15. The grid solver is read at the deepest cell within 60 m across and one cell along, not at the lowest point. D8 to D10 take the bed at the centre of each cell, D1 to D7 its mean.
16. Missing under "What it cannot do": the grid solver has the same cosine with the sides in it. **So where the sides are steep the comparison cannot say whether that cosine is right.**
17. The notice at the top was added, and under "Equations" the last words of "No constant is new, and none is adjusted to a result" were put differently, with the same meaning, because `validate-runout` asks every page in this folder for the one and refuses a word that stood in the other. Nothing else above this list was touched.
