# Why M2's directions come out wrong

> **The plan this page led to is withdrawn** (30 December 2026), before 0.5.0 was built and before any of its held-out records was fetched. The next step is `../PREREGISTRATION_v06.md`, and
> `../v0.6.0/README.md` carries sections 4, 5 and 8 further: Lamplugh's published direction, what made the 13 reversed cases, and why no direction test is adopted. The text below is as it was.

2026-12-30. **Exploratory.** Everything here was looked at before `../PREREGISTRATION_v05.md` was
written, on noise and events that earlier versions had already used. It is the reason for that plan and
no test of it. Config 0.5.0 is not built, and nothing here may feed M4 or M5.

Langtang 2026, Blatten 2025 and the ten validation events were not opened. The four development events
are not blind. No person has reviewed this.

## In short

- **Most reversals come from the 300 s force window.** It is much longer than the slides. The records
  carry only 20 to 150 s, so a slow cycle as long as the window costs almost no fit, and it can turn
  the momentum around. With a 210 s window reversals fall from 81 of 1,262 to 9 of 1,565. With weights
  that also follow each channel's noise there are none in 1,583.
- **Taan Fiord's bearing goes the same way.** With any window of 240 s or less it reads 101 to 127
  degrees on both station sets, against 332 and 335 with 300 s and a published 96. No other candidate
  explains it alone.
- **What puts the slow cycle into Taan Fiord's records is not known.**
- **On other cases the zero does not hold, and the weights add nothing** (section 8, a later review). The window does.
- **One test catches every reversal: does the force point down the slope it says it moved along?** On synthetics it
  refuses almost nothing else. It would refuse Lamplugh, and that is probably wrong (section 8).
- **A window that is too short does its own damage.** A slide that outlasts it is read backwards or at
  half its force. That needs a second test.

## 1. The 57 reversed cases of 0.4.0

From the committed `../v0.4.0/windows.jsonl`, no new run. 744 cases of 60 to 150 s compute, 57 are 135
degrees or more out, and only 4 lie between 45 and 135. The line is right and its sign is wrong.

| What | Does it separate them? |
|---|---|
| Length | **Yes, the most.** 28 of 155 at 60 s, 22 of 188 at 90 s, 6 of 195 at 120 s, 1 of 206 at 150 s |
| Noise window | Yes. At Bingham Canyon 9 of 11 come from two of ten windows, on the made-up network 21 of 25 from three |
| Peak over noise | Weakly. Median 6.2 against 7.3 |
| Fit, leave-one-out fit | Weakly. Medians 0.81 against 0.87, and 0.76 against 0.82 |
| Number of stations, gap between them | No. Median 9 stations and 129 degrees in both groups |
| Shape of the push | No. 8, 8 and 7 % |

A reversed case also has the wrong mass: 0.53 of the truth in the median, against 0.96 for the rest.

**0.4.0's synthetic slides go uphill.** `shaped_force` gives the vertical force the wrong sign for a mass
that slides down the way it runs. That does not touch 0.4.0's bearing rule, which uses the horizontal
force only, but it hid the most useful test there is. Everything below uses slides that go down, except
where it repeats 0.4.0.

## 2. What was run

`scripts/diagnose_lfh_v05.py`, results in `diagnosis.json`. SYNTHETIC forces in recorded noise: 0.4.0's ten
noise windows on each of its five station sets, its three shapes, lengths of 60 to 150 s. As in 0.4.0, a channel far louder or quieter than the rest is dropped. The source sits
at the true place and the force has a 5 s basis, which makes one solution take milliseconds. Repeating 0.4.0's own cases,
this quick version decides 1,036 of 1,080 the same way and reverses 51 of the 56 that 0.4.0 reverses among
the cases both compute.

All counts share the same 50 noise windows and three directions of push. They are not independent, and
"0 of 1,583" is weaker than it looks.

## 3. The window, the smoothing and the weights

Slides down slopes of 0.25 and 0.5, over by 170 s. 1,680 cases each. The weakest far force of 0.4.0's cases, 5e11 N, is
left out here; section 8 has weaker forces. On 0.4.0's own cases, which go uphill and include it, the last row reverses 6 of 1,028 and not 0.

| Weights | Force window | Compute | Reversed | Median peak over truth, 60 / 150 s |
|---|---|---|---|---|
| 0.4.0's | 300 s from -60 s (0.4.0) | 1,262 | 81 | 0.87 / 0.98 |
| 0.4.0's | 240 s from -60 s | 1,560 | 41 | 0.86 / 0.96 |
| 0.4.0's | 210 s from -30 s | 1,565 | 9 | 0.86 / 0.96 |
| 0.4.0's | 180 s from -30 s | 1,559 | 129 | 0.87 / 0.78 |
| 0.4.0's | 120 s from -30 s | 1,483 | 883 | 0.86 / 0.58 |
| 0.4.0's, first differences | 300 s from -60 s | 1,443 | 209 | 0.85 / 0.85 |
| follow the noise | 300 s from -60 s | 1,561 | 47 | 0.83 / 0.96 |
| follow the noise | 240 s from -60 s | 1,581 | 20 | 0.84 / 0.96 |
| **follow the noise** | **210 s from -30 s** | **1,583** | **0** | 0.85 / 0.96 |

