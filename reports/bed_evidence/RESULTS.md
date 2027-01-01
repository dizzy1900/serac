# Finer elevation models against serac's river beds: results

1 January 2027. An AI agent (Claude) did this work and wrote this report. **No person has reviewed
it.** The rules are in [`PLAN.md`](PLAN.md), committed before anything was compared; the candidates
are in [`SOURCES.md`](SOURCES.md); the plain account for the owner is
[`docs/BED_EVIDENCE.md`](../../docs/BED_EVIDENCE.md).

No bed was changed, built or tuned. No solver ran. No account was made, no login was used, and no
password or token was asked for or looked for. Nothing about the event of 26 August 2026 was opened.
No arrival time and no reach was read, computed or written.

## 1. The result

**No height of a finer model could be compared with a river bed. Every place is `null`, every
barrier is `unknown`, and no bed is recommended.**

| | |
|---|---|
| Independent elevation models finer than 30 m that cover the corridor | one family: NASA's High Mountain Asia 8 m stereo models, 2002 to 2016 |
| Can they be had without an account? | **no.** Their data address sends a request without a login to NASA's login page. No open copy was found on the six other hosts that were tried |
| Open products made from them | one, NepalDTM v2.1. **Not used**: it fails the plan's date rule as written (section 4). Whether to admit it is the owner's choice |
| Other open, independent heights | four ground-based lidar scans of 2015 to 2016. One lies over a judged stretch. Not fetched (section 5) |
| Heights of a finer model held | **none** |
| Places judged | 115: the 9 barriers, the 4 deciding places, 17 stretches where the two beds differ by more than 15 m, 46 cuts of `patch-breach` and 39 of `lower-of-two` deeper than 14.1 m |
| Verdict at each of them | `null`, with the reason, for both beds; `unknown` for each barrier ([`heights.json`](heights.json)) |
| Recommended bed | none. Section 9 of the plan gives none while R3a fails, whatever a finer model shows |

What the run did produce:

1. the list of what exists, with licence, size and access, also of what is useless;
2. from public preview pictures, **where the 8 m strips have data near each judged place and on how
   many days**: an upper bound on what an account would add (section 3);
3. a command that fetches the 8 m windows and the original laser data once the owner has a token
   (section 6), with a dry run, a size limit and offline tests;
4. the plan's rules as tested code, so that the reading is fixed before a height arrives.

## 2. What was done, in order

| When (1 January 2027) | What |
|---|---|
| first | NASA's public catalogue was asked which 8 m files lie over the corridor's box: 2 mosaic tiles, 53 along-track strips, 3 cross-track strips. Their user guides were read. A request for the data without a login was answered with a redirect to the login page, and stopped there |
| then | two agents searched the web for other sources, independently of each other |
| then | the account command and its tests were written and committed (`fae2e5a`). Its dry run asked the public catalogue once |
| then | **the plan was committed (`09cb71f`)**. Nothing had been laid on the river and no height was held |
| after the plan | the preview pictures of the 30 files whose outline touches the river line were fetched (11 MB) and their position checked against shading computed from GLO-30 |
| after the plan | the rules were coded and tried on a made-up valley. That showed that one rule could never be met in a steep gorge; **Amendment 1** of the plan changed it (3 close neighbours to 2) before any height was read |
| after the plan | the two searches came back. `SOURCES.md` was written |
| after the plan | today's bed, `patch-breach` and `lower-of-two` were recomputed from unchanged code at 60 and 30 m to read their floors. **All six fingerprints match those on record** (`reports/runout_bed/l11.json`). From them alone the 115 places were listed ([`places.json`](places.json)) |
| last | the previews were laid on the places (section 3) |

**The earlier results were known** to the agent from the start: which bed the river levels lean
towards, and where. The plan says so in its section 2.

## 3. Where the 8 m strips have data: an upper bound from preview pictures

**Read this section as "how much an account could add", not as evidence about a bed.** A preview is
a small shaded picture. It holds no height. One pixel is about 53 m wide for a strip and 162 m for
the mosaic, so a gap at the floor of a gorge does not show in it. The figures say that a strip has
data *around* a place. Whether it saw the floor is not known, and the plan expects gaps exactly at
the false walls (its section 5).

How the figures were made ([`coverage.json`](coverage.json), [`coverage_by_km.csv`](coverage_by_km.csv)):

