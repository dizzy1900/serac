# LFH config 0.4.0: the kernels are repaired, the configuration is not accepted

2026-12-26. The rules are in `../PREREGISTRATION_v04.md`, section 5. **Five of the thirteen are broken
(F3, F5, F10, F11, F12)**, so 0.4.0 is not accepted. It is not sealed, and no force, mass or bearing
here may feed M4 or M5. The default configuration is 0.1.0, and 0.2.1 is opt-in with its own
seal; both keep their damaged kernels.

Langtang 2026, Blatten 2025 and the ten validation events were not read, inverted, scored or
downloaded.

| Rule | Holds | Result |
|---|---|---|
| F1 whole kernels | yes | The true force misses at most 6e-22 of noise-free data power at all five geometries (limit 1 %). This shows the filter fault is gone, and nothing about the Earth model |
| F2 near-field force | yes | At 2e11 N the median recovered over true peak is 0.90 to 1.05 at each length from 60 to 150 s on the three sets (0.85-1.15). At 30 s it is 0.78 to 0.81, where only overshoot was tested |
| F3 near-field reach | **no** | 73, 73 and 82 of 120 compute (at least 10 needed). One at Bingham Canyon is 1.509 times the truth, and the limit is 1.5 |
| F4 far-range force | yes | At 3e12 N 30, 30 and 30 of 30 compute at Chamoli's stations and 28, 29 and 29 on the new network. None from 90 s up is outside a factor 1.5 |
| F5 runout bearing | **no** | Median errors are 3 to 8 degrees. The share within 45 degrees is 84.9 % (Bingham Canyon), 83.6 % (Taan Fiord), 89.0 % (Lamplugh), 98.5 % (Chamoli) and 89.9 % (new network); 90 % was required |
| F6 mass on synthetics | yes | Median mass over the mass from the true force 1.09, 0.97, 0.98, 0.88 and 0.97 (0.67-1.5) |
| F7 noise null | yes | 0 of 252 windows that share no sample (95 % bound 1.2 %), 0 of 2,256 overlapping ones, 0 of 140 before the multiband sets |
| F8 earthquake null | yes | 0 of 134 and 0 of 57 compute; Chamoli refuses. **The margin is thin**: the best leave-one-out value is 0.192 and the floor is 0.20 (0.17 under 0.3.0) |
| F9 reproductions | yes | Bingham Canyon, Taan Fiord and Lamplugh compute on the multiband sets |
| F10 Taan Fiord | **no** | Peak force 3.36e11 N against 2e11, a factor 1.68 (limit 1.5). Runout bearing 336 degrees against 96: 120 off (limit 20) |
| F11 mass on events | **no** | Medians are 1.57, 1.37 and 1.99 times the published centre, all within the factor 2. Lamplugh's two estimators differ by a factor 4.4 (limit 3) |
| F12 station sets | **no** | Bingham Canyon refuses on the LH-only set (peak 4.5 times the noise, 5 needed), so it has no ratio. Taan Fiord 1.04, Lamplugh 1.14 |
| F13 stations and fit | yes | Seven event reports, none with IN.SHL, each with the fit before the gate. No set contains IN.SHL, so only a unit test exercises its exclusion |

F3 is broken by a hair and F5 on the new network by one realisation. Both stand as broken.

## What the failures have in common

**The direction along the line is often wrong.** In 57 of the 744 computed synthetics of 60 to 150 s the
recovered runout points 135 degrees or more from the truth, close to the exact reverse. The line
itself is good. The one force outside F3's bound is also reversed. Such a solution passes every
refusal test: R1 to R5 look at fit, prediction and size, and none looks at direction.

**Taan Fiord's bearing is not such a reversal.** It is 120 degrees off, on both station sets (336 and
334), and its 5-95 % range (282 to 390 degrees) does not reach the published 96. The synthetics at the
same stations give a median error of 6 degrees, with 12 of 73 reversed and none 45 to 135 degrees out, so noise alone is an unlikely cause. The Earth model, the
single point source and the zero net impulse are untested candidates. The cause is not known.

## How far the recorded events moved

Medians, multiband sets. 0.2.1 is the run in `../v0.2.1/`. `x` marks a refusal.

