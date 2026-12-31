# Plan: how fast such flows really come down a valley

Written on 31 December 2026 by an AI agent (Claude), and committed before any event was looked up for this
study. **No person has reviewed it.** What is changed after the search has begun is listed in the last section,
with the reason, and nothing above it is edited silently.

**What the author knew when writing.** Everything in `docs/VALLEY_ALARM.md` and `reports/runout_benchmark/baselines.md`:
the four arrivals at Chamoli and Blatten, the mean speeds of four events (13.7 to 85 m/s) and the times of the Seti flood
of 2012. The author is a language model and has read about other well-known events (Nevado del Ruiz 1985,
Mount St. Helens 1980, Huascarán 1970, Yigong 2000, South Lhonak 2023) in training. So the plan is not blind to
the rough size of the answer. No speed was computed and no table was drawn up before the limits below were set.

## 1. The question

How long after its start does such a flow reach a place `x` km down the river, for `x` from 5 to 150 km?
Today's rule in `docs/VALLEY_ALARM.md` divides the distance by 13.7 and by 85 m/s, and stops at 25 km.

## 2. Which events count

Real events that ran at least 5 km along a valley. Each has exactly one kind, chosen by **where its water or its
moving mass came from**, and the kinds are never mixed in a band for a kind.

| Kind | What it is |
|---|---|
| `rock_ice` | a fall of rock, ice or both that itself became a debris flow or flood |
| `lake_moraine` | outburst of a glacial lake held by a moraine or by rock, whatever set it off |
| `lake_ice` | outburst of a lake held by ice, or of water under a glacier |
| `landslide_dam` | break of a lake held by a landslide, with or without a channel dug by people |
| `debris_flow_lahar` | large debris flow from rain or a slope, and lahar |

A chain of two kinds (a fall that dams a river, which breaks days later) is two events, each with its own start.
A flow that turns from one form into another on its way stays one event.

**Out:** failures of built dams; laboratory and field experiments; **anything modelled**; the Langtang event of 26 August
2026, and every event whose path uses the rivers of that valley (Langtang Khola, Lhende Khola, the Bhote Koshi of
Rasuwa, Trishuli), whatever its year. A paper on another event that also reports on Langtang is used for the other
event only, and that part is not written down.

## 3. What an arrival is

Each row says **what** arrived and **how it was seen**.

- `front`: the first water or debris that belongs to the flow, or the first rise at a gauge. Plain words such as
  "reached", "arrived", "struck" or "destroyed the bridge at" count as front.
- `crest`: the highest level or the peak discharge.
- `unclear`: the source can be read either way.
- Seen by: `seismic`, `gauge`, `wire_or_sensor`, `video_clock`, `witness`, `official_log` (a police, radio, dam or railway log),
  `failure_time` (a power line, a station or a telephone that went dead), `not_stated`.

Only `front` enters a band. `crest` and `unclear` stand in the table, and the crest is compared with the front where
one event has both. A time that comes out of a model, or a "travel time" whose origin the source does not say was
observed, is left out. A peak speed, or a speed at one place, is not an arrival.

## 4. Start: when and where

- `rock_ice`: the moment the mass began to move; the place is the scar. The seismic start is used if there is one.
- The lakes and the dams: the moment the outflow that became the flood began; the place is the dam or the ice margin.
  If the source gives only the start of overtopping, or only the peak outflow, the row says so (`start_basis`).
- `debris_flow_lahar`: the moment the flow began; the place is the crater, slope or gully head the source names.
- Start unknown: the row stays, its time from the start is `null`, and it can only serve for the speed **between** two places.
  The first place is never relabelled as a start.

A breach that grows slowly makes the mean speed from the start small although the wave itself is fast. That is kept
as it is, because a person downstream has that time.

## 5. Distance along the river

In this order, and marked in the row:

1. `along_river`: the source gives it along the river, channel, valley or flow path;
2. `unspecified`: the source gives a distance and not its kind;
3. `measured`: the source gives none, and this project measures it along the river line of OpenStreetMap between the
   two places. Only if both places are certain;
