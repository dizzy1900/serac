# One candidate for the next solver version, judged on one scoreboard: not ready, and what stands in the way

2 January 2027. Solver `serac-swe-voellmy` v0.7.0. **NOT r.avaflow. AI agents wrote the plan, the programs, the runs and
this page, and no person has reviewed any of it.** Every bed is made up, but for one measured flood. No run was made on the
Langtang corridor or on an event of the benchmark, and no arrival or reach there was read, computed or written. Nothing of
`solver.py`, `solver_kernel.py` or `params.py` was changed, no bound, default, stored record, test limit or registered plan.
The candidate is two switches of `solver_mend.py` that are off unless asked for. **It is not a solver version. Accepting one
is the owner's.**

> Nothing here comes from the stored ensemble or its surrogate, which were made with solver v0.2.0 and are superseded.

The plan is `CANDIDATE_PLAN.md`, committed and pushed before any program or run (commit `fd740a7`). The record is
`candidate_v0.7.0.json`. Every table between marks on this page is made from that record by
`scripts/runout_scoreboard.py`, and a test fails if one is not. Plus is late. The decision record is ADR-0057, proposed.

## 1. In short

1. **The recommendation is: not ready to be put to the owner as the next version.** The candidate passes six limits of
   harm that the plan fixed before it was built (tests, noise, a slab, the other side, strips, the flood), and it misses
   the plan's mark for "better" in valleys with sides. Section 6 has every limit; section 11 says what stands in the way.
2. **The candidate** is `velocity slopes` with `carried momentum`: both velocities get a limited slope in each cell, and
   the momentum along a face goes with the water that crosses it instead of HLL's average. It holds no number. It was
   frozen by commit `b101f05` after seven combinations had been tried on a screen of building beds (section 3).
3. **The heaviest fault was found by the second agent, not by me: in fast flow the candidate makes noise grow.** The
   solver's test of noise runs for one length of time, and there the candidate's noise looks as if it dies more slowly.
   Over five such lengths, with no friction and a level floor, noise in the depth grows to 1.2 to 8 times its size at
   Froude numbers of 2 and 4, where v0.7.0 and the independent scheme leave at most 19 %. At a Froude number of 0.6 it
   dies. It comes with `velocity slopes`, and a shorter step in time weakens it, so the likely cause is slopes in space
   with one stage in time. The reviewing agent's runs bear that out (section 12b): with two stages in time no wave grew. Whether it touches any other figure here is not known.
4. **What it gains is real and is on the late side.** In valleys with sides it is nearer to the second program in 87 of
   the 99 runs where both arrive, on building and held-back valleys alike, but by 3 to 5 points of 20 to 34 in the mean,
   not by the third that the plan asked for. In ten of the other twelve it is up to 2 points earlier where v0.7.0 was
   early already; in two, both in the drawn valley with bends at 30 m, it is later, by up to 6 points. At 30 m cells
   along the grid it gains little: there the cells cannot draw the valley. At sills it brings every limit inside the
   plan's bound, on eight building and held-back sills and on the six of the earlier study, and a sill 5 % above the
   limit is crossed in every run where v0.7.0 never crossed in five.
5. **What else it costs.** (a) On the one measured flood it brings the water 8 to 19 points earlier between the
   transformers. With the friction that other modellers use most (K 30), v0.7.0 is between 3 % late and 13 % early and
   the candidate 14 to 23 % early; with K 40 both are earlier still. Read at half a metre of water instead of at the
   first water, the candidate is nearer than v0.7.0 to the second transformer in three runs of four and further from
   the third in all four (section 6). (b) Passes: the limit for crossing at all moves to the late side by up to 8
   hundredths of the head, and on one held-back pass at 60 m the candidate never crosses where the reference does. (c) One
   slab beside a drop sends twice as much over at one placing, as the start did. (d) Seven of the solver's 549 tests are
   lost and ten gained (section 7). (e) Pools are not touched at all.
6. **The start of `SILL_MEND.md` and four other ideas were tried and left out** (section 3): the pool switches lose
   tests of films and dams, a limiter over five cells does not bring the noise under the test's tenth, and a sound step of
   second order in time does at the test's one length, but costs 2.5 steps and makes sills and passes later. It was not
   run over five lengths.
7. **The scoreboard stays.** `scripts/runout_scoreboard.py` takes any scheme and gives one table; v0.7.0's row is in the
   record, with the measured flood, the closed answer in a V and the noise case by the independent scheme, none of which
   had been set beside the others before. Since the review it has the noise case over five lengths.
8. **One thing was seen about v0.7.0 itself, and its meaning is open.** With the momentum along a face carried by the
   water that crosses it and nothing else changed, the flood at 60 m cells is 6 to 8 points earlier (section 3, column
   2). One reading is that a part of v0.7.0's agreement with the flood is the trade of momentum between neighbouring
   columns, which is an error of the scheme. The second agent's runs speak against the simple form of that: the
   difference between v0.7.0 and the candidate does not shrink from 60 to 30 m cells, as an error of the scheme should.
   So what the flood says about v0.7.0 is less sure than `MEASURED_FLOWS.md` reads, and no more than that is shown.

## 2. What was built

**The scoreboard.** `python scripts/runout_scoreboard.py run --scheme NAME --part PART --group building|held --work DIR`.
A scheme is a name or switches joined by `+`. Parts: `valleys`, `rises`, `flood`, `harm`, `cost`, and `screen`, a cut of all
of them. `tests --which lost|all` runs the solver's own tests under the scheme; `table` prints one table; `record`, `page`
and `check` make the record, write this page's tables and compare the two. v0.7.0 runs by its compiled step as it ships;
a scheme with switches by the reference step. v0.7.0's screen takes 1.3 minutes; a screen under switches took 7 to 13
minutes on a machine that was busy with other work, which is more than the "few minutes" of the plan.

v0.7.0's row was checked against the two earlier records before anything else: all 64 arrivals in valleys that both hold
are the same to the last digit, and the 106 limits at rises that both hold are the same to the six digits the earlier
record keeps.

**Three new switches**, all off, in `src/serac/models/runout/solver_mend.py`:

| Switch | What it does | In the candidate |
|---|---|---|
| `carried momentum` | the momentum along a face is the mass flux times the velocity on the side the water leaves, in place of HLL's weighted mean of the two sides | yes |
| `steady slopes` | `velocity slopes`, but a slope only where the velocity rises or falls over five cells in a row | no |
| `slopes beside rest` | the depth has its slope in a moving cell also beside a cell that does not move; a cell that does not move has none | no |

## 3. The screens, and why the candidate is what it is

The building beds of the screen: valleys B and C at 30 m cells, two sills, two wavy floors and one pass at one place of the
grid, the flood at 60 m cells, rest, a deposit, noise, one flight of drops, two slabs, the cost of a step. Valley C was also
run at 15 m for v0.7.0 and column 3 while building; those runs are in the tables of section 4.

<!-- table schemes -->
|  | Scheme | Switches |
|---|---|---|
|  | v0.7.0 | none |
| (1) | start | `velocity slopes`, `slopes at rest`, `wide slopes` |
| (2) | carried momentum | `carried momentum` |
| (3) | velocity slopes+carried momentum | `velocity slopes`, `carried momentum` |
| (4) | steady slopes+carried momentum | `steady slopes`, `carried momentum` |
| (5) | steady slopes+carried momentum+slopes beside rest | `steady slopes`, `carried momentum`, `slopes beside rest` |
| (6) | steady slopes+carried momentum+slopes beside rest+wide slopes | `steady slopes`, `carried momentum`, `slopes beside rest`, `wide slopes` |
| (7) | velocity slopes+carried momentum+gravity before+two stages | `velocity slopes`, `carried momentum`, `gravity before`, `two stages` |
<!-- end -->

<!-- table building screen -->
| What | v0.7.0 | (1) | (2) | (3) | (4) | (5) | (6) | (7) |
|---|---|---|---|---|---|---|---|---|
| valley B (two errors offset), 30 m, 0 degrees | +15.1 % | +16.0 % | +15.1 % | +14.8 % | +14.6 % | +14.9 % | +15.9 % | +13.7 % |
| valley B (two errors offset), 30 m, 31 degrees | never | never | never | never | never | never | never | never |
| valley B (two errors offset), 30 m, 45 degrees | -10.5 % | -10.6 % | -10.5 % | -10.6 % | -10.5 % | -10.5 % | -10.5 % | -11.7 % |
| valley C, 30 m, 0 degrees | +10.2 % | +11.3 % | +10.2 % | +9.9 % | +10.0 % | +10.2 % | +11.3 % | +8.8 % |
| valley C, 30 m, 31 degrees | +81.9 % | +83.6 % | +79.3 % | +78.0 % | +78.7 % | +79.2 % | +82.4 % | +77.9 % |
| valley C, 30 m, 45 degrees | +5.4 % | +2.4 % | +5.3 % | +2.5 % | +5.4 % | +5.4 % | +5.4 % | +1.2 % |
| S1: arrival at 1.05 times, 60 m, grid at 0 | never | +86.7 % | never | +62.7 % | +72.4 % | +90.6 % | +92.1 % | +76.8 % |
| S1: arrival at 1.05 times, 30 m, grid at 0 | +59.8 % | +0.5 % | +59.8 % | +0.7 % | +1.1 % | +1.2 % | +0.4 % | +5.3 % |
| S1: arrival at 1.10 times, 60 m, grid at 0 | +82.1 % | +15.3 % | +82.1 % | +16.8 % | +24.0 % | +26.2 % | +26.8 % | +20.8 % |
| S1: arrival at 1.10 times, 30 m, grid at 0 | +17.2 % | +0.4 % | +17.2 % | +0.2 % | +0.5 % | +0.3 % | +0.6 % | +2.1 % |
| S1: arrival at 1.25 times, 60 m, grid at 0 | +15.3 % | +3.2 % | +15.3 % | +4.5 % | +6.4 % | +5.9 % | +4.8 % | +3.9 % |
| S1: arrival at 1.25 times, 30 m, grid at 0 | +7.2 % | +0.7 % | +7.2 % | +0.5 % | +1.3 % | +1.2 % | +2.0 % | +0.7 % |
| S3: arrival at 1.05 times, 60 m, grid at 0 | +15.4 % | +0.7 % | +15.4 % | +1.9 % | +3.9 % | +0.7 % | +0.3 % | +5.3 % |
| S3: arrival at 1.05 times, 30 m, grid at 0 | +9.3 % | +1.1 % | +9.3 % | +0.7 % | +0.3 % | +0.1 % | +1.0 % | +3.2 % |
| S3: arrival at 1.10 times, 60 m, grid at 0 | +8.4 % | -0.3 % | +8.4 % | +0.7 % | +0.3 % | -0.9 % | -0.1 % | +1.1 % |
| S3: arrival at 1.10 times, 30 m, grid at 0 | +4.6 % | +1.1 % | +4.6 % | -0.0 % | +0.3 % | +0.3 % | +1.4 % | +0.8 % |
| S3: arrival at 1.25 times, 60 m, grid at 0 | +4.3 % | +0.8 % | +4.3 % | -0.2 % | -0.2 % | -0.5 % | +1.3 % | -1.9 % |
| S3: arrival at 1.25 times, 30 m, grid at 0 | +2.2 % | +0.9 % | +2.2 % | +0.3 % | +0.3 % | +0.2 % | +0.8 % | -0.7 % |
| W1: arrival at 1.05 times, 60 m, grid at 0 | -65.6 % | -18.5 % | -65.6 % | -65.9 % | -65.0 % | -57.3 % | -54.0 % | -64.8 % |
| W1: arrival at 1.05 times, 30 m, grid at 0 | -46.2 % | -23.8 % | -46.2 % | -47.8 % | -46.9 % | -40.5 % | -35.6 % | -47.1 % |
| W1: arrival at 1.10 times, 60 m, grid at 0 | -52.4 % | -7.1 % | -52.4 % | -54.3 % | -53.2 % | -46.0 % | -37.3 % | -53.5 % |
| W1: arrival at 1.10 times, 30 m, grid at 0 | -32.0 % | -13.0 % | -32.0 % | -33.3 % | -32.6 % | -25.7 % | -22.5 % | -33.1 % |
| W1: arrival at 1.25 times, 60 m, grid at 0 | -33.7 % | -5.8 % | -33.7 % | -33.6 % | -33.1 % | -23.7 % | -14.3 % | -32.3 % |
| W1: arrival at 1.25 times, 30 m, grid at 0 | -11.1 % | -1.5 % | -11.1 % | -14.1 % | -13.6 % | -9.0 % | -2.6 % | -13.7 % |
| W3: arrival at 1.05 times, 60 m, grid at 0 | -67.4 % | -29.6 % | -67.4 % | -67.4 % | -67.3 % | -63.4 % | -61.3 % | -67.2 % |
| W3: arrival at 1.05 times, 30 m, grid at 0 | -54.8 % | +2.6 % | -54.8 % | -55.1 % | -55.8 % | -48.2 % | -37.6 % | -54.7 % |
| W3: arrival at 1.10 times, 60 m, grid at 0 | -56.4 % | -18.2 % | -56.4 % | -55.5 % | -56.4 % | -52.0 % | -49.0 % | -56.7 % |
| W3: arrival at 1.10 times, 30 m, grid at 0 | -41.0 % | +12.2 % | -41.0 % | -42.1 % | -42.2 % | -34.2 % | -21.5 % | -41.7 % |
| W3: arrival at 1.25 times, 60 m, grid at 0 | -33.3 % | -1.7 % | -33.3 % | -33.9 % | -33.6 % | -26.8 % | -21.1 % | -34.1 % |
| W3: arrival at 1.25 times, 30 m, grid at 0 | -16.8 % | +2.0 % | -16.8 % | -18.9 % | -20.0 % | -14.6 % | -1.3 % | -18.6 % |
| P2: arrival at -0.10 of the head, 60 m, grid at 0 | -2.3 % | +8.9 % | -2.3 % | +9.8 % | +9.9 % | +9.4 % | +8.1 % | +26.7 % |
| P2: arrival at -0.10 of the head, 30 m, grid at 0 | -9.0 % | -11.6 % | -9.0 % | -11.4 % | -10.3 % | -9.2 % | -10.8 % | -2.3 % |
| P2: arrival at -0.05 of the head, 60 m, grid at 0 | -71.9 % | -66.0 % | -71.9 % | -65.1 % | -64.6 % | -65.1 % | -66.1 % | never |
| P2: arrival at -0.05 of the head, 30 m, grid at 0 | -74.7 % | -74.8 % | -74.7 % | -75.1 % | -74.7 % | -74.4 % | -74.2 % | -71.3 % |
| P2: arrival at +0.05 of the head, 60 m, grid at 0 | does not arrive, rightly | does not arrive, rightly | does not arrive, rightly | does not arrive, rightly | does not arrive, rightly | does not arrive, rightly | does not arrive, rightly | does not arrive, rightly |
| P2: arrival at +0.05 of the head, 30 m, grid at 0 | arrives, wrongly | does not arrive, rightly | arrives, wrongly | does not arrive, rightly | does not arrive, rightly | does not arrive, rightly | does not arrive, rightly | does not arrive, rightly |
| Malpasset, K 30, 60 m: A to B | -3.4 % | -9.4 % | -11.6 % | -14.1 % | -13.4 % | -13.5 % | -11.8 % | -14.0 % |
| Malpasset, K 30, 60 m: A to C | -7.1 % | -12.5 % | -13.2 % | -15.8 % | -15.2 % | -15.2 % | -13.8 % | -15.9 % |
| Malpasset, K 30, 60 m: A to B, both read at 0.5 m of water | +19.3 % | +12.5 % | +5.8 % | +4.4 % | +5.0 % | +5.0 % | +8.5 % | +4.7 % |
| Malpasset, K 30, 60 m: A to C, both read at 0.5 m of water | -6.3 % | -12.0 % | -12.5 % | -15.2 % | -14.6 % | -14.6 % | -13.1 % | -15.3 % |
| Malpasset, K 30, 60 m: highest water at nine gauges, mean size of the error | 26.7 % | 30.0 % | 26.6 % | 29.4 % | 29.1 % | 29.1 % | 29.1 % | 29.4 % |
| rest, lake, 60 m: greatest speed, change of depth | 0.0e+00 m/s, 0.0e+00 m | 0.0e+00 m/s, 0.0e+00 m | 0.0e+00 m/s, 0.0e+00 m | 0.0e+00 m/s, 0.0e+00 m | 0.0e+00 m/s, 0.0e+00 m | 0.0e+00 m/s, 0.0e+00 m | 0.0e+00 m/s, 0.0e+00 m | 0.0e+00 m/s, 0.0e+00 m |
| rest, sheet at 0.5, 60 m: greatest speed, change of depth | 0.0e+00 m/s, 0.0e+00 m | 0.0e+00 m/s, 0.0e+00 m | 0.0e+00 m/s, 0.0e+00 m | 0.0e+00 m/s, 0.0e+00 m | 0.0e+00 m/s, 0.0e+00 m | 0.0e+00 m/s, 0.0e+00 m | 0.0e+00 m/s, 0.0e+00 m | 0.0e+00 m/s, 0.0e+00 m |
| a stopped deposit, 60 m: greatest change in half an hour, speed | 0 mm, 0 m/s | 0 mm, 0 m/s | 0 mm, 0 m/s | 0 mm, 0 m/s | 0 mm, 0 m/s | 0 mm, 0 m/s | 0 mm, 0 m/s | 0 mm, 0 m/s |
| noise, Froude 0.6, 60 m: left at the end, greatest at any step | 6.9 %, 63.9 % | 12.0 %, 65.5 % | 6.9 %, 63.9 % | 9.5 %, 63.9 % | 8.6 %, 63.9 % | 8.6 %, 63.9 % | 10.0 %, 65.5 % | 9.0 %, 68.4 % |
| noise, Froude 4, 60 m: left at the end, greatest at any step | 9.4 %, 71.9 % | 52.6 %, 74.3 % | 9.4 %, 71.9 % | 25.1 %, 71.9 % | 18.9 %, 71.9 % | 18.9 %, 71.9 % | 27.7 %, 74.3 % | 10.2 %, 70.8 % |
| drops, 12 m every 600 m, 60 m, grid at 0 | -14.1 % | -11.9 % | -14.1 % | -14.4 % | -16.0 % | -16.0 % | -14.3 % | -14.6 % |
| slab 5 m, slope 0.2, drop moved 0 m, 1 in a row, placing 1, 60 m: below the drop | 123 m2 | 244 m2 | 123 m2 | 244 m2 | 244 m2 | 244 m2 | 244 m2 | 244 m2 |
| slab 5 m, slope 0.2, drop moved 0 m, 1 in a row, placing 2, 60 m: below the drop | 123 m2 | 130 m2 | 123 m2 | 123 m2 | 123 m2 | 117 m2 | 116 m2 | 128 m2 |
| slab 5 m, slope 0.2, drop moved 0 m, 1 in a row, placing 1, 30 m: below the drop | 65 m2 | 69 m2 | 65 m2 | 66 m2 | 66 m2 | 61 m2 | 60 m2 | 69 m2 |
| slab 5 m, slope 0.2, drop moved 0 m, 1 in a row, placing 2, 30 m: below the drop | 65 m2 | 69 m2 | 65 m2 | 65 m2 | 65 m2 | 89 m2 | 84 m2 | 68 m2 |
| slab 5 m, slope 0.2, drop moved -15 m, 1 in a row, placing 1, 60 m: below the drop | 150 m2 | 131 m2 | 150 m2 | 131 m2 | 131 m2 | 131 m2 | 131 m2 | 131 m2 |
| slab 5 m, slope 0.2, drop moved -15 m, 1 in a row, placing 2, 60 m: below the drop | 150 m2 | 150 m2 | 150 m2 | 150 m2 | 150 m2 | 187 m2 | 187 m2 | 150 m2 |
| slab 5 m, slope 0.2, drop moved -15 m, 1 in a row, placing 1, 30 m: below the drop | 62 m2 | 61 m2 | 62 m2 | 60 m2 | 60 m2 | 85 m2 | 84 m2 | 65 m2 |
| slab 5 m, slope 0.2, drop moved -15 m, 1 in a row, placing 2, 30 m: below the drop | 62 m2 | 63 m2 | 62 m2 | 62 m2 | 62 m2 | 214 m2 | 214 m2 | 61 m2 |
| a step on 60 cells a side | 9.6 ms | 10.5 ms, 1.09 times the plain step | 10.5 ms, 1.09 times the plain step | 10.2 ms, 1.06 times the plain step | 11.0 ms, 1.14 times the plain step | 11.5 ms, 1.20 times the plain step | 10.6 ms, 1.11 times the plain step | 24.3 ms, 2.53 times the plain step |
| mass: greatest relative change over these runs | 4.4e-16 | 4.4e-16 | 4.4e-16 | 4.4e-16 | 4.4e-16 | 4.9e-16 | 4.4e-16 | 6.7e-16 |
<!-- end -->

