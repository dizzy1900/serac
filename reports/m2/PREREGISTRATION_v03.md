# M2 force-history inversion — pre-registration of config 0.3.0

**This file is committed before any 0.3 implementation.** It fixes the method, every new
constant, the development events, the validation events and the acceptance rules. The commit
that introduces it must precede, by git ancestry, every commit that changes
`src/serac/models/lfh/`, every 0.3 fixture and `reports/m2/seal.json` for 0.3.0. It is not
edited afterwards. If a number below turns out to be unworkable, the result is reported as it
falls and the number stays; a change needs a dated entry under section 12, committed before the
run it affects, and it may only make serac refuse more.

Written 2026-12-24 on branch `feat/m2-lfh-v03` (cut from `9f59458`), from two independent
designs and a set of checks made while merging them.

## 1. What had been seen when this was written

Nothing below is blind with respect to the four reproductions. All of this was known first:

- **Sealed results under 0.2.1** (`reports/m2/seal.json`, hash `ae7fffbb...`). Variance reduction
  on LH-only input, then on the multiband input: Bingham Canyon 0.425 then 0.379 (computes),
  Lamplugh 0.614 then 0.361 (computes), Taan Fiord 0.402 then 0.169 (refuses), Chamoli 0.089
  then 0.057 (refuses).
- **Langtang 2026 and Blatten 2025 have been scored under seal 0.2.1.** Langtang: 10 stations,
  131 degree gap, variance reduction 0.164, refused. Neither event is blind any more, for this
  version or any later one. Neither was inverted, re-read or used in any way for this plan.
- **Prototype results for the method below, on the four reproductions**, from both designs and
  from the merge checks (section 3). Every constant in section 5 was fixed after seeing them.
  The prototypes ran at the nominal source node on a 5 s force basis; the full pipeline (121
  nodes, 1 s basis, bootstrap) has not been run under 0.3 and its numbers will differ.

The prototype code is uncommitted scratch. None of its numbers is evidence for 0.3. They are
listed so that a reader can see what the choices were made on.

## 2. Diagnosis

Shown by both designs and reproduced in the merge checks unless marked otherwise.

1. **The sealed statistic averages over channels that hold no signal.** With weights of one
   over the trace RMS every channel carries equal power, so the variance reduction is the mean
   of the per-channel values. Between a third and two thirds of the selected channels have an
   event window under twice their own long-run noise. They contribute about zero, and where the
   model predicts signal on them they pull the force down.
2. **serac's signal-to-noise figure carries no information.** It divides by the RMS of 120 s
   of pre-event record in a 20-150 s band. (Designs only; not re-checked.)
3. **Adding stations lowered the fit because of specific channels, not coverage.** At Taan
   Fiord the horizontals of CN.YUK4 show no event signal yet carried full weight. Leave-one-
   station-out prediction of the sealed-style multiband Taan fit is -0.59: worse than zero.
4. **Chamoli's window is inside a teleseismic wave train.** USGS ComCat `us6000df9r`, Mww 6.0,
   Philippines, 2021-02-07 04:22:57 UTC, 28 minutes before the Chamoli origin. In the 900 s
   ending 7 minutes before origin the band RMS at G.WUS, IC.LSA, NK.KKN and IU.KBL is 6-34 times
   its earlier median. The model card's explanation (event too small to reach the stations) is
   not what the records show. Whether Chamoli is recoverable in a quiet hour is undetermined.
5. **The same sensor is counted twice.** `usable_traces` keeps every location code of the
   chosen band, so G.WUS, IC.LSA and II.NIL enter the Chamoli sets as both `00` and `10`.
6. **The L-curve is not the cause.** With PREM kernels and recorded noise a synthetic 2e11 N,
   90 s force comes back at 0.95-1.03 of its peak with shape correlation 0.99-1.00 on all three
   near-field station sets. The 0.36x in `tests/unit/models/lfh/test_inversion.py` belongs to
   that test's random kernels and white noise.
7. **Path delay is real but second-order within 5 degrees.** Bounded station shifts come out
   at 0-9 s and change the leave-one-out fit by 0.00-0.11. No development event tests 5-15
   degrees with a usable signal. (Designs only.)
8. **At 5-11 degrees a good fit does not mean a right amplitude.** Synthetic sources at the
   Chamoli station geometry, in recorded quiet noise, fit with variance reduction 0.8-0.9 and
   leave-one-out 0.8-0.9 while the peak force reads 1.2-1.5 times the truth. This is the
   geometry class of the motivating event.
