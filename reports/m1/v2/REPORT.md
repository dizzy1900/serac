# M1 v2: stopped in development, test set unopened

**v2 failed its second registration in development (2026-12-24).** No threshold setting met the
registered false-alarm limits and also found half of the development landslide groups. The stop
rule says the study ends there, so no test waveform was fetched. v2 has **no detection probability
and no false-alarm rate that may be quoted**, and it is not validated.

Everything below is in-sample: the detector was designed while looking at these records.
Registration: `../PREREGISTRATION_v2_2.md`. Numbers: `development.json`, `development_detail.json`.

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
- **The long over short-period ratio does the deciding, and the grid was too coarse for it.** It
  was tried at -0.5, 0 and 0.5. Three of the five groups found lie between -0.5 and 0. After the stop, -0.4 was tried: five
  groups, two episodes. That was picked by looking at the answer and proves nothing.
- **The four episodes** passed every check. Three have a shallow M4.4-5.4 earthquake whose waves could have
  been passing; the match is loose. The fourth has only an M4.4 at 527 km depth and is
  unexplained.
- **Without the catalogue mask there are 10 episodes, not 4.** The mask assumes an earthquake is
  catalogued 20 minutes after it happens. That delay has not been measured.
- **Dead time** at 60 random background times: silenced at 9 of 30 in High Mountain Asia and 2 of
  30 in Alaska, at the 5.5 short-period limit.
- **It is slow.** In the found events the last sample needed arrived 680 to 900 s after the
  origin. Nothing at these distances can meet the 180 s budget.
- **The rate is for one 10 x 10 degree lattice.** High Mountain Asia needs eight.

## Mechanics (rule G5): one of six fails

Truncating a stream, starting it later and trimming the broadband change nothing, every stream
has at least four sites, and stage A runs far faster than 50 times real time. **Losing 5 s per channel moves
the trigger by 30 to 150 s in 3 of 12 events and removes one in 2 more.** So v2 could not have
met all its registered targets even with a good test result. The first run of this check exposed a
defect (gaps were filled by holding the last value, not by interpolating as registered); that was
fixed before any threshold or count was looked at, and the rule still fails.

## Departures from the registration

1. The gap handling was corrected after registration, as above. No registered constant changed.
2. v0 was run on development background, not test background, so that it did not need the test
   set, and the run is **unfinished**: 2.1 of 6 hours, one region of two. It raised 10
   `mass_movement` alarms in that time (`../v0_background_partial.json`). No rate is published
   from it.
3. Two settings off the grid were computed after the stop (`development_detail.json`, marked).

**Chamoli and Langtang were not scored by v2.** There are no sealed thresholds to score them with.

## What a third registration would need

The split, the test streams and the acceptance rules can stand, because the test set is still
unopened. It would need a finer long over short grid between -0.5 and 0, a trigger time that does
not jump when a few seconds are lost, and a statement that both came from this report. Whether to
spend the test set on it is a decision for whoever owns the project, not for the run that failed.