- a pixel of value 0 counts as a gap; pixels within 250 m of the river line are counted;
- a strip "has data" at a place if at least half of those pixels are not gaps. **That half was
  chosen after the plan**, for this summary only; the shares themselves are in `coverage.json`;
- strips of the same day count as one day;
- "outside December to March" matters because the plan does not take a rise seen on winter days
  only as a barrier: it may be snow.

The check of the pictures' position ([`preview_check.json`](preview_check.json)): the shading of
each picture was compared with shading from GLO-30, as laid and shifted by one pixel each way. 27 of
30 fit best as laid (correlation 0.31 to 0.91; the mosaic 0.91). **Three do not**: the strip of
2014-10-15 and the two cross-track strips of May 2015 fit best one pixel away, and weakly (0.13 to
0.31). They are counted all the same, because the figures are upper bounds. Without them 34 of the
115 places lose one day; no place in the three tables below loses a year.

### The nine suspected barriers

| Place | Mosaic pixels with data | Strips whose outline reaches it | Days with data | of them outside December to March | Years |
|---|---|---|---|---|---|
| barrier km 5.7 | 100 % | 10 | 7 | 4 | 2015, 2016 |
| barrier km 11.1 | 100 % | 9 | 6 | 3 | 2015, 2016 |
| barrier km 11.9 | 100 % | 9 | 5 | 2 | 2015, 2016 |
| barrier km 15.2 | 91 % | 5 | 3 | 1 | 2015, 2016 |
| barrier km 24.3 | 91 % | 7 | 3 | 0 | 2015, 2016 |
| barrier km 35.1 | 100 % | 5 | 3 | 0 | 2015, 2016 |
| barrier km 36.3 | 100 % | 5 | 3 | 0 | 2015, 2016 |
| barrier km 38.8 | 91 % | 6 | 3 | 0 | 2015, 2016 |
| barrier km 42.3 | 100 % | 6 | 4 | 2 | 2014, 2015 |

### The four deciding places

| Place | Mosaic pixels with data | Strips whose outline reaches it | Days with data | of them outside December to March | Years |
|---|---|---|---|---|---|
| km 12.3 to 14.2 | 94 % | 7 | 4 | 1 | 2015, 2016 |
| km 17.1 to 18.3 | 100 % | 5 | 4 | 2 | 2015, 2016 |
| km 21.9 to 23.2 | 100 % | 8 | 3 | 0 | 2015, 2016 |
| km 50.7 to 51.3 | 100 % | 6 | 5 | 3 | 2014, 2015, 2016 |

### Where the floors of `patch-breach` and `lower-of-two` differ by more than 15 m

| Place | Largest difference (m) | Mosaic pixels with data | Strips whose outline reaches it | Days with data | of them outside December to March | Years |
|---|---|---|---|---|---|---|
| km 0.12 to 0.3 | 32.2 | 100 % | 12 | 11 | 8 | 2015, 2016 |
| km 0.48 to 0.96 | 84.6 | 100 % | 12 | 10 | 7 | 2015, 2016 |
| km 4.32 to 4.56 | 20.0 | 100 % | 11 | 7 | 5 | 2015, 2016 |
| km 4.74 to 5.52 | 70.0 | 100 % | 11 | 7 | 4 | 2015, 2016 |
| km 5.94 to 6.78 | 141.2 | 100 % | 10 | 7 | 4 | 2015, 2016 |
| km 6.96 to 7.14 | 26.9 | 100 % | 10 | 8 | 5 | 2015, 2016 |
| km 7.56 to 7.8 | 20.3 | 100 % | 9 | 6 | 4 | 2015 |
| km 9.48 to 10.08 | 39.7 | 100 % | 9 | 5 | 2 | 2015, 2016 |
| km 10.62 to 10.92 | 63.7 | 100 % | 9 | 5 | 2 | 2015, 2016 |
| km 11.16 to 12.78 | 37.9 | 100 % | 9 | 5 | 2 | 2015, 2016 |
| km 13.44 to 16.02 | 72.9 | 96 % | 5 | 3 | 1 | 2015, 2016 |
| km 19.68 to 19.86 | 19.7 | 100 % | 7 | 4 | 2 | 2015, 2016 |
| km 22.86 to 23.04 | 29.7 | 100 % | 8 | 3 | 0 | 2015, 2016 |
| km 23.28 to 23.52 | 16.3 | 100 % | 8 | 3 | 0 | 2015, 2016 |
| km 38.88 to 39.72 | 21.0 | 100 % | 6 | 3 | 0 | 2015, 2016 |
| km 41.64 to 43.5 | 28.4 | 100 % | 6 | 4 | 2 | 2014, 2015 |
| km 48.18 to 48.36 | 15.9 | 100 % | 5 | 3 | 2 | 2014, 2015 |

