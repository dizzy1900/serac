# Finer elevation models against serac's river beds: results

1 January 2027. An AI agent (Claude) did this work and wrote this report. **No person has reviewed
it.** The rules are in [`PLAN.md`](PLAN.md), committed before anything was compared; the candidates
are in [`SOURCES.md`](SOURCES.md); the plain account for the owner is
[`docs/BED_EVIDENCE.md`](../../docs/BED_EVIDENCE.md).

No bed was changed, built or tuned. No solver ran. No account was made, no login was used, and no
password or token was asked for or looked for. Nothing about the event of 26 August 2026 was opened.
No arrival time and no reach was read, computed or written.

## 1. The result

> **Later the same day the laser scans were fetched and refused by their rule; nothing in this section
> changes by it. Sections 1 and 5 tell the state before that; section 14 tells what came.**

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
   many days** (section 3). It holds no height and is no evidence about a bed;
3. a command that fetches the 8 m windows and the original laser data once the owner has a token
   (section 6), with a dry run, a size limit and offline tests;
4. the reading rules of the plan as tested code (sections 6 to 8, with two amendments). **Not
   coded:** the copy test, the flag for mapped works, the choice of open ground for the tie, and
   the part that lays real windows on the river (section 6 below).

## 2. What was done, in order

| When (1 January 2027) | What |
|---|---|
| first | NASA's public catalogue was asked which 8 m files lie over the corridor's box: 2 mosaic tiles, 53 along-track strips, 3 cross-track strips. Their user guides were read. A request for the data without a login was answered with a redirect to the login page, and stopped there |
| then | two agents searched the web for other sources, independently of each other |
| then | the account command and its tests were written and committed (`fae2e5a`). Its dry run asked the public catalogue once |
| then | **the plan was committed (`09cb71f`)**. Nothing had been laid on the river and no height was held |
| after the plan | the preview pictures of the 30 files whose outline touches the river line were fetched (11 MB) and their position checked against shading computed from GLO-30 |
| after the plan | the rules were coded and tried on a made-up valley. That showed that one rule could never be met in a steep gorge; **Amendment 1** of the plan changed it (3 close neighbours to 2) before any height was read |
| after the plan | the two searches came back. `SOURCES.md` was written. When the plan was committed the agent knew of the 8 m models and their guides only; the open product NepalDTM and the lidar scans came with the search reports afterwards. The repository cannot show that: it shows only that `SOURCES.md` was committed after the plan |
| after the plan | today's bed, `patch-breach` and `lower-of-two` were recomputed from unchanged code at 60 and 30 m to read their floors. **All six fingerprints match those on record** (`reports/runout_bed/l11.json`). From them alone the 115 places were listed ([`places.json`](places.json)) |
| then | the previews were laid on the places (section 3) |
| last | another agent tried to refute the work (section 10). **Amendment 2** of the plan mends the holes it found in the rules, still before any height was read, and the account command was mended |

**The earlier results were known** to the agent from the start: which bed the river levels lean
towards, and where. The plan says so in its section 2.

## 3. Where the 8 m strips have data, from preview pictures

**Read this section as "what an account might add", not as evidence about a bed.** A preview is a
small shaded picture. It holds no height. One pixel is about 53 m wide for a strip and 162 m for the
mosaic, so a gap at the floor of a gorge does not show in it. The figures say that a strip has data
*around* a place. Whether it saw the floor is not known, and the plan expects gaps exactly at the
false walls (its section 5).

How the figures were made ([`coverage.json`](coverage.json), [`coverage_by_km.csv`](coverage_by_km.csv)):

- a pixel of value 0 counts as a gap; pixels within 250 m of the river line are counted;
- **two counts of days are given.** "Any data": at least one such pixel of a strip is not a gap.
  Only this one is an upper bound on the days an account could add. "Half or more": at least half
  of them are not gaps; a threshold **chosen after the plan**, for this summary only. A first
  version of this report gave the second count alone and called it an upper bound, which it is not;
  the refuting agent found that (section 10);
- strips of the same day count as one day, and the mosaic is never counted as a day;
- "outside winter" means outside December to March. The plan does not take a rise seen on winter
  days only as a barrier: it may be snow.

The check of the pictures' position ([`preview_check.json`](preview_check.json)): the shading of
each picture was compared with shading from GLO-30, as laid and shifted by up to four pixels each
way. 27 of 30 fit best as laid (correlation 0.34 to 0.91; the mosaic 0.91). **Three do not**: the
strip of 2014-10-15 and the two cross-track strips of 2015-05-03 and 2015-05-24 fit best one pixel
away, and weakly (0.13 to 0.31). They are counted all the same. Without them 34 of the 115 places
lose one day of the "half or more" count; none of the 115 loses a year.

### The nine suspected barriers

| Place | Mosaic pixels with data | Strips whose outline reaches it | Days with any data (outside winter) | Days with data in half the pixels or more (outside winter) | Years with any data |
|---|---|---|---|---|---|
| barrier km 5.7 | 100 % | 10 | 7 (4) | 7 (4) | 2015, 2016 |
| barrier km 11.1 | 100 % | 9 | 8 (5) | 6 (3) | 2015, 2016 |
| barrier km 11.9 | 100 % | 9 | 7 (4) | 5 (2) | 2015, 2016 |
| barrier km 15.2 | 91 % | 5 | 4 (2) | 3 (1) | 2015, 2016 |
| barrier km 24.3 | 91 % | 7 | 5 (2) | 3 (0) | 2015, 2016 |
| barrier km 35.1 | 100 % | 5 | 5 (1) | 3 (0) | 2015, 2016 |
| barrier km 36.3 | 100 % | 5 | 4 (1) | 3 (0) | 2015, 2016 |
| barrier km 38.8 | 91 % | 6 | 5 (1) | 3 (0) | 2015, 2016 |
| barrier km 42.3 | 100 % | 6 | 6 (3) | 4 (2) | 2014, 2015 |

### The four deciding places

| Place | Mosaic pixels with data | Strips whose outline reaches it | Days with any data (outside winter) | Days with data in half the pixels or more (outside winter) | Years with any data |
|---|---|---|---|---|---|
| km 12.3 to 14.2 | 94 % | 7 | 6 (3) | 4 (1) | 2015, 2016 |
| km 17.1 to 18.3 | 100 % | 5 | 5 (3) | 4 (2) | 2015, 2016 |
| km 21.9 to 23.2 | 100 % | 8 | 6 (3) | 3 (0) | 2015, 2016 |
| km 50.7 to 51.3 | 100 % | 6 | 5 (3) | 5 (3) | 2014, 2015, 2016 |

