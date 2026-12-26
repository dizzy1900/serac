# End-to-end replay: Chamoli / Rishiganga, 7 February 2021

`serac cascade e2e --event chamoli-2021` on serac 0.1.0, run 2026-12-26T18:45:30.346771+00:00.

## Verdict

**The chain stops at the `detection` stage.** no candidate in either mode: the committed fixture carries 2 receiver(s) against the detector's minimum of 3 contributing stations, and no window was ever scored

No stage downstream of that point ran, and nothing was substituted for the missing input. serac produced **no cascade forecast and no CAP alert** for this event.

## Chain

| # | Stage | Component | Source | Outcome |
|---|---|---|---|---|
| 1 | `waveform` | committed seismic fixture | executed | **produced** |
| 2 | `detection` | M1 discriminator (executed here) | executed | **did_not_fire** |
| 3 | `lfh` | M2 single-force inversion | artifact | **refused** |
| 4 | `runout` | M4 runout surrogate | unavailable | **not_reached** |
| 5 | `cap` | M5 CAP 1.2 generator | unavailable | **not_reached** |
| 6 | `avoided_loss` | M5 avoided-loss computation | unavailable | **not_reached** |

## Stage detail

### `waveform` — committed seismic fixture

- outcome: **produced** (executed)
- artifact: `data/fixtures/seismic/chamoli-2021/manifest.json` (sha256 `9ed1ab9a6bf61b99…`, generated unknown)
- summary: 2 receiver(s) over 2021-02-07T04:49:00+00:00 to 2021-02-07T04:57:00+00:00

```json
{
  "stations": [
    "NK.KKN..BHZ",
    "IC.LSA.00.BHZ"
  ],
  "window_end_utc": "2021-02-07T04:57:00+00:00",
  "window_seconds": 480.0,
  "window_start_utc": "2021-02-07T04:49:00+00:00"
}
```
> Waveforms are the committed fixture chamoli-2021 (status fetched); licence None, see https://www.earthscope.org/terms-of-service/.

### `detection` — M1 discriminator (executed here)

- outcome: **did_not_fire** (executed)
- summary: no candidate in either mode: the committed fixture carries 2 receiver(s) against the detector's minimum of 3 contributing stations, and no window was ever scored

```json
{
  "modes": {
    "batch_600s": {
      "chunks_ingested": 193,
      "class_label": null,
      "compute_seconds_total": 0.0533,
      "fired": false,
      "min_contributing_stations": 3,
      "probability": null,
      "windows_scored": 0
    },
    "sliding_180s": {
      "chunks_ingested": 193,
      "class_label": null,
      "compute_seconds_total": 0.0466,
      "fired": false,
      "min_contributing_stations": 3,
      "probability": null,
      "windows_scored": 0
    }
  },
  "receivers_in_fixture": [
    "IC.LSA",
    "NK.KKN"
  ],
  "response": "StationXML loaded from stations.xml; the detector removes the response only when it scores a window, and none was scored here"
}
```
> The committed replay fixtures are two vertical-component receivers each -- they were assembled in Prompt 1 to exercise the streaming plumbing, not to feed a multi-station discriminator. The M1 build's own waveform set lives under data/raw/ (DVC-tracked, gitignored) and is not present in a fresh clone.

### `lfh` — M2 single-force inversion

- outcome: **refused** (artifact)
- artifact: `reports/m2/chamoli-2021.json` (sha256 `5087b8efedb56ef8…`, generated 2026-12-24T19:37:58.257605+00:00)
- summary: REFUSED: the best-fitting trial location explains only 0.057 of the data variance, below the floor of 0.20; 10 stations / 35 channels, azimuthal gap 175 deg, distance 5.44-11.43 deg, median pre-event SNR 0.72. A least-squares inversion of records that do not contain the signal still returns a smooth force history with a clean envelope, and an amplitude set by noise rather than by the event, so serac reports nothing. serac does not publish a source location it cannot support. No location, no mass and no force history are reported for this event. XR.BA19..LHZ: peak amplitude 1.977e-07 m is 0.0220 of the median; dropped as near-dead XR.BA20..LH1: peak amplitude 2.062e-04 m is 23x the median; dropped as a glitch XR.BA20..LH2: peak amplitude 4.838e-04 m is 54x the median; dropped as a glitch

```json
{
  "azimuthal_gap_deg": 174.59256544710024,
  "config_hash": "ae7fffbba166f01f2a925184a607b35108a428ff0c4699169a1821e3b1043258",
  "mass": null,
  "median_pre_event_snr": 0.718,
  "n_channels": 35,
  "n_stations": 10,
  "stations": [
    "G.WUS",
    "IC.LSA",
    "II.NIL",
    "IU.KBL",
    "KC.ASAI",
    "KR.SFK",
    "NK.KKN",
    "XR.BA19",
    "XR.BA20",
    "XR.BN08"
  ],
  "status": "failed",
  "variance_reduction": null,
  "wall_clock_s": 16.858
}
```
> M2 produces no mass, so the runout surrogate has no release volume to be given: the cascade forecast for this event cannot be built from serac's own chain.

### `runout` — M4 runout surrogate