### The deepest cuts of `patch-breach`

46 stretches; days with data: least 2, most 11; with 2 or more days 46; with 2 or more days outside winter 25; in 2 or more years 46.

| Place | Deepest below today's floor (m) | Mosaic pixels with data | Strips whose outline reaches it | Days with data | of them outside December to March | Years |
|---|---|---|---|---|---|---|
| km 11.88 to 14.22 | 87.3 | 95 % | 7 | 4 | 1 | 2015, 2016 |
| km 33.78 to 36.54 | 57.3 | 100 % | 5 | 3 | 0 | 2015, 2016 |
| km 40.62 to 43.26 | 56.8 | 100 % | 6 | 4 | 2 | 2014, 2015 |
| km 5.58 to 6.72 | 51.0 | 100 % | 10 | 7 | 4 | 2015, 2016 |
| km 17.22 to 18.54 | 48.5 | 100 % | 5 | 4 | 2 | 2015, 2016 |
| km 9.06 to 11.58 | 46.5 | 100 % | 9 | 5 | 2 | 2015, 2016 |
| km 14.82 to 16.32 | 46.5 | 97 % | 5 | 3 | 1 | 2015, 2016 |
| km 4.68 to 4.92 | 41.0 | 100 % | 11 | 7 | 5 | 2015, 2016 |

### The deepest cuts of `lower-of-two`

39 stretches; days with data: least 2, most 10; with 2 or more days 39; with 2 or more days outside winter 23; in 2 or more years 39.

| Place | Deepest below today's floor (m) | Mosaic pixels with data | Strips whose outline reaches it | Days with data | of them outside December to March | Years |
|---|---|---|---|---|---|---|
| km 3.9 to 7.8 | 144.5 | 100 % | 11 | 7 | 4 | 2015, 2016 |
| km 8.82 to 16.5 | 129.0 | 97 % | 9 | 5 | 2 | 2015, 2016 |
| km 0.18 to 1.98 | 94.2 | 100 % | 14 | 10 | 7 | 2015, 2016 |
| km 37.92 to 44.58 | 79.0 | 98 % | 7 | 5 | 2 | 2014, 2015, 2016 |
| km 33.78 to 36.54 | 57.3 | 100 % | 5 | 3 | 0 | 2015, 2016 |
| km 17.22 to 19.26 | 46.4 | 100 % | 6 | 4 | 2 | 2015, 2016 |
| km 20.88 to 23.46 | 42.5 | 100 % | 8 | 3 | 0 | 2015, 2016 |
| km 31.44 to 32.16 | 40.5 | 100 % | 5 | 3 | 0 | 2015, 2016 |

What this says, and no more:

- **Every judged place has strips with data on at least two days**, in two different years
  (one stretch, km 7.6 to 7.8, in 2015 only). So the plan's need for two witnesses is not ruled out
  anywhere by missing strips.
- **At four of the nine barriers (km 24.3, 35.1, 36.3 and 38.8) every day with data lies in
  December to March.** There the plan could call a barrier false (the floor falls through on two
  days), but could not call it real: a rise seen in winter only may be snow.
- From km 12 to km 44, where the beds differ and the walls are suspected, there are 3 to 5 days.
  That is thin. One strip with a gap at the river leaves one day fewer.
- Below km 71 some kilometres have one day only.

### All 100 kilometres

[`coverage_by_km.csv`](coverage_by_km.csv): share of mosaic pixels with data and number of days of
strips, per kilometre of river.

## 4. Why NepalDTM v2.1 was not read

It is open, 8 m, under CC BY 4.0, and made from the same strips. `SOURCES.md` section 3 gives the
three reasons: the laser data that place its strips carry no date and the product was made after the
event (rule U1 of the plan); a cell seen by one strip is replaced by GLO-30 where the two differ by
more than 40 m, which is the case in question at the false walls; and it is one composite without a
day, which by the plan is one witness and gives no verdict.

