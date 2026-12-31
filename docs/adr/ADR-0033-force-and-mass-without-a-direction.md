# ADR-0033 — M2 gives a force and a mass, and no direction

- Status: **Proposed.** Nothing here is built. It takes effect only if the owner decides to run it, and config 0.6.0 is implemented and passes
  `reports/m2/PREREGISTRATION_v06.md`. A failed test turns this record into "Tested and not accepted".
- Date: 2026-12-30. Supersedes ADR-0031 in what it changes: the slope test R6, the direction, the intervals and the version number. Numbers 0030 and 0032 belong to the runout solver.

## Context

ADR-0031 proposed config 0.5.0: a shorter force window, new weights, and a test R6 that refuses a slide whose force points up its own slope. A review found that R6 is wrong about a slide that drops first and
then runs level. Config 0.5.0 was withdrawn before it was built and before any held-out record was fetched.

Nine tests were then compared on synthetic slides made to break them (`reports/m2/v0.6.0/README.md`). The rule for choosing one was committed before any was run. **None met it.**

- Tests that follow from the physics (the mass falls while it goes out, and ends lower) are right about every true slide. They miss 11 to 23 of 36 reversed solutions, because they need motion slower than the 150 s the band reaches.
- The old test catches all 36, and refuses 38 to 39 % of the right slides that drop first. It assumes one constant slope.

Published sources say that Lamplugh, which the old test would refuse, did slide north, as M2 reads it (doi:10.1029/2022JF006903).

## Proposed decision

Config 0.6.0 is 0.4.0 with one more block of settings.

| | 0.5.0 (ADR-0031, withdrawn) | 0.6.0 |
|---|---|---|
| Force window, weights, R3 floor of 0.30, R7 | as ADR-0031 | the same |
| R6, slope | refuses the whole result | dropped |
| Direction | given | **never given**: `force_azimuth_deg` is `null`, no runout bearing, no terrain profile |
| Line of the slide, without its sense | | in the report only |
| Peak force interval | bootstrap | at least 1/1.5 to 2.5 times the median: a lower bound |
| Mass interval | bootstrap and estimators | at least a factor 4 either way |

- No contract changes. The contract requires the north and east forces, so they stay, with a fixed warning in `notes`.
- What M2 may still report if a rule breaks is fixed in section 7 of the plan. No line of it gives a direction.
- Earlier versions do not change. `LfhConfig()` stays 0.1.0. The locks on Langtang 2026 and Blatten 2025 cover 0.6.0.

## Consequences

- **0.6.0 is expected not to be accepted.** Lamplugh's two mass estimators differ by a factor of 8 to 10, and the limit is 3. The limit was not moved. The likeliest outcome is a force without a mass, which needs a contract change that only the owner can approve.
- Lamplugh is no longer refused for its slope, so the rule that all three published slides compute is back as 0.4.0 had it.
- **Reversed solutions are no longer refused**, about 1.5 % on synthetics. Their force and mass read low, and the wider intervals have to hold them.
- M4 and M5 get no way of the slide from M2. Terrain or a person has to give it.
- A later version may try for a direction only with a new kind of data.

## Alternatives looked at

- **Keep R6, and refuse the direction alone when it fails.** On synthetics no reversed case got through. It stays silent on most slides like Lamplugh, and it misses 9 of 55 reversals under 0.4.0's settings. It is offered to the owner, and the plan's rule G5 measures it on new records.
- **`velocity`, or `force` or `velocity`**: let Lamplugh through, and miss 11 of 36 reversals.
- **Leave out Lamplugh**, as 0.5.0's plan did: loosens a rule for an event known to fail it.
- **Withhold the north and east forces**: the contract does not allow it.
- **Stop M2 here**: needs no new data. It is the owner's other choice, if a force alone is of no use.
