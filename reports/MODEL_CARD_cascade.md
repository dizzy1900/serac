# Model card — M5 cascade: avoided-loss computation and CAP alerting

> **No damage function, replacement value or warning-benefit parameter in this component was
> measured on this corridor.** Since 2026-12-24 two inputs come from published documents: the
> settlement curve, fitted to a debris flow in South Tyrol, and the two per-megawatt costs that
> bound the hydropower value. Applying them here is still an assumption. Every other parameter has
> no source and is declared `provenance=assumption` in `src/serac/cascade/damage.py`. All of them
> are repeated verbatim in `AvoidedLossResponse.assumptions[]`. The monetary outputs are what the
> stated parameters imply; they are not a loss estimate.

> **On both end-to-end replays the chain stops before a forecast exists.** serac produced no
> cascade forecast and no CAP alert for Chamoli 2021 or Langtang 2026. See
> `reports/e2e/chamoli-2021.md` and `reports/e2e/langtang-lhende-2026.md`.

| | |
|---|---|
| Component | M5 — avoided-loss accounting and alerting |
| Code | `src/serac/cascade/`, `src/serac/alerting/`, `src/serac/adapters/alerting/`, `src/serac/pipelines/e2e.py` |
| Contracts | `AvoidedLossRequest` / `AvoidedLossResponse` v0.1.0 (three statuses, `by_asset` populated since 2026-09-10), `CAPMessage` v0.1.0 |
| Gate | `make validate-e2e` (`src/serac/validation/e2e.py`) |
| Alerting | CAP 1.2, enveloped Ed25519 XML-Signature (RFC 9231), file and HTTP POST sinks |
| Reports | `reports/e2e/{chamoli-2021,langtang-lhende-2026}.{md,json}`, `reports/e2e/latency.json` |

## Intended use

Given a `CascadeForecast` and an exposure schedule, produce **expected loss with no warning
against expected loss with the lead time serac would deliver**, per asset and per transect,
every figure an interval; and turn the same forecast into a signed, schema-valid CAP 1.2
message with per-transect ETAs.

The realistic user is a downstream decision or financial layer that supplies its own exposure
and its own replacement values through `AvoidedLossRequest` and reads
`AvoidedLossResponse` — never by importing serac internals. `serac cascade avoided-loss
--request <file>` is that entry point.

## Out-of-scope use

* **Not a loss estimate for any real event.** Only the settlement curve is published, and it is
  from another mountain range. Seven of the fourteen Langtang
  assets carry a published cost, of a whole project (`docs/ASSET_VALUES.md`). A figure this component produces from
  serac's own data is the output of stated assumptions applied to a hazard input that is
  itself unvalidated.
* **Not an underwriting model, a rating basis, or a reserve calculation.** The intervals do
  not represent a loss distribution: they are the span implied by the stated parameter ranges.
  A total is the sum of the assets' low ends and of their high ends, which is not a range with a
  known chance (`serac.cascade.compute`, gap 54).
* **Not a life-safety count.** Expected fatalities and lives-in-warned-zone are always `null`.
  The settlements in `data/aoi/lhende-khola-trishuli/exposed_assets.geojson` carry resident
  population ranges with no `best`, nothing covers travellers, traders or workers, and serac has
  no sourced estimate of how many people a warning would move.
* **Not an operational warning system.** A CAP message serac produces is `status: Test` or
  `Exercise` under the current confidence tiers. serac is not a warning authority in any
  jurisdiction and has no dissemination path.
* **Not evidence about the 180 s design budget.** No end-to-end latency was measured, because
  no CAP message was produced.

## The damage functions, and their sources

One saturating family, five parameter sets:

    fraction(d) = 1 - exp(-(d / d0) ** p),  clamped to [0, 1], fraction(0) = 0

`d` is flow depth at the asset in metres. The loss interval uses the large `d0` for its low end
and the small `d0` for its high end, so it brackets the parameter uncertainty.

| Function | Applies to | `d0` (high-damage / central / low-damage), m | `p` | Source |
|---|---|---|---|---|
| `hydropower-headworks-v0` | hydropower_plant | 1.0 / 2.5 / 6.0 | 1.2 | **none — assumption** |
| `hydropower-powerhouse-v0` | hydropower_plant | 2.0 / 5.0 / 12.0 | 1.5 | **none — assumption** |
| `bridge-v0` | bridge | 1.5 / 4.0 / 9.0 | 2.0 | **none — assumption** |
| `settlement-papathoma-koehle-2012` | settlement | 2.0 (single value) | 2.974 | Papathoma-Köhle et al. (2012), eq. 1; **its use here is an assumption** |
| `built-other-v0` | border_post, road, other | 2.0 / 5.0 / 10.0 | 1.0 | **none — assumption** |

