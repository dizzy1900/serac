# M2 force-history inversion: pre-registration of config 0.4.0

**This file is committed before any run of 0.4.0 on a held-out noise window or on a recorded
event, and before the commit that adds 0.4.0 to `src/serac/models/lfh/`.** It fixes the method, every
constant, the held-out data and the rules. It is not edited afterwards. A rule that turns out badly
written stays, is reported broken, and that is said. A dated entry in section 9, committed before
the run it affects, may only make serac refuse more.

Written 2026-12-26 on branch `feat/m2-lfh-v04`. **Whatever the result, 0.4.0 is not sealed in this
round.** The sealed configuration stays 0.2.1.

## 1. What had been seen when this was written

- Everything in `reports/m2/v0.3.0/README.md`. In particular the results of 0.1.0 to 0.3.0 on
  Bingham Canyon, Taan Fiord, Lamplugh and Chamoli, and the peak forces 0.3.0 gives those events
  with padded kernels and its own smoothing (5.0e11, 7.1e11 and 6.1e11 N). **No development event is
  a blind test of anything here.**
- The exploration of section 2, on synthetic forces only. A working draft of 0.4.0 existed,
  uncommitted, and ran on the exploration windows only. It has not been run on a held-out window or
  a recorded event, and the bearing definition of section 3.5 has not been computed for one.
- All noise below except the new network of section 4.3 was used by 0.3.0's own nulls. "Held out"
  means held out from this exploration, not never seen by M2.

## 2. Exploration

SYNTHETIC forces in recorded noise. Data were made from unfiltered Green's functions, delayed and
summed as the ground does it, and band-passed afterwards, never from the kernels under test. Medians
are in `v0.4.0/exploration.json`; `scripts/explore_lfh_v04.py` regenerates them and is committed with
the implementation, because it calls it.

**Noise used**: the first 33 h of the week-long LH records before Bingham Canyon, Taan Fiord and
Lamplugh (12 trial origins, 3 h apart, from 7 d 6 h before the event), and eight trial origins 10 min
apart from 8 h before Chamoli.

**Forces**: 30, 60, 90, 120 and 150 s; three shapes, all summing to zero. `sine` is one push and an
equal brake, `asym` a strong push over a third of the time and a weak brake over the rest, `double`
two pushes, each with its brake.

What it showed:

1. **The kernel fault is a near-field fault.** Through 0.3.0's kernels the true force misses 0.3 to
   1.1 % of noise-free data power at 30 s, 4 to 22 % at 90 s and 15 to 121 % at 150 s on the three
   near-field sets (more than 100 % means the prediction is worse than none). At Chamoli's distances
   of 5 to 11 degrees it is under 0.2 % throughout. Padding on both sides, and one one-way filter on
   records and kernels, both bring it to zero. Padding was chosen because it leaves the records as
   0.3.0 has them.
2. **0.3.0's smoothing overshoots with whole kernels**: medians of 1.3 to 1.9 times the truth at
   2e11 N. Requiring the force to sum to zero removes that. It is physics, not tuning: the slide is
   at rest before and after.
3. **Smoothing.** With zero net impulse, second differences gave medians of 0.90 to 1.05 from 60 to
   150 s near field with the marginal likelihood (noise level unknown), and 0.91 to 1.06 with the
   L-curve corner. The two did equally well. The likelihood was taken because it smooths more when
   there is more noise by construction, which a corner does not. Penalising the force itself or its
   first difference gave a steadier line of action but read 150 s forces at 0.5 to 0.8 (first
   difference 0.64 to 0.89). The discrepancy principle overshot 2 to 7 times, because the misfit never
   comes down to the pre-event noise.
4. **Pushes shorter than about 20 s are not recovered.** The band starts at 20 s. `asym` and
   `double` at 30 s come back at 0.66 to 0.77 near field and 0.55 to 0.65 at Chamoli's stations, where
   at 60 s they still read 0.70. A peak force for such a source is a lower bound, and nothing in the
   solution shows that it is one.
5. **The net displacement, 0.3.0's runout bearing, is badly determined**: median errors of 13 to 96
   degrees near field. The axis of the horizontal force, pointed along the momentum at its largest,
   does better but not well. The line itself is out by 3 to 16 degrees in the median. Its direction
   along the line is wrong in 1 % of cases at Bingham Canyon, 24 % at Taan Fiord and 33 % at Lamplugh.
6. **The impulse mass estimator read half the truth**, although the impulse itself was right to about
   10 %. Its acceleration time starts where the force first passes 5 % of its peak, and noise
   passes that early. Counting twice the time from half the peak momentum to the peak brought the
   ratio to 0.9 to 1.1 near field.