### Where the floors of `patch-breach` and `lower-of-two` differ by more than 15 m

| Place | Largest difference (m) | Mosaic pixels with data | Strips whose outline reaches it | Days with any data (outside winter) | Days with data in half the pixels or more (outside winter) | Years with any data |
|---|---|---|---|---|---|---|
| km 0.12 to 0.3 | 32.2 | 100 % | 12 | 12 (8) | 11 (8) | 2015, 2016 |
| km 0.48 to 0.96 | 84.6 | 100 % | 12 | 12 (8) | 10 (7) | 2015, 2016 |
| km 4.32 to 4.56 | 20.0 | 100 % | 11 | 8 (5) | 7 (5) | 2015, 2016 |
| km 4.74 to 5.52 | 70.0 | 100 % | 11 | 8 (5) | 7 (4) | 2015, 2016 |
| km 5.94 to 6.78 | 141.2 | 100 % | 10 | 9 (6) | 7 (4) | 2015, 2016 |
| km 6.96 to 7.14 | 26.9 | 100 % | 10 | 8 (5) | 8 (5) | 2015, 2016 |
| km 7.56 to 7.8 | 20.3 | 100 % | 9 | 8 (5) | 6 (4) | 2015, 2016 |
| km 9.48 to 10.08 | 39.7 | 100 % | 9 | 8 (5) | 5 (2) | 2015, 2016 |
| km 10.62 to 10.92 | 63.7 | 100 % | 9 | 8 (5) | 5 (2) | 2015, 2016 |
| km 11.16 to 12.78 | 37.9 | 100 % | 9 | 8 (5) | 5 (2) | 2015, 2016 |
| km 13.44 to 16.02 | 72.9 | 96 % | 5 | 5 (3) | 3 (1) | 2015, 2016 |
| km 19.68 to 19.86 | 19.7 | 100 % | 7 | 5 (3) | 4 (2) | 2015, 2016 |
| km 22.86 to 23.04 | 29.7 | 100 % | 8 | 3 (0) | 3 (0) | 2015, 2016 |
| km 23.28 to 23.52 | 16.3 | 100 % | 8 | 4 (1) | 3 (0) | 2015, 2016 |
| km 38.88 to 39.72 | 21.0 | 100 % | 6 | 5 (1) | 3 (0) | 2015, 2016 |
| km 41.64 to 43.5 | 28.4 | 100 % | 6 | 6 (3) | 4 (2) | 2014, 2015 |
| km 48.18 to 48.36 | 15.9 | 100 % | 5 | 4 (2) | 3 (2) | 2014, 2015, 2016 |

### The ten deepest cuts of `patch-breach`

46 stretches are cut more than 14.1 m below today's floor. Days with any data: 3 to 12; days with data in half the pixels or more: 2 to 11. 16 of the 46 have fewer than two days outside winter with any data. All are in [`coverage.json`](coverage.json).

| Place | Deepest below today's floor (m) | Mosaic pixels with data | Strips whose outline reaches it | Days with any data (outside winter) | Days with data in half the pixels or more (outside winter) | Years with any data |
|---|---|---|---|---|---|---|
| km 11.88 to 14.22 | 87.3 | 95 % | 7 | 6 (3) | 4 (1) | 2015, 2016 |
| km 33.78 to 36.54 | 57.3 | 100 % | 5 | 5 (1) | 3 (0) | 2015, 2016 |
| km 40.62 to 43.26 | 56.8 | 100 % | 6 | 6 (3) | 4 (2) | 2014, 2015 |
| km 5.58 to 6.72 | 51.0 | 100 % | 10 | 9 (6) | 7 (4) | 2015, 2016 |
| km 17.22 to 18.54 | 48.5 | 100 % | 5 | 5 (3) | 4 (2) | 2015, 2016 |
| km 9.06 to 11.58 | 46.5 | 100 % | 9 | 8 (5) | 5 (2) | 2015, 2016 |
| km 14.82 to 16.32 | 46.5 | 97 % | 5 | 5 (3) | 3 (1) | 2015, 2016 |
| km 4.68 to 4.92 | 41.0 | 100 % | 11 | 8 (5) | 7 (5) | 2015, 2016 |
| km 31.38 to 32.16 | 40.5 | 100 % | 5 | 5 (1) | 4 (1) | 2015, 2016 |
| km 24.18 to 24.72 | 36.5 | 90 % | 7 | 5 (2) | 4 (1) | 2015, 2016 |

### The ten deepest cuts of `lower-of-two`

39 stretches are cut more than 14.1 m below today's floor. Days with any data: 3 to 12; days with data in half the pixels or more: 2 to 10. 14 of the 39 have fewer than two days outside winter with any data. All are in [`coverage.json`](coverage.json).

| Place | Deepest below today's floor (m) | Mosaic pixels with data | Strips whose outline reaches it | Days with any data (outside winter) | Days with data in half the pixels or more (outside winter) | Years with any data |
|---|---|---|---|---|---|---|
| km 3.9 to 7.8 | 144.5 | 100 % | 11 | 9 (6) | 7 (4) | 2015, 2016 |
| km 8.82 to 16.5 | 129.0 | 97 % | 9 | 8 (5) | 5 (2) | 2015, 2016 |
| km 0.18 to 1.98 | 94.2 | 100 % | 14 | 12 (8) | 10 (7) | 2015, 2016 |
| km 37.92 to 44.58 | 79.0 | 98 % | 7 | 7 (3) | 5 (2) | 2014, 2015, 2016 |
| km 33.78 to 36.54 | 57.3 | 100 % | 5 | 5 (1) | 3 (0) | 2015, 2016 |
| km 17.22 to 19.26 | 46.4 | 100 % | 6 | 5 (3) | 4 (2) | 2015, 2016 |
| km 20.88 to 23.46 | 42.5 | 100 % | 8 | 6 (3) | 3 (0) | 2015, 2016 |
| km 31.44 to 32.16 | 40.5 | 100 % | 5 | 5 (1) | 3 (0) | 2015, 2016 |
| km 24.18 to 24.72 | 36.5 | 90 % | 7 | 5 (2) | 4 (1) | 2015, 2016 |
| km 37.38 to 37.68 | 34.3 | 100 % | 5 | 3 (0) | 3 (0) | 2015, 2016 |