4. `straight_line`: stated as such. It stands in the table and enters nothing.

The difference of two river kilometres of the same source is `along_river`. Distances of two sources are not added up.

## 6. Errors

Everything is an interval, and intervals are carried to their ends: slowest speed = shortest distance / longest time,
fastest = longest distance / shortest time.

- The source's own error, or the range it gives, is used if there is one.
- Otherwise a distance gets ±5 % (`along_river`), ±15 % (`unspecified`) or ±10 % (`measured`).
- Otherwise a clock time or a duration gets an error by how it is printed:

| Printed to | Instrument, video or log | Witness, or not stated |
|---|---|---|
| second | ±10 s | ±1 min |
| minute | ±1 min | ±5 min |
| 5 or 10 minutes, or "about" with a minute | ±5 min | ±10 min |
| quarter or half hour | ±10 min | ±15 min |
| full hour, or a decimal of an hour | ±20 min | ±30 min |

  These are assumptions of this project. Start and arrival errors are added, not combined by squares.
- If the shortest time is zero or less, the fastest speed is unbounded. The row stands in the table and enters no band.
- **Sources that disagree** are stored as readings of one row. The interval spans all of them; no middle is called best.

## 7. Sources

- Count: peer-reviewed papers, reports of agencies and institutes, theses, proceedings papers and data sets, if the page or
  table with the figure was **opened and read**. A search summary or an abstract alone does not count.
- Press: for events of 2025 and 2026 only, marked, and never in a band. Encyclopaedias, blogs and social media: never.
- `second_hand`: a paper that takes the time from an earlier one. It counts, is marked, and one of the tests in section 9
  leaves these out.
- A DOI is written only after Crossref resolved it in this session. Unknown is `null`.
- Only facts are copied. The row gives page, table or section, not the words. No paper is committed.

## 8. One event, many places

- The unit that counts is the **valley**, not the place and not even the event. Events of the same source area and the
  same river count together as one valley.
- Distance classes: **5 to 25**, **25 to 60**, **60 to 100** and **100 to 150 km**, the upper end included. Rows outside
  5 to 150 km are listed and used in no band.
- In each class, each event gives one speed interval: from the slowest end to the fastest end of all its usable rows
  there. A valley gives the same over its events. Its **middle** is the geometric middle of that interval.
- Every number is printed with how many valleys, events and places stand behind it.

## 9. The band, and its test

**Made.** For each kind and class, from the middles of its valleys: mean and scatter of the logarithm of the mean speed
from the start, and Student's t with `n - 1` degrees of freedom for one new valley, central 90 % (the way of
baseline B5 in `src/serac/benchmark/baselines.py`). Beside it, the plain range from the slowest to the fastest end of any valley.
Time bands are the distance divided by the ends of the speed band, for places inside the class. Nothing is carried
over from one class to the next.

**Tested.** Each valley is left out once and the band is made from the others. It **holds** the valley if the valley's
middle lies inside. Also printed: whether the whole interval lies inside (strict), and on which side a miss falls. A
miss on the **fast** side means that people would have less time than the band says, and is named one by one.

**A band is given** only if all of these are met:

1. at least **6 valleys** in that kind and class;
2. at most 1 miss for 6 to 10 valleys, at most 2 for 11 to 20, at most 3 for more;
3. its upper end is at most **10 times** its lower end. Up to 6 times (today's rule spans 6.2) it is called usable, from
   6 to 10 "wide". Above 10 it is called **too wide to be of use**.

**No band can be given** if one of them fails. Then the page says so with the count, and prints only the plain
range of what was seen, called a list of cases and not a band. No limit is moved to rescue a cell, no classes are joined
and no event is dropped for lying far out.

**All kinds together** is computed too, as a second figure under the same three conditions. It is called "all kinds" and
never offered for a kind. If two kinds with at least 4 valleys each in a class have middles (medians) that differ by more than
a factor 2, the page says that mixing them is not justified there.

**Repeated with a stricter table:** (a) without witnesses, (b) without `unspecified` distances, (c) without second-hand rows,
(d) with `unclear` arrivals added. If a band's condition fails in (a), (b) or (c) for want of valleys, that is
reported beside it; if it fails for misses or width, the band is called fragile.

**Today's rule** is laid beside every usable row: inside, partly inside, slower or faster than 13.7 to 85 m/s.

## 10. Does speed fall with distance?

From events with two or more places, using only times of the same event, so that fast and slow events are not mixed up:
the speed from the start to the first place against the speed from there to the last, if the last is at least 1.5
times as far. Rows without a start are compared by their first and last stretch. Each valley gives one vote (its median).
"Speed falls" (or rises) is written only if at least 6 valleys vote and a two-sided sign test gives p ≤ 0.05.
Otherwise: "not shown", with the count.

## 11. What the table cannot say, whatever it holds

- A flow that stopped before a place leaves no time there. So the far classes hold only those that got far.
- Times exist where people, gauges or cameras were. Large, deadly and recent events are over-represented.
- The chance of a flow reaching a place, and its size there, are not in it.
- It is no forecast for any valley, and says nothing on Langtang's.

## 12. How the work is done and checked

Four AI agents search by region and kind. A fifth, which collected nothing, reads every row again at its source;
a row it cannot confirm is corrected or taken out, and the table counts both. A sixth, given this plan and the
changes only, opens at least a third of the sources again and all of those beyond 25 km. All downloads together
stay under 200 MB.

## Changes after the search began

Nothing above this line was changed. What was added or done differently, in order. Points 1 to 5 were settled before
any band was computed, but after the collected times had been seen.

1. **Two sources, two distances.** Section 6 says that an interval spans all sources. The program at first took the two bare
   figures as the ends. Now each figure first gets its own error, and then they are spanned, which makes the interval wider.
2. **A new kind of source,** `society_journal`: the Himalayan Club's journal, which printed the gauge times of the Shyok floods.
   Section 7 does not list such a source, so its rows stand in the table and enter no band and no vote.
3. **More was collected after the four agents.** They had used 170 of the 200 MB, and much was left unopened. The coordinating
   agent added five events from open papers and agency pages: Nevado del Ruiz 1985, Redoubt 23 March and 4 April 2009, Río Santa Cruz 2005
   and Seti 2012. They were chosen because the four agents had named them as leads.
4. **No distance was measured by this project.** Section 5 allows it only if both places are certain. For the rows without a
   distance, one end was not certain enough, or only part of the path has a mapped river line.
5. **Medeu 1973 was taken out.** Its only time counts from the breach of a small built dam on the path.
6. **Seti 2012 came in after the second reading**, so it was marked `read_once` and kept out of every band until another agent
   had read it. The last check did, and they count now.
7. **Section 10 in the program:** distances are subtracted only if they come from the same source, and rows that may not enter a
   band for their source do not vote.
8. **An interval is still computed where no band is given**, so that a reader can see how far off it is. In `results.json` it is called
   `interval_tried_m_s`, and `band_m_s` is empty.

**After the bands had been computed,** from the findings of the last check. None of them changed a verdict:

9. **Point 2 decides the vote on slowing.** With the Shyok flood of 1929 it is 8 of 10, p = 0.11, "not shown"; without it 8 of 9, p = 0.04.
   The rule's word stands in `results.json`, the other vote beside it (`slowing_with_journals`), and the page does not claim that speed falls.
10. **Rows changed:** Giétro (Martigny: kind of distance unspecified; Le Châble: a second distance), Redoubt 2009 (a third start), Ruapehu 2007
    (sensor tower: `unclear`), notes at Parraguirre and Longview, the Seti rows confirmed.
11. **A new word for how something was seen,** `satellite_image`, for the row below Joshimath. It gets the errors of an instrument.
