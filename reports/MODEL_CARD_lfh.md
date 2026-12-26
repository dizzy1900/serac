# Model card — M2, landslide force-history inversion (`serac.models.lfh`)

**Version** 0.2.1 · **Contract** `force-history` 0.2.0 · **Status** implemented, **not validated, and
with a known fault: do not rely on any force, mass or bearing below**. Two of four published
reproductions compute (three required), and the motivating event is refused.

> **The filter damages the Green's functions (found 2026-12-24, `RELEASE_STATUS.md` known gap 82).**
> This is so in 0.1.0, the sealed 0.2.1 and the candidate 0.3.0. The candidate 0.4.0 repairs it.
> The two-way band-pass is run on modelled responses that start at t = 0. What it moves to earlier
> times is dropped, and its edge handling distorts the start of what is kept. The records start
> 120 s earlier and are not cut this way. On noise-free synthetics at the station distances of the
> three events that 0.1.0 computed, peak force came back at 0.94–0.97 of the truth for a 40 s force,
> 0.81–0.88 for 90 s and 0.45–0.53 for 150 s.
>
> The peak forces, masses and bearings of every computed event are therefore unreliable, by an unknown
> amount: Bingham Canyon, Lamplugh and Blatten under 0.2.1, and Bingham Canyon, Taan Fiord and Lamplugh
> under 0.1.0 and 0.3.0. The fits that led to the refusals of Langtang, Chamoli and Taan Fiord used the
> same kernels. Whether the fault changed any refusal is untested. (Under 0.1.0 Langtang was refused on
> station geometry, before any fit.)
>
> The fault is not repaired here, because the configuration is sealed and the kernel and the
> regularisation have to be chosen again together, under a new pre-registration. The measurements are in
> `reports/m2/v0.3.0/README.md`. The numbers below are kept as they were recorded.

Long-period single-force inversion after Ekström & Stark (2013) and Allstadt (2013): modelled
Green's functions from a 1-D Earth model in the 20–150 s band, a grid search over trial source
locations by variance reduction (gSF), a regularised least-squares inversion for a
three-component force history at the chosen node, and two mass estimators whose union is what
serac publishes.

## Intended use

Estimate, within a few minutes of a confirmed detection, where a large mass movement
detached, what net force it exerted on the Earth, how long it lasted, which way it went, and
roughly how much mass moved — **each as an interval**, and each only when the recording
geometry can support it.

## Out-of-scope use

- **Not a detector.** It runs on a window supplied by something else and assumes a mass
  movement occurred. It will fit a force history to a tectonic earthquake if handed one.
- **Not a volume estimate.** It estimates *mass*, through an effective acceleration that
  depends on assumed friction. Converting to volume needs a density nobody measured.
- **Not a substitute for a field or satellite survey, and not an input to a warning.** The masses
  recorded so far are unreliable (see the warning at the top), and their intervals span more than an
  order of magnitude. The medians of the two published events that compute are within a factor of about
  1.5 of the published masses, but they come from damaged Green's functions. They are not fit for a
  warning decision or for an engineering one.
- **Not a small-event tool.** Below roughly 10⁷ m³, or beyond a few hundred kilometres of the
  nearest open long-period station, the signal is not in the records — see Chamoli below.
- The `status="failed"` outcome is a **result**, not a bug. It is the honest output whenever
  the geometry or the fit cannot carry a number.

## Data

| Input | What it is | Provenance |
|---|---|---|
| Waveforms | 1 sps records, 10 open stations per event, 0.5–15°, −180 s to +840 s about origin. LH? as archived; BH?/HH? decimated where a station has no LH? (ADR-0018) | LH? `provenance: real`, decimated `derived`, `source: fdsn_waveforms`; EarthScope, GEOFON, RESIF, INGV |
| Green's functions | **Modelled**, PREM (`prem_a_20s`) via EarthScope Syngine | `provenance: derived`, `source: iris_syngine`, `params.modelled: true` (ADR-0016) |
| DEM | Copernicus GLO-30 crops, three AOIs only | `provenance: real`, `source: dem_glo30` |
| Published figures | `data/references/lfh_published.json` | Fetched, hashed, DOI-resolved in session; each carries the verbatim sentence |