What the screens said, column by column:

- **(1), the start.** Sills and pools as in `SILL_MEND.md`. It does nothing for a valley with sides, and it brings the
  flood 5 to 6 points earlier.
- **(2), `carried momentum` alone.** Nothing moves at a rise, in a valley at 30 m or in the noise. The flood is 6 to 8
  points earlier. That is finding 8 of section 1.
- **(3), both.** Sills as good as the start. Valley C at 15 m along the grid goes from 11.0 to 6.2 % late, which is what
  the second agent of `VALLEY_REFERENCE.md` found in memory (11.2 to 6.4 %). The slab of the start is here too: it comes
  with `velocity slopes`.
- **(4), the limiter over five cells.** At a Froude number of 4 it leaves 19 % of the noise where (3) leaves 25 % and the
  test allows 10 %. Sills just above the limit are a little later, and one more test is lost (section 7). Left out.
- **(5) and (6), slopes beside rest, and the wide limiter.** Pools gain a part of what the start gains. Column (6) loses
  the two tests of a film ahead of a front and the three of corners at a dam. The switch counts a film of any depth as
  water, which is a fault of how I built it; it was not repaired. Left out, and with it every gain at pools.
- **(7), a sound step of second order in time** (`gravity before` with `two stages`). It brings the noise at a Froude
  number of 4 to 10.2 % at the test's one length; over five lengths it was not run. It costs 2.53 steps where the plan allows 2.2, a sill 5 % above the limit is later at 30 m (0.7
  to 5.3 %), and the pass 0.05 below the limit is never crossed at 60 m. Left out.

So the candidate is column (3). Nothing in it was chosen by a number, and nothing was changed after the freeze.

## 4. The candidate on the building beds

Valleys B, C, G and H (drawn by the seed), at 30 and 15 m cells, along the grid, with the grid moved half a cell across the
valley, and at 14, 31 and 45 degrees; the arrival 4,500 m down the valley against the second program in its form `ground`.
Then the closed answer for a uniform flow in a V.

<!-- table building valleys -->
| What | v0.7.0 | candidate |
|---|---|---|
| valley B (two errors offset), 30 m, 0 degrees | +15.1 % | +14.8 % |
| valley B (two errors offset), 30 m, 0 degrees, grid moved | -17.5 % | -18.3 % |
| valley B (two errors offset), 30 m, 14 degrees | never | never |
| valley B (two errors offset), 30 m, 31 degrees | never | never |
| valley B (two errors offset), 30 m, 45 degrees | -10.5 % | -10.6 % |
| valley B (two errors offset), 15 m, 0 degrees | +3.5 % | +1.6 % |
| valley B (two errors offset), 15 m, 0 degrees, grid moved | -2.2 % | -4.4 % |
| valley B (two errors offset), 15 m, 14 degrees | +51.7 % | +44.9 % |
| valley B (two errors offset), 15 m, 31 degrees | +54.1 % | +50.2 % |
| valley B (two errors offset), 15 m, 45 degrees | +8.7 % | +3.1 % |
| valley C, 30 m, 0 degrees | +10.2 % | +9.9 % |
| valley C, 30 m, 0 degrees, grid moved | -2.5 % | -3.0 % |
| valley C, 30 m, 14 degrees | +75.6 % | +65.3 % |
| valley C, 30 m, 31 degrees | +81.9 % | +78.0 % |
| valley C, 30 m, 45 degrees | +5.4 % | +2.5 % |
| valley C, 15 m, 0 degrees | +11.0 % | +6.2 % |
| valley C, 15 m, 0 degrees, grid moved | +8.4 % | +3.5 % |
| valley C, 15 m, 14 degrees | +31.6 % | +29.2 % |
| valley C, 15 m, 31 degrees | +21.4 % | +16.1 % |
| valley C, 15 m, 45 degrees | +14.9 % | +7.3 % |
| valley G, 30 m, 0 degrees | +17.0 % | +16.1 % |
| valley G, 30 m, 0 degrees, grid moved | +4.8 % | +4.0 % |
| valley G, 30 m, 14 degrees | +80.4 % | +70.6 % |
| valley G, 30 m, 31 degrees | +82.8 % | +79.8 % |
| valley G, 30 m, 45 degrees | +10.6 % | +7.7 % |
| valley G, 15 m, 0 degrees | +14.6 % | +9.7 % |
| valley G, 15 m, 0 degrees, grid moved | +11.8 % | +6.9 % |
| valley G, 15 m, 14 degrees | +34.3 % | +30.6 % |
| valley G, 15 m, 31 degrees | +22.1 % | +15.7 % |
| valley G, 15 m, 45 degrees | +18.6 % | +10.3 % |
| valley H, 30 m, 0 degrees | +13.3 % | +13.0 % |
| valley H, 30 m, 0 degrees, grid moved | -0.7 % | -1.1 % |
| valley H, 30 m, 14 degrees | +87.4 % | +76.8 % |
| valley H, 30 m, 31 degrees | +91.6 % | +84.5 % |
| valley H, 30 m, 45 degrees | +6.0 % | +3.2 % |
| valley H, 15 m, 0 degrees | +13.0 % | +8.4 % |
| valley H, 15 m, 0 degrees, grid moved | +9.9 % | +5.3 % |
| valley H, 15 m, 14 degrees | +35.9 % | +32.8 % |
| valley H, 15 m, 31 degrees | +25.9 % | +19.7 % |
| valley H, 15 m, 45 degrees | +15.0 % | +7.1 % |
| uniform flow in a V, sides 0.3, 15 m: discharge over exact | 0.944 | 0.974 |
| uniform flow in a V, sides 0.3, 7.5 m: discharge over exact | 0.964 | 1.006 |
| uniform flow in a V, sides 0.6, 15 m: discharge over exact | 0.847 | 1.029 |
| uniform flow in a V, sides 0.6, 7.5 m: discharge over exact | 0.941 | 0.999 |
| uniform flow in a V, sides 1.0, 15 m: discharge over exact | 1.066 | 1.052 |
| uniform flow in a V, sides 1.0, 7.5 m: discharge over exact | 0.984 | 1.105 |
| mass: greatest relative change over these runs | 6.0e-16 | 3.4e-16 |
<!-- end -->

- Moving the grid by half a cell changes v0.7.0's error in valley B at 30 m from +15 to -18 %. **No single placing of the
  grid says anything at 30 m.**
- The candidate is nearer to the second program in most rows, by 0.3 to 10 points; where v0.7.0 is early it is earlier
  by up to 2 points. Along the grid at 15 m it takes
  4 to 5 points of 11 to 15. At 30 m along the grid it takes less than 1.
- In the closed case the candidate's discharge is within 3 % of the exact one with sides of 0.3 and 0.6 where v0.7.0 is 4
  to 15 % low. With sides of 1.0 at 7.5 m it is 10 % **high** where v0.7.0 is 2 % low. That is the second of the two errors
  that offset in a steep V (`VALLEY_REFERENCE.md`, section 5): the solver's `cos(theta)` does not count the sides beside
  the lowest line, and the candidate no longer hides it. The factor was not touched (section 8).

Sills, passes and wavy floors of `SILL_MEND.md`: the limit at two places of the grid, and the arrival at fixed amounts.

