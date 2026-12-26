# LFH config 0.3.0: tested, not accepted

2026-12-24. The rules are in `../PREREGISTRATION_v03.md`, section 8.1. Two of the six pre-seal
rules are broken, so 0.3.0 is **not sealed** and no result here may feed M4 or M5. The
default configuration is 0.1.0; 0.2.1 is opt-in, with its own seal. Langtang 2026 and Blatten 2025 were scored under 0.2.1, are not blind,
and were not read here.

**Do not rely on any force, mass or bearing in this folder.** In every M2 version so far the
band-pass damages the Green's functions (below). How far this shifts the results of recorded events
is not known. This covers the JSON files too, which carry no warning of their own.

**The ten validation events have not been inverted or scored.** Before the plan was written, short
records of them (20 to 25 minutes) were downloaded into scratch space to see which stations had data;
section 7.2 of the plan says so. The reviewer read the scripts that used them: they compute
completeness, distance and gap, and no inversion or signal statistic was found. The ledger holds no
row for these events from the 0.3.0 work. The scratch files still exist and have no ledger rows.

| Rule | Holds | Result |
|---|---|---|
| P1 pre-event noise | yes | 0 of 2,012 usable windows from the week before each event compute (95 % bound 0.15 %; the windows overlap in their noise history, so the true bound is looser). 0 of 160 before the multiband sets. **Not an unseen test**: the method was designed after one of its two designs had run a similar week-long null (1,796 windows), and that design's scratch files cover the same development networks |
| P2 earthquakes | yes | 0 of 134 (Lamplugh, windows the prototype had already seen) and 0 of 57 (Bingham Canyon, unseen). Chamoli refuses |
| P3 reproductions | yes | Bingham Canyon, Taan Fiord and Lamplugh compute. **Taan Fiord's fit is 0.49 on the channels the noise gate keeps and -0.223 on all channels before it**, so it would fail the 0.20 floor by the 0.2.1 statistic. Bingham Canyon reads 0.336 and Lamplugh 0.467 on all channels |
| P4 Taan Fiord | **no** | Median peak force 1.96e11 N against about 2e11: inside. Median runout bearing 222° against 96°: outside |
| P5 synthetics | **no** | A 2e11 N force lasting 90 s comes back at 0.82, 0.84 and 0.85 of its peak (Bingham Canyon, Taan Fiord, Lamplugh; floor 0.85, Lamplugh is 0.845). 5e10 N at 0.82, 0.87 and 0.88. At the Chamoli geometry 17 of 60 compute, all at 3e12 N and all within 0.93-1.13 of the truth |
| P6 station sets | yes | LH-only over multiband peak force 1.26, 0.99 and 1.17 |

No null window passed the leave-one-out floor of 0.20. The nearest was 0.17, twice, which is a thin
margin. The fit floor alone passed in 29 of the 130 earthquake windows and 15 of the 145 week windows
that were inverted, so the leave-one-out and supporting-station tests carry the protection.

## Mass: not tested by any rule, and it does not agree

None of P1-P6 tests mass, although mass is what M4 and M5 would use. Medians in kg:

| Event | Published | Multiband | LH-only | Estimator A / B, multiband | LH-only |
|---|---|---|---|---|---|
| Bingham Canyon | 5.6-8.4e10 | 4.94e10, below | 5.63e10, just inside | 3.7 | 4.1 |
| Taan Fiord | 1.0-1.5e11 | 4.35e10, below | 4.62e10, below | 5.0 | 4.3 |
| Lamplugh | 1.34-1.41e11 | 1.72e11, above | 1.59e11, above | 9.2 | 14.3 |

On the multiband inputs, which are the ones the rules use, **no median lies inside its published
interval**. Taan Fiord's is 0.36 of the published centre. The two estimators (peak force over
acceleration, and impulse over velocity) disagree by more than a factor of three every time. serac
publishes the union of the two, so its 5-95 % intervals span factors of 22 to 86 on these inputs, and
overlap with a published interval says little.

## P4 depends on a definition, P5 does not

ADR-0021 (reading 10; the ADR was numbered 0019 at the time) fixed, before the run, that the bearing
is the net displacement of a unit mass, which is what serac calls the runout bearing in its reports.
`validate-lfh` has always compared the published 96° with a different quantity, the force azimuth
turned by 180°. By that one the median is 107° and P4 would hold. Reading 10 overlooked this. It was
not changed after the result was known, and the verdict does not turn on it, because P5 is broken
either way.

**The 107° is not support for M2.** With the padded kernels described below, the same quantity at the
nominal source moves from 108° to 139° for Taan Fiord, from 4° to 272° for Bingham Canyon and from
347° to 62° for Lamplugh.

The net-displacement bearing is itself poorly determined: its 5-95 % range spans about 160° at Taan
Fiord, 235° at Bingham Canyon and 165° at Lamplugh. serac draws its terrain profile along it.

## Why P5 is broken: the filter damages the Green's functions

The band-pass runs both ways over Green's functions that start at t = 0. That causes **two faults**:

1. What the filter moves to before t = 0 is dropped, because the kernel stops there.
2. The filter reflects each function at its first sample, which distorts the part that is kept.

The records start 120 s before the origin and are not damaged this way. Adding zeros before each
function, filtering, and keeping both sides repairs both faults. Keeping only the part before t = 0
does not. `tests/unit/models/lfh/test_kernel_filter.py` shows all three on synthetic data. The first
of its tests is an expected failure until the kernels are repaired.