**Green's functions are never published on the bus.** As a `SeismicTrace` a modelled trace
would be indistinguishable from a recording downstream. `validate-lfh` enforces the isolation
structurally, by checking that no streaming, bus or domain module imports the machinery.

The 20–150 s band is why 1 sps suffices. Decimated BH? matches the archived LH? of the same sensor
at r > 0.999 and under 4 % misfit (II.NIL, KC.MRZ1; tested offline).

## Method

1. **Prepare.** One band per station (LH?, else BH?, else HH?), decimated to 1 sps before response
   removal. Channels are dropped for long gaps, flat lines, contradictory or out-of-band responses,
   and unknown or parallel horizontal bearings. Response removal to displacement, band-pass
   20–150 s (4-pole, zero-phase), window −120 s to +780 s about origin. Displacement never touches the bus:
   `SeismicTrace.units` is `Literal["counts"]`.
2. **Select and check geometry.** Distance window, amplitudes over 20× above or below the median
   dropped, then an azimuth-binned cap
   at 12 stations so a dense local cluster cannot outvote the station that closes the gap.
   **Refusal is decided here, before any inversion**, so a good-looking fit cannot argue it away.
3. **gSF.** 121 trial locations at 2 km spacing, coarse (5 s) force basis, λ fixed across the
   grid so nodes are compared like for like. Best variance reduction wins.
4. **Invert.** Full 1 s basis at the chosen node. Second-difference Tikhonov, **zero endpoints**
   (a mass movement starts and ends at rest, so its net force does too), λ from the L-curve
   corner and recorded.
5. **Mass, twice.** See below.
6. **Bootstrap.** 200 draws resampling stations (with replacement), band corners, λ, source
   depth and friction. Percentiles taken per sample, so the envelope brackets the median by
   construction.

### Two mass estimators, published as a union

| | A — `fmax_over_aeff` | B — `impulse_over_velocity` |
|---|---|---|
| Formula | `M = F_max / a_eff` | `M = max‖∫F dt‖ / (a_eff · t_acc)` |
| Geometry from | A trajectory-consistent solve on the DEM, or a published fall height and runout | The force history itself: `θ = atan(‖F_vert‖/‖F_horiz‖)` at peak horizontal force |
| External data | DEM or catalogue | **None** |

The DEM solve is a real use of the terrain: the force history integrates to a unit-mass path
whose every displacement scales as 1/M, so laying that path on the raster from the inverted
source location and requiring the modelled drop to match the ground's own drop closes the
system with one equation in one unknown.

They are **not independent**: both divide by an effective acceleration built from the same
friction range. They differ in the force functional (peak versus integral) and in where the
geometry comes from. The published interval is the **union**, never an average, and the
consistency ratio of the medians is reported whether or not it is flattering.

`MassEstimate` makes a point mass impossible to construct. That is a validator, not a
convention.

### Friction is a fraction of the slope, not an absolute coefficient

`a_eff = g sin θ (1 − φ)` with `φ = μ / tan θ ∈ [0.2, 0.8]`.

An absolute Coulomb coefficient can exceed `tan θ`, which describes a mass that cannot move.
Sampling one drives `a_eff` to a numerical floor and inflates the mass. Bingham Canyon, whose
Heim ratio is 0.29, sits below the middle of an unremarkable absolute range — the mass came out
**ten times too large** before this was fixed, with nothing in the output to say so.

## When serac refuses

Three conditions, all checked and all reported with the geometry stated:

| Condition | Threshold | Why |
|---|---|---|
| Too few stations | < 5 | A location from four stations is a number with no evidence behind it |
| Azimuthal gap | > 200° | The force azimuth is unconstrained across the gap |
| Fit quality | variance reduction < 0.20 | Records that do not contain the signal still invert to a smooth force history |

