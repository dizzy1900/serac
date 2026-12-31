# ADR-0032: False pits in valleys that cross the grid

- Status: **proposed**. Diagnosis and design only. Nothing under `src/` is changed, the owner has not decided, and no person has reviewed it
- Date: 2026-12-30
- **Revised 2026-12-30, before anything was built: see "Revision" at the end. It recommends option 1, to state the limit and not build the step.** Where it differs from the text above it, the revision holds. That text is kept as it was
- Evidence: `reports/v_valleys/RESULTS.md`, from `scripts/runout_v_valleys.py` and `scripts/runout_valley_geometry.py`

## Context

In smooth V-shaped valleys that cross the grid, solver v0.7.0 brings flow up to 89% late at 60 m cells, after up to 3.7 times as long at 30 m, or never (gap 109, ADR-0030). ADR-0030 took
this for a fault of the scheme at sloping banks and said that a next attempt would need a different scheme.

## What was found

1. **It is the bed.** The lowest line of a V drawn in cells has false pits wherever `side * tan(angle to the nearest axis or diagonal) > slope`. The flow has to fill each one and climb out.
   The rule has no fitted number and holds for all 96 beds tried. Those hold the height at the centre of each cell. With means, as in real terrain, it is an upper bound: it names pits that are not there, and misses none. With the pits filled, 89% becomes 38%, 268% becomes 37%, and flow that never came arrives.
2. **It is not the scheme.** Nine changes to it, one at a time, leave the 89% at 65 to 132%. Friction makes the delay about twice as long and does not cause it. Numerical diffusion shortens it.
3. **It depends on where the bed comes from.** The corridor beds of the ensemble are filled or cut until they drain, so these pits are not in them. The event packs of the hindcast
   benchmark go to the solver with their pits.
4. **It matters at Langtang if the pack is used as it is.** By the shape of the valley, 22 to 31% of the path is slow at 60 m cells and 4 to 21% at 30 m. In the gorge, km 10 to 40, it is 43 to 53% and 13 to 45%. The
   terrain itself has closed hollows on 34% of the path.
5. **Two errors stay when the pits are gone.** Narrow valleys are up to 38% late at 30 m cells and 48% at 60 m, and 83% there with sides of 1.0. With weaker friction it is more. **And over real drops flow then arrives early**, by up to 20% at 30 m and 53% at 60 m. Today the
   pits hide that error (gap 84).

## Options

| | For | Against |
|---|---|---|
| 1. Freeze the solver and state the limit | no risk, no new measurements | flow in the benchmark's narrow valleys is held up or stopped by pits that are not there, and the fitted friction would have to make up for it |
| **2. Option 1, and fill the false pits where the benchmark prepares its ground** | takes away the largest part, costs nothing in a run, leaves the solver and its records alone | shows the early error over drops; needs an amendment before the freeze |
| 3. Cut the sills | as option 2 | arrives 4 to 11 points earlier over drops than filling, and lowers ground |
| 4. Finer cells | no new code | alone still 58% late at 15 m cells, for 64 times the cost of 60 m |
| 5. A grid turned to the valley | right in a straight valley | the path turns too much: 28 to 37% stay slow however the grid is turned. A fitted grid is a new solver |
| 6. A channel inside the cell | the only one that treats floors narrower than a cell | not tried; a new scheme, and all its tests and records again |
| 7. Another reconstruction | small | no form tried helps enough |

## Proposal

**Option 2. For the solver, freezing it and stating the limit is the better choice**: nothing found here is mended by changing it.

- **The solver stays as it is for gap 109.** This says nothing on whether v0.7.0 is accepted. That is ADR-0030.
- **The ensemble needs no change for this.** Its limit is stated: in valleys narrower than two cells, flow can be 40 to 50% late, more with weak friction or with steep sides at 60 m, and two to three times as slow at 60 m where friction nearly holds it.
- **The benchmark gets one step before the solver**, where the site is prepared in `src/serac/benchmark/simulate.py`. It fills closed hollows to the lip, through faces and corners,
  without any added slope. **It leaves alone every hollow deeper than half a cell times the steepness of the sides**, because no staircase makes those. It lists each hollow it fills and each it keeps.
  The packs in `data/` do not change.
