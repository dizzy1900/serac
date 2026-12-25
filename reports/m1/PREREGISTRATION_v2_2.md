# M1 v2 — second registration, replacing the first before any threshold was chosen

| | |
|---|---|
| Registration id | `serac-m1-v2-prereg-2` |
| Registered | 2026-12-24, branch `feat/m1-continuous-detector` |
| Replaces | `serac-m1-v2-prereg-1` (`PREREGISTRATION_v2.md`, `476e0a4`), kept unedited |
| Machine-readable half | `reports/m1/preregistration_v2_2.json`, written by `scripts/m1v2_registration_2.py` from the constants of the detector's own code (`--check` proves they still match) |
| State of the work | Detector, scoring rules and tests are written. Development records are partly downloaded and **have been looked at** (section 1). **No test waveform has been fetched, and no threshold has been chosen.** |

Registration 1 is **withdrawn as failed in development**, with its test set unopened. A review
found that no point on its threshold grid could meet its own false-alarm limit. This file says
what replaces it, what had been seen by the time it was written, and what will count as failure.
Where the two files disagree, this one applies. Anything not mentioned here is unchanged.

**M1 v2 will not be described as validated whatever the outcome**, and no latency measured here
is a proven latency.

## 1. What had already been looked at

Registration 1 said nothing had been scored. That is no longer true, so this registration is
**not blind to development data**. It is blind to the test set.

- **The review of registration 1** ran its stages on one development block (Alaska, 2022-04-20)
  and stage A on the same block for High Mountain Asia, and measured stage A, the long over
  short-period ratio and the prior-burst ratio at the true origin of the development P1 events.
- **An earlier session**, stopped part-way and leaving no report, fetched continuous LHZ for all
  12 development blocks and all 12 development events, and broadband for the 12 events and five
  of the blocks. It built the detector described in section 3 while looking at them. Its scripts
  computed stage A on every one of those streams with both a regional and a distant-source
  lattice, matched triggers to earthquakes, computed the short-period statistics for the
  downloaded broadband, and counted surviving background triggers and detected events over a
  small threshold grid. The output of that last script was not kept. **It must be assumed that
  the grid in section 4 was drawn around values that looked workable on development data.**
- **This session** read those scripts, and the trigger counts its download log shows for five
  blocks at the lowest ratio: 35, 51 and 45 in ten days in High Mountain Asia, 22 and 35 in
  Alaska. It read no score or ratio and computed none.
- Metadata only, for test years: station listings for 2022-2023 and ComCat M5+ listings for
  2021-2025.

Consequence: development detection and false-alarm figures are in-sample and will never be
quoted as performance. Only the test set can give those.

## 2. Answers to the review of registration 1

| # | Finding | Severity | What changed |
|---|---|---|---|
| 1 | No grid point can meet the development false-alarm rule | blocker | Accepted on the review's evidence; not re-run, because the design is replaced. Stage A now scores how sharply a packet **emerges** over the ten minutes before it, not its size over an hour's median, so earthquake coda does not trigger it. The development rule still ends the study if nothing is feasible (section 4). |
| 2 | M5.0-5.9 teleseisms are not handled or tested | blocker | The catalogue mask starts at **M5.0**. New stratum **E4** (M5.0-5.9 beyond 15 degrees). The rate with the mask off is reported beside the rate with it on. |
| 3 | The E2 rule cannot fail, because the mask removes the event itself | major | G3 is now scored with the **mask off** for every stratum. The masked count and the fraction of masked triggers are shown and are not called discrimination. |
| 4 | Detection and false alarms measured on different geometries | major | One site rule for every stream (`lp_sites.py`): eight sites at fixed target distances of 11 to 18.5 degrees from the lattice centre, which is where the open sites round the High Mountain Asia anchor are. Six FDSN centres are asked, not one. The claim that registration 1's 5-15 degree set was "the geometry High Mountain Asia actually has" is **withdrawn**. Detection is also reported by median distance to the source. |
| 5 | The lattice is centred on each event | major | One 10 x 10 degree lattice for events and background. The source is displaced by up to 4 degrees each way. The false-alarm rate is **per lattice**; High Mountain Asia needs 8, and the rate times 8 is printed beside every detection probability. |
| 6 | The scored event favours weak events; power unknown | major | Each group is represented by its **largest catalogued volume**. P2 (volume 1e7 or more, not selected on the outcome) is a **co-primary** gate. The seal will state expected power from the development figures, and detection is listed against size. |
| 7 | The prior-burst guard vetoes Taan Fiord; dead time unmeasured | major | **Partly met.** The guard is not tied to a consistent earthquake origin, so an unrelated burst can still veto a real event, and Taan Fiord may be lost. The look-back is cut from 45 to 29 minutes, dead time is now measured at random times, and it has a limit (G8). |
| 8 | Mount Meager scored on a small event 402 s after the main one | major | Events of a group within 4,500 s are one event with the first origin. Applied to every group: it also merges Mount Sulzer 3 and 4. Alarms near any catalogued mass movement are taken out of background, count and exposure alike. |
| 9 | The broadband budget is several times too small | major | Measured, not guessed: 25 to 54 MB of broadband and 10 to 14 MB of LHZ per ten-day block. Projected total 2.1 GB (section 6). |
| 10 | The mask-off false-alarm rate will not be measured | minor | Broadband is fetched for **every** stage A trigger, masked or not. |
| 11 | The stop rule for the untested assumption is not registered | minor | It is now numeric (section 4): fewer than half the development groups found and the study stops. The review's ratios at the true origin (positive for all 11 events, 0.16 to 1.61) are recorded as already seen. |
| 12 | The review's own use of development data | disclosure | Section 1. |