The variance-reduction floor refuses **more** than the brief asks. It was added after the
synthetic round trip showed a deliberately broken inversion returning a clean-looking answer at
VR = 0.11, and it was fixed at 0.20 when the failing runs sat at 0.065–0.089 and the passing
ones at 0.40–0.61. It can only ever make serac say less; it cannot make serac agree with a
figure it would otherwise disagree with.

## Results (seal `ae7fffbb…`, 2026-12-24)

**This configuration is not validated.** Two of four published reproductions compute; the gate
requires three. `validate-lfh` is red and is left red.

### Published reproductions, on multiband inputs

| Event | Published mass (kg) | serac p05 / **p50** / p95 (kg) | Overlap | Median ÷ published centre | VR | Gap |
|---|---|---|---|---|---|---|
| Bingham Canyon 1, 2013 | 5.6–8.4 × 10¹⁰ (ESEC) | 1.1 × 10¹⁰ / **4.6 × 10¹⁰** / 1.9 × 10¹¹ | yes | 0.68 | 0.379 | 99° |
| Lamplugh Glacier, 2016 | 1.34–1.41 × 10¹¹ (ESEC) | 1.2 × 10¹⁰ / **1.3 × 10¹¹** / 8.5 × 10¹¹ | yes | 0.91 | 0.361 | 128° |
| Taan Fiord, 2015 | 1.0–1.5 × 10¹¹ (Higman 2018) | **REFUSED** | — | — | 0.169 | 120° |
| Chamoli, 2021 | 26.5–27.3 × 10⁶ m³ → 5.9–6.5 × 10¹⁰ | **REFUSED** | — | — | 0.057 | 175° |

Neither median lies inside its published interval, so **0 of 4** meet the brief's "within stated
uncertainty". The broadband inputs made the reproductions worse, not better: on LH?-only inputs
the same code gives 0.425, 0.614, 0.402 and 0.089.

**A rule was added after seeing the reproductions fail.** On the first multiband run Lamplugh
refused too, at 0.116. Weights are one over the trace RMS and the amplitude cut dropped only
channels that were too loud, so one near-dead channel, ZQ.GAGA HH2, controlled the fit. The same
20× cut was then applied in both directions and the four events were re-run once. This was not
fixed in advance, and Lamplugh's result depends on it. HH2 peaks at 0.0042 of the median, 1/237,
which is far from the 1/20 line by the measure the code uses. By trace RMS a separate check put it
at 0.048, just under the line, so the cut is not clear-cut under every measure. The first run is
kept in `reports/m2/superseded/2026-12-24-one-sided-cut/`.

Taan Fiord is held down the same way by the horizontals of CN.YUK4, at 0.06–0.07 of the median.
The cut does not reach them and was not moved to do so.

### New events, run once each after sealing

| Event | Outcome | Geometry | Public figures |
|---|---|---|---|
| Langtang / Lhende Khola, 2026 | **REFUSED**: VR 0.164 against a floor of 0.20 | 10 stations, 131° gap, median SNR 7.5 | 100–200 × 10⁶ m³ (ICIMOD via Kathmandu Post, preliminary) |
| Blatten / Birch Glacier, 2025 | Computes, **exploratory only**: 2.1 × 10⁹ / 2.0 × 10¹⁰ / 1.2 × 10¹¹ kg, VR 0.388 | 10 stations, 101° gap, median SNR 1.8 | 9–10 × 10⁶ m³ (EGU 2026 abstracts) |

**serac has no Langtang mass.** The reason has changed. Broadband stations fixed the geometry, and
the signal is plainly in the records, but no single trial location explains enough of them. Why is
not established. Candidates: the 1/RMS weighting; one station at 0.5° beside nine at
6–15°; a 300 s source window for a multi-stage event; PREM under the Himalaya and Tibet. Only the last
has been studied, on earthquakes and synthetics and not on the Langtang records (below). The
refusal text says such records "do not contain the signal"; that sentence is generic and is not
what happened here. With no mass, there is nothing to compare with
published estimates. The table quotes only the figure in `data/references/lfh_published.json`; other
estimates have appeared since and are not collected here.

Langtang's 28 channels are identical with and without the two-sided cut, so the late rule had no
part in this refusal.