- It has to be an amendment to the protocol, written before the freeze and before any event is run.

What it does not do: it cannot tell a false pit from a small real hollow of the same depth. It fills both, and a filled real hollow lets flow through too early.

## Acceptance tests, fixed before the step is built

*Made stricter by the revision at the end: T4 is tighter, T8 and T9 are new, and 60 m cells are out.*

**These bounds were written after the prototype's results had been seen**, which was the same filling without the depth limit. So they are not blind. To make them a test, the valleys below are ones that were **not** run: sides 0.45 and 0.8,
slopes 4 and 6%, angles 8, 17, 25, 34 and 42 degrees, the axis at 1/8 and 3/8 of a cell, cells that hold the height at their centre and cells that hold the mean, and one valley that bends by 20 degrees to each side.
Release 24 m deep, `mu` 0.03 and `xi` 800, arrival 3.3 km down, against the same solver and valley along the grid at 10 m cells (for the bend, the bent valley itself at 10 m cells with its pits filled). Sides of 0.8 are tried at 30 m cells only.

| | Test | Bound | Prototype, on other cases |
|---|---|---|---|
| T1 | Flow arrives, in every case | within 900 s | all |
| T2 | Not late | 40% at 30 m cells, 50% at 60 m, each case that has pits to fill | 38%, 48% |
| T3 | Not early where the floor falls evenly | 10%, each case that has pits to fill | 4% |
| T4 | Not early over real drops: 20 m every 450 m and 50 m every 750 m, slopes as they come, `mu` 0.005 with `xi` 1000 and `mu` 0.03 with `xi` 800 | 30% at 30 m cells, 51% at 60 m, each case whose reference arrives within 1500 s. This is what the same drops give along the grid when it is moved (gap 84 a) | 20%, **53%** |
| T5 | Ground without such pits is not touched | the seven beds with drops of the solver tests, troughs with floors of two cells, and one real hollow deeper than the limit: equal bit for bit | equal by construction; the deep hollow not tried |
| T6 | What it does to real ground is known before any run | for every pack: number, volume and depth of hollows filled and kept, in the amendment | not measured |
| T7 | Nothing else moves | `solver.py`, `solver_kernel.py` and `params.py` unchanged; every existing test as before | |

T2 at `xi` 2000 is to be reported beside the others and has no bound: the prototype gives 50 and 65%. The step cannot mend that part, and the number is the limit to state.

**60 m and 30 m cells are judged apart.** The prototype misses T4 at 60 m in one case, so a miss there is likely. Only Langtang has 60 m cells.

### What these tests cannot see

Added 30 December 2026 by an independent review (another AI agent), before anything was built. T1 to T7 and their bounds are unchanged. Evidence:
`reports/v_valleys/RESULTS.md`, "Independent review".

1. **A real hollow that gets filled.** T5 asks only that hollows deeper than the limit are left alone. Four real ones just under it, in 3.3 km along the grid at 60 m cells, bring flow
   54% early where it otherwise never arrives. At 30 m cells it stays within 8%. A build can pass T1 to T7 and do this.
2. **The limit is about twice what a staircase makes in cells that hold means**, as real terrain does: at most 0.39 of it, against 0.84 for heights at the centre.
3. **Cells of 20 and 8 m**, which Flat Creek and Blatten have, and the reruns at half the cell size. No test covers them, though the stopping rule goes by cell size.
4. **Friction close to the slope.** With `mu` 0.03 on a 3% slope a filled valley is 28% late at 30 m cells and 205% at 60 m; along the grid it is 40 and 179%.
5. **How large the bounds are.** Rule R6 of the benchmark allows a factor of 1.5. 50% late uses all of that and 51% early is a factor of 2.
6. **The order of the steps.** 8 of 9 packs take the release out of the ground before a run. Filling after that could fill the scar. The step also has to say what it does at the lakes of the two packs that end in one.