What this says, and no more:

- **Every judged place has strips with some data on at least three days,** in two different years
  or more. So the plan's need for two days is not ruled out
  anywhere by missing strips. After Amendment 2 a day counts at a place only if it reads half of
  its 60 m pieces, which these pictures cannot show.
- **At three of the nine barriers (km 35.1, 36.3 and 38.8) only one day outside winter has any
  data**, the cross-track strip of 2015-05-24, in 10 to 39 % of the pixels; it is one of the three
  whose position could not be confirmed. At km 24.3 there are two such days, both under half. At
  these four the evidence for a *real* barrier would be thin: a rise seen on winter days only may
  be snow. A first version of this report said that all days there lie in winter and that a
  barrier could not be called real; that was wrong (section 10).
- Where the two beds differ most, at km 5.9 to 6.8 (141 m) and km 0.5 to 1.0 (85 m), there are 9
  and 12 days with any data (7 and 10 with data in half the pixels).
- Between km 12 and km 44 the judged places have 3 to 6 days with any data, and 2 to 5 with data
  in half the pixels. That is thin. One strip with a gap at the river leaves one day fewer.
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
| The token | is sent to two NASA hosts only, and a redirect to the login page stops the run. It is taken out of everything the command says and of every note it writes to the ledger; a token with a space or a line break in it is refused. **As first written, a failed request could carry the token into a ledger note** (section 10); that is mended and tested. The command has written no ledger row with a token in it: it never had one |
| Size | a limit of 400 MB by default, shared between the three kinds. A laser file that would cross its kind's share is dropped after part of it has arrived; those bytes are reported. Elevation windows are reckoned at 4 bytes a cell before they are read. **The default does not load everything:** by the dry run 94 of the 134 windows (the dated strips newest first; the oldest strips and the mosaic are left out) and 70 of the 168 ICESat-2 passes. `--limit-mb 700` would be needed for all |
| Dates | nothing dated on or after 26 August 2026 is asked for or kept |
| Tests | 19, offline, on made-up answers (`tests/fixtures/synthetic/bed_evidence/`, `provenance: synthetic`) |
| **Never run with a token** | so nothing here shows that NASA's services answer as the made-up answers do. The first real run may fail |

**Written later the same day:** the part that lays fetched windows on the river (section 11). It was
missing when this section was first written.

What the owner has to do is in `docs/BED_EVIDENCE.md`.

## 7. Limits kept

- R3a and every limit of the bed design are untouched. R3a was not evaluated again.
- The plan was amended twice, both times before any height was read and both on made-up ground:
  Amendment 1 (a rule that could never be met in a gorge) and Amendment 2 (holes found by the
  refuting agent). R3a's 5 m and 15 m were not touched.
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

One fresh AI agent (model `opus`) was given the plan, the diff and the rules of this run, and was
asked to refute the result. It changed nothing itself. **The headline survived: no height was
compared, every place is `null`, no bed is recommended.** Much else did not. What it found, and what
was done:

| # | Found | How it knew | What was done |
|---|---|---|---|
| 1 | **The token could be written into the ledger**, which is committed to git: the note of a failed request was stored without taking the token out, and held part of the server's answer. A token with a line break in it could also have been printed in an error | ran it against a made-up service that repeats the header | mended: every ledger note is cleaned, the server's text is no longer kept, a token with a space, a break or a quote is refused before any request. Four new tests. No real token ever existed in this run |
| 2 | **"Upper bound" was wrong.** The day counts needed half the pixels, so at 83 of 115 places more days have some data than were reported; and "all days lie in winter" at four barriers did not follow | computed from `coverage.json` | section 3 now gives both counts, and the sentences on the four barriers are corrected here, in `docs/BED_EVIDENCE.md` and under Q3 |
| 3 | The block under Q3 said "3 to 5 days where the beds differ most"; the largest differences have 9 and 12 days, and two cuts between km 12 and 44 have 2 | this report's own tables | corrected in all three places |
| 4 | **A correct bed could be called too deep while the floor was hidden**: a gap elsewhere in the 90 m belt was ignored | ran a made-up slot beside a bench | Amendment 2: the floor counts as seen only if nine tenths of the belt's cells are valid. Tested |
| 5 | **A real dam with a lake behind it was called "false"**: level water shows no rise | ran it | Amendment 2: level water in a place gives `unknown`. Tested |
| 6 | A barrier could be called real from a strip with two seen pieces; "away from mapped works" is coded nowhere | ran it; read the code | Amendment 2: a strip counts at a barrier only with half the pieces seen. **The works rule is still not coded**: the committed map extract holds no works. Listed in gap 291 |
| 7 | **A verdict on a long stretch could rest on 180 m**, and a bed 80 m too deep along 3 km of 7.7 km still "agreed", hidden by the median | ran it | Amendment 2: a witness must read half the pieces of a place, and five neighbouring pieces that are each too high, or each too deep, count against a bed whatever the median says. Tested |
| 8 | One wrong cell could make a bed "too high" through the 30 m mean | ran it | Amendment 2: the 30 m mean uses only cells with support. Tested |
| 9 | Two days "too high" and two days "too deep" gave "against: too high" | ran it | Amendment 2 and code: that is `null`, the witnesses disagree. Tested |
| 10 | **The copy test would miss a fill of just the gap at the floor** (it takes one spread over a whole belt), and it leaves out ASTER GDEM | calculation; the test is not coded | Amendment 2 rewrites it for small windows and adds ASTER GDEM. **Still not coded** |
| 11 | A download that broke off left a cut file, which the next run took as complete | ran it | mended: a file gets its name only when whole. Tested |
| 12 | The size limit was looser than stated: dropped bytes were not counted, the run goes on to the next kind, a server that ignores a range request would have been read whole | ran it; read the code | the text now says what the limit does; dropped bytes are reported; that request no longer reads a body. The reckoning of windows at 4 bytes a cell stays, and is stated |
| 13 | The owner was told "about 283 MB" of windows, but the default loads about 200 MB, mosaic first, and drops the oldest strips | replayed the held catalogue | the strips now load first and the mosaic last; `docs/BED_EVIDENCE.md` says what the default leaves out |
| 14 | Smaller errors: eight deepest cuts printed where the plan says ten; a correlation of 0.31 given for the wrong group; "one pixel each way" where the code tries four; "three tables" where there are five; "the plan's rules as tested code" said too much; "one pixel is wider than the gorge" holds for the mosaic only; Amendment 1 said it loosens nothing, and it does loosen the rule for three wrong cells in a line; the order "rule before product" cannot be shown from git | reading | each corrected where it stood; Amendment 2 corrects the sentence of Amendment 1 |