**Blatten's mass must not feed M4 or M5.** The configuration is unvalidated, the two estimators
disagree by a factor of 5.9, the terrain solve failed, and the interval spans a factor of 58. Its
move from a refusal at 0.191 came with different stations and with corrected sensor bearings, and
the two effects were not separated.

### How well PREM fits the paths to Langtang's stations

Measured on 18 earthquakes with published moment tensors, under rules registered first
(`reports/lfh_paths/RESULTS.md`, known gaps 90–94). No Langtang or Blatten record was opened and nothing in
M2 was changed.

- **The registered verdict is UNRESOLVED**, and no correction was adopted.
- Exploratory, designed after seeing the delays: at 40 s period Rayleigh waves arrive about 20 s later
  than PREM says and Love waves about 27 s. PREM explains 3 % of the variance of these records at
  20–150 s, M2's band.
- Synthetic: with the delays the GDM52 model predicts for Langtang, a 30 s force comes back at 0.34 of its
  true peak, a 60 s force at 0.70 and a 120 s force at 1.00. None is refused, so the 0.20 floor does not
  catch this error.
- That test does not explain Langtang's 0.164. Long pulses do not; path error with a short pulse might.
- Five of the ten stations have no usable calibration. IN.SHL's vertical is a quarter of a cycle late in
  2015–2020; it gave 3 of the 28 channels of the sealed Langtang run.

### Problems found in the 2026-09-03 runs

- Langtang's "3 stations" were 2. The fetcher filled 260–286 s gaps at G.WUS with zeros.
- Blatten treated horizontals as north/east that point elsewhere (FR.RIVEL LH1 at 137°, OE.CONA
  LH1 at 284°).

## Superseded results (seal `4762e79e…`, 2026-09-03, LH? inputs)

Kept as history. "Sealed" and "passed" below refer to that configuration.

**Every force, mass and bearing in this section was computed with damaged Green's functions. See the
warning at the top of this card.**

### Published reproductions (three overlap; one of four is within stated uncertainty)

| Event | Published mass (kg) | serac p05 / **p50** / p95 (kg) | Overlap | Median ÷ published centre | VR | Gap |
|---|---|---|---|---|---|---|
| Bingham Canyon 1, 2013 | 5.6–8.4 × 10¹⁰ (ESEC) | 1.6 × 10¹⁰ / **6.6 × 10¹⁰** / 2.7 × 10¹¹ | yes | **0.96** | 0.43 | 64° |
| Taan Fiord, 2015 | 1.0–1.5 × 10¹¹ (Higman 2018, seismic) | 1.1 × 10¹⁰ / **4.5 × 10¹⁰** / 2.0 × 10¹¹ | yes | **0.36** | 0.40 | 129° |
| Lamplugh Glacier, 2016 | 1.34–1.41 × 10¹¹ (ESEC) | 2.2 × 10¹⁰ / **1.9 × 10¹¹** / 1.2 × 10¹² | yes | **1.40** | 0.61 | 172° |
| Chamoli, 2021 | 26.5–27.3 × 10⁶ m³ → 5.9–6.5 × 10¹⁰ | **REFUSED** | — | — | 0.089 | 180° |

Two other published quantities are checked where they exist, both for Taan Fiord:

| Quantity | Published (Higman et al. 2018) | serac | Verdict |
|---|---|---|---|
| Peak force | "about 2 × 10¹¹ N" | 1.4 / **1.7** / 2.2 × 10¹¹ N | ratio 0.87 |
| **Runout bearing** | "an eastward-moving (**bearing 96°**) landslide" | **81 / 99 / 114°** | inside the interval, **3° from the median** |
| Duration | "lasting 90 seconds" | 293 / **296** / 297 s | **wrong — see below** |