The reasoning behind each shape is in the `rationale` field of the corresponding
`DamageFunction` and is qualitative: headworks sit in the channel and are loaded by the first
metre; a powerhouse sits on a terrace; a bridge is unaffected until the deck is loaded and then
fails over a narrow band (hence `p = 2`). The settlement curve is not reasoned but fitted, by its
authors, to 51 buildings hit by the 1987 Martell debris flow. Its input is deposit height at a
building and not flow depth in a channel, few of its data exceed 2 m, and the paper prints no
parameter uncertainty, so a settlement's loss interval reflects depth uncertainty only. A run-of-river plant is split 35% headworks / 65% everything
downstream — also an assumption, and also unsourced.

**Why the rest is not cited.** `CLAUDE.md`'s citation rule requires a document retrieved and
hashed in-session before a number may claim a source. No depth-damage curve for Himalayan
run-of-river hydropower, Nepali highway bridges or Nepali settlement building stock was fetched.
The settlement curve describes buildings in another country, which is why it carries the
`ASSUMPTION` marker as well as its source.

## Replacement values

* A value supplied by the caller in `ExposureItem.replacement_value` always wins. serac's own
  exposure layer supplies one for seven Langtang plants: published costs of whole projects, each in
  its own currency and price year, never converted or adjusted for inflation.
* An asset whose record says that a search found no value stays **undetermined**.
* Otherwise, a **hydropower plant** with a sourced installed capacity is valued at
  **1.584–2.997 million USD per MW (2026 prices)**, with `best: null`. The bounds are the Nepal
  government's indicative rate for this event and the project cost of Upper Trishuli-1. Applying
  them to every plant is an assumption.
* Otherwise the asset's value is **undetermined**. Bridges, settlements, border posts and roads
  get no derived value at all: serac holds no sourced unit cost that fits them, and a class
  average applied to an asset serac knows little about is a fabricated number, not an estimate.

A plant's value is split 35/65 between headworks and powerhouse. That split is a guess, and it is
applied to a cost that also pays for tunnels, land and lines. Of the plant lines in Chilime's
accounts the headworks are about a tenth (`RELEASE_STATUS.md`, gap 121).

Losses keep the currency and price year of the value, and totals have one row for each pair. Until
2026-12-30 every loss was labelled USD 2026 and all were summed. No committed figure was affected.

## Warning benefit

How much of an asset's physical loss a warning of lead time *L* avoids, ramping linearly
between a threshold and a saturation lead time. All assumptions.

| Asset type | Avoidable share | Ramp (min) | Reasoning |
|---|---|---|---|
| hydropower_plant | 2–15% | 10 → 60 | trip the units, close gates, de-energise, evacuate the hall, move mobile plant. The civil works cannot be moved. |
| bridge | 0–2% | 5 → 30 | a warning cannot protect a bridge; only what is standing on it. The life-safety benefit of closing it is real and is not a monetary saving. |
| settlement | 0–5% | 10 → 60 | movable contents, livestock, vehicles. Buildings cannot be moved; the benefit that matters is lives, which serac cannot count. |
| border_post / road / other | 0–5% | 5–10 → 30–60 | catch-alls; replace before using any figure derived from them. |

Avoided loss is the baseline loss times this share, with the same draw of value and damage in both
cases: `low × low share` to `high × high share`. With lead time at or below the threshold it is
exactly zero. Until 2026-12-24 the engine subtracted opposite ends of the two loss intervals
instead, which credited a useless warning with nearly the whole asset. No committed figure was
affected, because no asset has been costed.

## What the chain actually did

`reports/e2e/*.md` carry the full timeline. In summary, on the committed repository:

| Stage | Chamoli 2021 | Langtang 2026 |
|---|---|---|
| waveform (committed fixture) | produced — 2 receivers, 8 min window | produced — 2 receivers, 8 min window |
| detection, M1 executed here | **did not fire** — 2 receivers vs a 3-station minimum; no window was ever scored | **did not fire** — same |
| detection, M1's own recorded run | **withdrawn 2026-12-24**: the alarm once recorded at 210 s (`sliding_180s`) cannot be told apart from the detector's background alarms, 4 of them in the hour before the failure on 7 receivers with data (`reports/MODEL_CARD_discriminator.md`) | **no mode fired at all**; 12 receivers selected, 2 with data, no window scored |
| LFH, M2 | **refused** — variance reduction 0.089 vs a 0.20 floor, 7 stations, median pre-event SNR 0.70 | **refused** — 3 contributing stations vs a minimum of 5, azimuthal gap 317° |
| runout, M4 | not reached | not reached |
| CAP, M5 | not reached | not reached |
| avoided loss, M5 | not reached (no frozen ensemble for this corridor) | ran on the frozen ensemble **design prior**; costed **0 of 14** assets |

