# Which test tells a slide that is read backwards?

2026-12-30. **Exploratory.** Everything here was looked at before `../PREREGISTRATION_v06.md` was written, on noise and events that earlier versions had
already used. It is the reason for that plan and no test of it. Config 0.6.0 is not built, and nothing here may feed M4 or M5.

Langtang 2026, Blatten 2025, the ten validation events and the held-out records of the plan were not opened. The four development events are not blind. No person has reviewed this.

## In short

- **No test tried is good enough to give a direction.** Nine were compared on slides made to break them. The rule for choosing one was committed before any was run (commit 9440720).
- **The tests that follow from the physics are right about true slides and miss 31 to 64 % of the reversed solutions**, and 45 to 75 % under 0.4.0's settings. They need the slow part of the motion, which the
  20 to 150 s band hardly holds. The old test uses what the band does hold, and is wrong about a slide that drops and then runs level.
- **Lamplugh slid north, by published sources.** M2's 351 and 354 degrees agree with that. The old slope test would have refused it wrongly.
- **Force survives without a direction test, mass does not quite.** No synthetic force comes back more than 1.5 times too large. Slides that drop first can read 0.4 of the true
  peak, and their mass can be wrong by a factor 4.

## 1. Lamplugh's direction, from sources

Each DOI was resolved through Crossref on 2026-12-30.

