# Measured river levels against serac's river beds: results

1 January 2027. The rules are in [`PLAN.md`](PLAN.md), written and pushed before any level was compared
with a bed. Its Amendment 2 was written **after** the first comparison had been read and says so.
AI agents (Claude) did all of this and **no person has reviewed it.** A lay summary is in
[`docs/RIVER_LEVELS.md`](../../docs/RIVER_LEVELS.md).

Nothing here is from after 25 August 2026: the latest level is of 21 August 2026. No bed, rule or limit
was changed, no bed was built, and the solver was not run.

## 1. In short

- **Free measured levels exist for this river.** 79 passes of the ICESat-2 laser and 102 days of the
  SWOT radar gave a level within 90 m (laser) or 300 m (radar) of the mapped river, at 89 of its 100
  kilometres. Every condition the plan set for evaluating R3a is met.
- **R3a, by the plan's letter: no bed passes at both grids.** `patch-breach` fails at 60 m and at 30 m.
  `lower-of-two` fails at 60 m by one place in 89 (89.9 % within 15 m; 90 % is asked) and passes at 30 m.
  Today's bed and `glo-breach` fail at both.
- **No bed is recommended.** The plan recommends only a bed that alone passes R3a at both grids, and
  Amendment 2 asks that of all three variants. `lower-of-two` meets it in one of three.
- **That outcome rests on SWOT, and the order of events matters** (section 8). The first comparison
  that was read had the laser alone, because the SWOT heights arrived later. On the laser alone the
  plan's test singles out `lower-of-two` in all three variants. SWOT was in the plan from the start,
  so the test with it is the plan's test; but the SWOT heights are the doubtful ones.
- **`patch-breach` fails in all three variants and in every sensitivity run but one** (the second
  reading together with the sanity bound, section 4). `lower-of-two` passes in most of them. So the
  levels lean towards `lower-of-two`, and the plan's test does not carry a recommendation.
- **At the place where the two beds differ most, km 12.3 to 14.2, the levels speak against
  `patch-breach`:** on three days the laser found ground 32 to 59 m below it. `lower-of-two` lies 0 to
  22 m above the same levels at 60 m, and 2 to 12 m at 30 m.
- **Several "levels" are not the river.** One is cloud, and the radar gives heights hundreds of metres
  above the gorge. The plan's filters let them through, and they are what makes `lower-of-two` fail
  at 60 m. Section 6 lists them. They were not removed from the result by the letter.
- **A level says where the water or the valley floor was. It does not say that a wall across the river
  is false.** Four of the nine barriers that the bed design lists have no level at all, and at three
  more the levels do not tell the two beds apart.

## 2. What was fetched

All without an account. Every answer has a row in `data/manifest.jsonl`; `scripts/river_levels_fetch.py`
repeats the fetch, and `scripts/river_levels_report.py` the levels and the comparison.

| Source | What | Count |
|---|---|---|
| ICESat-2, through NASA's OpenAltimetry service | passes over the corridor before 26 August 2026, listed from NASA's catalogue (version 007) | 168 |
| | ground heights (ATL08) and inland-water heights (ATL13) | both asked for all 168 passes |
| | photon windows (ATL03) where a beam crosses the river and ATL08 has ground within 2 km | 215 |
| | crossings left out before any photon was fetched: the beam has no ATL08 / no ATL08 ground within 2 km / the pass has no ATL08 | 173 / 136 / 51 |
| | crossings with a level, of them two-sided; crossings without ground | 384, 234; 23 |
| | water heights of ATL13 inside the belt, one per beam, pass and kilometre | 147 |
| SWOT, through PO.DAAC's Hydrocron service | reaches walked, of them in the corridor's box; nodes | 46, 11; 471 |
| | node heights: answered / with a height / quality good or suspect / uncertainty at most 1 m / within 300 m of the river line | 47,469 / 22,330 / 17,163 / 16,968 / 16,066 |
| | nodes and days with a kept height; stretch of river | 328 nodes, 102 days, km 20.6 to 97.9 |
| Geoid grids, PROJ's server | EGM96 whole, EGM2008 a window | 2 |
| Printed documents | documents, levels found, levels that can be placed on the river | 6, 15, 4 |