**How large it is depends on how long the force lasts.** Every number below is for noise-free or
nearly noise-free synthetic data, and holds only for its own test force:

| Who measured | Config | Test force | Data power the true force misses | Peak over truth |
|---|---|---|---|---|
| This branch, `kernel_filter_diagnosis.json` | 0.3.0 | one 90 s cycle, noise / 1000 | 17-19 % | 0.80-0.81 |
| Reviewer, own convolution | 0.3.0 | one 2e11 N force | 16.6 % (Taan Fiord), 18.2 % (Bingham Canyon) | not reported |
| Second independent test | 0.1.0, as on `main` | 40 s | 0.6-1.3 % | 0.94-0.97 |
| | | 90 s, another shape | 8-14 % | 0.81-0.88 |
| | | 150 s | 42-94 % | 0.45-0.53 |

The second test also found the kept part of the kernel off by up to 27-30 % of its peak on the worst
channel, and that the reflection is often the larger of the two faults. The reviewer's and the second
test's scripts are not in this repository. The filter code is the same in 0.1.0, 0.2.1 and 0.3.0,
and so is the fault. The prototype behind the pre-registration built its synthetics from the same
damaged kernels, so it could not see it. The synthetic round trip in
`tests/unit/models/lfh/test_inversion.py` cannot either.

Repairing the kernel alone is not enough. One noise window per event, nominal node, one 90 s cycle of
2e11 N, all under 0.3.0:

| Kernel | Peak over truth, noise / 1000 | Peak over truth, recorded noise | Recorded events: Bingham Canyon, Taan Fiord, Lamplugh (N) |
|---|---|---|---|
| as built | 0.80, 0.81, 0.80 | 0.78, 0.84, 0.77 | 1.2e11, 2.1e11, 4.4e11 |
| padded, both sides kept | 1.04, 1.04, 1.07 | 1.51, 1.86, 2.46 | 5.0e11, 7.1e11, 6.1e11 |
| one-way filter | 1.02, 1.00, 1.07 | 1.32, 1.74, 1.15 | 2.3e11, 5.4e11, 5.7e11 |

With an undamaged kernel and real noise the solution overshoots, and its peak is only 2-10 times the
noise-window peak. So the damage has been acting as unplanned damping.

**The last column does not hold corrected values.** It shows how sensitive the answer is: the peaks
move by factors of 1.3 to 4.1, outside serac's stated 5-95 % intervals. The fit barely improves with
padded kernels (0.631 to 0.635, 0.482 to 0.500, 0.641 to 0.663), and Taan Fiord moves away from its
published peak. The size of the error in the recorded results is unknown. The masses are computed
from these forces and were not recomputed here. Refusals on fit rest on the same kernels, and whether
that decided any of them is untested.

## Agreement on peak force may come from errors that cancel

- **Taan Fiord** reads 1.96e11 N against a published 2e11 N, through a kernel that returns about 0.84
  of a known 90 s force. With undamaged kernels it reads 5.4e11 to 7.1e11 N.
- **The far geometry** (Chamoli's stations) gives a median ratio of 1.01 at 3e12 N through the same
  damaged kernels. The rule is empty at 5e11 and 1e12 N, where none of 40 realisations computes, so it
  rests on 17 realisations at one force and one geometry.

Neither may be cited as support for M2's amplitudes.

## What the next version needs

Requirements for a new plan, not a plan. It needs its own pre-registration, committed first. The
0.3.0 pre-registration is not edited.

1. **Repair the kernels**: pad before filtering and keep both sides, or use the same one-way filter on
   records and kernels. The true force must explain noise-free data to better than 1 %.
2. **Choose the regularisation again** with the repaired kernels, on synthetics only.
3. **Make synthetic data from unfiltered Green's functions**, never from the kernels under test, and
   use forces of several lengths, at least 40, 90 and 150 s.
4. **One definition of the runout bearing**, used by the acceptance rules, by `validate-lfh` and for
   the terrain profile. Refuse the terrain estimator when the bearing interval is too wide to choose a
   profile.
5. **A mass rule among the pre-seal rules.**
6. **A far-range rule that cannot hold on nothing**: a minimum number of computed realisations at each
   force, and at least two far geometries.
7. **A noise null on other weeks or networks**, with a bound from windows that do not overlap.
8. **More earthquake windows and networks** for the leave-one-out floor before it is relied on at
   Langtang's geometry.
9. **The fit on all channels before the gate** printed beside every fit.
10. **The ten validation events kept unscored** until that version passes its own pre-seal rules.
    Langtang also needs acceptance at far range and a separate go-ahead from the project owner.

## Files

- `acceptance_pre_seal.json`: the rules and counts. `null_windows.jsonl`: every window behind them.
- `kernel_filter_diagnosis.json`, from `scripts/diagnose_lfh_kernel_filter.py`.
- `multiband/`, `lh/`: the development-event runs. Not evidence of skill: every constant was set
  after seeing these events.
- Reproduce with `scripts/fetch_lfh_records.py`, `scripts/run_lfh_acceptance.py` and
  `serac lfh invert <event> --config-version 0.3.0 --cache data/interim/greens`.

The review of 2026-12-24 was done by Claude Opus. No person has reviewed this.
