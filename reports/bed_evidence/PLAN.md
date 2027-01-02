# Finer elevation models against serac's river beds: plan

Written on 1 January 2027, **before any height of a finer model was read, fetched or compared with a
river bed**. An AI agent (Claude) wrote it. No person has reviewed it. It changes no bed, no rule and
no limit, builds no new bed and runs no solver.

## 1. Why

The runout model needs the ground of the Langtang corridor. Two repaired beds meet launch condition
L11, `lower-of-two` and `patch-breach`, and in places they differ by more than 100 m. On 1 January
2027 the owner was asked to accept one (question Q3 of `docs/OWNER_DECISIONS.md`) and answered: wait
for more evidence. Satellite levels were compared already (`reports/river_levels/`). They can show
that a bed is too high. They barely test whether a bed was cut too deep, and four of the nine
barriers that the bed design suspects have no level at all.

Every bed is made from elevation models with cells of 30 m. A model with finer cells, made from other
measurements, could look into the gorges. This plan says how such models are looked for, what makes
one usable, and how it is read. **"None can be had" and "it cannot tell" are allowed results.**

## 2. What had been seen when this was written

**The earlier results were known.** The agent that wrote this plan had read, on the same day:

- the bed design and its results (`reports/runout_bed/DESIGN.md`, `RESULTS.md` sections 12 and 13):
  where the beds differ, which places decide, and what each bed rests on;
- the plan and the results of the river levels (`reports/river_levels/`), with every verdict: that
  no bed passes R3a at both grids, that the levels speak against `patch-breach` at km 12.3 to 14.2
  and at the barriers at km 11.9 and 42.3, and that `lower-of-two` follows the source that agrees
  best with the levels.

So nothing here is blind to which bed the earlier evidence leans towards. That cannot be undone. It
is why every rule below is fixed before a finer height is read, and why the rules are built so that
a finer model can speak against either bed, in either direction.

Seen of the finer models, and no more:

- NASA's public catalogue (CMR): the names, days, outlines and sizes of the High Mountain Asia 8 m
  files over the corridor's box (2 mosaic tiles, 53 along-track strips, 3 cross-track strips);
- that their data addresses redirect to NASA's login page without an account;
- their user guides (NSIDC), for the height reference, the handling of gaps and the stated accuracy;
- that a small public preview picture exists for each file, and that in the two mosaic previews
  about one pixel in six has the value 0. No preview was laid over the river or over a bed.
- what a web search found up to the moment of writing (section 3 and `SOURCES.md`).

**Not seen:** any height of any finer model, at any place; any preview beside the river line; any
arrival time or reach at Langtang.

## 3. Sources, and what makes one usable

`reports/bed_evidence/SOURCES.md` lists every candidate that was found, also the useless ones, with
what it measured and when, its cell size, its coverage, its licence as read at its source, its size
and whether it needs a login. It is finished before any height is compared.

A source is **used for heights** only if all of this holds:

- **U1. Before the event.** Every measurement in it was taken before 26 August 2026, 00:00 UTC. A
  product with no stated acquisition date is not used.
- **U2. Independent.** It is not GLO-30, SRTM, ASTER GDEM or AW3D30, and not made from them:
  NASADEM, MERIT, FABDEM, the TanDEM-X products at 12, 30 or 90 m (GLO-30 is made from the same
  radar data), the commercial 2.5 and 5 m AW3D (AW3D30 is made from it), and any resampling of
  these. ASTER stereo time series are not independent of ASTER GDEM and are not used.
- **U3. Not filled from them, or the filled cells can be told apart.** The source's own paper or
  guide must say how gaps were treated. If gaps were filled from a coarser model, the source is used
  only where it carries a mask of filled cells. Section 6 adds a test on the data themselves.
- **U4. Height reference stated.** Ellipsoid or a named geoid. A "metres above sea level" with no
  reference is treated as a printed level was (limit 20 m, never a verdict by itself).
- **U5. Licence read at the source** in this session, and it allows this use. What the licence says
  about passing data on decides whether derived figures are committed.
- **U6. Open without an account,** for this run. What needs an account is prepared (section 12) and
  not touched: no account is made, no login is used, no token is asked for or looked for.

## 4. One frame for every height

Everything is compared as height above the EGM2008 geoid, which is what GLO-30 and all beds use.

| Source | Its reference | Conversion |
|---|---|---|
| High Mountain Asia 8 m models | WGS84 ellipsoid, by their user guide | minus the EGM2008 geoid height at the cell, from the PROJ grid `us_nga_egm08_25.tif` (bilinear), the same grid and code as for ICESat-2 |
| Any other finer model | as its own paper states | to EGM2008 through the ellipsoid, with the PROJ grids; if it stands on EGM96, plus EGM96 minus EGM2008 at the cell |
| The beds | GLO-30's EGM2008 | none: the beds are taken as built |

An ellipsoid height is never compared with a geoid height. The geoid height applied must lie between
minus 60 m and minus 20 m, as before, or the run stops.

**The user guide says that these models are not tied to the ground:** each strip has its own shift,
stated as under 5 m for most sensors and more for one. So each file is tied and checked by itself.
A **unit** is one strip, or one mosaic tile.

**The check on open ground, away from the river, and against no bed.** For each unit, before any
height of it is read within 300 m of the river line:

- **Reference A, the laser.** ICESat-2 ground heights (ATL08, already held, converted as in the river
  levels plan) where the canopy is under 2 m. The unit's value is the median of its valid cells
  within 50 m of the segment's centre.
- **Reference B, the radar where it is its own data.** Raw GLO-30 cells that are TanDEM-X data by
  the filling mask, with a stated height error of at most 2 m. The unit's value is the mean of its
  cells under the 30 m cell, where at least three quarters of them are valid.
- For both: ground sloping less than 10 degrees in GLO-30, more than 300 m from the river line, and
  below 3,800 m, to keep off glacier ice and most snow.
- **The tie.** The unit's vertical shift is the median of unit minus reference: from A if A has at
  least 30 points, else from B if B has at least 200 cells. Otherwise the unit is **not tied** and
  gives no height. The shift is taken off the whole unit. It is one number per unit. Nothing is
  tilted, warped or fitted to the river.
- **Refused:** a unit whose shift is more than 30 m either way (a height reference is probably
  mixed up, and the run stops until it is found), or whose spread after the shift is more than 5 m
  (1.4826 times the median absolute deviation).
- **Cross-check.** Where a unit is tied by A, its median difference to B is reported. More than 3 m
  means that laser and radar disagree about open ground there, and the unit is marked.
- **Sideways shift.** It is measured against reference B on slopes of 10 to 40 degrees (the
  dependence of the height difference on the direction of slope) and reported. It is not corrected.
  A unit shifted sideways by more than 16 m, two of its cells, is refused. Below that, the lowest
  ground in a belt of 90 m either side of the river hardly depends on it; the place of a reading
  along the river is uncertain by as much.

Tying a unit to GLO-30 on open ground does not make it say what GLO-30 says in the gorge: between
km 6 and km 45 nine tenths of the gorge floor in GLO-30 are patches from other products, and
reference B uses none of them.

## 5. What a finer model may and may not decide at a narrow gorge floor

These models are made by matching two satellite pictures. They are **surface** models: they give the
top of whatever the pictures show.

| At the gorge floor | What it does to the model | What follows here |
|---|---|---|
| Shadow | the two pictures cannot be matched: a gap, or a wrong height | a gap is a gap: nothing is read into it. A low that stands alone is not believed (section 6) |
| Water | no texture to match: a gap or noise. Where matched, it is the water surface, not the bed | the bed lies below by an unknown depth. Inside the 15 m limit outside ponds; a pond behind a dam can be deeper |
| A wall hiding the floor from one picture | a gap exactly at the river | the lowest height beside the gap lies above the floor. It bounds the floor from above and no more |
| Trees and bushes | the surface is the canopy | the reading is too high. It can make a bed look too deep, never too high |
| A bridge | the deck, a narrow line above the river | one or two cells wide. Section 6 asks for neighbours, and the committed map extract has no bridges, so one cannot be flagged |
| Snow, and avalanche snow lying across a stream | the snow surface. Several strips are from winter | a rise of the floor on winter days only is not a barrier (section 8) |
| Smoothing | matching works on patches of pictures, so a slot narrower than a few cells is rounded off | the reading is too high in a narrow slot. Same direction as trees |
| Holes filled from a 30 m model | the model would repeat what the beds are made of | the guides of the 8 m models say that nothing was filled. Section 6 tests it on the data |
| A false start | the pictures were first laid onto SRTM before matching. Where SRTM is wrong by a hundred metres the matching may fail | that shows as a gap, not as SRTM's height. It is one reason why gaps at the false walls would be no surprise |
| Time | the pictures are from 2002 to 2016 | nothing is said about change since, and nothing about works built later |

So, as with the laser:

- **the lowest believable surface near the river bounds the river from above.** A bed that stands
  above it is too high there.
- **a bed can be shown too deep only where the model saw the floor itself,** with no gap at the
  river and ground rising on both sides. Even then trees, smoothing and water make the reading too
  high, each by an unknown few metres. All of these make a bed look too deep. So "too deep" gets a
  wider margin than "too high" (section 8), and it is the weaker finding of the two.
- **a real dam with a lake behind it does not show as a rise.** The water is flat up to the crest.
  It shows as a floor that lies far above a bed which was cut through the dam: "too deep".
- **a finer model cannot say where the bed is under water,** how thick a deposit is, or whether a
  wall of 2016 still stood in 2026.

## 6. Reading a floor from a finer model

The frame along the river is serac's own, as in the river levels plan: the committed river line, the
belt of 90 m either side, and steps of 60 m along the river ("bins").

**Cells copied from a 30 m model are dropped first.** In each bin's belt, the unit is compared with
raw GLO-30, SRTM and AW3D30, each brought to the unit's cells bilinearly and to EGM2008. If the
differences to one of them have a spread under 0.5 m over at least 100 cells, the unit repeats that
source there, whatever its guide says: the bin gives no reading for that unit, and the case is
listed. A matched model differs from any 30 m model by metres on steep ground.

**Supported low.** A cell counts only if at least 3 of its 8 neighbours are valid and within 3 m of
its height. The unit's **floor reading** in a bin is the lowest such cell in the bin's belt. A bin
with none has no reading.