About 95 MB were fetched, of the 300 MB allowed. 378 requests got no usable answer and are `failed`
rows in the ledger: 364 to Hydrocron, nearly all made with node numbers of the wrong version of the
river database (Amendment 2), 13 to OpenAltimetry during an outage, which were asked again later and
answered, and one to PO.DAAC's feature service.

**What needs an account and was not used:** the original ICESat-2 files at NSIDC, GEDI (411 files over
the box), and SlideRule, which refused an unsigned request. They would give photons for the 360
crossings left out above and GEDI's own ground heights. OpenAltimetry is a convenience service: it does
not state the data version in its answers.

**Printed levels.** Only the Upper Trishuli-1 project's environmental papers and the list of gauging
stations of Nepal's Department of Hydrology and Meteorology gave a level with a place. No document
states its height datum or how the level was surveyed. Nothing was found for Rasuwagadhi, Trishuli 3A,
Trishuli or Devighat, no gauge zero, and no surveyed long profile. Not obtained: the final
environmental assessment of Upper Trishuli-1 (the address answers 404), the Nepal Electricity
Authority's site (the connection failed), the Rasuwagadhi annual report (40 MB, above the limit left),
and the Trishuli 3B project report of 2013, which is only on a slide-sharing site and was not opened.
One Rasuwagadhi page was changed in October 2026 and was discarded unread for that reason.

## 3. From heights to levels

- **Datum.** Laser heights are above the ellipsoid and the EGM2008 geoid height was taken away. The
  beds stand on EGM2008 (GLO-30); SRTM and AW3D30 were moved from EGM96 by minus 0.99 to plus 0.77 m
  along the river. ATL13 and SWOT heights are served above EGM2008 already.
- **The check on open ground** (`conversion_check.json`): raw GLO-30 minus ATL08 ground, on
  TanDEM-X ground under 10 degrees with canopy under 2 m and height error under 2 m: 6 points, median
  minus 0.87 m, which is inside the 2 m the plan asked. Six points are very few. With any canopy and
  any height error there are 4,819 points and the median is plus 0.21 m (spread 2.0 m); that is outside
  the plan's conditions and given for information.
- **A second check that was not planned.** On the same pass and beam, ATL13's water height lies a
  median of 1.95 m above the photon level found here (483 pairs, tenth to ninetieth percentile 0.1 to
  4.1 m). So the level found here sits a little **below** the product's water surface, which makes a
  bed look up to about 2 m higher than it is. It also shows that the two were not 50 m apart, which
  they would be with the geoid applied twice or not at all.
- **Upper bound and two-sided.** A level is the lowest ground group a beam found within 90 m of the
  mapped river. It can only be at or above the true floor, so it can show that a bed is too high. It
  can show that a bed is too low only where the beam has ground on both sides of the line without a
  gap ("two-sided"). ATL13 and SWOT heights are of water and count as two-sided.
- **Witnesses.** One pass at one kilometre of river is one witness, however many photons, beams or
  nodes it has. The photons and the ATL13 heights of one pass are one witness. Figures are over
  places (kilometres), each with the median of its witnesses.

## 4. R3a

R3a asks: median difference at most 5 m and 90 % within 15 m. The plan's conditions for evaluating it
are met in all three variants: 89 places with a two-sided witness (30 asked), 173 passes (10), 31 places
in km 6 to 45 (10), and 3, 8, 23, 15 and 40 places in the five reaches (3 each).

Each cell: median absolute difference in metres / share of places within 15 m / outcome.