**What it tried to refute and could not:** the sign and frame of the geoid conversion in the plan
(no code applies it yet); that the 8 m models are not filled, by their guides; that leaving NepalDTM
out follows the plan as written; double counting of one day, in the rules and in the preview counts;
that a gap at the river or a missing far side gives "too deep"; that the plan was committed before
the first preview was fetched (48 seconds, by the ledger) and Amendment 1 before the results; the
figures of the first three tables against the stored files; that the token goes to two hosts only;
and it found no sentence that recommends a bed.

**What it did not check:** the live services; the pages and licences of the sources that were not
the 8 m models; the bed fingerprints; whether value 0 in a preview means no data; the two tables of
deepest cuts row by row; whether strips in the gorge have enough open ground to be tied.

**Not checked by anybody after these corrections:** Amendment 2 and the mended code were tested by
the agent that wrote them, on made-up ground. No second agent has tried to refute them.

## 11. The reading part, tried on made-up valleys

Written on 1 January 2027, after the sections above, by an AI agent; no person has reviewed it. **No
height in this section is real** (`provenance: synthetic`); no finer height is held. The code is
`scripts/bed_evidence_windows.py` and `bed_evidence_points.py`, its rules are Amendment 3 of
[`PLAN.md`](PLAN.md), and the table comes from `scripts/bed_evidence_trial.py` ([`trial.json`](trial.json)).

Each case is a winding gorge with walls of about 39 degrees, a river that falls 3 %, a made-up
GLO-30, SRTM and AW3D30 that close part of the gorge, and three dated strips with noise, a vertical
shift and, by case, a fault. Every case goes the whole way, from a file to a verdict, in 4 valleys.

**Of 192 valleys 63 got the right verdict, 4 a wrong one, and 125 ended as `null` or `unknown`
(65 %).** The share says little about the real river: the cases were chosen to be awkward.

| Made up | Truth | Right | Wrong | Null or unknown | Strips refused | Reason most often given |
|---|---|---|---|---|---|---|
| true floor | right | 4 | 0 | 0 |  |  |
| bed 30 m too high | too high | 4 | 0 | 0 |  |  |
| bed 50 m too deep | too deep | 4 | 0 | 0 |  |  |
| bed 30 m too deep | too deep | 4 | 0 | 0 |  |  |
| bed 12 m too high (inside the limit) | right | 4 | 0 | 0 |  |  |
| slot with walls of 63 degrees | right | 4 | 0 | 0 |  |  |
| real wall 45 m high, seen | real | 4 | 0 | 0 |  |  |
| real wall 30 m high, seen | real | 0 | 0 | 4 |  | a rise in one year only |
| false wall, seen through | false | 3 | 0 | 1 |  | level water: it may be a lake behind a real dam, which shows no rise |
| gap 24 m wide at the floor | right | 0 | 0 | 4 |  | too few witnesses saw the floor |
| gap 24 m wide, bed 60 m too high | too high | 4 | 0 | 0 |  |  |
| a hole 40 m deep by a wrong match | right | 4 | 0 | 0 |  |  |
| a hole 40 m deep by a wrong match, barrier | false | 0 | 0 | 4 |  | the rise starts from a hole in the model, not from the river's floor |
| the same hole, 260 m long | right | 0 | 0 | 4 |  | no unit has a reading here |
| the same hole, 260 m long, barrier | false | 0 | 0 | 4 |  | the floor rises where the valley narrows: smoothing may have raised it |
| the same hole, 320 m long | right | 0 | 0 | 4 |  | no unit has a reading here |
| the same hole, 320 m long, barrier | false | 0 | 0 | 4 |  | the rise starts from a hole in the model, not from the river's floor |
| a narrow slot begins, strips smoothed | right | 4 | 0 | 0 |  |  |
| a narrow slot begins, strips smoothed, barrier | false | 0 | 0 | 4 |  | the floor rises where the valley narrows: smoothing may have raised it |
| strips that lean by 10 m | right | 4 | 0 | 0 |  |  |
| gap 24 m wide at the floor, barrier | false | 0 | 0 | 4 |  | no strip saw the floor here |
| gap filled from GLO-30, bilinear, 24 m wide | false | 0 | 0 | 4 |  | no strip saw the floor here |
| gap filled from GLO-30, cubic, 24 m wide | false | 0 | 0 | 4 |  | no strip saw the floor here |
| gap filled from GLO-30, nearest, 24 m wide | false | 0 | 0 | 4 |  | no strip saw the floor here |
| gap filled from GLO-30, bilinear, moved up 3 m | false | 0 | 0 | 4 |  | no strip saw the floor here |
| gap filled from SRTM, bilinear, 24 m wide | false | 0 | 0 | 4 |  | no strip saw the floor here |
| gap filled from GLO-30, bilinear, laid 4 m off | false | 0 | 0 | 4 |  | no strip saw the floor here |
| gap filled from GLO-30, cubic, laid 4 m off | false | 0 | 0 | 4 |  | no strip saw the floor here |
| gap filled from GLO-30, bilinear, whole belt | false | 0 | 0 | 4 |  | no strip saw the floor here |
| gap filled from GLO-30, bilinear, 24 m wide, bed | right | 0 | 0 | 4 |  | too few witnesses saw the floor |
| gap filled from GLO-30, cubic, 24 m wide, bed | right | 0 | 0 | 4 |  | too few witnesses saw the floor |
| gap filled from GLO-30, nearest, 24 m wide, bed | right | 0 | 0 | 4 |  | too few witnesses saw the floor |
| shifted sideways 10 m | right | 4 | 0 | 0 |  |  |
| shifted sideways 20 m | right | 0 | 0 | 4 | 12 | no unit has a reading here |
| shifted sideways 30 m | right | 0 | 0 | 4 | 12 | no unit has a reading here |
| shifted sideways 10 m, barrier | false | 1 | 0 | 3 |  | level water: it may be a lake behind a real dam, which shows no rise |
| shifted sideways 20 m, barrier | false | 0 | 0 | 4 | 12 | no strip saw the floor here |
| shifted sideways 30 m, barrier | false | 0 | 0 | 4 | 12 | no strip saw the floor here |
| avalanche snow, three winter days | false | 0 | 0 | 4 |  | a rise on days from December to May only: it may be snow or debris |
| avalanche snow, winter days and May | false | 0 | 0 | 4 |  | a rise on days from December to May only: it may be snow or debris |
| avalanche snow, winter days, bed | right | 4 | 0 | 0 |  |  |
| lake behind a real dam | real | 0 | 0 | 4 |  | level water: it may be a lake behind a real dam, which shows no rise |
| lake, the dam 120 m above the listed place | real | 0 | 0 | 4 |  | level water: it may be a lake behind a real dam, which shows no rise |
| lake, the dam 180 m above the listed place | real | 0 | 0 | 4 |  | level water: it may be a lake behind a real dam, which shows no rise |
| lake behind a real dam, bed cut through it | too deep | 4 | 0 | 0 |  |  |
| bridge 12 m wide | false | 3 | 0 | 1 |  | level water: it may be a lake behind a real dam, which shows no rise |
| covered 124 m, mapped as a bridge | false | 0 | 0 | 4 |  | a rise between 5 and 15 m, or gaps at the river |
| covered 124 m, not mapped | false | 0 | **4** | 0 |  |  |

