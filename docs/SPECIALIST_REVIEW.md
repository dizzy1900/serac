# Review of a runout model: brief for the specialist

> **Two things before you read on.**
>
> 1. **If you will draw the source outlines for this project, stop here.** This page says how the model errs, and whoever draws the outlines must not know that.
>    The reverse holds too: once you have read it, you cannot be the person who draws them.
> 2. **Please do not look up how fast or how far the Langtang flow of 26 August 2026 went, or how far our model ran there,** until you have sent your answers to part 1.
>    If you already know some of it, tell us what. That does not rule you out, but we have to record it.

Reading this page takes about ten minutes. You need no knowledge of the project. *(Owner: start with [the invitation and the steps](SPECIALIST_INVITATION.md).)*

## What serac is, and what it is not

serac is an open-source model of rock and ice avalanches that turn into debris flows and floods. The case behind it is Langtang Lirung, Nepal, 26 August 2026.
Its runout part, the only part you are asked about, is a **single-phase, depth-averaged Voellmy model with bed erosion**, on a square grid of map coordinates. It uses finite volumes with an
HLL flux and hydrostatic reconstruction, and it was written for this project. The plan is:

- an **ensemble** of 884 runs along a river corridor in Nepal, with varied friction and volume, from which arrival times are read as ranges. The corridor is about 100 km long, which is the size of the map and not a result. **None of these runs has been made**;
- a **benchmark** on six past sites, with the rules fixed first. **The model has not been run on it.**

**It is not** validated, not in use, not r.avaflow, and not able to separate rock, ice and water: ice only changes the density. It does not predict when a slope fails.

**AI agents wrote all of it: the code, the tests, the rules and every review.** They may share the same blind spots. No person who knows the field has looked at it, so please doubt the framing of our questions too.

## What we ask

**Part 1 comes first and is blind.** Please send your answers to part 1 before you open part 2. In order of importance:

| | Question | Unlocks | Our guess of the time |
|---|---|---|---|
| 1 | Is the solver's scheme sound enough, with its known faults? | everything else | 5 hours |
| 2 | Are the benchmark's rules fair, and when does the solver meet them? | the only test of whether a forecast is any good | 4 hours |
| 3 | What evidence is enough for a fault whose effect cannot be measured? | the ensemble | 2 hours |
| 4 | Which river bed may carry the runs? | the ensemble | 2 hours |
| 5 | Cells of 60 m or 30 m? | the ensemble | 1 hour |
| 6 | Should false pits in the ground be filled? | the benchmark | 1 hour |

With an hour for the test case that is about two days, and part 2 adds about three hours. **These times are guesses.** If you have only one day, do questions 1 and 2.
A page of answers is enough. "I cannot tell from this, you would need X" is a good answer.

You get a folder. File names below are paths in it. The documents point to other files of the project: please leave those closed. They also contain recommendations by the agents. You need not follow them.

## What we already know to be wrong

All of this was measured on made-up ground, with solver version 0.7.0, which is proposed and not yet accepted. It misses 38 of its own test cases; version 0.6.0 missed 41. Two of the 38, pools in a diagonal channel, were added later and are not in the folder; 0.6.0 would miss them too.

| Fault | Size | Mended? |
|---|---|---|
| Flow over level floors broken by drops arrives early | 7 to 46 % at 60 m cells, 4 to 22 % at 30 m, over four places of the grid. Some files in the folder give other figures, up to 51 and 30 %: their reference was late | no |
| Pools in a diagonal channel two cells wide are crossed too early | on average 18 % at 60 m, 36 % at worst. **Worse than in 0.6.0** (14 and 25 %) | no |
| V-shaped valleys that cross the grid hold flow back in pits that are not real | up to 89 % late at 60 m, or it never arrives | a proposal: question 6 |
| Energy appears where fast water falls over a 150 m cliff in a narrow stepped channel | 3.2 % at 15 m cells, 4.6 % at finer ones; our limit is 2 % | mostly: it was up to 203 % at 15 m |
| Channels that cross the grid between high banks run slowly | 0.93 of the right speed; it was 0.63 | yes, for high banks only. With low banks 0.63 to 0.80 |
| A 5 m slab that friction should hold slumps at its steep edge | 3 cells of 30 m, then it rests | no |
| Discharge over a sill is too low, and finer cells do not help | 0.83 of the critical-flow value | no |