9. **A fit floor alone is weak against earthquakes.** On 134 natural-earthquake windows seen by
   six Lamplugh LH stations, with the trial source at the landslide, the sealed method passes
   0.20 in 14. With a noise gate it passes in 31 of the 86 windows that keep enough stations.

## 3. Checks made while merging

Own solver on serac's design matrices; nominal node, 5 s basis, PREM, 20-150 s; development
events only. The designs disagreed on four points. What the checks found:

| Question | Design A | Design B | Finding | Decision |
|---|---|---|---|---|
| Noisy channels | keep all, floor the noise at the class median | drop below 2x noise | Both pass the development events. On the earthquake null the keep-all variant passes the pooled leave-one-out floor once (0.28); the gated variant peaks at 0.15-0.16 | gate |
| Weights, eps | 0.5 | 0.3 | Under the gate eps changes near-field results by under 0.07 in leave-one-out and under 10 % in peak force. At the Chamoli geometry the synthetic peak bias at 1e12 N is 1.51 (eps 1), 1.40 (0.5), 1.25 (0.3) | 0.3 |
| Station time shifts | adopt, bounded | diagnostic only | Gain 0.00-0.07 on real events (designs). Shifts add null passes on earthquake windows in design B's run | not adopted |
| Distance-dependent band | adopt | keep 20-150 s | Neutral on multiband sets (design A's own table) | not adopted |

Other findings from the checks:

- A fixed operator applied to noise windows is exposed to single-station transients: US.AHID
  reads 30-11,000 times its median noise for about 30 of the 100 minutes before Bingham, and
  ZQ.GAGA likewise before Lamplugh. A 90th percentile over few windows is therefore unstable;
  a median is not. Section 4.6 uses the median for that reason.
- Toney et al. 2021 give two masses per Iliamna event. The 2.1e9 and 3.0e9 kg quoted in one
  design are trajectory scaling factors that the paper calls not physically meaningful. The
  imagery masses, (22 +/- 14)e9 and (19 +/- 13)e9 kg, are the reference used here.

**Prototype results for the method of section 4** (multiband set, then LH-only set):

| Event | Stations kept | VR weighted | VR equal-weight | Leave-one-out | Supporting stations | Peak / noise | Peak force (N) |
|---|---|---|---|---|---|---|---|
| Bingham Canyon 1 | 8 of 10, 8 of 9 | 0.61, 0.70 | 0.52, 0.64 | 0.43, 0.55 | 6, 8 | 21, 17 | 1.23e11, 1.58e11 |
| Taan Fiord | 9 of 10, 9 of 9 | 0.50, 0.66 | 0.46, 0.62 | 0.44, 0.54 | 8, 8 | 25, 28 | 2.04e11, 1.99e11 |
| Lamplugh | 10 of 10, 9 of 9 | 0.70, 0.76 | 0.63, 0.67 | 0.63, 0.70 | 9, 9 | 19, 16 | 4.29e11, 4.68e11 |
| Chamoli | 8 of 10, 5 of 7 | 0.07, 0.13 | 0.08, 0.13 | -0.07, -0.38 | 0, 0 | 1.4, 1.4 | refused |

- Pre-event noise, 9 windows per set, 8 sets: 71 of 72 refused on geometry after the gate; the
  other fitted at 0.03. None computed.
- Earthquake windows (134): 86 keep enough stations; 31 of those pass the fit floor; highest
  pooled leave-one-out 0.15; never 5 supporting stations within a 200 degree gap. None computed.
- **The sealed statistic, taken over every channel before the gate, reads 0.34, -0.46 and 0.17
  for the three multiband solutions.** Two of three would not pass 0.20 on it. The floor in
  section 4.5 applies to the gated channels. Keeping the number 0.20 is therefore not, by
  itself, conservative; the added tests carry the burden.
- Taan Fiord against Higman et al. 2018: peak force 2.0e11 N (published about 2e11); runout
  bearing 105-109 degrees (published 96); energy duration 195-203 s (published 90 s).
- Synthetic sources at the Chamoli geometry, eps 0.3, truth 2e11 / 5e11 / 1e12 / 3e12 N: peak
  over truth 1.39 / 1.24 / 1.25 / 1.16 (median), peak over noise 2.1 / 2.3 / 3.0 / 4.2. One of
  28 realisations passed every test of section 4.5. **Under 0.3 a network like Chamoli's is
  expected to refuse any source below roughly 3e12 N.**

Not re-checked, taken from the designs: the week-long noise null (1,796 windows, none passing
the leave-one-out floor), the Earth-model comparisons, the size of path delays, the duration
estimators on synthetics, and the data-availability probes of section 7.

## 4. Method, config 0.3.0

Everything not listed here is exactly as in 0.2.1: PREM (`prem_a_20s`), 20-150 s, the 900 s data
window from 120 s before origin, the 300 s source window, zero endpoints, second differences,
the L-curve corner, the 121-node grid at one depth, the bootstrap and both mass estimators.
`min_stations` (5), `max_azimuthal_gap_deg` (200) and `min_variance_reduction` (0.20) keep their
values.

### 4.1 Noise record

- Fetch each channel from 7,260 s before origin to 840 s after. Decimate BH? and HH? as in
  ADR-0018, remove the response once over the whole record with the 0.2.1 settings, band-pass,
  then cut. The data window and the noise blocks get identical processing.
- Use only the gap-free run that ends with the data window (gaps up to `max_gap_s` are bridged
  as now). Nothing before the last longer gap is used.
- Noise blocks are 900 s long, start every 450 s, start no earlier than 300 s into the run and
  end no later than 300 s before origin. A full record gives 13.
- `n_i` is the median RMS of channel i's blocks. A channel with fewer than 5 blocks is dropped
  with a note.

### 4.2 One sensor per station

After the band is chosen, keep one location code per station: the one with the most usable
channels, ties broken by the lower code in string order.

### 4.3 Channel gate

`R_i` = RMS of channel i's data window divided by `n_i`. Keep the channel only if `R_i >= 2.0`.
The gate comes after the distance window and the two-sided amplitude cut, which are unchanged,
and before the 12-station azimuth cap. The geometry test then runs on the kept channels, before
any inversion, with the unchanged limits.

### 4.4 Weights

`w_i = 1 / sqrt(n_i^2 + eps^2 * s_i^2)`, with `s_i^2 = max(rms_i^2 - n_i^2, 0)`, `rms_i` the RMS
of the data window and `eps = 0.3`. The 0.2.1 weights are the case `eps = 1`. The grid search
maximises the variance reduction under these weights. Bootstrap draws reuse the main run's kept
channels and weights, as now.

### 4.5 Refusal

serac refuses unless every test holds. All are evaluated and reported even when one fails.

| Test | Rule |
|---|---|
| R1 geometry | at least 5 stations and a gap of at most 200 degrees among the kept channels |
| R2 fit | weighted variance reduction >= 0.20, **and** equal-weight variance reduction over the kept channels (the 0.2.1 statistic) >= 0.20 |
| R3 prediction | pooled leave-one-station-out variance reduction >= 0.20 |
| R4 support | at least 5 stations whose own leave-one-out value is >= 0.20, and the gap among those stations alone is at most 200 degrees |
| R5 amplitude | peak force >= 5 times the median noise-window peak force |

- Leave-one-station-out: for each station, solve again without its channels at the chosen node,
  with the same weights and the same lambda, and predict its channels. A station's value is
  `1 - sum(w^2 |d - p|^2) / sum(w^2 |d|^2)` over its channels; the pooled value is the same
  ratio over all kept channels. Neither is clipped at zero.
- Noise-window peak force: the final solution's operator (kept channels, weights, lambda,
  node, basis) applied to 901-sample windows that start where the noise blocks start. The
  peak is the largest three-component force magnitude. At least 5 windows common to all kept
  channels are needed, otherwise R5 fails.