**The wrong verdicts that remain** are all of one kind: a deck or roof over 124 m of river that no
map shows is called a real barrier. In the strips it is one: the ground rises by 40 m on every day.
A rule that stopped it would leave every real dam shorter than about 300 m `unknown`, so the code says
beside every "real" that a person should look at a picture of the place.

**Wrong verdicts that were mended** (the table is the state after that): by the plan as it stood a
hole made by a wrong match turned a false wall into a "real" one in all 4 valleys tried, no false wall
could be called false, and the copy test missed most of a fill at the floor. Section 12 has the rest.

**What the table does not show.** 4 valleys a case is few: a fault that strikes one valley in ten
can be missed. The noise, the gaps and the fills are the writer's idea of them. The same agent wrote
the valleys and the code, and mended the code after seeing where it failed on them.

**One rehearsal on the real river line.** Made-up windows of a mosaic tile, in the mosaic's own
projection, were cut from GLO-30 over km 0 to 15, moved up by 4 m and given noise. With the real masks,
SRTM and AW3D30, read into memory, the code tied them (117 open cells, shift found 4.18 m), and gave
no verdict, because a mosaic is one witness without a day. That shows that the projections, signs and
file formats fit together. It was run before the mends of section 12, and no strip was in it.

## 12. A second refutation, of the reading part

One fresh AI agent (model `fable`) was given the plan, the code and the rules, and was asked to get a
wrong verdict out of it. It changed nothing itself. It got three wrong "real", one wrong "false" and two
wrong "too high", all on made-up ground.

| # | Found | How it knew | What was done |
|---|---|---|---|
| 1 | **A real dam with a lake is called "false"** if its crest lies 120 m or more above the listed place, or if the river is steep and the lake short | ran it: 3 of 3 | the floor is looked at from 600 m above the place, short level stretches count on steep rivers, and "false" needs that part seen. Tested |
| 2 | **A false wall is called "real" where a narrow slot begins** and the strips are smoothed | ran it: 3 of 3 | a climb counts only if the valley does not narrow there. Tested |
| 3 | **A hole longer than 240 m** is called a real wall, and condemns a true bed as too high | ran it: 3 of 3, 2 of 2 | the edge of the hole is looked for over 600 m, and pieces in a hole say nothing about a bed. Longer holes are not recognised |
| 4 | **A leaning strip condemns a true bed** where its far end has little open ground | ran it: 3 of 3 | each 5 km piece is checked on its slopes; one that cannot be checked gives no reading. Tested |
| 5 | **Two rows of the first table proved nothing:** decks and snow were perfectly even, so the copy test removed them. With noise an unmapped deck of 124 m gives "real" | ran it: 2 of 2 | noise added. The deck stays wrong and is stated above. A snow cone that lasts all year would be called real too; stated |
| 6 | **The token could still reach the ledger** in another form (base64, as in an address, in parts) through the words of a failed job or the name of a result; another port of NASA's host would have got it | ran it with a made-up token | none of the server's words are kept, job numbers and file names must have the expected form, every ledger row is checked before it is written, other ports get no token. Tested in six forms and three places. No real token ever existed |
| 7 | **Fills by Lanczos or spline pass the copy test** | ran it; no wrong verdict followed | both added, and checked against GDAL's own resampling. Tested |
| 8 | `laser.json` held a "recommendation" that skipped section 9 of the plan | read | renamed, and `recommended_bed: null` beside it |
| 9 | Amendment 3 changes which photons enter R3a and did not say so | read | said (A3.12) |
| 10 | A scan of the gorge alone is always refused | ran it | said (A3.14). It could decide nothing anyway |
| 11 | Smaller points: open ground "in 3 km" could be 2 km and 14 cells; error messages named incomplete commands; no test with two differing grids; a wrong range for the geoid; the date of the older map extract missing; the account command ended with 0 when every job had failed; section 6 was out of date | ran or read | each corrected. Left as it is: the figure "not R3a" compares a finest-cell floor with a 30 m bed, so a perfect bed scores some 7 m in a narrow gorge |

**What it tried to refute and could not:** the sign and frame of the geoid; the whole path with two
overlapping windows, a mosaic alongside and a place across two pieces; names and keys between the
scripts; the exact token in any output; a true bed under trees of 18 and 25 m; smoothed strips in slots
of 63 and 72 degrees beside a true bed; limits moved without being named (none).

**What it did not check:** the steps on real tiles, the live services, the way the token takes to the
8 m files, its own attacks on GEDI and photons, the counts of open ground in A3.2, side valleys, and a
river line drawn beside the channel. **Its findings were mended by the agent that wrote the code, and
nobody had tried to refute the mends then. Section 13 tries some of them.**

## 13. The whole command on the real river line, with made-up strips

Done on 1 January 2027 by another AI agent (Claude Opus 5.6) that reviewed the code; no person has
reviewed it. Until then `scripts/bed_evidence_answer.py` had never run from start to end. **No height
of the strips is real** (`provenance: synthetic`); the river line, the two beds and the 30 m tiles are.

