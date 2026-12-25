# M1 v2: stopped in development, test set unopened

**v2 failed its second registration in development (2026-12-24).** No threshold setting met the
registered false-alarm limits and also found half of the development landslide groups. The stop
rule says the study ends there, so no test waveform was fetched. v2 has **no detection probability
and no false-alarm rate that may be quoted**, and it is not validated.

Everything below is in-sample: the detector was designed while looking at these records.
Registration: `../PREREGISTRATION_v2_2.md`. The registered result is `development.json`.
`development_recount.json`, `development_detail.json`, `mechanics.json` and `ablation.json` were
made or remade after the stop, with the corrected decision times described at the end.

## The result

Development data: 119.875 days of continuous background over two regions, 40 earthquake streams
and six landslide groups. Every stream had eight sites, 9 to 20 degrees from the lattice centre.

| emergence, short period, long over short | background episodes | same, no mask | earthquake streams alarming, no mask | groups found | allowed |
|---|---|---|---|---|---|
| 5, 5.5, 0 (best feasible) | 0 | 1 | 0 of 40 | 2 of 6 | yes, but finds too few |
| 5, 5.5, -0.5 (finds the most) | 4 | 10 | 0 of 40 | 5 of 6 | **no** |

30 of the 60 settings met the false-alarm limits. None of them found more than two groups.

**It was close.** The second row has 4 episodes. The registration says "at or below one per 30
days (4 in 120 days)". One catalogued landslide is excised from the background, which leaves
119.875 days, and 4 episodes in that is 0.03337 per day against a limit of 0.03333. The code,
committed before any count was seen, allows 3. Rounding the other way would have opened the test
set. It was not rounded: a limit that moves once the count is known is not a limit.

## What the development records suggest

- **Large landslides are visible at these distances.** 9 of the 12 development events raise a
  stage A trigger at the right time, 7 of them standing out five-fold or more in the 20-50 s band
  on half the sites, at median distances of 14 to 19 degrees. West Salt Creek, Kennecott and the
  second Bingham Canyon slide do not.
- **They are quiet at short period there.** For those nine, the peak 0.5-2 Hz level while the
  packet passes is 3.9 to 5.1 times the noise floor. The half hours before random background times
  peak at a median of 4.5 times it.
  The largest untested assumption of the first registration holds on these events.
- **The long over short-period ratio does the last of the deciding, and the grid was too coarse for
  it.** It was tried at -0.5, 0 and 0.5. Three of the five groups found lie between -0.5 and 0.
  After the stop, -0.4 was tried: five groups, two episodes. That was picked by looking at the
  answer and proves nothing. The quiet checks do more of the work (next section).
- **All four episodes follow an earthquake of M5 or more, and the mask let every one through**
  (corrected after review; `ablation.json` has the arrival times). An earlier version of this
  report called one of them unexplained and described the other matches as loose.
  - **Two are M6.3 earthquakes 123 to 138 degrees away, missed because the mask starts too
    late.** It opens at surface distance over 9 km/s less 200 s. P waves diffracted round the
    core, PKIKP and PP get there sooner. In High Mountain Asia on 2022-10-25 at 00:29 (South
    Sandwich Islands, `us6000iw74`, 978 s before the onset) PP is due 249 to 346 s after the
    onset, and all eight sites peak at 360 to 460 s. In Alaska on 2022-02-21 (Balleny Islands,
    `us7000gmtt`, 1,276 s before) PP is due from 42 s before to 43 s after, and seven of eight
    sites peak at 120 to 160 s. The peaks lag because the level is an average over 60 s of
    filtered record. **This is a design defect of v2.**
  - **Two are regional earthquakes too recent to be in the catalogue**: M5.4 off the Alaska
    Peninsula and M5.1 in California, 132 and 197 s before the onset. They were 12 to 13 minutes
    old at the decision, and the mask assumes 20.
- **That defect decided the outcome.** With the mask opened at 16 km/s and nothing else changed,
  the near-miss setting has 2 episodes instead of 4 and still finds 5 of 6 groups, which is inside
  the limit of 3. This was found by examining the episodes that failed the study, on the same
  data. **It does not reverse the stop**: the registered mask is the one that was tested.
- **Without the catalogue mask there are 10 episodes, not 4.** The mask assumes an earthquake is
  catalogued 20 minutes after it happens. That delay has not been measured.
