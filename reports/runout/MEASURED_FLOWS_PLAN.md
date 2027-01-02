# Plan: solver 0.7.0 against flows that somebody measured

1 January 2027. Written by an AI agent (Claude) **before any run of the solver on these cases**, and
committed and pushed before the program that runs them exists. No person has reviewed it.
Solver: `serac-swe-voellmy` v0.7.0, as it ships. It is **NOT r.avaflow**.

> Nothing here runs on the Langtang corridor or on an event of the hindcast benchmark, and no
> Langtang arrival or reach is read or written. `solver.py`, `solver_kernel.py`, `params.py`, every
> bound, default and registered plan stay as they are. Nothing here can show that the solver is
> validated, whatever comes out.

## 1. Why

Every test of the solver so far was against a formula, against itself on finer cells, or against
another program (gaps 43, 84, 109, 218, 271 to 273, 297 to 299). None was against a flow that
somebody measured. This plan takes three open sets of measurements and says, before the runs, what
is compared and what counts as agreement.

## 2. What I have already seen

This matters for how much the predictions of section 7 are worth.

- **Malpasset: I have seen the measured times and depths.** The search results and the pages I
  read to find the data print them: the three transformers went out at 100, 1,240 and 1,420 s, so
  1,140 s from A to B and 1,320 s from A to C, and the nine depths of section 4.4 are in the text
  I took them from. I also saw what three other programs gave for the transformers (within 4 to
  13 % of the measured times). My predictions for Malpasset are therefore not blind.
- **USGS flume, June 2016: I have seen no measured value.** I read the metadata (which columns,
  which stations, the units) and a list of videos that gives the volumes. I opened none of the six
  data files. From general knowledge, not read in this session, I expect fronts of about 10 m/s.
- **Laboratory dam break: I have not seen the values for clear water on a dry bed.** One line of
  the data paper that passed my screen held front speeds of 1.0 to 1.35 m/s for reservoirs partly
  filled with sediment, which are other experiments.

## 3. Candidates

What was found in about two hours of search. "Checked" means that I read the record or its
metadata in this session; everything else is only listed.