`scripts/bed_evidence_rehearsal.py` takes the radar ground, cuts the floor of one of the two beds into
it as the truth, and writes three strips with noise and shifts of +4, -3 and +7 m over km 0 to 45, in
the form in which the account command writes them. Then every step runs, in a throwaway copy of the
repository. The record is [`rehearsal.json`](rehearsal.json).

| Trial | Bed that is the truth, 91 places | The other bed | Nine barriers |
|---|---|---|---|
| `patch-breach` is true | 75 agrees, 16 `null` | 55 agrees, 19 too deep, 17 `null` | all `unknown` |
| `lower-of-two` is true | 75 agrees, 16 `null` | 48 agrees, 24 too high, 19 `null` | all `unknown` |
| `patch-breach` is true, a real wall of 45 m at km 15.2, the third strip leans by 24 m | 78 agrees, 13 `null` | 57 agrees, 17 too deep, 17 `null` | all `unknown`; the leaning strip was refused |

**No verdict on a bed was wrong**, the true bed was never spoken against, and the other one only in
the right direction. The shifts were found to 0.2 m.

**What it also shows:**

- **No barrier was decided.** In most, the guard against a lake behind a real dam stopped "false". The
  recorded beds have level steps where hollows were filled, so this truth is more level than a river
  may be; a real floor could do better. The real wall at km 15.2 was not called real: the code took
  its foot for the edge of a hole. All of that errs to `unknown`;
- **"agrees" is a statement about the middle of a place.** A bed agrees where its median lies within
  15 m, with the plan's margin for the tie. At km 0.48 to 0.96 `lower-of-two` lies up to 85 m too deep
  over a few pieces and "agrees" at 30 m (the place became `null`, because 60 m said otherwise).

**The mend of the token guard was tried too**, with a made-up token in 17 forms and eight addresses.
The token went to NASA's hosts only. Seven altered forms are not recognised, such as hexadecimal,
encoded twice, or half a token. They cannot reach the ledger by the ways known, because nothing that a
server writes is kept. With a real token nothing was tried.

## 14. The laser scans from the ground

Done on 1 January 2027 by an AI agent (Claude Opus 5.6); no person has reviewed it. What would be asked
was pushed before a scan was fetched ([`PLAN.md`](PLAN.md), Amendment 4, commit `d4cc9ae`), and so was
the code that reads and judges them (`8bec7b5`, `scripts/bed_evidence_scan.py`). The record is
[`scan.json`](scan.json). No rule was changed after a height was seen.

### The result by the plan

**All four scans are refused by the rule that was written for them (A3.14). No place gets a finding: all
115 stay `null`, all nine barriers `unknown`, and no bed is recommended.**

| Scan | Radar cells | Up (m) | Sideways (m) | By the rule |
|---|---|---|---|---|
| betrawahti_lidar_UTM_45N | under 200 |  |  | refused: too few radar cells under the scan to check where it lies |
| syabru_landslide1_lidar_UTM_45N | under 200 |  |  | refused: too few radar cells under the scan to check where it lies |
| syabru_landslide2_lidar_UTM_45N | under 200 |  |  | refused: too few radar cells under the scan to check where it lies |
| trisuli_lidar_full_scene_UTM_45N | 764 | -3.68 | 15.9 | refused: the scan does not lie where the radar has the slopes |

"Radar cells" are the cells that could check a scan: at least 200 are needed, more than 300 m from the
river. "Up" may be 3 m either way, "sideways" 16 m.

- **Gorge scan.** It stands 3.7 m lower than the radar's ground: that refuses it. It also seems shifted to
  the west-south-west by 15.9 m, a hair inside the limit. Which limit breaks depends on the cells taken: on the
  western, eastern, southern and northern half of them, fitted for information, the sideways shift is 17 to
  24 m and the height -5.1 to -0.4 m. At least one of the two limits breaks each time.
- **The check uses less ground than the rule names.** The code knows the distance from the river only within
  1.5 km of it, and takes no radar cell beyond; that was so before the scan came. With all cells the refuting
  agent found -7.6 m and 16.1 m, a firmer refusal. It was left as it is.
- **Who is off is not known.** The refuting agent found the scan 12 to 18 m west against GLO-30, and against
  SRTM and AW3D30 as well, which speaks against the radar as the cause. What is left: the scan's own survey, or
  the view of a scanner that sees trees and cliffs from one side. The height may also have changed: slopes came
  down in the earthquake of 2015. The rule only says that the place of this scan could not be confirmed.

### The height reference

| Step | Source | Value |
|---|---|---|
| What the file's heights mean | data page: "Vertical: WGS 84 Ellipsoid"; survey report: "Vertical: WGS1984" | height above the ellipsoid |
| Horizontal | data page, report and the file's own header | UTM zone 45N, EPSG 32645 |
| EGM2008 geoid above the ellipsoid in the gorge (28.09 N, 85.20 E) | PROJ grid `us_nga_egm08_25.tif` | -39.03 m |
| So | height above EGM2008 = height above the ellipsoid + 39.03 m | the scan's numbers go **up** |
| Does it fit? | against the radar's slopes | -3.7 m. Without the step it would be about -43 m |

So the documents are right about the ellipsoid. No mix-up of height references explains the 3.7 m.

### Place by place

The words are those of Amendment 4. Because the scan is refused, the table stands **apart from the
plan**, and its words are in inverted commas. Here they say the same as the plan does: nothing.

| Place | Pieces | Read | Floor seen | `patch-breach` | `lower-of-two` |
|---|---|---|---|---|---|
| beds differ km 48.18 to 48.36 | 3 | 0 | 0 | "silent": nothing was read here | "silent": nothing was read here |
| cut of patch-breach km 46.14 to 46.38 | 4 | 0 | 0 | "silent": nothing was read here | "silent": nothing was read here |
| cut of patch-breach km 47.4 to 47.58 | 3 | 3 | 0 | "silent": read only beside mapped works, where nothing is judged | "silent": read only beside mapped works, where nothing is judged |
| cut of lower-of-two km 45.84 to 46.44 | 10 | 0 | 0 | "silent": nothing was read here | "silent": nothing was read here |
| cut of lower-of-two km 47.16 to 47.34 | 3 | 0 | 0 | "silent": nothing was read here | "silent": nothing was read here |
| cut of lower-of-two km 47.4 to 47.58 | 3 | 3 | 0 | "silent": read only beside mapped works, where nothing is judged | "silent": read only beside mapped works, where nothing is judged |
| cut of lower-of-two km 48.18 to 48.42 | 4 | 0 | 0 | "silent": nothing was read here | "silent": nothing was read here |
| cut of lower-of-two km 48.54 to 48.72 | 3 | 0 | 0 | "silent": nothing was read here | "silent": nothing was read here |
| cut of lower-of-two km 49.02 to 49.26 | 4 | 0 | 0 | "silent": nothing was read here | "silent": nothing was read here |
| cut of lower-of-two km 49.5 to 49.98 | 8 | 0 | 0 | "silent": nothing was read here | "silent": nothing was read here |