Beyond the solver: elevation data draw false walls across narrow gorges; the gorge floor is often narrower than a cell; friction is one constant pair along the whole path; no independent
two-dimensional code has been compared, apart from D-Claw in straight channels.

# Part 1: blind

## 1. Is the solver's scheme sound enough?

**Open:** `solver/ADR-0030.md` (the latest change, its faults and losses), `solver/ADR-0026.md` (pressure at faces, and the early arrivals over drops), and the text at the top of `src/serac/models/runout/solver.py` (equations and scheme).

**Please say:**

- For the purpose above: usable, usable within limits that you name, or not usable. Would you accept 0.7.0 in place of 0.6.0, given the worse pools?
- Which of the faults matters most on a steep, narrow, real valley? Do early and late errors cancel there, or add up?
- Is there a fault or a missing test that we do not list? Is something wrong in the equations themselves?
- Is it better to go on mending this scheme, or to replace it with a published one? Which?

## 2. Are the benchmark's rules fair?

Six sites: Chamoli, Blatten, Piz Cengalo-Bondo, Kolka, Aru and Flat Creek. Each is forecast from friction learned at the other five, and compared with simple laws. The solver has to meet conditions G1 to G14 first.

**Open:** `benchmark/RULES.md` (sections 3, 5 to 7 and 9 to 12 matter most), `benchmark/AMENDMENTS.md` (A2 and A10 to A18), `benchmark/CONDITIONS.json` (each condition as measured).

**Please say:**

- Do the sites, the scored quantities and the simple laws test what a runout forecast is for? What would you drop or add?
- Are the limits in section 10 reasonable, given how poorly the observations are known?
- We count a condition as failed if any test behind it is a known miss, even when its registered number is good. For each line, should the number decide, or the misses too?

| Condition | Measured, and limit | What stands against it |
|---|---|---|
| G3, a slab at rest stays put | its centre moves 0.10 cells; limit 1 | its steep front spreads by up to 11 cells |
| G5, speed in a channel that crosses the grid | 0.93; limit 0.90 | four known misses, two of them the pools added later; smooth valleys are not covered |
| G8, no false energy at a cliff | 3.2 % at 15 m cells, 4.6 % at finer ones; limit 2 % | fails either way. The largest such drop at the sites is 39 m, not 150 m |
| G9, run-up on a slope | 0.95 to 1.00 of the value at half the cell; limit 0.90 | one known miss |

A condition that is loosened now is loosened after its result was seen. If you would do it, please give the reason in a form we can publish.

## 3. What evidence is enough for a fault without a measured effect?

Before the ensemble starts, our own rule wants the effect on arrival time of each of the 38 missed cases. 24 have one at 60 m cells and 22 at 30 m. At 60 m, ten more have an arrival error that cannot be pinned on the
fault, in three the fault does not touch an arrival, so no number can exist, and in one the flow of the reference stays too thin to count as arrived. More runs of the same kind will not help.

**Open:** `faults/ARRIVAL_EFFECTS.md`, sections 3, 4 and 6.

**Please say:**

- May the whole arrival error stand in for the ten? If not, what may?
- For each of the three (two slab edges and one stopped flow): is a written argument enough? Would you write or sign it, and what would it say?
- At 30 m cells, does the slumping slab count as creep, which our rule forbids, or only a layer that friction holds everywhere?
- Is there a better way to bound the sum of all these faults, such as one hard test or another code?

## 4. Which river bed may carry the runs?

The elevation model has false walls across the gorge. Six repaired beds were built. We allow at most 0.5 million m³ of false fill at the edge of the map and 10 m of fill in the river, on both grids. We chose both limits without data.
Two beds meet them. `lower-of-two` fails nine of its own design rules at 60 m cells and a tenth at 30 m. It cuts the river ground by up to 204 m at 60 m and 222 m at 30 m, and it believes one elevation source (AW3D30) where two others disagree with it.
`patch-breach` cuts longer channels, but only through ground that the elevation model GLO-30 had itself patched from other sources. It fails nine of its rules at 60 m too, cuts up to 87 m, and passes at 30 m only by cutting patches that a second source also shows. The owner has accepted neither.

**Open:** `bed/RESULTS.md` (sections 1, 4, 12 and 13), `bed/DESIGN.md` (section B2: is each barrier real? section D5: where to look), `bed/l11_profiles.csv` (the ground along the river at the four places in doubt, km 11 to 16, 17 to 19, 21 to 24 and 50 to 52).