**The bearing is not evidence that M2 works.** It is the force azimuth turned by 180°, because a slide
pushes the ground opposite to the way it travels, and nothing in the inversion is fitted to it. This
card used to call it the strongest independent check M2 has, because a wrong Syngine force convention (a
mirrored `F_north = -Ft`, or a flipped transverse sign) would move it conspicuously and would not show
up in a misfit. It is computed from the damaged kernels, and it is very sensitive to them. An
independent test of this configuration (0.1.0) on the recorded Taan Fiord data moved the force azimuth
from 280° to 6° when the damaged Green's functions were replaced by padded ones. Under config 0.3.0,
changing only the kernel padding moved the bearing compared with published values from 108° to 139° for
Taan Fiord, from 4° to 272° for Bingham Canyon and from 347° to 62° for Lamplugh
(`reports/m2/v0.3.0/README.md`). Agreement to 3° at one event may be chance. The padded values are not
corrections either.

**Duration is not a usable output.** serac returns 296 s against a published 90 s. The source
time series is 300 s long and the second-difference penalty spreads energy across it, so the
5%-of-peak threshold that defines duration simply reads back the window. It is reported in the
contract because the contract has a field for it; it should not be believed, and `duration_s`
is the one published quantity where serac and the literature disagree outright. Shortening the
source window would probably fix it, and doing so after seeing this number is exactly the
adjustment the seal exists to prevent — so it stands as a known defect for the next cycle.

Every median lands inside the magnitude sanity band [1/3, 3], so none of the three overlaps is
an artefact of interval width. Taan Fiord at 0.36 is close to the edge and should be read as a
weaker agreement than the other two.

### Chamoli 2021 — refused, and why it matters

Chamoli is in the brief as a reproduction target. serac cannot do it from open data. Its
event window is **quieter than its own pre-event noise**: median SNR 0.70 across 27 channels at
6.4–11.4°, and the best trial location explains 8.9% of the data variance. Cook et al. (2021)
worked from a dense regional network at ≤ 100 km; the open long-period stations within 15° of
Ronti are 51 in total, with a 180° gap, and a 27 × 10⁶ m³ event does not reach them.

Before the fit-quality floor existed, this same run returned a location, a duration and a mass
of 1.8 × 10¹² kg — thirty times the published-volume-derived figure — with a clean envelope and
a plausible waveform. That is the failure mode this component is built around.

### New events, under the sealed config

Both were run **after** `reports/m2/seal.json` recorded the config hash the reproductions
passed under, and `validate-lfh` checks that every run carries it.

| Event | Outcome | Geometry | Public figures |
|---|---|---|---|
| Langtang / Lhende Khola, 2026 | **REFUSED**: 3 stations, **317° gap** | Signal is present: median pre-event SNR **3.52**, and **57.3 at the best channel** (II.NIL) — the geometry, not the signal, is missing | 100–200 × 10⁶ m³ (ICIMOD via Kathmandu Post, preliminary) |
| Blatten / Birch Glacier, 2025 | **REFUSED**: VR 0.191 against a floor of 0.20 | 9 stations, 78° gap, median SNR 1.82 — good geometry, marginal fit | 9–10 × 10⁶ m³ (EGU 2026 abstracts) |

Blatten is a **marginal refusal** and is reported as one. The floor was set at 0.20 while
Blatten stood at 0.065, under a press-derived origin time. Correcting the origin to the Swiss
Seismological Service catalogue entry (13:24:26Z, event type *landslide* — five and a half
minutes before the "gegen 15.30 Uhr" in the event library, whose own stated uncertainty is
±900 s) lifted the fit to 0.191. The floor was **not** moved to let it through.

## Candidate config 0.3.0 — tested, not accepted

Config 0.3.0 (ADR-0021, pre-registered in `reports/m2/PREREGISTRATION_v03.md`) measures each
channel's noise, drops channels under twice that noise, and adds prediction and amplitude tests.
Bingham Canyon, Taan Fiord and Lamplugh compute under it, Chamoli refuses, and none of 2,012
noise windows and 191 earthquake windows computes. The method was designed after a similar noise null
on the same networks, so the noise result is not an unseen test. It breaks two of its six pre-seal
rules: the peak of a 90 s synthetic force comes back at 0.82–0.85, and the Taan Fiord runout bearing
is 126° off by the definition fixed in advance. It is not sealed, its ten validation events were not
inverted or scored, and the results on this card remain those of 0.2.1.