The agent did not change the rule after finding the product. Reading it "for information" was left
too: a table of differences without a verdict would be read as one. **The owner decides** whether it
may be read, and if so an amendment of the plan must say how, before a height is opened
(`docs/BED_EVIDENCE.md`).

## 5. Why the lidar scans were not read

The four scans pass the plan's rules U1 to U6. By its outline the gorge scan lies over km 45.7 to
49.9: one stretch where the beds differ (km 48.2 to 48.4, by 16 m), six cuts of `lower-of-two` and
two of `patch-breach`. No barrier and no deciding place lies under any scan.

- The gorge scan is 427 MB. This run may write 500 MB in all and had written about 165 MB (11 MB of
  catalogue answers and pictures, 154 MB of scratch layers for the beds, since deleted).
- It is one survey with no day per file: one witness, so no verdict by section 7.
- The plan has no rule for a cloud of points. This one has 0.12 points per m² and wrong points (its
  lowest lies 1,374 m below sea level).

It is the only evidence found that is open, independent and needs no account. Gap 292.

## 6. Ready for an account

`scripts/bed_evidence_earthdata.py` reads `EARTHDATA_TOKEN` from the environment. What it is and is
not:

| | |
|---|---|
| Without the token | it refuses, exit 2, before any request (run once for real, and tested) |
| `--dry-run` | asks only NASA's public catalogue, reads no token, writes nothing. Run once for real on 1 January 2027, it said: 8 m windows, 134 requests from 30 files of 2009-03-16 to 2016-11-24, about 283 MB; original ICESat-2 photons, 168 passes of 2018-10-30 to 2026-08-13, about 336 MB (a guess; the whole files are 617 GB and are not loaded); GEDI, 193 passes of 2019-04-22 to 2025-06-16, about 39 MB (a guess) |
| The token | is sent to two NASA hosts only, never printed, never written, and a redirect to the login page stops the run |
| Size | a limit of 400 MB by default, shared between the three kinds; a file that would cross its share is dropped |
| Dates | nothing dated on or after 26 August 2026 is asked for or kept |
| Tests | 11, offline, on made-up answers (`tests/fixtures/synthetic/bed_evidence/`, `provenance: synthetic`) |
| **Never run with a token** | so nothing here shows that NASA's services answer as the made-up answers do. The first real run may fail |

**Not written:** the part of `scripts/bed_evidence_report.py` that lays fetched windows on the river
(geoid, the tie on open ground, the copy test). It could not be tried without real windows; the
`heights` stage stops and says so if it finds any. The rules it must call are written and tested.
The plan also leaves the reading of GEDI to an amendment. Gap 291.

What the owner has to do is in `docs/BED_EVIDENCE.md`.

## 7. Limits kept

- R3a and every limit of the bed design are untouched. R3a was not evaluated again.
- The plan's numbers were not moved, with one exception made before any height was read
  (Amendment 1), found on made-up ground.
- Written to disk: about 165 MB, of which 154 MB were deleted again. Free disk stayed above 8 GB.
- At most two processes, all at the lowest priority; the bed read waited six minutes for the
  machine's load to fall below 14.

## 8. What is not verified

- **That the 8 m models see the floor anywhere.** Previews cannot show it.
- That value 0 in a preview means "no data". For the mosaic picture the counts support it (one pixel
  in six is 0, almost none is 1 to 3); it was not checked against a real file.
- The coverage of sources that were not fetched: outlines only.
- Licences were read on public pages and in registry records. The guide to the NextView licence that
  NASA's record links to did not answer in this session, so its text was not read.
- The search: two agents, one day. The data centre of the Tibetan Plateau could not be searched, and
  Zenodo's own search was down (`SOURCES.md` sections 5 and 6).
- The account command against the real services.

## 9. The thirty failed rows in the ledger

`data/manifest.jsonl` holds 30 rows with status `failed` for the preview pictures, followed by 30
with status `fetched`. The first try did not follow the public redirect to the pictures. The note in
those rows says "No usable answer without a login", which is wrong for the previews: they need no
login. The ledger is append-only, so the rows stay.

## 10. Refutation by another agent

