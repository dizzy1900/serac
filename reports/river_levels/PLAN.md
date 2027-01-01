# Measured river and ground levels along the Langtang corridor: plan

Written on 31 December 2026, **before any level was compared with a river bed**. An AI agent wrote it.
No person has reviewed it. It changes no bed, no rule and no limit, builds no new bed and runs no solver.

## 1. Why

No simulation of the corridor may start until the owner chooses a river bed (question Q3 of
`docs/OWNER_DECISIONS.md`). Two beds meet launch condition L11: `lower-of-two` and `patch-breach`. They
differ by more than 100 m in places, and each rests on an assumption nobody could test. Rule R3a of
`reports/runout_bed/DESIGN.md` asks for independent levels and was never evaluated, because serac holds
none (known gap 98). This plan says how levels are looked for, and how they are read if any are found.
**"There are none that help" is an allowed result.**

## 2. What had been seen when this was written

- The bed design and its results (`DESIGN.md`, `RESULTS.md` sections 12 and 13), so where the beds
  differ and which places decide is known. That cannot be undone, and it is why the tests below are
  fixed here first.
- Which services answer without an account (section 3). To find that out, a few requests were made:
  counts of satellite passes over the corridor; one sample answer of ICESat-2 segment heights and one of
  photons, for the pass of 30 October 2018, whose first lines were printed and compared with nothing;
  the list of SWOT river reaches between km 30 and km 100, with the heights that the reach database
  itself carries. Those come from an elevation model and are not used (section 3).
- **Not seen:** any level beside any bed, any printed level of the hydropower works, and any arrival
  time or reach at Langtang.

## 3. Sources

Only what was measured or printed **before 26 August 2026, 00:00 UTC** is used. Nothing about the event
of that day is read, and no pass on or after it is asked for.

| Source | What it measures | Account needed? (probed 31 December 2026) | Used |
|---|---|---|---|
| ICESat-2 ATL03 photons, version 007 | single laser returns from ground, canopy and water, 0.7 m apart along a track, since October 2018 | **no**, through OpenAltimetry's public interface | yes |
| ICESat-2 ATL08 segments, version 007 | the product's own ground height per 100 m of track | no, the same way | yes, to find the passes, and beside the photons |
| ICESat-2 ATL13 inland water | water surface of mapped lakes and wide rivers | no, the same way | asked for; used if it returns anything on the river |
| ICESat-2 ATL06 | a surface fitted per 40 m, made for ice | no | no: it adds nothing to the photons on a gorge floor |
| SWOT river nodes and reaches, versions C and D | water surface height per 200 m of river, since 2023 | **no**, through the Hydrocron service; reach and node numbers from PO.DAAC's feature service | yes, nodes only |
| SlideRule | ICESat-2 and GEDI, cut to a region | **yes**: every request was refused with "Invalid or missing authorization" | no |
| GEDI ground heights (L2A) | laser footprints of 25 m, 2019 to 2026 | **yes**: the files need an Earthdata login, and no open service was found | no. 411 files touch the corridor's box. See section 9 |
| The original ICESat-2 and SWOT files | the same data with every quality field | **yes**, an Earthdata login | no |
| Printed levels of hydropower works | intake, crest and tailwater levels in assessments and design papers; the zero of river gauges | no, where the paper is public | yes, apart from R3a (section 7) |
| Anything else that measured ground or water itself | for example spot heights of Nepal's survey maps, or a surveyed long profile in a paper | to be found out | looked for; judged like a printed level |

**Not independent, and never counted as a level:**

- GLO-30, SRTM, ASTER GDEM, AW3D30, and whatever is made from them: NASADEM, MERIT, FABDEM, TanDEM-X
  products, and so on.
- **The height that the SWOT reach database (SWORD) stores for each reach and node.** It was read off
  MERIT Hydro, which is built from SRTM and AW3D30. Only heights that SWOT itself measured on a stated
  day are used.