| Source | What it says |
|---|---|
| Luo, Fan and Fialko 2023, doi:10.1029/2022JF006903, sections 3.2 and 4.1 (authors' PDF, sha256 `73950a7ef5a0918364aadbc2dd34860444e3c6ef6d69f2299c97564c3e3aaadc`) | "The landslide primarily slid toward north as suggested by the horizontal accelerations (Figure 6a), consistent with satellite imagery". Peak force 2.55e11 N and 1.34e11 kg, from a force inversion of its own in the 20-70 s band. "two downward acceleration stages" |
| ESEC event 81, `data/fixtures/esec/esec_events_2026-09-03.xml` | Crown at 58.73174 N, 136.89472 W, tip at 58.82433 N, 136.88114 W: **4 degrees over 10.4 km** (computed here) |
| Dufresne et al. 2020, doi:10.5194/egusphere-egu2020-391, abstract | "a north-facing bedrock ridge"; 10 km down the glacier in two stages, the second "essentially aseismic at long periods" |
| Dufresne et al. 2019, doi:10.1007/s10346-019-01225-4; Toney and Allstadt 2021, doi:10.1785/0220210004 | Both treat the event's force history. Only the abstracts were readable here. They give no direction |

So the demand that Lamplugh computes is a fair one, and a test that refuses it for pointing uphill is wrong. M2's bearing is 10 to 13 degrees from the ESEC line.

## 2. The physics, and the candidates

The force on the ground is minus the mass times its acceleration. Its running sum is minus the momentum. A slide starts at rest, ends at rest and ends lower, so on a path that never
climbs the vertical momentum points down **at every moment**. Nothing of the kind holds for the force: a mass that falls and then runs out on a glacier is braking its fall while
it still speeds up along the ice. R6 of 0.5.0 compares forces, and is right only on one constant slope.

| Candidate | What it asks |
|---|---|
| `force` | 0.5.0's R6: does the upward force go with the force against the runout? |
| `velocity` | does the mass fall while it goes out? The same comparison between momenta |
| `drop` | does it end lower than it started? Vertical force only |
| `fastest` | is it falling when it moves fastest? |
| `early` | has it dropped by then? |
| `early_force` | `force`, up to that moment only |
| `drop_and_out` | `drop`, and does it end up along its runout? |
| `either`, `both` | `force` or `velocity`; `force` and `velocity` |

The limit is 0 for all, so no size was tuned. The rule for choosing is in the docstring of `scripts/diagnose_lfh_v06.py`.

## 3. The slides

SYNTHETIC forces in recorded noise: the ten noise windows of each of the five station sets of 0.4.0, and the quick solver of `scripts/diagnose_lfh_v05.py`. Direction, start (30 s either side of the given
origin), slope and shape are drawn. 60 to 150 s, at 1e11 and 2e11 N near field and 5e11 and 3e12 N far. 2,000 cases, of which 1,782 were inverted and 1,517 compute.

| Family | Path |
|---|---|
| `straight` | one slope, tangent 0.1 to 0.8 |
| `drop` | 0.5 to 1.0 for the first 5 to 25 % of the way, then 0 to 0.05 |
| `gentler` | 0.5 to 0.9, then 0.1 to 0.3 |
| `curved` | one slope, turning 30 to 100 degrees in plan |
| `rise` | 0.4 to 0.8, then up 0.1 to 0.3 over the last 10 to 30 % |

## 4. How the candidates did

210 s window and noise-following weights; in brackets 0.4.0's settings, which reverse more. "Right" is within 45 degrees.

| Test | Positive on every true path that never climbs | Reversed cases caught, of 36 (55) | Right cases refused, of 1,475 | Of those, slides that drop first, of 263 |
|---|---|---|---|---|
| `force` (old) | **no**, down to -0.15 | 36 (46) | 104, 7.0 % | 102 |
| `velocity` | yes | 25 (30) | 60, 4.1 % | 45 |
| `drop` | yes | 13 (14) | 97, 6.6 % | 43 |
| `fastest` | yes, down to 0.002 | 22 (26) | 95, 6.4 % | 82 |
| `early` | yes | 13 (14) | 45, 3.0 % | 24 |
| `early_force` | **no** | 35 (48) | 128, 8.7 % | 125 |
| `drop_and_out` | yes | 13 (14) | 121, 8.2 % | 47 |
| `either` | yes | 25 (28) | 38, 2.6 % | 37 |
| `both` | **no** | 36 (48) | 126, 8.5 % | 110 |

- **None meets the rule**, which asked for 95 % of the reversals under both settings. So none is adopted.
- **This is not bad luck.** A reversal is a slow cycle added to the level motion. It can turn that motion around and leave the drop as it was. The momentum tests then
  see a mass that falls while it goes out, and pass it. The `force` test sees the reversal only because the faster part of both forces keeps its relation, and that relation is
  known only if the slope is.
- **The old test is not safe as a refusal either.** It refuses 39 % of the right slides that drop first. Under 0.4.0's settings it misses 9 of 55 reversals.
- Slides that outlast the window: 23 of 48 that compute are reversed. `force`, `velocity`, `fastest`, `early` and `either` catch all 23, `drop` 18. R7 leaves 2.

**A fault of the check, found and corrected.** The candidates were first read on the true forces every 5 s, which is too coarse for a drop of a few seconds, and `drop` came out negative on
paths that only go down. Every second it is positive, as it must be. The inverted forces have a 5 s basis and were not affected.

## 5. The 13 reversed cases of the review

They were solved again with one thing changed at a time (`the_13_cases_of_the_review`). They have two causes.

| | Seven at Chamoli's stations | Six at Lamplugh's stations |
|---|---|---|
| What they are | all one shape: 60 s long, a push of 20 s and a weak brake, starting 3 to 6 s before the origin, at 3e12 N | three shapes, all in noise window 7, at 2e11 N |
| Without noise in the data | 6 of 7 stay reversed | none does |
| Same force in the other nine noise windows | mostly reversed too | right in every one |
| Truth in the kernels' own Earth model | **all seven right** | (it is already) |
| Start moved by 5 or 10 s | all right | 23 of 24 stay reversed |
| **Cause** | **an Earth model that is a few seconds off, on a push at the edge of the band** | **one disturbed noise window** |

- What catches them: `force` all 13. `velocity` and `either` 11, `drop` 9, R7 5. The new R3 floor catches none.
- So **a bound that counts noise windows covers only the second cause.** The first depends on how wrong the Earth model is, and on Langtang's paths it is more wrong than here (gap 90).
- The 13 cases come from 5 of the 50 noise windows. With the weaker forces of 0.5.0's plan it was 9, as the review says, and with all forces run it is 12. In the new cases of section 3 it is 14 of 50, and 10 of 50
  after R7 and the higher floor.

## 6. Force and mass without a direction

Without a slope test nothing refuses a reversed solution. What the plan's R1 to R5 and R7 let through, 1,442 cases of section 3:

| | Force over truth (middle 95 %) | Under 0.4 | Over 1.5 | Impulse mass over that of the true force (middle 95 %) | Off by more than a factor 4 |
|---|---|---|---|---|---|
| `straight` | 0.72 to 1.10 | 0 | 0 | 0.54 to 1.48 | 0 |
| `gentler` | 0.67 to 1.13 | 0 | 0 | 0.32 to 2.65 | 2 % |
| `curved` | 0.75 to 1.09 | 0 | 0 | 0.59 to 1.75 | 0 |
| `drop` | 0.44 to 1.00 | 2 % | 0 | 0.30 to 4.56 | 8 % |
| `rise` | 0.37 to 1.00 | 8 % | 0 | 0.26 to 2.95 | 3 % |
| the 21 reversed ones | 0.38 to 0.94 | | 0 | 0.13 to 1.47 | |

- **The force is a lower bound.** A drop that takes a few seconds is shorter than the band's 20 s, and the peak it makes is lost (as gap 102 says of short pushes). Nothing in the result shows it.
- **The mass interval of today is too narrow.** The estimator's own 5-95 % interval holds the value of the true force in 65 % of the `drop` cases and 77 % of `gentler` and `rise`.
  It assumes one constant slope, the same mistake as the slope test.
- **The line the slide ran along is well measured, only its sense is not**: 18 of 1,442 are more than 20 degrees off it.
- R7 refuses 39 of 1,481 right-length slides, 31 of them at Lamplugh's stations.

## 7. The development events

Run once, after the choice in section 4 was committed (commit 5dcce32). Quick solver, published place, 210 s window. Their answers were known.

| | Peak force, N | In the 20-70 s band | Bearing | `force` | `velocity` | Mass over published centre | Estimator A over B (limit 3) |
|---|---|---|---|---|---|---|---|
| Bingham Canyon, multiband / LH | 1.4e11 / 1.8e11 | 0.9e11 / 1.2e11 | 211 / 189 | 0.81 / 0.75 | 0.84 / 0.94 | 1.46 / 1.64 | 0.96 / 1.31 |
| Taan Fiord | 2.7e11 / 2.4e11 | 1.3e11 / 1.1e11 | 100 / 99 | 0.59 / 0.60 | 0.79 / 0.62 | 0.58 / 0.57 | **3.45** / 2.75 |
| Lamplugh | 4.9e11 / 5.7e11 | 3.0e11 / 3.6e11 | 351 / 354 | -0.11 / -0.32 | 0.70 / 0.42 | 1.66 / 1.74 | **8.22 / 10.13** |

- Chamoli refuses.
- Without a direction test, **all three published slides compute**.
- **`velocity` and `either` would let Lamplugh through.** They were not adopted all the same: they miss too many reversals, and that was settled before this table existed.
- **Lamplugh's force is 1.9 and 2.2 times the published 2.55e11 N.** Most of that is the band: filtered to the 20-70 s of Luo et al. it is 1.2 and 1.4 times.
- **Lamplugh's two mass estimators differ by a factor of 8 to 10.** One takes the average slope of the whole path (9 degrees), the other the slope where the force is largest (32 to 34). For a slide that drops
  first neither is right. Their middle still lies within a factor 2 of the published mass.

## 8. What this cannot show

- The quick solver holds the place fixed and has a 5 s basis. It is not `pipeline.screen`.
- The cases share 50 noise windows and five sets of paths. They are not independent.
- The near-field truth uses the kernels' own Earth model, which section 5 shows to be kind.
- The families were made up to break the tests. How common such slides are is not known.

## 9. Independent review of this page and of the plan

30 December 2026, by another AI agent. No person has reviewed it. Nothing held out was opened, and no case was solved again.

- **The rule came before the runs.** It is in commit 9440720 at 16:57:55. The first file of results was created at 16:58:10, and the first of the recorded events at 17:09:14, after the commit of the comparison (5dcce32, 17:09:11). The rule and the candidates did not
  change between the two commits. What did change is how the candidates are read on the true forces (section 4), and that cannot have changed the outcome: every candidate fails on the reversals it misses under 0.4.0's settings, whatever its reading there.
- **The numbers of sections 4, 6 and 7 follow from `diagnosis.json`.** One was too mild and is corrected: the tests that follow from the physics miss up to 64 % of the reversed solutions, not 60 %.
- **No bound of the plan that 0.4.0 had is looser.** Two demands of 0.4.0 are gone: F5 and the bearing in F10. The plan says so. Rule G17 asks for the line of the slide instead, but **it does not decide on acceptance**, so nothing about direction does.
- **One gap in the plan is closed** by its amendment 2: G8 did not say what follows if fewer than 100 cases can be measured. It is broken then.
- **The advice to mend the mass first is sound.** G14 is about three slides whose records are not held out. The two estimators already disagreed at Lamplugh under 0.4.0 (a factor of 4.4, limit 3), and by 8 to 10 with the new window and weights. The plan cannot be accepted
  while that stands, and running it uses up records that a better plan would need. If the owner wants it run all the same, G14 can be tried first on the three known slides, at under one core-hour and without opening anything held out.

## Files

- `diagnosis.json`: the summary, with every candidate by family and station set.
- `scripts/diagnose_lfh_v06.py`: `drawn`, `review`, `explain`, `events`, then `summary`. The rows go to the git-ignored `data/interim/lfh_v06/`. About 8 processor-minutes in all.