| Event | Peak force 0.2.1 | 0.3.0 | 0.4.0 (5-95 %) | Mass 0.2.1 | 0.3.0 | 0.4.0 | Published mass, kg |
|---|---|---|---|---|---|---|---|
| Bingham Canyon | 1.13e11 | 1.28e11 | 1.88e11 (1.41-2.97e11) | 4.64e10 | 4.94e10 | 1.10e11 | 5.6-8.4e10 |
| Taan Fiord | x | 1.96e11 | 3.36e11 (2.26-5.45e11) | x | 4.35e10 | 1.71e11 | 1.0-1.5e11 |
| Lamplugh | 2.40e11 | 3.88e11 | 4.21e11 (3.29-5.27e11) | 1.26e11 | 1.72e11 | 2.73e11 | 1.34-1.41e11 |
| Chamoli | x | x | x | x | x | x | not compared |

Peak forces rise by 1.66 (Bingham Canyon) and 1.75 (Lamplugh) over 0.2.1, and by 1.47, 1.72 and 1.09
over 0.3.0. For Bingham Canyon and Taan Fiord the 0.3.0 median lies outside the 0.4.0 interval.

- **It is meaningful as a measure of the old error.** The change is upwards, which is what losing part of
  the kernel predicts, and it is larger than the stated intervals. The older forces should not be used.
- **It does not show that the new values are right.** Taan Fiord moved away from its published peak, and
  every mass median is now above its published interval, where two of 0.3.0's were below. The smoothing,
  the constraint and the mass estimator changed too, so the change is not the kernels' alone.
- Taan Fiord's agreement on peak force under 0.3.0 did not survive the repair, which fits its README's
  suspicion that errors were cancelling.

The fit hardly changed: 0.641, 0.497 and 0.683 against 0.639, 0.488 and 0.664. Over every channel before
the gate it is 0.344, **-0.272** and 0.483, so Taan Fiord would still fail the floor by the 0.2.1
statistic.

## What this does not show

- Nothing about Langtang's paths, where PREM is tens of seconds out (known gap 90). The new network's
  truth had delays of 0.5 s a degree.
- Nothing about short pushes. Forces of 30 s read 0.51 to 0.81 of the truth in the median, many of them
  compute, and the output does not say they are too low.
- F6 shares its slope and friction assumptions with the truth, so it cannot test them.
- The noise and earthquake windows were all used by 0.3.0's nulls, except the new network's week.

## Differences from the plan

1. **The synthetic runs on the new network crashed before their first window**, because the function that
   gives each station its delay was missing. It was added (commit `a39e8e4`) and the runs were made
   after the noise nulls and before the event runs. Nothing was repeated.
2. The new noise week is 41 MB, where the plan said about 20. IU.HKT returned no data and US.HWUT about
   half the week, so eleven stations were used at most.
3. **My forecast was partly wrong.** The plan expected F3, F5 and F6 to fail at Taan Fiord and Lamplugh
   for lack of computed cases. On the held-out multiband sets far more forces computed than on the
   exploration's LH-only sets, and F6 held.
4. Nothing recomputed the exploration on multiband sets, so the smoothing was chosen on noisier input
   than the rules use.

## What the next version needs

1. A test that refuses, or an interval that shows, an undecided direction. Bounds chosen on synthetics.
2. An explanation of Taan Fiord's bearing before any bearing from M2 is used.
3. More margin in the leave-one-out test against earthquakes.
4. Weights that follow each channel's noise spectrum, left out here to test the repair alone.

It needs its own pre-registration. The four events here are not blind for any version.

## Files

- `acceptance_pre_seal.json`: rules and counts. `windows.jsonl`: every window behind them. Rows with
  `provenance: synthetic` are modelled forces, in recorded noise except for the noise-free `kernels` rows.
- `exploration.json`: what was looked at before the plan. Synthetic, not blind.
- `multiband/`, `lh/`: the development-event runs. The JSON files carry no warning of their own.
- Reproduce with `scripts/explore_lfh_v04.py`, `scripts/fetch_lfh_noise_v04.py`,
  `scripts/run_lfh_acceptance_v04.py` and
  `serac lfh invert <event> --config-version 0.4.0 --cache data/interim/greens`.

No person has reviewed this.