| Surface | By the letter | Supported ground (B1) | B1 and sanity bound (B2) |
|---|---|---|---|
| `today_60` | 5.88 / 65.2 % / fails | 5.88 / 65.2 % / fails | 5.88 / 67.8 % / fails |
| `glo-breach_60` | 4.35 / 83.1 % / fails | 4.35 / 83.1 % / fails | 4.35 / 87.4 % / fails |
| `patch-breach_60` | 4.20 / 84.3 % / fails | 4.20 / 84.3 % / fails | 4.00 / 88.5 % / fails |
| `lower-of-two_60` | 3.50 / 89.9 % / fails | 3.50 / 89.9 % / fails | 3.40 / 94.3 % / **passes** |
| `today_30` | 4.85 / 75.3 % / fails | 4.85 / 75.3 % / fails | 4.85 / 79.3 % / fails |
| `glo-breach_30` | 4.20 / 83.1 % / fails | 4.20 / 83.1 % / fails | 3.95 / 87.4 % / fails |
| `patch-breach_30` | 4.20 / 84.3 % / fails | 4.20 / 84.3 % / fails | 3.95 / 88.5 % / fails |
| `lower-of-two_30` | 3.70 / 92.1 % / **passes** | 3.70 / 92.1 % / **passes** | 3.40 / 96.6 % / **passes** |
| raw GLO-30 | 5.17 / 82.0 % / fails | 5.17 / 82.0 % / fails | 4.45 / 86.2 % / fails |
| raw SRTM | 4.90 / 74.2 % / fails | 4.90 / 74.2 % / fails | 6.00 / 75.9 % / fails |
| raw AW3D30 | 2.38 / 92.1 % / **passes** | 2.38 / 92.1 % / **passes** | 2.30 / 96.6 % / **passes** |

**The first column is R3a.** The other two are Amendment 2, written after the first comparison, and are
not blind. B2 leaves out levels more than 100 m from all three raw elevation sources, so it uses the
very sources the beds are made of; it drops 2 places.

The raw sources are at 30 m. That raw AW3D30 passes and `lower-of-two` follows it is one finding, not
two: `lower-of-two` takes AW3D30's ground wherever it is the lower.

**Sensitivity runs, by the letter's points. None of these is R3a.**

| Surface | Without places at river works (84 places) | ICESat-2 only (66) | SWOT only (72) | Second reading (89) | Witnesses over 15 m too high | Two-sided witnesses over 15 m too low |
|---|---|---|---|---|---|---|
| `today_60` | 5.99 / 61.9 % / fails | 7.35 / 63.6 % / fails | 3.42 / 73.6 % / `null` | 3.40 / 73.0 % / fails | 759 | 558 |
| `glo-breach_60` | 5.16 / 76.2 % / fails | 4.15 / 80.3 % / fails | 4.00 / 88.9 % / `null` | 2.70 / 86.5 % / fails | 203 | 665 |
| `patch-breach_60` | 4.84 / 77.4 % / fails | 3.88 / 81.8 % / fails | 4.00 / 88.9 % / `null` | 2.70 / 87.6 % / fails | 200 | 665 |
| `lower-of-two_60` | 4.00 / 83.3 % / fails | 3.15 / 92.4 % / passes | 3.42 / 93.1 % / `null` | 2.40 / 92.1 % / passes | 37 | 680 |
| `today_30` | 5.25 / 71.4 % / fails | 5.11 / 74.2 % / fails | 3.56 / 80.6 % / `null` | 3.00 / 76.4 % / fails | 501 | 627 |
| `glo-breach_30` | 5.10 / 76.2 % / fails | 4.22 / 81.8 % / fails | 4.08 / 88.9 % / `null` | 2.85 / 85.4 % / fails | 190 | 660 |
| `patch-breach_30` | 5.10 / 77.4 % / fails | 4.03 / 83.3 % / fails | 4.18 / 88.9 % / `null` | 2.90 / 86.5 % / fails | 188 | 671 |
| `lower-of-two_30` | 4.15 / 85.7 % / fails | 3.20 / 95.5 % / passes | 3.73 / 93.1 % / `null` | 2.58 / 93.3 % / passes | 24 | 685 |
| raw GLO-30 | 5.62 / 76.2 % / fails | 3.92 / 83.3 % / fails | 4.14 / 87.5 % / `null` | 3.05 / 87.6 % / fails | 234 | 667 |
| raw SRTM | 4.83 / 69.0 % / fails | 6.88 / 68.2 % / fails | 3.90 / 84.7 % / `null` | 2.30 / 87.6 % / fails | 395 | 538 |
| raw AW3D30 | 2.66 / 85.7 % / fails | 3.10 / 95.5 % / passes | 1.75 / 94.4 % / `null` | 0.55 / 94.4 % / passes | 25 | 589 |

- *Without places at river works:* a dam pond is water above the bed, so these places are left out.
  Every surface fails.
