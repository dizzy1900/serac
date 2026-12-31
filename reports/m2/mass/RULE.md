# The mass from a force history: candidates and the rule that picks one

**Written 2026-12-30 and committed before any candidate was computed on any slide of this study.** Not edited afterwards. What the
study found is in `README.md`. The code of the slides, the candidates and the rule is `scripts/study_lfh_mass.py`, committed with this file.

## 1. What had been seen

- Everything in `../PREREGISTRATION_v06.md`, `../v0.6.0/README.md` and ADR-0033: the published masses of Bingham Canyon, Taan Fiord and Lamplugh, their published falls and
  runouts, their peak forces, and the values of the two present estimators, A and B, there. So A, B and their middle (`AB`) are not blind on those three.
- `disagreement.json`: A over B at the three slides, split into factors, with the two angles and the acceleration time.
- That on earlier synthetics B on the inverted force lies 0.3 to 4.6 times its value on the true force for slides that drop first.
- The drawn slides themselves (`study_lfh_mass.py slides`): mass, length, fall, duration, friction and speed, by family. The check that the true force over the known mass gives back the path.
- **Not seen**: any candidate on any of these slides, any inversion of them, and any new candidate on a real slide. No new candidate's value there was worked out by hand either.

## 2. The slides

SYNTHETIC. A block of **known mass** runs down a drawn path under gravity and Coulomb friction. It starts and ends at rest. The force on the ground is minus the change of its momentum.

| Family | Path (tangent of the slope) |
|---|---|
| `straight` | one slope, 0.2 to 0.8; friction rises on the way |
| `drop` | 0.5 to 1.0 for the first 5 to 25 %, then 0 to 0.05 |
| `gentle_start` | 0.3 to 0.45, then 0.6 to 1.0, then 0 to 0.1 |
| `gentler` | 0.5 to 0.9, then 0.1 to 0.3 |
| `rise` | 0.4 to 0.8, then up 0.1 to 0.3 over the last 10 to 30 % |
| `curved` | `straight`, turning 30 to 100 degrees in plan |
| `steps` | steep, level, steep, level |
| `pickup` | `gentler`, and the moving mass grows 1.2 to 3 times |
| `loss` | `gentler`, and 20 to 70 % of the mass is left on the way |

- 60 to 150 s long, starting up to 30 s either side of the given origin, 0.5 to 12 km, at most 100 m/s.
- Largest 20 s mean of the force: 1e11 and 2e11 N near field, 5e11 and 3e12 N far, as in the exploration of 0.6.0. The mass follows from that.
- Two slides for each family, force, noise window (ten) and station set (five): 1,800. Seeds in the script.
- Recorded noise, solver, 210 s window and weights of the 0.6.0 plan, the quick solver of `diagnose_lfh_v05.py` at the true place. Truth: PREM with delays of 0.5 s a degree, early and late by turns, near field and in
  Utah; ak135f at Chamoli. A slide counts if it passes R1 to R5 with the R3 floor of 0.30, and R7.
- **The path that people would report** is not that of the centre of mass. The length given to the candidates is 1 to 2.5 times the true one, the fall 1 to 2 times, the duration 0.8 to 1.25 times.
- **Wrong path**: every slide again, with the length and the fall each wrong by up to another factor of 2 either way.
- The true mass is the **released** one, also where material is picked up or lost: that is what a runout model starts from.

## 3. The candidates

`F` is the peak force, `p` the largest momentum (the running sum of the force), `g` gravity. Constants are fixed here from physics and from the ranges above, not fitted.

| Name | Mass | Needs from outside |
|---|---|---|
| `constant` | F / 1.6 m/s2: one acceleration for every slide, the middle of 0.5 to 5 | nothing |
| `slope_then` | largest force along the way it moves / (g sin(slope at that time) x 0.5). The slope is the direction of the momentum | nothing |
| `energy` | p2 / (2 x 0.5 g D), D the running sum of the downward momentum until the slide is fastest. Energy of motion is half of the energy released | nothing |
| `B` | the present impulse estimator, 0.4.0's form | nothing |
| `A` | the present peak-force estimator, with fall over length | fall, length |
| `AB` | their geometric mean, what M2 publishes today | fall, length |
| `fall` | p / sqrt(2 g x fall / 3) | fall |
| `length` | the running sum of the level momentum / length | length |
| `speed` | p x duration / (2 x length) | length, duration |
| `energy_path` | `energy`, with friction from fall over length instead of a half, held between 0.2 and 0.9 | fall, length |
| `none` | no mass: only force and impulse | nothing |

A told length is divided by 1.6 and a told fall by 1.4 first, except in A, which stays as it is.

## 4. The measure

"Times off" is the estimate over the released mass, or the reverse, whichever is above 1. A case without an answer counts as infinitely far off. For a group of cases the measure is the number of times off that holds 90 % of them.
Groups are the nine families, the five station sets, and all cases with a wrong path.

## 5. The rule

1. **Eligible**, on noise windows 0 to 4 only: in every group at least 20 cases, at least 90 % within a factor 4, and a median within a factor 2. The factor 4 is the interval and the share is the bound (G9 b) of the 0.6.0 plan; the factor 2 is that of its G14.
2. **Chosen**: go through the eligible ones in the order of section 3. A later one replaces the one held only if its worst group is at least 10 % less off. So what needs less from outside wins unless the other is clearly better.
3. **Checked**, on noise windows 5 to 9: the interval is the worst group's number of times off, rounded up to the next half. It must be at most 4 and hold at least 85 % of every group. If not, `none`.
4. If nothing is eligible, `none`.
5. **Real slides**: the chosen candidate is computed once, for Bingham Canyon, Taan Fiord and Lamplugh, on the stored forces of `event_forces.json`, and reported whatever it gives. If the answer is `none`, the candidate with the smallest worst group is computed once instead and
   labelled "not adopted". No other new candidate is computed there. The outcome changes nothing above.

Reported but without a say: each candidate on the true force, which separates its own error from that of the inversion.

A fault of the code may be mended and the study run again. The README then says so and gives both results.

## 6. What I expect

- The candidates that need no path cannot know friction, and that alone is a factor of 1.6 to 2.5. I expect `energy` to be right in the middle and near a factor 4 at the edge.
- `length` is exact on the true force but for the length itself. It leans on the slowest part of the motion, which the band holds worst.
- `none` is a likely outcome.
