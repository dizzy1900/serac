# How fast do such flows really come down a valley?

Written on 31 December 2026 by an AI agent (Claude) from published sources, by a rule fixed before the search
(`reports/arrival_times/PLAN.md`). A second AI agent read the rows again at their sources. A third, which had no part in the work, checked rows, bands and page; its findings are worked in.
A second search the same day read sources left unread (`PLAN.md`, "Second search"; not blind, the first result was known).
A second reader and a last checker of its own, both AI agents, went over it.

> **NOT FOR PLANNING. NO PERSON HAS CHECKED THESE TIMES.** They are what happened elsewhere. This page is no forecast for any valley.

## The answer

A **band** is a range from an earliest to a latest arrival time, made from past cases. A band is **wide** when its fast end is many
times faster than its slow end, and "7 times wide" means 7 times faster.

1. **No band of arrival times can be given for any kind of flow, at any distance, also after the second search.** The rule asks for
   six valleys of one kind in one stretch of distance. The best cases have four. Only for all kinds mixed together, and only from
   60 to 100 km, does a band pass the test; it must not be used for a valley (below).
2. **There are real times beyond 25 km:** 23 places in 14 valleys, where serac had none. They are a list of cases. The second
   search added two of them.
3. **Beyond 25 km most fronts were slower than today's rule allows.** `docs/VALLEY_ALARM.md` uses 13.7 to 85 m/s, up to 25 km. Of the
   23 places, 14 were slower than 13.7 m/s, seven lie across that limit, two lie inside and none was faster than 85 m/s.
   So the rule must not be stretched beyond 25 km. After its latest time had passed, people could think the danger over while the flow was still on its way.
4. **Speed usually fell with distance, but that it always does is not shown.** In eight of nine valleys with several timed places the later
   stretch was slower than the first, typically at 0.4 times its speed. That just passes the rule fixed beforehand (p = 0.04), and it
   hangs on one choice: with a flood that was left out because of its kind of source, it does not pass (p = 0.11).
5. **The page no longer says that falls of rock and ice were the fastest kind beyond 25 km.** A debris flow found in the second
   search was about as fast at 30 km as Chamoli taken as a whole.

A front that is slow on average leaves more time. That is no promise: the next one may be faster than all of these.

## What was seen beyond 25 km

Time is from the start to the first water or debris, with the errors of the sources or, where they give none, of the plan.
Distance is printed as the source gives it. `reports/arrival_times/TABLE.md` has all 136 rows, with page numbers and sources.

**NOT FOR PLANNING. NO PERSON HAS CHECKED THESE TIMES.**

| Kind | Event | Place | Distance, km | Time, minutes | Mean speed, m/s |
|---|---|---|---|---|---|
| **Fall of rock and ice** | Chamoli 2021, India | Tapovan | 25 to 26 | 15 to 17 | 21 to 34 |
| | Seti Khola 2012, Nepal | Kharapani | 20 to 30 | 19 to 39 | 7 to 30 |
| | Parraguirre 1987, Chile | La Paloma | 27.5 | 41 to 53 | 7 to 13 |
| | Chamoli 2021 | below Joshimath | 31 | 36 to 38 | 12 to 17 |
| | Parraguirre 1987 | Los Maitenes | 41 to 46 | 95 to 107 | 5 to 9 |
| | Huascarán 1970, Peru | Huallanca | about 67 | 66 to 128 | 7 to 20 |
| | Huascarán 1970 | Mirador | about 115 | 126 to 188 | 9 to 18 |
| | Huascarán 1970 | Tablones | about 145 | 186 to 248 | 8 to 15 |
| **Glacial lake, moraine** | South Lhonak 2023, India | Chungthang | 67.5 | 132 to 153 | 7 to 9 |
| | Luggye Tsho 1994, Bhutan | Punakha | 90 to 98 | 280 to 350 | 4 to 7 |
| **Lake behind ice** | Giétro 1818, Switzerland | Martigny | 30 to 33 | 45 to 135 | 3 to 14 |
| **Landslide dam** | Baige, November 2018, China | Yebatan | 54 | 160 to 2,205 | 0.4 to 6 |
| | Mount Meager 2010, Canada | gauge near Pemberton | 61 | 320 to 370 | 2 to 4 |
| | Baige, November 2018 | Lawa | 135 | 405 to 2,450 | 0.9 to 6 |
| **Debris flow or lahar** | Paez 1994, Colombia | Belalcázar | 30.3 | 20 to 30 | 14 to 29 |
| | Mount St. Helens 1980, USA, South Fork | Camp 12 | 43 | 85 to 97 | 7 to 9 |
| | Redoubt, 23 March 2009, USA | oil terminal | 44 | 51 to 263 | 3 to 15 |
| | Ruapehu 2007, New Zealand | Strachan's Bridge | 45 | 126 to 148 | 4 to 7 |
| | Mount St. Helens 1980, South Fork | mouth of the South Fork | 52 | 98 to 118 | 7 to 9 |
| | Nevado del Ruiz 1985, Colombia | Armero | 74 | 122 to 165 | 6 to 12 |
| | Ruapehu 2007 | Colliers Bridge | 70 to 83 | 284 to 306 | 3 to 6 |
| | Mount St. Helens 1980, South Fork | Castle Rock | 84 | 243 to 303 | 4 to 6 |
| | Mount St. Helens 1980, South Fork | Longview | 103 | 443 to 483 | 3 to 4 |