- *SWOT only* is `null` because SWOT has no level above km 20.6, and the plan asks for three places in
  every reach.
- *Second reading:* the bed may take any value it has within 90 m up or down the river of the level
  (plus half a step of 60 m), which allows for a level that is placed a little off along the river.
- With the sanity bound (B2) the same runs give, for `patch-breach` and `lower-of-two` at 60 / 30 m:
  without places at works 82.7 / 82.7 % (fails) and 91.4 / 93.8 % (passes); ICESat-2 only 83.3 / 84.8 %
  (fails) and 93.9 / 97.0 % (passes); second reading 92.0 / 90.8 % (**passes**) and 96.6 / 97.7 %
  (passes). The second reading with B2 is the one run in which `patch-breach` passes.
- *The last two columns count witnesses, not places.* Most of the "too low" ones are SWOT heights far
  above the river (section 6).

## 5. The deciding places

The verdicts are the same in all three variants. A witness at a place is made only of the points
inside it. "Speaks against" needs two passes on different days
that miss the same way and no two-sided witness within 15 m. "Favours" needs two days on which one bed
is within 15 m and the other is not. Numbers are bed minus level; plus means the bed is higher.

| Place | Witness days, two-sided witnesses | `patch-breach` | `lower-of-two` | Says |
|---|---|---|---|---|
| km 12.3 to 14.2 | 3 days, 4 (laser) | +32 to +59 m at 60 m, +33 to +68 m at 30 m | 0 to +22 m at 60 m, +2 to +12 m at 30 m | **A level exists and speaks against `patch-breach`, `glo-breach` and today's bed: too high.** It favours `lower-of-two` over `patch-breach` at 30 m (3 days); at 60 m only on 1 day, because `lower-of-two` is itself 17 to 22 m high on the others. **The levels lie only at km 13.56 to 13.68 and km 14.03 to 14.17, and all three days are the same ground track.** Between km 12.3 and 13.5 there is no level |
| km 17.1 to 18.3, Rasuwagadhi | 2 days, 0 | both about 52 and 62 m below a one-sided level | the same | **A level exists and settles nothing.** Both beams found ground 86 m to the side of the line, which bounds the river from above only. The beds differ by under 1 m here |
| km 21.9 to 23.2 | 2 days, 2 (laser) | two-sided levels within 3 m; one-sided ones 6 m and 42 m above the bed | the same | **A level exists and settles nothing between the two,** which agree here. It speaks against `glo-breach` and today's bed (18 to 34 m too high) |
| km 50.7 to 51.3 | 44 days, 77 (SWOT, 1 laser one-sided) | median 11 m below the radar's water | the same | **A level exists and settles nothing.** The beds differ by under 1 m |
| barrier at km 5.7 | 0 | | | **There is none** |
| barrier at km 11.1 | 0 | | | **There is none** |
| barrier at km 11.9 | 2 days, 2 (laser) | +24 to +38 m at 60 m, +21 to +31 m at 30 m | +2 to +12 m at both | **A level exists, speaks against `patch-breach`, `glo-breach` and today's bed, and favours `lower-of-two`** at both grids (2 days, the same ground track) |
| barrier at km 15.2 | 0 | | | **There is none** |
| barrier at km 24.3 | 0 | | | **There is none** |
| barrier at km 35.1 | 50 days, 94 (SWOT, 2 laser days) | +9 to +12 m (laser), median +8.5 m (SWOT) | identical | **A level exists and settles nothing** between the two: the beds are the same here. It speaks against today's bed |
| barrier at km 36.3 | 55 days, 55 (SWOT) | median +8.4 m | identical | **A level exists and settles nothing** between the two. It speaks against today's bed |
| barrier at km 38.8 | 56 days, 83 (SWOT) | median +16 m | median +7 m | **A level exists and settles nothing: the witnesses disagree.** On 36 days `lower-of-two` is within 15 m where `patch-breach` is not, and on 5 days (6 at 30 m) it is the other way, so by the rule each is "favoured" over the other |
| barrier at km 42.3 | 29 days, 29 (SWOT) | median +25 m | median +6 m | **A level exists, speaks against `patch-breach` and `glo-breach` (too high on 22 days, no witness within 15 m), and favours `lower-of-two`** (22 days). It rests on SWOT alone, and on 7 days the radar is more than 15 m above both beds |