**The owner should ask for a test of point 1 and decide points 2, 3 and 6 before the step is built.** As it stands the evidence supports the step at 30 m cells and not at 60 m.

## Stopping rule

- **One design, one build.** If any of T1 to T5 is missed at a cell size, the step is not used at that size. No second design, and no bound moves.
- Then option 1 holds there, and the benchmark reports for each site the share of its path that is slow, by the measure of `scripts/runout_valley_geometry.py`.
- **No change to the solver for gap 109 before the benchmark has been frozen, run and scored.** After that, option 6 may be opened again only if sites with a large slow share are scored worse than the others.

## For the owner

1. Take option 2, or only state the limit (option 1)? Recommended: option 2.
2. Is a 60 m Langtang pack worth running at all? 86% of its path has a floor under two cells wide. Recommended: decide after T4 at 60 m.
3. May small real hollows be filled along with the false ones? Recommended: yes, listed one by one in the amendment.

## Consequences

- Gaps 125 to 127 hold what stays open.
- ADR-0030's remark that a next attempt "would have to treat a sloping bank that the water covers in part" is too narrow. That matters for the 20 to 40 points that are left, and not for the bulk.
- A condition like G5 cannot see this fault. If the step is built, T1 to T4 are the tests that can.

## Revision, 30 December 2026: stricter tests, and the recommendation turns to option 1

By an AI agent, after the independent review and before any build. No person has reviewed it. No acceptance valley was run, no event was run, and no event's terrain was opened. New evidence, on made-up ground:
`reports/v_valleys/depth_limit.json` (geometry) and `reports/v_valleys/drops_rounding.json` (six cases the prototype had already run).

### Recommendation

**Do not build the step. State the limit (option 1).** With an early arrival held to the benchmark's own rule, **I expect T4 to be missed at 30 m cells**, and one miss ends it:

- T4 now allows 18% early against 10 m cells. In one valley already run (sides 0.3, `mu` 0.03 on a mean fall of 4%) filled ground is 23% early at 31 degrees and 33% at 45. In cells that hold means, like those of the packs, it is
  20 and 22%. T4 has the same friction on mean falls of 4.4 and 6.7%. It asks for 34 and 42 degrees, which have not been run.
- **It is one kind of valley, not all.** The other six patterns of drops, with `mu` 0.005, are at most 15% early and up to 82% late at 30 m cells, so T4 would hold there.
- *Corrected on 30 December by the second review.* This list named two valleys and gave up to 42%. Those numbers were against 20 m cells, and T4 asks for 10 m (`reports/v_valleys/drops_reference.json`). The end of this ADR has more.
- **The table above gave 20% as the prototype's worst case at 30 m. That left out its runs at 45 degrees**, which are in `remedies.json`.
- These numbers do not hang on details of the bed. Rounding it to 1/16 m, or 1 mm of noise, moves them by at most 0.3 points once it is filled.
- So a miss is likely and not certain. Dropping the heights at the centre from T4 would make the test looser, and is not proposed.
- The early arrival over drops is the solver's own (gap 84). Filling takes away the pits that hide it.

At 20 m cells nothing is known of T4. Only Flat Creek has them, and its arrival is not scored.

### How early is too early

An early arrival is the unsafe error here. Rule R5 catches a model that warns late, and an error that makes flow early helps it to pass. A late error makes R5 harder to pass.

1. R6 lets the forecast median be off by a factor of 1.5, which is 0.405 in ln.
2. Section 6.4 of the protocol already gives 0.20 of that to the solver and the structure of the model. R1 gives at most 0.20 to the grid, and above that the site is lost. That is 0.40, so nothing is left for a third error.
3. **So the prepared ground has to fit in the grid's 0.20: flow on filled ground arrives no earlier than exp(-0.20) = 0.82 of the reference, 18% early.** This holds for every early arrival, from hollows or drops.
4. R1 accepts up to 0.10 as it is and widens the forecast for more, by the difference it measures between coarse and fine runs. Both runs would stand on the same filled ground, so R1 cannot see what filling does. **So filling alone may add no more than 0.10: 0.90 of the reference, 10% early.**