### 4.6 Reported, never used to pass or refuse

- The equal-weight variance reduction over every channel before the gate, for continuity with
  0.2.1.
- `R_i` and kept or dropped, per channel; leave-one-out per station; every noise-window peak.
- Peak force with the gate at 1.5 and at 3.0.
- Background ratio: RMS of the last noise block over `n_i`, per vertical. More than 3 on at
  least half the verticals is stated as "elevated background", with any M >= 5.5 earthquake
  from ComCat whose 2.5-4.5 km/s surface waves cross the window. It is a stated cause of a
  refusal, never a reason to pass.
- Per station, the lag within +/-(1 s + 2 s per degree, at most 15 s) that best aligns data and
  prediction. Evidence for a later version; it does not touch the solution.

### 4.7 Duration

The reported duration becomes the 5-95 % span of cumulative squared force magnitude. The
5 %-of-peak figure is kept under its own name. **Duration stays labelled not validated** unless
rule D of section 8.3 is met. New output fields are additive; a major bump of the
`force-history` contract is an ask-first change and is not assumed here.

## 5. Constants and why

| Constant | Value | Reason | Seen first? |
|---|---|---|---|
| Noise record | 7,200 s before origin | 13 blocks, so the median survives 6 disturbed ones (45 minutes, longer than Chamoli's wave train); a 2 h live buffer is trivial; outcomes were stable from 30 minutes to 6 h in design B | yes |
| Block length, stride | 900 s, 450 s | The data window is 900 s, so the two RMS values are like for like | yes |
| Guard before origin | 300 s | Keeps origin-time error and precursors out of the noise; Blatten's first origin was 330 s off | no |
| Minimum blocks | 5 | Fewer and a median is one or two values | no |
| Gate `R_i` | 2.0 | Noise is at most a quarter of a kept channel's power. At 1.5 some pure-noise windows keep enough stations to be fitted; at 2.0 none of 72 did. At 3.0 Bingham's peak force moves 10-15 %, and with the 0.2.1 weights Lamplugh LH-only loses its supporting geometry | yes |
| `eps` | 0.3 | Central value of the PREM / ak135f / iasp91 waveform misfit at 1-5 degrees (design B). Lowest far-geometry amplitude bias of the three values tried. It raises the weighted variance reduction (Bingham 0.53 at eps 1, 0.61 at 0.3), which is why R2 also holds the equal-weight statistic to 0.20. **Never to be tuned** | yes |
| R3 floor | 0.20 | The fit floor's own number, on a statistic that is never above the fit. Events sat at 0.43-0.70 and nulls at or below 0.16 | yes |
| R4 station floor, count, gap | 0.20, 5, 200 | The existing limits, applied to the stations the solution actually predicts | yes |
| R5 ratio | 5 x median | Noise then drives at most about a quarter of the reported peak, the half-width of serac's published peak-force intervals. Median, because single-station transients make an upper percentile unstable. Events sat at 16-28, Chamoli at 1.4 | yes |

## 6. Considered and not adopted

| Idea | Why not |
|---|---|
| Station time shifts in the solution | Small gain within 5 degrees; more null passes on earthquake windows. Lag is reported only |
| Distance-dependent short-period corner | Neutral on the multiband sets; one more freedom |
| ak135f or iasp91 instead of PREM | Lower leave-one-out fit on most sets in both designs; no model wins |
| ak135f draws, eps draws or a station jackknife in the bootstrap | Not needed for any rule below. Earth-model error stays outside the intervals, as the model card already says |
| Class-median noise floor without a gate | See section 3 |
| Pure inverse-noise weights | Weight collapses onto 2-5 stations; passes 0.20 in 58 of 120 misaligned draws (design A) |
| GCV, discrepancy principle, lambda by cross-validation | No better than the L-curve corner on synthetics with real noise |
| Refusal on elevated background, or on one station's share of the weight | Built from the single Chamoli case, with no measured false-refusal rate. Chamoli refuses on R2-R5 regardless |
| 20-100 s band | Higher fit, peak force biased low by 15-25 % (both designs) |
| Lowering any existing limit | Not on the table |

## 7. Events

### 7.1 Development events (seen; not evidence)

| Event | Role |
|---|---|
| Bingham Canyon 1, 2013-04-11 03:30:24 UTC | Design and regression. Open defect: peak force 1.58e11 N LH-only against 1.23e11 N multiband |
| Taan Fiord, 2015-10-18 05:18:36 UTC | Design and regression. The only one with a published peak force, bearing and duration |
| Lamplugh Glacier, 2016-06-28 16:20:48 UTC | Design and regression. Its LH stations supply the earthquake null |
| Chamoli, 2021-02-07 04:51:18 UTC | Refusal case only: a coherent-interference window, not a small-signal test |
| Pre-event noise and earthquake windows on those networks | Nulls |
| Synthetic sources added to recorded noise (labelled synthetic) | Round trips |

**Langtang 2026 and Blatten 2025 are in neither list.** See section 9.

### 7.2 Validation events (never scored by M2)

No fixture, reference entry or report for any of these exists in the tree. All ten appear in
`data/features/discriminator/windows.json` as labelled M1 detection windows, and in the
committed ESEC catalogue (`data/fixtures/esec/esec_events_2026-09-03.xml`). M2 has never
inverted them. Origin time and source position are the ESEC catalogue values and are not
searched or adjusted.

| # | Event (ESEC id) | Origin UTC | Reference values | Source | Tier |
|---|---|---|---|---|---|
| 1 | Mount Meager (11) | 2010-08-06 10:27:35 | peak force 1.0e11 N; mass 1.0e11 kg (0.8-1.2e11) | doi:10.1002/jgrf.20110; ESEC | 1 |
| 2 | Karrat Fjord / Nuugaatsiaq (4) | 2017-06-17 23:39:12 | peak force 2e11 N; about 80 s; mass 1.1e11 kg from a scaling law with 50 % spread (0.55-1.65e11) | doi:10.5194/nhess-26-3291-2026 | 1 |
| 3 | Bingham Canyon 2 (21) | 2013-04-11 05:04:58 | mass 4.5e10 kg (3.6-5.4e10) | ESEC; event analysed in doi:10.1002/2014GL060592 | 1 |
| 4 | Mount Steele (43) | 2015-10-12 02:01:41 | mass 4.75e10 kg (4.5-5.0e10) | ESEC only | 1 |
| 5 | Mount Steller (23) | 2005-09-14 19:59:38 | mass 8.1e10 kg, no interval; 40-60 Mm3 | ESEC; doi:10.1029/2012GL052511 | 1 |
| 6 | Dickson Fjord (322) | 2023-09-16 12:35:45 | mass 5.5e10 kg (up to 1.03e11); 25 Mm3 | ESEC; doi:10.1126/science.adm9247 | 2 |
| 7 | Hunza-Attabad (269) | 2010-01-04 08:36:54 | mass 1.1e11 kg, no interval | ESEC only | 2 |
| 8 | Oso (12) | 2014-03-22 17:37:25 | mass 1.66e10 kg (1.46-1.84e10) | ESEC; doi:10.5194/nhess-15-1265-2015 | 2 |
| 9 | Iliamna Red Glacier (75) | 2016-05-22 07:57:34 | imagery mass 2.2e10 kg (0.8-3.6e10); eastward | doi:10.5194/esurf-9-271-2021 | 2 |
| 10 | Iliamna Red Glacier (149) | 2019-06-21 00:03:12 | imagery mass 1.9e10 kg (0.6-3.2e10); eastward | doi:10.5194/esurf-9-271-2021 | 2 |

Notes on these events:

- Tier 1 events are large and showed adequate geometry in a partial availability probe by the
  designs (records requested, completeness and gap computed; nothing inverted). Tier 2 events
  may refuse: three are small, Dickson Fjord is followed by a nine-day 92 s signal inside the
  band, and Hunza-Attabad had 5 stations and a 196 degree gap in the probe.
- Bingham Canyon 2 shares its site and paths with a development event and has the first slide
  inside its noise record (4 of 13 blocks). It tests noise handling, not new paths.
- The two Iliamna events share source and paths and count as one independent site.
- ESEC masses are themselves force-history products. Agreement with them is weaker evidence
  than agreement with an independent volume.
- Reference values were read in this session from Crossref abstracts, the two open-access
  papers and the committed ESEC file. Before the validation run each must enter
  `data/references/lfh_published.json` through `scripts/build_lfh_references.py` (fetched,
  hashed, DOI resolved). If a fetched value differs from the table, the fetched value is used
  and the difference is recorded. A value that cannot be fetched drops out of its rule, and
  that is recorded too.

### 7.3 How validation data are taken

- Stations are chosen by `scripts/fetch_lfh_fixtures.py` exactly as for the six existing sets
  (10 stations, azimuth-binned, three-component first, then nearest), with the longer record of
  section 4.1. No station is added or removed by hand.
- **No validation waveform is fetched until the 0.3.0 seal is committed.**
- Each event is run once under 0.3.0 and once under 0.2.1 on the same inputs, the same day.
  Every result is committed whichever way it falls.

## 8. Acceptance

### 8.1 Before sealing (development; passing is necessary and proves little)

Run with the committed implementation and the full pipeline.

| Rule | Requirement |
|---|---|
| P1 pre-event noise | Trial origins every 900 s through the 7 days ending 6 h before the origin, on the LH-only station sets of Bingham, Taan and Lamplugh (about 2,000 windows; at least 1,500 must be usable). Earthquakes are left in. **At most 0.2 % of windows compute.** Also 40 trial windows from the 8 h before each of the four multiband sets: none computes |
| P2 earthquakes | The 134-window Lamplugh list, plus at least 40 windows on the Bingham LH-only set drawn from ComCat by the same rule and committed before they are inverted. **None computes.** The Chamoli event window refuses |
| P3 reproductions | Bingham, Taan and Lamplugh compute on the multiband sets |
| P4 Taan Fiord | Median peak force within a factor 1.5 of 2e11 N; median runout bearing within 20 degrees of 96 |
| P5 synthetics | Near-field sets, 2e11 N and 5e10 N, 90 s, recorded noise: median peak ratio 0.85-1.15 at each. Chamoli station geometry with an ak135f truth, 5e11 to 3e12 N: no realisation that computes is outside a factor 1.5 of the truth |
| P6 station sets | Median peak force on the LH-only set over the multiband set within 0.67-1.5 for all three events. This bound was set knowing Bingham stands at 1.28. It guards against that getting worse; it is not evidence that the cause is understood |

The pass counts for each single test R1-R5 are reported beside P1 and P2, with the 95 % upper
bound on the rate. Windows overlap in their noise history, and that is stated with the bound.

**If any of P1-P6 fails, 0.3.0 is not accepted and the validation events are not run**, so
they stay unscored for a later version. The failing result is committed.

### 8.2 After sealing (each validation event once)

| Rule | Requirement |
|---|---|
| V1 coverage | At least 3 of the 5 tier 1 events compute |
| V2 peak force | Meager, if computed: median within a factor 1.5 of 1.0e11 N and 1.0e11 N inside the 5-95 % interval. Karrat, if computed: median within a factor 2 of 2e11 N. The 20-150 s band is stated beside both |
| V3 mass | Every computed event: serac's 5-95 % interval overlaps the published interval (or contains the published value where there is no interval). Among computed tier 1 events at most one median is outside a factor 2 of the published centre |
| V4 no confident error | No computed event, in either tier, has a median mass or a median peak force more than a factor 3 from its published value |
| V5 Iliamna pair | If both compute: median peak forces within a factor 2 of each other, and each runout bearing within 45 degrees of east |
| V6 noise on the new networks | 40 trial windows from the 8 h before each validation station set (ending 1 h before origin). **At most 1 computes in total** |
| V7 against 0.2.1 | Reported for all ten. If at least 3 events compute under both versions, the median absolute log mass ratio under 0.3 must not exceed that under 0.2.1 |

A tier 2 refusal is a result and is reported as a sensitivity limit. A tier 1 refusal counts
against V1 only.

### 8.3 Verdict

- **Accepted, near range**: P1-P6 and V1-V7 all hold. This covers station sets whose kept
  stations have a median distance of at most 5 degrees.
- **Accepted, far range**: as above, and at least one validation event whose kept stations
  have a median distance above 5 degrees computes and meets V3 and V4. Section 3 gives reason
  to expect that this may not be reached. If it is not, 0.3 makes no claim beyond 5 degrees.
- **Rule D, duration**: the duration label is lifted only if the energy duration is within a
  factor 1.5 of the published value for both Taan Fiord (90 s) and Karrat (about 80 s). The
  prototype reads 195-203 s at Taan Fiord, so this is expected to fail. It does not affect the
  verdict on force and mass.
- **Failed**: any rule above is broken. Then:
  - the result is committed and `RELEASE_STATUS.md` says so;
  - the seal note reads NOT VALIDATED and no 0.3 mass feeds M4 or M5;
  - the ten validation events become development events;
  - a later version needs events M2 has never scored.

A threshold is never moved after its result is known. Section 12 allows one kind of change
before a run: a stricter refusal.

## 9. Langtang and Blatten

- Both were scored under seal 0.2.1. **Neither is blind, and neither can validate 0.3 or any
  later version.** Any 0.3 result for either is a labelled re-run.
- Until the conditions below are met, no 0.3 code path fetches, reads or inverts either
  event, and no test uses their waveforms. Their 0.2.1 reports and the 0.2.1 seal move to
  `reports/m2/superseded/` unchanged when 0.3.0 is sealed.
- **Langtang is run once, later, and only if both hold:**
  1. acceptance is recorded as met for its range. Its 0.2.1 report lists stations from 0.51 to
     14.83 degrees, mostly beyond 6, so it needs far-range acceptance;
  2. a separate go-ahead from the project owner, given after the validation results are
     committed and named in the commit that adds the run.
- The run is published whichever way it falls. If it computes, that is not confirmation. No
  config change may afterwards be justified by it.
- Blatten is handled the same way; near-range acceptance is the condition that applies to it.

## 10. Order of work

1. This file (the commit you are reading).
2. An ADR recording that the gate and the weights replace two clauses of ADR-0018 ("no
   signal-to-noise cut", weights of one over RMS).
3. Implementation with offline tests; longer records for the four development sets, each with
   a manifest entry. Null-suite records are DVC-tracked, not committed fixtures.
4. P1-P6, once. Results committed.
5. Seal 0.3.0 with `serac lfh seal --supersede`.
6. Only if P1-P6 passed: fetch and run the validation events, V1-V7, verdict, all committed.
7. Section 9, if and when its conditions are met.

`validate-lfh` should check the ancestry in steps 1, 5 and 6 mechanically, as `validate-watch`
does for its own pre-registration.

## 11. Known risks

1. **Far range is the weak point.** Fit and leave-one-out prediction do not protect amplitude
   at 5-11 degrees (section 2, item 8). R5 is the only guard and it was checked on one
   geometry. PREM has no path correction, and Himalayan and Tibetan paths are untested.
2. **The fit floor is easier than it was.** It now applies to gated channels (section 3). On
   earthquake windows the fit floor alone passes about a third of fitted windows. R3 and R4
   carry the burden, and their margin over the hardest null seen is small (0.15-0.16 against
   0.20).
3. **Overfitting to four North American events within 8 degrees.** Every new constant was
   fixed after seeing them.
4. **Peak forces rise.** Taan Fiord from 0.9e11 to 2.0e11 N and Lamplugh from 3.1e11 to 4.3e11 N
   on the multiband sets. Lamplugh's mass will move further above its published value. The mass
   estimators were not run.
5. **Bingham depends on the station set** by about 28 %, cause unknown. The UU 60 s sensors
   may read low at long periods (design A; not shown).
6. **Noise is assumed stationary.** A disturbance that starts inside the event window is not
   in `n_i`. Pre-event transients of several thousand times the median do occur (US.AHID,
   ZQ.GAGA).
7. **Green's functions beyond 100 s.** Syngine states a maximum period of about 100 s for its
   databases and the band runs to 150 s. Not tested by either design.
8. **The earthquake null puts the trial source at the landslide.** An earthquake near the site
   can fit a single force well. Telling the two apart is M1's job, not M2's.
9. **Sensitivity is lost.** Moderate events on sparse networks will refuse. That is intended,
   and it may mean 0.3 still refuses the motivating event.
10. **Cost.** Two hours of record per channel, one solve per station, and noise-window solves.
    Latency was not measured.
11. **Prototype, not product.** 5 s basis, nominal node, 100-minute noise records, uncommitted
    code. Every number in section 3 must be regenerated by the implementation.

## 12. Amendments

None.

## References

DOIs resolved through the Crossref API on 2026-12-24. ESEC catalogue entries are cited by event
number from the committed fixture.

- Allstadt (2013), *JGR Earth Surface*, doi:10.1002/jgrf.20110 — Mount Meager force history.
- Aochi et al. (2026), *NHESS*, doi:10.5194/nhess-26-3291-2026 — Karrat Fjord source time function.
- Ekström & Stark (2013), *Science*, doi:10.1126/science.1232887 — the method.
- Hibert et al. (2014), *GRL*, doi:10.1002/2014GL060592 — the two Bingham Canyon slides.
- Hibert et al. (2015), *NHESS*, doi:10.5194/nhess-15-1265-2015 — Oso.
- Higman et al. (2018), *Scientific Reports*, doi:10.1038/s41598-018-30475-w — Taan Fiord.
- Moretti et al. (2012), *GRL*, doi:10.1029/2012GL052511 — Mount Steller.
- Svennevig et al. (2024), *Science*, doi:10.1126/science.adm9247 — Dickson Fjord.
- Toney & Allstadt (2021), *SRL*, doi:10.1785/0220210004 — lsforce, weighting options.
- Toney et al. (2021), *Earth Surface Dynamics*, doi:10.5194/esurf-9-271-2021 — Iliamna.