- **Zero net impulse is not at fault by itself.** It was kept in all rows. Dropping it at Taan Fiord doubles the
  peak force and leaves the momentum at its largest where the window ends, which is no slide.
- **Weights that follow the noise** are the inverse of each channel's noise covariance, plus 0.4.0's
  allowance for Earth-model error. They raise peak over noise at the 210 s window from about 12 to about
  19 near field and from 22 to 45 at Chamoli's stations. The median bearing error falls from 1.5 to 0.9 degrees.
- On slopes that flatten out or run up the far side the same method gives 0 reversed of 1,166.

**Slides that start early or late, or last long** (slope 0.5, 150 cases each), noise-following weights and the 210 s window:

| Slide | Compute | Reversed | Median peak over truth |
|---|---|---|---|
| 120 s, from 25 s before the given origin | 147 | 0 | 0.98 |
| 120 s, from 60 s after | 148 | 0 | 0.97 |
| 180 s, from 0 s | 130 | 0 | 0.97 |
| 180 s, from 40 s: ends 40 s after the window | 118 | **107** | 0.73 |
| 210 s, from 20 s before: ends 10 s after the window | 111 | 0 | 0.90 |
| 210 s, from 5 s: ends 35 s after | 87 | **38** | 0.62 |
| 240 s, from 0 s: ends 60 s after | 79 | **38** | 0.50 |

## 4. Tests for an undecided direction

On 0.4.0's window and weights, downhill slides: 81 reversed of 1,262. "Falsely refused" is the share of
the cases within 45 degrees.

| Test | Limit | Reversed caught | Falsely refused |
|---|---|---|---|
| **Slope test**: correlation of the upward force with the force against the runout | under 0 | **81** | **0 %** |
| Fit lost when the largest momentum is forced to zero | under 0.001 | 69 | 31 % |
| | under 0.002 | 81 | 62 % |
| Posterior draws that point the other way | over 5 % | 80 | 40 % |
| | over 20 % | 61 | 18 % |
| Momentum along the runout over momentum against it | under 3 | 51 | 9.5 % |
| Turn when one station is left out | over 45 degrees | 51 | 12 % |
| Peak over noise | under 8 | 68 | 48 % |
| Fit | under 0.8 | 43 | 26 % |

- **The difference in fit between the two directions says little**, because the band hardly sees what tells them apart.
  Only the slope test works, because it brings in something the records do not hold: slides go down.
- At a limit of 0 it also catches all 183 reversals of the long and late slides under the proposed settings, and falsely refuses one of them. On slopes that run up the
  far side it falsely refuses none. At 0.4 it would refuse 19 % of those.
- **It cannot see a reversal of a slide whose vertical force is badly measured or hardly there.** The synthetics have no such slide.
- Pointing the runout at the lower end of the line of force, instead of testing, reverses none of these cases. It
  is not proposed: at Lamplugh it gives the opposite of the momentum, and nothing here says which is right.

**Slides that outlast the window without being reversed** pass the slope test, and some come back at half their force.
Solving again with the 300 s window shows them. Its peak is more than 1.25 times as large in all 53 cases that are wrong by more than a factor 1.5,
and in 1.6 % of 3,174 slides that fit. All 50 false refusals are at Lamplugh's stations. Requiring that the fit gains
less than 0.012 does better on synthetics (53 of 53, 0.6 % false), but it would refuse Taan Fiord, whose fit gains
0.029 and 0.042. I knew that when I chose the first.

**All the proposed settings together** (210 s window, noise-following weights, both tests, leave-one-out floor 0.30):

| Slides | Cases | Pass 0.4.0's tests, floor 0.30 | Compute | More than 20 degrees out | Peak out by over 1.5 |
|---|---|---|---|---|---|
| End inside the window | 3,330 | 3,148 | 3,098 | 0 | 50, all 60 s pushes at the two far sets, too low |
| Outlast it by 10 to 60 s | 600 | 379 | 98 | 0 | 0 |

## 5. Taan Fiord's bearing

Full resolution, source held at the published place, one change at a time. The published bearing is 96
degrees. Each cell is the range of bearings; every single run is in `diagnosis.json`.