<!-- table building rises -->
| What | v0.7.0 | candidate |
|---|---|---|
| P1, first surge: limit, 60 m, grid at 0 | -4.7 | -3.8 |
| P1, first surge: limit, 60 m, grid at 0.5 | -4.7 | -2.8 |
| P1, first surge: limit, 30 m, grid at 0 | -7.5 | -2.8 |
| P1, first surge: limit, 30 m, grid at 0.5 | -6.6 | -1.9 |
| P1: limit, 60 m, grid at 0 | +0.9 | +2.8 |
| P1: limit, 60 m, grid at 0.5 | +1.9 | +3.7 |
| P1: limit, 30 m, grid at 0 | +0.9 | +2.8 |
| P1: limit, 30 m, grid at 0.5 | +0.9 | +1.9 |
| P1: arrival at -0.10 of the head, 60 m, grid at 0 | -2.8 % | -2.8 % |
| P1: arrival at -0.10 of the head, 60 m, grid at 0.5 | -2.4 % | -1.6 % |
| P1: arrival at -0.10 of the head, 30 m, grid at 0 | -7.9 % | -12.6 % |
| P1: arrival at -0.10 of the head, 30 m, grid at 0.5 | -8.0 % | -13.4 % |
| P1: arrival at -0.05 of the head, 60 m, grid at 0 | -68.3 % | -67.6 % |
| P1: arrival at -0.05 of the head, 60 m, grid at 0.5 | -68.4 % | -67.5 % |
| P1: arrival at -0.05 of the head, 30 m, grid at 0 | -70.6 % | +3.2 % |
| P1: arrival at -0.05 of the head, 30 m, grid at 0.5 | -70.5 % | +1.2 % |
| P1: arrival at +0.05 of the head, 60 m, grid at 0 | does not arrive, rightly | does not arrive, rightly |
| P1: arrival at +0.05 of the head, 60 m, grid at 0.5 | does not arrive, rightly | does not arrive, rightly |
| P1: arrival at +0.05 of the head, 30 m, grid at 0 | does not arrive, rightly | does not arrive, rightly |
| P1: arrival at +0.05 of the head, 30 m, grid at 0.5 | does not arrive, rightly | does not arrive, rightly |
| P2, first surge: limit, 60 m, grid at 0 | -3.8 | +1.9 |
| P2, first surge: limit, 60 m, grid at 0.5 | -4.7 | +1.9 |
| P2, first surge: limit, 30 m, grid at 0 | -9.4 | -7.5 |
| P2, first surge: limit, 30 m, grid at 0.5 | -9.4 | -8.4 |
| P2: limit, 60 m, grid at 0 | -2.8 | +3.7 |
| P2: limit, 60 m, grid at 0.5 | -2.8 | +3.7 |
| P2: limit, 30 m, grid at 0 | -5.6 | -0.0 |
| P2: limit, 30 m, grid at 0.5 | -4.7 | -0.9 |
| P2: arrival at -0.10 of the head, 60 m, grid at 0 | -2.3 % | +9.8 % |
| P2: arrival at -0.10 of the head, 60 m, grid at 0.5 | -1.8 % | +9.6 % |
| P2: arrival at -0.10 of the head, 30 m, grid at 0 | -9.0 % | -11.4 % |
| P2: arrival at -0.10 of the head, 30 m, grid at 0.5 | -8.8 % | -11.1 % |
| P2: arrival at -0.05 of the head, 60 m, grid at 0 | -71.9 % | -65.1 % |
| P2: arrival at -0.05 of the head, 60 m, grid at 0.5 | -72.5 % | -66.3 % |
| P2: arrival at -0.05 of the head, 30 m, grid at 0 | -74.7 % | -75.1 % |
| P2: arrival at -0.05 of the head, 30 m, grid at 0.5 | -74.7 % | -75.1 % |
| P2: arrival at +0.05 of the head, 60 m, grid at 0 | does not arrive, rightly | does not arrive, rightly |
| P2: arrival at +0.05 of the head, 60 m, grid at 0.5 | does not arrive, rightly | does not arrive, rightly |
| P2: arrival at +0.05 of the head, 30 m, grid at 0 | arrives, wrongly | does not arrive, rightly |
| P2: arrival at +0.05 of the head, 30 m, grid at 0.5 | arrives, wrongly | does not arrive, rightly |
| P3, first surge: limit, 60 m, grid at 0 | -8.4 | -5.6 |
| P3, first surge: limit, 60 m, grid at 0.5 | -9.4 | -5.6 |
| P3, first surge: limit, 30 m, grid at 0 | -8.4 | -3.8 |
| P3, first surge: limit, 30 m, grid at 0.5 | -8.4 | -5.6 |
| P3: limit, 60 m, grid at 0 | -0.0 | +3.7 |
| P3: limit, 60 m, grid at 0.5 | -0.9 | +3.7 |
| P3: limit, 30 m, grid at 0 | -0.0 | +1.9 |
| P3: limit, 30 m, grid at 0.5 | -0.0 | +0.9 |
| P3: arrival at -0.10 of the head, 60 m, grid at 0 | -4.5 % | -4.4 % |
| P3: arrival at -0.10 of the head, 60 m, grid at 0.5 | -5.6 % | -6.2 % |
| P3: arrival at -0.10 of the head, 30 m, grid at 0 | -11.3 % | -17.1 % |
| P3: arrival at -0.10 of the head, 30 m, grid at 0.5 | -11.3 % | -16.9 % |
| P3: arrival at -0.05 of the head, 60 m, grid at 0 | -67.1 % | -66.4 % |
| P3: arrival at -0.05 of the head, 60 m, grid at 0.5 | -66.7 % | -66.2 % |
| P3: arrival at -0.05 of the head, 30 m, grid at 0 | -69.5 % | -71.4 % |
| P3: arrival at -0.05 of the head, 30 m, grid at 0.5 | -69.5 % | -71.3 % |
| P3: arrival at +0.05 of the head, 60 m, grid at 0 | does not arrive, rightly | does not arrive, rightly |
| P3: arrival at +0.05 of the head, 60 m, grid at 0.5 | does not arrive, rightly | does not arrive, rightly |
| P3: arrival at +0.05 of the head, 30 m, grid at 0 | does not arrive, rightly | does not arrive, rightly |
| P3: arrival at +0.05 of the head, 30 m, grid at 0.5 | does not arrive, rightly | does not arrive, rightly |
| S1: limit, 60 m, grid at 0 | +6.6 | +1.9 |
| S1: limit, 60 m, grid at 0.5 | +5.6 | +0.0 |
| S1: limit, 30 m, grid at 0 | +3.7 | -0.9 |
| S1: limit, 30 m, grid at 0.5 | +3.7 | -0.9 |
| S1: arrival at 1.05 times, 60 m, grid at 0 | never | +62.7 % |
| S1: arrival at 1.05 times, 60 m, grid at 0.5 | +528.0 % | +50.6 % |
| S1: arrival at 1.05 times, 30 m, grid at 0 | +59.8 % | +0.7 % |
| S1: arrival at 1.05 times, 30 m, grid at 0.5 | +80.4 % | +2.5 % |
| S1: arrival at 1.10 times, 60 m, grid at 0 | +82.1 % | +16.8 % |
| S1: arrival at 1.10 times, 60 m, grid at 0.5 | +83.7 % | +12.2 % |
| S1: arrival at 1.10 times, 30 m, grid at 0 | +17.2 % | +0.2 % |
| S1: arrival at 1.10 times, 30 m, grid at 0.5 | +18.3 % | +0.1 % |
| S1: arrival at 1.25 times, 60 m, grid at 0 | +15.3 % | +4.5 % |
| S1: arrival at 1.25 times, 60 m, grid at 0.5 | +15.9 % | +2.7 % |
| S1: arrival at 1.25 times, 30 m, grid at 0 | +7.2 % | +0.5 % |
| S1: arrival at 1.25 times, 30 m, grid at 0.5 | +6.8 % | -0.0 % |
| S2: limit, 60 m, grid at 0 | +4.7 | +0.9 |
| S2: limit, 60 m, grid at 0.5 | +4.7 | +0.9 |
| S2: limit, 30 m, grid at 0 | +2.8 | -0.9 |
| S2: limit, 30 m, grid at 0.5 | +2.8 | -0.0 |
| S2: arrival at 1.05 times, 60 m, grid at 0 | +84.1 % | +18.2 % |
| S2: arrival at 1.05 times, 60 m, grid at 0.5 | +83.1 % | +21.1 % |
| S2: arrival at 1.05 times, 30 m, grid at 0 | +25.3 % | -1.1 % |
| S2: arrival at 1.05 times, 30 m, grid at 0.5 | +31.7 % | +0.1 % |
| S2: arrival at 1.10 times, 60 m, grid at 0 | +32.2 % | +7.3 % |
| S2: arrival at 1.10 times, 60 m, grid at 0.5 | +34.2 % | +9.9 % |
| S2: arrival at 1.10 times, 30 m, grid at 0 | +11.2 % | -0.1 % |
| S2: arrival at 1.10 times, 30 m, grid at 0.5 | +11.5 % | -0.2 % |
| S2: arrival at 1.25 times, 60 m, grid at 0 | +9.0 % | +1.8 % |
| S2: arrival at 1.25 times, 60 m, grid at 0.5 | +9.7 % | +1.6 % |
| S2: arrival at 1.25 times, 30 m, grid at 0 | +4.3 % | +0.3 % |
| S2: arrival at 1.25 times, 30 m, grid at 0.5 | +4.0 % | +0.5 % |
| S3: limit, 60 m, grid at 0 | +1.9 | -0.9 |
| S3: limit, 60 m, grid at 0.5 | +1.9 | -0.9 |
| S3: limit, 30 m, grid at 0 | +2.8 | -0.9 |
| S3: limit, 30 m, grid at 0.5 | +3.7 | +0.0 |
| S3: arrival at 1.05 times, 60 m, grid at 0 | +15.4 % | +1.9 % |
| S3: arrival at 1.05 times, 60 m, grid at 0.5 | +14.7 % | +0.9 % |
| S3: arrival at 1.05 times, 30 m, grid at 0 | +9.3 % | +0.7 % |
| S3: arrival at 1.05 times, 30 m, grid at 0.5 | +11.1 % | +1.1 % |
| S3: arrival at 1.10 times, 60 m, grid at 0 | +8.4 % | +0.7 % |
| S3: arrival at 1.10 times, 60 m, grid at 0.5 | +8.8 % | -0.2 % |
| S3: arrival at 1.10 times, 30 m, grid at 0 | +4.6 % | -0.0 % |
| S3: arrival at 1.10 times, 30 m, grid at 0.5 | +5.2 % | +0.5 % |
| S3: arrival at 1.25 times, 60 m, grid at 0 | +4.3 % | -0.2 % |
| S3: arrival at 1.25 times, 60 m, grid at 0.5 | +4.1 % | -1.0 % |
| S3: arrival at 1.25 times, 30 m, grid at 0 | +2.2 % | +0.3 % |
| S3: arrival at 1.25 times, 30 m, grid at 0.5 | +1.9 % | -0.1 % |
| S4: limit, 60 m, grid at 0 | -0.9 | -4.7 |
| S4: limit, 60 m, grid at 0.5 | +0.0 | -2.8 |
| S4: limit, 30 m, grid at 0 | +1.9 | -0.9 |
| S4: limit, 30 m, grid at 0.5 | +2.8 | +0.0 |
| S4: arrival at 1.05 times, 60 m, grid at 0 | +14.7 % | -1.5 % |
| S4: arrival at 1.05 times, 60 m, grid at 0.5 | +12.9 % | +0.4 % |
| S4: arrival at 1.05 times, 30 m, grid at 0 | +7.0 % | -1.1 % |
| S4: arrival at 1.05 times, 30 m, grid at 0.5 | +9.7 % | -0.2 % |
| S4: arrival at 1.10 times, 60 m, grid at 0 | +9.9 % | -0.4 % |
| S4: arrival at 1.10 times, 60 m, grid at 0.5 | +9.7 % | +0.6 % |
| S4: arrival at 1.10 times, 30 m, grid at 0 | +4.7 % | -1.1 % |
| S4: arrival at 1.10 times, 30 m, grid at 0.5 | +6.5 % | -1.2 % |
| S4: arrival at 1.25 times, 60 m, grid at 0 | +5.9 % | -0.2 % |
| S4: arrival at 1.25 times, 60 m, grid at 0.5 | +5.8 % | -0.5 % |
| S4: arrival at 1.25 times, 30 m, grid at 0 | +2.9 % | -0.3 % |
| S4: arrival at 1.25 times, 30 m, grid at 0.5 | +2.9 % | -1.3 % |
| W1: limit, 60 m, grid at 0 | -24.0 | -22.6 |
| W1: limit, 60 m, grid at 0.5 | -24.0 | -25.4 |
| W1: limit, 30 m, grid at 0 | -17.1 | -18.5 |
| W1: limit, 30 m, grid at 0.5 | -19.2 | -17.8 |
| W1: arrival at 1.05 times, 60 m, grid at 0 | -65.6 % | -65.9 % |
| W1: arrival at 1.05 times, 60 m, grid at 0.5 | -66.4 % | -65.6 % |
| W1: arrival at 1.05 times, 30 m, grid at 0 | -46.2 % | -47.8 % |
| W1: arrival at 1.05 times, 30 m, grid at 0.5 | -46.4 % | -47.5 % |
| W1: arrival at 1.10 times, 60 m, grid at 0 | -52.4 % | -54.3 % |
| W1: arrival at 1.10 times, 60 m, grid at 0.5 | -54.7 % | -54.6 % |
| W1: arrival at 1.10 times, 30 m, grid at 0 | -32.0 % | -33.3 % |
| W1: arrival at 1.10 times, 30 m, grid at 0.5 | -31.8 % | -33.2 % |
| W1: arrival at 1.25 times, 60 m, grid at 0 | -33.7 % | -33.6 % |
| W1: arrival at 1.25 times, 60 m, grid at 0.5 | -32.6 % | -32.7 % |
| W1: arrival at 1.25 times, 30 m, grid at 0 | -11.1 % | -14.1 % |
| W1: arrival at 1.25 times, 30 m, grid at 0.5 | -10.4 % | -14.1 % |
| W2: limit, 60 m, grid at 0 | -28.5 | -25.4 |
| W2: limit, 60 m, grid at 0.5 | -22.6 | -27.9 |
| W2: limit, 30 m, grid at 0 | -18.5 | -18.5 |
| W2: limit, 30 m, grid at 0.5 | -17.8 | -18.5 |
| W2: arrival at 1.05 times, 60 m, grid at 0 | -67.4 % | -67.1 % |
| W2: arrival at 1.05 times, 60 m, grid at 0.5 | -67.4 % | -67.0 % |
| W2: arrival at 1.05 times, 30 m, grid at 0 | -52.6 % | -52.5 % |
| W2: arrival at 1.05 times, 30 m, grid at 0.5 | -53.2 % | -53.4 % |
| W2: arrival at 1.10 times, 60 m, grid at 0 | -55.9 % | -55.1 % |
| W2: arrival at 1.10 times, 60 m, grid at 0.5 | -55.3 % | -55.0 % |
| W2: arrival at 1.10 times, 30 m, grid at 0 | -37.4 % | -38.1 % |
| W2: arrival at 1.10 times, 30 m, grid at 0.5 | -37.8 % | -38.7 % |
| W2: arrival at 1.25 times, 60 m, grid at 0 | -32.6 % | -31.5 % |
| W2: arrival at 1.25 times, 60 m, grid at 0.5 | -32.2 % | -31.6 % |
| W2: arrival at 1.25 times, 30 m, grid at 0 | -15.1 % | -17.2 % |
| W2: arrival at 1.25 times, 30 m, grid at 0.5 | -15.2 % | -17.1 % |
| W3: limit, 60 m, grid at 0 | -38.9 | -39.9 |
| W3: limit, 60 m, grid at 0.5 | -39.9 | -39.9 |
| W3: limit, 30 m, grid at 0 | -24.7 | -22.6 |
| W3: limit, 30 m, grid at 0.5 | -23.3 | -24.7 |
| W3: arrival at 1.05 times, 60 m, grid at 0 | -67.4 % | -67.4 % |
| W3: arrival at 1.05 times, 60 m, grid at 0.5 | -70.4 % | -70.5 % |
| W3: arrival at 1.05 times, 30 m, grid at 0 | -54.8 % | -55.1 % |
| W3: arrival at 1.05 times, 30 m, grid at 0.5 | -55.3 % | -55.7 % |
| W3: arrival at 1.10 times, 60 m, grid at 0 | -56.4 % | -55.5 % |
| W3: arrival at 1.10 times, 60 m, grid at 0.5 | -61.4 % | -60.7 % |
| W3: arrival at 1.10 times, 30 m, grid at 0 | -41.0 % | -42.1 % |
| W3: arrival at 1.10 times, 30 m, grid at 0.5 | -42.1 % | -42.7 % |
| W3: arrival at 1.25 times, 60 m, grid at 0 | -33.3 % | -33.9 % |
| W3: arrival at 1.25 times, 60 m, grid at 0.5 | -42.7 % | -42.7 % |
| W3: arrival at 1.25 times, 30 m, grid at 0 | -16.8 % | -18.9 % |
| W3: arrival at 1.25 times, 30 m, grid at 0.5 | -18.3 % | -20.5 % |
| mass: greatest relative change over these runs | 4.4e-16 | 6.7e-16 |
<!-- end -->

<!-- table building flood -->
| What | v0.7.0 | candidate |
|---|---|---|
| Malpasset, K 30, 60 m: A to B | -3.4 % | -14.1 % |
| Malpasset, K 30, 60 m: A to C | -7.1 % | -15.8 % |
| Malpasset, K 30, 60 m: A to B, both read at 0.5 m of water | +19.3 % | +4.4 % |
| Malpasset, K 30, 60 m: A to C, both read at 0.5 m of water | -6.3 % | -15.2 % |
| Malpasset, K 30, 60 m: highest water at nine gauges, mean size of the error | 26.7 % | 29.4 % |
| Malpasset, K 40, 60 m: A to B | -20.1 % | -28.8 % |
| Malpasset, K 40, 60 m: A to C | -21.9 % | -29.5 % |
| Malpasset, K 40, 60 m: A to B, both read at 0.5 m of water | +12.3 % | -8.9 % |
| Malpasset, K 40, 60 m: A to C, both read at 0.5 m of water | -19.8 % | -27.7 % |
| Malpasset, K 40, 60 m: highest water at nine gauges, mean size of the error | 28.0 % | 30.0 % |
| mass: greatest relative change over these runs | 1.5e-16 | 0.0e+00 |
<!-- end -->