- **Dead time** at 60 random background times: silenced at 9 of 30 in High Mountain Asia and 2 of
  30 in Alaska, at the 5.5 short-period limit. The wider mask raises that to 10 and 3.
- **It is slow: 820 to 1,070 s after the origin**, 14 to 18 minutes, in the five events the
  near-miss setting finds. The first version of this report said 680 to 900 s, which was wrong
  (see Corrections). Nothing at these distances can meet the 180 s budget.
- **The rate is for one 10 x 10 degree lattice.** High Mountain Asia needs eight.

## What each stage adds

In-sample, over the same 119.875 days, 40 earthquake streams and 6 groups. Made after the stop.

| Stages used | background episodes, mask on (off) | earthquake streams alarming, mask on (off) | groups found |
|---|---|---|---|
| Stage A alone, emergence 5 | 54 (76) | 6 (12) | 5 of 6 |
| Stage A alone, emergence 10 | 26 (33) | 2 (4) | 2 of 6 |
| Stage A alone, emergence 20 | 11 (14) | 2 (3) | 0 of 6 |
| Stage A alone, emergence 50 | 6 (8) | 1 (2) | 0 of 6 |
| Stage A 5, long over short -0.5 | 18 (38) | 2 (6) | 5 of 6 |
| Stage A 5, quiet before and during | 9 (18) | 0 (0) | 5 of 6 |
| All checks, long over short -0.5 | 4 (10) | 0 (0) | 5 of 6 |
| All checks, long over short 0 | 0 (1) | 0 (0) | 2 of 6 |

A plain threshold on the long-period level finds nothing before its false alarms are down to the
allowed rate, so **on development data v2 beats a plain long-period threshold**. The quiet checks
remove every earthquake alarm, with or without the mask. There is no held-out evidence for either
statement. **Whether v2 is better than v0 is not established**: the two were never run on the same
streams of events.

## Mechanics (rule G5): one of six fails

Truncating a stream, starting it later and trimming the broadband change nothing, every stream
has at least four sites, and stage A runs far faster than 50 times real time. **Losing 5 s per channel moves
the trigger by 30 to 150 s in 3 of 12 events and removes one in 2 more.** So v2 could not have
met all its registered targets even with a good test result. The first run of this check exposed a
defect (gaps were filled by holding the last value, not by interpolating as registered); that was
fixed before any threshold or count was looked at, and the rule still fails.

Rule G5(a) compares truncated *scores*, so it could not see that the stated decision times were
wrong. `mechanics.json` now also cuts the record at every step at which a trigger's peak could still
move, and at each trigger's decision time. Nothing called decided changes afterwards. That check is
weak on these twelve events: the old decision times pass it as well, because no peak happened to
move late enough. A unit test on a made-up score covers the case and fails under the old rule.

## Departures from the registration

1. The gap handling was corrected after registration, as above. No registered constant changed.
2. v0's false-alarm rate was measured on development background, not test background, so that it
   did not need the test set: 29 alarms in six hours (`../false_alarm_rate.json`).
3. Two settings off the grid were computed after the stop (`development_detail.json`, marked).

**Chamoli and Langtang were not scored by v2.** There are no sealed thresholds to score them with.

## Corrections after review

**Decision times were up to 290 s too early.** A trigger is moved to the highest score in the five
minutes after the first crossing, and which score is highest is not known until those five minutes
have been scored. The code quoted the time at which the peak itself could be computed. Decisions
now wait for the whole window. An alarm on a provisional peak would be faster, but it is a
different rule, and its false alarms have not been counted.

A later decision lets the mask know of more earthquakes: 20 of 451 triggers became masked. **No row
of the 60-point grid changed**, so the study stops exactly as it did (`development_recount.json`).
No registered constant changed. The earlier detail and mechanics files are in `superseded/`.

## What a third registration would need

The split, the test streams and the acceptance rules can stand, because the test set is still
unopened. It would need:

- a mask that starts from a travel-time table, so that core phases and PP of distant earthquakes
  are covered, with dead time measured again because a wider mask raises it;
- a finer long over short grid between -0.5 and 0;
- a trigger time that does not jump when a few seconds are lost;
- decision times that include the refinement window, as they now do;
- a statement that all of these came from development data, after a failure.

Whether to spend the test set on it is a decision for whoever owns the project, not for the run that failed.