The basin beside the river at km 14.8 was not judged: it is off the river line, and no level was looked
for there.

What "speaks against `patch-breach`: too high" means at km 12.3 to 14.2 and km 11.9: a laser found
ground tens of metres below that bed's floor, on several days, at the mapped river. A bed that is too
high there holds water back that the real valley lets through. It does not prove that `lower-of-two`
is right there: at 60 m that bed is also above the levels, by up to 22 m.

One level in the first place deserves a word. At km 14.03 a beam found its lowest ground 98 m **above**
`lower-of-two`, 89 m to the side of the line. It is one-sided, so it bounds the river from above and
cannot speak against a bed for being low.

**Printed levels** (limit 20 m, because no datum is stated; never part of R3a):

| Level | Where | Against the beds |
|---|---|---|
| Upper Trishuli-1 pond, normal operating level 1,255.0 m, and intake 1,247.0 m (upper bounds on the bed) | km 37.4 to 38.4 | every conditioned bed has floor from 1,244 m up in that stretch, so none is shown too high. Today's bed starts at 1,264 m: 9 and 17 m above, inside the 20 m |
| Upper Trishuli-1 tailrace outlet, 910.0 m | km 48.0 to 49.5 | all beds have this level within their floor range there |
| Betrawati gauging station, listed at 600 m | km 61.7 to 63.7 | shown, not judged: the list does not call it the gauge's zero |

None is at a deciding place and none tells the two beds apart. Eleven further levels (Trishuli 3B and
others) have no position that could be placed on the river and are only listed in `printed_levels.json`.

## 6. What is wrong with the levels

- **Cloud.** At km 3.6 a two-sided "level" of 6 September 2022 lies about 740 m above every bed and
  source. The test on supported ground (B1) does not remove the place, because a second group beside it
  supports it. That place fails for every surface.
- **Chance groups.** Three one-sided levels at km 37.9, 62.3 and 77.5 lie 390 to 470 m below all
  sources, one at 8 m above sea level. 40 of 384 crossings have a lowest piece with no ground near it.
  B1 removes two of the three; the one at km 37.9 has a second group 2 m from it and stays. Being
  one-sided and below the beds, none of the three counts against any bed.
- **SWOT in the gorge.** The radar's heights scatter upward by hundreds of metres: at single nodes
  between km 92.5 and 96 the lowest height is 406 to 415 m, close to every bed, and the highest 443 to
  754 m. Above km 29 single heights lie over 300 m above the river. The plan's filter (quality "good" or
  "suspect", stated uncertainty at most 1 m) lets them pass. In a narrow valley the radar can take the
  echo of a slope for the river; that explanation was **not checked** here. The places at km 20, 27, 28,
  and 94 miss every surface, raw sources included, by 64 to 374 m, always with the level above. At
  km 93 the level is 13 to 19 m above every surface.
- **So the failure of `lower-of-two` at 60 m by the letter rests on such places.** Of its 9 places
  beyond 15 m, five (km 3, 20, 27, 28, 94) miss every surface alike by 64 m or more, and km 93 by
  13 to 19 m, all with the level above. The other three are km 7 (48 m below one level), km 9 and
  km 13 (16 and 17 m above). `patch-breach` misses the same nine, km 13 by 34 m, and five more:
  km 11, 14, 39, 42 and 43, where it is 20 to 64 m above the levels.
- **More of the same kind.** At km 1.1 a two-sided laser level of 29 November 2025, made of 3 photons,
  lies 112 to 150 m below every surface; only B2 drops it. In every laser level the number of photons
  asked for was 3 or 4, so the noise test of Amendment 1 hardly binds.
- **A pond.** The ATL13 water height at km 16.55 is 26 to 29 m above the conditioned beds. It lies at
  the Rasuwagadhi dam and is most likely the pond; it is marked as at river works.
- **Sound levels among the misses.** Of the nine places where `lower-of-two` misses at 60 m, km 9 and
  km 13 are ordinary two-sided laser levels, 16 and 17 m below the bed. It fails by one place, so each
  of the nine is enough to make it fail.