**Mass was not among the rules, and it does not agree.** Medians on the multiband inputs:

| Event | Published mass (kg) | 0.3.0 median (kg) | Estimator A ÷ B |
|---|---|---|---|
| Bingham Canyon 1, 2013 | 5.6–8.4 × 10¹⁰ | 4.94 × 10¹⁰ | 3.7 |
| Taan Fiord, 2015 | 1.0–1.5 × 10¹¹ | 4.35 × 10¹⁰ | 5.0 |
| Lamplugh Glacier, 2016 | 1.34–1.41 × 10¹¹ | 1.72 × 10¹¹ | 9.2 |

None lies inside its published interval. On LH?-only inputs Bingham Canyon's does, just
(5.63 × 10¹⁰), and the estimators disagree by 4.1 to 14.3.

**The agreement on peak force may come from errors that cancel.** Taan Fiord reads 1.96 × 10¹¹ N against
a published 2 × 10¹¹ N, and synthetics at Chamoli's far stations read about 1.0 of the truth, both
through the damaged Green's functions. With undamaged ones Taan Fiord reads 5.4 to 7.1 × 10¹¹ N. The far
result rests on 17 realisations at one force and one geometry. Details, and what a next version
needs: `reports/m2/v0.3.0/README.md`.

## Candidate config 0.4.0 — kernels repaired, not accepted

Config 0.4.0 (ADR-0027, `reports/m2/PREREGISTRATION_v04.md`) pads the Green's functions before the filter,
requires zero net impulse and chooses the smoothing again. Eight of its thirteen rules hold and five are
broken: one synthetic force is 1.509 times too large against a limit of 1.5, too many synthetic bearings
are reversed, Taan Fiord's peak force and bearing are off, Lamplugh's two mass estimators differ by 4.4,
and Bingham Canyon refuses on LH?-only input. It is not sealed, and the results on this card remain
those of 0.2.1. See `reports/m2/v0.4.0/README.md` and known gaps 100 to 103.

## Metrics

- **Reproduction**: interval overlap on mass, plus a magnitude ratio in [1/3, 3] (peak force,
  [1/2, 2]). **2 of 4 targets pass; two refuse.** The gate requires three.
- **Within stated uncertainty** (the brief's criterion, enforced by `validate-lfh` since
  2026-09-10): serac's median inside the published interval **and** the published centre inside
  serac's 5-95 %. **0 of 4 targets meet it**: the medians of Bingham Canyon and Lamplugh fall
  outside the published intervals. Published peak force, duration and bearing exist only for Taan Fiord,
  which refuses, so none of the three can be checked. Mass, peak force and duration are
  reported as unmet criteria, not errors, and bearing as a warning. Under the superseded seal 1 of 4 met
  it (Bingham Canyon), and Taan Fiord's duration (296 s) disagreed with the published 90 s.
- **Fit**: variance reduction 0.36–0.38 on the two that pass (0.40–0.61 on three under the superseded
  seal).
- **Direction**: not checked under this seal. The 3° agreement on Taan Fiord belongs to the
  superseded one, and does not count as a check while the kernels are damaged (see above).
- **Location resolution**: the radius containing every grid node within 0.02 of the best
  variance reduction, reported per event as `uncertainty_radius_km`. It is a resolution
  statement about the grid search, not a confidence interval.
- **Offline reproducibility**: `validate-lfh` re-inverts Bingham Canyon from committed bytes with
  the network refused and recovers the reported peak force to **4.9%** (the check allows a factor of two).

## Latency

Measured 2026-09-03 on a 10-core Apple Silicon box, not repeated since. The machine was shared with other work during part of
this session, so per-stage `perf_counter` timings are quoted rather than contaminated
wall-clock totals.