**The floor was seen** in a bin if all of this holds: every cell within 24 m of the lowest
supported cell is valid; at least four fifths of the cells within 30 m of the river line are valid;
and across the river, on each side of the lowest cell, a valid cell within the belt stands at least
3 m higher. Otherwise the reading is **one-sided**: it bounds the floor from above and can never
show a bed to be too deep.

**Like with like.** A bed's cell of 30 or 60 m stands for the mean ground under it. The lowest 8 m
cell of a V-shaped gorge lies below any such mean. So two readings are kept per bin and unit:

- `fine`: the lowest supported cell, as above;
- `coarse`: the unit averaged to cells of 30 m first (at least three quarters valid), then the
  lowest value in the bin's belt.

**The bed's side** is the floor profile of `DESIGN.md`, as in the river levels plan: the lowest
value of the bed within 90 m of the river line in each bin, at 60 m and at 30 m.

In one bin, for one unit and one bed:

- the bed is **too high** if bed minus `coarse` is more than 15 m;
- the bed is **too deep** if the floor was seen and `fine` minus bed is more than 15 m plus three
  times the unit's spread on open ground (section 4);
- the bed is **within** if the floor was seen, bed minus `coarse` is at most 15 m, and it is not too
  deep.

"Too high" uses the reading that favours the bed, and so does "too deep". The 15 m is R3a's own.

Works on the river are flagged as before (1 km upstream to 300 m downstream of a mapped dam or
hydropower way) and shown apart.

## 7. Witnesses

- A **witness** is one unit at one place, if it has a reading in at least 3 bins of the place, or in
  half of its bins where the place has fewer than 6.
- **Strips of the same day are one witness** at a place. They come from one overflight.
- **A mosaic tile is never a second witness.** It is a weighted mean of the strips and has no date.
  It is read and shown. It counts as one witness only at a place where no strip is a witness, and
  then the place has one witness, which decides nothing (section 8).
- A statement about a place needs witnesses on **two different days**; for a barrier, in **two
  different years** (section 8).
- A finer model and the laser levels of 1 January are independent of each other. The earlier
  verdict at a place is printed beside the new one and is not merged into it.
- The value of a witness for a bed is the median over its bins in the place: of bed minus `coarse`
  for "too high" and "within", and of `fine` minus bed over its bins with a seen floor for "too
  deep" (at least 3 such bins, or half).

## 8. The rules

**For a bed at a place:**

- **The finer models speak against the bed: too high.** At least 2 witnesses on different days
  have it too high, and no witness with a seen floor has it within.
- **The finer models speak against the bed: too deep.** At least 2 witnesses on different days, each
  with a seen floor, have it too deep, and no witness with a seen floor has it within.
- **The finer models agree with the bed.** At least 2 witnesses on different days, each with a seen
  floor, have it within, and none has it too high or too deep.
- **`null`, with its reason,** in every other case: no unit reaches the place; gaps at the river;
  one day only; the witnesses disagree; units not tied.

**For a suspected barrier.** The bed design lists nine places where every 30 m source shows the
floor rising by 14 to 45 m along the river. For each unit with a seen floor, the **rise** is the
largest amount by which a bin further down the river stands above a bin further up, within 300 m up
and down the river of the barrier, on the `fine` reading.

- **False.** At least 2 witnesses on different days see the floor in at least four fifths of the
  bins, with no two neighbouring bins unseen, and their rise is at most 5 m; and no witness has a
  rise of 15 m or more. The floor falls through where the 30 m sources draw a wall.
- **Real.** At least 2 witnesses from different years have a rise of at least 15 m between bins with
  a seen floor, away from mapped works; and no witness that sees the floor right through has a rise
  of at most 5 m. "Real" means that the surface along the mapped river rises: rock or debris that
  the river passes under or round, or a river line drawn off the channel. It is not proof of a dam.
- **Real, as a dam with water behind it,** is not read from a rise (section 5). It shows as every
  bed being too deep upstream of the crest, and is reported under that rule.
- **Unknown,** with its reason, in every other case. That includes a rise between 5 and 15 m, a rise
  on winter days only, witnesses that disagree (the valley may have changed between them), and gaps.

The 5 m and 15 m are R3a's own two limits. A barrier called false supports every bed that cuts it,
and all six do at most of the nine. A barrier called real speaks against every bed that cuts it.

**Where the judging is done**, fixed here and computed from the beds alone before any finer height
is read:

1. the nine barriers: km 5.7, 11.1, 11.9, 15.2, 24.3, 35.1, 36.3, 38.8 and 42.3, each 300 m up and
   down the river;
2. the four other deciding places of the river levels plan: km 12.3 to 14.2, 17.1 to 18.3, 21.9 to
   23.2 and 50.7 to 51.3;
3. **where the two beds differ most:** every stretch in which the floors of `patch-breach` and
   `lower-of-two` differ by more than 15 m at 60 m or at 30 m. Bins less than 180 m apart are one
   stretch, and a stretch is at least 180 m long;