**Please say:**

- May `lower-of-two` or `patch-breach` be used? If neither, what would you do instead?
- At each of the four places: false wall, real barrier, or not decidable without a survey?
- Are the two limits sensible? If not, what should be limited?
- Which data would settle it at the lowest cost?

## 5. Cells of 60 m or 30 m?

On beds of this kind a channel at 60 m cells has about 1.5 times the cross-section it has at 30 m, for flow 10 m deep. Between km 10 and 40 the valley floor is typically 0.7 cells wide at 60 m and 1.4 at 30 m.
Our rough estimate is 60 to 75 core-hours at 60 m and 430 to 530 at 30 m. The plan stops at 40, so either would need a new limit.

**Open:** `faults/ARRIVAL_EFFECTS.md` (the first table of section 6), `bed/RESULTS.md` (rules R6 and R11 in section 1, and its notes), `pits/RESULTS.md` ("Does it matter at Langtang").

**Please say:** 60 m with its errors stated, 30 m, finer, or neither because the gorge needs another kind of grid. Which error would you print beside a forecast? Is it wrong to run low friction on one grid and high friction on another?

## 6. Should false pits be filled?

A V-shaped valley that crosses the grid, drawn in cells, gets a row of pits that are not there. Filling them turns 89 % late into 38 % late. It also fills small real hollows, and it uncovers early arrivals over drops: where
friction nearly holds the flow, up to 33 % early at 30 m cells and 59 % at 60 m. The ensemble's beds are already drained. This is about the ground of the benchmark. The agents first wanted to fill the pits, then made the tests stricter, and now
propose to fill nothing and state the error.

**Open:** `pits/ADR-0032.md` (the first proposal; from "Revision" on, the stricter tests that replace it), `pits/RESULTS.md` ("Where the pits are" and "What could mend it").

**Please say:** fill, cut, or leave and state the limit? At 30 and 20 m cells only? Is the depth limit for what may be filled right, a quarter of a cell times the steepness of the sides? Is 18 % the right bound for an early arrival? Is the test for real hollows (T8) good enough?

## Run one small case

