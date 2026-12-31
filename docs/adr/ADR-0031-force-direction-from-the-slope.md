# ADR-0031 — M2's direction needs a shorter window and a test against the slope

- Status: **Superseded by ADR-0033** on 2026-12-30, before anything here was built. Config 0.5.0 and its plan, `reports/m2/PREREGISTRATION_v05.md`, are withdrawn; no held-out record
  was fetched. ADR-0033 drops the test R6 and the direction, and keeps the force window, the weights, the R3 floor and R7. The text below is as it was.
- Date: 2026-12-30. Number 0030 belongs to the runout solver.

## Context

Config 0.4.0 (ADR-0027) returns forces of the right size, but in 57 of 744 computed synthetic cases its runout points
backwards, and no test notices. Taan Fiord came out 120 degrees off on both station sets.

The exploration (`reports/m2/v0.5.0/README.md`, not blind) found the main cause. 0.4.0 lets the force act for 300 s, while its band ends at a
period of 150 s. A slow cycle as long as the window costs almost no fit. The momentum, which decides which way the slide went,
adds that cycle up and can change sign.

## Proposed decision

A separate configuration, 0.5.0: 0.4.0 with one more block of settings.

| | 0.4.0 | 0.5.0 |
|---|---|---|
| Force window | 300 s from 60 s before origin | 210 s from 30 s before origin |
| Channel weights | one number per channel | inverse of the channel's noise covariance, with the same allowance for Earth-model error |
| Leave-one-out floor (R3) | 0.20 | 0.30, still measured with 0.4.0's weights |
| R6, new | | refuse when the force does not point down the slope it says the slide took |
| R7, new | | refuse when the 300 s window gives a peak more than 1.25 times as large: the slide may outlast the window |

- **R6 is a prior.** Slides go down. It is the one test tried that separates the two directions, because the records hardly do.
- **A failed test refuses the whole result**, not the bearing alone. A reversed solution has the wrong mass as well, and the published contract asks a
  computed force history for a mass. No contract changes.
- **Earlier versions do not change.** The new block exists only in 0.5.0 and is left out of the serialised form otherwise, as `noise` and `repair` are.
  `LfhConfig()` stays 0.1.0.
- The locks on Langtang 2026 and Blatten 2025 cover 0.5.0.

## Consequences

- **M2 would refuse more.** Lamplugh, one of its three published slides, is expected to refuse R6. **That is probably a false alarm**: the slide
  came off a north-facing ridge (doi:10.5194/egusphere-egu2020-391) and the bearing that R6 refuses is 351 to 354 degrees. A slide that drops first and then
  runs level reads a slope correlation of about 0 without any noise, although it never goes uphill (review, `reports/m2/v0.5.0/README.md`, section 8).
- Slides that last longer than about 180 s cannot be measured. They should refuse.
- Every inversion is solved twice, for R7.
- The new weights make R5 weak against earthquakes. The higher R3 floor has to make up for it.
- Taan Fiord's bearing would agree with the published one. That was known before the method was fixed, so it is no evidence.
- The synthetic slides of 0.4.0 go uphill (known gap 115). `shaped_force` stays as it is, because 0.4.0's records depend on it. 0.5.0 needs its own.

## Alternatives looked at

- **Keep 300 s and add R6 alone.** It catches the reversals on synthetics, but Taan Fiord would refuse, and so would 6 % of slides that a shorter window reads correctly.
- **240 s**: 20 reversals of 1,581 with the new weights, against 0 of 1,583 with 210 s. On cases drawn afterwards by a reviewer it is 12 of 1,125 against 13 of 1,126.
- **The 210 s window with 0.4.0's weights**: 13 of 1,125 on those drawn cases, the same as with the new weights.
- **180 s or less**: cuts off slides of 150 s and reverses them.
- **First differences instead of second**: more reversals, 209 of 1,443.
- **Choose the window by evidence**: picks 300 s for Taan Fiord's LH set.
- **Drop the zero net impulse**: doubles Taan Fiord's force and makes its momentum grow until the window ends.
- **Point the runout at the lower end of the force axis**: never reversed on synthetics, but gives the opposite of the momentum at Lamplugh. A test that refuses was
  preferred to a rule that always answers.
- **Refuse on the fit difference, the posterior draws or the leave-one-out turn**: each misses reversals or refuses 10 % and more of the good cases.