- ATL08's field for its reference elevation model. ICESat-2 uses an elevation model in two places: on
  board, to set the range of heights it records, and in ATL08, to throw out photons far from it. Where
  that model is wrong by hundreds of metres, the true floor may never have been recorded. That would
  show as a missing level, not as a wrong one.
- A level in a paper that was itself read off one of these models or off a map made from them. If a
  paper does not say how a level was surveyed, that is written beside it.

No account is made and none is asked for.

## 4. One frame for every height

Everything is compared as height above the EGM2008 geoid, which is what GLO-30 and all beds use.

| Source | Its reference | Conversion | Error left |
|---|---|---|---|
| ICESat-2 | WGS84 ellipsoid | minus the EGM2008 geoid height at the point, from the PROJ grid `us_nga_egm08_25.tif` (2.5 minutes of arc, bilinear) | under 1 m assumed, not measured here: a coarse grid in steep geoid country, and the tide system is ignored |
| SWOT | EGM2008 geoid, by the product's own statement | none | as the product states per node |
| SRTM, AW3D30 | EGM96 geoid | plus EGM96 minus EGM2008 at the point, from the PROJ grids | under 1 m assumed |
| The beds | GLO-30's EGM2008, and inside `multi-source` and `lower-of-two` the offset their own code removes | none: the beds are taken as built | - |
| Printed levels in Nepal | "masl" on Nepal's national height network, or a project's own benchmark, often not stated | **none. The offset to EGM2008 is not known here** | unknown. It is not guessed: see section 7 |

An ellipsoid height is never compared with a geoid height. The script asserts the size of the geoid
height it applies (between minus 50 m and minus 20 m here; the value is recorded), so that a forgotten or doubled
conversion stops the run.

## 5. From photons to a level, and from a level to a bed

**The frame along the river** is serac's own: the committed river line from OpenStreetMap, with distance
along it (km) and offset from it. The line was read from OpenStreetMap on 3 September 2026, after the
event. Every bed uses it, so it is used here, for positions only.

**Photons.** Noise and buffer photons are dropped; those of low, medium and high signal confidence are
kept. A track is cut into pieces of 10 m. The **ground level of a piece** is the median of the lowest
group of at least 3 kept photons within 1.5 m of height. So one stray photon under the ground does not
count, and canopy above the ground does not either. Strong and weak beams are treated alike and
labelled. A piece with fewer than 3 such photons has no level.

**A crossing** is one beam of one pass inside the belt of 90 m either side of the river line. Its
**level** is its lowest piece. It is **two-sided** when the beam has ground pieces on both sides of the
line and no gap longer than 30 m within 60 m of it; otherwise it is **one-sided**.

**What a level can say.** The river's water lies on or above its bed, and the lowest ground a track
finds near the river lies on or above the water, whatever the slope, the canopy, a bridge, or a river
line drawn a little off. So:

- **every crossing is an upper bound.** A bed that stands above it is too high there. This holds for
  one-sided crossings too.
- **only a two-sided crossing can show a bed to be too low.** Even then the level may sit a few metres
  above the water where the gorge is narrower than the laser's footprint (about 11 m) and the 10 m piece.
  That bias has one direction: it makes beds look too low, never too high.
- Water depth is not known. It is inside the limits below and is not corrected for.

**No slope filter is applied to the lowest piece**, because a gorge floor is steep on both sides by
nature. The heights of the neighbouring pieces are recorded, and so are the ATL08 ground height and
canopy height nearest by, so that a reader can see a level that sits on a wall.

**Works on the river.** A crossing within 1 km upstream or 300 m downstream of a mapped dam or
hydropower way is flagged. It may show a pond that was built after the elevation models were made.
Every bed leaves such works out on purpose, so R3a is given with these crossings and without. The
committed map extract has no bridges, so a bridge cannot be flagged. By the argument above it could
only make a level too high.

**SWOT.** Node heights only, since a reach of 10 km falls by hundreds of metres. A node of one pass is
kept when the product's own node quality is good or suspect (not degraded or bad), its stated height
uncertainty is at most 1 m, and the node lies within 300 m of serac's river line. The product's width,
dark fraction and distance across the swath are recorded. These rivers are 35 to 90 m wide by the reach
database, below the 100 m that SWOT was built for, and radar in a gorge suffers from layover, so SWOT
levels are shown apart from ICESat-2's wherever a statistic is given. A kept node is a water surface,
and is treated as two-sided.

