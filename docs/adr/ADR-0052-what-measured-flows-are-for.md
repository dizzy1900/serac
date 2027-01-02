# ADR-0052 — What the comparison with measured flows is for, and what it may not be used for

- Status: **Proposed.** Nothing of it is decided. It changes no forecast, no contract, no bound and no default, and it answers no question of `docs/OWNER_DECISIONS.md`. Those are the owner's.
- Date: 2027-01-01. It stands beside ADR-0037 and ADR-0040, which are about the solver's known faults, and ADR-0048, which says that a forecast cannot carry the error of its own solver.
- Written by an AI agent, from a plan and runs that the same agent made. A second agent that had no part in the work tried to refute the result; it found 21 faults in the first version of the result, which are listed in section 10 of the result page and corrected there. The corrected page was not reviewed again. **No person has reviewed any of it, and no specialist has seen it.**

> `solver.py`, `solver_kernel.py`, `params.py`, every default, contract, bound and registered plan are as they were. Nothing ran on the Langtang corridor or on an event of the hindcast benchmark. **Nothing here shows that the solver is validated.**

## Context

Until 1 January 2027 solver 0.7.0 had been tested against formulas, against itself on finer cells and against another program. No test was against a flow that somebody measured. Three open sets of measurements were then compared, by a plan that was committed before any run (`reports/runout/MEASURED_FLOWS_PLAN.md`, result `reports/runout/MEASURED_FLOWS.md`): the Malpasset dam-break flood of 1959 on a real valley, a laboratory dam break, and six debris flows in the USGS flume.

## What was found

1. **Water on a real valley:** at a point in the flood plain the solver was 8 to 22 % early with the friction that other modellers use, the same at 60, 30 and 20 m cells, and 27 % early to 3 % late over a bracket of friction that nobody measured. At a point at the edge of the flood it was 20 % early to 37 % late, and the depth of water that counts as arrival decides most of that.
2. **A front on a dry bed with little friction** runs at a speed that the setting `dry_depth_m` decides, by 20 % in the laboratory case (gap 314).
3. **A debris flow where the ground flattens** comes too early and is not stopped where the real one stopped, and the model does not tell 8 m³ from 10 m³ there (gap 313). On the steep part the fitted model did no better than the fitted flow's own measured times.
4. **Arrival times fix the solver's two friction numbers only weakly.** Sixteen pairs fitted to one arrival differ at the other by no more than the error of the measurement, and their deposits differ by more than the pad is long.
5. None of the three is a rock-ice avalanche, none is longer than 13 km, and in each the friction was given or fitted (gap 312).

## Proposal

**1. The three cases are run again for every new version of the solver, before it is proposed for acceptance, and the page is written anew.** The programs are `scripts/measured_flows_run.py` and `scripts/measured_flows_tables.py`; the laboratory and flume cases need nothing outside the repository. It is a report and **not a gate**: it has no threshold, because with friction that is given or fitted no threshold would mean what it seems to.

**2. No statement from these cases goes into a forecast, a message, a model card's claims or the release ledger as evidence that the solver is right.** A forecast stays `unqualified`. The sentence that may be written is the one of gap 312.

**3. The solver's friction is never narrowed by a fit to arrival times alone.** What was found under 4 says why. This binds any later calibration against an event of the benchmark as well; it changes nothing that exists, because nothing is calibrated today.

**4. Malpasset's ground stays out of the repository until somebody finds its licence.** The ledger holds the address and the sha256.

**5. An arrival is always given with the depth that it means.** At the edge of a flood the first 0.1 m and the first 0.5 m were up to nine minutes apart in a run of 40 minutes. This proposes no new field; it says that a comparison or a page that gives an arrival time names its threshold.

## Questions that only the owner can decide

- **A. Should the three cases become a validation suite (`validate-runout`), and so a condition of `promote`?** This proposal says no. A suite needs a threshold, and a threshold here would be a design choice that looks like evidence.
- **B. Should the specialist who is to be asked about the solver also be shown the flume result?** Where a flow stops decides where a dam forms, and a single phase may not be able to get it right (gap 44).
- **C. Should the owner ask the keepers of the TELEMAC example under which licence Malpasset's mesh may be kept?** Nobody was contacted.
- **D. Is the next measured case worth an account?** Every candidate that needs none is in the plan's table. Events with a surveyed flow and open ground data were not found without one.

## Consequences

- If accepted: a new solver version costs about an hour and a quarter of one processor more before it is proposed, plus a download of 1 MB.
- If rejected: the comparison stays a single study, and nothing says when it is out of date.
- Either way nothing in a forecast changes.

## Not shown

- Anything about the Langtang corridor, about 100 km, about rock, ice, melt or entrainment.
- That any of the per cents bounds the solver's error for water. They are the ends of the frictions, thresholds and grids that were tried on one valley.
- That another solver does better on the same three cases. None was run.