The widest rows are honest. At Baige three papers let the outflow begin at four different moments, up to 33 hours apart. At Redoubt the
source cannot say for certain which of two explosions sent the flow.
Four rows need a word more. **Belalcázar:** the time comes from newspaper accounts that an agency report repeats. **Parraguirre:** the paper that gives the times cannot match both places in its simulations unless the flow stopped and started again on its way.
**Longview:** what was seen at 16:15 were floating logs and debris; the water did not rise then and turned muddy hours later. **Kharapani:** two papers give
20 and 30 km, and the 20 km seem to count from the head of the river, below the scar.

![Mean speed from the start against distance, one panel for each kind of flow](../reports/arrival_times/speed_distance.svg)

![Minutes from the start against distance, one panel for each kind of flow](../reports/arrival_times/time_distance.svg)

## Why there is no band

"n / m" means n valleys with m places. Several events or places in one valley count once.

| Kind | 5 to 25 km | 25 to 60 km | 60 to 100 km | 100 to 150 km |
|---|---|---|---|---|
| Fall of rock and ice | 4 / 4 | 3 / 5 | 1 / 1 | 1 / 2 |
| Glacial lake, moraine | 1 / 1 | none | 2 / 2 | none |
| Lake behind ice | 2 / 3 | 1 / 1 | none | none |
| Landslide dam | none | 1 / 1 | 1 / 1 | 1 / 1 |
| Debris flow or lahar | 3 / 3 | 4 / 5 | 3 / 3 | 1 / 1 |
| **Verdict for each kind** | **too few** | **too few** | **too few** | **too few** |
| All kinds together | 10 / 11 | 9 / 12 | 7 / 7 | 3 / 4 |
| Verdict | misses 2 of 10 valleys left out | 23 times wide, too wide to be of use | "wide" | too few |

- **The test.** A valley is left out, a band is made from the others, and it either holds that valley or not. For all kinds together
  up to 25 km it fails for Huascarán, which was faster than the band, and for Katla, which was slower. The first is the dangerous kind of miss.
- **One cell passes: all kinds together, 60 to 100 km.** The band is 2.2 to 16.1 m/s: 62 to 455 minutes at 60 km, 104 to 758 at 100 km.
  **Do not use it for a valley.** It mixes two glacial lakes, three lahars, one landslide dam and one fall of rock and ice, and
  whether they may be mixed could not be tested. Its ends are 7.3 times apart ("wide"). Without witnesses, or without distances of
  unstated kind, too few valleys are left.
- Up to 25 km the picture is no better. By the same rule today's four events would not make a band either.

## What the second search changed

- **No kind got a band, and no kind got a cell above four valleys.** Debris flows and lahars from 25 to 60 km went from three to four
  valleys; that cell now misses one of them and is 23 times wide.
- **Many sources stayed closed:** publishers refused or asked a browser to prove itself. The papers on Kolka 2002, Dig Tsho, Nevado
  del Ruiz and the flood of 2016 in Sindhupalchok gave no row. The table of lahar travel times of Pierson and others 2014 was opened
  and left out, because it does not say which of its times were observed and which worked out.
- **Two places beyond 25 km are new.** The one cell that passes went from six valleys, 9.7 times wide, to seven, 7.3 times.
- **Rows:** 18 were collected. Read again at their sources, 4 stood, 4 were corrected and 10 were taken out. The second reader found
  8 more in the opened sources, some of which the first search had missed; the last check read those.
- **One reading was kept twice and taken out by the last check:** 3 minutes at Yungay, worked out from when the flow was heard. While
  it stood, the fastest case had dropped out of the bands.

## Does speed fall with distance?

Only times of the same event are compared, so that fast and slow events are not mixed up. In eight valleys the later stretch was slower than the first, in one it
was faster. The one is Baige, where the time counts from water entering a dug channel, hours before the dam really broke.
The strongest case is Huascarán: about 80 m/s to Yungay, where the fall itself arrived, and about 10 m/s from there to Tablones.