<!-- table building harm -->
| What | v0.7.0 | candidate |
|---|---|---|
| rest, lake, 60 m: greatest speed, change of depth | 0.0e+00 m/s, 0.0e+00 m | 0.0e+00 m/s, 0.0e+00 m |
| rest, sheet at 0.5, 60 m: greatest speed, change of depth | 0.0e+00 m/s, 0.0e+00 m | 0.0e+00 m/s, 0.0e+00 m |
| rest, sheet at 0.99, 60 m: greatest speed, change of depth | 0.0e+00 m/s, 0.0e+00 m | 0.0e+00 m/s, 0.0e+00 m |
| rest, slab at 0.5, 60 m: greatest speed, change of depth | 0.0e+00 m/s, 0.0e+00 m | 0.0e+00 m/s, 0.0e+00 m |
| a sheet under Coulomb friction, 60 m: stops after (exact 12.3 s) | 12.9 s | 12.9 s |
| strip without sides, 3 %, 60 m: against v0.7.0 | +0.00 % | -1.06 % |
| strip without sides, 5 %, 60 m: against v0.7.0 | +0.00 % | -0.96 % |
| strip without sides, 10 %, 60 m: against v0.7.0 | +0.00 % | -0.88 % |
| strip without sides, 20 %, 60 m: against v0.7.0 | +0.00 % | -0.73 % |
| strip without sides, 20 % flattening to 2.5 %, 60 m: against v0.7.0 | +0.00 % | -0.84 % |
| rest, lake, 30 m: greatest speed, change of depth | 0.0e+00 m/s, 0.0e+00 m | 0.0e+00 m/s, 0.0e+00 m |
| rest, sheet at 0.5, 30 m: greatest speed, change of depth | 0.0e+00 m/s, 0.0e+00 m | 0.0e+00 m/s, 0.0e+00 m |
| rest, sheet at 0.99, 30 m: greatest speed, change of depth | 0.0e+00 m/s, 0.0e+00 m | 0.0e+00 m/s, 0.0e+00 m |
| rest, slab at 0.5, 30 m: greatest speed, change of depth | 0.0e+00 m/s, 0.0e+00 m | 0.0e+00 m/s, 0.0e+00 m |
| a sheet under Coulomb friction, 30 m: stops after (exact 12.3 s) | 12.7 s | 13.6 s |
| strip without sides, 3 %, 30 m: against v0.7.0 | +0.00 % | -0.78 % |
| strip without sides, 5 %, 30 m: against v0.7.0 | +0.00 % | -0.78 % |
| strip without sides, 10 %, 30 m: against v0.7.0 | +0.00 % | -0.70 % |
| strip without sides, 20 %, 30 m: against v0.7.0 | +0.00 % | -0.61 % |
| strip without sides, 20 % flattening to 2.5 %, 30 m: against v0.7.0 | +0.00 % | -0.51 % |
| a stopped deposit, 90 m: greatest change in half an hour, speed | 0 mm, 0 m/s | 0 mm, 0 m/s |
| a stopped deposit, 60 m: greatest change in half an hour, speed | 0 mm, 0 m/s | 0 mm, 0 m/s |
| a stopped deposit, 30 m: greatest change in half an hour, speed | 0 mm, 0 m/s | 0 mm, 0 m/s |
| noise, Froude 0, 60 m: left at the end, greatest at any step | 4.5 %, 284.1 % | 4.9 %, 59.5 % |
| noise, Froude 0, 60 m, one row, by the independent scheme (the same for every scheme) | 17.6 %, 71.0 % | 17.6 %, 71.0 % |
| noise, Froude 0.6, 60 m: left at the end, greatest at any step | 6.9 %, 63.9 % | 9.5 %, 63.9 % |
| noise, Froude 0.6, 60 m, one row, by the independent scheme (the same for every scheme) | 19.6 %, 79.7 % | 19.6 %, 79.7 % |
| noise, Froude 1.2, 60 m: left at the end, greatest at any step | 8.7 %, 67.3 % | 12.3 %, 67.3 % |
| noise, Froude 1.2, 60 m, one row, by the independent scheme (the same for every scheme) | 22.5 %, 83.1 % | 22.5 %, 83.1 % |
| noise, Froude 2, 60 m: left at the end, greatest at any step | 8.0 %, 69.1 % | 17.4 %, 69.1 % |
| noise, Froude 2, 60 m, one row, by the independent scheme (the same for every scheme) | 12.1 %, 79.7 % | 12.1 %, 79.7 % |
| noise, Froude 4, 60 m: left at the end, greatest at any step | 9.4 %, 71.9 % | 25.1 %, 71.9 % |
| noise, Froude 4, 60 m, one row, by the independent scheme (the same for every scheme) | 10.4 %, 76.8 % | 10.4 %, 76.8 % |
| noise over five lengths of the test, Froude 0.6, 60 m, one row repeated, step at 0.5: left after each length; greatest at any step | 19, 16, 6, 3, 5 %; 83 % | 25, 30, 18, 16, 12 %; 83 % |
| noise over five lengths of the test, Froude 0.6, 60 m, eight rows, step at 0.5: left after each length; greatest at any step | 5, 5, 3, 3, 3 %; 63 % | 9, 9, 7, 5, 6 %; 63 % |
| noise over five lengths of the test, Froude 2, 60 m, one row repeated, step at 0.5: left after each length; greatest at any step | 15, 11, 9, 10, 5 %; 83 % | 31, 42, 60, 131, 179 %; 191 % |
| noise over five lengths of the test, Froude 2, 60 m, eight rows, step at 0.5: left after each length; greatest at any step | 7, 5, 4, 5, 5 %; 70 % | 19, 23, 53, 73, 116 %; 116 % |
| noise over five lengths of the test, Froude 4, 60 m, one row repeated, step at 0.5: left after each length; greatest at any step | 10, 16, 10, 15, 11 %; 82 % | 36, 74, 126, 519, 777 %; 807 % |
| noise over five lengths of the test, Froude 4, 60 m, eight rows, step at 0.5: left after each length; greatest at any step | 7, 7, 5, 4, 3 %; 73 % | 24, 42, 94, 153, 534 %; 534 % |
| noise over five lengths of the test, Froude 4, 60 m, one row repeated, step at 0.45: left after each length; greatest at any step | 10, 15, 9, 14, 10 %; 82 % | 27, 55, 83, 237, 247 %; 291 % |
| noise over five lengths of the test, Froude 4, 60 m, one row repeated, step at 0.25: left after each length; greatest at any step | 8, 13, 6, 10, 8 %; 87 % | 15, 27, 41, 33, 31 %; 87 % |
| noise over five lengths of the test, Froude 0.6, 60 m, one row, by the independent scheme (the same for every scheme): left after each length; greatest at any step | 25, 24, 12, 7, 7 %; 79 % | 25, 24, 12, 7, 7 %; 79 % |
| noise over five lengths of the test, Froude 2, 60 m, one row, by the independent scheme (the same for every scheme): left after each length; greatest at any step | 18, 15, 10, 12, 7 %; 80 % | 18, 15, 10, 12, 7 %; 80 % |
| noise over five lengths of the test, Froude 4, 60 m, one row, by the independent scheme (the same for every scheme): left after each length; greatest at any step | 11, 18, 13, 18, 12 %; 77 % | 11, 18, 13, 18, 12 %; 77 % |
| drops, 12 m every 600 m, 60 m, grid at 0 | -14.1 % | -14.4 % |
| drops, 12 m every 600 m, 60 m, grid at 0.5 | -22.1 % | -22.0 % |
| drops, 12 m every 600 m, 30 m, grid at 0 | -7.3 % | -7.3 % |
| drops, 12 m every 600 m, 30 m, grid at 0.5 | -9.8 % | -10.1 % |
| drops, 4 m every 240 m, 60 m, grid at 0 | -19.2 % | -16.6 % |
| drops, 4 m every 240 m, 60 m, grid at 0.5 | -19.4 % | -18.2 % |
| drops, 4 m every 240 m, 30 m, grid at 0 | -7.3 % | -6.9 % |
| drops, 4 m every 240 m, 30 m, grid at 0.5 | -6.5 % | -5.9 % |
| drops, 6 m every 600 m, 60 m, grid at 0 | -12.0 % | -11.7 % |
| drops, 6 m every 600 m, 60 m, grid at 0.5 | -13.5 % | -13.8 % |
| drops, 6 m every 600 m, 30 m, grid at 0 | -5.4 % | -5.2 % |
| drops, 6 m every 600 m, 30 m, grid at 0.5 | -5.7 % | -5.9 % |
| drops, 40 m every 300 m, 60 m, grid at 0 | -7.9 % | -7.4 % |
| drops, 40 m every 300 m, 60 m, grid at 0.5 | -8.6 % | -7.8 % |
| drops, 40 m every 300 m, 30 m, grid at 0 | -9.3 % | -7.2 % |
| drops, 40 m every 300 m, 30 m, grid at 0.5 | -7.3 % | -5.5 % |
| drops, 30 m every 600 m, 60 m, grid at 0 | -16.9 % | -15.7 % |
| drops, 30 m every 600 m, 60 m, grid at 0.5 | -31.7 % | -31.0 % |
| drops, 30 m every 600 m, 30 m, grid at 0 | -9.5 % | -9.3 % |
| drops, 30 m every 600 m, 30 m, grid at 0.5 | -14.9 % | -15.0 % |
| drops, 60 m every 600 m, 60 m, grid at 0 | -35.4 % | -33.5 % |
| drops, 60 m every 600 m, 60 m, grid at 0.5 | -29.9 % | -27.9 % |
| drops, 60 m every 600 m, 30 m, grid at 0 | -10.7 % | -9.8 % |
| drops, 60 m every 600 m, 30 m, grid at 0.5 | -22.8 % | -22.0 % |
| drops, 100 m every 900 m, 60 m, grid at 0 | -35.2 % | -35.1 % |
| drops, 100 m every 900 m, 60 m, grid at 0.5 | -31.9 % | -32.0 % |
| drops, 100 m every 900 m, 30 m, grid at 0 | -11.1 % | -10.6 % |
| drops, 100 m every 900 m, 30 m, grid at 0.5 | -25.5 % | -24.6 % |
| slab 5 m, slope 0.2, drop moved 0 m, 1 in a row, placing 1, 60 m: below the drop | 123 m2 | 244 m2 |
| slab 5 m, slope 0.2, drop moved 0 m, 1 in a row, placing 2, 60 m: below the drop | 123 m2 | 123 m2 |
| slab 5 m, slope 0.2, drop moved 0 m, 1 in a row, placing 1, 30 m: below the drop | 65 m2 | 66 m2 |
| slab 5 m, slope 0.2, drop moved 0 m, 1 in a row, placing 2, 30 m: below the drop | 65 m2 | 65 m2 |
| slab 5 m, slope 0.2, drop moved -15 m, 1 in a row, placing 1, 60 m: below the drop | 150 m2 | 131 m2 |
| slab 5 m, slope 0.2, drop moved -15 m, 1 in a row, placing 2, 60 m: below the drop | 150 m2 | 150 m2 |
| slab 5 m, slope 0.2, drop moved -15 m, 1 in a row, placing 1, 30 m: below the drop | 62 m2 | 60 m2 |
| slab 5 m, slope 0.2, drop moved -15 m, 1 in a row, placing 2, 30 m: below the drop | 62 m2 | 62 m2 |
| slab 5 m, slope 0.29, drop moved 0 m, 1 in a row, placing 1, 60 m: below the drop | 72 m2 | 13 m2 |
| slab 5 m, slope 0.29, drop moved 0 m, 1 in a row, placing 2, 60 m: below the drop | 67 m2 | 13 m2 |
| slab 5 m, slope 0.29, drop moved 0 m, 1 in a row, placing 1, 30 m: below the drop | 15 m2 | 3 m2 |
| slab 5 m, slope 0.29, drop moved 0 m, 1 in a row, placing 2, 30 m: below the drop | 14 m2 | 3 m2 |
| slab 5 m, slope 0.2, drop moved 0 m, 4 in a row, placing 1, 60 m: below the drop | 123 m2 | 244 m2 |
| slab 5 m, slope 0.2, drop moved 0 m, 4 in a row, placing 2, 60 m: below the drop | 123 m2 | 123 m2 |
| slab 5 m, slope 0.2, drop moved 0 m, 4 in a row, placing 1, 30 m: below the drop | 65 m2 | 66 m2 |
| slab 5 m, slope 0.2, drop moved 0 m, 4 in a row, placing 2, 30 m: below the drop | 65 m2 | 65 m2 |
| slab 20 m, slope 0.2, drop moved 0 m, 1 in a row, placing 1, 60 m: below the drop | 66 m2 | 63 m2 |
| slab 20 m, slope 0.2, drop moved 0 m, 1 in a row, placing 2, 60 m: below the drop | 72 m2 | 63 m2 |
| slab 20 m, slope 0.2, drop moved 0 m, 1 in a row, placing 1, 30 m: below the drop | 5 m2 | 13 m2 |
| slab 20 m, slope 0.2, drop moved 0 m, 1 in a row, placing 2, 30 m: below the drop | 5 m2 | 13 m2 |
| mass: greatest relative change over these runs | 0.0e+00 | 0.0e+00 |
<!-- end -->

<!-- table building cost -->
| What | v0.7.0 | candidate |
|---|---|---|
| a step on 60 cells a side | 9.6 ms | 10.2 ms, 1.06 times the plain step |
| a step on 200 cells a side | 55.3 ms | 58.1 ms, 1.05 times the plain step |
<!-- end -->

## 5. The held-back beds

Run once, after the freeze, for v0.7.0 and the candidate. Held back were: valleys A, D, E and F and three drawn valleys HV1
to HV3; four drawn sills NS1 to NS4, three passes NP1 to NP3 and three wavy floors NW1 to NW3; three drawn flights of drops
and four drawn slabs; the noise at other Froude numbers with other noise; the flood at 30 m cells and with the grid turned by
30 degrees. The fourteen held-back beds of `SILL_MEND.md` (HS, HP, HW) are in the table of rises as a third group: the
start was seen on them, the candidate was not.

The references of the drawn beds, each on two meshes or two cell sizes. A reference counts as settled if the two are less
than 1 % (0.01 of the head) apart; **NS1, NS4 and every pass are not settled**, and their rows are weaker for it.

<!-- table references -->
| Bed | What it is | Coarser | Finer | Apart, % (a pass: hundredths) | Settled |
|---|---|---|---|---|---|
| HV1 | V, sides 0.88, fall 6.8 % | 202.3 s on 2 m | 202.0 s on 1 m | 0.13 | yes |
| HV2 | V, sides 0.81, fall 5.3 %, bends of 60 m | 207.8 s on 2 m | 207.7 s on 1 m | 0.08 | yes |
| HV3 | V, sides 0.68, fall 4.5 % | 251.3 s on 3 m | 250.5 s on 1.5 m | 0.29 | yes |
| NS1 | kind sill, fall 0.0225, mu 0.0644, xi 1409.0, rise 10.5, climb 124.0, crest 70.0, back 1232.0 | 87.19 on 7.5 m | 88.12 on 3.75 m | 1.06 | **no** |
| NS2 | kind sill, fall 0.0069, mu 0.0136, xi 1274.0, rise 6.5, climb 291.0, crest 128.0, back 1047.0 | 26.8 on 7.5 m | 26.95 on 3.75 m | 0.58 | yes |
| NS3 | kind sill, fall 0.0182, mu 0.0397, xi 1360.0, rise 7.7, climb 178.0, crest 119.0, back 1269.0 | 57.19 on 7.5 m | 57.66 on 3.75 m | 0.81 | yes |
| NS4 | kind sill, fall 0.0135, mu 0.0337, xi 1359.0, rise 12.2, climb 208.0, crest 125.0, back 1489.0 | 63.12 on 7.5 m | 64.69 on 3.75 m | 2.42 | **no** |
| NP1, first surge | kind pass, slope 0.158, depth 5.5, speed 29.0 | 1.153 on 7.5 m | 1.17 on 3.75 m | 1.64 | **no** |
| NP1 | kind pass, slope 0.158, depth 5.5, speed 29.0 | 1.247 on 7.5 m | 1.268 on 3.75 m | 2.11 | **no** |
| NP2, first surge | kind pass, slope 0.231, depth 5.9, speed 39.0 | 1.12 on 7.5 m | 1.134 on 3.75 m | 1.41 | **no** |
| NP2 | kind pass, slope 0.231, depth 5.9, speed 39.0 | 1.202 on 7.5 m | 1.216 on 3.75 m | 1.41 | **no** |
| NP3, first surge | kind pass, slope 0.137, depth 7.3, speed 32.0 | 1.261 on 7.5 m | 1.275 on 3.75 m | 1.41 | **no** |
| NP3 | kind pass, slope 0.137, depth 7.3, speed 32.0 | 1.362 on 7.5 m | 1.383 on 3.75 m | 2.11 | **no** |
| NW1 | kind pools, fall 0.0405, mu 0.0329, xi 746.0, height 3.65, wavelength 538.0 | 8.569 on 7.5 m | 8.512 on 3.75 m | 0.66 | yes |
| NW2 | kind pools, fall 0.0385, mu 0.0264, xi 662.0, height 2.72, wavelength 423.0 | 4.912 on 7.5 m | 4.912 on 3.75 m | 0.00 | yes |
| NW3 | kind pools, fall 0.0411, mu 0.0324, xi 850.0, height 3.67, wavelength 239.0 | 11.32 on 7.5 m | 11.32 on 3.75 m | 0.00 | yes |
<!-- end -->

