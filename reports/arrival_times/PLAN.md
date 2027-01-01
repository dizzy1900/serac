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

## Second search

Written on 31 December 2026 by an AI agent (Claude), committed and pushed before any source of this second
search was opened, and before any web search for one. **No person has reviewed it.** The first search stopped at
its download limit with known sources unread (gap 231). This section says which sources are read now.

**This search is not blind.** The author has read the result of the first: no band for any kind; the fullest cell
of one kind has four valleys (rock and ice, 5 to 25 km); beyond 25 km there are 21 places in 13 valleys; one cell of
all kinds passes the rule. So the author can guess what a new row would do to a cell. To keep that out:

- a source is opened because it stands in the list below, in the order of the list, and not because of what it would
  do to a cell;
- **everything** found in an opened source goes in, by the rules above: fronts, crests and unclear arrivals, near and
  far, new events and new places or second readings of events already held, whatever they do to a band, a miss or
  the vote on slowing. A source that holds nothing usable is listed with the reason;
- every rule, class, error and condition of sections 1 to 11 and of the changes after the first search stays as it is.
  No limit is moved, no class joined, no kind of source added.

**Limits.** All downloads of this second search together stay under **200 MB** (each of the two reading agents 75 MB,
the second reading and the last check 20 MB each, the coordinator 10 MB). One file at most 45 MB. A file fetched once
may be read again from the copy kept outside the repository, after its checksum is compared. No login, no payment, no
copy from a pirate site, no way round a captcha or a browser challenge; what does not open openly is listed as not
opened. Where an archive of the web or a repository of the author's institution holds an open copy, that is allowed.
An item that does not fit into what is left of a share is listed as not opened for that reason. Files of more than
10 MB, marked (large), are fetched after the rest of the same share.

**Where an item names no document,** one web search is made for the event's name with "arrival time flood", and the
first two results, in the order given, that are a paper, thesis or agency report are opened. A source that an opened
source merely cites is not followed, with one exception, item A1 and A2. The press and encyclopaedias stay out as in
section 7.

**Share A, volcanoes (first reading agent), in this order**

1. Pierson, Wood and Driedger 2014, Journal of Applied Volcanology: the table of lahar travel times.
2. Pierson 1998, Bulletin of Volcanology, travel times of wet volcanic mass flows. For 1 and 2: then the sources that
   their tables cite for timed events, in the order cited, if openly readable.
3. Lowe and others 1986 (Nature) and Pierson and others 1990 (Journal of Volcanology and Geothermal Research) on
   Nevado del Ruiz 1985.
4. The report of the US National Research Council on the eruption of Nevado del Ruiz (1991), and Voight 1990.
5. USGS Professional Paper 1250, the chapters on the lahars of 1980; Professional Paper 1447-A (large);
   Pierson 1985 on Pine Creek and Muddy River (GSA Bulletin).
6. The lahar of Mount St. Helens of 19 March 1982: USGS Professional Paper 1586 (large). Open-File Report 85-500 is
   94 MB and above the limit for one file.
7. Capra and others 2004 on the lahars of Popocatépetl of 1997 and 2001.
8. The lahars of Calbuco 2015 (search rule).
9. Gallino and Pierson 1985, USGS Water-Supply Paper 2273, Polallie Creek 1980.

**Share B, lakes, ice, dams and rock (second reading agent), in this order**

1. Cook and others 2018 (Science) on the flood of 2016 in the Bhote Koshi of Sindhupalchok. This river is not the one
   of Rasuwa that section 2 leaves out.
2. Lemthang Tsho 2015: Gurung and others 2017, and the ICIMOD page on the event.
3. Dig Tsho 1985: Vuichard and Zimmermann 1987; Cenderelli and Wohl 2001 and 2003.
4. Kolka 2002: Huggel and others 2005; Kääb and others 2003; Evans and others 2009; Kotlyakov and others 2004;
   Zaalishvili and others 2014.
5. Skaftá floods: the reports of the Icelandic Meteorological Office on travel times and on the flood of 2018 (the
   handbook 2013-003 among them); Einarsson 2009 on the Skaftá cauldrons.
6. Travel times of other jökulhlaups: Björnsson 2002 (subglacial lakes and jökulhlaups in Iceland), and the search rule
   for "jökulhlaup travel time gauge".
7. Palcacocha 1941: Mergili and others 2020. Laguna 513: Schneider and others 2014; Carey and others 2012.
   Salkantay 2020: Vilca and others 2021. Ventisquero Negro 2009: Worni and others 2012.
8. Mantaro 1945 and 1974: Snow 1964; Lee and Duncan 1975.
9. Riñihuazo 1960; Poerua 1999 (the research report, large); Shishper 2022; Badswat 2018; Dharali 2025;
   Guangxieco 1988; Ranzeria Co 2013 (search rule for each).
10. Bashkara 2017, the paper at ges.rgo.ru; the review of the Almatinka debris flows (large); the chapter of the
    Japanese Cabinet Office on Zenkoji 1847 (large).

Items are from the leads of the first search that failed for want of downloads, and from the task of this search.
Leads that were closed, refused or empty of times are not tried again, except where named above. A title or year
given here from memory may be wrong; the source opened is recorded with what it says of itself, and a DOI only after
Crossref resolved it.

**Who does what.** Two agents read, one for each share. A third agent, which collected nothing, opens every new row at
its source again; what it cannot confirm is corrected or taken out, and both are counted. A fourth, given this plan,
the changes and these rules, opens at least a third of the new sources and all of those behind a new row beyond
25 km, and computes the bands with its own program.

### What was done differently in the second search

Added after it, by the coordinating agent. Nothing above was edited.

1. **The order for large files was not kept.** Two files of over 10 MB in each share were fetched before the rest of their
   share (in share B: VÍ 2018-016 and Lee and Duncan). Some later items were then listed as not fitting the share. The size
   limits were kept: about 127 MB for the two shares, well under 1 MB for the second reading and about 18 MB for the last check.
2. **Refusals.** Publishers refused several items. Twice the tool's permission system refused an agent that went on to
   look for an open copy; neither was tried another way.
3. **Times read off plotted curves** were added by the second reader, with errors of its own judgement, as the first search
   did at Baige.
4. **One reading kept twice was taken out by the last check** (Yungay, 3 minutes), by section 3. With it, the row at Yungay
   entered no band; without it, it does.
5. **Section 10 in the program, noted now:** for an event without a start, "at least 1.5 times as far" compares the last place
   with the second, not the first. Read the other way, Skaftá 2015 votes too: 9 of 10 (p = 0.02), with the Shyok 9 of 11
   (p = 0.07). The rule's word is the same either way. The program was not changed.
6. **Section 8 in the program, noted now:** the distance class is taken from the middle after the distance error. With the
   printed middle, Kharapani (20 to 30 km) would fall in 5 to 25 km instead of beyond.
