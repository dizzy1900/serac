# ADR-0020: What a cascade alert says, and when it stops saying it

Date: 2026-12-24

## Status

Accepted. Numbers 0018 and 0019 were already used on branches not yet merged when this was
written.

## Context

`build_alert` turns a `CascadeForecast` into CAP 1.2. An adversarial review of it on 2026-12-24
found that valid messages could tell a reader the wrong thing. A place left the alert, marked
"already passed", one minute after the 95th percentile of the flow **front's** arrival. A
dam-breach surge that might never happen kept `Evacuate` in force for the length of its window,
and nothing could withdraw it. A dam with a probability near one was not mentioned at all when the
forecast listed no surge transect, which is what the committed surrogate does. A flow 31 minutes
away was `Expected`, which CAP defines as action "within next hour".

No serac alert has ever been sent anywhere and no model behind one is validated against events.
This decision is about messages that say what the forecast says. It does not make a forecast right.

## Decision

- **Two hazards, two `info` blocks.** The primary flow may say `Evacuate` (only in an `Actual`
  message, which no serac model can reach). The dam-breach surge is conditional, so it says
  `Prepare` and has its own certainty, urgency, onset and expiry. Any dam probability above zero
  gives a block; zero gives none. The first block repeats that a surge is possible, for readers
  whose software shows one block.
- **An arrival window is when the front arrives, not when the flow is over.** A transect stays in
  force for 1 h after its window closes (`PASSAGE_MARGIN`), as `Immediate`. serac never emits
  `Past` or `AllClear`. **The hour is an assumption.** No forecast field says how long a flow
  lasts.
- **Urgency.** `Immediate` when the earliest arrival in force is 90 min away or less, `Expected`
  beyond that. The 90 is the hour that `Expected` lets a reader wait plus 30 min to get clear
  (`EVACUATION_ALLOWANCE_MIN`), and **the 30 is an assumption**: no evacuation study was fetched.
  `Future` is not used for the primary flow, because serac does not send again as it gets closer.
- **Out of date.** A forecast with nothing left in force is refused as `Actual`. As `Exercise` or
  `Test` it is marked in the headline, the description and `serac:stale_forecast`, and the HTTP
  sink will not send it. A surge the forecast cannot date is retired 6 h after the forecast was
  issued.
- **Missing is not low.** A transect with no modelled stage makes severity `Unknown` unless
  another already gives `Extreme`. An `Actual` alert needs a footprint polygon.
- **No breach time is claimed.** The runout forecast used the breach hydrograph's duration as the
  time from dam formation to breach. It now leaves `breach_time_after_formation_min` null.
- **Replace and withdraw.** `build_alert(..., supersedes=...)` makes an `Update` and `build_cancel`
  a `Cancel`; the CLI has `cap --supersedes` and `cancel`. A Cancel says it is not an all-clear.
  An operator has to do either: **no lane does it automatically.**
- **One identifier, one content.** The identifier holds the forecast id, its issue time and `sent`.
  See ADR-0007 for redelivery.
- **`verify` reports currency.** It exits 3 when the signature is genuine and nothing in the
  message is still in force, because an old alert sent again verifies as well as a new one.

## Consequences

- Software that reads only the first `info` block loses the surge when that block expires.
- Text is in English and in UTC, and names transects by serac's own ids. No AOI record holds a
  time zone or names in local languages, and none was invented.
- The surrogate forecast carries no footprint, so an `Actual` alert could not be built from it even
  if its tier allowed one.
