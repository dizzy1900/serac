# ADR-0032: False pits in valleys that cross the grid

- Status: **proposed**. Diagnosis and design only. Nothing under `src/` is changed, the owner has not decided, and no person has reviewed it
- Date: 2026-12-30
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