<!-- table held valleys -->
| What | v0.7.0 | candidate |
|---|---|---|
| valley A, 30 m, 0 degrees | +13.0 % | +10.7 % |
| valley A, 30 m, 0 degrees, grid moved | +8.1 % | +5.2 % |
| valley A, 30 m, 14 degrees | +28.4 % | +23.8 % |
| valley A, 30 m, 31 degrees | +18.7 % | +11.9 % |
| valley A, 30 m, 45 degrees | +9.7 % | +3.4 % |
| valley A, 15 m, 0 degrees | +8.8 % | +3.6 % |
| valley A, 15 m, 0 degrees, grid moved | +7.2 % | +1.8 % |
| valley A, 15 m, 14 degrees | +19.1 % | +13.9 % |
| valley A, 15 m, 31 degrees | +12.8 % | +6.5 % |
| valley A, 15 m, 45 degrees | +18.9 % | +12.9 % |
| valley D, 30 m, 0 degrees | +9.3 % | +9.1 % |
| valley D, 30 m, 0 degrees, grid moved | -0.7 % | -0.9 % |
| valley D, 30 m, 14 degrees | +64.2 % | +61.9 % |
| valley D, 30 m, 31 degrees | +34.7 % | +33.4 % |
| valley D, 30 m, 45 degrees | +10.4 % | +9.2 % |
| valley D, 15 m, 0 degrees | +6.9 % | +4.5 % |
| valley D, 15 m, 0 degrees, grid moved | +7.9 % | +5.3 % |
| valley D, 15 m, 14 degrees | +27.6 % | +24.1 % |
| valley D, 15 m, 31 degrees | +15.2 % | +11.5 % |
| valley D, 15 m, 45 degrees | +11.0 % | +7.2 % |
| valley E, 30 m, 0 degrees | +21.1 % | +17.8 % |
| valley E, 30 m, 0 degrees, grid moved | +20.0 % | +16.3 % |
| valley E, 30 m, 14 degrees | +21.6 % | +17.5 % |
| valley E, 30 m, 31 degrees | +17.2 % | +12.5 % |
| valley E, 30 m, 45 degrees | +12.9 % | +7.4 % |
| valley E, 15 m, 0 degrees | +14.2 % | +9.2 % |
| valley E, 15 m, 0 degrees, grid moved | +13.9 % | +9.1 % |
| valley E, 15 m, 14 degrees | +16.2 % | +10.6 % |
| valley E, 15 m, 31 degrees | +17.3 % | +11.8 % |
| valley E, 15 m, 45 degrees | +14.2 % | +9.0 % |
| valley F (two errors offset), 30 m, 0 degrees | +99.9 % | +93.7 % |
| valley F (two errors offset), 30 m, 0 degrees, grid moved | never | never |
| valley F (two errors offset), 30 m, 14 degrees | never | +140.9 % |
| valley F (two errors offset), 30 m, 31 degrees | never | never |
| valley F (two errors offset), 30 m, 45 degrees | never | never |
| valley F (two errors offset), 15 m, 0 degrees | +29.2 % | +25.0 % |
| valley F (two errors offset), 15 m, 0 degrees, grid moved | +28.1 % | +23.8 % |
| valley F (two errors offset), 15 m, 14 degrees | +39.2 % | +35.7 % |
| valley F (two errors offset), 15 m, 31 degrees | +40.3 % | +32.6 % |
| valley F (two errors offset), 15 m, 45 degrees | +48.4 % | +44.7 % |
| valley HV1, 30 m, 0 degrees | +19.7 % | +19.3 % |
| valley HV1, 30 m, 0 degrees, grid moved | -14.5 % | -14.7 % |
| valley HV1, 30 m, 14 degrees | never | never |
| valley HV1, 30 m, 31 degrees | never | never |
| valley HV1, 30 m, 45 degrees | -9.0 % | -9.0 % |
| valley HV1, 15 m, 0 degrees | +8.3 % | +6.8 % |
| valley HV1, 15 m, 0 degrees, grid moved | +2.5 % | +1.1 % |
| valley HV1, 15 m, 14 degrees | +65.1 % | +55.3 % |
| valley HV1, 15 m, 31 degrees | +36.9 % | +31.6 % |
| valley HV1, 15 m, 45 degrees | +8.5 % | +6.8 % |
| valley HV2, 30 m, 0 degrees | +58.7 % | +59.2 % |
| valley HV2, 30 m, 0 degrees, grid moved | +55.1 % | +61.0 % |
| valley HV2, 30 m, 14 degrees | +94.7 % | +84.5 % |
| valley HV2, 30 m, 31 degrees | +128.9 % | +111.2 % |
| valley HV2, 30 m, 45 degrees | never | +132.1 % |
| valley HV2, 15 m, 0 degrees | +24.7 % | +22.1 % |
| valley HV2, 15 m, 0 degrees, grid moved | +24.9 % | +22.1 % |
| valley HV2, 15 m, 14 degrees | +32.0 % | +28.5 % |
| valley HV2, 15 m, 31 degrees | +28.4 % | +22.9 % |
| valley HV2, 15 m, 45 degrees | +24.6 % | +22.8 % |
| valley HV3, 30 m, 0 degrees | +22.9 % | +22.5 % |
| valley HV3, 30 m, 0 degrees, grid moved | -12.6 % | -13.3 % |
| valley HV3, 30 m, 14 degrees | never | never |
| valley HV3, 30 m, 31 degrees | never | never |
| valley HV3, 30 m, 45 degrees | -5.5 % | -5.8 % |
| valley HV3, 15 m, 0 degrees | +9.0 % | +7.1 % |
| valley HV3, 15 m, 0 degrees, grid moved | +1.6 % | -0.9 % |
| valley HV3, 15 m, 14 degrees | +48.2 % | +42.9 % |
| valley HV3, 15 m, 31 degrees | +49.1 % | +41.9 % |
| valley HV3, 15 m, 45 degrees | +7.5 % | +1.5 % |
| mass: greatest relative change over these runs | 5.9e-16 | 6.1e-16 |
<!-- end -->