| Candidate | 300 s window, multiband | 300 s, LH only | 180 s window, multiband | 180 s, LH only |
|---|---|---|---|---|
| Nothing changed | 332 | 335 | 107 | 108 |
| One station turned over, 9 each | 325 to 348, once 183 | 316 to 354, once 142 | 89 to 121 | 97 to 118 |
| One station left out, 9 each | 304 to 341 | 330 to 344 | 100 to 109 | 106 to 109 |
| Verticals only (no sensor azimuth in them) | 297 | 331 | 100 | 104 |
| Azimuth at the source instead of arrival | 331 | 335 | 107 | 108 |
| Earth model: ak135f; delays of 1 and 2 s a degree; random 2 s | 331 to 336 | 328 to 338 | 106 to 109 | 107 to 112 |
| Source moved 5 km, or 500 and 2,000 m deep | 329 to 335 | 333 to 339 | 106 to 109 | 107 to 109 |
| Zero net impulse not required | 138 | 169 | 314 | 312 |
| Channels left out that are loud just before the slide | 310 | 334 | 102 | 106 |
| **Force window of 120 to 240 s** | **103 to 127** | **101 to 121** | | |

- **Excluded as the sole cause**: the polarity of any one station, any one station, the azimuths of horizontal
  sensors, the rotation convention, a point source within 5 km and 2 km depth, ak135f, and delays of that size.
  Turning over AK.LOGN moves the bearing but drops the fit from 0.50 to 0.17, so that is not it either.
- **Not excluded**: a source that is long or moves many kilometres, two stations wrong together, an Earth model that is wrong in
  more than its timing.
- **The 300 s solution points up the slope.** Its slope correlation is -0.97. Its line dips 24 degrees, which
  is what the published fall of 720 m over 1,600 m gives, and the lower end of the line is at 152 to 155 degrees.
  So the 0.4.0 report was wrong to say that this "is not such a reversal": it is one, plus a line some 55 degrees off.
- The usual warnings are silent: no posterior draw points the other way, and leaving out a station turns it by 27
  degrees at most.
- With the window and weights proposed for 0.5.0 it reads 100 and 99 degrees, and 2.7e11 and 2.4e11 N against a published 2e11.

**This is no proof.** The shorter window was tried on an event whose answer was known. What supports it
is that the synthetics choose the same window without Taan Fiord, and that five force windows and two
station sets agree. With 0.4.0's weights the direction still hangs on one station: leaving it out turns the 210 s bearing by 178 degrees. With
the new weights that is 2.

**Unexplained:**

1. **What the 300 s window fits in Taan Fiord's records.** The longer window raises the fit by 0.03 to 0.04. No synthetic
   slide that fits the shorter window gained more than 0.022. So something with a period near 300 s is there beyond ordinary noise.
   About half of that gain comes from AK.LOGN's north component, which was already 6.6 times its usual level in the
   last block before the slide, but leaving that station out does not change the answer. It may be noise,
   tilt, the fjord's water or a slow end of the slide.
2. The remaining 3 to 10 degrees.
3. **Lamplugh.** Its bearing hardly depends on the window (336 to 354 degrees), but its vertical force
   disagrees with it: slope correlations of -0.12 and -0.32. A slide of 1.6 km down over 10.5 km has little vertical
   force, so the test may be wrong there, or the bearing may be. No published bearing is in the tree. Section 8 has what speaks for the bearing.
4. Response removal tapers the records between 150 and 300 s, and the kernels are not tapered. It moves Taan Fiord by about 3 degrees in
   the short window. It was not repaired or studied further.

## 6. Margin against earthquakes

0.4.0's 191 earthquake windows, 130 of which reach an inversion. Each method takes the best of 25 places within 10 km. For 0.4.0's settings the
leave-one-out fit then agrees with the committed one to 0.002 in the median; the largest reads 0.186 instead of 0.192.

| Weights | Force window | Five largest leave-one-out fits | Peak at least 5 times the noise |
|---|---|---|---|
| 0.4.0's | 300 s | 0.186, 0.152, 0.137, 0.133, 0.129 | 54 of 130 |
| 0.4.0's | 210 s | 0.172, 0.156, 0.146, 0.139, 0.113 | 66 |
| follow the noise | 300 s | 0.191, 0.183, 0.160, 0.137, 0.124 | 93 |
| follow the noise | 210 s | 0.166, 0.138, 0.134, 0.127, 0.125 | 107 |

- **Window and weights add hardly any margin.** 0.166 against a floor of 0.20 is still thin.
- **The new weights make the amplitude test (R5) nearly useless against earthquakes**: twice as many pass it. The leave-one-out and the
  supporting-station tests have to do the work. No earthquake has five supporting stations under any method.
- **The floor is the cheap way.** Of the 2,749 downhill synthetics that compute under the proposed window and weights, a higher floor loses:

