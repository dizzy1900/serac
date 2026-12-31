# Four checks of solver v0.7.0 that were left open when it was accepted

> **NOT r.avaflow.** Everything here is about `serac-swe-voellmy`, on water that is made up. AI agents wrote the solver, these checks and
> their review. No person has reviewed any of it. No arrival and no reach at Langtang was read, computed for a report or written down.

`scripts/runout_solver_checks.py` makes the measurements. **Sections 1 to 4 were committed before any of them was run.** Only the
program's plumbing had been tried: that it starts, how long a step takes, and the names of its fields. The solver, its kernel, its parameters and all bounds stay as they are.
A fault that shows up is described and not mended here.

**What was known beforehand**, so none of this is blind: the arrivals over drops at 0, 15, 30 and 45 m; the speeds at 60 m cells; and item 7 of ADR-0030, that
pools in diagonal channels are crossed too early. While planning, one more thing was seen: the speeds in the channel **120 m** wide at 30 m cells are
already stored, as "4 cells of 30 m" in `reports/runout_benchmark/evidence/solver_gates_v*.json`. Gap 180 says that no speed at 30 m is. Only those at 240 m are missing.

## 1. The plain and the compiled step on the ground of the corridor

**Measured.** Both versions start from the same made-up state on the corridor's elevation (sha256 `c00e9032…`, links mode) and go side by side. After every step the depth and both velocities
of every cell are compared, with the time and the length of the step. At the end also the greatest depth and speed, the volumes and the flags. Each solver has the other's step taken away from it.

| Water | 60 m cells | 30 m cells | What it is for |
|---|---|---|---|
| 400 patches of moving debris all over the domain, 1 to 32 m deep, up to 25 m/s, friction 0.05, eroding | 200 steps | 30 | every kind of ground at once |
| The same patches as water, friction 0.005, two in five of them films of 1 mm to 0.3 m, no erosion | 200 | 30 | thin water, fast water |
| One mass at rest, as in `compiled_v0.6.0.json` | 200 | 150 | a window that moves and grows |

The number of steps is what a few minutes allow: the plain step takes about a second on the whole grid at 60 m and several at 30 m. The patches make up for it, because they cover many places from the first step.
Beside each run stands how many wet cells the new rule for banks acts on, and at how many wet corners the fall is uneven, so that nobody has to assume that the new code was used.

**Judged.** Equal means equal in every value at every step, with no tolerance. One difference anywhere is a fault, and is reported with its step and size, without its place. As a check of the check, a start that differs in the last
digit of one depth must be found unequal. The arrival field is not opened. **Not covered:** side outlets, `carve` mode, other beds, long runs.

## 2. Speed in slanting channels at 30 m cells (gap 180)

**Measured.** `oblique_channel()` of the solver's tests, between banks of 150 m, for five angles, two widths and both cell sizes, with v0.7.0 and with v0.6.0. The solver of v0.6.0 comes from commit `917f30d`, unpacked outside the repository.

**Judged.** The 60 m values must agree with those stored in `verification_v*.json` to the four digits stored there, and the 120 m channel at 30 m with the benchmark's evidence. Otherwise the measurement is wrong and is not used.
Each speed is set beside the tests' bound of 5 % and G5's of 0.90. For the comparison with r.avaflow: would its limit of 5 % on speed catch v0.6.0 at 30 m in its three slanting channels? Yes only if all three are more than 5 % off.

## 3. Beds with drops, moved by quarters of a cell (gap 186)

**Measured.** The seven beds, each moved by 0, 7.5, 15 and 22.5 m at 30 m cells and by 0, 15, 30 and 45 m at 60 m, and the four old places at 30 m again. Each place has its own reference, the independent scheme at 3.75 m cells. Two rules for "arrived": that of
`ARRIVAL_EFFECTS.md`, and that of the tests and `grid_convergence_v0.6.0.json`. Both solvers, because ADR-0030 says that these arrivals are the same to the last digit, and the new places have not been tried.

**Judged.** The old places must give the stored numbers to within 0.002. Then the median and the worst of the four places, old and new side by side, minus is early. The median is the mean of the middle two. It is said for how many beds
the worst place gets worse or better by more than one point, and how many of the 28 places are within 10 %. No bound hangs on this.

## 4. Pools in a channel that runs diagonally (ADR-0030, item 7)

**Measured.** Four floors that fall 4 % and carry waves of 2 m by 250 m, 3 by 400, 4 by 560 and 4 by 250 (height above and below the slope, by wavelength). They span the range of the review that found this. 8 m of water, 720 m long, starts at rest in a channel two cells wide at 45 degrees and has to
arrive 2.1 km on. The reference is this solver on the same floor along the grid at 7.5 m cells. The independent scheme at 3.75 m stands beside it, and so do the floor without waves and the floor along the grid at the same cells. The beds were not tried before they were chosen.

**Judged.** By the 10 % that the other arrival tests have, at 60 m cells. A bed that misses becomes a strict expected failure with its number in `UNMET`, like the other known misses. Such a failure is blind to getting worse, so each bed also gets a test that passes today and fails if
the error grows by more than one point. If no bed misses, that is said, and only the second kind is added. If the independent scheme and the reference differ by more than 5 %, the reference is called unsettled.

### 4a. Added after the four beds had been run (31 December 2026)

At 60 m cells the four beds of section 4 are 2 % early to 6 % late with v0.7.0, so none misses 10 %, and **the error that ADR-0030 reports did not show**. v0.7.0 is earlier than v0.6.0 on all four, as the ADR says, by 1 to 2 points.
Its 20 beds are not stored, and it does not name their friction. A search over 48 made-up runs then found what matters: with friction 0.03 and 800 m/s² in place of 0.005 and 1,000 the flow is slow enough for pools to hold it up, and the diagonal channel is
22 to 54 % early in every one of them that has a reference (v0.7.0, against the grid at 15 m cells). That search is not stored. It chose the case below, so **what follows is made to show a fault that was seen first**. It says how large the fault is there, not how often it occurs.

**Measured.** The same four floors and the floor without waves, the same channel, water, station and reference, with friction 0.03 and 800 m/s², beside the runs of section 4. "Never" means not within 1,500 s.
**Judged** as in section 4. A bed whose reference never arrives has no error in per cent, and it is said whether the diagonal channel lets water arrive there.