| # | Measurement | Ground | Flow | Licence | Size | Without an account | Can test | Cannot test |
|---|---|---|---|---|---|---|---|---|
| 1 | **Malpasset 1959**: shutdown times of three transformers; 17 high-water marks of the police; arrival and highest level at 9 gauges of a 1:400 model of 1964 | Real valley, 18 km: gorge, bends, plain, sea. 13,541 heights digitised from a map of 1931 | Water, dam break | **None found** for the ground or the figures. The mesh is in TELEMAC's examples (the program is GPL) and in a public repository with no licence | 2 to 4 MB | Yes (checked) | Equations and numerics on real ground over 10 km; cells against a gorge; arrival and depth | Friction law (water), a flow that stops, steep release, anything beyond 13 km |
| 2 | **Teton Dam 1976**: observed arrival along about 100 km (arXiv 2206.00766, CC BY 4.0; only its title and licence were read) | Real river plain, modern elevation data | Water, dam breach over hours | Paper CC BY; the repository with its terrain (19 MB) states none | 19 MB and more | Yes (listing checked) | The only candidate of the length of the corridor | A breach that grows needs a hydrograph, which the solver cannot take in; ground from after the flood; cost |
| 3 | **USGS flume, June 2016** (doi 10.5066/F7N58JKH): thickness, normal and shear stress, pore pressure at 1,000 Hz at five stations; six flows of 8 and 10 m³; maps of the deposits | Concrete channel 95 m long, 2 m wide, 31 degrees, then a pad of 3 degrees | Debris flow, wet sand and gravel | Public domain ("no legal restrictions") | 107 MB of tables | Yes (checked; the host is slow) | Friction law and its carry-over between volumes; gap 272 on a steep slope; depth | Real ground, bends, long paths, ice |
| 4 | USGS flume run-up, 1994 and 1997 (doi 10.5066/F7JH3JB0): speed and thickness of the inflow, run-up height against a wall and a slope | Foot of the flume | Debris flow | Public domain | 0.2 MB | Yes (metadata checked) | Run-up (gap 84 g, j) | Needs an inflow with speed at a boundary; the obstacle's shape is in a paper I could not fetch |
| 5 | USGS flume, May 2017, gate release (doi 10.5066/P9NAFXW7) | As 3 | Debris flow | Public domain | not read | Yes (record checked in part) | As 3: a further series to judge on | As 3 |
| 6 | USGS flume, May 2017, natural release (doi 10.5066/P9QSZ4XO): slope failure by watering | As 3 | Landslide that becomes a flow | Public domain | 240 MB of tables, 9.8 GB of pictures | Yes (checked) | Release that is not a dam break | The failure itself is outside the solver |
| 7 | **Laboratory dam break, Shiraz** (doi 10.17632/nc573y67tp.3, and the data paper doi 10.1016/j.dib.2021.107082): water level at 20 places and 15 times, front speed over four stretches of 1 m | Level flume, reservoir 1.52 m long and 0.30 m deep | Water on a dry bed (also wet beds and silted reservoirs) | CC BY 4.0 | 0.1 MB | Yes (checked) | Equations and numerics of a front from rest | Friction (the bed is not described), any ground |
| 8 | Dam-break granular flows on slopes (Zenodo 20257992) | Laboratory slopes | Dry grains | CC BY 4.0 | 103 GB | Yes (listing only) | Coulomb friction alone | Too large for this task |
| 9 | Experimental flume dataset for debris flow study (Zenodo 10934619) | Small flume | Debris flow | CC BY 4.0 | under 0.1 MB | Yes (listing only) | Not known | Not read |
| 10 | LaharDB (Zenodo 19002613): a table of lahars from the literature | Volcano valleys | Lahars | CC BY 4.0 | 1.1 MB | Yes (listing only) | Perhaps speeds between two places | Not read; needs ground for each |
| 11 | Seismic and video records of a lahar at Fuego (Zenodo 21372182) | Real channel | Lahar, timed at stations | CC BY 4.0 | 44.6 GB | Yes (listing only) | A debris flow timed at stations on real ground | Too large; no release known |
| 12 | CADAM and IMPACT laboratory cases (bend of 90 degrees, the Toce valley model) | Laboratory, and a 1:100 valley | Water | Not found | not found | **No open copy was found** | Bends (never tested here) | Not obtainable in this task |
| 13 | WES flume of 1960 and 1961 (US Army, "Floods resulting from suddenly breached dams") | Sloping flume 400 ft long | Water, smooth and rough | Public domain by its origin | scans | Not fetched | A dam break on a slope with roughness | Tables are scanned pictures |

**Chosen: 1, 7 and 3**, water first. Malpasset is the only one on real ground that I could get
whole. The laboratory dam break is the only water case whose data may be committed. The flume is
the only one that tests the friction law, and its slope is where gap 272 should show. Teton would
say most about 100 km and is left for a next task: it needs an inflow at a boundary.

## 4. Case W1: Malpasset