## 3. The detector

Constants are in the JSON; code is `longperiod.py`, `lp_detector.py` and `lp_sites.py`. There is
no learned classifier.

**Stage A.** At each site the 20-50 s RMS is reduced to an *emergence*: the peak of the next
150 s over the larger of the peak of the previous ten minutes and the median of the hour before
that. For every node of the lattice and five speeds from 2.7 to 3.9 km/s, sites are aligned and
the k-th largest emergence taken, k being half the sites and never below 3. The best over nodes
and speeds is the score. A trigger is the peak within five minutes of the score passing 2.5;
nothing else triggers for ten minutes.

**Stage B.** From broadband at the same sites, medians over at least four of them: peak
0.5-2 Hz level while the packet passes, over noise; the highest 0.5-2 Hz level in the half hour
before, over noise; log10 of peak long-period over peak short-period amplitude on one channel.
All are read over the same span on background, earthquakes and events, ending 400 s after onset.

**Mask.** A trigger covered by the waves of a catalogued M5.0+ earthquake is dropped, but only if
at least 1,200 s had passed since that earthquake when the decision was made. That delay is an
assumption, and the catalogue used is the final one, not the one that existed in real time.

**A trigger with fewer than four usable broadband sites counts against the detector**: as an
alarm on background, on earthquakes and before an event; as no detection on an event.

**Not what the goal asked for.** The goal is detection within about 15 degrees. The sites used
here lie at 11 to 18.5 degrees, because that is what is open round High Mountain Asia. The
fastest surface wave takes over five minutes to get there. **The 180 s budget cannot be met.**

## 4. Development

Three thresholds move, on 60 points: emergence {2.5, 3, 3.5, 4, 5}; short-period level, during and
before {5.5, 6.5, 8, 10}; long over short {-0.5, 0, 0.5}.

A point is feasible when, on development data:

- background episodes with the mask on are at or below one per 30 days (4 in 120 days);
- at most 1 of the 40 earthquake streams alarms with the mask on;
- at most 10% of the earthquake streams alarm with the mask off.

Among feasible points, take the one that detects the most development P1 groups; then the fewest
mask-off background episodes; then the larger emergence, the smaller short-period limit, the
larger long over short.

> **Stop rule.** If no point is feasible, or the chosen point detects fewer than half of the
> development P1 groups, the study ends. That is reported as v2 failing in development, and the
> test set stays unopened for a later design.

Otherwise the thresholds, the constants hash and the code commit are committed as
`reports/m1/v2/seal.json`, and only then is a test waveform fetched. The test set is scored once.

## 5. Test and acceptance

Split unchanged: 23 P1 and 16 P2 test groups, five P1 groups in High Mountain Asia.

**Detected** means an alarm whose onset is between mean source distance / 4.2 km/s - 180 s and
mean source distance / 2.6 km/s + 120 s after the origin, **and none from an hour before the
origin up to that window**. Latency is the arrival of the last sample used, less the origin.

Bounds are one-sided 95%. "v2 met its registered targets" needs every rule below. None may be
added to CI's `--allow-unmet` list under this registration.

- **G1 False alarms.** 2023 background, mask on: the larger of the exact Poisson and day-block
  bootstrap upper bounds is at most 0.10 per day per lattice, on at least 90 days, 30 of them in
  High Mountain Asia. Mask-off rate and the eight-lattice rate are printed with it.
- **G2 Detection.** Mask on. Clopper-Pearson lower bound at least 0.50 on P1 (at least 15
  scorable groups) **and** on P2 (at least 10).
- **G3 Earthquakes.** Mask **off**: at most 2 of 30 streams alarm in each of E1 (M5+, within 15
  degrees), E2 (M6+, beyond), E3 (M4.0-4.9, within) and E4 (M5.0-5.9, beyond).
- **G4 The hour before.** At most 2 alarms, mask on, in the hour before origin over all event
  and earthquake test streams.
- **G5 Mechanics**, on development events: (a) scores from a truncated stream equal the full ones
  to 1e-6; (b) starting 600 s or 1,200 s later moves no trigger by more than 10 s; (c) nor does
  losing one 5 s chunk per channel; (d) at least four sites per scored stream; (e) trimming the
  broadband to the registered span changes no decision; (f) 50 times real time on one core.
- **G6 Integrity.** Both `--check` scripts pass, no source is shared between development and
  test, the seal precedes every test fetch, one scoring.
- **G8 Dead time.** At five random times in each test background block, the share at which the
  mask or the prior-burst rule would have silenced the detector is at most 0.40.

**G7 is dropped.** v0 is run on 3 h of test background per region for its false-alarm rate only.
It is not run on the test events, so **no claim that v2 outperforms v0 can be made.**

Chamoli and Langtang are scored last, once each, by the sealed v2, outside every rule. Both have
been scored before by v0 and inverted by M2, and Chamoli's pre-failure record was examined for
registration 1. Expected in advance: Chamoli is missed, because the surface waves of an M6.0
were passing; a Langtang detection would not show skill, because its long-period visibility was
already known. Eight other library events are scored once and described.

**What passing could not show.** That P1 detection holds for avalanches nobody saw at long period,
since P1 is selected on having been seen; any probability for High Mountain Asia alone, on five
groups; behaviour on live telemetry; behaviour with a real-time catalogue.

## 6. Budget

Hard cap 3.0 GB, refused in code; no fetch below 9 GB of free disk. On disk now 0.35 GB.
Projection: remaining development 0.5 GB, test background 0.7 GB, test earthquakes and events
0.4 GB, random-time probes 0.1 GB, v0 0.1 GB. If that is exceeded the v0 run is cut first, then
development earthquakes. Test data are not cut.