**The bed's side of the comparison** is the floor profile of `DESIGN.md`: the lowest value of the bed
within 90 m of the river line in each 60 m along the river, read at the level's own distance along the
river, interpolated between the middles of the 60 m steps. For a SWOT node it is the mean over the 200 m
of the node. A second reading, in which the bed may take any value it has within 90 m up or down the
river, is given beside it as a check on how much the position matters. The first reading decides.

Compared: today's bed, `glo-breach`, `patch-breach` and `lower-of-two`, at 60 m and at 30 m, and the
floors of raw GLO-30, SRTM and AW3D30 at 30 m. **Difference** means bed minus level.

## 6. Witnesses

- A **pass** is one overflight: one ICESat-2 track on one day, or one SWOT pass on one day.
- A **place** is one kilometre of river (km 0 to 1, 1 to 2, and so on).
- A **witness** is one pass at one place. All beams, pieces, photons and nodes of that pass in that place
  are one witness; its level difference is the median of theirs. The two beams of an ICESat-2 pair,
  90 m apart, are never two witnesses.
- Counts are given as witnesses and as distinct passes. A statement about a place needs passes on
  different days.

## 7. What counts for or against a bed

The limits are R3a's own: 5 m and 15 m. They are not moved.

**At one witness:** a bed **agrees** within 5 m, is **within limits** up to 15 m, and **misses** beyond
15 m. A miss "too high" may come from any crossing; a miss "too low" only from a two-sided one.

**At a deciding place:**

- **A level exists and speaks against a bed:** at least 2 passes on different days miss it in the same
  direction, and no two-sided witness there has it within 15 m.
- **A level exists and favours bed X over bed Y:** at least 2 passes on different days, two-sided, have
  X within 15 m and Y beyond it.
- **A level exists and settles nothing:** anything else with at least one witness. That includes a
  single pass however clear, witnesses that disagree, and a place where the two beds lie within 15 m of
  each other.
- **There is none.**

**The deciding places**, fixed here: km 12.3 to 14.2; km 17.1 to 18.3; km 21.9 to 23.2; km 50.7 to
51.3; and the barriers of `DESIGN.md` D5 that every elevation source shows, each taken 300 m up and
down the river: km 5.7, 11.1, 11.9, 15.2, 24.3, 35.1, 36.3, 38.8 and 42.3. The basin at km 14.8 lies
428 m off the river, outside the belt; any level on it is shown and not judged. Every other crossing is
shown as well, so that no place is passed over.

**Printed levels** are one witness per paper and works, never more, and they do not enter R3a. Their
height reference is not known to within a stated figure, and their position along a river that falls
some metres in every 100 m is often known only roughly. They are compared with a limit of **20 m**
in place of 15 m. The extra 5 m is a judgement for the unknown reference. It is not a measurement and
it is not R3a's limit. A crest or full supply level is an upper bound on the river bed at the works; a
tailwater or river bed level counts as two-sided. Each gets page and wording of the source in our own words.

## 8. R3a

R3a: "median absolute difference along the thalweg at most 5 m and 90 % within 15 m".

It is evaluated for a bed, at one grid, **only if all of this holds**; otherwise it stays `null`:

1. at least 30 places have a two-sided witness, from ICESat-2 or SWOT;
2. those witnesses come from at least 10 distinct passes;
3. at least 10 of the places lie between km 6 and km 45, where nine tenths of the river floor is patches;
4. each of the five reaches of `DESIGN.md` section 2.3 (km 0 to 6, 6 to 20, 20 to 45, 45 to 60, 60 to
   100) has at least 3 such places.

Then: each place gets the median difference of its two-sided witnesses. R3a passes when the median of
the absolute values over places is at most 5 m **and** at least 90 % of places are within 15 m.