| Stage | Seconds |
|---|---|
| Waveform preparation (response removal, filter, window) | 0.2–3.9 |
| gSF grid search, 121 nodes, coarse basis | 5.3–10.8 |
| Final full-resolution inversion incl. L-curve | 0.6–0.8 |
| DEM trajectory solve | < 0.1 |
| Bootstrap, 200 draws, **serial** | 65–70 |
| **Warm total (Green's library present)** | **~72–80** |
| Green's library, cold, 405 sets / 810 Syngine calls, 6 workers | 26 |
| Green's library, cold, full 0.5–15° at 0.05° (291 distances, 582 calls) | ~40 (measured 16.2 calls/s at 6 workers, 2.9 serial) |
| **Cold total** | **~115** |

This section used to conclude that the ≤ 120 s target is met warm (~75 s) and marginally met cold
(~115 s). **That is withdrawn: see the correction below.** Two caveats were given with it, and they are
the reason the deployment prerequisite below still stands:

- The cold figure depends entirely on a third-party service answering in 60 ms per request. It
  was measured at 16 calls/s with six workers on uncached distances. Syngine's own endpoint
  proved intermittent during this session — the ESEC catalogue served 1 MB and then began
  404ing within the hour — and a service that is merely usually fast is not a latency budget.
- 90% of the warm cost is the bootstrap, which is 200 independent inversions run serially. It
  is embarrassingly parallel and untouched; on ten cores it should fall to under 10 s, putting
  the warm total near 20 s. That work was not done here and the number above is what was
  actually measured.

**Deployment prerequisite.** A per-AOI Green's-function library must be pre-built, or a local
`instaseis` database installed, before this component is put on a warning path. See
`infra/jobs/m2-greens-library.yaml`.

**Correction, 2026-12-24.** The table above has no committed run behind it. The reports of config 0.1.0,
now only in the git history, record 376–417 s of wall clock for the three computed events, of which
342–368 s is the bootstrap. The runs of 0.2.1 record 141 s (Bingham Canyon), 153 s (Lamplugh) and 302 s
(Blatten), of which 124, 138 and 188 s is the bootstrap (`reports/m2/bingham-canyon-2013-1.json`,
`reports/m2/lamplugh-glacier-2016.json`, `reports/m2/blatten-2025.json`). On committed evidence the
≤ 120 s target is **not met**.

## Failure modes

0. **Damaged Green's functions.** Not caught by any gate. See the warning at the top. The synthetic
   round-trip test misses it because its data come from the same kernels.
   `tests/unit/models/lfh/test_kernel_filter.py` holds a check that fails for 0.2.1 and 0.3.0 and passes for 0.4.0.
1. **No signal in the records.** Caught by the variance-reduction floor; Chamoli is the example. Under
   0.1.0 Blatten was another.
2. **Signal present but not fitted.** Caught by the same floor. Langtang is the example, and it is
   the motivating event. The floor cannot say why.
3. **Quiet channels dominate the fit.** Weights are one over the trace RMS, so a near-dead or
   wrongly scaled channel can control the answer. The 20× cut removes only the extreme case; Taan
   Fiord is lost to a milder one. Known gap 82(b), left for a later version.
4. **Geometry too sparse.** Caught by the station-count and gap rules. Langtang was the example while
   only LH? was read.
5. **Regularisation bias.** The L-curve corner over-smooths. On the synthetic round trip it
   recovers the peak force at **0.36×** and the shape at r = 0.41, where a lightly regularised
   solution gives 1.09× and r = 0.81. The criterion is the one the brief specifies and was not
   changed after this was measured; the λ jitter in the bootstrap carries part of the spread
   into the published interval, but a systematic low bias in peak force — and therefore in
   mass — is possible and is not corrected for.
   **Another low bias comes from the Green's functions**, which the filter damages at t = 0. On
   noise-free synthetics the peak force reads 0.94–0.97 of the truth for a 40 s force, 0.81–0.88 for
   90 s and 0.45–0.53 for 150 s (measured on config 0.1.0; the filter has not changed). With padded
   Green's functions the recorded peaks move by factors of 1.4 to 4.1 under 0.3.0. Those are not
   corrections. This affects every result on this card. See `reports/m2/v0.3.0/README.md`.
6. **Timing and geometry bookkeeping.** Three bugs of this kind occurred, none of which raised
   an error: a 120-sample Green's-function shift, a DEM profile drawn along the force azimuth
   instead of the direction of motion, and a naive great-circle station distance where Syngine
   uses geocentric latitude (a **36%** waveform misfit at 5°). All three now have tests.
7. **A single force is a model.** A slide that fragments, or one whose centre of mass turns
   sharply, is not one point force. Nothing here detects that.
8. **One Earth model.** PREM only. The bootstrap does not resample the Earth model, so
   whatever a different model would change is outside every interval quoted. On the paths to Langtang's
   stations PREM is tens of seconds early at short periods (known gap 90).
9. **Duration saturates the source window.** 291–294 s for the three events that compute under 0.2.1,
   and 296 s against 90 s published under 0.1.0. See above.
10. **The kernels are rotated with the wrong angle.** `rotate_to_zne` needs the direction in which the
    wave travels at the station. It is given the direction at the source. The two differ by 3 to 8
    degrees at the Langtang stations, which moves a synthetic peak force by 3 % at most in the median
    (known gap 91). The effect at other events has not
    been measured. It is not repaired, and it is not why Langtang is refused.

## Limitations

- **Mass is not measured, it is inferred** through an assumed friction range on an assumed
  planar slope. Entrainment, fragmentation and changing basal resistance are all absent.
- **The two estimators share their friction assumption**, so their agreement is evidence but
  not proof, and where no DEM and no published geometry exist they share their geometry too —
  the code labels that case `DEGRADED` in `assumptions[]`.
- **Chamoli's comparison interval is derived, not published.** No paper retrieved in session
  gives a Chamoli mass. The 5.9–6.5 × 10¹⁰ kg comes from the published 26.5–27.3 × 10⁶ m³ and
  a 21:6 rock:ice split, converted at 2222–2381 kg/m³. The arithmetic is recorded; the density
  range is an assumption.
- **The bootstrap is a spread over analyst choices, not a posterior.** Its draws are not
  independent and it does not include model error.
- **Source duration is fixed at 300 s.** A prolonged multi-phase collapse — Blatten's Birch
  Glacier is plausibly one — may not be representable in that window. This was noticed after
  the config was sealed and was deliberately not changed.
- **For Langtang the fit is now the binding constraint**, not open station coverage. That was the
  constraint while only LH? was read.

## Reproducing

```bash
uv run python scripts/build_lfh_references.py       # fetch, hash and DOI-resolve the sources
uv run python scripts/fetch_lfh_fixtures.py         # LH?/BH?/HH? waveforms, all targets
uv run serac lfh greens build --cache data/interim/greens --workers 6           # ~40 s against Syngine
uv run serac lfh run-all                            # all six events
uv run serac lfh summary                            # the reproduction table
uv run serac validate lfh                           # 26 checks, offline; 4 are unmet
```

`make validate-lfh` runs the gate alone. Everything except the first three commands works with
no network.

## References

Every published figure in `data/references/lfh_published.json` was fetched, hashed and
DOI-resolved in session; eight of ten sources clear that bar, and the gate fails below three.

- Ekström & Stark (2013), *Science*, doi:10.1126/science.1232887 — the method.
- Higman et al. (2018), *Scientific Reports*, doi:10.1038/s41598-018-30475-w — Taan Fiord mass,
  peak force and duration.
- Hibert et al. (2014), *GRL*, doi:10.1002/2014gl060592 — Bingham Canyon single-force analysis.
- Pankow et al. (2014), *GSA Today*, doi:10.1130/gsatg191a.1 — Bingham Canyon context.
- Cook et al. (2021), *Science*, doi:10.1126/science.abj1227 — Chamoli regional detection.
- van Wyk de Vries et al. (2022), *NHESS*, doi:10.5194/nhess-22-3309-2022 — Chamoli volume.
- EarthScope ESEC, e.g. doi:10.17611/DP/14768841 — catalogue masses.
- Swiss Seismological Service, doi:10.12686/sed/networks/ch — the Blatten origin.
