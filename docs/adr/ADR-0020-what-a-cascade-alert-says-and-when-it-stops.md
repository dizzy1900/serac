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
  `Prepare` and has its own certainty, urgency, onset and expiry. The first block repeats that a
  surge is possible, for readers whose software shows one block.
- **A floor for announcing a surge.** A dam whose upper probability is 0.01 or more gives a block
  (`SURGE_PROBABILITY_FLOOR`). Below that the text still gives the probability and the floor, and
  no block is made: 1e-12 used to keep a public message alive for the whole breach window. **The
  0.01 is an assumption**, a round number rather than a risk criterion, and the damming figure it
  is compared with is not a calibrated probability (`RELEASE_STATUS.md`, gap 47).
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
- **An evacuation cannot be filtered out by severity.** A block that says `Evacuate` is at least
  `Severe` (`EVACUATION_SEVERITY`), and `serac:severity_rule` says when it was raised and from what.
  A shallow or unmodelled stage used to give `Evacuate` with `Minor` or `Unknown`, which a relay
  passing on only `Extreme` and `Severe` drops. The alternative was to stop saying `Evacuate` below
  some stage. That hides the warning as well, and no study fetched says which stage is safe to
  stand in. The cost is that a shallow flow is called `Severe`. **The floor is an assumption.**
- **No breach time is claimed.** The runout forecast used the breach hydrograph's duration as the
  time from dam formation to breach. It no longer does: it now gives no
  dam estimate at all, and says that damming was not assessed. A forecast that does carry one may
  leave `breach_time_after_formation_min` null.
- **Replace and withdraw.** `build_alert(..., supersedes=...)` makes an `Update` and `build_cancel`
  a `Cancel`; the CLI has `cap --supersedes` and `cancel`. A Cancel says it is not an all-clear.
  An operator has to do either: **no lane does it automatically.**
- **serac withdraws only its own alerts.** Both take the earlier document, not a description of it,
  and check it (`read_own_alert`): valid CAP 1.2, from serac's fixed sender name (the constant
  `DEFAULT_SENDER`), an `Alert` or `Update`, and carrying a signature that verifies against the
  configured public key. An altered message that still carries its signature is refused, and so is an
  unsigned one that says `Actual`. An unsigned `Test` or `Exercise` is accepted on its sender alone,
  because the lane may run without a key. So a real `Actual` whose signature was removed and whose
  status was changed to `Test` is accepted; the Cancel is then `Test` and `Private` too. What
  withdraws a signed alert is signed too, unless the operator passes `--no-sign`, because a
  recipient that checks signatures would discard it.
- **One identifier, one content.** The identifier holds the forecast id, its issue time, `sent` and
  a digest of the content, so an alert, its update and two cancels in one second all differ. A
  detection's identifier names the detection. See ADR-0007 for redelivery. No
  lane carries a forecast yet, so its 30 s rule for one is not in use.
- **`verify` and the HTTP sink use one rule for currency** (`serac.alerting.currency`). A message is
  not in force when it has expired, was built from an out-of-date forecast or is dated more than
  2 min in the future; `verify` then exits 3 and the sink does not send. **The 2 min, for clocks
  that disagree, is an assumption.**
- **A message that did not arrive is never reported as delivered** (added after the code review of
  2026-12-24). The HTTP sink does not follow redirects: a 301, 302 or 303 turns the POST into a GET
  without the alert, and a 307 or 308 hands it to a host the operator did not name. Any answer
  outside 2xx is `delivered=False`. `cap` and `cancel` exit 1 when the message was not written or
  not accepted, and 0 without a delivery only when `--sink http` was used without `--send`. All
  `serac alerting` commands exit 2 when an input cannot be used, so that `verify` exits 1 only for
  an alert that is unsigned or invalid.
- **Asking to send without the HTTP sink is an error** (added 2026-12-24 after an independent review).
  The default sink writes a file. `--send` or `--endpoint` given with it used to be ignored: nothing
  went out, and the command printed `delivered=True` and exited 0. It now exits 2 before anything is
  built or written.
- **What is transmitted is stored first** (same review). Withdrawing takes the exact signed document,
  and `--sink http --send` used to leave none. `cap` and `cancel` now write it to `--out-dir` before
  posting and print the path. If the copy cannot be stored, `cap` sends nothing and exits 1: an alert
  that cannot be taken back is worse than one that waits until the operator names another folder. A
  `Cancel` is sent all the same, with an error printed, because the alert it withdraws still stands.
  A stored copy shows what serac tried to send, not that it arrived.
- **A key change keeps the old public key** (same review). `keygen` writes the public half of the
  key it replaces beside the new one, named after its fingerprint. Withdrawing an alert signed before
  the change needs it as `--public-key`, and the refusal without it names both keys.

## Consequences

- A surge block has severity `Unknown`, because no surge stage is modelled, so a filter on severity
  drops it. The first block mentions the surge only while that block is itself in force.
- Nothing checks that an `Update` concerns the same valley as the alert it replaces. The operator
  chooses the file.
- Software that reads only the first `info` block loses the surge when that block expires.
- Text is in English and in UTC, and names transects by serac's own ids. No AOI record holds a
  time zone or names in local languages, and none was invented.
- The surrogate forecast carries no footprint, so an `Actual` alert could not be built from it even
  if its tier allowed one.