| Floor | 0.25 | 0.30 | 0.35 | 0.40 | 0.45 | 0.50 |
|---|---|---|---|---|---|---|
| Lost | 6 | 20 | 54 | 113 | 175 | 248 |
| Share | 0.2 % | 0.7 % | 2.0 % | 4.1 % | 6.4 % | 9.0 % |

  Lost cases are the noisy ones, not the wrong ones. The recorded events stand at 0.44 to 0.66. Weak forces near field (5e10 N) were not run.

IN.SHL is in none of the station sets here.

## 7. Differences in the inputs

The records were downloaded again with the commands of `docs/NEXT_WORKFLOWS.md`, section 6. The new file's
bytes differ from the ledger's for these, which hold the same request:
`pre/chamoli-2021/a.mseed`, `week/bingham-canyon-2013-1/b.mseed`, `week/taan-fiord-2015/b.mseed`,
`week/lamplugh-glacier-2016/b.mseed`, `week/virtual-39n-104w-2012/stations.xml.gz` and
`quakes/lamplugh-glacier-2016/1481208586.mseed`.
The ledger rows for them were not added, because another checkout may hold the first bytes. So `validate-ingest`
fails here, on these six files, and will in any checkout that downloads them again. They are not in git, and CI does not have them. Eleven new
Green's functions (ak135f at Taan Fiord's stations) have rows. 342 MB were downloaded in all.

**A validation event lies inside a noise week.** Mount Steele, 2015-10-12 02:01:41, is in 0.3.0's noise week before Taan Fiord.
Ten of its windows have that signal in their records. All ten were refused before an inversion. 0.4.0's held-out windows start later and
do not contain it, but its exploration used the first 33 h of that week as noise. The noise records of the new plan (items 1 to 3 of its section 4) hold one slide of the ESEC catalogue, in Austria, which stays in. **Its earthquake
ranges (item 4) hold ten more**, of which Mount La Perouse, 2014-02-16, is large. No validation event lies in them; Karrat Fjord, 2017-06-17, comes just after the last one ends. Check the list of windows against the catalogue before it is committed.

## 8. Independent review, 30 December 2026

By another AI agent, after the plan was committed. Same noise windows, same quick solver. 0.5.0 was not built and no record of the plan's section 4 was opened.
`diagnosis.json` was rebuilt from the raw rows first and came out identical.

**Equal cases.** A method that refuses more is counted on easier cases. On the same ones the gain is larger, not smaller, and the window and the weights overlap
(`equal_cases`). "Drawn" are new cases: any direction, any start from 20 s before to 30 s after the origin, as the plan draws them, at 2e11 N near field and 3e12 N far.

| Reversed | 0.4.0 | Window alone | Weights alone | Both |
|---|---|---|---|---|
| Section 3, the 1,259 cases every method computes | 79 | 7 | 16 | 0 |
| Section 3, all 1,652 inverted, before any refusal | 203 | 17 | 59 | 0 |
| 0.4.0's uphill slides, all 1,063 inverted | 177 | 23 | 44 | 8 |
| **Drawn, all 1,167 inverted** | 107 | **13** | 37 | **13** |

- **The window is the main cause, and the sign of the vertical force is not**: slides that go up gain as much.
- **"None in 1,583" does not hold on other cases.** On the drawn ones both changes together reverse 13 of 1,126 that compute, and 25 of 720 at 1e11 N near field and 5e11 N far.
  The weights remove none that the window leaves there (13 of 1,125 without them). They let more weak slides compute.
- **R6 caught every one** of the 38, and refused none of the slides that were right.
- So rule G5 of the plan will hold because of R6 and not because the window and weights are right. Its synthetics go down by construction, and R6 refuses what goes up.
  Before R6 its 1 % would be broken: 2.0 % of the drawn cases at the plan's own forces pass R1 to R5 reversed. **Report G5 before R6 as well**, and by noise window: those cases come from 9 of 50.

**R6 probably refuses Lamplugh wrongly.**

- The slide came off a north-facing ridge and ran 10 km down the glacier (Dufresne et al., doi:10.5194/egusphere-egu2020-391). M2 reads 351 and 354 degrees, and 334 to 354 whatever the window.
- "Slides go down" does not imply that R6 passes. A slide that drops in its first tenth and then runs on a 3 % slope reads -0.05 to 0.01 **without any noise**
  (`tests/unit/models/lfh/test_diagnose_v05_script.py`). Lamplugh reads -0.11 and -0.32.
- No synthetic of the plan has that shape, so G7 cannot measure it. Of the three published slides that compute, R6 refuses one, and that one is probably right.


## Files

- `diagnosis.json`: the summary. Synthetic, except `events`, `candidates_for_taan_fiord` and `earthquakes`.
- `scripts/diagnose_lfh_v05.py`: `synthetic`, `curved`, `timing`, `random`, `events`, `quakes` and `candidates`, then `summary`. The rows go to
  the git-ignored `data/interim/lfh_v05/`. About 45 minutes in all on one busy core.