**Both chains stop at detection on the committed fixtures**, and both would stop at M2's
refusal even with M1's full receiver set. M1's own
recorded runs do not help either: on Chamoli it alarmed before the failure, and on Langtang it
never scored a window. With all six receivers that have data it calls Langtang `tectonic` at 0.85.

### The Langtang table, and why it is empty

`make underwriting-check` runs the computation for the Lhende AOI on the best input serac has:
the frozen runout ensemble's design prior (230 members, design hash `ce679a8f…`, hashed before
any comparison was made). It is a sampling design conditioned on nothing — **not** a forecast
of the 26 August 2026 event, for which no release volume exists.

0 of 14 assets could be costed:

* **10 assets** sit at `syabrubesi`, `betrawati` or no transect at all. No ensemble member
  reaches `syabrubesi`, `betrawati` or `galchhi` (0 of 230 each). They are reported
  `undetermined`, **not** zero: the frozen ensemble stops short because of its parameter ranges,
  its time limit and a solver error (`reports/runout_range/REPORT.md`), and the real cascade
  reached ~100 km.
* **4 assets** sit at `rasuwagadhi-gyirong`, which 45 of 230 members reach, with modelled
  arrivals of 15.7–43.6 min after origin. The committed ensemble artifacts record arrival
  times and not stages, so there is no flow depth to put into a damage function. Filling it
  with a deposit depth measured at a nearby constriction would be a substitution, not an
  estimate, and is refused.