7. **Whole kernels let more noise through.** Through the whole decision, 109 of 144 forces of 2e11 N
   lasting 60 to 150 s computed at Bingham Canyon, but 2 of 144 at Taan Fiord and 3 of 144 at
   Lamplugh. The rest refuse, mostly on R5, which asks for five times the noise-window peak. The
   medians over every inversion are near the truth, so it is the scatter that is too large. All three
   that computed at Lamplugh had the bearing about 180 degrees out. **I expect F3, F5 and F6 to be
   broken at Taan Fiord and Lamplugh, and Taan Fiord itself may refuse, which would break F9 to F12.**
   So this plan is expected to fail. No rule was made easier for that reason, and lowering R5 was not
   considered.
8. Weighting each channel by the spectrum of its noise raised peak over noise by about a quarter.
   It is a second change on top of the repair and is left for a later version.

## 3. Method, config 0.4.0

Everything not listed is exactly 0.3.0: PREM, 20-150 s two-way, the noise gate, the weights with
eps 0.3, the refusal tests R1 to R5 and their limits, the grid, the bootstrap. 0.1.0, 0.2.1 and 0.3.0
keep their behaviour and hashes, damaged kernels included.

1. **Kernels**: 600 s of zeros on both sides of each Green's function before the two-way filter, and
   both sides kept.
2. **Constraint**: each force component sums to zero over the source window, on top of zero end
   points.
3. **Smoothing**: second differences. Lambda maximises the marginal likelihood of the weighted
   records with the noise level unknown, counting `2 x (1/20 - 1/150)` independent samples a second,
   which is what a band that wide can carry. The grid of 0.3.0's lambda range is kept.
4. **Rotation** follows the direction in which the wave arrives, not the azimuth at the source
   (known gap 91).
5. **Runout bearing, one definition everywhere**: the principal axis of the horizontal force,
   pointed the way the mass moves when its horizontal momentum is largest. The published force
   azimuth is that turned by 180 degrees, so `validate-lfh`, which turns it back, uses the same
   quantity. The terrain profile follows it, and is not drawn when leaving out one station turns it
   by more than 30 degrees.
6. **Mass**: the impulse estimator's acceleration time is twice the time the momentum takes from
   half its peak to its peak. Under the estimator's own constant acceleration that is the whole time.
7. **IN.SHL is left out** (known gap 93). IN.SHL is in none of the station sets below, so this is
   checked by a unit test and not by any result here.
8. **Reported beside every fit**: the variance reduction over every channel before the gate.
9. **The locks of 0.3.0 cover 0.4.0**: no code path reads Langtang 2026 or Blatten 2025 under it.

| Constant | Value | Reason | Chosen after seeing synthetics? |
|---|---|---|---|
| Padding | 600 s | four times the longest period | no |
| Zero net impulse | on | at rest before and after | tried because of the overshoot |
| Order of differences | 2 | 0.3.0's; others did no better | yes |
| Rule for lambda | marginal likelihood, noise level unknown | point 3 above | yes |
| Independent samples | 0.087 a second | bandwidth of the filter | no |
| Bearing definition | force axis towards peak momentum | point 5 above | yes |
| Largest turn for a terrain profile | 30 degrees | a round number; further off, the profile leaves the slide's own slope | no |
| Acceleration time | twice the half rise | point 6 above | yes |
| Station left out | IN.SHL | gap 93 | no |

## 4. Data

**Not read, inverted, scored or downloaded**: Langtang 2026, Blatten 2025 and the ten validation
events of `PREREGISTRATION_v03.md` section 7.2. The short records of those ten that the 0.3.0 design
downloaded to scratch space were neither looked for nor deleted here; that is the owner's decision.

1. **Held-out noise before Bingham Canyon, Taan Fiord and Lamplugh**: the week-long LH records from
   36 h in (the first record starts after the last exploration record ends), and all of the 8 h before
   each multiband set, which the exploration did not open.
2. **Held-out noise before Chamoli**: trial origins 20 to 39 of 0.3.0's 40, the first of which has a
   record that starts after the last exploration record ends.
3. **One new network**: a week of public LH data (2012-02-01 to 2012-02-08) on twelve stations 6.3 to
   11.4 degrees around 39 N, 104 W in Colorado: US.AGMN, TA.J32A, TA.K39A, US.JFWS, TA.O35A,
   TA.U35A, TA.Y40A, IU.HKT, II.PFO, US.TPNV, US.HWUT, US.EGMT. About 20 MB, one ledger row per
   file, fetched **after** this commit. The place was picked because every Green's function it needs
   is cached; no landslide is claimed there. F4 and F7 need it.
4. **Earthquakes**: 0.3.0's 134 windows on Lamplugh's stations and 57 on Bingham Canyon's.
5. **Synthetics**: ten held-out windows per geometry, the three shapes, the five lengths, forces of
   5e10 and 2e11 N near field and 5e11, 1e12 and 3e12 N far. The force points to 15, 135 and 255
   degrees by turns. That is 30 realisations per geometry, force and length. The truth uses PREM near
   field, ak135f at Chamoli, and at the new network PREM delayed by 0.5 s a degree at every other
   station and advanced by as much at the rest. That delay is a choice, not a measurement.
   Known gap 90 reports errors of tens of seconds on Langtang's paths. **So F4 says nothing about
   Langtang's paths, even if it holds.**