This is question 6 in small: a straight V-shaped valley with 24 m of water, along the grid and at 20 degrees to it. You need [uv](https://docs.astral.sh/uv/) and nothing else of the project. In the folder:

```bash
uv run --no-project --python 3.12 --with numpy --with numba --with pydantic python case.py
```

It took 35 to 40 s on a busy laptop, after a download of a few packages. It printed:

```text
solver 0.7.0
along the grid, 10 m cells: 232 s (reference)
 0 degrees, 60 m cells: 262 s, +13%
20 degrees, 60 m cells: 439 s, +89%
20 degrees, 60 m cells, pits filled: 321 s, +38%
20 degrees, 30 m cells: 296 s, +27%
```

The reference is the same solver on finer cells, so this shows what the grid does and not whether an arrival is right. Change the valley, the friction (`mu`, `xi_m_s2`) or the bed as you like. This is `case.py`:

```python
import sys
import numpy as np

sys.path.insert(0, "src")
from serac.models.runout.params import SOLVER_VERSION, SolverSettings, VoellmyParameters
from serac.models.runout.solver import VoellmySolver

LENGTH, HALF, SLOPE, SIDE, DEPTH = 6000.0, 420.0, 0.05, 0.3, 24.0  # m, m, -, -, m


def fill(bed, inside):
    """Raise every closed hollow to its lip, through faces and corners."""
    level = np.where(inside, np.inf, bed.max() + 1e3)
    low = inside & (bed <= bed[inside].min() + SLOPE * 200.0)
    level[low] = bed[low]
    while True:
        p = np.pad(level, 1, constant_values=np.inf)
        around = [np.roll(p, (i, j), (0, 1))[1:-1, 1:-1] for i in (-1, 0, 1) for j in (-1, 0, 1)]
        new = np.where(inside, np.maximum(bed, np.minimum.reduce(around)), level)
        if np.array_equal(new, level):
            return level
        level = new


def arrival(angle, dx, filled=False):
    c, s = np.cos(np.radians(angle)), np.sin(np.radians(angle))
    nx, ny = int((LENGTH * c + 2 * HALF * s) / dx) + 2, int((LENGTH * s + 2 * HALF * c) / dx) + 2
    x, y = np.meshgrid((np.arange(nx) + 0.5) * dx - HALF * s, (np.arange(ny) + 0.5) * dx - HALF * c)
    along, away = x * c + y * s, np.abs(y * c - x * s)
    inside = away < HALF + 2 * dx
    bed = (LENGTH - along) * SLOPE + SIDE * away
    water = np.where((along > 200) & (along < 1200), np.maximum(DEPTH - SIDE * away, 0.0), 0.0)
    if filled:
        bed = fill(bed, inside)
    run = VoellmySolver(
        bed=bed,
        domain_mask=inside,
        outflow_mask=np.zeros_like(inside),
        erodible_depth=0.0 * bed,
        parameters=VoellmyParameters(
            release_volume_m3=1e6,
            ice_fraction=0.4,
            release_elevation_band_m=(1.0, 2.0),
            entrainment_coefficient=0.0,
            mu=0.03,
            xi_m_s2=800.0,
            critical_shear_pa=0.0,
        ),
        settings=SolverSettings(resolution_m=dx, max_time_s=900.0, stop_kinetic_fraction=0.0),
    ).run(water)
    at = (np.abs(along - 4500.0) < dx) & (away < max(60.0, 0.8 * dx))
    return np.nanmin(run.arrival_time_s[at])


print("solver", SOLVER_VERSION)
true = arrival(0.0, 10.0)
print(f"along the grid, 10 m cells: {true:.0f} s (reference)")
for angle, dx, filled in ((0, 60, False), (20, 60, False), (20, 60, True), (20, 30, False)):
    t = arrival(float(angle), float(dx), filled)
    print(
        f"{angle:2d} degrees, {dx} m cells{', pits filled' if filled else ''}: {t:.0f} s, {t / true - 1:+.0%}"
    )
```

## Keep these closed until your part 1 answers are sent

**The rule is simple: open only what is in the folder.** These hold arrival times or reach at Langtang, observed or modelled, or say how the model did there. The list may not be complete:

- the project's front page (`README.md`), `CLAUDE.md`, `RELEASE_STATUS.md`, the pull requests and the commit history;
- in `docs/`: `docs/HANDOVER.md`, `docs/EVENT_LIBRARY.md`, `docs/ARCHITECTURE.md`;
- in `reports/`: `reports/MODEL_CARD_runout.md`, `reports/MODEL_CARD_cascade.md`, `reports/PROMPT2_SUMMARY.md`, and all of `reports/runout_range/`, `reports/runout_v2/`, `reports/e2e/` and
  `reports/runout/`, apart from the page on arrival effects in your folder;
- in `data/`: `data/events/` and `data/fixtures/hydro/`;
- in the code: `src/serac/models/runout/langtang.py`, `src/serac/models/runout/observed.py`, `src/serac/cascade/`, and the tests of both;
- papers, news and videos about the event.

Some passages were cut from the copies in your folder for the same reason: section 15, the first point of section 2 and one sentence of section 11 in `benchmark/RULES.md`; entries A39, A40 and D19 in `benchmark/AMENDMENTS.md`; section 8 of `bed/RESULTS.md`;
and the part on rule R8 in `pits/ADR-0032.md`. You get them with part 2.

# Part 2: after your answers to part 1 are sent

Now everything may be opened. Your answers to part 1 stay as they are. If you would change one, say so and why, and we keep both.

| | Question | Open | Useful answer | Time |
|---|---|---|---|---|
| 7 | Is our account of the earlier runs at Langtang right? They came from an older solver, now withdrawn | `reports/runout_range/REPORT.md`, `reports/MODEL_CARD_runout.md` | which causes you believe, and one test that would tell them apart | 1 hour |
| 8 | Is the plan of the ensemble sound: friction range, release volumes, six simulated hours, what a forecast may say? | `reports/runout_v2/PREREGISTRATION.md`, `docs/adr/ADR-0019-runout-forecast-from-ensemble-order-statistics.md` | what must change before the first run, and what may wait | 1.5 hours |
| 9 | Is the check against Langtang (rule R8) worth making, although its outcome is known? | section 15 of `reports/runout_benchmark/PREREGISTRATION.md`, entries A39 and A40 of `reports/runout_benchmark/AMENDMENTS.md` | keep, change or drop | 0.5 hours |

## What happens with your answers

They go to the project's owner, who decides. With your consent they are published in the project with your name, or without it if you prefer. An answer that a part is not good enough is as useful to us as a yes.
Please also write down what you had already seen about Langtang, and any interest you have in a model or site named here.
