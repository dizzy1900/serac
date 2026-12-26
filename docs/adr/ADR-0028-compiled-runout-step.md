# ADR-0028 — The runout step is compiled with Numba

- Status: accepted. The owner approved the new dependency on 26 December 2026
- Date: 2026-12-26

## Context

ADR-0022 left the solver in plain NumPy, because compiling it needs a dependency and that is the owner's decision.
Each version since has cost more per step. An ensemble is hundreds of runs of several simulated hours.

## Decision

`numba` becomes a dependency, and `VoellmySolver` takes a compiled step by default (`src/serac/models/runout/solver_kernel.py`).

- **`solver.py` stays the reference.** It holds the equations and their reasons. `compiled=False` runs it.
- **The kernel does the same arithmetic in the same order**, only near water. Fast-math is off, and large sums stay in
  NumPy, which adds in pairs. The results are equal in every value, with no tolerance, so `SOLVER_VERSION`
  stays 0.6.0. Some zero velocities come out as -0.0 where the reference gives +0.0. Nothing reads the sign of a zero.
- **A change to one has to be made in the other.** `tests/unit/models/test_runout_solver_compiled.py` compares every
  field, flag and step on random valleys, and in the cases the limiters are for.
- **A test that replaces a function of `solver.py` has to run the reference.** The compiled step never calls that function.
  Two tests of the corner links would have gone on passing without testing anything. They use the `reference_step` fixture.
- **A start or an erodible depth that is not finite, or is below zero, is refused.** NumPy carried a NaN into every result, where it
  showed. The compiled step could hide it.
- The benchmark's list of frozen solver code includes the kernel.

## What it saves

Processor time on the Langtang corridor bed, one run each, on a laptop with a load of 20 to 100 (`reports/runout/compiled_v0.6.0.json`). Every value was equal in all four
comparisons.

| Cells | What was run | Reference, ms a step | Compiled, ms a step | Times faster |
|---|---|---|---|---|
| 60 m | first 300 s | 22.1 | 4.7 | 4.7 |
| 60 m | 30 s, two hours in | 33.9 | 7.9 | 4.3 |
| 30 m | first 300 s | 70.2 | 19.1 | 3.7 |
| 30 m | 30 s, two hours in | 113.6 | 33.6 | 3.4 |

A whole run of four simulated hours, not allowed to stop early, took 103 s at 60 m and 984 s at 30 m, compiled. Library runs number 640
(`reports/runout_v2/PREREGISTRATION.md`, on pull request 15). At those times they need about 18 core-hours at 60 m and 175 at 30 m. The plan stops at 40, so
**a 30 m library does not fit it.** These are one member's times on a crowded machine: time several members on a quiet one before deciding.
That run eroded its bed, at friction 0.05; other settings will differ. The steps were timed before the input checks of the review were added. The kernel has not changed since.

## Consequences

- The first run on a machine compiles the kernel, which takes about 10 s of processor time. Numba keeps the result next to the
  module, or in the user's cache directory. Where it can write to neither, as in some containers, every process compiles again.
- Equal values are promised for one machine and one set of library versions. Neither version was compared across machines.
- It makes nothing more accurate. The 41 unmet cases of ADR-0026 are unmet in the same way.
- Observers now get the depth as a read-only array. The compiled step would have missed water that one added.
- An AI agent wrote this and a second one reviewed it. The second ran 180 random cases (6,676 steps) and found no value that differs. It found that
  a read-only mask crashed the compiled step and that a NaN in the erodible depth was hidden; both are fixed and tested. Depths or momenta beyond
  about 1e155 overflow differently in the two. No person has reviewed it.

## Alternatives considered

- **Fast-math, or running cells in parallel.** Either changes the order of sums, and so the last bits. The results would need
  a new version and a new acceptance. Members of an ensemble already run side by side.
- **Using the kernel of the range study** (`scripts/runout_range_kernel.py`). It is an older scheme.
- **C, Cython or Rust.** Each needs a compiler wherever serac is installed. Numba comes as a wheel.