The two shares are added, not combined as a root of squares, because a bias does not average out. **That is a choice of this ADR and stricter than the protocol**, where the 0.20 is a standard deviation that widens the forecast and the grid error joins it in quadrature. Root of squares would allow 30%. At Chamoli's T3, the one arrival that is scored, R6 as amended
(A2) leaves a window only 13% wide from end to end. No bound here protects that.

### The depth limit: a quarter of a cell times the steepness, not half

The lowest cells of a V follow its axis in steps. The lip of a pit is where the axis runs on the edge between two rows, half a cell from both centres. The bottom is where it runs through the middle of a cell. With sides of steepness `s` and cells of `dx`, on a level floor:

| Cells hold | Lip | Bottom | Deepest false pit |
|---|---|---|---|
| the height at their centre | `s dx / 2` | 0 | `s dx / 2` |
| **the mean of the ground**, as real terrain does | `s dx / 2` | `s dx / 4` | **`s dx / 4`** |

- The review's 0.39 of the old limit is 0.78 of the new one. A valley at a larger angle to the grid, or with any slope, has shallower pits.
- **Two sides that differ**: `s` is `2 s1 s2 / (s1 + s2)`. It is 0 where one side does not rise, so an open slope or a wide flat floor is never filled. For means the true value is 5% above this where one side is twice as steep as the other, and 31% above at eight times.
- **`s` is read from the heights alone**: at each cell of the hollow, the rise from one to three cells away on both sides, in the direction of the four where they rise most together; then the median over the hollow.
- *Check*: 1,769 false pits in 300 random beds of means. Read this way `s` is 0.87 to 1.00 of the truth. 17 pits (1%) are deeper than the limit, by up to 18%. They stay unfilled, which makes flow late and not early.
- **It is still generous on a slope.** Where the floor falls at 2 to 5% of the steepness of the sides no pit was deeper than 0.86 of the limit, at 10 to 20% none than 0.47. A limit that uses the slope would spare more real hollows. It is not taken, because
  the slope of a stepped floor cannot be read well. The step marks each hollow it fills that is deeper than its slope can explain.
- Beds that hold the height at their centre keep half a cell, in the tests only. All event packs count as means. Chamoli, Kolka, Bondo and Aru were interpolated from cells narrower than 30 m from east to west, so some false pits
  there can be deeper than the limit, by about 30% at most, and would be left.

### Where the step may be used

| Cells | Packs | |
|---|---|---|
| 30 m | Chamoli, Kolka, Bondo, Aru (two) | in, if every test is met at 30 m |
| 20 m | Flat Creek (two) | in, if every test is met at 20 m **and** at 30 m |
| 8 m | Blatten | **out.** False pits are at most 2 m times the steepness. No test runs at 8 m. The pack goes in as it is, and its hollows are counted in the report |
| 60 m | Langtang | **out**, as the review recommends. I found no reason against it |
| half-cell reruns | all in scope | **not filled a second time.** The ground is filled once, at the event's own cells, and the rerun gets that ground refined. So R1 compares runs on the same ground. Refining brings back hollows of up to 0.45 of the limit |

**What this means for rule R8** (Langtang). The rule does not change and no verdict of it is moved:

- The pack goes in with its hollows, as amendment C17 already says. They hold flow back. That makes two conditions of R8 harder, the one on reaching the last transect and the one on early arrivals. The one on the 90% interval gets harder only if the forecast is not already too early.
- **So a failure of R8 could come from the pits as well as from the friction, and the report must say so**, with the slow share of the path (22 to 31%) beside the verdict. What section 15 forbids after a failure stays forbidden.
- A pass is not a gift of Langtang's own pits. But friction learned at other sites with pits may be too low, which pulls the other way. How much is not known. If those sites were filled and Langtang not, only the delay would be left.
- A run that fails R1 cannot pass R8. At 60 m that may well happen: one bed with pits gives arrivals 0.39 apart in ln at 60 and 15 m cells, where 0.20 is allowed between 60 and 30.
- Today R8 is blocked anyway, by gates that are not met and by a source outline that does not exist.