**The result is fragile, so this page does not claim it as a finding.**
- The program asks that the last place be 1.5 times as far as the second. Read as 1.5 times the first, a Skaftá flood votes too: nine of
  ten (p = 0.02), and with the flood below nine of eleven (p = 0.07). The rule's word stays the same.
- The flood of the Shyok in 1929 has gauge and guard's times over more than 1,000 km. It was left out of the vote because it stands in the journal of a mountaineering club, a
  kind of source the rule does not list. That was settled after its times had been seen. It got slightly faster on its way, and with it the vote is eight of ten, p = 0.11: not shown.
- For South Lhonak and Giétro the later stretch is only 5 and 7 % slower, far less than the errors. With the shorter of the two
  distances printed for the first place, South Lhonak would vote the other way.
- One valley is a river flood of 1914, hundreds of km long, with doubtful days.

## What it can be used for, and what not

**It can**
- show that arrival times beyond 25 km exist in print, and where;
- show a model of a **past** event how far it is off at these places;
- warn against carrying a fast speed from the upper valley down to the town, or a slow one from the town up to the valley.

**It cannot**
- say when a flow will reach any place. No row and no line of the figures may be read for another valley;
- say whether a flow gets that far, or how high it stands there. A flow that stopped leaves no time, so the far rows hold only those that
  went on;
- stand for all events. Times exist where people, gauges or cameras were, so large, deadly and recent events are over-represented.

## What would change in `docs/VALLEY_ALARM.md`

**Proposed only. That table was not changed, because a person has to check it before anybody plans with it.** Its section 4 has a time band for each place, up to 25 km.

1. **Beyond 25 km the cells stay empty of a band.** The words "untested" become "tested: too few events, no band
   (`docs/ARRIVAL_TIMES.md`)".
2. **A line of cases below the table,** for falls of rock and ice only, marked as what happened elsewhere: Chamoli, 31 km, 36 to
   38 minutes; Parraguirre, 41 to 46 km, 95 to 107 minutes; Huascarán, about 67 km, 66 to 128 minutes.
3. **"Latest" gets a warning.** It is not the latest possible. For falls of rock and ice up to 25 km no row lies wholly below
   13.7 m/s, but just beyond, at La Paloma, the front was slower (with the doubt named above). The Seti flood itself, at Kharapani, may have been slower too.
4. **"Earliest" gets one, too.** The source for Yungay gives 2 to 4 minutes. With the plan's errors that is 51 to 139 m/s, so 85 m/s
   may not be the fastest.
5. **The verdicts do not change.** Where the page says that no alarm can help, nothing here gives more time that could be counted on.

## How it was made, and what is weak

- **Collecting.** In the first search four AI agents searched by region and kind, and a fifth, which coordinated, added five events. In the
  second, two agents read a list fixed beforehand. Together: 38 events in 28 valleys and
  136 rows. Most rows cannot serve in a band: they show the crest, lie beyond 150 km, or have no start or no distance.
- **Second reading.** In the first search another agent read 120 rows at the source: 66 confirmed, 52 corrected, 2 taken out. Two rows on the Seti were added
  after that and read by the last check. The second reading of the second search is counted above.
- **Neither search is complete.** The first ended at its download limit. The second went through its list; what it could not open is in
  `looked_at_without_result` in `arrivals.json`.
- **Distances are the weak point.** For 25 of the 34 rows that can serve, the source does not say whether the distance follows the river. They
  carry ±15 %, which is a judgement of the plan. A straight line would make the true speed higher.
- **Many starts are stand-ins:** an explosion, an earthquake or a slide into a lake instead of the moment the flow began.
- **Times are often rounded or remembered.** 13 of the 34 rows rest on witnesses, and 8 come from a later paper only.
- The last check of the first search opened 26 of its 41 sources, among them every one behind a row beyond 25 km then in the table above. It computed all bands with a program of its own and got the same. It found eight faults in rows or wording,
  none of which changed a verdict. What it did not open is known only from the first two readings.
- The last check of the second search opened all six new sources and computed the cells with its own program: the same verdicts, a few
  widths slightly different. It found twelve faults; they are worked in or listed in `PLAN.md`.
- The time below Joshimath comes from two satellite pictures: the paper places the front there and does not say in words that it arrived.
- The rule was not written blind: its author knew the rough speeds of some famous events from training. The plan says so.

To make it again: `uv run python scripts/arrival_times.py make`. `check` tests whether the table is well formed and sourced, not whether it is true.
Known gaps 229 to 233 and 259 to 261 in `RELEASE_STATUS.md` list what is open.
