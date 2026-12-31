# Can M2 give a mass?

2026-12-30. **Exploratory.** Synthetic slides in noise that earlier versions had already used, and three real slides whose published masses were known. Nothing here is built into M2, and nothing here may feed M4 or M5.
Langtang 2026, Blatten 2025, the validation events and the held-out records of the 0.6.0 plan were not opened. No person has reviewed this.
**Another AI session reviewed it on the same day. Section 6 corrects several statements below; where they differ, section 6 counts.**

## In short

- **Yes, probably, if someone can say how far the slide fell.** Mass = momentum / sqrt(2 g x fall / 3). On synthetic slides of known mass it is within **a factor of 3** either way in 95 % or more of every kind of slide, also when the fall is wrong by up to another factor of 2.
- **Without a fall**, a second formula stays within about a factor of 3.5 to 4 on synthetics. It was not the one chosen, and it has not been tried on a real slide.
- **Today's mass cannot be mended by better data.** On slides that drop first, its two estimators disagree by more than a factor of 3 even on a perfect force. So the rule G14 of the 0.6.0 plan would break at nearly every slide like Lamplugh, whatever the records.
- **The owner should not run the 0.6.0 plan as it stands.** A new plan with this mass can use the same held-out records, because none has been opened. That is ADR-0034 (Proposed).
- **This is not a validated mass.** The slides are blocks on paths I drew, and three known slides are no test.

## 1. Why the two estimators disagree