4. **the deepest cuts:** for each of the two beds and each grid, every stretch in which the bed's
   floor lies more than 14.1 m (the design's "error") below the floor of today's bed at the same
   grid, merged the same way. All are judged, and the ten deepest of each bed are printed.

The basin at km 14.8 lies 428 m off the river. It is shown (does the unit have a closed hollow
there, and how deep) and not judged.

## 9. R3a and every limit stay as they are

- R3a names "independent river or ground levels (ICESat-2, GEDI or surveyed)". A surface model made
  from pictures is none of these. **R3a is not evaluated again with finer models**, and its outcome
  of 1 January stands: no bed passes at both grids.
- The same statistic (median absolute difference over places, share within 15 m), taken on the seen
  floors of the finer models, is reported as **"not R3a"**, for information.
- No limit is moved: 5 m, 15 m, 14.1 m, the 20 m for printed levels, the limits of L11.

**This work recommends a bed only if all of this holds:**

1. R3a, as evaluated on 1 January or again with new levels under the river levels plan as it
   stands, passes for that bed at both grids, in all three variants of that plan, and fails for the
   other;
2. over the stretches of section 8, number 3, at least two thirds of the river length has a verdict
   other than `null` for both beds;
3. nothing speaks against that bed, too high or too deep, at any place of section 8, in this work
   or in the results of 1 January, at either grid; and something does against the other.

**With the levels held today, point 1 fails, so this work can recommend no bed whatever the finer
models show.** It can still say where they speak against a bed or agree with it. The choice is the
owner's either way.

## 10. Preview pictures

NSIDC serves a small shaded picture of each 8 m file without a login. A picture of shading holds no
height. It is used for one thing: **where a file has data at all.**

- A pixel of value 0 is taken as a gap. That is an assumption about how the pictures were made; it
  is checked on the strips, whose pictures must be 0 outside the outline that the catalogue gives.
- A picture is laid onto the ground by the outline of its file from the catalogue. How well that
  fits is checked by comparing its shading with shading computed from GLO-30 over the whole picture;
  no bed is involved.
- Reported per place of section 8 and per file: the share of preview pixels within 250 m of the
  river line that are not gaps, and the day of the file.
- **A preview can show that a file has nothing at a place. It cannot show that the floor was seen:**
  one pixel of the mosaic previews is about 160 m wide, wider than the gorge. So previews give no
  verdict of section 8. They say how many days of strips an account would be likely to add at each
  place, and that number is called an upper bound.

## 11. Fetching

- At most 500 MB in all for this work, at most two processes, one request at a time to each server,
  with a generic client name. In windows where the server allows it.
- Each file gets a ledger row: address, time, sha256, size and licence. Raw files go to
  `data/raw/bed_evidence/` (not in git). `data/raw/river_levels/` is only read.
- Nothing is fetched that was acquired on or after 26 August 2026.

## 12. What an account would add, and how it is read then

A free NASA Earthdata account opens three things. One command fetches them
(`scripts/bed_evidence_earthdata.py`); it was written without an account and has never run against
the live services.

- **The 8 m models themselves.** They are read by this plan, to the letter. The first act is the
  check of section 4, then the copy test, then the readings.
- **The original ICESat-2 photons,** also for the crossings that were left out on 1 January. They
  are read by the river levels plan as it stands, all three variants, and R3a is evaluated again.
  The photons already held came through another service; where both exist for a pass, they are one
  witness, and the original files are the ones used.
- **GEDI.** Its footprint is 25 m wide and it is weak on steep ground. **How a GEDI height is read
  at the river is not fixed here.** It must be fixed in an amendment to this plan, written after the
  files are held and before any GEDI height is compared with a bed.

Whoever runs that must say again, in an amendment, what had been seen by then: this plan's null
results, and the previews.

## 13. A check by someone else

When the results are written, one fresh AI agent with another model gets this plan, the diff and the
run's rules, and tries to refute the result: a height reference mixed up, a model that is secretly
filled from one of the four sources, a slope or a bridge read as the floor, one witness counted
twice, a preview read as a height, a place passed over in silence. What it finds is corrected and
listed.

## 14. What is not done

- No bed is changed, built anew or tuned. The two beds and today's bed are computed again from the
  repository's unchanged code and inputs, only to be read, and their fingerprints are compared with
  `reports/runout_bed/l11.json`.
- No run of the solver. No observation of the event of 26 August 2026 or of its deposits.
- Nothing is interpolated between readings, and no reading is turned into a bed.

---

# Amendment 1 (1 January 2027, before any height of a finer model was read)

The text above is kept as written. Where the two differ, this holds.

**Seen since the plan:** the preview pictures were fetched and laid on the river, as section 10
allows; they hold no height. The rules of section 6 were coded and tried on a made-up valley
(`tests/unit/test_bed_evidence_report.py`, every height invented). **No height of any finer model
had been fetched or read, and none is held.**

**A1. A supported low needs 2 close neighbours, not 3.** Section 6 asked for 3 of a cell's 8
neighbours within 3 m. On the made-up valley, with walls of 39 degrees, no cell passed: on a
uniform slope steeper than about 20 degrees, and on the floor of a V-shaped gorge one cell wide,
only the two neighbours along the contour, or up and down the river, lie within 3 m. The gorges
here are steeper than that, so the rule as written would have given no reading where readings
matter most. It is now: **at least 2 of 8 neighbours valid and within 3 m.** A lone wrong cell still
has none. A wrong patch of several cells passed the old rule too, and passes this one; what guards
against it is that a statement needs two days.

This was found by the test and not by any data. It makes readings possible; which bed that favours
is not known.

---

# Amendment 2 (1 January 2027, before any height of a finer model was read)

The text above is kept as written. Where the two differ, this holds.

**Seen since Amendment 1:** the search reports and `SOURCES.md`; the floors of the beds, recomputed
to list the judged places; the preview pictures laid on those places. **Still no height of any finer
model had been fetched or read, and none is held.** A second AI agent was asked to refute the work.
It ran the coded rules on ground that it made up and found holes in them
(`RESULTS.md` section 10). This amendment mends them. Every change makes a verdict harder to reach
or turns a wrong verdict into `null`, except A2.4's second half, which lets a long local fault
count against a bed; that one works the same way in both directions and for both beds.

- **A2.1. Seen needs the whole belt.** Section 6 asked for valid cells near the lowest cell and near
  the mapped line. A channel that lies elsewhere in the 90 m belt and is wholly a gap was ignored,
  and a bench beside it was read as the floor. Now the floor counts as seen in a 60 m piece only if,
  in addition, **at least nine tenths of the unit's cells in that piece of the belt are valid.**
- **A2.2. The 30 m mean uses supported cells only.** One wrong low cell could pull the `coarse`
  reading down and make a sound bed "too high".
- **A2.3. Too high on some days and too deep on others is `null`:** the witnesses disagree.
- **A2.4. How much of a place a witness must read.** Section 7 asked for three pieces. On a stretch
  of several kilometres two days could each read 180 m, far apart, and speak for the whole. Now a
  unit is a witness at a place only if it has a reading in **at least half of the place's 60 m
  pieces** (and in three, where the place has six or more). And because a median over a long
  stretch hides a fault of kilometres: a unit also says "too high" (or "too deep") at a place when
  **five neighbouring pieces in a row** are each too high (each too deep) by the rule for one
  piece. Such a unit does not say "agrees".
- **A2.5. Level water is not a false barrier.** Section 5 says that a lake behind a real dam shows
  no rise; section 8 had no guard for it. Now: if, in any unit that counts, two neighbouring seen
  pieces inside the place differ by less than 0.5 m, the barrier is `unknown`, with that reason.
  A river in this corridor falls more than that in 60 m nearly everywhere; where it does not, the
  rule costs a verdict and gives no wrong one.
- **A2.6. A unit counts at a barrier only if it saw the floor in half of the place's pieces**
  (A2.4's number). "Away from mapped works" stays as written. It cannot be applied yet: the
  committed map extract holds no works. Until it can, a barrier called real carries that note.
- **A2.7. The copy test works on small windows.** Section 6 took one spread over at least 100 cells
  of a belt, so a fill of just the gap at the floor, a small part of the belt, would have passed.
  Now the spread of unit minus source is taken in every window of 10 by 10 cells (80 m) that lies
  within 90 m of the river line and has at least 50 valid cells; a window with a spread under 0.5 m
  against GLO-30, SRTM, AW3D30 **or ASTER GDEM** is dropped, and a unit with any such window is
  marked. ASTER GDEM had been left out.
- **A correction to Amendment 1.** It says that a wrong patch of several cells "passed the old rule
  too". Three wrong cells in a line failed the old rule and pass the new one. So Amendment 1 does
  loosen the rule for such a patch. A2.1, A2.2 and the two days are what stand against it.

Coded and tested on made-up ground: A2.1 to A2.6 without the works. Not coded: A2.7, like the rest
of the copy test. No second agent has tried to refute this amendment.

---

# Amendment 3 (1 January 2027, before any height of a finer model was read)

The text above is kept as written. Where the two differ, this holds. An AI agent (Claude) wrote it.
No person has reviewed it.

**Seen since Amendment 2:** no height of a finer model, of GEDI, of an original ICESat-2 file or of a
ground scan; none is held. Seen were: made-up valleys whose truth is known, read by the new code
([`trial.json`](trial.json), section 11 of `RESULTS.md`); how much open ground GLO-30's own masks
leave under the outline of each strip; the makers' documents on GEDI and ICESat-2; and the mapped
bridges, weirs and dams on the river. The agent had also read the results of 1 January, so it knew
which bed the levels lean towards and which places decide.

**What loosens a rule** is A3.2 (fewer open cells are enough to tie a strip) and A3.5 (the guard
against level water fires less often). Both were needed for any verdict at all, and the reasons are
given there. Everything else makes a verdict harder to reach. R3a and every limit of the bed design
(5 m, 15 m, 14.1 m, 20 m, L11) are untouched.

## The 8 m models

- **A3.1. Gaps and frame.** A height at or below 0 m or above 9,000 m over the ellipsoid is a gap,
  whatever the file says. A file that is not a north-up grid of 8 m cells with a stated projection,
  or whose name has no day and is not a mosaic's, is refused. Section 4's conversion stands: height
  above the ellipsoid **minus** the geoid height, which is minus 50 to minus 32 m along the river.
- **A3.2. The tie.** Section 4 asks for 200 open radar cells. Counted from GLO-30's masks inside the
  windows that the account command fetches (1.5 km either side), the strips that end above km 26
  have at most 185, *if they have no gap at all*: 16 of the 29 strips whose outline crosses the river
  could never be tied, among them nearly all over the barriers above km 16. Eight of the 16 have 60
  or more. The laser gives no help: 6 points in
  the whole corridor met nearly the same conditions on 1 January, where 30 are asked for. So now
  **60 open cells are enough, if they lie in at least 3 different kilometres of river.** 60 cells in
  clumps of four with a spread of 5 m still fix a median to about 2 m, against a limit of 15 m. Nine
  tenths of them must span at least 2 km of river. In
  exchange two checks are added, and a unit that fails one is not tied:
    - the vertical shift is measured a second time, on slopes of 10 to 40 degrees, together with the
      sideways shift (at least 200 cells). The two may differ by at most 5 m;
    - a unit whose sideways shift cannot be measured is refused.
  And each 5 km piece is checked for a strip that leans: by its open cells if it has 60, otherwise
  by its slopes (200 cells). A piece that still stands over 5 m off after the tie, or that cannot be
  checked, gives no reading.
- **A3.3. The sideways shift** is fitted to the east and north gradient of GLO-30 and measured again
  after it is taken off, until nothing is left: a single fit finds too little of a large shift. It is
  still not corrected, and over 16 m still refused. For the tie GLO-30 is brought to 30 m cells
  bilinearly; taking the nearest cell would itself move it by up to 15 m.
- **A3.4. The copy test.** Amendment 2's box of 80 m misses what it was written for: on made-up
  ground it marked 0 to 47 % of a fill 24 m wide at the floor. It stays, and two tests are added:
    - **even patches.** The unit minus a source is taken cell by cell, with the source brought to the
      cells in six ways (nearest, bilinear, cubic, Lanczos, and two cubic splines), as laid and
      moved by the unit's own sideways shift; and, for the cells within 16 m of the line, the cubic one also where it would have to
      lie to fit best, for each 300 m of river. Where at least 12 neighbouring cells change by
      no more than 5 cm from one to the next, they repeat that source;
    - **straight pieces.** A surface drawn out of coarser cells is straight between them. Where 7 of
      25 cells lie within 3 cm of the line between their neighbours, the patch is not a measurement.
      This needs no source. If more than 5 % of the unit's ground away from the river is like that,
      the test cannot tell, and says so.
  Marked cells count as gaps. **ASTER GDEM is not held and needs the same login,** so Amendment 2's
  comparison with it cannot be made; only the second test speaks about it. **What still passes:** a
  cubic fill from ASTER GDEM or another model that is not held, a fill that was warped or smoothed
  again afterwards, and any fill with its own texture.
- **A3.5. Level water.** Amendment 2 took two neighbouring pieces within 0.5 m as a lake. With noise
  of half a metre ordinary river does that somewhere in nearly every place, and on made-up ground
  **no barrier could ever be called false.** Now the seen floor is looked at from 600 m above the
  place to its end. Level water is a stretch of 240 m within 2.5 m, or any stretch that falls by less
  than a quarter of what the river falls there on the whole, if that leaves 5 m or more missing. And
  "false" needs, on two days, half of those 600 m seen: a lake could lie there. Where a river falls by
  less than about 1.4 % without a lake, a false barrier stays `unknown`. A dam whose lake lies wholly
  outside these limits would still be called false. The guard blocks "false" only.
- **A3.5a. A climb that is no wall.** Section 8 takes the largest climb of the floor down the river. On
  made-up ground two other things climb, and were called real in every valley tried. Now a climb does
  not count for "real" (it still stands against "false"):
    - **if it starts from a hole.** A wrong match leaves a hole with an edge. If, in the 600 m above
      the foot, the floor drops by half the climb or more within 180 m, or if nothing is seen just
      above the foot, the climb is not believed. Pieces inside such a hole also say nothing about a
      bed. A hole longer than 600 m, or one without an edge, is not recognised;
    - **if the valley narrows.** A strip is smoothed over some cells, and that lifts the floor of a
      narrow slot more than that of a wide valley. Debris in a valley makes its floor wider. So at the
      top of the climb the valley, measured 10 m above the floor, must be at least 0.8 times as wide
      as at the foot.
- **What can still be called real and is not:** a roof or deck over 120 m of river or more that no map
  shows, and a snow cone that lasts all year. The code says so beside every "real". Asking for a
  longer wall would stop it and would leave every real dam shorter than about 300 m `unknown`.
- **A3.6. Snow and debris.** "Winter" was December to March. Avalanche snow can lie in a gorge into
  May, and slides of the earthquake of 25 April 2015 lay across streams in May 2015. So "real" for a
  barrier, and "too deep" for a bed, now need at least one of their days from **June to November**.
  This costs the only day outside winter at km 35.1, 36.3 and 38.8 (24 May 2015): with the strips that
  exist those three can no longer be called real.
- **A3.7. Mapped works.** Amendment 2 says that the committed map extract holds no works. **That is
  wrong:** it holds no bridges, and 15 dams and hydropower sites within 600 m of the river line. Used
  now are that extract and OpenStreetMap's bridges, weirs and dams **as the map stood on 25 August
  2026** (`scripts/bed_evidence_works.py`, public Overpass service, no login). A dam, weir or
  hydropower site flags the river from 1 km above to 300 m below, as before; a bridge within 120 m of
  the line flags its own 60 m piece and the two beside it. Flagged pieces give no verdict for a bed
  and no "real"; the finding with them is printed beside. "False" needs pieces away from dams and may
  include bridges, because a deck only raises. A map shows what someone drew: a work that is not on
  it, or was gone before it was drawn, is not flagged. The
  committed extract is of 3 September 2026, a week after the event, and carries no edit times; it
  can only flag river, never decide anything.
- **A3.8. Two grids.** Each bed is judged at 60 m and at 30 m. If the two differ the place is `null`
  and both findings are given as the reason.

## GEDI: a rule, which section 12 left open

What its own documents say: a footprint is about 25 m wide; over sloped ground the echo has several
parts; the height used, `elev_lowestmode`, is the *middle* of the lowest one; the mean error of
position is 10.3 m in version 2; beams 0000 and 0001 have a range fault before 6 February 2020;
shots with a degraded orbit are to be left out; and in high mountains such as the Himalaya the
surface flag can be wrongly 0. (User guide and algorithm document of GEDI L2, read from the Internet
Archive because NASA's page answered with an error.) They give no figure for the height error on
steep ground.

- **A3.9. Which shots.** `quality_flag` 1, `degrade_flag` 0, sensitivity 0.95 to 1 (the guide's 0.9
  is a least value and it advises more under forest), not the two faulty beams before that day, and
  within 90 m of the river line. Good shots that the surface flag wrongly drops stay lost.
- **A3.10. What a shot can say.** On steep ground the middle of the lowest echo lies above the lowest
  ground in the footprint. So a shot bounds the river from above and no more. **GEDI can say "too
  high" and nothing else:** never "too deep", never "agrees", nothing about a barrier. It gives no
  two-sided level, so it does not enter R3a.
- **A3.11. How many.** A false low echo looks like a low river. GEDI speaks against a bed only where
  at least **three shots from two different days within 300 m of river** each lie more than 15 m
  below the bed, and the bed is given its lowest floor within 90 m, because of the position error.

## The original ICESat-2 photons

Their documents say: on steep ground the search for signal misses surface, and a surface that looks
coherent there is "very likely spurious" beyond a limit of slope; the position is known to 5 m, and
on a slope that becomes a height error of up to 6.5 m times its tangent; afterpulses, echoes of the
transmitter, bursts and streaks are marked in `quality_ph`, and may still be called signal.

- **A3.12.** They are read by the river levels plan as it stands, with these additions. Photons
  whose `quality_ph` is not 0, 10 or 20 are dropped first: an afterpulse lies below the ground, and
  the plan takes the lowest group. The confidence is the higher of the file's classes for land and
  for inland water. The file's own geoid height must agree with the grid used here to 1 m, or the
  run stops. A pass held both ways is one witness, and the original is used (section 12).
- This changes which photons enter a repeat of R3a with the originals. R3a's limits do not move, but
  its input is chosen by these lines and not by the service that supplied the photons of 1 January.
  `laser.json` gives what the river levels plan alone would then say, under that name, and recommends
  no bed (section 9 asks for more).
- No margin is added for slope, and no limit moves. Missing signal on a wall is missing, not low.

## A scan from the ground (gap 292; not fetched)

- **A3.13.** Points are put into cells of 8 m. A cell needs at least three points within 1.5 m of
  height and takes the median of all points that have such company, so a lone wrong point gives
  nothing. A cell without them is a gap: scan shadow, or water, which swallows the laser.
- **A3.14.** The scan was placed by surveyed points, so it is **checked and not shifted**: against the
  radar's slopes it may stand at most 3 m up or down and 16 m sideways, or it is refused. That takes 200 radar cells on slopes more than 300 m from the river: a scan of the
  gorge alone is refused. Then it is read like a strip. It has no day. It is one witness, and by section 7 it decides nothing.

## How this amendment came about

It was first written and pushed on 1 January 2027. Then a second AI agent tried to refute the code on
made-up ground and got wrong verdicts out of it. Nine tenths of A3.2's cells over 2 km, the check of
leaning pieces by slopes, three of the six ways in A3.4, the 600 m and the stretch rule in A3.5, and
the long holes and the narrowing valley in A3.5a come from that. All of it was written before any
real height was held. Section 12 of `RESULTS.md` lists what it found.

---

# Amendment 4 (1 January 2027, before the ground scan was fetched)

The text above is kept as written. An AI agent (Claude Opus 5.6) wrote this; no person has reviewed
it. **It changes no rule.** A3.13 and A3.14 stand as they are. It says what will be fetched, which
places the scan can judge, how one witness without a day is described, and what I expect.

**Seen when this was written.** No point and no height of any scan at the river. Seen were:

- the data page, the DataCite record and the two-page survey report (fetched before this was written;
  they are documents): file sizes, numbers of points, outlines, and for each file the lowest and the
  highest height in it. Gorge: -1,374.2 m and 2,529.4 m, so it holds wrong points. Betrawati: 684.7 m
  and 1,175.4 m. First slope at Syabrubesi: 1,411.3 m and 1,844.4 m; second: 1,423.8 m and 1,704.6 m;
- `places.json`: how far the beds differ and how deep they were cut, place by place. By its making
  `lower-of-two` is never the higher one by much, so I know in which direction they differ;
- the results of 1 January: which bed the river levels lean towards. No finer height has come since;
- made-up clouds, made-up valleys, and a made-up strip on the real river line (sections 11 and 13 of
  `RESULTS.md`).

**A4.1. What is fetched.** Four files of DOI 10.5069/G9JQ0Z7V from OpenTopography's open address,
without an account: the Trishuli gorge (448 million bytes), Betrawati (289), and the two slopes at
Syabrubesi (117 and 132). With the 30 m tiles and the layers that the beds need (about 550 MB) they
would pass the 700 MB that this task may write. So **the scans are read in memory and not kept**:
each is hashed as it arrives and gets a ledger row with `retention: transient`; only its 8 m cells and
its points within 150 m of the river line are kept, in `data/raw/bed_evidence/scan/`, which git
ignores. If the source asks for a login, nothing is fetched.

**A4.2. Licence.** The data page says "CC0 1.0" and the DataCite record says the same. The survey
report inside the dataset says "Use License: Not Provided". The use is open by the first two. Because
the three do not agree, **no point of the scan is committed**, only figures made from it.

**A4.3. Height reference, from the documents.** The page says "Vertical: WGS 84 Ellipsoid"; the
report says "Vertical: WGS1984". So section 4's conversion holds: height above the ellipsoid minus
the EGM2008 geoid height, which adds some 40 m here. If the scan stood on a geoid after all, it
would stand about 40 m too high after the conversion, and A3.14's check would refuse it. Then it is
refused. It is not converted another way to make it pass.

**A4.4. What is asked, and where.** The rule as coded: cells of 8 m (A3.13), the check against the
radar's slopes (A3.14), the copy test, the floor readings of section 6, the value of a witness of
section 7. Each scan is a unit of its own. Judged places under the outline of the gorge scan, km 45.7
to 49.9, from `places.json`:

| Kind | Places |
|---|---|
| the beds differ by more than 15 m | km 48.18 to 48.36 |
| cut of `patch-breach` | km 46.14 to 46.38; 47.40 to 47.58 |
| cut of `lower-of-two` | km 45.84 to 46.44; 47.16 to 47.34; 47.40 to 47.58; 48.18 to 48.42; 48.54 to 48.72; 49.02 to 49.26; 49.50 to 49.98, which runs past the outline |

These are ten; `SOURCES.md` counted six cuts of `lower-of-two` and left out the last. Under the
Betrawati scan (km 55.0 to 56.0) lies no judged place. The first slope at Syabrubesi touches the top of
the two cuts at km 31.4 to 32.2 at most; the second lies 750 m from the river and can judge nothing.
No barrier and no deciding place lies under any scan. **At every other place the answer stays `null`.**

**A4.5. One witness without a day decides nothing** (section 7). Every verdict stays `null`, whatever
comes out. What the witness shows is described, per bed, in one of three words, from the value that the
code of section 7 gives at each grid, away from mapped works:

- **contradicts**, with the direction: the value is too high or too deep;
- **agrees**: the value is "within";
- **silent**: anything else, with the reason: too few pieces read, or a bound from above only. Also
  silent if the two grids say different things, as in A3.8.

| If | It would mean | It would not mean |
|---|---|---|
| contradicts, too high | the scan saw a surface more than 15 m below the bed there | that the other bed is right there, or anything about a place the scan did not see |
| contradicts, too deep | the scan saw the floor, and it stood more than 18 m above the bed | that the bed is wrong: trees, debris of 2015 and water all look like this |
| agrees | the middle of the place lies within the limits | that no piece in it is tens of metres off (`RESULTS.md` section 13) |
| silent | nothing was learnt | anything for or against a bed |
| the scan is refused | its place or height could not be confirmed by this rule | that the scan is bad |

**A4.6. If a scan is refused, that is the result.** Then, in a section of its own that says "not by the
plan", the same cells are read by the same code with the check left out and no shift, and the three
words are given in inverted commas. Nothing there may be counted as evidence by the plan or carried
into `heights.json` as a finding.

**A4.7. A check by a second program.** At the middle of km 48.18 to 48.36, 45.84 to 46.44 and 47.40 to
47.58 a separate program, which shares no code with the first, reads the file again from its source
with its own geoid step and its own way of laying a point on the river, and prints the lowest
believable height in the belt. The two must agree to 1 m, or the difference is explained.

**A4.8. What I expect.** Written to be wrong in public:

1. The gorge scan is more likely refused than not, about 60 to 40: few radar cells with a stated error
   under 2 m lie on slopes of 10 to 40 degrees away from the river, and trees stand on them.
2. The other three are refused, for too few radar cells.
3. The height reference is the ellipsoid, as stated: the scan's own slopes lie within 5 m of the
   radar's after the conversion, whether or not the rule passes it.
4. The scan is **silent** for both beds at eight or more of the ten places. The mean is under eight
   points for a cell of 8 m, the floor is hidden from a tripod on a road, and water swallows the laser.
5. The floor counts as seen in under a tenth of the 60 m pieces between km 45.7 and 49.9.
6. Where it speaks at all, it says "too high" of a bed or nothing. "Agrees" and "too deep" at no place.
7. So Q3 will stand where it stood.

**What may be mended.** The code, where the real file breaks it (it reads text, and the file is LAZ;
it was tried on thousands of points, and the file has 61 million). Each mend is listed in
`RESULTS.md` with a test that the made-up cloud still gives the same cells. Not a number of a rule.