Of the Syabrubesi scans, the first has its outline over the first 60 m of the cut of `patch-breach` at
km 31.38 to 32.16 and read nothing there; the second lies off the river. The Betrawati scan lies over
km 55.0 to 56.0, where nothing is judged.

**The scan agrees with neither bed, contradicts neither, and is silent at all ten places.** Two reasons
are new, and both were missed when the places were listed:

- **The outline was misleading.** By the data page it is a box of 5.9 by 5.2 km, held open by distant
  slopes. Within 90 m of the river the scan has heights only at about km 47.3 to 48.1, and not on the
  river itself in most of that. At eight of the ten places, `beds differ km 48.18 to 48.36` among them, it
  read nothing at all.
- **Mapped works close the stretch.** Km 47.34 to 48.78 lies near "Upper Trishuli-3 Hydropower Project" and
  a mapped bridge, and the plan gives no finding beside works (A3.7). In the map these works are two stretches of an underground tunnel,
  laid by the middle of their outline 275 and 456 m from the river; no dam or weir is mapped here. The rule
  counts any hydropower way, so **no finer data of any kind can
  get a finding at km 48.18 to 48.36**, the one place here where the beds differ by more than 15 m (gap 321).

### Not by the plan: what the heights look like

**This is no evidence by the plan and was not used for any finding.** The check of A3.14 is left out and
nothing is shifted. The copy test still takes its cells away first, as the plan says; what stood there before
is in a column of its own. The floor was seen in none of the 13 pieces of 60 m in either scan.

**The gorge:**

| km | Lowest (m) | Off the line (m) | Before the copy test: lowest, off (m) | Belt with data | 30 m mean (m) | `patch-breach` minus lowest, 60 / 30 m | `lower-of-two` minus lowest, 60 / 30 m |
|---|---|---|---|---|---|---|
| 47.37 | 1061.2 | -55 | 1061.2, -55 | 16 % | none | -62.3 / -62.3 | -66.6 / -66.6 |
| 47.43 | 1025.1 | -22 | 1025.1, -22 | 39 % | 1076.3 | -26.2 / -26.2 | -30.4 / -30.4 |
| 47.49 | 993.4 | -36 | 993.4, -36 | 52 % | 1021.6 | -5.7 / +0.3 | -10.3 / -5.7 |
| 47.55 | 987.9 | -28 | 987.9, -28 | 19 % | 1011.7 | -6.2 / -3.0 | -6.3 / -4.8 |
| 47.61 | 977.9 | -14 | 977.9, -14 | 42 % | 983.4 | +0.9 / +0.9 | -1.5 / +0.9 |
| 47.67 | 969.4 | -7 | 969.4, -7 | 54 % | 973.7 | +8.1 / +6.4 | +4.9 / +5.3 |
| 47.73 | 966.0 | -8 | 966.0, -8 | 50 % | 968.2 | +6.3 / +6.3 | +6.3 / +6.3 |
| 47.79 | 965.6 | -1 | 965.0, +5 | 58 % | 971.0 | +4.9 / +4.9 | +4.0 / +4.0 |
| 47.85 | 966.6 | -57 | 963.5, +0 | 35 % | 976.0 | +2.5 / +1.8 | +1.0 / +1.0 |
| 47.91 | 961.2 | -21 | 961.2, -21 | 36 % | 973.3 | +5.2 / +5.2 | +4.6 / +4.6 |
| 47.97 | 961.7 | -27 | 961.7, -27 | 28 % | 989.7 | +3.5 / +2.9 | +1.6 / +1.6 |
| 48.03 | 979.5 | -59 | 979.5, -59 | 18 % | none | -15.5 / -16.0 | -17.6 / -19.2 |
| 48.09 | 1016.5 | -86 | 1016.5, -86 | 3 % | none | -56.0 / -56.0 | -60.9 / -60.9 |

- At km 47.6 to 48.0 the lowest surfaces lie within 27 m of the line (before the copy test). There the beds
  lie between 1.5 m below and 8.1 m above them, and differ from each other by at most 3.2 m. If the scan does
  stand 3.7 m too low, part of that goes away. It does not tell the beds apart.
- At the other six pieces the lowest surface lies 22 to 86 m off the line: valley side, not river. A bed far
  below it is what any bed would show there.
- From km 47.7 to 47.9 the lowest heights fall from 966.0 to 961.2 m along the river. They may be the water,
  a bar beside it or bushes. **No height here is called the bed of the river.**

**Betrawati,** where no place is judged:

| km | Lowest (m) | Off the line (m) | Before the copy test: lowest, off (m) | Belt with data | 30 m mean (m) | `patch-breach` minus lowest, 60 / 30 m | `lower-of-two` minus lowest, 60 / 30 m |
|---|---|---|---|---|---|---|
| 55.11 | 766.4 | +58 | 766.4, +58 | 6 % | none | -18.4 / -18.9 | -18.4 / -18.9 |
| 55.17 | 748.7 | +18 | 748.7, +18 | 55 % | 759.0 | -2.3 / -3.0 | -2.3 / -3.0 |
| 55.23 | 744.2 | +31 | 744.2, +31 | 41 % | 772.5 | -0.9 / -0.9 | -0.9 / -0.9 |
| 55.29 | 739.1 | +19 | 739.1, +19 | 35 % | none | +0.3 / +0.3 | +0.3 / +0.3 |
| 55.35 | 736.3 | +29 | 736.3, +29 | 52 % | 740.5 | +1.9 / +1.9 | +1.9 / +1.9 |
| 55.41 | 735.1 | +48 | 735.1, +48 | 48 % | 735.7 | -0.1 / +1.5 | -0.1 / +1.5 |
| 55.47 | 734.1 | +60 | 733.9, +59 | 18 % | 737.1 | -1.1 / -0.2 | -1.1 / -0.2 |
| 55.59 | 730.2 | +38 | 730.2, +38 | 10 % | none | -0.0 / -1.5 | -0.0 / -1.5 |
| 55.65 | 728.1 | +15 | 728.1, +15 | 33 % | 735.4 | +0.3 / -0.5 | +0.3 / -0.5 |
| 55.71 | 726.0 | +9 | 726.0, +9 | 48 % | 728.4 | +1.4 / +1.0 | +1.4 / +1.0 |
| 55.77 | 728.3 | +56 | 728.3, +56 | 14 % | none | -2.5 / -3.0 | -2.5 / -3.0 |
| 55.83 | 736.0 | +58 | 736.0, +58 | 25 % | none | -10.9 / -11.6 | -10.9 / -11.6 |
| 55.89 | 786.0 | +81 | 786.0, +81 | 13 % | none | -61.9 / -61.9 | -64.4 / -63.8 |