### Order of the steps: filling comes before the release is taken out

1. Read the pack's surface, with the release still in it.
2. Mark the cells of the release and the cells of the lake, both from the surface as it was read.
3. Fill. Water may leave at the rim of the terrain and at the lake. **No hollow that touches the release or the lake is filled.**
4. For a rerun, refine the filled surface.
5. Take the release out. The scar keeps whatever hollows it has.

The other way round, the step could fill the scar, and could lift a lake above the level that defines it (both Aru packs end in one). The depth of loose ground is still computed from the surface as it was read, so only the bed changes.

### The tests as they stand now

The step is given heights, the cell size, whether cells hold means, the release and the lake. It is **not** given the axis, slope or sides of a test valley. References are at 10 m cells for 30 m and at 5 m for 20 m. The case nearest each bound is repeated with
its reference at half that size, and counts as missed if either misses.

| | Change | Bound at 30 m and at 20 m cells |
|---|---|---|
| T1, T2, T3, T5 | also at 20 m, with both steepnesses of the sides. The hollow of T5 is 1.1 times the new limit | as before: arrives; 40% late; 10% early; bit for bit |
| T4 | was 30% early at 30 m | **18% early** |
| T6 | also lists each hollow's depth over the limit and marks those its slope cannot explain | known before any run |
| T7 | none | |
| **T8** | **new: real hollows just under the limit** | **(a) 18% early against the reference, which keeps its hollows. (b) 10% early at the reference's own cells, with the hollows levelled against with them** |
| **T9** | **new: order, terrain only** | no cell of a release or a lake is raised; the lake is the same cells as before; the scar is as deep as the release; the 8 m and 60 m packs are bit for bit the same |

**T8.** Sides 0.4 and 0.7, slopes 3.5 and 7%, angles 0, 13 and 38 degrees, axis at 1/8 and 3/8 of a cell, cells that hold means. Three and six flat-bottomed hollows 150 m long in the 3.3 km to the station, each 0.95 of the limit deep as drawn in the cells tested.
Releases 12 and 24 m deep. `mu` 0.005 with `xi` 1000, and 0.02 with 800. Nobody has run these valleys.

- Part (b) is there because coarse cells make flow late, and in part (a) that can hide an early arrival.
- **T8 is void, and counts as missed, if the step leaves the hollows alone in more than one in ten of the cases at angle 0.** Otherwise a step that fills nothing would pass.

**When the reference does not arrive (T4 and T8).** T4 left such cases out, and they are the worst ones. Now the reference runs to 3600 s. If it has not arrived by then and the flow on filled ground has, that is a miss.

**Stopping rule.** As above, and T8 and T9 count with T1 to T5. If anything is missed at 30 m the step is not used at any size. A miss at 20 m alone drops 20 m.

### What is still not tested

- **Reach and area.** They are the primary endpoints of five of the six sites, and every flow test here is about arrival. Only the rule for a reference that never arrives touches them.
- Real terrain, bends of more than 20 degrees with real hollows, and any independent scheme.
- What it does to the friction learned across sites if some are filled and others not. Blatten and Langtang would not be.

### The limit that has to be stated

This replaces the limits under "Proposal". Made-up valleys, against this same solver at finer cells.

