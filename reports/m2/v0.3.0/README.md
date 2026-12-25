# LFH config 0.3.0: tested, not accepted

2026-12-24. The rules are in `../PREREGISTRATION_v03.md`, section 8.1. Two of the six pre-seal
rules are broken, so 0.3.0 is **not sealed**, no result here may feed M4 or M5, and **none of the
ten validation events was fetched or run**. They stay unscored by M2. The sealed configuration is
still 0.2.1. Langtang 2026 and Blatten 2025 were scored under 0.2.1, are not blind, and were not
read here.

| Rule | Holds | Result |
|---|---|---|
| P1 pre-event noise | yes | 0 of 2,012 usable week-long windows compute (95 % bound 0.15 %; the windows overlap in their noise history, so the true bound is looser). 0 of 160 before the multiband sets |
| P2 earthquakes | yes | 0 of 134 (Lamplugh, windows the prototype had already seen) and 0 of 57 (Bingham Canyon, unseen). Chamoli refuses |
| P3 reproductions | yes | Bingham Canyon, Taan Fiord and Lamplugh compute |
| P4 Taan Fiord | **no** | Median peak force 1.96e11 N against about 2e11: inside. Median runout bearing 222° against 96°: outside |
| P5 synthetics | **no** | 2e11 N comes back at 0.82, 0.84 and 0.85 of its peak (Bingham Canyon, Taan Fiord, Lamplugh; floor 0.85, Lamplugh is 0.845). 5e10 N at 0.82, 0.87 and 0.88. At the Chamoli geometry 17 of 60 compute, all at 3e12 N and all within 0.93-1.13 of the truth |
| P6 station sets | yes | LH-only over multiband peak force 1.26, 0.99 and 1.17 |

No null window passed the leave-one-out floor of 0.20. The nearest was 0.17, twice. The fit floor
alone passed in 29 of the 130 earthquake windows that were inverted.

## P4 depends on a definition, P5 does not

ADR-0019 (reading 10) fixed, before the run, that the bearing is the net displacement of a unit
mass, which is what serac calls the runout bearing in its reports. `validate-lfh` has always
compared the published 96° with a different quantity, the force azimuth turned by 180°. By that
one the median is 107° and P4 would hold. Reading 10 overlooked this. It was not changed after the
result was known, and the verdict does not turn on it, because P5 is broken either way.

The net-displacement bearing is itself poorly determined: its 5-95 % range at Taan Fiord spans 160°.
serac draws its terrain profile along it.

## Why P5 is broken

`kernel_filter_diagnosis.json`, from `scripts/diagnose_lfh_kernel_filter.py`. The band-pass is
zero-phase, so it moves part of each Green's function to before t = 0, and the kernel is cut at
t = 0. The records keep that part. With almost no noise, the **true** force then fails to
explain 17-19 % of the records' power and the peak reads 0.80. 0.2.1 and every earlier version
have the same defect. The prototype behind the pre-registration built its synthetics from the same
cut kernels, so it could not see it.

Repairing the kernel alone is not enough. One noise window per event, nominal node, 2e11 N:

| Kernel | Peak over truth, noise / 1000 | Peak over truth, recorded noise | Recorded events: Bingham Canyon, Taan Fiord, Lamplugh (N) |
|---|---|---|---|
| as built | 0.80, 0.81, 0.80 | 0.78, 0.84, 0.77 | 1.2e11, 2.1e11, 4.4e11 |
| keeps the part before t = 0 | 1.04, 1.04, 1.07 | 1.51, 1.86, 2.46 | 5.0e11, 7.1e11, 6.1e11 |
| one-way filter | 1.02, 1.00, 1.07 | 1.32, 1.74, 1.15 | 2.3e11, 5.4e11, 5.7e11 |

With a correct kernel and real noise the solution overshoots, and its peak is only 2-10 times the
noise-window peak. So the cut has been acting as unplanned damping. The match with the published
Taan Fiord peak force is therefore weaker evidence than it looks. **A correct kernel moves the
recorded peak forces by factors of 1.3 to 4.1, outside serac's stated 5-95 % intervals**, and the
masses are computed from those forces. They were not recomputed here. A later version has to fix
the kernel and the regularisation together, under a new pre-registration.

## Files

- `acceptance_pre_seal.json`: the rules and counts. `null_windows.jsonl`: every window behind them.
- `multiband/`, `lh/`: the development-event runs. Not evidence of skill: every constant was set
  after seeing these events.
- Reproduce with `scripts/fetch_lfh_records.py`, `scripts/run_lfh_acceptance.py` and
  `serac lfh invert <event> --config-version 0.3.0 --cache data/interim/greens`.