Both say: mass = force / acceleration, and acceleration = g sin(slope) x (1 - friction's share), with that share between 0.2 and 0.8. So their ratio is exactly the product of two factors (`disagreement.json`):

| 0.6.0 settings, multiband / LH | Slope in A | "Slope" in B | Ratio of the slopes | Peak over mean acceleration | A over B |
|---|---|---|---|---|---|
| Bingham Canyon | 16 | 8 / 9 | 0.50 / 0.59 | 1.90 / 2.24 | 0.96 / 1.31 |
| Taan Fiord | 24 | 22 / 18 | 0.91 / 0.75 | 3.79 / 3.64 | 3.45 / 2.75 |
| Lamplugh | 9 | 34 / 32 | 3.65 / 3.50 | 2.25 / 2.90 | 8.22 / 10.13 |

**The review was half right.** The angles are as it says, but:

1. **The slope explains 3.5 to 3.7 of Lamplugh's 8 to 10.** The rest, 2.3 to 2.9, is that A sets the *peak* acceleration equal to the slope's, and B the *mean* one. One smooth push on one slope already gives pi / 2 = 1.57. At Taan Fiord this factor is the whole disagreement.
2. **Lamplugh's 32 to 34 degrees is not a slope.** B reads it from the vertical over the level force and drops the sign (`path_angle_from_force`, `src/serac/models/lfh/trajectory.py:119`). There, the vertical force on the ground points **down** while the slide still speeds up along the ice:
   the ground is braking its fall. On a slope both would point back up it. So the angle mixes two different things.

**From momentum.** The force on the ground is minus the change of momentum. On a path that bends, part of it turns the slide and does not speed it up. So the direction of the *force* is the slope only on a straight path. The direction of the *momentum* is the slope always.

**From energy.** When the slide is fastest, its energy of motion is what gravity gave less what friction took. That needs the height fallen, and no slope or shape.

| | It assumes | Right for | Wrong for |
|---|---|---|---|
| A, peak force | the peak force is made on the average slope of the whole path, and no part of it comes from a bend | one slope to the end: 0.96 to 0.98 of the true mass | steep, then level: **5 to 7 times too heavy**, and 12 to 18 times on the perfect force, whose peak at the bend the band partly hides |
| B, impulse | the force points along the slope, and the slide speeds up evenly | near the middle for many slides, because its errors partly cancel | one slope 0.6; `drop` 1.6; material picked up 1.7. 10 % are more than 3.6 times off |

### Why the interval is too narrow

- **It varies friction and nothing else.** The 5-95 % range of that share gives 0.65 to 2.2 times the middle, for every slide. A wrong slope, a bend, uneven speeding up and errors of the inversion are not in it. In a full run the bootstrap adds stations, band and smoothing, but not the shape of the path.
- **On a perfect force** B's interval holds the known mass in only 69 % of the slides. On the inverted force it is 56 %, and 71 % for A and B together (`checks.json`).
- **The 65 to 77 % of the 0.6.0 exploration did not measure this.** Its synthetics prescribed a force, so no mass was known, and it compared B on the found force with B on the true force. An error of B itself could not show. The plan's rule G9 has the same blind spot.
- Against known masses, the plan's interval (a factor 4 round the middle of A and B) holds 69 % of `drop` and 79 % of `gentle_start`.

## 2. The rule, and what it picked

`RULE.md` fixed the slides, ten candidates, "no mass", the measure and the rule. It was pushed in commit 9839893 before any candidate was run, and says what had been seen by then. 1,800 SYNTHETIC blocks of known mass on nine kinds of path, 1,435 of which M2 would let through.
The code ran once and was not changed afterwards.

**How many times off holds 90 % of the cases**, first half (noise windows 0 to 4). "Worst" is over nine kinds of slide, five station sets and the wrong path. "Cannot" means more than 10 % of a group had no usable answer.

| Candidate | Needs | `straight` | `drop` | `steps` | `pickup` | `loss` | Wrong path | Worst | Eligible |
|---|---|---|---|---|---|---|---|---|---|
| `constant`, one acceleration | | 2.6 | 4.6 | 4.2 | 3.5 | 2.7 | 4.1 | 5.6 | no |
| `slope_then`, slope of the momentum | | 3.4 | 2.4 | 2.0 | 2.0 | 2.8 | 2.7 | 3.4 | **yes** |
| `energy`, fall from the force itself | | 4.8 | 4.2 | 3.3 | 2.7 | 4.6 | 4.2 | cannot | no |
| `B`, today | | 4.0 | 3.7 | 3.5 | 3.7 | 3.1 | 3.4 | 4.0 | no |
| `A`, today | fall, length | 2.8 | 10.0 | 8.8 | 4.5 | 3.5 | 7.8 | 10.0 | no |
| `AB`, what M2 publishes | fall, length | 3.3 | 5.3 | 3.8 | 3.7 | 2.5 | 3.7 | 5.3 | no |
| **`fall`** | fall | 2.6 | 2.0 | 1.5 | 1.6 | 2.2 | 2.3 | **2.6** | **yes, chosen** |
| `length` | length | 1.8 | 3.1 | 1.9 | 2.7 | 2.0 | 2.8 | 3.2 | yes |
| `speed` | length, duration | 1.8 | 1.9 | 1.8 | 2.2 | 1.7 | 2.5 | 2.4 | yes |
| `energy_path` | fall, length | 3.7 | 6.7 | 4.2 | 4.0 | 4.7 | 5.0 | cannot | no |

- `speed` is a little better than `fall`, but by less than the 10 % the rule asks of a candidate that needs more from outside.
- **Checked on the second half** (windows 5 to 9): the factor 3 holds 95.3 to 100 % of every group. The rule asked for 85 %.
- It reads low on one slope (0.6 of the true mass) and high on `drop` (1.4).
- **Looked at afterwards**, without a say: 23 of the 1,435 solutions point backwards. `fall` is within a factor 3 for 22 of them, because it uses the size of the momentum and not its direction. The momentum itself comes back at 0.64 to 1.43 of the truth (middle 95 %).

### Why it works, and where it stops

- The mass goes with **one over the square root** of the fall and of the share of energy kept as motion. A fall wrong by a factor 2 moves the mass by 1.4.
- **There is a floor that needs no friction.** No slide can move faster than its whole fall allows, so the mass is at least 0.58 of this value, but for errors in momentum and fall. There is no such ceiling: a slide that keeps less than 4 % of its energy as motion is more than 3 times heavier.
- The 1/3 is my choice, made before the run. The friction I drew decides how well it does.
- `energy` tries to read the fall from the force as well. That needs the slowest part of the vertical motion, and at Chamoli's distances the band does not hold it.

## 3. The three real slides, once

`fall`, computed after the choice, on the forces the 0.6.0 exploration had found (quick solver, published place). Their published masses were known to me beforehand and had no part in the rule.

| | Largest momentum, N s | Mass, kg, and a factor 3 either way | Over the published centre |
|---|---|---|---|
| Bingham Canyon, multiband / LH | 2.6e12 / 3.0e12 | 4.1e10 (1.4e10 to 1.2e11) / 4.8e10 | 0.58 / 0.69 |
| Taan Fiord | 5.5e12 / 4.8e12 | 9.4e10 (3.1e10 to 2.8e11) / 8.3e10 | 0.75 / 0.66 |
| Lamplugh | 7.4e12 / 6.7e12 | 8.5e10 (2.8e10 to 2.6e11) / 7.7e10 | 0.62 / 0.56 |

- All six lie within G14's factor 2 of the published centre, and the interval holds every published mass.
- **All six are low, by about a third.** That is what `straight` and `curved` slides give too. It is not corrected: fitting the 1/3 to three known answers would be tuning.
- This is weak evidence. There are three slides, and at least the published mass of Taan Fiord was itself read from a force history. Against its field estimate of 1.8e11 kg the value is 0.52 and 0.46.
- `slope_then` was **not** computed on them, so that a later plan can still test it there unseen.

## 4. What follows

**A usable mass: a factor of 3 either way on synthetics, to be published as a factor of 4 until held-out records have confirmed it.**

What a new config would change (ADR-0034, Proposed). It needs a **new plan**, because the 0.6.0 plan is not edited:

| | 0.6.0 plan | Proposed |
|---|---|---|
| Mass | middle of A and B | `fall`: largest momentum / sqrt(2 g x (told fall / 1.4) / 3) |
| Second estimator, for G14's ratio | A against B | `slope_then`. On synthetics it agrees with `fall` within a factor 3 in 97 % |
| No fall known | a slope from the force | no mass, unless the new plan tests `slope_then` alone |
| Interval | at least a factor 4 | the same |
| Synthetics for the mass rules | prescribed forces, compared with the estimator itself | known masses as well, material picked up and lost |

- **Bounds that stay as they are**: G14, a factor 2 from the published centre and a factor 3 between two estimators; G9 (a) 0.67 to 1.5 and (b) a factor 4 in 90 % of every family; and every rule about force, noise, earthquakes, stations and the line. G9 should be asked of the **known** mass too, which is stricter.
- G14 can then hold or break on its merits. Its first half was met above. Its second half has not been looked at.
- The contract need not change: `impulse_over_velocity` names the method, and `a_eff` may be empty.
- **The fall has to come from somewhere.** A runout length or a direction is not needed. A person, an image or the relief round the place found could give it. Whether relief alone is good enough was not tested here.

**For L3.** The runout model takes a release volume as a range, and its plan can use one no narrower than a factor of about 1.3 either side (`../../runout_v2/PREREGISTRATION.md`, 2.3). So a factor 3 to 4 can narrow its cases, but not by much, and density adds its own uncertainty.
Nothing in serac turns a mass into a volume today, and the end-to-end lane stops if M2 returns one. Force and momentum alone say that a big slide happened and how it ranks among others. They cannot start a runout run without a fall.

## 5. What this cannot show

- The slides are rigid blocks with Coulomb friction, starting and ending at rest. Real ones stretch out, and their parts brake at different times, which lowers the momentum of the whole.
- I drew the paths, the friction and the errors of what people report. I had seen the three real slides before I did.
- The quick solver holds the place at the truth and has a 5 s basis. It is not `pipeline.screen`, and no bootstrap was run.
- Slides of 60 to 150 s only, up to 12 km and 100 m/s. A longer slide has momentum the band does not hold.
- The two halves use different noise windows, but the same stations, paths and kinds of slide.
- A slide that turns into a flow carries mass that this force history does not see.

## 6. Independent review, 2026-12-30

By another AI session, after the results were known. `RULE.md`, the results and sections 1 to 5 stay as written. The checks are in `scripts/review_lfh_mass.py` and `review.json`: SYNTHETIC slides, about 6 processor-minutes. No new formula was tried on a real slide.

**The arithmetic, the order of events and the choice hold. The proposal needs four changes before a plan is built on it**: a second estimator that can disagree, a fall that comes with its own interval, a wider set of slides, and a low bias that is named.

### What was confirmed

- **The numbers.** The stored inversions give `result.json` back exactly, and the choice follows from the rule as written. With another seed (720 slides, two station sets) `fall` is again 0.97 to 0.98 within a factor 3 over all cases.
- **The order.** GitHub received `RULE.md` and the script at 20:39:07. The first stored inversion file was created at 20:39:28, `result.json` at 20:43:34 and `events.json` at 20:44:03. The script did not change afterwards.
  File times cannot show a run whose files were deleted; nothing points to one.
- **The published masses did not steer the constant.** All inputs of `fall` at the three slides were on disk when the rule was written (force histories, falls, masses), and `RULE.md` does not say that. But a constant fitted to them would be between 5 and 10, not 3.
- **The test bed.** Band, 210 s window, weights, refusals and Earth-model delays are those of the 0.6.0 plan. The noise is older, the place is given instead of searched, and there is no bootstrap, as section 5 says.

### Where the 3 comes from

Energy gives p = M x sqrt(2 g x fall x k), where k is the share of the energy of the whole fall that is motion when the slide is fastest. **The square root is physics. The 3 is k = 1/3, a choice.** It was not fitted, but it was made by whoever drew the slides, after looking at their speeds and falls.
On the true force, k is 0.08 to 0.69 in the study's slides (middle 90 %), with a median of 0.26. The 1.4 that corrects the told fall is the middle of the range the told falls were drawn from, so on these slides it is right by construction.

| The value is | When | Seen on |
|---|---|---|
| too low | strong friction or drag, a mass that sets off bit by bit or spreads out, several failures one after another, material lost | `slump` 0.35 of the truth, `stages` 0.60, `spread` 0.72, `drag` 0.73 (medians, new slides) |
| too high | a steep start and then level ground, a gentle start before a steep part, a climb at the end, material picked up | `drop` 1.4 and `gentle_start` 1.15 (study), `run_up` 1.1, `pickup_more` 1.5, and 3.2 for one in twenty (new slides) |

### Corrections

1. **"95 % or more of every kind, also when the fall is wrong by up to another factor of 2" is a little too strong.** 97 % is the figure over all kinds together. By kind it is 94 % for `straight` and 93 % for `curved` in the second half, and 90 to 92 % for the two with another seed.
2. **The factor 3 depends on the slides drawn.** On seven kinds the study did not have (560 slides), it holds 99 to 100 % of `drag`, `spread`, `run_up` and `long`, 93 % of `stages`, 90 % of `pickup_more` (3 to 8 times the mass) and **61 % of `slump`**, which was drawn to be hard. A factor 4 holds 97 % or more of each.
3. **There is no floor.** "The mass is at least 0.58 of this value" is wrong in two cases. A slide that picks up material carries momentum of mass that was not released: 3 of the study's own `pickup` slides lie below the floor on the true force and true fall, and 32 of 71 `pickup_more`.
   A slide that climbs at the end was faster than its net fall allows.
4. **The proposed second estimator cannot catch an error of the first.** Both put a fixed share of the energy down to friction, so they are wrong together: the logarithms of their errors correlate at 0.73. When `fall` is more than a factor 2 off, `slope_then` still agrees with it within a factor 3 in **96 %** of cases.
   So the second half of G14 would keep its number and lose its meaning. `speed` assumes no friction (correlation 0.27) and misses such an error in 78 %. That is better and still weak, and it needs a length and a duration.
5. **The low values on the three real slides are probably a bias, and section 3 explains them too kindly.** With the published masses they kept only 0.10 to 0.19 of the energy of the fall (told fall over 1.4), against the 1/3 assumed. Three slides cannot settle it: 41 % of the study's cases are at 0.75 or below, so three in a row happen about one time in 15.
   But "that is what `straight` and `curved` slides give too" does not fit Lamplugh, which section 1 describes as a slide that drops first: 1 % of `drop` slides read as low as its 0.62. Drag, spreading and failures in stages are left out of the study, and each of them lowers the value.
   **Low is the unsafe side for a warning.** The interval should not be taken as centred.
6. **"Today's interval holds 71 %"** is for estimator B as in config 0.4.0, on the quick solver's forces, without a bootstrap. With B as in the default 0.1.0 it is 79 % on the same forces. The interval M2 publishes was not measured.

### How well is the fall known?

The mass goes with one over its square root: a fall 2, 4 or 10 times off moves the mass by 1.4, 2 or 3.2. Section 2 already includes the step from crown-to-toe to centre of mass (up to 2) and one more factor 2. That is a fall somebody has **measured or looked up**. Right after an event there is none.
M2's own places lie 2 to 10 km from the published ones in the committed runs of the three slides, so the relief round the place is not the slide's fall.

| Told fall wrong by up to, either way | Study's slides: within 3 | within 4 | within 4, worst kind | New slides: within 4 | worst kind |
|---|---|---|---|---|---|
| nothing more | 99 % | 100 % | 99 % | 99 % | 97 % |
| 2 | 98 % | 100 % | 99 % | 98 % | 89 % |
| 3 | 96 % | 99 % | 97 % | 96 % | 79 % |
| 5 | 92 % | 98 % | 94 % | 93 % | 70 % |
| 10 | 82 % | 92 % | 86 % | 88 % | 65 % |

- **A factor 4 is enough if the fall is known within about a factor 2 and the slide is neither a slump nor grows several times.** Otherwise the interval has to widen with the fall's own.
- **These slides hardly test the fall.** One fall of 800 m for every slide holds 96 % of the study's cases within a factor 3 and 98 % within 4, because the falls drawn are mostly 220 to 2,100 m. `check_lfh_mass.py` says it looks at what is left when no fall is known, but `checks.json` does not report it.
  800 m was picked after seeing the slides, and on the new ones it holds 65 % of the worst kind. So it is not a proposal, but "no fall, no mass" is not shown either.

### The lost sign

It is a real fault of `path_angle_from_force`, in every config. It reaches estimator B, and A when neither terrain nor a published fall exists. In the committed reports of the default config the vertical and the level force do not fit one downhill slope at Taan Fiord and Lamplugh, two of the three that compute.
**It needs no fix of its own.** Turning the sign round would not give a slope, because at such a moment the force has none to give. B is not much worse there (90 % within 3.7, against 3.5 elsewhere). Changing it would change the sealed default, whose masses already must not be used (gaps 24, 26 and 82). A new config should read slopes from the momentum only.

### What follows

- **Leave the 0.6.0 plan unrun: the advice holds.** On the forces already seen, its G14 fails at Lamplugh (8 to 10 against a limit of 3) and Taan Fiord (3.45). No held-out record can change that, and a run would use them up.
- **For L3 the mass is of little use for now.** The planned runout library draws 10 to 160 million cubic metres. A factor 4 either side of its middle, 40, is that whole range, before any doubt about density. A mass far from the middle can still cut off one end.
- What the new plan has to contain is listed in ADR-0034.

**Not checked**: the full pipeline, a searched place, published speeds of other slides, and whether relief can give a fall. The new slides are blocks as well, or sums of blocks, drawn by a reviewer who knew the formula.

## Files

- `RULE.md`: the candidates and the rule. `result.json`: every candidate in every group, on both halves and on the true force. `events.json`: section 3. `checks.json`: looked at after the choice. `disagreement.json`: section 1. `event_forces.json`: the six force histories.
- `scripts/lfh_mass_disagreement.py`, `scripts/study_lfh_mass.py`, `scripts/check_lfh_mass.py`. About 3 processor-minutes in all. The inversions go to the git-ignored `data/interim/lfh_mass/`.
  They need the noise records and Green's functions that earlier versions left in `data/interim/`.
- `review.json` and `scripts/review_lfh_mass.py`: section 6.