- **One river line for all.** Levels are placed on the OpenStreetMap river line. Where the line is
  off, a beam can miss the channel. The second reading allows 90 m along the river, not across.
- **Dependence.** GLO-30 and AW3D30 were each adjusted to older laser heights when they were made. That
  is said from memory of their descriptions and was not looked up here. ICESat-2 and SWOT flew after
  all three sources and are not part of them.
- **Height of water, not of bed.** ATL13 and SWOT measure the water surface, and the laser level is
  the lowest ground or water it saw. The bed is below by the depth of the water, which is not known.
  Against a limit of 15 m this is small outside the ponds.

## 7. What a second agent found

One fresh AI agent was given the plan, the diff and the rules, and was asked to refute this. It
recomputed every R3a figure and every verdict from `comparison.csv` and found them to match. It checked
the height conversion, the signs, the grouping into witnesses and the date limit and found them sound.
It did not re-derive levels from photons and could not check the bed profiles. What it found wrong, and
what was done:

- The order of events was not told, and the laser-only outcome was not stated. Now in sections 1 and 8.
- The second reading was described as 300 m; the code and the plan use 90 m. Corrected.
- A witness at a deciding place took the median over its whole kilometre. It now uses only the points
  inside the place. The barrier at km 42.3 changed from "settles nothing" to "speaks against
  `patch-breach`", and today's bed is spoken against at km 35.1 and 36.3.
- "Favours" was not reported at the barriers at km 38.8 and 42.3. Now in the table.
- The rule that all three variants must agree was only in the text. It is now in the code, in
  `results.json` and in a test.
- The place "km 12.3 to 14.2" has levels in two short stretches from one ground track. Now said.
- "Fails only because of measurements that are not the river" was too strong. Reworded.
- Bad levels at km 1.1 and a pond height at km 16.55 were not listed. Now in section 6.

## 8. The order in which things were done

1. The plan and Amendment 1 were pushed. No level had been compared with a bed.
2. Laser photons, ATL08 and ATL13 were fetched, and the conversion check was run. SWOT was asked for
   with node numbers that turned out to belong to another version of the river database, and gave nothing.
3. **The first comparison was run and read with the laser alone** (photons and ATL13: 531 points, 66
   places). R3a by the letter: `patch-breach` failed at both grids, `lower-of-two` passed at both, and
   the plan's test named `lower-of-two`.
4. Single levels were looked at, and the cloud and the chance groups were seen. Amendment 2 was written
   and pushed. It says that it is not blind.
5. The SWOT heights arrived (16,066 kept). With them, by the letter, `lower-of-two` fails at 60 m by
   one place, and the plan's test names no bed.
6. The second agent's findings were worked in.

So the result by the letter is not the first result that was seen, and the change between the two came
from data that were planned from the start and turned out to be poor in this gorge. Without SWOT, in
all three variants, the plan's test still names `lower-of-two` (`results.json`,
`not_the_plans_test_without_swot`). **No bed is recommended, because the plan's test includes SWOT.**
The owner may weigh that differently.

## 9. What was not done, and what is not verified

- Not verified by a person: everything.
- Not done: photons for 360 crossings without ATL08 ground near by; GEDI; the original ICESat-2 files.
  All need an Earthdata account.
- Not checked: that each SWOT node belongs to the main river and not to a tributary at a confluence
  (they lie within 300 m of the line, four in five within 35 m); why SWOT scatters upward.
- Not checked: the beds used here against the committed hashes of `reports/runout_bed/l11.json`. They
  were built with the same code and the same inputs as the L11 report (`runout_bed_l11.bed_spec`).
- The licence of SWOT's river product is not stated in NASA's catalogue record, which is what the
  ledger says. `levels.csv` holds heights derived from it.
- `levels.csv` and `comparison.csv` hold every point: where it lies, its level, and how far off each
  surface is. `results.json` holds every figure above.

Credit: `lower-of-two` and the AW3D30 column use ALOS World 3D-30m (AW3D30) v3.2, original data
provided by JAXA. ICESat-2 data: NASA, through the National Snow and Ice Data Center and OpenAltimetry.
SWOT data: NASA and CNES, through PO.DAAC.