- From km 55.2 to 55.8 the beds lie within 3 m of the lowest surface seen, 9 to 60 m off the line. The two
  beds are the same there, so it tells nothing about the choice.

### The second program

`scripts/bed_evidence_scan_check.py` shares no code with the first. It read the gorge file again from its
source, checked its sha256 against the ledger, and took one 60 m piece at each of the three places that
Amendment 4 names:

| Place | Piece | Second program | First program |
|---|---|---|---|
| km 48.18 to 48.36 | km 48.24 | nothing believable | nothing |
| km 45.84 to 46.44 | km 46.14 | nothing believable | nothing |
| km 47.40 to 47.58 | km 47.46 | 954.52 m above the ellipsoid, 993.39 m above EGM2008, 36 m off the line, 5 points in the cell | 993.39 m, 36.2 m off |

**They agree, but only one of the three places has a height to compare.** The places were fixed before
it was known where the scan has data. The file was the same by its sha256, and both decoders rest on the
same library (`lazrs`).

### What was expected, and what came

| Expected in Amendment 4 | Came |
|---|---|
| 1. The gorge scan is refused, 60 to 40 | refused |
| 2. The other three are refused for too few radar cells | refused, for that |
| 3. The ellipsoid is right: within 5 m of the radar | yes, 3.7 m; with the cells beyond 1.5 km from the river it would be 7.6 m, and no |
| 4. Silent at eight or more of ten places | silent at all ten |
| 5. The floor seen in under a tenth of the pieces | in none |
| 6. "Agrees" and "too deep" nowhere | nowhere, and "too high" nowhere either |
| 7. Q3 stands where it stood | it does |

**Not foreseen:** that the outline says so little about where the scan has data, and that mapped works
close the one place that mattered.

### What in the code broke on the real files

None of these touches a number of a rule.

| # | Mend | Checked by |
|---|---|---|
| 1 | The reader took text files; the scans are LAZ. They are decoded in memory (`laspy`, `lazrs`; not in the lock file, named in the command) | the header's projection must be EPSG 32645; the second program decodes the records by itself |
| 2 | 61 million points: cells are now made from blocks of points | a made-up cloud gives the same cells, to the bit, as the code of Amendment 3, in one block and in seven |
| 3 | The reason for a scan said "only the mosaic", and a note about the licence of the 8 m strips was put on a record that holds none | test |
| 4 | The first version of the new table left out the places where nothing was read, and gave "too few pieces" as the reason beside mapped works | found on the real file by the agent that wrote it; mended after the heights were seen. It changes reasons and rows, no value |

**A fault of a rule, left as it is:** the copy test took 87 cells of real laser ground in the gorge, at about
km 47.8 to 48.0, and 67 at Betrawati for a copy of AW3D30. In the gorge the boxes of 80 m did it (Amendment 2): on
a flat floor two honest measurements differ by an even amount. Without that test the floor would still have been seen
in no piece, but at km 47.85 the lowest height is 3 m lower and on the line. For the 8 m
strips it can cost readings on flat ground (gap 322).

### Limits of this run

- The four files were read in memory: 986 MB, and the gorge file once more for the second program.
- **The limit of 700 MB was passed.** In all about 800 MB were written to disk (30 m tiles 390, layers of
  the beds 162, files made from the scans 244), of which 200 MB were points beside the Betrawati scan that
  nobody needed. Most was deleted again during the run.
- The licence: CC0 by the data page and the DataCite record, "Not Provided" by the survey report. No point
  was committed. `scan.json` holds the lowest heights of 26 pieces of river, their 30 m means and figures made from them.

### A refutation by another agent

One fresh AI agent (model `fable`) got the plan, the diff and the rules, and was asked to refute this. It
changed nothing. **The result stood: four scans refused, 115 places `null`, nothing for either bed.** It rebuilt the
cells, the fit, the flagged stretch and the gorge readings with its own code: ten of 13 came out the same, two differ (row 1)
and it did not name the thirteenth.

| # | Found | How it knew | What was done |
|---|---|---|---|
| 1 | **The table of the gorge was printed after the copy test had taken cells away, and did not say so.** A sentence here called the river level from km 47.7 to 47.9; before that test the heights fall by 5 m | rebuilt the cells | a column added, the sentence corrected |
| 2 | **The "mapped works" are an underground tunnel,** not a structure on the river, and this page spoke of their pond | read the map extracts; checked again | said here, in `docs/BED_EVIDENCE.md` and gap 321. The rule stays |
| 3 | "Nine of ten places" without a height; it is eight | the record | corrected here and in gap 323 |
| 4 | "Not a matter of decimals" said too much, and the plain page read as if both limits were broken | fitted it in several ways | both corrected |
| 5 | The check leaves out radar cells more than 1.5 km from the river; with them -7.6 m | ran it | said above; code left |
| 6 | The scan is off against three 30 m models, not only the radar | ran its own search | said above and in gap 323 |
| 7 | The Betrawati readings were in the record and not on this page; the record was said to hold 13 heights | read | table and sentence added |
| 8 | Seven derived files lay 5 to 14 minutes without a ledger row, and their rows carry the time of the row | the ledger | the script now writes the row at once; the ledger is append-only, so those rows stay |
| 9 | Small: "no place that matters" was too short for the first Syabrubesi scan; the box of 5.9 km is the page's, the held cells span 5.4 by 4.8 km | ran | worded anew |

**What it did not check:** the licence pages, the file header and the source's hashes (it downloaded nothing), the
patch tests, and whether a surface is water or ground. Rows 1 to 3 were checked again by the agent that corrected them;
rows 5 and 6 rest on the refuting agent alone.
