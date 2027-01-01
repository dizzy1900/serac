# Where r.avaflow's water goes in serac's comparison: what was found

**1 January 2027. An AI agent ran and wrote this; a second AI agent tried to refute it (section 11). No person has reviewed it.** The plan of the search is `VOLUME_PLAN.md`, committed before the first run. Nothing here is part of the registered comparison (`PREREGISTRATION.md`): no limit, case or row of it was changed, nothing is scored, and no result is called for or against serac. Made-up ground only. r.avaflow 4.0G revision 7, one phase.

## 1. The verdict

**serac's use is wrong, in one thing: the rim.**

r.avaflow does not compute the three outermost rings of cells of its grid. It empties the outermost ring and keeps the next two at the depth and speed they started with. The registered plan puts a rim of two cells round every bed, so the first cell of the ground, all the way round, is a cell that r.avaflow never changes. Where that cell starts wet it feeds its neighbours for ever and the volume grows. Where it starts dry it swallows what reaches it and the volume falls. With a rim of eight cells or more in place of two, every small copy of a broken case of the plan came back to within 2 %: from −58 % to −1.8 %, from −31 % to −0.7 %, from +24 % to −0.3 %, from +20 % to −0.1 %.

**Steps and cliffs of one cell are not the cause.** Far from the edge of the grid, steps of 2 to 100 m, up or down, one or twenty in a row, under thin or deep water, kept the volume to within 0.05 %.

Three things must be said with it, and they are not small:

1. **Nothing was run at the size of the plan.** The mend is shown on grids of 8 to 84 cells a side and runs of 10 to 300 s. The plan's cases have up to 100,000 cells and run up to 2,300 s.
2. **After the mend a fault of r.avaflow's own remains.** Water creeps up any wall: with the plan's settings 1 to 10 % of it stood on ground far above the water's highest level at the end of the small runs, on top of banks 150 m high and of a rim that rose 100 m with every cell. That water is still in the sum, so the 2 % limit does not see it, but it has left the flow. With nothing near to swallow it the sum holds (0.02 % with a rim of 20 cells after 60 s, 0.2 % after 300 s). This is r.avaflow's numerical scheme, not serac's use. No setting removed it in every case: one that the help page does not list (`csurface=3`) nearly removed it for a lake at rest and made the case with drops lose 32 %.
3. **The loss that is left depends on settings that the plan fixed for other reasons.** With a CFL number of 0.1 in place of 0.4 the small case with drops lost 25 % in spite of the wide rim; without turbulent friction 71 %; without any friction 78 %. With the limiter called Woodward in place of minmod it lost 0.01 %. So it is not known that every case of the plan would pass 2 % with a wider rim. If some do not, that is a result about r.avaflow.

What follows from it is the owner's to decide and is not decided here: section 7 drafts an amendment and does not make it.

## 2. What was run