- outcome: **not_reached** (unavailable)
- summary: not reached: the lfh stage (M2 single-force inversion) refused. Measured reason: REFUSED: the best-fitting trial location explains only 0.057 of the data variance, below the floor of 0.20; 10 stations / 35 channels, azimuthal gap 175 deg, distance 5.44-11.43 deg, median pre-event SNR 0.72. A least-squares inversion of records that do not contain the signal still returns a smooth force history with a clean envelope, and an amplitude set by noise rather than by the event, so serac reports nothing. serac does not publish a source location it cannot support. No location, no mass and no force history are reported for this event. XR.BA19..LHZ: peak amplitude 1.977e-07 m is 0.0220 of the median; dropped as near-dead XR.BA20..LH1: peak amplitude 2.062e-04 m is 23x the median; dropped as a glitch XR.BA20..LH2: peak amplitude 4.838e-04 m is 54x the median; dropped as a glitch
> No substitute input was used. A default mass, location or footprint here would turn an upstream refusal into a forecast.

### `cap` — M5 CAP 1.2 generator

- outcome: **not_reached** (unavailable)
- summary: not reached: the detection stage (M1 discriminator (executed here)) did_not_fire. Measured reason: no candidate in either mode: the committed fixture carries 2 receiver(s) against the detector's minimum of 3 contributing stations, and no window was ever scored
> No substitute input was used. A default mass, location or footprint here would turn an upstream refusal into a forecast.

### `avoided_loss` — M5 avoided-loss computation

- outcome: **not_reached** (unavailable)
- summary: not reached: the detection stage (M1 discriminator (executed here)) did_not_fire. Measured reason: no candidate in either mode: the committed fixture carries 2 receiver(s) against the detector's minimum of 3 contributing stations, and no window was ever scored
> No substitute input was used. A default mass, location or footprint here would turn an upstream refusal into a forecast.

## Context (not part of the chain)

### `detection` — M1 discriminator

- outcome: **alarmed_before_origin** (artifact)
- artifact: `reports/m1/latency_chamoli-2021.json`
- summary: not a detection: 4 alarm(s) before the origin, at -3360 s, -2550 s, -1920 s, -570 s

```json
{
  "budget_met": false,
  "modes": {
    "batch_600s": {
      "alarms_seconds_after_origin": [
        539.99
      ],
      "class_label": null,
      "clean_detection": false,
      "compute_seconds_per_scored_window": null,
      "fired": true,
      "probability": null,
      "stream_latency_s": null,
      "stream_start_s": -60.0,
      "theoretical_floor_s": 573.3333333333334
    },
    "sliding_180s": {
      "alarms_seconds_after_origin": [
        -3360.0,
        -2550.0,
        -1920.0,
        -570.0,
        30.0,
        630.0
      ],
      "class_label": null,
      "clean_detection": false,
      "compute_seconds_per_scored_window": null,
      "fired": true,
      "probability": null,
      "stream_latency_s": null,
      "stream_start_s": -3600.0,
      "theoretical_floor_s": 153.33333333333334
    }
  },
  "n_receivers": 7,
  "n_receivers_selected": 12,
  "origin_utc": "2021-02-07T04:51:18Z"
}
```
> Not a detection. The detector raised 4 alarm(s) before the origin, at -3360 s, -2550 s, -1920 s, -570 s. An alarm after the origin cannot be told apart from that background rate, so no latency is reported.
> derived by scripts/m1_apply_streaming_review.py from reports/m1/streaming_review_2026-12-24.json and reports/m1/superseded/latency_chamoli-2021_from_origin_minus_60s.json; no model was run to write this file, so it has no measurement time of its own

## Caveats

- No frozen runout ensemble exists for the chamoli-rishiganga corridor: M4's ensemble was built for the Lhende Khola / Trishuli corridor only. There is therefore no best-available hazard input for this event at all, and the avoided-loss stage has nothing to run on.
- M4's measured surrogate inference latency is 1.72 ms (p95, CPU, batch 1), from reports/runout/surrogate_metrics.json. It is quoted for the latency budget only; the surrogate was never invoked in this run.

## What would have to change

The reason this chain stops is not a defect in the integration. Each stage refused, or failed to fire, for a measured physical reason that its own report states. Fixing the integration cannot move any of them. In the order the chain meets them:

1. **Detection here needs more than two receivers.** The committed replay fixtures carry two vertical-component stations each; they were assembled in Prompt 1 to exercise the streaming plumbing. The discriminator needs three contributing stations before it scores a window at all. Its own multi-station waveform set lives under `data/raw/` (DVC-tracked, absent from a fresh clone), and `reports/m1/latency_*.json` records what it did there.
2. **The inversion needs station geometry it does not have.** M2's refusals are about how many broadband receivers recorded the event, how they are distributed in azimuth, and whether the long-period signal is above the noise. More compute does not help; more instruments, closer, would.
3. **The runout model needs a mass.** Without one there is nothing to run the surrogate on, so no footprint, no arrival and no stage exist to alert on or to cost.
4. **The loss layer needs values and populations.** Even given a forecast, the committed exposure layer carries no replacement value for any asset and no population for any settlement. That gap is independent of the three above and is the cheapest to close.