| | 30 m cells | 60 m cells |
|---|---|---|
| **Pits left in** (the benchmark under option 1), false pits of 1 m or more, `mu` 0.01 | 27 to 67% late | 22 to 81% late, and 3 of 8 never arrive |
| the same, sides of 1.0 | 16 to 205% late in cells that hold means; up to 268% late, or never, in the others | never arrives at 14 to 31 degrees |
| the same where friction nearly holds the flow (slope 3%, `mu` 0.02 to 0.03) | 45 to 102% late | never arrives |
| **Pits filled or cut** (the ensemble), ordinary friction | up to 38% late | up to 48% late, 83% with sides of 1.0 |
| **the same where friction nearly holds the flow** | 24 to 28% late | **44, 82 and 205% late** with `mu` 0.02, 0.025 and 0.03 |
| along the grid, with no pits at all, same friction | 10 to 40% late | 51, 74 and 179% late |
| **Pits left in, over real drops**, 14 to 31 degrees | 4% late, to never arriving | 49% late, to never arriving |
| **the same at 45 degrees**, where a level floor has no pits | 30% **early** to 5% late | up to 59% **early**, 89% late, or never |
| **Pits filled, over real drops** | up to 23% **early** at 14 to 31 degrees, 33% at 45 | up to 55% **early**, 59% at 45 |

- "Two to three times as slow at 60 m" was too mild for the ground as it is: there the flow does not arrive.
- **Leaving the pits in does not prevent early arrivals.** Near 45 degrees they come with option 1 as well.
- **The last row is about the ensemble too**, whose beds are filled or cut. The three rows over drops are against 10 m cells along the grid.
- Unfilled ground at 45 degrees with level floors has no stable answer: 1 mm of noise in the bed moves one arrival between 12 and 32% early.
- Option 1 is not free. Pits hold flow back, so friction fitted at such a site comes out too low, and a forecast from it for a site without pits is too fast.

### Choices made after seeing the results of the prototype or the review

None of this is blind.

- **To look for real hollows at all, that they lie several in a row, that 60 m goes out, and that the limit goes down**: all from the review's cases. So is the rule for a reference that never arrives.
- **T4 at 18%**: the derivation starts from the benchmark's rules, but I knew the prototype's 20% when I wrote it. Adding the two shares, and not taking the root of squares, is what makes the prototype miss at 31 degrees. At 45 it misses either way where cells hold the height at their centre, and in cells that hold means only because the shares are added.
- **T2 stays at 40% late**, which uses 0.34 of the 0.405 of R6. It is wide, and it was not tightened because a late error does not help R5.
- **T8 at 30 m**: with hollows twice as deep the review found 6 to 8% late against its reference, so I expect part (a) to be met there. For part (b), for releases of 12 m and at 20 m nothing is known.
- **The limit as a quarter of a cell** is geometry. That it uses no slope, and how the steepness is read, are choices, tried on random beds.
- **8 m out** was decided from the cell size and the pack's notes, without a measurement.

### What the owner decides

1. **State the limit and build nothing (recommended), or allow the one build at 30 and 20 m against the tests above?** If it is built, the likely end is a miss at T4 and then option 1 all the same.
2. **Accept that R8 is run on Langtang's ground as it is**, with the reading above written into the amendments before the freeze? Recommended: yes. The other way is to declare R8 not evaluated.
3. If it is built: accept that Flat Creek, Chamoli, Kolka, Bondo and Aru would be filled and Blatten and Langtang not?

The question above whether small real hollows may be filled is answered by T8. The one on a 60 m Langtang pack becomes point 2. Nothing here says whether v0.7.0 is accepted.

## Second review, 30 December 2026: of the revision

By another AI agent. No person has reviewed it. No held-out valley and no event was run. The numbers are in `reports/v_valleys/RESULTS.md`, "Second review".

- **The recommendation stands, on narrower ground.** T4 will probably be missed in valleys where friction nearly holds the flow, and one miss ends it. In the other valleys tried, filling does what it should: flow that never came, or came several times too late, arrives between 15% early and 82% late.
- **The early arrivals were measured against the wrong reference**, 20 m cells in place of the 10 m of T4. The references themselves are not settled: in one valley flow along the grid arrives after 322, 219 and 203 s at 20, 10 and 5 m cells.
- **The 18% follows from the numbers of the protocol and from one choice**, to add two shares. With a root of squares the bound is 30%, and in cells that hold means the prototype would meet it.
- **No bound is looser than before.** Where the revision was wrong or could be read two ways it is corrected above, and no correction moves a bound.