Reported beside it, and deciding nothing: the same by source, without places at works, with the second
reading of section 5, and the one-sided misses "too high". If the conditions fail, whatever statistics
exist are reported as **"not R3a"**, with the reason.

**A bed is recommended only if** R3a is evaluated for `patch-breach` and `lower-of-two` at both grids,
one of them passes at both and the other does not, and no deciding place speaks against the one that
passes. In every other case this work recommends no bed. The choice stays the owner's either way.

## 9. What is not done, and what an account would give

- **GEDI** would add ground heights on about 411 orbits since 2019. Its 25 m footprint smears a gorge
  floor and it is poor on steep ground, so it is the weaker laser here. It needs an Earthdata login.
- **ICESat-2 with an Earthdata login or a SlideRule account** would give the product's own ground and
  canopy class per photon, the geoid per photon and every quality field. The photons are the same.
- **SWOT with a login** would give the pixel cloud, with which layover could be looked at.
- Nothing is interpolated between levels, and no level is turned into a bed.

## 10. Fetching

- At most 300 MB in all, at most two processes, one request at a time to each service, with a generic
  client name.
- Each file gets a ledger row: address, time, sha256, size and licence. A script in `scripts/` repeats
  every request from the ledger of passes it wrote.
- Photons are asked for only in a small box around each place where a beam crosses the river belt.
  The crossing points come from the ATL08 answers of the same pass, or from a straight line through them.
  A pass with no ATL08 ground anywhere in the corridor's box is listed as such and not asked for photons.
- Raw answers go to `data/raw/river_levels/` (not in git). The levels derived from them, a few hundred
  rows, are committed with their provenance, if the licences allow; the licences are read first.

## 11. A check by someone else

When the comparison is written, one fresh AI agent gets this plan, the diff and the run's rules, and
tries to refute the result: a height reference mixed up, a point on a slope or a bridge called river,
a source that is in truth derived from an elevation model, one witness counted as many, a place passed
over in silence. What it finds is corrected and listed.

---

# Amendment 1 (31 December 2026, before any photon was turned into a level and before any comparison)

The text above is kept as written. Where the two differ, this holds. **Seen since the plan:** how many
photons of each confidence class a test window of one pass returns, and that the service cuts a large
answer down to a sample. No height was compared with anything.

**A1. Noise can fake ground, so the ground rule gets a test.** In the test window most kept photons were
of low confidence, and by day that class holds background light at the same density as the noise class
around it. Three such photons within 1.5 m happen by chance. So:

- Photons of every class are fetched, in windows short enough that the service returns all of them.
- The density of background light is measured per beam and window from the noise-class photons: their
  number over the height span they cover (1st to 99th percentile) and the length of track.
- A group of photons within 1.5 m of height in a 10 m piece counts as ground only if it holds at least 3
  kept photons **and** at least as many as background light alone would give with a chance below 1 in
  1,000 (Poisson, at the measured density over 1.5 m by 10 m). The lowest such group is the ground.
- Where a window has fewer than 50 noise photons the density cannot be measured; the rule of 3 then
  stands alone, and the crossing is marked.

**A2. Which crossings are asked for photons.** Section 10 left out only passes with no ATL08 ground in
the whole box. To stay within 300 MB, a crossing is asked for only if ATL08 found ground on either
beam of the pair within 2 km along the track: elsewhere the laser most likely met cloud. Crossings left
out are counted. Photon files are fetched in order of date, and the script stops at 250 MB; if it
stops, the report says which dates are missing.

**A3. A check of the height conversion, on open ground and against no bed.** Before any level is read
at the river: ATL08 ground heights in the corridor's box, converted as in section 4, are compared with
raw GLO-30 where GLO-30 is its own radar data (not a patch), its stated height error is at most 2 m,
the ground slopes less than 10 degrees and ATL08 reports less than 2 m of canopy. The median difference must lie within
2 m of zero. If it does not, the conversion is wrong and the work stops until it is found. The figure
is reported either way.

---

# Amendment 2 (1 January 2027, AFTER the first comparison was seen)