<!-- table held rises -->
| What | v0.7.0 | candidate |
|---|---|---|
| NS1: limit, 60 m, grid at 0 | +4.7 | +2.8 |
| NS1: limit, 60 m, grid at 0.5 | +5.6 | +2.8 |
| NS1: limit, 30 m, grid at 0 | +2.8 | +1.9 |
| NS1: limit, 30 m, grid at 0.5 | +2.8 | +1.9 |
| NS1: arrival at 1.05 times, 60 m, grid at 0 | +32.0 % | +12.9 % |
| NS1: arrival at 1.05 times, 60 m, grid at 0.5 | never | +13.9 % |
| NS1: arrival at 1.05 times, 30 m, grid at 0 | +11.5 % | +4.4 % |
| NS1: arrival at 1.05 times, 30 m, grid at 0.5 | +12.2 % | +5.0 % |
| NS1: arrival at 1.10 times, 60 m, grid at 0 | +14.9 % | +6.7 % |
| NS1: arrival at 1.10 times, 60 m, grid at 0.5 | +16.4 % | +8.2 % |
| NS1: arrival at 1.10 times, 30 m, grid at 0 | +7.6 % | +3.1 % |
| NS1: arrival at 1.10 times, 30 m, grid at 0.5 | +8.4 % | +3.9 % |
| NS1: arrival at 1.25 times, 60 m, grid at 0 | +9.6 % | +4.9 % |
| NS1: arrival at 1.25 times, 60 m, grid at 0.5 | +10.9 % | +6.2 % |
| NS1: arrival at 1.25 times, 30 m, grid at 0 | +6.0 % | +2.7 % |
| NS1: arrival at 1.25 times, 30 m, grid at 0.5 | +6.8 % | +3.4 % |
| NS2: limit, 60 m, grid at 0 | +6.6 | +2.8 |
| NS2: limit, 60 m, grid at 0.5 | +4.7 | +0.0 |
| NS2: limit, 30 m, grid at 0 | +3.8 | +0.0 |
| NS2: limit, 30 m, grid at 0.5 | +3.8 | +0.0 |
| NS2: arrival at 1.05 times, 60 m, grid at 0 | never | +60.6 % |
| NS2: arrival at 1.05 times, 60 m, grid at 0.5 | +154.7 % | +40.7 % |
| NS2: arrival at 1.05 times, 30 m, grid at 0 | +56.1 % | +2.0 % |
| NS2: arrival at 1.05 times, 30 m, grid at 0.5 | +56.3 % | +9.7 % |
| NS2: arrival at 1.10 times, 60 m, grid at 0 | +74.4 % | +14.5 % |
| NS2: arrival at 1.10 times, 60 m, grid at 0.5 | +55.4 % | +7.6 % |
| NS2: arrival at 1.10 times, 30 m, grid at 0 | +14.2 % | +0.5 % |
| NS2: arrival at 1.10 times, 30 m, grid at 0.5 | +17.1 % | +2.0 % |
| NS2: arrival at 1.25 times, 60 m, grid at 0 | +12.4 % | +2.7 % |
| NS2: arrival at 1.25 times, 60 m, grid at 0.5 | +12.2 % | +2.6 % |
| NS2: arrival at 1.25 times, 30 m, grid at 0 | +5.6 % | +0.6 % |
| NS2: arrival at 1.25 times, 30 m, grid at 0.5 | +5.7 % | +0.6 % |
| NS3: limit, 60 m, grid at 0 | +4.7 | +0.9 |
| NS3: limit, 60 m, grid at 0.5 | +5.6 | +1.9 |
| NS3: limit, 30 m, grid at 0 | +2.8 | +0.0 |
| NS3: limit, 30 m, grid at 0.5 | +2.8 | +0.9 |
| NS3: arrival at 1.05 times, 60 m, grid at 0 | +39.9 % | +8.8 % |
| NS3: arrival at 1.05 times, 60 m, grid at 0.5 | +44.9 % | +10.7 % |
| NS3: arrival at 1.05 times, 30 m, grid at 0 | +14.1 % | +2.8 % |
| NS3: arrival at 1.05 times, 30 m, grid at 0.5 | +15.3 % | +3.1 % |
| NS3: arrival at 1.10 times, 60 m, grid at 0 | +18.7 % | +4.8 % |
| NS3: arrival at 1.10 times, 60 m, grid at 0.5 | +20.0 % | +4.9 % |
| NS3: arrival at 1.10 times, 30 m, grid at 0 | +7.0 % | +2.0 % |
| NS3: arrival at 1.10 times, 30 m, grid at 0.5 | +7.6 % | +2.6 % |
| NS3: arrival at 1.25 times, 60 m, grid at 0 | +8.7 % | +3.2 % |
| NS3: arrival at 1.25 times, 60 m, grid at 0.5 | +8.7 % | +3.1 % |
| NS3: arrival at 1.25 times, 30 m, grid at 0 | +4.7 % | +2.0 % |
| NS3: arrival at 1.25 times, 30 m, grid at 0.5 | +4.8 % | +2.1 % |
| NS4: limit, 60 m, grid at 0 | +7.5 | +2.8 |
| NS4: limit, 60 m, grid at 0.5 | +6.6 | +2.8 |
| NS4: limit, 30 m, grid at 0 | +3.7 | +0.0 |
| NS4: limit, 30 m, grid at 0.5 | +3.7 | +0.9 |
| NS4: arrival at 1.05 times, 60 m, grid at 0 | never | +23.1 % |
| NS4: arrival at 1.05 times, 60 m, grid at 0.5 | never | +18.4 % |
| NS4: arrival at 1.05 times, 30 m, grid at 0 | +31.2 % | +1.4 % |
| NS4: arrival at 1.05 times, 30 m, grid at 0.5 | +32.5 % | +2.4 % |
| NS4: arrival at 1.10 times, 60 m, grid at 0 | +39.3 % | +5.7 % |
| NS4: arrival at 1.10 times, 60 m, grid at 0.5 | +35.1 % | +5.2 % |
| NS4: arrival at 1.10 times, 30 m, grid at 0 | +10.8 % | +0.8 % |
| NS4: arrival at 1.10 times, 30 m, grid at 0.5 | +11.0 % | +0.8 % |
| NS4: arrival at 1.25 times, 60 m, grid at 0 | +9.8 % | +2.2 % |
| NS4: arrival at 1.25 times, 60 m, grid at 0.5 | +10.1 % | +2.4 % |
| NS4: arrival at 1.25 times, 30 m, grid at 0 | +4.7 % | +1.9 % |
| NS4: arrival at 1.25 times, 30 m, grid at 0.5 | +4.8 % | +2.0 % |
| NP1, first surge: limit, 60 m, grid at 0 | -7.5 | -2.8 |
| NP1, first surge: limit, 60 m, grid at 0.5 | -9.4 | -2.8 |
| NP1, first surge: limit, 30 m, grid at 0 | -12.2 | -8.4 |
| NP1, first surge: limit, 30 m, grid at 0.5 | -12.2 | -7.5 |
| NP1: limit, 60 m, grid at 0 | -0.0 | +5.6 |
| NP1: limit, 60 m, grid at 0.5 | -0.9 | +5.6 |
| NP1: limit, 30 m, grid at 0 | -2.8 | +1.9 |
| NP1: limit, 30 m, grid at 0.5 | -2.8 | +1.9 |
| NP1: arrival at -0.10 of the head, 60 m, grid at 0 | -8.8 % | -2.7 % |
| NP1: arrival at -0.10 of the head, 60 m, grid at 0.5 | -6.1 % | +0.7 % |
| NP1: arrival at -0.10 of the head, 30 m, grid at 0 | -17.8 % | -22.9 % |
| NP1: arrival at -0.10 of the head, 30 m, grid at 0.5 | -17.2 % | -21.5 % |
| NP1: arrival at -0.05 of the head, 60 m, grid at 0 | -68.7 % | never |
| NP1: arrival at -0.05 of the head, 60 m, grid at 0.5 | -69.0 % | never |
| NP1: arrival at -0.05 of the head, 30 m, grid at 0 | -73.1 % | -74.7 % |
| NP1: arrival at -0.05 of the head, 30 m, grid at 0.5 | -73.2 % | -74.5 % |
| NP1: arrival at +0.05 of the head, 60 m, grid at 0 | does not arrive, rightly | does not arrive, rightly |
| NP1: arrival at +0.05 of the head, 60 m, grid at 0.5 | does not arrive, rightly | does not arrive, rightly |
| NP1: arrival at +0.05 of the head, 30 m, grid at 0 | does not arrive, rightly | does not arrive, rightly |
| NP1: arrival at +0.05 of the head, 30 m, grid at 0.5 | does not arrive, rightly | does not arrive, rightly |
| NP2, first surge: limit, 60 m, grid at 0 | -3.8 | +2.8 |
| NP2, first surge: limit, 60 m, grid at 0.5 | -4.7 | +1.9 |
| NP2, first surge: limit, 30 m, grid at 0 | -11.3 | -10.3 |
| NP2, first surge: limit, 30 m, grid at 0.5 | -11.3 | -9.4 |
| NP2: limit, 60 m, grid at 0 | -1.9 | +4.7 |
| NP2: limit, 60 m, grid at 0.5 | -3.7 | +4.7 |
| NP2: limit, 30 m, grid at 0 | -5.6 | -2.8 |
| NP2: limit, 30 m, grid at 0.5 | -6.6 | -1.9 |
| NP2: arrival at -0.10 of the head, 60 m, grid at 0 | -1.9 % | +13.1 % |
| NP2: arrival at -0.10 of the head, 60 m, grid at 0.5 | -1.4 % | +12.2 % |
| NP2: arrival at -0.10 of the head, 30 m, grid at 0 | -10.5 % | -13.9 % |
| NP2: arrival at -0.10 of the head, 30 m, grid at 0.5 | -10.9 % | -13.7 % |
| NP2: arrival at -0.05 of the head, 60 m, grid at 0 | -72.7 % | -62.5 % |
| NP2: arrival at -0.05 of the head, 60 m, grid at 0.5 | -72.6 % | -63.9 % |
| NP2: arrival at -0.05 of the head, 30 m, grid at 0 | -75.9 % | -76.7 % |
| NP2: arrival at -0.05 of the head, 30 m, grid at 0.5 | -75.7 % | -76.3 % |
| NP2: arrival at +0.05 of the head, 60 m, grid at 0 | does not arrive, rightly | does not arrive, rightly |
| NP2: arrival at +0.05 of the head, 60 m, grid at 0.5 | does not arrive, rightly | does not arrive, rightly |
| NP2: arrival at +0.05 of the head, 30 m, grid at 0 | arrives, wrongly | does not arrive, rightly |
| NP2: arrival at +0.05 of the head, 30 m, grid at 0.5 | arrives, wrongly | does not arrive, rightly |
| NP3, first surge: limit, 60 m, grid at 0 | -9.4 | -6.6 |
| NP3, first surge: limit, 60 m, grid at 0.5 | -7.5 | -5.6 |
| NP3, first surge: limit, 30 m, grid at 0 | -11.3 | -9.4 |
| NP3, first surge: limit, 30 m, grid at 0.5 | -11.3 | -7.5 |
| NP3: limit, 60 m, grid at 0 | +0.0 | +3.8 |
| NP3: limit, 60 m, grid at 0.5 | +1.9 | +4.7 |
| NP3: limit, 30 m, grid at 0 | +0.0 | +0.9 |
| NP3: limit, 30 m, grid at 0.5 | +0.0 | +0.9 |
| NP3: arrival at -0.10 of the head, 60 m, grid at 0 | -68.5 % | -68.7 % |
| NP3: arrival at -0.10 of the head, 60 m, grid at 0.5 | -68.1 % | -68.3 % |
| NP3: arrival at -0.10 of the head, 30 m, grid at 0 | -71.2 % | -73.8 % |
| NP3: arrival at -0.10 of the head, 30 m, grid at 0.5 | -71.2 % | -73.6 % |
| NP3: arrival at -0.05 of the head, 60 m, grid at 0 | -69.4 % | -68.5 % |
| NP3: arrival at -0.05 of the head, 60 m, grid at 0.5 | -69.0 % | -67.0 % |
| NP3: arrival at -0.05 of the head, 30 m, grid at 0 | -72.6 % | -75.2 % |
| NP3: arrival at -0.05 of the head, 30 m, grid at 0.5 | -72.7 % | -75.2 % |
| NP3: arrival at +0.05 of the head, 60 m, grid at 0 | does not arrive, rightly | does not arrive, rightly |
| NP3: arrival at +0.05 of the head, 60 m, grid at 0.5 | does not arrive, rightly | does not arrive, rightly |
| NP3: arrival at +0.05 of the head, 30 m, grid at 0 | does not arrive, rightly | does not arrive, rightly |
| NP3: arrival at +0.05 of the head, 30 m, grid at 0.5 | does not arrive, rightly | does not arrive, rightly |
| NW1: limit, 60 m, grid at 0 | -27.3 | -26.7 |
| NW1: limit, 60 m, grid at 0.5 | -21.9 | -21.2 |
| NW1: limit, 30 m, grid at 0 | -17.1 | -18.5 |
| NW1: limit, 30 m, grid at 0.5 | -17.8 | -17.1 |
| NW1: arrival at 1.05 times, 60 m, grid at 0 | -69.7 % | -69.3 % |
| NW1: arrival at 1.05 times, 60 m, grid at 0.5 | -68.4 % | -67.7 % |
| NW1: arrival at 1.05 times, 30 m, grid at 0 | -51.4 % | -52.3 % |
| NW1: arrival at 1.05 times, 30 m, grid at 0.5 | -50.9 % | -52.2 % |
| NW1: arrival at 1.10 times, 60 m, grid at 0 | -58.2 % | -57.9 % |
| NW1: arrival at 1.10 times, 60 m, grid at 0.5 | -56.5 % | -55.8 % |
| NW1: arrival at 1.10 times, 30 m, grid at 0 | -36.2 % | -37.7 % |
| NW1: arrival at 1.10 times, 30 m, grid at 0.5 | -35.8 % | -37.3 % |
| NW1: arrival at 1.25 times, 60 m, grid at 0 | -35.3 % | -34.7 % |
| NW1: arrival at 1.25 times, 60 m, grid at 0.5 | -33.0 % | -32.5 % |
| NW1: arrival at 1.25 times, 30 m, grid at 0 | -13.3 % | -16.5 % |
| NW1: arrival at 1.25 times, 30 m, grid at 0.5 | -14.0 % | -16.2 % |
| NW2: limit, 60 m, grid at 0 | -27.3 | -29.1 |
| NW2: limit, 60 m, grid at 0.5 | -32.7 | -31.5 |
| NW2: limit, 30 m, grid at 0 | -23.3 | -21.9 |
| NW2: limit, 30 m, grid at 0.5 | -20.5 | -20.5 |
| NW2: arrival at 1.05 times, 60 m, grid at 0 | -70.5 % | -69.3 % |
| NW2: arrival at 1.05 times, 60 m, grid at 0.5 | -72.4 % | -72.1 % |
| NW2: arrival at 1.05 times, 30 m, grid at 0 | -57.7 % | -57.2 % |
| NW2: arrival at 1.05 times, 30 m, grid at 0.5 | -58.0 % | -58.7 % |
| NW2: arrival at 1.10 times, 60 m, grid at 0 | -60.6 % | -60.0 % |
| NW2: arrival at 1.10 times, 60 m, grid at 0.5 | -64.3 % | -63.9 % |
| NW2: arrival at 1.10 times, 30 m, grid at 0 | -45.4 % | -45.4 % |
| NW2: arrival at 1.10 times, 30 m, grid at 0.5 | -45.9 % | -47.0 % |
| NW2: arrival at 1.25 times, 60 m, grid at 0 | -40.5 % | -38.6 % |
| NW2: arrival at 1.25 times, 60 m, grid at 0.5 | -44.2 % | -44.9 % |
| NW2: arrival at 1.25 times, 30 m, grid at 0 | -22.3 % | -23.3 % |
| NW2: arrival at 1.25 times, 30 m, grid at 0.5 | -24.3 % | -26.0 % |
| NW3: limit, 60 m, grid at 0 | -33.9 | -34.5 |
| NW3: limit, 60 m, grid at 0.5 | -24.0 | -26.1 |
| NW3: limit, 30 m, grid at 0 | -10.8 | -10.8 |
| NW3: limit, 30 m, grid at 0.5 | -14.5 | -15.7 |
| NW3: arrival at 1.05 times, 60 m, grid at 0 | -60.8 % | -61.2 % |
| NW3: arrival at 1.05 times, 60 m, grid at 0.5 | -53.2 % | -54.3 % |
| NW3: arrival at 1.05 times, 30 m, grid at 0 | -24.2 % | -26.7 % |
| NW3: arrival at 1.05 times, 30 m, grid at 0.5 | -39.3 % | -43.6 % |
| NW3: arrival at 1.10 times, 60 m, grid at 0 | -46.3 % | -47.3 % |
| NW3: arrival at 1.10 times, 60 m, grid at 0.5 | -36.9 % | -38.9 % |
| NW3: arrival at 1.10 times, 30 m, grid at 0 | -1.8 % | -5.6 % |
| NW3: arrival at 1.10 times, 30 m, grid at 0.5 | -21.4 % | -28.0 % |
| NW3: arrival at 1.25 times, 60 m, grid at 0 | -25.8 % | -27.6 % |
| NW3: arrival at 1.25 times, 60 m, grid at 0.5 | -11.3 % | -15.1 % |
| NW3: arrival at 1.25 times, 30 m, grid at 0 | +14.9 % | +7.8 % |
| NW3: arrival at 1.25 times, 30 m, grid at 0.5 | -1.7 % | -10.8 % |
| HS1: limit, 60 m, grid at 0 | +3.8 | +0.9 |
| HS1: limit, 60 m, grid at 0.5 | +2.8 | +0.0 |
| HS1: limit, 30 m, grid at 0 | +2.8 | +0.0 |
| HS2: limit, 60 m, grid at 0 | +7.5 | +2.8 |
| HS2: limit, 60 m, grid at 0.5 | +7.5 | +1.9 |
| HS2: limit, 30 m, grid at 0 | +3.7 | +0.9 |
| HS3: limit, 60 m, grid at 0 | +6.6 | +1.9 |
| HS3: limit, 60 m, grid at 0.5 | +6.6 | +2.8 |
| HS3: limit, 30 m, grid at 0 | +4.7 | +0.9 |
| HS4: limit, 60 m, grid at 0 | +9.4 | +3.8 |
| HS4: limit, 60 m, grid at 0.5 | +8.4 | +1.9 |
| HS4: limit, 30 m, grid at 0 | +5.6 | +0.9 |
| HS5: limit, 60 m, grid at 0 | +8.4 | +2.8 |
| HS5: limit, 60 m, grid at 0.5 | +8.4 | +1.9 |
| HS5: limit, 30 m, grid at 0 | +4.7 | +0.9 |
| HS6: limit, 60 m, grid at 0 | +4.7 | +0.9 |
| HS6: limit, 60 m, grid at 0.5 | +4.7 | +0.9 |
| HS6: limit, 30 m, grid at 0 | +2.8 | +0.0 |
| HP1, first surge: limit, 60 m, grid at 0 | -3.7 | -2.8 |
| HP1, first surge: limit, 60 m, grid at 0.5 | -3.7 | -1.9 |
| HP1, first surge: limit, 30 m, grid at 0 | -7.5 | -5.6 |
| HP1: limit, 60 m, grid at 0 | +0.9 | +2.8 |
| HP1: limit, 60 m, grid at 0.5 | +0.9 | +3.7 |
| HP1: limit, 30 m, grid at 0 | -0.0 | +0.9 |
| HP2, first surge: limit, 60 m, grid at 0 | -8.4 | -4.7 |
| HP2, first surge: limit, 60 m, grid at 0.5 | -7.5 | -4.7 |
| HP2, first surge: limit, 30 m, grid at 0 | -10.3 | -6.6 |
| HP2: limit, 60 m, grid at 0 | -0.9 | +4.7 |
| HP2: limit, 60 m, grid at 0.5 | +0.9 | +4.7 |
| HP2: limit, 30 m, grid at 0 | -0.9 | +1.9 |
| HP3, first surge: limit, 60 m, grid at 0 | -5.6 | -5.6 |
| HP3, first surge: limit, 60 m, grid at 0.5 | -4.7 | -4.7 |
| HP3, first surge: limit, 30 m, grid at 0 | -8.4 | -4.7 |
| HP3: limit, 60 m, grid at 0 | +0.9 | +2.8 |
| HP3: limit, 60 m, grid at 0.5 | +0.9 | +3.7 |
| HP3: limit, 30 m, grid at 0 | -0.0 | +0.9 |
| HP4, first surge: limit, 60 m, grid at 0 | -6.6 | -1.9 |
| HP4, first surge: limit, 60 m, grid at 0.5 | -5.6 | -1.9 |
| HP4, first surge: limit, 30 m, grid at 0 | -10.3 | -7.5 |
| HP4: limit, 60 m, grid at 0 | -0.9 | +3.8 |
| HP4: limit, 60 m, grid at 0.5 | -0.9 | +4.7 |
| HP4: limit, 30 m, grid at 0 | -1.9 | +0.9 |
| HW1: limit, 60 m, grid at 0 | -27.9 | -27.9 |
| HW1: limit, 60 m, grid at 0.5 | -30.3 | -30.3 |
| HW1: limit, 30 m, grid at 0 | -10.8 | -11.3 |
| HW2: limit, 60 m, grid at 0 | -24.7 | -25.4 |
| HW2: limit, 60 m, grid at 0.5 | -27.3 | -27.3 |
| HW2: limit, 30 m, grid at 0 | -17.1 | -16.4 |
| HW3: limit, 60 m, grid at 0 | -36.3 | -36.8 |
| HW3: limit, 60 m, grid at 0.5 | -43.6 | -44.6 |
| HW3: limit, 30 m, grid at 0 | -17.1 | -19.9 |
| HW4: limit, 60 m, grid at 0 | -19.2 | -19.9 |
| HW4: limit, 60 m, grid at 0.5 | -19.9 | -20.5 |
| HW4: limit, 30 m, grid at 0 | -12.2 | -12.7 |
| mass: greatest relative change over these runs | 8.9e-16 | 5.6e-16 |
<!-- end -->

<!-- table held flood -->
| What | v0.7.0 | candidate |
|---|---|---|
| Malpasset, K 30, 30 m: A to B | +2.8 % | -16.2 % |
| Malpasset, K 30, 30 m: A to C | -7.7 % | -19.8 % |
| Malpasset, K 30, 30 m: A to B, both read at 0.5 m of water | +23.2 % | +1.3 % |
| Malpasset, K 30, 30 m: A to C, both read at 0.5 m of water | -7.4 % | -20.8 % |
| Malpasset, K 30, 30 m: highest water at nine gauges, mean size of the error | 28.1 % | 26.0 % |
| Malpasset, K 30, 60 m, grid turned 30 degrees: A to B | -12.6 % | -22.7 % |
| Malpasset, K 30, 60 m, grid turned 30 degrees: A to C | -9.6 % | -19.7 % |
| Malpasset, K 30, 60 m, grid turned 30 degrees: A to B, both read at 0.5 m of water | -6.0 % | -19.9 % |
| Malpasset, K 30, 60 m, grid turned 30 degrees: A to C, both read at 0.5 m of water | -8.7 % | -19.2 % |
| Malpasset, K 30, 60 m, grid turned 30 degrees: highest water at nine gauges, mean size of the error | 28.7 % | 29.7 % |
| mass: greatest relative change over these runs | 1.5e-16 | 1.5e-16 |
<!-- end -->

<!-- table held harm -->
| What | v0.7.0 | candidate |
|---|---|---|
| noise, Froude 0.8, 60 m, other noise: left at the end, greatest at any step | 4.2 %, 63.1 % | 9.2 %, 63.1 % |
| noise, Froude 0.8, 30 m, other noise: left at the end, greatest at any step | 4.2 %, 61.4 % | 9.2 %, 61.4 % |
| noise, Froude 1.6, 60 m, other noise: left at the end, greatest at any step | 5.9 %, 67.2 % | 12.1 %, 67.2 % |
| noise, Froude 1.6, 30 m, other noise: left at the end, greatest at any step | 5.9 %, 67.2 % | 12.1 %, 67.2 % |
| noise, Froude 3, 60 m, other noise: left at the end, greatest at any step | 6.8 %, 70.4 % | 19.2 %, 70.4 % |
| noise, Froude 3, 30 m, other noise: left at the end, greatest at any step | 6.8 %, 70.4 % | 19.2 %, 70.4 % |
| drops, drawn: 70 m every 610 m, 60 m, grid at 0 | -34.7 % | -31.7 % |
| drops, drawn: 70 m every 610 m, 60 m, grid at 0.5 | -34.3 % | -31.3 % |
| drops, drawn: 70 m every 610 m, 30 m, grid at 0 | -15.9 % | -14.8 % |
| drops, drawn: 70 m every 610 m, 30 m, grid at 0.5 | -16.2 % | -15.4 % |
| drops, drawn: 63 m every 649 m, 60 m, grid at 0 | -36.0 % | -33.2 % |
| drops, drawn: 63 m every 649 m, 60 m, grid at 0.5 | -33.3 % | -30.1 % |
| drops, drawn: 63 m every 649 m, 30 m, grid at 0 | -17.6 % | -16.1 % |
| drops, drawn: 63 m every 649 m, 30 m, grid at 0.5 | -16.0 % | -15.3 % |
| drops, drawn: 22 m every 558 m, 60 m, grid at 0 | -22.8 % | -22.3 % |
| drops, drawn: 22 m every 558 m, 60 m, grid at 0.5 | -25.0 % | -23.8 % |
| drops, drawn: 22 m every 558 m, 30 m, grid at 0 | -11.0 % | -11.0 % |
| drops, drawn: 22 m every 558 m, 30 m, grid at 0.5 | -11.9 % | -11.6 % |
| slab 10 m, slope 0.25, drop moved 10 m, 1 in a row, placing 1, 60 m: below the drop | 44 m2 | 43 m2 |
| slab 10 m, slope 0.25, drop moved 10 m, 1 in a row, placing 2, 60 m: below the drop | 44 m2 | 46 m2 |
| slab 10 m, slope 0.25, drop moved 10 m, 1 in a row, placing 1, 30 m: below the drop | 1 m2 | 3 m2 |
| slab 10 m, slope 0.25, drop moved 10 m, 1 in a row, placing 2, 30 m: below the drop | 1 m2 | 3 m2 |
| slab 16 m, slope 0.28, drop moved 25 m, 1 in a row, placing 1, 60 m: below the drop | 1 m2 | 7 m2 |
| slab 16 m, slope 0.28, drop moved 25 m, 1 in a row, placing 2, 60 m: below the drop | 1 m2 | 6 m2 |
| slab 16 m, slope 0.28, drop moved 25 m, 1 in a row, placing 1, 30 m: below the drop | 0 m2 | 2 m2 |
| slab 16 m, slope 0.28, drop moved 25 m, 1 in a row, placing 2, 30 m: below the drop | 0 m2 | 2 m2 |
| slab 18 m, slope 0.3, drop moved 3 m, 1 in a row, placing 1, 60 m: below the drop | 389 m2 | 397 m2 |
| slab 18 m, slope 0.3, drop moved 3 m, 1 in a row, placing 2, 60 m: below the drop | 342 m2 | 252 m2 |
| slab 18 m, slope 0.3, drop moved 3 m, 1 in a row, placing 1, 30 m: below the drop | 777 m2 | 786 m2 |
| slab 18 m, slope 0.3, drop moved 3 m, 1 in a row, placing 2, 30 m: below the drop | 674 m2 | 691 m2 |
| slab 13 m, slope 0.24, drop moved 8 m, 1 in a row, placing 1, 60 m: below the drop | 36 m2 | 38 m2 |
| slab 13 m, slope 0.24, drop moved 8 m, 1 in a row, placing 2, 60 m: below the drop | 45 m2 | 43 m2 |
| slab 13 m, slope 0.24, drop moved 8 m, 1 in a row, placing 1, 30 m: below the drop | 0 m2 | 1 m2 |
| slab 13 m, slope 0.24, drop moved 8 m, 1 in a row, placing 2, 30 m: below the drop | 9 m2 | 1 m2 |
| mass: greatest relative change over these runs | 0.0e+00 | 1.6e-16 |
<!-- end -->