### 4.1 Ground
- The 13,541 points and their triangles, from `geo_malpasset-small.slf` of TELEMAC's examples
  (`gitlab.pam-retd.fr/otm/telemac-mascaret`, `examples/telemac2d/malpasset/`). They were
  digitised by EDF from the IGN map of Saint-Tropez of 1931, from before the dam (George 2011,
  section 4.2; TELEMAC's validation text). **No licence was found, so no ground data is
  committed.** The fetch program records address, time and sha256, and whoever fetches the file
  can repeat the comparison.
- Cell height: the mean of the triangulated surface at 3 by 3 points inside the cell (design).
  Cells outside the mesh are closed.
- Not in the ground: buildings, bridges, the motorway embankment, and the change of the bed
  during the flood.

### 4.2 Release
- Water level 100 m above sea level in the reservoir, everything at rest, the dam gone at once
  (TELEMAC's text; Kyanjo et al., arXiv 2403.15435, section 6.3; Dewals et al. give the level as
  uncertain by about 0.5 m). The reservoir is every cell on the upstream side of the dam line,
  (4701.18, 4143.10) to (4655.50, 4392.10), that lies below 100 m and is joined to the reservoir.
- The sea: every cell below 0 m holds water up to 0 m.
- No flow in the river before the break. The sources call it unknown and small.

### 4.3 Friction
- **From publications, and not independent of the flood.** EDF's scale model gave a Strickler
  coefficient of 30 to 40 m^(1/3)/s (Dewals et al. 2006, who also find 35 fits best; TELEMAC uses
  30; George 2011 and Kyanjo et al. use Manning 0.033, which is 30). The scale model was itself
  tuned to the field marks. So this range already knows the flood; what it does not know is this
  solver.
- **The solver has no Manning law.** Its resistance is `g u² / (xi h)`, Chézy's, so
  `xi = K² h^(1/3)` holds at one depth only. I take the depth 10 m (design: between the 5 to 40 m
  of the measured depths and nothing finer). Primary runs: **K = 30 gives xi = 1,939 and K = 40
  gives xi = 3,447 m/s²**. Bracket, at the middle cell size only: K = 30 at 3 m (xi = 1,298) and
  K = 40 at 30 m (xi = 4,972). The difference between Chézy and Manning is part of "equations".
- `mu = 1e-6`. The parameter model refuses zero; this holds a slope of 1 mm in a kilometre.
- No entrainment (`c_e = 0`).

### 4.4 What is compared
| Point | Place (m, the mesh's own frame) | Measured | Source |
|---|---|---|---|
| A to B | A (5550, 4400), B (11900, 3250) | 1,140 s between the two shutdowns | TELEMAC's text; Bürgler et al., arXiv 2102.12862, table 5 (100 and 1,240 s) |
| A to C | C (13000, 2700) | 1,320 s | TELEMAC's text; 1,420 s in the same table of Bürgler et al. by the search result, to be read from the paper |
| A | | 100 s after the break | Bürgler et al., table 5 |
| S6 to S14 | nine gauges of the scale model, places as in TELEMAC's table | highest depth: 40.3, 14.6, 24.0, 12.8, 11.8, 8.3, 10.1, 6.8, 5.4 m | TELEMAC's text, which turned levels into depths with its own ground |

- Model arrival at a point: the first time the depth in its cell passes 0.1 m. Also given: with
  0.5 m, the time of the highest level, and the earliest and latest arrival among the 3 by 3
  cells around it.
- Speed: the mean front speed A to B and B to C along the straight line between them, model and
  measured alike. No speed was measured in 1959.
- The police marks and the arrival times at the model gauges are left out: I found their figures
  in no source that I could read. That is 26 points not compared, and it is said in the report.

### 4.5 What counts as agreement
- **Transformers.** The sources give the times to the nearest 10 or 20 s, and a transformer at
  the valley side goes out somewhere between the arrival of the water and its highest level
  (Dewals et al.). So a run **agrees on an interval if the measured interval lies between the
  model's interval of arrivals less 20 s and the model's interval from arrival at A to highest
  level at B or C plus 20 s.** Beside it the plain error of the arrival interval in per cent.
- **Depths.** The gauges are those of a 1:400 model, not of the flood, and no error is given. A
  millimetre there is 0.4 m. I count **within 20 % or 1 m, whichever is larger, as agreement**;
  this bound is a design choice and not the error of a measurement.
- **A cell size is judged by its own runs.** The finest size is "settled" only if its intervals
  differ from the next coarser by less than 5 %. If not, the report says that cells and equations
  cannot be separated there, and no coarse run is excused by a fine one.

### 4.6 Runs
- Cells of 60, 30 and 20 m (60 and 30 are what serac runs; the gorge is 100 to 200 m wide). If
  20 m costs more than 4 core-hours for the pair, 15 m is not tried; if less, one run at 15 m.
- 2,400 s of flow, CFL 0.45, dry depth 0.02 m, all defaults.
- The mesh frame is run as it is and also turned by 30 degrees (60 and 30 m, K = 30), since the
  solver's known faults depend on the angle to the grid.

## 5. Case W2: laboratory dam break (Vosoughi et al.)

- **Ground:** a level strip, 6.0 m long (the cameras cover 5.52 m; the end beyond is an outlet, a
  design choice), three cells wide between walls. Reservoir 1.52 m long, water 0.30 m deep, at
  rest; dry bed below; gate gone at once.
- **Friction: not known.** The data paper does not say what the bed is made of. Runs: almost none
  (`xi = 1e6`), and two design values, `xi = 4,000` and `xi = 1,000`, which at a depth of 3 cm
  would be Manning 0.009 and 0.018. **Nothing is judged on friction here**, and no value is fitted.
- **Compared:** front speed over the four stretches 1.52 to 2.52, to 3.52, to 4.52 and to 5.52 m
  (their table 2, clear water, dry bed); water level at the 20 places and 15 times of table 1 of
  the dataset. Model front: first depth above 2 mm (design), also 1 and 5 mm.
- **Error of the measurement:** 50 pictures a second, so 0.02 s on each time, on about 0.3 to
  0.7 s for a metre: 3 to 7 % of a front speed. Levels were clicked by hand on pictures; no error
  is given, and I take 5 mm (design).
- **Agreement:** front speed within 10 %; level within 5 mm or 10 %.
- **Cells:** 4, 2 and 1 cm. CFL 0.45, dry depth 1 mm, shortest step 1e-6 s.
- **Scale check:** the same case 100 times larger (lengths and depths by 100, times by 10, `xi`
  unchanged). The equations do not change under that. If the two differ by more than 2 % in
  front speed, the solver has a fixed length in it that matters in the laboratory; then the large
  run is the one judged, and the flume case below is run both ways too.

## 6. Case D1: USGS flume, June 2016

### 6.1 Ground
- A channel 2 m wide between walls. From the gate: 78 m at 31 degrees, then 7 m over which it
  flattens to 3 degrees, then a pad of 3 degrees, 10 m wide and 25 m long with an outlet at its
  end (Major 1997: 95 m long, 31 degrees over the upper 88 m, flattening to 3 degrees over the
  lower 7 m, gate 10 m below the head; Iverson, Costa and LaHusen 1992). **The shape of the
  flattening is not in what I read: a circular arc (design). The width and length of the pad are
  design too.**
- Stations at 2.5, 31.7, 65.4, 80.0 and 89.8 m from the foot of the gate, along the bed (the
  metadata). So three on the even slope, one on the arc, one on the pad.

### 6.2 Two readings of the same ground (gap 272)
- **Map reading, as serac reads elevation data:** `x` is horizontal, a station at distance `s`
  along the bed lies at `x = s cos(31°)` on the even slope, depth is upright.
- **Slope reading:** `x` is the distance along the bed and the bed falls by `tan(31°)` per metre
  of it. The solver's own equations are exact for this reading on a plane.
- Both are run. Their difference is gap 272 measured on a real flow.

### 6.3 Release
- 8 m³ (14, 15, 16 and 21 June) and 10 m³ (22 and 23 June) of wet sand and gravel behind the
  gate (the list of videos of USGS Open-File Report 2007-1315). Shape: a wedge with a level top
  against an upright gate (design); for 8 m³ that is 2.19 m high at the gate.
- The gate takes time to open and the model's is gone at once. The opening time is read from the
  `GateAngle` column and half of it is added to the error of every arrival.
- 16 and 21 June had large rocks added. They are judged like the others and marked.

### 6.4 Friction: fitted, and said so
- Nobody has measured `mu` and `xi` for this material, and the solver cannot work them out: the
  flow is carried by pore pressure, which a single phase does not have (gap 44).
- **Fit:** `mu` and `xi` are fitted, separately in each reading, to **two numbers only: the
  arrivals at 31.7 and 65.4 m of the experiment of 14 June**, at the middle cell size.
- **Judged, and never used in the fit: 22 arrivals**, at 80.0 and 89.8 m on 14 June and at
  all stations but 2.5 m on the other five days, **and the highest thickness at every station.**
  The station at 2.5 m is reported and not judged: it is 2.5 m from a gate that takes time to open.
- If the two arrivals cannot be fitted within 0.05 s inside `0 < mu < 1`, that is itself the
  result, and the nearest pair is used.

### 6.5 Agreement
- Measured arrival: the first time the thickness stays above 2 cm for 0.05 s. Model: the same
  threshold on the thickness at right angles to the bed.
- Error of an arrival: half the opening time of the gate, plus half the spread of the arrival at
  that station among the days of the same volume, and 0.1 s at least. **Agreement: within that.**
- Thickness: within the spread among days of the same volume, or 30 %, whichever is larger.
- Cells of 0.5, 0.25 and 0.125 m; CFL 0.45; dry depth 5 mm; 40 s.

## 7. Predictions, written before any run

| | Prediction | What would prove it wrong |
|---|---|---|
| P1 | Malpasset at 60 m: A to B is **late by 15 to 50 %** with both frictions, because the gorge is two or three cells wide (gap 109) | earlier than +15 %, or later than +50 % |
| P2 | At 30 m it is 5 to 20 % late, at 20 m within 10 % either way for K = 35 or so, and K = 30 is later than K = 40 by 8 to 15 % | any of the three outside |
| P3 | The finest two sizes differ by more than 5 %: not settled | they agree within 5 % |
| P4 | Depth at S6, in the gorge below the dam, is too low by more than 20 % at 60 m; at the plain gauges S12 to S14 most are within 20 % | S6 within 20 % at 60 m |
| P5 | Turning the grid by 30 degrees moves A to B by more than 10 % at 60 m | less than 10 % |
| P6 | Laboratory: without friction the model's front is **faster than the measured one by 20 to 60 %** over the first metre, and no more than 10 % nearer with `xi = 1,000` | within 10 % without friction |
| P7 | The scale check agrees within 2 % | more |
| P8 | Flume: the two arrivals can be fitted, with `mu` between 0.05 and 0.4 | no fit, or `mu` outside |
| P9 | Of the 22 judged arrivals, at least 15 agree, and the pad station (89.8 m) is the worst | fewer than 15, or the pad is not the worst |
| P10 | The model's highest thickness is **too low by 30 % or more** at 31.7 and 65.4 m: a single phase spreads where a real front stays steep | within 30 % |
| P11 | The map reading with the slope reading's friction arrives 8 to 15 % early at 65.4 m | outside |
| P12 | The 10 m³ flows arrive earlier than the 8 m³ ones in the model by less than 5 %; I do not know what the measured ones do | |

## 8. How the parts are told apart

- **Cells:** the same case at three sizes, and the finest two compared.
- **Friction:** Malpasset with both ends of the published range and the bracket of depths; the
  laboratory case with three values; the flume with fitted values carried to other days.
- **Ground data:** Malpasset read at the 3 by 3 cells around each point, the grid turned by 30
  degrees, and the cell's own ground beside the mesh's at each gauge.
- **Equations:** what is left when the others are small. Named beforehand: Chézy for Manning,
  the hydrostatic pressure at a front that has just been released, one phase for a debris flow,
  and the map reading of a steep slope.

These cannot be told apart fully, and the report says where.

## 9. Limits of effort

At most 2 processes, all at `nice -n 19`, 15 core-hours in all: Malpasset 10, flume 3, laboratory
1, the rest spare. At most 200 MB fetched. The flume tables are hashed as they arrive and only the
columns used are kept, at 100 Hz.

## 10. Sources read in this session

- TELEMAC-2D validation text and script for Malpasset, `examples/telemac2d/malpasset/doc/malpasset.tex` and `vnv_malpasset.py`, read 2027-01-01.
- George, D. L. (2011), Int. J. Numer. Meth. Fluids 66, 1000-1018, author's copy at bu.edu.
- Kyanjo et al., GeoFlood (v1.0.0), arXiv 2403.15435, CC BY 4.0.
- Bürgler et al., BASEMENT v3, arXiv 2102.12862, CC BY-SA 4.0.
- Dewals, Erpicum, Archambeau, Detrembleur and Pirotton, "Numerical tools for dam break risk assessment", orbi.uliege.be, handle 2268/2609.
- Iverson and Logan (2017), USGS data release, doi 10.5066/F7N58JKH, metadata only.
- Iverson and Logan (2016), USGS data release, doi 10.5066/F7JH3JB0, metadata only.
- Obryk, Iverson and Rapstine (2019), USGS data release, doi 10.5066/P9QSZ4XO, record only.
- Logan, Iverson and Obryk, USGS Open-File Report 2007-1315, list of videos.
- Iverson, Costa and LaHusen (1992), USGS Open-File Report 92-483.
- Major (1997), J. Geology 105, 345-366, copy at andrewsforest.oregonstate.edu (pub2364).
- Vosoughi, Nikoo, Rakhshandehroo and Gandomi (2021), Data in Brief, doi 10.1016/j.dib.2021.107082, CC BY 4.0, text without its tables; Mendeley Data doi 10.17632/nc573y67tp.3, record only.

Two publishers refused the request for the papers that describe the flume best (Iverson et al.
2010; George and Iverson 2014). They were not obtained another way.

---

*One line added after the runs, on 1 January 2027, and nothing else changed (the plan as it was before any run is commit `b5ad272`): the stored ensemble is from solver v0.2.0 and plays no part here. `validate-runout` asks every page of this folder to say so.*