The counterfactual alert-issue delay, assembled from measured stage numbers (M1's own
theoretical floor of 153.3 s for the causal `sliding_180s` mode + M2's measured wall clock +
M4's measured 1.7 ms surrogate inference + a stated 30 s dissemination allowance) is **187.6 s
for Langtang and 217.1 s for Chamoli**. Against the ensemble prior's arrivals at
`rasuwagadhi-gyirong` that would have been **12.5–40.5 min of lead time** — had a forecast
existed, which it did not. That number is a counterfactual and is never called a delivered
lead time.

## The CAP generator

Every field is derived by a stated rule, and the rule that fired is written into the message as
a `parameter` so a recipient can see why they were told what they were told.

| Field | Rule |
|---|---|
| `status` | `unqualified → Test`, `low → Exercise`, `medium → Exercise`, `high → Actual`. A `stub`-provenance forecast is forced to `Test` regardless. `Actual` is reserved for `high`, which no serac model reaches. |
| `scope` | follows `status`: only `Actual` is `Public`; `Test` and `Exercise` are `Private`, addressed to the operators list. |
| `urgency` | main flow, **measured from the send time**: earliest arrival still in force ≤ 90 min away `Immediate`, further `Expected`, `Unknown` when no transect is reached or nothing is in force. A place stays in force for 1 h after its arrival window closes. The 90 min allow 30 min to get clear. **Both the hour and the 30 min are assumptions.** `Past` is never emitted. |
| `onset`, `expires` | per block. `onset` is the earliest arrival in force, never before `sent`. `expires` is the later of `sent` + 6 h and the latest arrival that block warns about + 1 h. |
| dam-breach surge | its own `info` block, conditional on a dam forming and breaching: `Prepare`, never `Evacuate`, severity `Unknown`, own certainty and times. No block when the upper dam probability is below 0.01 (**an assumption**); the text then still gives the probability. |
| stale forecast | nothing is in force: refused as `Actual`; as Test or Exercise it carries `responseType` `None`, `serac:stale_forecast` and a headline starting `OUT-OF-DATE FORECAST`, and the HTTP sink will not transmit it. |
| `severity` | largest modelled peak stage in force through a threshold table (5 / 2 / 0.5 m). `Unknown` when a transect has no modelled stage, unless another gives `Extreme`. A block that says `Evacuate` is at least `Severe`, so a severity filter cannot drop it. **The table and that floor are assumptions**, stated as such in `serac:severity_rule`. |
| `certainty` | from the tier. `Observed` is never emitted: serac forecasts, it does not observe. |
| `area` | emitted only when the forecast has a footprint or reaches a transect. A footprint becomes a CAP `polygon` (`lat,lon`; interior rings are dropped because CAP cannot express a hole); transects still in force become `geocode` entries. **No geometry is invented**, and an `Actual` alert is refused without a polygon. |
| `identifier` | forecast id, issue time, send time and a digest of the content, so different content never shares one. |
| `parameter` | per-transect ETA, absolute earliest/latest UTC, peak stage, peak discharge, delivered lead time (negative when the flow arrives first), damming, secondary surges, and every forecast assumption. |

Signing: an enveloped `ds:Signature` (exclusive C14N, SHA-256 digest, Ed25519 per RFC 9231) is
appended as the last child of `alert`, which the vendored CAP 1.2 XSD admits through its
`xmldsig` wildcard. A signed message still validates against the XSD — asserted in
`validate-e2e` and in the unit tests. An `Update` or `Cancel` is built only from one of serac's
own alerts, checked against the sender and the configured key (ADR-0020). Key handling is documented in `docs/CREDENTIALS.md`.

Sinks: `AlertSink` (`src/serac/ports/alert_sink.py`) with a file/log adapter and an HTTP POST
adapter. **Nothing is sent anywhere by default.** The HTTP sink cannot be constructed without
an absolute endpoint, is disabled unless explicitly enabled, and imports `requests` inside
`deliver` so the offline suite fails mechanically if a test ever enables it.

## Failure modes

1. **Silent substitution.** The failure this component is designed against. If someone later
   gives the loss engine a default depth, a class-average value or a nominal footprint when the
   real one is absent, the response becomes a forecast-shaped object with no forecast behind
   it. The guard is that a missing input produces `undetermined` with `blocked_by`, and the
   test `test_an_asset_with_no_usable_input_is_never_zero` asserts it.
2. **Undetermined read as safe.** A reader who skims the table and sees no number at
   `betrawati` may conclude there is no exposure there. Every rendering therefore lists every
   asset with the reason, and the reason for `no_arrival` says in words that it is a model
   output and not a statement that the asset is safe.
3. **A green gate read as a working system.** `validate-e2e` passes while the chain produces
   nothing, because an early stop is the outcome to record rather than a harness failure. The
   suite's own `how_to_read_this_suite` check and its `chain_produced_a_forecast` warnings say
   so; the module docstring says so; this card says so.
4. **A total is a sum of ends.** Totals add the assets' low ends and their high ends. That holds
   the total of the costed assets only if each range holds its asset's loss. It is not a range with a
   known chance, and no bound on a distribution (`serac.cascade.compute`, gap 54).
5. **The assumption set drifting into being treated as calibrated.** The parameters are
   round numbers with reasoning, not estimates. `damage.py` marks each with
   `ASSUMPTION`, and the marker is asserted per function in the unit tests.
6. **Signature theatre.** The signature proves that the holder of one key produced these bytes.
   With no certificate chain, no revocation and no trust store, it does not prove who that
   holder is. A recipient who treats a valid signature as authorisation is mistaken.
7. **The prior mistaken for a forecast.** `serac-swe-voellmy-ensemble-prior` is a sampling
   design. Its arrival distribution says what the solver does over the design, not what
   happened. Every `Range` it produces carries `best: null` for exactly this reason, and the
   printed header names it as a design prior on the line above the first number.

## Limitations inherited from upstream

The loss layer is only as good as its hazard input, and its hazard input currently does not
exist. In descending order of how much they matter:

* **No mass.** M2 refuses Langtang, Chamoli and Blatten on station geometry, SNR and variance
  reduction. Without a mass there is no release volume, so the surrogate cannot be run for a
  real event at all.
* **No reach.** M4's ensemble reaches one of four Lhende transects. The causes are the sampled
  friction range, the 3600 s limit and a solver error in narrow channels, together
  (`reports/runout_range/REPORT.md`).
* **No stage.** The committed M4 artifacts record arrival times, not stages at transects, so
  even the reached transect has no depth.
* **No exposure values.** The AOI layer has none, and its populations are resident ranges with
  no `best`.
* **No detection.** M1 classifies Langtang as `tectonic`: 0.464 vs 0.447 on the two receivers used
  in September, 0.846 vs 0.125 on the six that had data on 2026-12-24
  (`reports/m1/streaming_review_2026-12-24.json`). It fired in neither streaming mode on Langtang, and on
  continuous data its alarms cannot be told apart from background.

## Reproducing

```
serac cascade e2e --event chamoli-2021
serac cascade e2e --event langtang-lhende-2026
serac validate e2e            # writes reports/validation/e2e.json and reports/e2e/latency.json
serac underwriting-check      # computes and prints the Lhende table
serac alerting keygen --out secrets/cap-signing.pem
serac alerting cap --sign --signing-key secrets/cap-signing.pem
```

All of these run offline against committed fixtures and artifacts. Nothing is transmitted.