The held-back beds bear out the building beds, limit by limit, with three differences: the arrival just above a sill's
limit is inside the plan's bound here and 1.8 points outside it on the building beds; no drawn slab sends more over; and
one drawn wavy floor (NW3) is up to 9 points earlier at 30 m, which passes the limit for the other side.

## 6. The verdict, limit by limit

The limits are those of the plan's section 4, as they were written before any run. B is "better", H is "harm".

<!-- table verdict -->
| Limit | Building beds | Held-back beds |
|---|---|---|
| B1 valleys | FAILS: 30 m, in the 18 runs where both arrive: mean size 34.1 to 31.1 %, worst late +91.6 to +84.5 %; never 2 to 2 of 20; the candidate's worst late in any run +84.5 %; 15 m, in the 20 runs where both arrive: mean size 20.4 to 15.7 %, worst late +54.1 to +50.2 %; never 0 to 0 of 20; the candidate's worst late in any run +50.2 % | FAILS: 30 m, in the 26 runs where both arrive: mean size 31.2 to 28.3 %, worst late +128.9 to +111.2 %; never 9 to 7 of 35; the candidate's worst late in any run +140.9 %; 15 m, in the 35 runs where both arrive: mean size 21.9 to 17.6 %, worst late +65.1 to +55.3 %; never 0 to 0 of 35; the candidate's worst late in any run +55.3 % |
| B2 sills | FAILS: limit at 60 m: worst 6.6 to 4.7 %; limit at 30 m: worst 3.7 to 0.9 %; arrival at 1.10 times: worst 83.7 to 16.8 % | holds: limit at 60 m: worst 9.4 to 3.8 %; limit at 30 m: worst 5.6 to 1.9 %; arrival at 1.10 times: worst 74.4 to 14.5 % |
| B3 pools | FAILS: 60 m: halved on 0 of 3 beds, worst 39.9 %; 30 m: halved on 0 of 3 beds, worst 24.7 % | FAILS: 60 m: halved on 0 of 7 beds, worst 44.6 %; 30 m: halved on 0 of 7 beds, worst 21.9 % |
| B4 passes | FAILS: the limit for arriving at all moves by +0.9 to +6.6 hundredths of the head on 12 rows | FAILS: the limit for arriving at all moves by +0.9 to +8.4 hundredths of the head on 24 rows |
| H2 rest | none: 8 cases at rest and 3 deposits: nothing moves | not measured |
| H3 mass | none: greatest relative change 6.7e-16 | none: greatest relative change 6.1e-16 |
| H4 noise | HARM: left at the end 4.9 to 25.1 % (v0.7.0: up to 9.4 %), greatest at any step 71.9 %; over five lengths 5 of 8 cases grow or leave more than half, up to 777 % (v0.7.0: up to 19 %): Froude 2, 60 m, one row repeated, step at 0.5; Froude 2, 60 m, eight rows, step at 0.5; Froude 4, 60 m, one row repeated, step at 0.5; Froude 4, 60 m, eight rows, step at 0.5; Froude 4, 60 m, one row repeated, step at 0.45 | none: left at the end 9.2 to 19.2 % (v0.7.0: up to 6.8 %), greatest at any step 70.4 % |
| H5 drops | none: the mean error of a flight changes by -2.0 to +0.1 points (drops, 12 m every 600 m, 60 m) | none: the mean error of a flight changes by -3.0 to -0.2 points (drops, drawn: 22 m every 558 m, 30 m) |
| H6 slabs | HARM: 2 of 20 rows send over a quarter and 10 m2 more; slab 5 m, slope 0.2, drop moved 0 m, 1 in a row, placing 1, 60 m: 123 to 244 m2; slab 5 m, slope 0.2, drop moved 0 m, 4 in a row, placing 1, 60 m: 123 to 244 m2 | none: 0 of 16 rows send over a quarter and 10 m2 more |
| H7 the other side | none: 0 of 240 rows become more than 5 % early | HARM: 2 of 308 rows become more than 5 % early; NW3: arrival at 1.10 times, 30 m, grid at 0: -1.8 % to -5.6 %; NW3: arrival at 1.25 times, 30 m, grid at 0.5: -1.7 % to -10.8 % |
| H8 strips without sides | HARM: an arrival moves by at most 1.06 % | not measured |
| H9 the flood | HARM: the error of an interval grows by +7.6 to +10.8 points; K 30, 60 m: A to B: -3.4 % to -14.1 %; K 30, 60 m: A to C: -7.1 % to -15.8 %; K 40, 60 m: A to B: -20.1 % to -28.8 %; K 40, 60 m: A to C: -21.9 % to -29.5 % | HARM: the error of an interval grows by +10.1 to +13.5 points; K 30, 30 m: A to B: +2.8 % to -16.2 %; K 30, 30 m: A to C: -7.7 % to -19.8 %; K 30, 60 m, grid turned 30 degrees: A to B: -12.6 % to -22.7 %; K 30, 60 m, grid turned 30 degrees: A to C: -9.6 % to -19.7 % |
| H10 cost | none: a step on 60 cells a side: 10.2 ms, 1.06 times the plain step; a step on 200 cells a side: 58.1 ms, 1.05 times the plain step | not measured |
| H1 tests | HARM: 7 lost, 7 of them a fault of the scheme; 10 gained | the tests are not held back |
<!-- end -->

Read with care:

- **B1 is judged on the runs where both schemes arrive**, and it fails on its first clause there: the mean size of the
  error falls by 9 % at 30 m and by 20 to 23 % at 15 m, where the plan asked for a third. I set that third before I knew
  that at 30 m the lateness is mostly the cells'. In those runs the worst late error is smaller. Two held-back runs at
  30 m that v0.7.0 never finishes the candidate finishes 141 and 132 % late, which is later than any run of v0.7.0
  that arrives; the table gives that figure apart.
- **B2 fails on the building beds by one row**: sill S1 at 60 m, 1.10 times the limit, is 16.8 % late at one place of the
  grid where 15 % is allowed (v0.7.0: 82 and 84 %). Every limit is inside its bound, on all fourteen sills.
- **B3**: the candidate has nothing for pools. It neither helps nor harms them, but for NW3.
- **B4 fails, and this is a real cost.** v0.7.0 crosses a pass too early in its first surge (gap 252), and the candidate
  mends a part of that: the first-surge limits come nearer on 18 of 20 rows at 60 m and are unchanged on two. But the limit for crossing at all
  moves to the late side on every pass, by 1 to 8 hundredths of the head, and ends 3 to 6 hundredths late at 60 m and up to 3 late at 30 m. The
  references of the drawn passes are themselves 1.4 to 2.1 hundredths apart between their two cell sizes, so the figures
  at 30 m are within what the reference knows; those at 60 m are not. At
  0.05 below the reference's limit the candidate never crosses NP1 at 60 m. Late is the dangerous side. And below the
  limit, where a pass is crossed far too early by both, the candidate is earlier still in 25 of 46 arrivals, by up to 6
  points; H7 does not count those, because v0.7.0 was more than 5 % early there already.
- **H4 is harm, and the first table of noise does not show it.** At the test's one length the candidate leaves 5 to 25 %
  and never more than it started with. The rows "noise over five lengths" were added after the second agent's finding:
  at Froude numbers of 2 and 4 the candidate's noise grows in five of six cases, to between 1.2 and 8 times, with one
  row of noise repeated and with eight different rows, at the test's step and at the solver's default step. With a step
  half as long it stays at 15 to 41 %. v0.7.0 leaves at most 19 % in any of these and the independent scheme at most
  25 %. By H4's letter v0.7.0 is named too in one case of the first table: at rest its noise is 2.8 times larger at one
  step before it dies. The agent's own runs add: with Voellmy friction in balance on a slope, at Froude numbers of 1.5
  and 1.8, the noise did not grow over four lengths; above 2 with friction nothing was tried.
- **H8 is passed by 0.06 points on one row of ten** (1.06 % where 1 % is allowed, on the strip of 3 % at 60 m). Every
  strip arrives 0.5 to 1.1 % earlier. `FIRST_STEPS.md` found v0.7.0 up to 2.1 % late there at 60 m, so the move is likely
  towards the reference; that was not measured here.
- **H9 is harm by the plan's reading, and it depends on the reading.** The plan judges the seconds between the first
  water at the transformers, as `MEASURED_FLOWS.md` does; by that the candidate is 8 to 19 points earlier everywhere.
  Read at half a metre of water, the interval to the second transformer is nearer to the measurement with the candidate
  in three runs of four (K 30 at 60 m: +19 to +4 %; at 30 m: +23 to +1 %; K 40: +12 to -9 %; grid turned: -6 to -20 %),
  and the interval to the third is further in all four (-6 to -9 % becomes -15 to -21 % with K 30). It is one flood of
  water, with friction that other modellers use and nobody measured. The agent also found that at 30 m cells the
  candidate reaches the first transformer about 30 s later than v0.7.0 does, so a part of the shorter interval at 30 m
  is a later start; the record does not hold that time, and the figure is the agent's.
- **Outside the plan's limits**: the sheet that stops under Coulomb friction stops after 13.6 s with the candidate at
  30 m cells, where v0.7.0 gives 12.7 s and the exact time is 12.3 s; at 60 m both give 12.9 s. The plan set no limit.
- **H2, H3, H5, H10**: nothing. Nothing at rest moves, no deposit creeps, mass is kept to rounding in the runs that
  report it (valleys, rises at fixed amounts, noise, the flood), the drops are within 0.3 points of v0.7.0 or up to 3
  points nearer, and a step costs 1.05 to 1.06 plain reference steps. H3's "no depth repaired" is not in the table; the
  agent looked and found no repair in any stored run.

## 7. The solver's own tests

The tests of `tests/unit/models/test_runout_solver*.py`, run with `--runxfail` so that a known miss counts as missed, but
for `test_runout_solver_compiled.py` and `test_runout_solver_mend.py`, which compare the two steps or test switches and
mean nothing under a switch. "Lost" is met by v0.7.0 with its compiled step and missed by the scheme. The rows "lost" ran
only the 28 tests that the start's twelve belong to; the row "all" ran all 549. v0.7.0 misses 38 of the 549.

**The candidate loses seven tests that v0.7.0 meets and gains ten.** All seven count as faults of the scheme. I had
first classed the three of the noise as "a limit that only smearing meets"; the second agent showed that wrong (section
12), and the rows over five lengths bear the agent out. The other four are each small. By H1 one is enough for harm.
The figures for v0.7.0 in the last column were measured by calling the tests' own functions and are not in the record.
Gained: the front follows a channel carved through faces (two), climbing an even slope never adds energy (two), the
discharge over a sill (four) and subcritical flow down a stepped bed (two).

<!-- table tests -->
| Scheme, tests run | Tests | Missed | Lost | Gained |
|---|---|---|---|---|
| velocity slopes+carried momentum, lost | 28 | 7 | 4 | 0 |
| steady slopes+carried momentum, lost | 28 | 8 | 5 | 0 |
| steady slopes+carried momentum+slopes beside rest+wide slopes, lost | 28 | 12 | 9 | 0 |
| velocity slopes+carried momentum+gravity before+two stages, lost | 28 | 5 | 2 | 0 |
| candidate, all | 549 | 35 | 7 | 10 |
<!-- end -->