Everything above is kept as written. **This amendment is not blind.** When it was written the first
comparison of the ICESat-2 levels with every bed had been run and read: the R3a figures of each bed, the
verdicts at the deciding places, and the single points that miss a bed by more than 15 m. So nothing
here may be read as a rule fixed beforehand. The result by the plan's letter is reported first and
unchanged, and everything below is reported beside it.

**What was seen that the plan did not foresee.** A few "levels" are not ground. One two-sided crossing
at km 3.6 has its lowest group 735 m above every bed and every elevation source, with no ground beside
it: most likely cloud. Three one-sided crossings at km 37.9, 62.3 and 77.5 lie about 390 to 470 m below
all of them, one at 8 m above sea level. The noise test of Amendment 1 asks whether 3 photons in one
window of 1.5 m are unlikely. It does not allow for the hundreds of such windows in every piece, so a
chance group somewhere in a piece is not rare. Section 5 says that every crossing is an upper bound on
the river; that holds only if the group is ground.

**B1. Supported ground.** A piece's ground counts only if another piece within 20 m along the track has
ground within 30 m of height. The level of a crossing is the lowest piece that is supported. This asks
nothing of any bed or elevation model. 30 m in 10 to 20 m allows walls steeper than 55 degrees.

**B2. A sanity bound.** A level more than 100 m above or below **all three** raw elevation sources
(GLO-30, SRTM, AW3D30) at its place is left out. This does use the sources, so it is reported as a
third variant and never alone. No bed differs from all three sources by that much anywhere near a level.

**B3. Three variants are reported, in this order:** the plan to the letter; with B1; with B1 and B2.
**A bed is recommended only if the test of section 8 singles out the same bed in all three.** That is
stricter than section 8, and it was chosen knowing the first outcome.

**Other things that changed on the way, each before the comparison:**

- **ATL13.** The inland-water product returned water heights inside the belt on 63 days. They enter as
  levels, one per beam, pass and kilometre (the middle one), two-sided by nature. They are served above
  the EGM2008 geoid already: on the same pass and beam they lie a median of 2 m above the photon level
  found here, and 50 m off if the geoid is taken away again. A pass's photons and its ATL13 heights are
  **one witness**, because they are the same photons.
- That median of 2 m also says that the lowest group sits a little **below** the product's water
  surface, not above it as section 5 expected. Against limits of 5 and 15 m it is small, and it makes
  beds look slightly too high.
- **SWOT.** The node numbers of PO.DAAC's feature service belong to version 16 of the river database;
  Hydrocron uses version 17b, where the same numbers mean reaches on another river. The 363 requests
  made with them are `failed` rows in the ledger and nothing of them is used. The corridor's reaches are
  looked for by walking through neighbouring reaches in Hydrocron's own numbering, and a node's position
  is the one SWOT measured on the day.
- The geoid height along the corridor reaches minus 51 m; section 4 expected minus 50 to minus 20. The
  check now allows minus 60 to minus 20.
- Photons were fetched up to 200 MB, not 250: the printed papers took 33 MB.
- OpenAltimetry's answers do not name the data version; the passes were listed from version 007.

---

# Amendment 3 (1 January 2027, after a second agent's review)

Nothing above is changed. Two things are set right and one is made plain.

- **The order of events.** Amendment 2 lists ATL13 and SWOT under "before the comparison". For ATL13
  that is so: its heights were part of the first comparison. For SWOT it is only half so: the walk
  through the reaches was written before, but its heights arrived **after** the first comparison had
  been read, and after Amendment 2. The first comparison had the laser alone, and by section 8 it
  singled out `lower-of-two`. With SWOT it singles out no bed. SWOT has been part of this plan since
  its first version, so the test with SWOT is the plan's test. `RESULTS.md`, section 8, tells this.
- **A witness at a deciding place** is made of the points inside the place, as section 7 says
  ("there"). The code had taken the median over the witness's whole kilometre. That is corrected, and
  it changed the verdict at the barrier at km 42.3.
- **B3 is in the code** (`combined` in `scripts/river_levels_report.py`) and in `results.json`.