182 small cases, 195 runs, about 2 hours by the clock, by the agent that wrote this; then 181 cases more, all named `R-…`, in 193 runs, and 5 of ours again, by the agent that tried to refute it (section 11); 393 rows in all; one container at a time from the local image, 1 processor, no network. Every run has a row in `volume/rows.jsonl` (command, volume at every output, r.avaflow's own summary). `volume/TABLE.md` lists them all, one line each, made from the rows by `python scripts/ravaflow_volume_study.py table`. The cases are defined in that script and nowhere else.

*Holds*: the volume of every output is within 0.1 % of the volume given. *Breaks*: more than 2 % off, the plan's limit. *Leaks*: between. Fixed in the plan of the search before the first run.

**Where this departs from the plan of the search.** (1) The map of the loss from the program's own fluxes did not work: on a case that holds it showed 121 m of summed depth where nothing was lost, four times the loss it was meant to find, and shorter steps made it worse (`K0-map`, `K0-finemap`). Outputs come only at the program's own steps, and its grids of depth times speed do not give the fluxes of its scheme. The map in section 5 is made another way. (2) Release by hydrograph was not tested: the program hung at its start, twice, with the file form that was inferred (`H-hydrograph`, `H-hydrograph-2`). (3) Grids were to have 20 to 80 cells a side; one has 84, and the narrow side of several channels has 8 to 18. (4) Three rows of an early batch were made by a fault of the script, which had turned and renamed the cases; they were removed and run again, and the commit says so. Two rows made by stopping a batch by hand were removed too. (5) The first cases with a step (`K2`, `K3`) and with a steep slope (`K1-20`, `K1-50`) let water reach the edge of the grid, so they say nothing about steps or slopes; `K1-…-short` and the `S` cases replaced them. `S-against100` has the same fault and is not used. In `S-down…` hardly any water had crossed the step when the run ended, as the refuting agent saw; its `R-step-…` cases are the evidence on steps. (7) The cases named `-north` and `-south` carry each other's names: a turn in the script is to the right, not to the left. Their descriptions are corrected, their names are not. (6) Cases run before the share of water on high ground was added to the rows have no such figure.

## 3. The first cause: three rings of cells that are never computed

**Seen.** A level basin of 40 × 40 cells, all under 4 m of water, no rim (`E-full`): the outermost ring is empty from the first output after the start and stays so; every other cell keeps 4.00 m for 30 s, though it stands beside an empty cell. A dry band round the same water:

| Case | Outer band | Volume after 30 s | What the cells do |
|---|---|---|---|
| `E-dry1` | 1 dry cell | 0.00 % | nothing moves |
| `E-dry2` | 2 dry cells | −13 % | the third cell from the edge keeps 4.00 m for ever; the water inside it sinks to 3.2 m |
| `E-dry3` | 3 dry cells | −54 % | the three outer cells stay dry for ever; the water beside them drains into them |
| `E-wall1`, `E-wall2` | 1 or 2 cells, 100 m up | 0.00 %, +0.14 % | the water touches only held cells that started wet and level: nothing moves |
| `E-wall3` | 3 cells, 100 m up | −42 % | as `E-dry3`: a wall of 100 m changes nothing |

So the third ring is a tap where it starts wet and a drain where it starts dry, and it does not matter whether the outer cells are a wall.

**In the source** (`r.avaflow.main/main.c` in the package; read to understand, no line copied, and nothing of serac's solver was written from it):
- Lines 4281 to 4324: at the start every cell is marked. A cell with a neighbour outside the grid is an edge cell of the first row; a cell whose neighbours, or whose neighbours' neighbours, have such a neighbour is marked as second or third row. Only cells that are none of the three go on the list of cells that are computed. The program's own comment there says "1st, 2nd or 3rd row edge cells".
- Line 6896: after each step, a cell of those three rows gets its old values back.
- Lines 7616 to 7661: the volume in its summary table counts only computed cells deeper than the least depth. Water in the three rings is added up apart; the comment calls it volume "leaving area of interest".

So this is in how the program is built and not in what it is told: the rings are marked from the shape of the grid alone, and no option reaches that mark. Its edge is open, and it has no closed one. Whether the authors mean it to stay so is not known: the line that marks the third ring carries a note of theirs to check it, and a block of code for the edge beside it (lines 7504 to 7533) is switched off. The manual of 4.0G says nothing of it (section 6).

**A cell without ground counts as the edge too** (the function at line 239 to 293; seen by the refuting agent). When the area given with `aoicoords` was wider than the ground, the rings lay round the ground and not round the area. So a hole in a bed would have rings of its own; that was not run. The wrapper reads `aoicoords` as north, south, west, east, where its help page says N, S, E, W.

**In the plan's cases.** The rim is two cells, so the held ring is the first ring of ground. That fits every sign in the rows of the running comparison. Where water lies against the rim at the start, the held cells feed it: A1, F, and the R runs, where the upper end of the channel is held full and at speed for the whole run (+121 to +294 % in B). Where the ground beside the rim starts dry, the held cells drain it: the outer bank cells in B, C and D, three cells from the channel. The small copies show the same: `MA` +24 %, `MF-rim2` +20 %, `MB` −31 %, `MD` −58 %. That the loss hardly depends on friction, and grows with finer cells, would follow: a boundary does not ask for the friction, and three finer cells are a thinner bank. This was reasoned and not tested. **All of this paragraph is inferred from the small copies; no case of the plan was run here.**

**r.avaflow's own volume** (its summary file) differs from the sum of its depth grid exactly by the water in the three rings: for `MA` it says +11 % where the grid says +24 %, for `MF-rim2` −9 % against +20 %. Both break, by either count.

## 4. The second cause: water creeps up walls

With the rings out of reach the sum holds, and this is left. *High* is the share of the given volume that stands, at the end, on ground more than 1 m above the highest level the water had at the start.

| Case | What | Volume | High |
|---|---|---|---|
| `S-up100` | a block 4 m deep runs into a step 100 m high, 12 s | −0.01 % | 3.5 % |
| `MA-level-wide-rim` | a lake at rest, 8 m deep, inside a wall 100 m high, 60 s | −0.16 % | 1.1 % |
| `K4-against-rim20` | a block against a wall 100 m high and 20 cells thick, 60 s | −0.02 % | 4.1 % |
| `K4-against-rim20-300s` | the same for 300 s | −0.22 % | 6.6 % |
| `MB-wide-rim` | channel 2 cells wide, banks 30 m, 60 s | −0.68 % | 7.0 % |
| `MD-wide-rim` | drops of 12 m, banks 150 m, 200 s | −1.83 % | 6.3 % |
| `MD-bowl100` | the same inside a rim that rises 100 m with every cell | −1.63 % | 6.3 % |
| `MG-far` | a valley with sides of 30 %, no wall anywhere, 40 s | −0.003 % | 0.06 % |

A lake at rest loses 1 % of its water to the top of a wall in a minute. A rim that rises outward by 100 m a cell, 800 m in all, is climbed as well (`MD-bowl100`, `K4-against-bowl100-60s`), so no height stops it. On smooth sides it hardly happens in a short run (`MG-far`). Even so a lake at rest in a bowl with sides of 10 %, with no wall and 23 cells from any edge, gained 0.11 % in 60 s and 0.50 % in 300 s (`R-bowl-lake`, `R-bowl-lake-300s`): there is a small gain with no tap at all.

**Why, as far as the source shows** (lines 6797 to 6810 of the same file): the scheme works on a grid shifted by half a cell. The new value there is the mean of the four quarter cells round it, less the difference of the fluxes, plus the forces. The mean is taken of the depths and not of the water levels, so at the wet edge a share of the depth moves into the dry neighbour in every half step, however high that neighbour stands; gravity must then bring it back. The limiter (lines 1717 to 1740) only shapes the slopes inside a cell. This reading of the source is the agent's and was checked by nothing but the runs above. It fits what the authors say of their scheme in general (section 6).

**What moves it.** On `MD-wide-rim` (−1.83 %, high 6.3 %):

| Changed alone | Volume | High |
|---|---|---|
| limiter 2, 3, 4 (Superbee, Woodward, van Leer) | −0.36 %, −0.01 %, −0.10 % | 3.8, 2.0, 3.1 % |
| CFL number 0.2, 0.1, 0.05 | −8.3 %, −24.9 %, −51.5 % | 10.6, 13.3, 11.9 % |
| CFL number 0.1 with limiter 3 | −0.14 % | 4.5 % |
| third friction value 0 (no turbulent term) | −71 % | 3.6 % |
| no friction at all (a fluid) | −78 % | 2.8 % |
| no friction, limiter 3 | no result: the step fell to about 0.002 s and the run was stopped at its time limit | |
| mu 0.1; third value +0.05 (Manning-like) | −2.9 %, −2.5 % | 9.5, 8.5 % |
| `deformation=0` | −1.38 % | 3.9 % |
| turned by 180° or 270° | −1.16 % | |

`csurface=1` changes nothing with a wide rim, on four cases. With the plan's rim it changes much (section 11), so a part of the tap is the slope that the program takes across the wall at a wet margin. Smaller steps make it worse, which is what a scheme of this kind does: each step smears a little. Fast thin water (no turbulent friction) crosses eight cells of high ground and is swallowed by the rings. A level dam break without friction is harmless (`MF-rim8` −0.09 %, `MF-rim20` −0.004 %), so it is speed over drops that does it, not the lack of friction as such. The result differs by direction, in either sense: the drops lose less when they run to the west or north than to the east or south (−1.16 against −1.83 %), the narrow channel more (−0.86 against −0.68 %). A grid mirrored north to south gives what the unturned one gives, and a quarter turn does too. That is a small fault of the program with a direction in it, and not serac's naming of the axes.

## 5. Where the water goes: a map by cell and by time

Each of four cases was run twice with the same ground and water: once with the plan's rim, once with a rim of eight cells, which keeps the volume to 2 % or better. The depth grids of both at nine times are in `volume/maps/*.depths.json`. Their difference, cell by cell, on the cells that both have, is the water that the plan's rim made or took: `volume/maps/K4-against.deficit.json`, `MA`, `MB`, `MD`, with its sums by row and by column at each time (`python scripts/ravaflow_volume_study.py deficit`). The two runs do not write at the same moments; the nearest are taken, up to 2 s apart.

- **`K4-against`** (a block against the rim): +3.3 m of summed depth at 2.4 s, +30.7 m at 11.2 s, growing evenly. Half of it sits in the held column beside the rim, which stays at 4.00 m while its twin drains to 1.5 m; the other half in the three columns beside that.
- **`MA`** (all under water, 3 % slope): +181 m at 8 s, +2,390 m at 60 s. It enters along the upper end and both sides, where the level falls, and the surplus has spread over the whole ground by 38 s. At the lower end, where water piles up, the held cells take water.
- **`MB`** (narrow channel): −93 m at 8 s, −290 m at 60 s. Every cell of its ground is within three cells of the held ring, so the split by distance says nothing here. By rows: the loss is in the channel and the bank rows beside it, and grows down the channel.
- **`MD`** (drops): −425 m at 25 s, −939 m at 200 s; nearly half of it in the first 25 s, when the water is deepest against the banks.

## 6. Do others know of it?

An AI agent searched on 1 January 2027 and ran nothing. It read the manuals of versions 1, 2.0 to 2.4, 3 and 4.0G on the author's site, the two papers in *Geoscientific Model Development* with their open reviews, one back-calculation, and searched for comparisons and issue trackers. **It did not read the source; the agent that ran the cases did, afterwards.** Each DOI below was resolved through Crossref in that session.

**Partly. The loss is known in general words. The three rings, a gain of volume, and any size like ours are not in what was found.**

| What is public | Where |
|---|---|
| The authors say that the scheme is "volume preserving" on paper and that this "may not fully hold in practical applications", meaning flows with sharp margins over complex ground | Mergili et al. 2017, doi:10.5194/gmd-10-553-2017, discussion section |
| Version 1 had a switch "Conservation of volume" that spread the volume "lost due to numerical reasons" over all cells after each step. The paper used it in every experiment. The manuals of 2.0 and later no longer list it, and no release note says why | the same paper, Table 3; manuals of 2017 and 2018 inside the archives on `landslidemodels.org/r.avaflow/software/`; `manual_avaflow20.php` |
| A referee of that paper wrote that such repairs "shouldn't be necessary" if the scheme kept volume, and asked how large they are. The authors answered that they "cannot ensure that these properties hold" on complex ground, and gave no number | `gmd.copernicus.org/preprints/gmd-2016-218/`, files RC2 and AC1 |
| One number: at Piz Cengalo a least depth of 0.001 m kept "the loss due to numerical diffusion within a range of < 1 %-4 %", until the flow left the area. The same paper says that steep gorge walls with few cells across the flow "challenge the correct geometric representation" | Mergili et al. 2020, doi:10.5194/nhess-20-505-2020 |
| The change log of 2.1: the boundary was revised "so that water surfaces can now extend all the way to the margin of the area of interest, without draining towards outside". This is the only public sentence on the edge of the grid that was found | `manual_avaflow21.php` |
| The paper on 4.0G calls blurred fine detail "an important general limitation", due to the scheme, and says a cure "would have to rely on the implementation of a different numerical scheme". A referee pointed at "discontinuities of a landscape"; the authors called a finer treatment out of scope | Mergili et al. 2025, doi:10.5194/gmd-18-9879-2025, and its review files under `egusphere-2025-213` |
| The manual of 4.0G: depths at or below the fifth threshold "are set to 0 in order not to compromise numerical stability"; a CFL number above 0.5 risks failure; commercial programs "outperform r.avaflow" for ordinary debris flows; it is "not very well suitable" for laboratory experiments | `landslidemodels.org/r.avaflow/direct.php` |

**Not found anywhere:** that the outer cells of the grid are not computed; that volume can grow; a comparison with another program that reports a volume balance; a public issue tracker (the site says that there is no regular support). The manual of 4.0G does not hold the words "conservation", "diffusion" or "boundary condition". The release note of revision 7 names one mended fault, with GRASS 8.4.1, and nothing on volume. Not opened: Tai et al. 2002 and the full text of Wang et al. 2004, the papers of the scheme itself.

## 7. The mend, and a DRAFT amendment that is not made

**The mend on the small cases: a rim wide enough that the three rings are far from any water.** Same ground, same water, same options:

| Small copy of | Rim of 2 cells (the plan) | 8 cells | wider |
|---|---|---|---|
| A1: all under water, 3 % (`MA`) | +24.3 % | −0.28 % | |
| B1 S: channel 2 cells wide, at speed (`MB`) | −31.2 % | −0.68 % | |
| D2: drops of 12 m (`MD`) | −57.9 % | −1.83 % | 3, 4, 5, 6 cells: −49, −26, −12, −5.7 % |
| F: dam break without friction (`MF`) | +20.2 % | −0.09 % | 20 cells: −0.004 % |
| a block against the rim (`K4-against`) | +7.1 % in 10 s | −0.90 % in 60 s | 14 cells: −0.05 %; 20 cells: −0.02 % |

Of the widths that were run, eight cells are the least that brought every one of them inside 2 %, and `MD` only just; seven were not run. With ten cells the refuting agent got −0.09, −0.24 and −0.81 % for `MA`, `MB` and `MD`. How wide the rim must be grows with the length of the run, because the water on top of it goes on spreading (section 4). **And it is not a number of cells:** the block against the rim, on cells a quarter the size and so with four times the steps, lost 6.6 % in 10 s behind eight computed cells of rim, where it lost 0.07 % on the coarse ones.

**DRAFT of an amendment 4. Not in force. Only the owner, or a session told to, may make it; the plan's hash would change, and `probes.json` with it.**

> *Seen until then:* the volume error, status, cell size, steps and command of all 180 rows of r.avaflow written so far (152 over the limit, 18 within, 10 crashed), by the agent that wrote this; and everything in `VOLUME_RESULT.md`, made on small ground that is not in the plan. That agent saw no speed and no arrival of any case. The agent that runs the comparison has seen what its own programs print. **This amendment is written after its need was seen, and it changes what r.avaflow is given in order that runs which failed may pass.** Section 6 of the plan says that settings are not changed to rescue a failed run. Whether a rim is a setting in that sense, or a fault of serac's grids of the kind that section 6 lets one mend, is for the owner to say; this text assumes the second and says so.
> 1. *Rim.* 1,200 m all round in place of two cells (20, 40 and 80 cells at 60, 30 and 15 m), at the same one height, 100 m above the highest ground of the case. Reason: r.avaflow does not compute the three outermost rings of its grid (`VOLUME_RESULT.md`, section 3), so the plan's sentence "every bed has a closed rim" was not true of it. Both programs get the same new grids. `grids.sha256` is made again.
> 2. *What is run again.* Every case of r.avaflow, and the probes, whose water lay against the rim. serac's runs too, since both must have the same grids; for serac a wall is a wall, so nothing should change, and that is checked and not assumed. The rows written so far stay in `rows.jsonl`, marked as run with the rim of two cells, and count for nothing.
> 3. *Not changed:* every limit, every case's ground inside the rim, its water, its friction, the limiter, the CFL number, every measure and every verdict. A run that still loses or gains more than 2 % is "failed", as before.
> 4. *Known beforehand about the outcome:* on small copies the volume held to between 0.09 and 1.8 % with a rim of eight cells, and to 0.02 and 0.004 % with twenty in the only two cases run so wide. Cases with long runs, fine cells or no turbulent friction may still fail. On the small copies between 1 and 10 % of r.avaflow's water stood on the banks and the rim at the end, which the 2 % limit does not see and the readings would.

**What speaks against making it.** It is a change made after 152 failures were seen, in a plan whose point is that nothing is changed after seeing. The width is a guess from small runs, and finer cells need more cells, not the same number. And the disk: such a rim makes the grids of a channel case three to ten times as large, on a machine that had 10 GB free.

## 8. What can still be compared

**With the plan as it stands (rim of two cells): very little.** Every case has held cells along the ground. 18 rows are within 2 %; that their volume holds because taps and drains balance, and not because nothing is wrong, is inferred and was not looked at row by row. It does happen: the small case `MA` came to +1.1 % with `csurface=1` while its ground was 2 m off on average (section 11). By arithmetic only, and without looking at any reading: in A2 the held cells are 500 m from the strip that is read, and a wave in 2 m of water crosses 180 m in 40 s, so the speeds of A2 are likely untouched; in A1 the same wave crosses 1,300 m in 150 s, so its second reading is not. The probes are read in the same way, far from the rim and early; that they are untouched was not checked. All channel cases (B, C, D, G, H) have the drain three cells from the channel or at its ends.

**With a wider rim (an amendment):** the gross fault is gone on the small copies. What r.avaflow then does at walls is its own, and the comparison would measure it. Expect failures by volume where runs are long or friction has no turbulent term, and where they do not fail expect r.avaflow's flow to be several per cent short of water. Both are results.

**Beds without cliffs (a new plan).** Two things are needed, and a bed that has both kept its volume to 0.003 % in one run of 40 s (`MG-far`; a lake in a bowl gained 0.5 % in 300 s, section 4): no wall or bank that stands far above the water beside it, and no water near the grid's edge at any time (25 cells in the case that held). Valleys whose sides rise evenly, as G and H of the plan, meet the first. The second is a matter of the size of the grid: the same valley with its pool four cells from the upper edge lost 2.7 % in a minute (`MG`), and 16 % once the front reached the lower edge (`MG-long`). Steps in the floor of such a valley are no obstacle in themselves (`R-step-…`: within 0.05 %). Straight channels with upright banks (B, C, D) are what r.avaflow does worst, and they are most of the plan. A new plan would have to be registered before anything is run, and would say less about serac's known faults, which are in slanting channels with banks.

## 9. If another program should be the judge

Asked for in case r.avaflow is out. By the verdict it is not out, so this is a reserve. An AI agent read documentation, licences and papers on 1 January 2027. **Nothing was installed or run.** "Hours" are that agent's guess.

| Program | Licence | Voellmy friction | Takes grids of depth and speed | Depth | Scheme, and what is said on steps, walls and volume | Closed edge | Effort to a first run |
|---|---|---|---|---|---|---|---|
| **Kestrel** 1.2.1 (University of Bristol, `github.com/jakelangham/kestrel`, November 2026) | GPL-3.0: a separate program, as r.avaflow is | yes: Coulomb plus Chézy, so mu directly and a drag coefficient of g / xi (our algebra, not its manual's) | only through a result file of its own that we would have to write; blocks take one speed | across the slope by default; a switch sets the slope factors to 1, and its own paper warns that volume may then not be kept exactly | finite volumes, central-upwind; its manual claims "fully conservative well-balanced positivity-preserving"; writes its own volume over time. **The ground lies at cell corners and is joined by planes, so a cliff of one cell becomes a ramp.** No test on a steep step was found | none: by default the run stops when flow reaches the edge. Walls must be ground | 3 to 6 hours, then 1 to 2 days for the start files. Wants GeoTIFF ground with a made-up place on Earth |
| **D-Claw** 1.0.0 (USGS, on Clawpack 5) | BSD-3-Clause (its GitHub mirror) | no: Coulomb and Manning. Serves frictionless and Coulomb-only cases | yes, one file for each quantity, by its table of inputs; no example with speeds was seen | vertical by default | wave propagation with a Riemann solver made for wet and dry ground; the ground of a cell is one value, as in serac, so a step stays a step. **Clawpack's own pages say that thin flow down a vertical face between cells is not what the solver is made for, and cap the speed at 50 m/s by default** | yes: `wall` | 3 to 5 hours. serac has older results of it: 12 % fast in a channel two cells wide |
| **GeoClaw** 5.15.0 (Clawpack, December 2026) | BSD-3-Clause | no: Manning. A Voellmy term would be code that serac writes, which makes it less independent | one start file only; depth and speed need a routine of our own | vertical | as D-Claw | yes | 2 to 4 hours, then a day |
| **AvaFrame com1DFA** 2.2.1 (November 2026) | EUPL-1.2 | yes, mu and xi by name | depth yes; no grid of speeds was found | across the slope | particles, not cells: another method altogether. Mass is kept by the particles. Its usual cells are 5 m | none found | 1 to 3 hours. Weak for 15 to 60 m cells, steps and given speeds |
| **Titan2D** 4.2.0 (2020) | permissive, BSD-like | yes | no: piles by formula only | along the ground | Godunov on a mesh that refines itself; output on that mesh | not found | 4 to 8 hours, and it does not fit: no grids in |
| **ANUGA** 3.3.10 | Apache-2.0 | no: Manning | yes | vertical | finite volumes on triangles, made for jumps in the ground; a reflecting edge exists | yes | 1 to 2 hours. A judge for the dam break and for volume at steps and walls only |
| **Basilisk**, Saint-Venant solver | GPL v3 | none built in | by code | vertical | hydrostatic reconstruction, well balanced | by code | frictionless cases only, unless serac writes the friction |

**Ruled out in one line each.** RAMMS and FLO-2D: sold, closed. HEC-RAS 2D: has a Voellmy option, but its source is not public. r.avaflow 3 and 2.4: the same scheme by the same authors. OpenFOAM's avalanche module: a surface mesh, days of work, licence not confirmed. SHALTOP (LGPL, one archive on Zenodo): Voellmy not confirmed, documentation not read. SynxFlow: needs a CUDA graphics card. r.massmov: undocumented scheme and extra physics. TELEMAC, Delft3D, LISFLOOD-FP, FullSWOF, Landlab, Iber, TRENT2D: no Voellmy, not open, or not a solver of this kind.

**Recommendation, if one is needed: Kestrel first, with D-Claw beside it on the beds with drops.** Kestrel is the only open one found that has Voellmy friction, claims to keep volume and to be well balanced, and reports its own volume. Its main risk is the one that matters most here: it turns a cliff into a ramp, and it has no closed edge either, so the first thing to do with it would be this same search on the same small cases. D-Claw keeps a step a step and has a wall, but has no turbulent friction. No program found can judge every case of the plan as it stands. **None of this was tried.**

## 10. The suspects of the plan, one by one

| | Suspect | Finding | Cases |
|---|---|---|---|
| 1 | A step of one cell | **cleared**: within 0.05 % for steps of 2 to 100 m far from an edge, with water 13 cells past them after 30 s, thin water, fine cells, twenty steps in a row, a step under a lake. East and west were both run for the 12 m step only | `R-step-…`, `S-up…` |
| 2 | The rim | **guilty**, because of 3: its two cells put the first ground cell among the cells that are not computed | `E-…`, `K4-against`, `MA-strip` |
| 3 | Water leaving over the edge | **guilty**: the edge is open, three rings deep, and a wall there closes nothing | `E-…`, `K5`, `K6-level` |
| 4 | Depth: vertical, or across the slope | **cleared for `ctopo=0`**: the first output equals the given grid in every cell of every run. With `ctopo=1` the sum of the output is not a volume (+25 % on `MD-wide-rim`) | every row; `…+ctopo1` |
| 5 | The limiter | **not the cause, but it moves what is left**: with the plan's rim minmod, Woodward and van Leer break alike (−58, −53, −51 %); with a wide rim Woodward loses least | `MD+limiter…`, `MD-wide-rim+limiter…` |
| 6 | CFL numbers, longest step, output interval | **the CFL number moves what is left, the wrong way**: smaller is worse. The first step and the output interval change nothing | `…+cfl…`, `…+first…`, `…+out…` |
| 7 | Thresholds for thin flow | **cleared**: −1.83 % for every value tried, −1.85 % with a least depth of 0.001 m | `…+least…`, `…+shown…` |
| 8 | Deformation and other switches | **none mends it**: with a wide rim `csurface` 1 and 2, `cdispersion`, `clayers`, `cstopping` and all defaults give −1.83 %, `deformation=0` −1.38 %. With the plan's rim `csurface=1` and `deformation=0` move the figures and bring no case to hold (section 11) | `…+defaults`, `R-…` |
| 9 | Release as depth or as hydrograph | **not tested** (section 2). The program does not change a depth grid at the start | |
| 10 | Direction of the cells | **a small fault of the program**: west and north differ from east and south, by up to a third of what is left; mirrored equals unturned | `…+turn1` to `4`, `K2-12-…` |
| 11 | Single or double precision | **cleared**: the same to six digits for single precision, three decimals, and ground lifted by 5,000 m. The program itself computes in single precision | `…+fcell`, `…+3dec`, `…+lifted…` |
| 12 | How serac adds the volume up | **cleared**: a second reader written afresh agrees in every run; the program's own volume differs only by the three rings | every row |
| 13 | Friction and gravity values | **not the cause; they move what is left** (section 4). Gravity 9.81 changes nothing | `…+fluid`, `…+noturb`, `…+mu0.1`, `…+g9.81` |
| 14 | Given speeds | **not the cause**: the small channel breaks at rest as well (−19 % against −31 %) | `MB-rest` |
| 15 | Cell size option, region | **cleared**: no change without `cellsize`; its copy of the bed is the given one | `…+nocellsize` |
| 16 | Our own library | **cleared**: the same water to six digits with and without it, on 80 × 80 cells | `G-with`, `G-without` |
| 17 | Revision of the program | **open**: only revision 7 is in the image. Its release note names one mended fault and nothing on volume. Whether revision 6 has the three rings was not looked at | |

## 11. What the refuting agent found

A fresh AI agent was given the plan of the search, the diff and the rules, and told to refute the verdict, above all by finding a setting with which the volume holds. It ran 181 cases of its own (`R-…` in the table), read the source lines named above, ran four cases again and compared more than 30 quoted figures with the rows. **Nobody has checked its work or the corrections made after it.**

**It did not refute the verdict.** No setting brought any of the five small broken cases to hold with the plan's rim, and none brought all five inside 2 %. Worst volume error in per cent:

| Changed alone, with the rim of two cells | `K4-against` | `MA` | `MB` | `MD` | `MF-rim2` |
|---|---|---|---|---|---|
| nothing | +7.1 | +24.3 | −31.2 | −58.0 | +20.2 |
| `csurface=1` | +4.1 | **+1.1** | −33.9 | −58.2 | +7.3 |
| `csurface=3` (taken by the program, not on its help page) | +4.1 | +1.1 | −33.9 | −67.3 | +7.3 |
| `deformation=0` | −4.8 | +30.2 | −25.7 | −39.7 | +20.2 |
| limiter 2, 3, 4 | +6.6, +6.3, +6.5 | +24.5, +26.1, +25.3 | −14.6, +10.0, −41.3 | −69.8, −52.8, −51.0 | +23.3, not run, +23.2 |
| CFL number 0.5; 0.1 | +8.0; +2.8 | +27.4; +8.9 | −12.2; −88.8 | −55.2; −89.9 | +23.4; +7.3 |
| `csurface=1` with limiter 3 | +4.0 | +1.0 | +4.6 | −52.8 | +8.6 |
| `csurface=2`, `cstopping` 1 to 3, `clayers=1`, flags `k` and `t`, no flag `a`, all switches left out, `aoicoords` equal to the grid | as nothing | | | | |

Also tried on two cases and of no help: a least depth of 0.01 m, `cdispersion=1`, a release time map (the volume doubled), maps for `tslide`, `tstop` and `impactarea` (no change), `zones` (the program fell over), `slomo`, three phases. An area wider than the ground and a cell size other than the grid's make the program work on other grids than it was given, and lost 7 to 85 %. Not tried: a hydrograph, flags `m` and `v`, a coarser cell size.

**Why `MA` with `csurface=1` is not a mend.** Its volume ends near nothing because the tap at the upper end and the drain at the lower cancel. Beside its twin with a wide rim and the same option its ground differs by 2.1 m of depth on average, of 8 m, and by up to 11 m; the held ring is still at exactly 8.00 m.

**It confirmed:** the three rings, on all four sides, on grids of 30 × 50 and 50 × 30 cells, at cells of 2.5 and 60 m, and with the outer six cells dry; that the source lines say what section 3 says; every figure it compared; that the wide-rim cases have the same ground and water; and by better cases than ours that steps keep the volume.

**It corrected, and the text above now says so:** steps hold to within 0.05 %, not 0.01 %, and our own step cases had let hardly any water over the step; north and south were swapped in the names of turned cases; "no setting removed the creep" rested on one case; a lake in a bowl without walls gains a little; the rim that is needed is not a number of cells; "nothing about r.avaflow's physics" was too strong beside the sentence on A2; several sentences gave as fact what was inferred from small copies; the draft amendment mixed figures from two rim widths; a cell without ground counts as the edge.

**It could not confirm** the count "152 of 180" of the running comparison: the file committed on this branch has 25 rows of r.avaflow. The count was made by the first agent on 1 January 2027 from the file in the comparison's own folder, which was still being written and was only read.

## 12. Not verified

- Nothing at the size of the plan, and no case of the plan itself. Whether a rim of 20 cells is enough there is a guess from small runs.
- The reading of the source in sections 3 and 4 is one agent's. For section 3 the runs confirm it cell by cell. For section 4 they only fit it.
- Where in the source the outermost ring is emptied was not looked for.
- Release by hydrograph; revision 6; any other version of GRASS.
- The search of what others know was one agent's, with web searches that can miss things; it opened neither the papers of the scheme nor any mailing-list archive.
- The table of other programs was made from documentation alone.
- That serac's own solver gives the same results with a rim of 20 cells as with 2 was not run.