<!-- table lost -->
|  | Test | What it said | Class | Why |
|---|---|---|---|---|
| lost | `test_runout_solver_acceptance::test_run_up_lifts_the_centre_of_mass_by_its_velocity_head[0.1-60.0-0.1]` | assert 0.8952060978109566 == 1.0 ± 0.1 | a | a front that runs up a slope of 0.1 at 60 m lifts its centre of mass to 0.90 of the velocity head, where v0.7.0 gives 0.93 and the test allows 0.90 to 1.10 |
| lost | `test_runout_solver_channels::test_noise_on_a_uniform_flow_decays[1.2]` | assert 0.00735780964548306 < (0.1 * 0.05962151635472318 | a | first classed as a limit that only smearing meets; the second agent showed that over five lengths of the test the noise grows at Froude numbers of 2 and 4 |
| lost | `test_runout_solver_channels::test_noise_on_a_uniform_flow_decays[2.0]` | assert 0.010358805424557811 < (0.1 * 0.05962151635472318 | a | first classed as a limit that only smearing meets; the second agent showed that over five lengths of the test the noise grows at Froude numbers of 2 and 4 |
| lost | `test_runout_solver_channels::test_noise_on_a_uniform_flow_decays[4.0]` | assert 0.014980949360468534 < (0.1 * 0.05962151635472318 | a | first classed as a limit that only smearing meets; the second agent showed that over five lengths of the test the noise grows at Froude numbers of 2 and 4 |
| lost | `test_runout_solver_channels::test_v16_the_centre_of_mass_moves_at_momentum_over_mass[0.2]` | AssertionError: [-0.0035438127285202237, -0.0023731561366622245] | a | counted as a fault by the plan's rule, though the drift is less than half of v0.7.0's at both cell sizes (0.35 and 0.24 % against 0.83 and 0.51 %; 5 % allowed): the test also asks that it falls by 35 % from 60 to 30 m, and it falls by 33 % |
| lost | `test_runout_solver_pools::test_pools_in_a_diagonal_channel_are_no_worse_than_with_v0_7_0[high-3 m every 400 m]` | AssertionError: -0.3801, and v0.7.0 gave -0.3583 | a | the candidate is earlier than v0.7.0 on a bed where v0.7.0 is already early |
| lost | `test_runout_solver_pools::test_pools_that_should_hold_water_back_do_not_let_it_through_sooner` | assert 1260.905411199206 >= (0.99 * 1303.0 | a | behind pools of 4 m every 560 m at 60 m the candidate is 3.2 % earlier than v0.7.0, whose own arrival is the test's limit |
| gained | `test_runout_solver_acceptance::test_a_front_follows_a_channel_carved_through_faces[EED]` |  |  |  |
| gained | `test_runout_solver_acceptance::test_a_front_follows_a_channel_carved_through_faces[EEEED]` |  |  |  |
| gained | `test_runout_solver_acceptance::test_climbing_an_even_slope_never_adds_energy[0.1]` |  |  |  |
| gained | `test_runout_solver_acceptance::test_climbing_an_even_slope_never_adds_energy[0.2]` |  |  |  |
| gained | `test_runout_solver_acceptance::test_subcritical_flow_down_a_stepped_bed_moves_at_its_own_speed` |  |  |  |
| gained | `test_runout_solver_acceptance::test_v13_discharge_over_a_sill[10.0]` |  |  |  |
| gained | `test_runout_solver_acceptance::test_v13_discharge_over_a_sill[2.5]` |  |  |  |
| gained | `test_runout_solver_acceptance::test_v13_discharge_over_a_sill[20.0]` |  |  |  |
| gained | `test_runout_solver_acceptance::test_v13_discharge_over_a_sill[5.0]` |  |  |  |
| gained | `test_runout_solver_channels::test_v16_in_subcritical_flow_down_a_stepped_bed` |  |  |  |
<!-- end -->

The twelve tests that the start loses, one by one. No test was changed.

| Tests | With the candidate | What it is |
|---|---|---|
| noise on a uniform flow decays, Froude 0.6 | met (9.5 %) | |
| the same at 1.2, 2 and 4 | **lost** (12, 17, 25 % left; 10 % allowed) | **A fault of the scheme at 2 and 4**: over five lengths the noise grows (section 6). At 1.2 it was not run for longer. The test's tenth is stricter than what a scheme of second order leaves at one length (the independent scheme: 10 to 22 % of one row), but it is catching a real fault here and should not be raised for this candidate |
| the deposit of a stopped flow does not creep | met | the creep came with `slopes at rest`, which the candidate does not have |
| a film ahead does not change a front going uphill (two) | met | a fault of `slopes at rest`: it counts a film of 1e-9 m as water |
| corners do not lower a dam (three) | met | lost with the wide limiter and the slopes at rest |
| pools in a diagonal channel, "low, 4 m every 250 m" (two) | met | lost with the slopes at rest |

So of the twelve the candidate loses three, and all three are the noise. The other four that it loses are in the table
above; the whole set was not run for the start in this work, so whether the start loses them too is not known here.

## 8. The factor on gravity and the friction on a side were kept apart

Both are open questions for a specialist (ADR-0042, gap 273) and neither was changed. The reference in a valley is the
second program in its form `ground`, which has the solver's own factor and friction, so a gain against it is a gain in
numerics and says nothing on either question. Two things follow for a reader:

- In the steep valleys (B, F, HV1, HV2) v0.7.0's error along the grid is two errors that offset, and the closed case of
  section 4 shows the candidate removing one of them only: its discharge with sides of 1.0 is 5 to 10 % high. **A
  version built on the candidate would be early along the lowest line of a steep V until the factor is settled.**
- With the drive of ADR-0042 the right arrival in a steep V is up to a quarter earlier or a fifth later than `ground`
  (gap 307). The 3 to 5 points that the candidate gains are small beside that.

## 9. What I expected, and what came

| | Expected in the plan | Came |
|---|---|---|
| 1 | v0.7.0's row gives the stored numbers | **Right**: 64 of 64 arrivals, 106 of 106 limits to six digits |
| 2 | Ideas 1 and 2 take 40 to 60 % of the lateness along the grid at 15 m in a V, a third in the gorge; at 30 m a quarter to a half | **Right in three V-shaped valleys of ten at 15 m** (A 59, B 54, C 44 %); the other seven take 11 to 36 %, the gorge 35 %. **Wrong at 30 m**: -1 to 18 % |
| 3 | Across the grid the gain is smaller, and steep valleys that never arrive at 30 m still do not | **Half right**: in points the gain across the grid is as large or larger; of eleven runs that never arrive, nine still do not |
| 4 | At 45 degrees and 30 m the candidate is earlier still; two chances in five that H7 is passed there | **Not passed there**: the early rows stay within a point |
| 5 | Sills: B2 holds | **By the limits yes; by one arrival row on the building beds no** |
| 6 | Pools: with idea 4 half of the start's gain is kept and no deposit creeps | **Wrong**: a quarter at best, and the switch as built loses five tests |
| 7 | Noise: with idea 3 under 10 % up to a Froude number of 2 | **Not measured at 2 on the screen**; at 4 it leaves 19 %. I did not expect that noise could grow, and looked at one length only |
| 8 | Passes not mended; B4 fails by one or two hundredths | **Fails, by more**: up to 6.6 and 8.4 hundredths |
| 9 | The flood moves by less than 3 points | **Wrong**: 8 to 19 points |
| 10 | The second-order step in time does not pay | **Right** |
| 11 | One chance in four that the candidate is ready | **Not ready.** The obstacles I named (corners at a dam, 45 degrees) are not the ones; the noise, the flood and the passes are |

## 10. Where this departs from the plan

1. **A screen under switches takes 7 to 13 minutes**, not a few.
2. **Ideas 3 to 6 were tried on the screen and on the start's lost tests only**, each in one combination. Idea 4 as built is
   not what the plan says: it has no slope in a cell that does not move, which is more than a cell that friction holds, and
   it counts a film as water.
3. **The test files**: two of the solver's test files are left out (section 7), so the counts are not those of
   `SILL_MEND.md`.
4. **The limit "ready" was written badly**: "B3 or B4 does not fail" can be read as "neither" or as "not both". Both fail,
   so the reading does not matter here.
5. **Rest, the deposit, the sheet that stops, the strips and the cost** were measured on the building side only.
6. **The fourteen held-back beds of the earlier study** were run for their limits only, with the grid at one place at 30 m.
7. **The drawn valleys' reference** is on the coarse and the middle mesh of the earlier study's three; the two are 0.1 to
   0.3 % apart.
8. **Before the long runs the load of the machine was above 14 for the whole hour I waited**; they then went ahead at the
   lowest priority. The cost of a step was measured while other work ran.
9. **The ground of the flood** was fetched again for this work; its two files have the checksums of the ledger, and the
   ledger was left as it was.
10. **The start was not run in full**, only on the screen.
11. **Valleys A to D were not unseen.** `VALLEY_REFERENCE.md` already gives this pair of switches on A, B, C and D at 15 m
    along the grid, from the second agent of that study, and I had read it. So the held-back A and D are held back from
    the building here, and not from what was known. E, F and the three drawn valleys were new.
12. **After the freeze and after the review the scoreboard was changed**: the noise case over five lengths and the flood's
    intervals read at half a metre were added, B1 prints the candidate's worst run apart, and the verdict counts B3 with
    B4, a limit that was not measured and missing tests as obstacles. The candidate was not changed. The noise over five lengths
    was run with the test's noise only; the held-back noise was run for one length, so H4 reads "none" on the held-back
    side and means little there.

## 11. What stands in the way, in order

1. **Noise grows in fast flow.** A solver whose small disturbances grow at Froude numbers of 2 and above, on a level
   floor without friction, cannot be a version as it stands. What it needs is known in outline: a second stage in time,
   or a limiter that does not steepen a wave; the one two-stage form tried here costs 2.5 steps and makes sills and
   passes later. The reviewing agent tried it over four lengths: nothing grew (section 12b). Whether friction as in a real flow tames it above a Froude number
   of 2 is not known.
2. **The flood.** Between the first water at the transformers the candidate is 14 to 23 % early on the only measured
   case with its published friction, and v0.7.0 is between 3 % late and 13 % early. Read at half a metre the picture is
   mixed. Until a second measured flow, or friction that was measured, says which is right, this stays open. It is a
   question of evidence, not of code.
3. **Passes move to the late side**, and below the limit they are crossed earlier still. Nothing tried here mends a
   pass (gap 319 stands).
4. **In valleys the gain is a tenth of the error at 30 m and a fifth at 15 m, not a third.** Along the grid at 30 m it is
   between nothing and 18 % of the lateness. The larger part of the lateness there is the cells. A solver version does
   not cure it; finer cells or a mesh that follows the valley do (`VALLEY_REFERENCE.md`).
5. **The slab beside a drop**, one bed at one placing at 60 m (123 to 244 m² per metre), unexplained. It comes with
   `velocity slopes`. Four drawn slabs do not show it.
6. **Pools are untouched**, and the switches that help them lose tests.
7. **Four small faults in the solver's tests** (section 7): two beds with pools a little earlier, a run-up 3 points lower,
   and a drift that is smaller than v0.7.0's and falls a little too slowly under refinement.

**If the owner wanted it all the same, acceptance would cost**: a compiled form of the two switches in `solver_kernel.py`
and the tests that hold it equal to the reference step; the growth of noise removed first; a decision on the lost tests that remain;
every stored record of v0.7.0 made again (the tables of `SOLVER_ERRORS.md`, the verification cases of gap 84, the
benchmark conditions and the cost per run, which took about four processor-hours when last made); the frozen design and
the launch record named again; and the warning of ADR-0054 for places behind a rise kept, because pools and passes are
not mended. None of that was started.

## 12. What a second agent found

One fresh agent (model `opus`) was given the plan, the diff, the page and the rules, and was asked to refute the result.
It read the page before the solver's whole test set was in. It ran cases of its own for about half a processor-hour.
Its figures are quoted as its own where the record does not hold them. What it found, and what was done:

| | What it found | What was done |
|---|---|---|
| 1 | **H4 said "none", but the candidate's noise grows in fast flow** when the case runs for longer than the test's one length; it comes with `velocity slopes`, and depends on the step in time | Confirmed by runs of my own, now in the record (section 4, "noise over five lengths"). H4 is harm. Findings 3 of section 1 and 1 of section 11 are new |
| 2 | The class "a limit that only smearing meets" is wrong for the noise tests at a Froude number of 4 and doubtful at 2. The page had set eight rows of the solver beside one row of the independent scheme; on one row the candidate leaves 69 % at 4 where the independent scheme leaves 10 % at 60 m and 35 % at 7.5 m (the agent's figures) | The class is now a fault of the scheme; section 7 and the record say so. The advice to raise the tests' limit is withdrawn |
| 3 | "A part of v0.7.0's agreement with the flood is an error" is one reading and was not shown: the difference between v0.7.0 and the candidate does not shrink from 60 to 30 m | Finding 8 of section 1, ADR-0057 and gap 331 now say what was seen and that its meaning is open |
| 4 | The harm on the flood depends on how an arrival is read; at half a metre the candidate is nearer at the second transformer in three runs of four. "v0.7.0 was early already" is false at 30 m. K 40 was left out of a range. At 30 m the candidate starts later at the first transformer | The intervals read at half a metre are in the tables; sections 1, 6 and 11 are corrected. The later start is quoted as the agent's; the record does not hold it |
| 5 | B1's "worst late" for the held-back valleys at 30 m left out two runs that only the candidate finishes, 141 and 132 % late | The table prints them apart and section 6 says on which runs B1 is judged |
| 6 | The verdict's program left B3 and B4 out of "ready", took "not measured" and missing tests as no obstacle, does not check H3's repairs and drops a flight that never arrives | The first three are corrected. H3's repairs and the flight are not; section 6 says so. None changes the answer |
| 7 | Two harms of the record were not in the prose: the sheet stops later at 30 m; below the limit 25 of 46 arrivals at passes become earlier | Both are in section 6 |
| 8 | "Right at 15 m" in section 9 picked its valleys: three of ten are in the range I had named | Corrected |
| 9 | "None at 30 m along the grid" and "a quarter" were too round; "eight combinations" were seven; valleys A to D were not unseen, because the earlier study gives this pair on them at 15 m | Corrected; the last is departure 11 |

What it checked and found sound: the counts "87 of 99", "18 of 20" and "nine of eleven"; that `check` runs and `drawn`
gives the page's beds; that the freeze commit is older than the long runs; from the code, that `carried momentum` has the
right sign, also beside a dry cell, and keeps momentum; that the diff touches none of `solver.py`, `solver_kernel.py` and
`params.py`, nor the factor on gravity or the friction on a side. What it did not check: the commands of section 14
but for `check` and `drawn`; that v0.7.0 is the same to the last digit, by a run; the cause of the slab; the classes of
the four other lost tests; whether the growth of noise changes any valley or flood figure here.

## 12b. What the reviewing agent repeated and added

The agent that reviewed the pull request made runs of its own. Its programs are not in the repository and the record does not hold these figures.

**Three sills that nobody had seen,** drawn by it before this work began, with a third scheme of its own beside the independent one (the two agree within
0.8 %). The least depth of release that crosses, in per cent above the mean of those two, at two places of the grid:

| Sill | v0.7.0, 60 m | Candidate, 60 m | v0.7.0, 30 m | Candidate, 30 m |
|---|---|---|---|---|
| A: fall 1.2 %, 8 m high | +7.2, +6.2 | +2.2, +1.9 | +4.7, +4.7 | +1.2, +2.2 |
| B: fall 2.2 %, 11 m high | +5.4, +8.0 | +0.8, +1.9 | +5.1, +5.1 | +1.6, +1.9 |
| C: fall 0.8 %, 6 m high | +3.4, +3.6 | +0.2, -0.2 | +2.7, +1.8 | +0.2, 0.0 |

So the gain at sills is real.

**The growth of noise, with one smooth wave in place of noise.** A wave of 0.2 % of a depth of 4 m, on a level stream without friction, 30 m cells, the solver's own
step, over some four lengths of the noise test. The greatest height at any step, as a multiple of the first:

| Froude number, length of the wave | v0.7.0 | Independent scheme | `carried momentum` alone | Candidate | Candidate with `gravity before` and `two stages` |
|---|---|---|---|---|---|
| 1.5, 12 cells | 1.0 | 1.0 | 1.0 | 2.0 | 1.0 |
| 1.5, 24 cells | 1.0 | 1.0 | 1.0 | 3.2 | 1.0 |
| 3, 12 cells | 1.0 | 1.0 | 1.0 | 13 | 1.0 |
| 3, 24 cells | 1.0 | 1.0 | 1.0 | 7.4 | 1.0 |
| 4, 12 cells | 1.0 | 1.0 | 1.0 | 16 | 1.0 |
| 4, 24 cells | 1.0 | 1.0 | 1.0 | 8.5 | 1.0 |

- **It is worse than this page says:** up to 16 times, and there already at a Froude number of 1.5. At 0.5 nothing grows. Waves of 6 cells die at every speed.
- **The cause is shown:** `velocity slopes` alone gives the candidate's figures, `carried momentum` alone gives none, and a second stage in time takes the growth
  away altogether. At the end of the run that scheme leaves about what the independent one leaves.
- So the first obstacle of section 11 can be met, at the price that section 3 gives for that scheme: 2.5 times the cost of a step, and sills and passes later than with the candidate.
  **It does not make a version ready:** the flood, the passes, the pools and the valleys stay as they are.

**Against ADR-0059,** which asks that every arrival be within 5 % of its reference for a forecast to keep its promise: the candidate's mean error in valleys with sides is some 30 % at 30 m and 16 to 18 % at
15 m, so it is far from it there.

## 13. What is not verified

- The candidate runs only as switches on the reference step. It has no compiled form, and it was never run on real ground
  but for the one flood.
- Valleys E to H and the drawn valleys rest on the second program alone; no third program has run them.
- Valleys were run at 30 and 15 m only, rises at 60 and 30 m only, and rises only on strips along the grid.
- Why the slab sends more over, and why the flood is earlier by more at 30 m than at 60 m, were not looked into.
- **Whether the growth of noise has entered any other figure of this page** (a valley, a sill, the flood) is not known.
  The runs with friction that the agent made did not grow, which is some comfort and no proof.
- The figures quoted as the agent's were not repeated by me, but for the growth of noise.
- The corrections after the review were not reviewed again.
- No person has reviewed the plan, the programs, the record or this page.

## 14. To repeat it

```
python scripts/measured_flows_fetch.py malpasset          # the flood's ground is not in the repository
python scripts/runout_scoreboard.py run --scheme v0.7.0 --part screen --work DIR      # then --scheme candidate
python scripts/runout_scoreboard.py run --scheme candidate --part valleys --group building --work DIR
                                            # parts: valleys rises flood harm cost; groups: building held
python scripts/runout_scoreboard.py tests --scheme candidate --which all --work DIR   # v0.7.0 first
python scripts/runout_scoreboard.py record --work DIR --frozen-by b101f05
python scripts/runout_scoreboard.py page
python scripts/runout_scoreboard.py check
```

The fetch adds two lines to the ledger for files it holds already. `record` fills the other columns of section 3 only
if the screen, and `tests --which lost`, were run for each scheme of that table, named by its switches joined with `+`.
`check` needs no runs: it makes every table again from the runs that the record holds.

<!-- table cost of the work -->
|  |  |
|---|---|
| Runs in the record | 1576 |
| Runs that failed | 0 |
| Processor time of those runs, hours | 8.1 |
<!-- end -->

The tests, the trials before the first part and the second agent's runs are not in that figure. With them the work used
about 12 processor-hours, by my estimate.