## 5. Rules

0.3.0's bounds are kept wherever it had one. None was loosened. A rule that finds nothing to measure
is broken. The limits are constants in `src/serac/models/lfh/acceptance_v04.py`.

| Rule | Requirement |
|---|---|
| F1 whole kernels | At the nominal source of all five geometries, for every shape and length, the true force misses less than 1 % of noise-free data power. It tests the fault, not the Earth model |
| F2 near-field force | At 2e11 N on each near-field set, over every inverted realisation: median recovered over true peak 0.85-1.15 at each of 60, 90, 120 and 150 s, and at most 1.15 at 30 s. At least 15 of 30 inverted each time |
| F3 near-field reach | At 2e11 N and 60-150 s at least 10 of 120 realisations compute on each near-field set. Of those that compute at 5e10 or 2e11 N, none is outside a factor 1.5 from 60 s up, and none is above 1.5 at 30 s |
| F4 far-range force | At 3e12 N at least 10 of 30 realisations compute at each of 90, 120 and 150 s, **at both far geometries**. Of those that compute at any of the three forces, none is outside a factor 1.5 from 90 s up, and none is above 1.5 at 30 and 60 s |
| F5 runout bearing | At each of the five geometries, over realisations of 60-150 s that compute, at least 10: median error at most 20 degrees, and 90 % within 45 |
| F6 mass on synthetics | At each of the five geometries, over realisations of 90-150 s that compute, at least 10: median impulse mass over the mass from the true force 0.67-1.5 |
| F7 noise null | Of at least 200 usable windows that share no sample with each other (8,100 s apart; three weeks and the new network) none computes. Of the windows every 900 s through the same records at most 0.2 % compute. None of the 40, 40, 40 and 20 windows before the multiband sets computes |
| F8 earthquake null | None of the 134 and 57 earthquake windows computes, and the Chamoli event window refuses |
| F9 reproductions | Bingham Canyon, Taan Fiord and Lamplugh compute on the multiband sets |
| F10 Taan Fiord | Median peak force within a factor 1.5 of 2e11 N, and median runout bearing within 20 degrees of 96 |
| F11 mass on events | Each of the three: median mass within a factor 2 of the centre of the published interval (7.0e10, 1.25e11 and 1.375e11 kg), and the medians of the two estimators within a factor 3 of each other |
| F12 station sets | Median peak force, LH-only over multiband, 0.67-1.5 for all three |
| F13 stations and fit | All seven event reports exist, none uses IN.SHL, and every one that reached an inversion gives the fit over every channel before the gate |

**Choices made after seeing exploration results, all of which make a pass easier to reach:**

- F2 pools the three shapes. Single shapes at Taan Fiord read about 0.80 to 1.10 in the draft.
- F2 to F4 ask for no more than "not too high" at 30 s, and F4 also at 60 s, because of point 4. A pass
  is therefore a claim about pushes of about 30 s and longer only.
- F6 starts at 90 s, and tests the impulse estimator alone. It shares its slope and friction
  assumptions with the truth, so it cannot show that they are right.

F1 is nearly certain to hold and 0.3.0 already refused every window of F8. Neither is
evidence of skill.

## 6. Verdict

- **Accepted** only if F1 to F13 all hold. One broken rule and 0.4.0 is not accepted, no force, mass
  or bearing from it feeds M4 or M5, and the validation events stay unscored.
- Even if accepted, no seal is made in this round. That is for the project owner to decide.
- Near-field and far-range rules are reported separately, but there is no partial acceptance.

## 7. Order of work

1. This file and `v0.4.0/exploration.json`.
2. The implementation, tests and scripts, in one or more commits.
3. The new noise record, with ledger rows.
4. F1 to F8 on held-out windows, once.
5. The four development events, once each per station set, **whatever step 4 showed**: they are not
   blind, so nothing is spent. 200 bootstrap draws, as in 0.3.0.
6. `scripts/run_lfh_acceptance_v04.py score`, then `v0.4.0/README.md` with every rule.

A crash may be fixed and the run repeated, and the README says so. A result may not be repeated
because of what it was.

## 8. Known risks

1. The four events and three of the five networks shaped every earlier version.
2. F2 and F3 use one source depth and the true location is the grid's centre.
3. Ten windows per geometry come from 7 hours (3.5 at Chamoli) and overlap, except on the new network.
4. A slide that stops in a lake or fjord, or sheds mass, may not have zero net impulse in 300 s.
5. The marginal likelihood assumes Gaussian errors. Earth-model error is not Gaussian.
6. Whole kernels make the inversion more sensitive to noise, so more events will refuse.

## 9. Amendments

None.
