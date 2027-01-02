# Release status

Honest maturity ledger. Updated: 2026-12-31, when pull requests 48 (the status pages), 46 (whether a detector can work within 180 s) and 47 (a study of M2's mass) were merged. On 2026-12-30 it was 38 (timing scripts for the ensemble), 39 (Langtang's benchmark pack), 41 (published asset costs), 45 (brief for a specialist), 44 (the owner's decisions) and 42 (plan of force inversion 0.6.0). None of them makes a model better or meets another criterion. On 2026-12-27 it was 33 (side outflow counted apart), 34 (what the solver's misses do to arrivals), 35 (the benchmark's missing analyses and cost), 14 (conditioned river beds) and 15 (the v2 forecast). On 2026-12-26 it was 18 (the detector work), 29 (logging of failures), 19 (force inversion, opt-in versions), 13 (runout solver v0.6.0), 28 (its compiled step), 20 (a study of the wave paths) and 27 (force inversion 0.4.0, opt-in, not accepted). A cell is `yes` only when the corresponding command has
actually been run and passed on `main`. New readers should start with `docs/HANDOVER.md`.

**Runout solver v0.7.0 (ADR-0030, pull request 40) was accepted on 31 December 2026, with its known losses.** An AI agent judged it, because the owner had told it to accept a solver of high quality; no person has reviewed it. No stored run is from it yet.

**In one paragraph.** No model here works well enough to use. M1 raises false alarms all the time, and
the detector meant to replace it stopped in development. M2's
forces, masses and bearings are unreliable because of a filter fault. M3 has no current result. M4's
frozen runs stop short of the motivating event, and the forecast that replaces its surrogate has no
ensemble yet. M5 has never costed an asset. L0 is a design. What does work is the machinery around them: sourced event records, a provenance ledger, refusals, sealed
configurations and gates that go red.

## Gate status — read this first

**`make validate-serac` is RED.** All eleven suites run — the aggregate no longer stops at the
first failure — and eight pass. Three fail, on sixteen unmet criteria. The five of `validate-runout` are
described under the table below. Four are of the brief:

> the brief requires Langtang and Chamoli both detected. Detected: `['chamoli-2021']`.
> — `reports/validation/discriminator.json`, `forced_groups_detected[loro_hma]` and
> `forced_groups_detected[time_forward]`, severity `criterion_unmet`

> the brief requires at least 3 published reproductions within stated uncertainty; 1 of 4 meets it. The
> one published duration is not reproduced. — `reports/validation/lfh.json`,
> `lfh.reproductions_within_stated_uncertainty` and `lfh.duration_within_stated_uncertainty`

The other seven were added to `validate-discriminator` on 2026-12-24, and v0 or v2 fails each:

- `no_alarm_before_origin[chamoli-2021]`: the detector alarms four times in the hour before the failure.
- `no_alarm_before_origin[langtang-lhende-2026]`: no stream was started an hour before the origin.
- `false_alarm_rate_acceptable`: v0's rate is about a thousand times the limit of 0.10 per day.
- `class_stable_under_window_shift`: the predicted class depends on where the event sits in the window.
- `no_source_shared_across_folds[loro_hma]` and `no_source_shared_across_folds[time_forward]`: the same
  earthquake has windows in two folds.
- `v2_met_its_registered_targets`: v2 stopped in development.

The project's owner accepted these seven by name on 2026-12-26, so CI allows them. They are still
unmet, `promote` is still blocked, and M1 is still not usable.

"Detected" for Chamoli means that one window, cut around the known origin, was classified correctly. It
is not a detection on a live stream (gaps 20, 86). No suite is broken: the criteria are not met, and the suites
say so rather than reporting green. **M1 therefore stays at `validated-against-events: no`** as the brief requires ("if a gate
fails, the component stays at its previous maturity level and the failure is described").

Consequences, all intended:

- **`make promote` is blocked.** `validate-serac` never reaches `serac validate stamp`, so
  `reports/validation/latest.json` is stale — it is stamped at `0b70091` and lists only seven
  suites. The most recent promotion record, `reports/promotion/71f3426c….json`, is from before
  any Prompt 2 component existed. **Nothing has been promoted since.** `discriminator` is one of
  the suites the stamp requires, and so is `lfh`, so no fix to the harness can make `promote` reachable while
  these criteria are unmet. **`promote` now also refuses without a named human**: it takes an
  approver from `PROMOTE_APPROVED_BY` (or `--approved-by`), writes that name into the promotion
  record, and rejects placeholders such as `1`, `yes`, `ci` or `bot`. Nothing defaults it — not
  the Makefile, not `.env.example`, not CI — so no automated path can promote anything. The
  gates say a tree *may* be promoted; only a person says it *is*.
- **CI now runs the gates, and a green tick still means less than it looks.**
  `.github/workflows/ci.yml` runs `ruff`, `mypy --strict`, the offline test suite, every
  validation suite and `underwriting-check`. The gate step passes `--allow-unmet` naming sixteen
  criteria, the nine of `validate-discriminator` and the two of `validate-lfh` quoted above and the five of `validate-runout`, and **fails on
  any other unmet criterion or any broken suite**. Seven of the nine are the streaming, leakage and v2
  criteria (gaps 86 to 88), which the owner accepted by name on 2026-12-26. The owner accepted three of `validate-runout`
  (gap 74) the same day: the stored runs are from solver v0.2.0. They come off the list when a new ensemble exists.
  The other two, `arrival_interval_coverage` and `each_side_of_the_intervals_is_missed_as_stated`, describe the retired surrogate (gap 85). The owner accepted
  them by name on 2026-12-27. They come off when that surrogate is taken out. None of the gates of the v2 forecast may be put on this list: its plan forbids it. What CI proves is that the harness runs and its results have not moved;
  it is not evidence that any model works. Until the Prompt 2 components merged, CI ran no
  validation suite at all, so every "CI green" recorded before 2026-09-04 means lint, types and
  tests only.

| Suite | Checks | Result |
|---|---|---|
| `validate-events` | 81 | pass |
| `validate-aoi` | 107 | pass (3 warnings: hand-digitised geometry) |
| `validate-ingest` | 16 | pass (2 warnings: 599 transient rows; two requests share one DEM path, gap 75). Since 31 December 2026 a third: ledgered files that are not on disk (gap 10) |
| `validate-cube` | 24 | pass |
| `validate-stream` | 33 | pass |
| `validate-contracts` | 27 | pass (25 contracts) |
| **`validate-lfh`** | **26** | **FAIL — 2 unmet criteria** (within stated uncertainty: 1 of 4 reproductions; Taan Fiord duration). **The checks that pass do not make M2's forces, masses or bearings usable** (gap 82) |
| **`validate-discriminator`** | **35** | **FAIL — 9 unmet criteria, 5 warnings** (gaps 14, 86 to 88) |
| **`validate-runout`** | **41** | **FAIL — 5 unmet criteria** (three because the solver is v0.7.0 and the only ensemble and the surrogate are v0.2.0's; arrival coverage 0.794; how often each side of an interval is missed was never recorded), 2 warnings: no v2 ensemble, so its statistical gates are unscored; and no corridor elevation model at its ledgered path, so the bed was not rebuilt. Since 31 December a 42nd check, a third warning: no v2 forecast is stored, so its chances and classes were not worked out again (gap 235) |
| `validate-watch` | 44 | pass (1 warning: transient rows). **A pass verifies the superseded v1 backtests as evidence; there is no current M3 result** (gap 31) |
| `validate-e2e` | 23 | pass (3 warnings: no forecast on either replay, 0 of 14 assets costed) |
| **total** | **457** | |

The counts and results in this table were read from one GitHub run,
[52902285581](https://github.com/dizzy1900/serac/actions/runs/52902285581) on `main` at `71dce72`, 30 December 2026,
except that `validate-events` gained a check on 31 December (80 before, 456 in all). The 42nd check of `validate-runout` is not in the counts.
One check of `validate-lfh`, added by pull request 19, stops the rejected config 0.3.0
from being sealed. The suite judges M2's default config 0.1.0 only. That run had solver v0.6.0. With v0.7.0 every suite has the same counts and the same unmet criteria, as run
[52869062033](https://github.com/dizzy1900/serac/actions/runs/52869062033) on `1cf9e3c`, the branch of pull request 40, shows. `validate-runout`
passed until solver v0.6.0 came into the tree on 2026-12-26 (gap 74). The project's owner accepted
the three unmet criteria this left by name on 2026-12-26, so CI allows them until a new ensemble exists.
The other two are the retired surrogate's: its arrival
coverage was only a warning, and the missing record of each side's misses was not reported at all. The
owner accepted both by name on 2026-12-27, so CI allows them too. They are still not met. The v2
forecast also brings checks of its pre-registration, its design and the bed.

Whole-suite test counts from before solver v0.4.0 was merged, each read from a GitHub run, network blocked:

| Commit | What it is | Passed | Skipped | Expected failures |
|---|---|---|---|---|
| `5ae7bb1` | `main` after pull request 9 | 1,588 | 2 | 1 |
| `d58db8b` | `main` after 10 | 1,651 | 2 | 1 |
| `a6d91cb` | `main` after 11 | 2,098 | 2 | 1 |
| `fe5c47c` | `main` after 16 | 2,227 | 2 | 1 |
| `2279658` | `main` after 17 | 2,274 | 2 | 1 |
| `ba2135e` | `main` after 12 | 2,396 | 2 | 1 |
| `508b667` | the L0 design branch (21), with that `main` merged in | 2,396 | 2 | 1 |

The expected failure is gap 74. The documentation branch that wrote this table adds a few tests, one of
them a second expected failure (gap 82). The whole suite was not run on it locally; it is left to CI.
Solver v0.5.0 closed the first of the two. v0.6.0 had 41 of its own and v0.7.0 has 38 (gap 84), and the river beds bring seven more.

**Correction, 2026-09-10: `make test` did not pass, and had not for some time.** Two tests were
red on `main` — `test_every_repository_path_named_in_infra_exists[infra/jobs/cube-build.yaml]`
and `test_cited_repository_paths_exist[RELEASE_STATUS.md]` — and both were red for the same
reason, which is worth more than the fix. They are the checks that stop a document pointing at a
file that is not there, and they were failing on **this ledger**, because the evidence it quotes
for its own headline claim (`reports/validation/discriminator.json`, the promotion record) is
produced by a run and excluded by `.gitignore`. A reader on a fresh clone who followed those
citations found nothing.

Both are fixed, and the checks came out stronger rather than looser:

- A path a job's own manifest declares under `outputs:` is no longer required to exist before the
  job has run. The exemption follows the declaration instead of the `data/` prefix, so it covers
  exactly the paths a run creates. A genuinely dangling `src/` path still fails.
- A path git does not carry is no longer counted as a typo — but a document that cites one must
  now name the command that produces it — the `GENERATED_ROOTS` map in
  `tests/unit/doc_claims.py`, checked by `test_a_cited_run_output_says_how_it_is_produced` in
  `tests/unit/test_docs_consistency.py`. That keeps the protection the old check was giving the
  reader without asserting that generated output is committed. (This sentence originally cited
  the check in pytest node-id form, `path.py::NAME`, and the path checker rejected it — which is
  the check doing its job on the first document it was asked about.)

The alternative — commit `reports/validation/` so the ledger's evidence survives a clone — was
considered and not taken. It would put the churn of Gap 66 back into the tree for files whose
timestamps are part of their meaning, and `.gitignore`'s own comment ("validation stamps are
regenerated") records the opposite intent. If that intent changes, `serac.validation.drift` is
the machinery that would make it safe.

**No serac model is validated against events, and none has been promoted.** No component produced a
usable result for the motivating event (Langtang Lirung / Lhende Khola, 26 August 2026).
`reports/PROMPT2_SUMMARY.md` is the write-up of September 2026. It blamed the data in three cases of
four. Since then faults of serac's own were found in M1, M2, M3 and M4, and the corrections are marked
there.

## Open pull requests

On 31 December 2026: two drafts, 40 (runout solver v0.7.0) and 43 (why flow is late in V-shaped valleys). Nothing in this file rests on them. `docs/HANDOVER.md`
says what each waits for, what was merged since 24 December, and what comes next.

## Deferred — read this before starting new work

**A coverage audit on 2026-09-04 left 36 findings open — see `reports/AUDIT_2026-09-04.md`.**
Both briefs were audited area by area and every finding independently re-verified; six were
closed in `f592b28`. Ten of the remainder were major, of which only number 8 is still open. The 26 minor ones were gone
through on 2026-12-31: 7 had been closed, 13 are mended, 3 are parts that were never built (gap 144), and
3 are still open (gaps 145, 146 and 148). Each has its verdict at the end of the audit file. An AI agent did this, and no
person has reviewed it. Most of the ten majors were the same shape: a
document, model card or ledger entry claiming something the tree does not support. In a project
whose premise is that its reports can be trusted, that is the more serious half of the list.

The ten majors, in the order I would take them:

1. ~~**The ledger misdescribes what the detector stub does on Langtang.** It says pre-event
   background noise; the stub actually fires 45 s after origin.~~ **Closed 2026-12-24.** The stub was
   run again on both fixtures and gap 57 now states the two results separately. Item 2 of the "never
   claim" list in `CLAUDE.md` still says "both real fixtures"; changing that list is left to the owner.
2. ~~**`serac watch` is not a registered CLI command**, so M3's documented reproduction sequence
   cannot be run as written.~~ **Closed 2026-09-10.** `cli_watch.app` is mounted, all ten
   commands are reachable, and `tests/unit/test_cli_mounting.py` now fails if any `cli_*` module
   defines a Typer app that `serac` never mounts — which is how 460 lines went unreachable
   without anything noticing.
3. ~~**The M3 measurability-threshold sensitivity sweep** that the model card and ledger say is
   committed is not in the tree.~~ **Closed 2026-12-24 by withdrawing the claim.** No artefact
   holds the figures, so the table was removed from the card and the v1 threshold it described is
   no longer used (gap 31).
4. ~~**`cap_stub` is still wired into the replay and stream lanes** — the real CAP v1.2 generator
   reaches only `serac cascade e2e`.~~ **Closed 2026-09-27** (ADR-0017). `serac replay` and
   `serac stream run cap` default to `serac.streaming.cap_stage`, which renders through
   `serac.adapters.cap.cap12.render` — the XSD path the forecast generator uses — so
   `validate-stream` now XSD-checks the real renderer's output. What did **not** change:
   detection-path messages are still `status=Test`, `scope=Private`, Unknown
   urgency/severity/certainty and carry **no `area`**; `STATUS_BY_TIER` is untouched; the lane is
   still not an alert system. `--cap stub` keeps `CapStub` selectable, and the committed
   `reports/replay/` artefacts were not re-recorded, so they still describe stub runs. Signing
   is opportunistic: the lane signs only when `SERAC_CAP_SIGNING_KEY` names a key that loads, and
   since 2026-12-24 a key that is configured but unusable logs an error and the lane's banner says
   `UNSIGNED`. The messages still go to the bus unsigned.
5. ~~**The avoided-loss engine does not honour its own `0.1.0` contract**, including the per-asset
   losses the response type declares.~~ **Closed 2026-09-10.** Three things were wrong and they
   compounded. A computation that *ran* reported `status=not_implemented`, so a working engine
   published itself as unbuilt. It explained that with a note reading "Contract 0.0.0 has no
   'insufficient_input' status" — untrue of the contract it was emitting under, which has carried
   that status since 0.1.0. And `by_asset` was declared on the response, computed in full, and
   never passed in, so every published response said `by_asset: []` while the sidecar held 28
   rows — and an empty list there does not read as "not reported", it reads as "no assets
   exposed", which is the difference between an exposure nobody could cost and one that is safe.
   The Langtang response now says `insufficient_input` and carries all 28 rows, each with the
   input that stopped it (`no_transect`, `no_arrival`, `no_flow_depth`). The two module
   docstrings that described contract 0.0.0 are corrected, and the unit test named
   `test_a_forecast_with_no_depths_produces_an_insufficient_input_response` — which asserted
   `not_implemented` — now asserts what its name always said.
6. ~~**M2's "≤120 s met warm (~75 s)" latency claim traces to no committed artefact**, and the
   timings that are committed contradict it.~~ **Closed 2026-12-24 by withdrawing the claim.** The
   three computed runs in `reports/m2` record 376 to 417 s of wall clock, 342 to 368 s of it the
   bootstrap. The target is not met on committed evidence.
7. ~~**`validate-lfh`'s pass criterion is weaker than the brief's** "within stated
   uncertainty".~~ **Closed 2026-09-10, and the gate went red as a result — which is the point.**
   The suite compared reproductions by interval *overlap*, and overlap is a weaker relation than
   the brief's: two intervals can overlap while each one's centre sits outside the other. The
   criterion is now mutual containment — serac's median inside the published interval **and** the
   published centre inside serac's 5–95 % — and the same rule is applied to published peak force
   and duration, which were previously judged by a factor-of-two band invented at the gate and by
   nothing at all.

   What that changes: `lfh.reproductions_within_stated_uncertainty` reports **1 of 4** where
   overlap reported 3 of 4, and `lfh.duration_within_stated_uncertainty` is unmet because serac's
   296 s disagrees with Higman's published 90 s — a disagreement `reports/MODEL_CARD_lfh.md`
   already described in prose and the gate could not see. `validate-lfh` now fails with **2 unmet
   criteria**, and unmet criteria are `criterion_unmet`, not `error`: the code worked and a
   criterion of the brief was not met.

   **A defect found in review, in the fix itself.** The new checks raised their criterion over a
   list built only from targets that had both a published value and a loadable run, so with zero
   comparisons the criterion passed — green precisely where it knew least, which is the disease
   this suite was audited for, reintroduced one level up. The checks now refuse on an empty
   comparison set, distinguish "no publication states this quantity" from "no computed run to
   compare against", and report their coverage (`1 of 1 published duration value(s) compared`).

   **Added 2026-12-24:** this comparison was made with damaged Green's functions (gap 82), so the 1 of
   4 is itself unreliable. The opt-in config 0.2.1 (ADR-0018) scores 0 of 4 and would leave four criteria
   unmet. The bearing check used to pass when no computed run held a bearing; it now warns.

   **Still open on this suite:** `_check_runout_bearing` retains an invented 45-degree band, and
   `reports/validation/lfh.json` was deliberately not rewritten, so the stale report still reads
   `passed` until the suite is re-run on a sealed tree.
8. **DVC tracking is nominal**: no `dvc.lock` is committed and no remote is configured. Of 7,858
   retained `fetched` ledger rows, 6,813 point under `data/raw`, `data/interim` or `data/features`, at 6,326
   files. Git carries two of them, so the others cannot be recovered from the repository (counted
   2026-12-31). Looked at again on 2026-12-31 and still open: gap 10 says what it needs.
9. ~~**The cube's `s1_coherence_t` / `s1_los_velocity_t` layers cannot consume the 517 real HyP3
   products**, and Known gap 11 misstates the reason.~~ **Addressed in code 2026-09-27, not yet
   exercised on the real crops** — see Known gap 11.
10. ~~**The v1 self-supervised autoencoder interface over the feature cube** was never designed;
    the brief asks for the interface, not the model.~~ **Closed 2026-09-27** (pull request 6). The
    interface is `CubeAutoencoderWatch`; no model has been trained.


Everything below was **found, understood and deliberately not fixed** in the time available. It
is recorded here rather than left in a conversation. Each entry points at its full Known-gaps
entry. Ordered by what blocks the most.

**Blocks the release mechanics**

- ~~**Gap 66 — the gates dirty the tree that `promote` requires clean.**~~ **Closed
  2026-09-10.** `validate-e2e` now replays into `reports/validation/e2e-runs/` (untracked) and
  *checks* the committed `reports/e2e/*` against what it just ran, rather than overwriting it.
  `make validate-e2e` leaves the tree clean. The second half of that change matters more than the
  first: a gate that rewrites its own evidence makes the committed report agree with the code by
  construction, however far apart they have drifted, so the old suite could not have detected a
  divergence it was nominally there to prevent. `serac.validation.drift` draws the line —
  timestamps and wall-clock durations are excluded from the comparison and reported separately as
  measurements, everything else is a finding — and a seeded change to `stopped_because` is
  correctly refused with the command that re-records the evidence. The suite went from 15 checks
  to 23. Re-recording is `serac cascade e2e --event <id>`, a deliberate act.
- **Gap 64 — `reports/validation/latest.json` is stale** (stamped at `0b70091`, seven suites).
  Do not read it as current; the per-suite reports are.

**Changes what a number means**

- **Gap 17 — a demonstrated leak vector survives all ten leakage assertions.** Positives realise
  ~1 more receiver than their matched negatives and `n_stations` alone scores ROC-AUC 0.587, so
  some of M1's reported skill may be archive density rather than source physics. This is a
  dataset fix, not a training one, and it is the single most important open item on M1.
  **Fix implemented and measured 2026-09-10; no model retrained under it.**
  `serac.models.discriminator.balance` gives each event group a receiver quota — the smallest
  realised count over the positive and every window matched to it — and keeps the first *k*
  occupied slots of each. Measured on the committed index (`serac models receiver-balance`):

  | | before | after |
  |---|---|---|
  | `n_stations`-alone ROC-AUC | **0.6077** | **0.5083** (0.5008 excluding orphans, below) |
  | receivers on a positive | 8.38 | 5.72 |
  | receiver-windows dropped | — | 3,861 |
  | groups lost entirely | — | 0 |
  | station-identity agreement within kept slots | 83.5 % (full sets) | 83.1 % |

  Two alternatives were measured and are worse: intersecting realised station *sets* group-wise
  costs 8.38 → 4.60 receivers and four whole groups, and doing it pairwise costs only 8.38 → 7.02
  but gives a positive a different mask per negative, which one row in the store cannot carry.

  **The measured AUC here is 0.6077, not the 0.587 this entry has always quoted.** The older
  figure came from a narrower window set; both are computed the same way and the difference is
  scope, not method. The gate now prints the number it computed rather than citing one.

  **What is still open:** the store's samples are not in this repository, so **nothing has been
  refitted** and the effect on M1's reported skill is unknown. That is the question Gap 17 asks;
  closing the leak is the precondition for asking it, not the answer.
- **NEW — 34 windows name a matched positive that is not in the index.** Found while measuring the
  above. `CatalogEntry` validates that a negative *carries* a `matched_positive_id`; nothing
  checked that the positive is present. 33 tectonic windows and one noise window inherit a split
  group from an absent parent (12 distinct missing positives, e.g. `pos/esec-9`, which was
  dropped for thin receiver coverage while its negatives were kept). Their mean realised receiver
  count is 3.56 against 7.37 for tectonics generally, which is why the balanced AUC is 0.5083
  rather than 0.5008. `validate-discriminator` now warns on them by name; they are not removed,
  because dropping windows changes split composition and that is a data decision.
- **Gap 42 — the surrogate fails one of its five gates** (5–95 % arrival coverage 0.794 against
  a 0.85–0.95 target), and the arrival gate that *passes* rests on 3 held-out members at one
  transect. Three of four transects scored nothing.
  **A fix is implemented and has not been fitted on real data (2026-09-10).** The interval is
  mis-calibrated, not under-trained — training longer cannot move it — so
  `serac.models.runout.conformal` adds conformalized quantile regression (Romano, Patterson &
  Candès 2019): score each held-out point by how far outside its own predicted interval the
  truth fell, take the conservative `ceil((n+1)(1−α))/n` quantile of those scores, and widen by
  it. `train()` now fits the correction on the **val** split (never test, and disjoint by
  `run_id`), stores it in the checkpoint, and `RunoutSurrogate.infer` applies it, so the
  intervals reaching the cascade and alerting layers are the calibrated ones. The correction is
  two-sided: an over-covering interval is *narrowed* rather than left needlessly wide.
  `evaluate()` reports calibrated and uncalibrated coverage side by side, so a gate cannot be
  passed by calibration alone without the size of the calibration being visible.

  **Not fitted here.** The ensemble member directories are not in this repository, so no
  correction has been computed from the frozen ensemble and `reports/runout/surrogate_metrics.json`
  is unchanged — 0.794 is still the committed number and the gate still fails. The next rebuild
  produces the real figure. Three limits travel with the method and are in the module docstring:
  exchangeability is assumed and the ensemble was drawn to a design rather than at random; the
  guarantee is marginal, not per transect, while the gate also scores per transect; and arrival
  time is clamped at zero, which only ever removes coverage.
- **The M2 bootstrap's draws were not independent of each other's failures (fixed 2026-09-10).**
  All 200 draws shared one generator consumed in loop order, so a draw that raised before
  reaching its friction sample consumed fewer numbers and shifted every later draw onto different
  values. The seed was pinned and the result still was not reproducible across anything that
  changed the failure pattern — a different station set, a new ObsPy release. Draws now take
  independent streams spawned from the seed, so draw *k* is a pure function of `(seed, k)`;
  verified by planning draw 4 with draws 0–3 skipped entirely and getting the same plan. The same
  change makes them safe to run concurrently (`BootstrapConfig.max_workers`, threads, because the
  cost is numpy linear algebra that releases the GIL and the Green's cache would have to be
  pickled to cross a process boundary). **The published M2 numbers were produced under the old
  scheme and have not been regenerated**: the draws are differently *placed*, not differently
  *distributed*, so the intervals should move by resampling noise and that is a claim nobody has
  checked, because the waveform inputs are not in this clone.
  `max_workers` is an execution knob and is excluded from `LfhConfig.config_hash()`, so the
  2026-09-03 seal still validates and every committed run still carries the sealed hash. The
  seal hashes configuration, not code: it cannot see that the draw scheme changed after it was
  written, which is why the sentence above has to say so.
- **Gap 39 — no independent simulator.** `serac-swe-voellmy` has never been cross-validated
  against r.avaflow, and against D-Claw only in ideal channels and one shortened corridor. So its structural bias cannot be separated from
  implementation error.

**Half-finished work**

- ~~**Gap 56 — the live stream lane is still the stub.** Replay can select the trained detector;
  `serac stream run` cannot.~~ **Closed 2026-09-10.** Both lanes now call the same
  `build_trained_detector` factory: `serac stream run detector --detector discriminator` mounts
  the LORO-HMA model and reports `is_stub=False`. The **stub stays the default** while
  `validate-discriminator` reports an unmet criterion, a missing artifact is an error rather than
  a silent fall back to the stub, and the command prints that the CAP stage downstream emits
  `status=Test`. **The lane is not an alert system and mounting a real detector did not make it
  one.** Major #4 (closed 2026-09-27) replaced the CAP renderer in this lane, not the status.
- **Gap 62 — `SourceRef` exists twice.** A contract test now fails on divergence, but the two
  copies have not been merged.
- **Gap 61 — no job manifest in `infra/jobs/` has ever been executed.** Every core-hour and
  storage figure in them is an estimate with a stated basis, never a measurement.
- **Gap 68 — the deployment image is unpublished and single-architecture.**
  `infra/docker/Dockerfile` now exists, builds and runs, but only on `linux/arm64` and only in
  its base form; nothing has been pushed to any registry and no GPU variant has ever been
  built, so submitting any manifest still needs an operator to build and tag the image first.

**Cheap and worth doing**

- M2's 200-draw bootstrap can run in threads since 2026-09-10 (`BootstrapConfig.max_workers`). The
  gain has not been measured. The committed runs were serial and took 376 to 417 s.
- Exposure valuation. 7 of 14 Lhende assets carry a published cost since 2026-12-30 and 7 none
  (`docs/ASSET_VALUES.md`). The three settlements
  have carried sourced resident population ranges since 2026-12-24, with no `best`. That changed no
  M5 output: every asset is still `undetermined`, because the model does not reach it, reports no
  flow depth there, or the asset names no transect.

## Component matrix

Columns: **designed** (an ADR, architecture entry or model card exists), **implemented** (code
in the tree), **tested-offline** (covered by `make test`), **tested-online** (exercised against
the real service), **validated-against-events** (checked against event-library records by a
`validate-*` suite or a replay), **production** (deployed and operated; nothing is).

`yes (card)` in the *designed* column means the design record is a `reports/MODEL_CARD_*.md`
rather than an ADR. ADR-0016 (modelled data is derived, not synthetic), ADR-0017 (the CAP renderer in the
stream lane), ADR-0018 (broadband input for M2, opt-in), ADR-0020 (what an alert says), ADR-0021 (M2's
candidate config 0.3.0), ADR-0022 and ADR-0024 to ADR-0026, ADR-0028 and ADR-0029 (the runout solver), ADR-0023 (the L0 design) and ADR-0027 (M2's opt-in config 0.4.0) came after Prompt 1.
ADR-0019 (the v2 forecast) comes with this tree.

### Foundations (Prompt 1)

| Component | designed | implemented | tested-offline | tested-online | validated-against-events | production |
|---|---|---|---|---|---|---|
| Repo skeleton (uv, ruff, mypy strict, pytest-socket, CI) | yes | yes | yes | n/a | n/a | no |
| Provenance ledger (`ManifestEntry`, `JsonlManifestLedger`) | yes | yes | yes | n/a | no | no |
| Settings / `.env` (`SeracSettings`) | yes | yes | yes (import) | no | n/a | no |
| CLI skeleton (`serac --help`, `--version`) | yes | yes | yes | n/a | n/a | no |
| Domain contracts (`Range`, `SourceRef`, `FieldNote`, `MassMovementEvent`, geo, forecast, avoided-loss, slope-watch) | yes | yes | yes (validators, both paths) | n/a | no | no |
| `serac schema export` + `contracts/*.v0.json` + drift test | yes | yes (25 contracts) | yes | n/a | n/a | no |
| Event library (14 records) + `serac events add/report/build-index` | yes | yes | yes (`validate-events` 81 checks) | sources fetched live 2026-09-03 | n/a | no |
| AOIs (lhende-khola-trishuli, chamoli-rishiganga, blatten-lotschental) | yes | yes | yes (`validate-aoi` 107 checks, 3 warnings) | OSM/agency sources fetched 2026-09-03 | n/a | no |
| Sentinel-1 ASF adapter (download: Earthdata username/password or `EARTHDATA_TOKEN`) | yes | yes | yes | search only; neither download auth path has run live | no | no |
| HyP3 InSAR adapter + pair planner | yes | yes | yes | **yes — 517 burst-InSAR products delivered 2026-09-03** | no | no |
| Sentinel-2 CDSE adapter | yes | yes | yes (fakes) | search only | no | no |
| Sentinel-2 Earth Search adapter | yes | yes | yes (fake STAC, real crops) | yes (smoke 2026-09-03; M3 optical pairs) | no | no |
| NISAR adapter + level constraints | yes | yes | yes (BETA/PROVISIONAL split on `collectionName`) | search only | no | no |
| Copernicus GLO-30 DEM adapter | yes | yes | yes (real crops) | yes (smoke 2026-09-03) | no | no |
| ERA5 adapter | yes | yes | yes (fakes) | no (no CDS key) | no | no |
| GACOS request/poll adapter | yes | yes | yes (fakes) | no (email workflow) | no | no |
| Feature cube (`build_cube`, Zarr v3, STAC) + `serac cube build/describe` | yes | yes | yes (`validate-cube` 24 checks) | n/a | no | no |
| DVC pipeline (`dvc.yaml`, `make dvc-remote`) | yes | yes (nothing recorded with it: no lock, no remote; gap 10) | yes (`dvc stage list`, 14 stages) | no (no remote configured) | n/a | no |
| Message bus port + `InMemoryBus` | yes | yes | yes (contract test) | n/a | n/a | no |
| `RedisStreamsBus` | yes | yes | yes (fakeredis) | 2027-01-01: three short tests on a Redis 8 on one Mac (gap 59) | n/a | no |
| FDSN waveform adapter (EarthScope, GEOFON, RESIF, INGV) | yes | yes | yes (fixtures) | yes — 1,710 fetched rows: 2.62 GB for M1, 131 development files for M1 v2; LH? and broadband sets, noise and earthquake windows and the path-calibration earthquakes for M2 | no | no |
| EarthScope Syngine adapter (Green's functions) | ADR-0016 | yes | yes (committed library) | yes — 419 fetched rows 2026-09-03, 1,067 by 2026-12-24, 137 of them moment-tensor sets | n/a | no |
| SeedLink feed + ingestor | yes | yes | yes (fake client; the real one against a local socket) | 2026-12-31: four hours, 15 stations, three servers, one of which stopped (gaps 193 to 197); coming back after a break: about six minutes, at one server (gap 200) | n/a | no |
| Signs of life, `serac stream chain-status`, reader for consumers | ADR-0044 (proposed) | yes | yes (made-up links and clocks) | **no** real station or server; some seconds on a live Redis (gap 284) | n/a | no |
| Feed supervisor, `feed-status`, systemd and Docker files (`serac stream supervise`) | ADR-0043 (proposed) | yes | yes (made-up servers, clocks and disks; real processes killed) | **no** (gap 274); the service files were never installed | n/a | no |
| USGS ComCat adapter | yes | yes | yes (57-event fixture) | fetched live 2026-09-03 | no | no |
| Hydrometric port + ICIMOD fixture adapter | yes | yes | yes | n/a | 2 reported stage changes, no clock time | no |
| GEOGLOWS ECMWF hydrometric adapter (modelled discharge, not a gauge) | yes | yes | yes (38-day cut of one real retrospective payload) | partial — the cut's 38 values were re-checked against the live `retrospectivedaily/441020026` response on 2026-09-27 and matched exactly; the adapter's own HTTP client has not run online | no | no |
| RGI 7.0 glacier outlines (Bremen mirror) | yes | yes | yes | fetched live 2026-09-03 | n/a | no |
| Detector **stub** (`detector_stub.py`) | yes | yes (placeholder LP/SP ratio, threshold 10 untuned) | yes (golden on chamoli-2021) | n/a | **no — on Chamoli it fires on background noise before the event; on Langtang it first fires 45 s after origin** (gap 57) | no |
| CAP 1.2 renderer + **stub** + XSD validation | yes | yes | yes (offline XSD) | n/a | n/a | no |
| Replay + latency report (`serac replay`) | yes | yes | yes (chamoli-2021, langtang-2026, synthetic-lp-burst) | no | plumbing only — **defaults to `DetectorStub`**; `--detector discriminator` runs the trained model, here and in `serac stream run detector` | no |
| Validation harness (`validate-*`, `validate-serac`, `promote`) | yes | yes | yes (**11 suites**; `promote` additionally requires a named human in `PROMOTE_APPROVED_BY`) | n/a | n/a | no |
| `underwriting-check` (runs the Lhende avoided-loss table) | yes | yes | yes | n/a | n/a | no |
| Ingest port + `BaseIngestAdapter` (dry-run, 5 GiB gate, credentials path, ledger) | yes | yes | yes | n/a | n/a | no |
| Seismic contracts (`SeismicTrace`, `Envelope`+codec, `DetectionCandidate`, `ForceHistory`, `CAPMessage`, `ReplayReport`) | yes | yes | yes | n/a | no | no |
| ObsPy MiniSEED codec + `Stage`/`Pipeline`/`Clock` skeleton | yes | yes | yes (round-trips the 4 real fixtures) | n/a | no | no |
| Fixtures: seismic, ComCat, CAP XSDs, DEM crops, S2 crops, S1/NISAR/CDSE listings, ESEC, LFH LH? sets | fetched 2026-09-03, sha256 in ledger | real | integrity tests | n/a | n/a | n/a |
| Docker Compose (`infra/docker/compose.yaml`) | yes | yes (file) | no | no | n/a | no |
| Deployment image (`infra/docker/Dockerfile`) | ADR-0014 | yes | yes (`tests/unit/test_deployment_image.py`: frozen lockfile, `serac` entrypoint, Python pin, build context, manifest image references) | **built and run 2026-09-04 — `linux/arm64` only; `serac --version` and a contracts drift check pass inside the container; never pushed to any registry** | n/a | no |
| Job manifests (`infra/jobs/*.yaml`, 7 files) | ADR-0014 | yes (files) | yes (`tests/unit/test_job_manifests.py`: every `command` resolves against the `serac` CLI, the `aws:` sketch is the same argv, README listing, cost bases, `status: designed`) | **no — none has ever been executed** | n/a | no |
| Governance docs (CLAUDE.md, ARCHITECTURE, ADRs, CREDENTIALS, DATA_SOURCES, EVENT_LIBRARY) | yes | yes | yes — every prose document (`tests/unit/test_docs_consistency.py`: paths resolve, no false absence claim, nothing in the tree deferred), plus DATA_SOURCES against the ledger (`tests/unit/test_data_sources_doc.py`) and ARCHITECTURE against the tree, the CLI and the latency report (`tests/unit/test_architecture_doc.py`) | n/a | n/a | n/a |

### M1 — seismic mass-movement discriminator

| Component | designed | implemented | tested-offline | tested-online | validated-against-events | production |
|---|---|---|---|---|---|---|
| Training-set build (`serac data build-discriminator-set`) — 1,925 windows / 308 groups, 297 positives | yes (card) | yes | yes | yes — 2.62 GB fetched 2026-09-03; 265 windows recorded `not_fetched` | n/a | no |
| Baseline classifier `lgbm-3class` 0.1.0 + sigmoid calibrator | yes (card) | yes | yes | n/a | **no — `validate-discriminator` fails: Langtang not detected under either split scheme** | no |
| Deep model `cnn-station-transformer` (120,091 params) | yes (card) | yes | yes | n/a | **no — not promoted; ΔF1 −0.016 [−0.205, +0.163], baseline retained** | no |
| `DiscriminatorDetector` behind the `Detector` port | yes (card) | yes | yes | n/a | **no — alarms on background: 4 `mass_movement` alarms in the hour before the Chamoli failure, and before 3 of 4 earthquakes streamed (gap 86); fired in neither mode on Langtang, where 2 of the 12 selected receivers had data and it scored 0 windows in 702 polls; about 116 false alarms per day on background** | no |
| Continuous long-period detector, v2 (`lp_detector.py`) | yes (registration 2) | yes | yes | development records only | **no — stopped in development, test set unopened (gap 88)** | no |
| Anti-tuning seal (`reports/m1/seal.json`, `seal_version` 2) | yes (card) | yes | yes | n/a | n/a | no |

### M2 — landslide force-history inversion

| Component | designed | implemented | tested-offline | tested-online | validated-against-events | production |
|---|---|---|---|---|---|---|
| gSF grid search + regularised single-force inversion (`serac.models.lfh`, default config 0.1.0) | yes (card) | yes | yes (`validate-lfh` 26 checks, offline re-inversion to 1.7 %) | yes — Syngine + FDSN 2026-09-03 | **no — the filter damages the Green's functions, so the forces, masses and bearings for Bingham Canyon, Taan Fiord and Lamplugh are unreliable by an unknown amount (gap 82).** As recorded: 3 of 4 published masses overlap by interval, 1 of 4 (Bingham Canyon) agrees within stated uncertainty, Taan Fiord's duration (296 s) disagrees with the published 90 s, Chamoli refused | no |
| Two mass estimators, published as a union (`MassEstimate`) | yes (card) | yes | yes (a point mass is unconstructible) | n/a | **no — both estimates use the force from the damaged kernels (gap 82)**; medians as recorded 0.36–1.40 × published centres | no |
| Config 0.2.1, opt-in: broadband input, BH?/HH? decimated to 1 sps (ADR-0018) | yes | yes | yes (BH? against archived LH? at two stations, r > 0.999) | yes — FDSN 2026-12-24 | **no — worse than the default on the published events: 2 of 4 compute, 0 of 4 agree within stated uncertainty, and four criteria would be unmet instead of two.** Taan Fiord refused (VR 0.169), Langtang refused (0.164), Blatten computes an exploratory mass (gap 24) | no |
| Config 0.3.0, opt-in: noise gate, noise-aware weights, five refusal tests (ADR-0021) | yes (pre-registered) | yes | yes | n/a | **no — tested against its own pre-seal rules and not accepted (2 of 6 broken); not sealed, validation events not inverted** (`reports/m2/v0.3.0/README.md`, gap 82) | no |
| Config 0.4.0, opt-in: whole kernels, zero net impulse, new smoothing, one bearing definition (ADR-0027) | yes (pre-registered) | yes | yes | n/a | **no — not accepted: 5 of 13 pre-seal rules broken. Not sealed, validation events not inverted** (`reports/m2/v0.4.0/README.md`, gaps 100 to 103) | no |
| Refusal rules (< 5 stations, > 200° gap, VR < 0.20) | yes (card) | yes | yes | n/a | **fired on Langtang (3 stations, 317° gap), Chamoli (VR 0.089) and Blatten (VR 0.191). The last two were decided by a fit with damaged kernels; whether that changed them is untested (gap 82)** | no |
| Green's-function library (PREM `prem_a_20s`, Syngine) | ADR-0016 | yes | yes (committed, byte-stable). The filter applied to the stored responses damages them (gap 82). As stored they are fine, except that `prem_a_20s` runs up to 4.6 s ahead of PREM over 12 degrees (gap 90) | yes — 927 rows | n/a | no |
| Path calibration of PREM against earthquakes (`serac.models.lfh.paths`) | yes (pre-registered, `reports/lfh_paths/PREREGISTRATION.md`) | yes | yes | yes — FDSN + Syngine 2026-12-24, 18 earthquakes | **no — the registered verdict is UNRESOLVED and no correction was adopted. It changes nothing in M2** (`reports/lfh_paths/RESULTS.md`, gaps 90–94) | no |

### M3 — slope watch (L0/L1)

| Component | designed | implemented | tested-offline | tested-online | validated-against-events | production |
|---|---|---|---|---|---|---|
| Frozen track-selection rule (`SELECTION_RULE`, sha256 `d6c15960…`) | yes (card, pre-registered) | yes; layover and shadow were swapped until 2026-12-24. The corrected masks select path 129 at Chamoli (v1 ran 56). At Langtang the rule cannot separate path 121 (v1's, registered for v2) from path 19 | yes | yes (DEM + ASF listings) | n/a | no |
| Slope-unit delineation (aspect octant × 250 m band; **not `r.slopeunits`**) | yes (card) | yes | yes | n/a | n/a | no |
| MintPy SBAS time series (v1: 2 AOIs, 260/260 and 257/257 interferograms; the corrected rule does not select Chamoli's track) | yes (card) | yes; the reference point is deterministic since 2026-12-24, v1's was not | yes (config, reference rule; the corrected two-pass run has not been executed on real data) | v1 only — HyP3 2026-09-03 | n/a | no |
| Anomaly model v0 + tiers (Quiet / Elevated / Watch / insufficient_data) | yes (card, pre-registered; corrected in `reports/watch/PREREGISTRATION_v2.md`) | yes | yes (`validate-watch` 44 checks; tests show the scoring and the cube's coherence mask use no later data, **but the displacements come from an inversion of the whole archive**) | n/a | **no — the v1 backtests are superseded and v2 has not been run, so nothing is claimed about either event** (gaps 31-33) | no |
| Optical feature tracking (orientation-correlation NCC; **not autoRIFT**) | yes (card) | yes | yes | yes (S2 COGs, v1) | **no — v1's noise floors are invalid (missing imagery and failed matches counted as zero displacement) and have not been re-measured; does not enter the tier** (gap 35) | no |
| v1 autoencoder hook (`CubeAutoencoderWatch` on the `WatchAnomalyModel` port, `contracts/watch-anomaly-score.v0.json`) | interface only | **interface only — no weight format, no backend, never trained**; every unit scores `insufficient_data` / `not_fitted`, never Quiet and never a residual | yes (the refusal, causality `max_input_time <= as_of`, and no torch import) | n/a | no | no |
| v0 robust-z on the same port (`RobustZWatch`) | yes (wraps the pre-registered functions) | yes | yes (matches `walk_forward` on synthetic series) | n/a | no — the backtest still calls `anomaly.walk_forward` directly and is not remounted on the port | no |

### M4 — runout (L3)

| Component | designed | implemented | tested-offline | tested-online | validated-against-events | production |
|---|---|---|---|---|---|---|
| `serac-swe-voellmy` v0.7.0 solver (**NOT r.avaflow**) | yes (card, ADR-0024, ADR-0022, ADR-0025, ADR-0026, ADR-0028, ADR-0029, ADR-0030) | yes | yes (compiled step equal to the reference in every value, mass to double precision, lake-at-rest exact, Ritter L1 falls monotonically, terminal speed exact at any step, channels between dry banks at 0.998 of the analytic speed from one cell to ten; also in 810 steps on the corridor bed, `reports/runout/SOLVER_CHECKS.md`; **38 verification cases unmet**, gaps 84 and 212) | n/a | **no — not cross-validated against an independent multi-phase simulator; r.avaflow is public but was never run here (gap 160)** | no |
| r.avaflow Docker image (`infra/docker/ravaflow/`) | yes | **no — the source is public, nothing was built (gap 160)** | n/a | n/a | n/a | no |
| Conditioned river beds (`bed.py`, `bed_layers.py`), six, **off by default** | yes (`reports/runout_bed/DESIGN.md`) | yes; a model run can take one (gap 99) | yes, on synthetic valleys; over these and the real corridor 154 rule outcomes pass, 62 fail and 6 could not be evaluated | n/a | **no — no bed passes every rule, and none is checked against independent levels**; two meet both limits of L11, and the owner has accepted neither (gaps 95 to 98, 239 to 241) | no |
| Frozen 230-member ensemble (222 at 60 m, 8 at 30 m; design hash `ce679a8f…`), **from superseded solver v0.2.0** | yes (card) | yes | hash and labels only; **no ensemble exists for v0.7.0** (gap 74) | n/a | **no — 45 of 230 members reach `rasuwagadhi-gyirong`; 0 of 230 reach `syabrubesi`, `betrawati` or `galchhi`** | no |
| Corridor FNO surrogate + transect regressor v0.1.0, **trained on superseded solver v0.2.0** | yes (card) | yes | yes | n/a | **no — 4 of 5 gates pass; 5–95 % arrival coverage 0.794 against a 0.85–0.95 target. Retired: it refuses to forecast unless overridden (gap 85)** | no |
| Forecast by ranking ensemble members, v2.1 (`ensemble_forecast.py`, `library.py`, `calibration_v2.py`, `calibration_page.py`, `verification.py`, `class_trial.py`, `bed_check.py`, `bed_choice.py`, `launch.py`) | yes (ADR-0019, `reports/runout_v2/PREREGISTRATION.md`) | yes | **on synthetic members only**: no ensemble exists for it, so it has made no forecast of this corridor (gap 85) | n/a | no | no |
| Cascade rules v0 (damming index, parametric breach) | yes (card) | yes | yes (channel depth and lake volume against synthetic valleys; breach peak against Mayunmarca 1974, Tangjiashan 2008 and Xiaogangjian 2008) | n/a | **no — logistic midpoint and scale were chosen, not estimated; no dam inventory for this corridor; the committed report still uses deposits from the uncorrected v0.2.0 solver** (gap 47) | no |
| Langtang sanity comparison against the recorded transect arrivals, **superseded solver v0.2.0** | yes (card) | yes | yes | n/a | **comparison only, never a calibration. The event record has held an arrival interval at all four transects since 2026-12-24. 45 of 230 members reach `rasuwagadhi-gyirong`, each 6.06 to 40.73 min later than the recorded 6.8–8.8 min; none reaches `syabrubesi`, `betrawati` or `galchhi`** | no |
| Hindcast benchmark on six past sites (`src/serac/benchmark/`, protocol 1.5.0) | yes (`reports/runout_benchmark/PREREGISTRATION.md`) | the harness, yes, with every registered analysis; the event pack for Langtang lacks its source outline | yes, on synthetic ground with a stand-in for the solver | n/a | **no — not run. No runout model has been scored on it; only the baselines have** | no |

**The hindcast benchmark is present and has no result.** It asks whether M4 predicts events that had no
part in setting its friction, and does so better than simple laws. Added 2026-12-24 and
amended since, always before any run (`reports/runout_benchmark/AMENDMENTS.md`). No
person has reviewed the protocol or its amendments. The baselines were scored first, so what M4 has to
beat is known. The deposits at Aru, Flat Creek and Kolka were traced from satellite scenes by two AI
agents working separately, not by human analysts, and no person has checked the lines. Forecasts are
scored only on the ground they traced. At Flat Creek 2015 the scored interval, 4.75 to 7.27 km2, leaves
out the published 8 km2. Nothing should be frozen or run until all of this is done. `serac benchmark
freeze` refuses without the solver gates, the source outlines and terrain, the hashed scoring files, and a cost record
for the solver. It refuses a Langtang pack that is wrong, and only names one that is missing. It cannot check the
arrival time or the review.

- **A solver that passes its gates.** v0.7.0 was measured on 2026-12-30
  (`scripts/runout_benchmark_gates.py`) and is refused. G1, G2, G4, G6 and G13 are met. G3, G5, G7, G8, G9,
  G10, G11 and G14 are not, and G12 cannot be measured yet. G3, G8 and G12 stop every event (gap 108).
- **Source outlines** for Bondo, Kolka, Aru, Flat Creek and Langtang, drawn by someone who has seen no model output
  (`docs/SOURCE_OUTLINES.md`). The owner's answer of 31 December 2026 is that nobody draws them for now (Q9).
  Without them four of the six sites cannot run and count as misses. Kolka's terrain and Chamoli's
  release grid also have to be fetched, because neither may be committed.
- **Chamoli's arrival time.** Two sources differ by about five minutes. While they do, the strongest
  result (rules R1 to R7 all passed) is out of reach for any model.
- **Langtang's source outline.** The rest of its event pack is made (C17 of the amendments). Rule R8 and the
  friction conditioned on Langtang need the outline. If the freeze is made without it, both stay "not evaluated".
  They are tested on synthetic outcomes only.
- **A decision on the top-ups.** With solver v0.7.0 the measured cost is **74 core-hours (36 to 149) against a budget of 120**, and 115 (56 to 218) with the expected top-ups. It is within
  the budget by its middle value, by which a freeze goes; the high end is over. With every extra run of the new analyses it is about 195, and the protocol does not say whether those count. All 357 runs were timed
  again under a rule fixed beforehand, and count only if the machine was quiet before and after (D21 and D22 of the amendments). A first timing on a busy machine had given 145 (D20). It was
  measured on made-up valleys and not on any event. For v0.6.0 it was 65 (32 to 128), or 100 with the expected top-ups, on a busy machine (D18).
- **A person's review.** So far AI agents have written and reviewed the harness and its rules.

Two major faults that a review found in the harness are fixed as of protocol 1.4.0, before any run
(A30 and A32 of the amendments). The scores at wet depths of 0.1 and 1.0 m could use runs made with
another friction than the one they were credited to. And the check between coarse and fine cells missed
a flow that reached only some of the five places where an arrival is read. The freeze record now also
holds the hash of `uv.lock`, but nothing checks that the installed packages are the locked ones.

### M5 — avoided loss and alerting

| Component | designed | implemented | tested-offline | tested-online | validated-against-events | production |
|---|---|---|---|---|---|---|
| Avoided-loss computation (`AvoidedLossRequest → AvoidedLossResponse`) | yes (card) | yes | yes (`validate-e2e` 23 checks; an asset with no usable input is never zero) | n/a | **no — costed 0 of 14 Lhende assets; all 14 reported `undetermined`** | no |
| Damage functions (5 parameter sets) | yes (card) | yes | yes (assumption marker asserted per function) | n/a | **no — only the settlement curve is published, and it was fitted to 51 buildings in South Tyrol; the other four sets are unsourced assumptions** | no |
| CAP 1.2 generator + Ed25519 enveloped XML-Signature (RFC 9231) | ADR-0012 | yes | yes (signed and unsigned validate against the vendored XSD) | n/a | **n/a — no CAP message was produced on either replay** | no |
| `AlertSink` port + file/log and HTTP POST adapters | yes (card) | yes | yes | **no — nothing has ever been transmitted anywhere** | n/a | no |
| End-to-end replay lane (`serac cascade e2e`) | yes (card) | yes | yes | n/a | **no — both replays stop at the detection stage; no forecast and no CAP exist for Chamoli 2021 or Langtang 2026** | no |

### L0 — slope inventory

| Component | designed | implemented | tested-offline | tested-online | validated-against-events | production |
|---|---|---|---|---|---|---|
| Slope inventory: which slopes deserve monitoring | ADR-0023, status Proposed; test plan in `reports/inventory/PREREGISTRATION.md` | **no — only the slope units it would group, from M3** | no | no | **no — no factor or score has been computed on a real slope. The planned test will probably end "not settled"** | no |

## Known gaps

Numbered so `TODO` comments can reference them (`TODO(RELEASE_STATUS#n)`). Renumbered and
regrouped by component 2026-09-04; the eight citations in the tree were updated to match.

### Data and archives

1. **No calibrated pre-Langtang NISAR series.** Calibrated PROVISIONAL products exist only for
   acquisitions from 17 Jun 2026 (released 20 Jul 2026); BETA products Oct 2025–Jan 2026 are
   not inter-comparable; instrument gap 27 Jul–10 Aug 2026. As of 2026-09-03 `asf_search`
   returns only ancillary SCLKSCET files; NISAR is `listed`, never `fetched`.
2. **No open real-time Nepal/China hydrometric feed.** Nepal DHM gauges have no stable open
   API. The hydrometric adapter reads a fixture built from ICIMOD public reporting; anything
   else raises `DatasetNotFetchedError`. Since 2026-09-27 a second adapter reads GEOGLOWS
   ECMWF (`adapters/hydro/geoglows.py`): **modelled**, ERA5-driven retrospective daily discharge
   on TDX-Hydro reach 441020026 (Trishuli near Galchhi), not a gauge and not real time; its
   forecast endpoints are not wired. The gap stands.
3. **ERA5 and GACOS are absent.** No CDS key and no GACOS email workflow were available. The
   cube layer `era5_t2m_t` is `not_fetched` and empty in every AOI cube. The one ERA5-like file, under
   `tests/fixtures/synthetic/`, belongs to a made-up area and only tests the regridding.
   GACOS is `not_fetched`. M3 therefore corrects the troposphere with MintPy
   `height_correlation`, which removes only the elevation-correlated part of the delay — the
   largest known error source in its velocities.
4. **CDSE fetch path exercised only with fakes.** CDSE search is public; downloads need OAuth
   credentials that were not available. M3's optical layer went through Earth Search instead.
5. **No open broadband seismic station within 300 km of Chamoli.** The Chamoli replay uses
   `NK.KKN` and `IC.LSA`; any Chamoli-based latency figure inherits that geometry.
6. **ComCat's landslide set is sparse and contributed nothing to M1.** `eventtype=landslide`
   returns 57 events since 2000, only 6 with M ≥ 4, mostly Alaska ml 1–2, and Chamoli 2021 is
   absent. Worse: `cli_data.py` never passed the committed fixture into the positive join, so
   **zero** of those 57 events are in the built M1 store. The bug is fixed; the store predates
   the fix and was deliberately not rebuilt (`reports/m1/build.json`, note 1).
7. **The Langtang 2026 source volume is `null` because the published estimates disagree.**
   Rewritten 2026-12-24; this entry used to say that no peer-reviewed source exists, which is no
   longer true. The record lists thirteen attributed estimates, from about 10 to 490 million m³, some
   of them peer reviewed; the top figure is a seismic force inversion, quoted second-hand.
   Published estimates, including peer-reviewed ones, disagree by more than a factor of ten, so no
   value is chosen. `validate-events` requires the null, at least one attributed estimate and a
   note that explains it.
   The record now holds a sourced arrival interval at all four transects: `rasuwagadhi-gyirong`
   6.8–8.8 min (the only one with a `best`, 7), `syabrubesi` 12.8–22.8, `betrawati` 37.8–52.8 and
   `galchhi` 96–132. The 13 min it held for `syabrubesi` before was the gauge's last good report,
   not the arrival. These figures share sources and are probably not independent.
   M4 never types a timing: `serac.models.runout.observed` derives every comparison target from
   the record, and `validate-runout` fails if a committed artifact carries anything else
   (`langtang_targets_come_from_the_event_record`, `langtang_sanity_md_renders_from_its_json`).
   Gap 73 is the history.
8. ~~**The ledger rows of the fixtures do not all name their event.**~~ Fixed 2026-12-31 in the reader. The three seismic rows of Langtang
   say `langtang-2026`, which is no record's id, and the ComCat rows name no event. The ledger is append-only and was not rewritten.
   `src/serac/pipelines/coverage.py` now knows the alias, and finds a ComCat product by the record's own ComCat ids, so `serac events report`
   no longer calls Langtang's waveforms `not_fetched`. An undated ComCat product counts in all three windows of the report, as every undated row does.
9. **517 HyP3 ledger rows are transient.** 20.05 GB of product zips were hashed on arrival,
   cropped to the AOI and deleted; those rows can never be re-hashed. The crops that replaced
   them are ordinary retained rows, but the crops themselves are lost (gap 10), so nothing can re-hash them either.
10. **DVC is set up and has recorded nothing.** There is no `dvc.lock`, no `*.dvc` file and no remote, so
    where a document says that `data/raw`, `data/interim` or `data/features` are DVC-tracked, read
    "meant to be". `dvc.yaml` has stages for two of the twelve folders under `data/raw` that hold ledgered files, and
    for nothing under `data/interim`: the 3,102 HyP3 burst crops, the 1,590 files of the runout ensemble
    and the Green's functions belong to no stage. This entry used to say that a lock needs a network run. It does not: `dvc commit` and
    `dvc add` hash files that exist. But it cannot bring bytes back: the 3,102 burst
    crops are lost and there is no backup, so they would have to be ordered again. `docs/HANDOVER.md` lists what
    the owner's checkout still holds. For that part, stages for the undeclared folders are missing, and
    a remote, which the owner has to provide. Until then `validate-ingest`
    warns how many ledgered files it could not re-hash.
11. ~~**The cube's S1 layers still prefer the synthetic placeholder over real burst products.**~~
    **Fixed in code 2026-09-27; no cube has been rebuilt from the real crops.** The S1 builders
    now take the entries `build_cube.select_entries` filtered by `raw_root`, prefer real fetched
    pairs over the labelled synthetic pair when both are in the window, and skip rows whose
    files are not on disk, so a fresh clone without the DVC data still builds from the committed
    synthetic pair and says so. Two limits: the crops live under `data/raw` and were not present in the
    clone that made this change, so the preference is proved by unit tests on a stand-in pair,
    not by a rebuilt cube; and the 517 fetched burst products carry `_corr.tif` but no
    `_los_disp.tif`, so once real pairs are selected `s1_los_velocity_t` is **empty**, not
    synthetic, until a displacement raster is produced for them.
12. **Terrain layers in the Chamoli fixture cube are partial.** The committed GLO-30 crop covers
    the source zone, not the whole corridor AOI, so `dem`/`slope`/`aspect` cover 11.7 % of the
    cube grid and are `status: partial`, NaN elsewhere. The DEM stages of `dvc.yaml` pass boxes of the
    same small size, so running them would not give a full DEM either. `serac ingest dem --aoi <id>`
    without `--bbox` asks for the whole AOI (it could not until 2026-12-31: the loader read a key
    that no `aoi.json` has). Nobody has run it.
13. **The NISAR GCOV (HDF5) and ERA5 NetCDF-4 readers are untested against real products.**
    `h5py` 3.16.0 *is* in the locked environment (this entry previously said it was absent,
    which is no longer true), but no NISAR granule and no ERA5 file has been fetched, so neither
    reader has ever parsed a real product.

### M1 — discriminator

14. **`validate-discriminator` fails by design, and M1 is not validated.** The brief requires
    Langtang and Chamoli both detected; Langtang is not, under either split scheme. The gate counts
    Chamoli because one window cut around the known origin is classified correctly, which is not a
    detection on a live stream (gap 86). See the Gate status section above.
15. **M1 classifies the motivating event as `tectonic`.** With the two receivers used in September the
    sealed model returns `tectonic` 0.464 against `mass_movement` 0.447. With the six that had data
    on 2026-12-24 it returns 0.846 against 0.125, a calibrated P(mass movement) of 0.111
    (`reports/m1/streaming_review_2026-12-24.json`).
    It would not have prevented the "M4.4 earthquake" misreport. This entry used to blame thin
    archives. That was wrong: the build chose 12 receivers from station lists without asking which had
    data, and missed four that did.
16. **The headline F1 rests on 9 positives.** LORO-HMA: mass_movement F1 **0.516
    [0.333, 0.692]**, ROC-AUC 0.868 [0.631, 0.991], on 56 test windows over 9 groups. The
    time-forward fold is smaller still (7 positives, F1 0.375 [0.075, 0.714]). No point
    estimate from this component should be quoted without its interval.
17. **A demonstrated leak vector survives all ten leakage assertions.** Positives realise on
    average **+1.01** more receivers than their own matched negatives; `n_stations` alone gives
    **ROC-AUC 0.587**, better than chance. No feature counts receivers directly, but the
    cross-receiver aggregates (`*_mad`, `*_p90`, `lp_envelope_coherence`) are functions of how
    many traces contributed. Some of the reported skill may be archive density rather than
    source physics.
18. **Four windows are duplicated and they sit in the held-out fold.**
    `neg/sedongpu-2017-2018/*` appear twice. De-duplicated, F1 is 0.533 (n=52) against the
    reported 0.516 (n=56); **the reported number is the lower one**. Fixed in `catalog.py` for
    future builds; the store was not rebuilt.
19. **The anti-tuning seal covers named constants, not code.** The float32-overflow fix changed
    behaviour without moving a constant, so `config_hash()` did not trip and the re-seal was a
    manual version bump. Read the seal as protection against hyperparameter tuning between
    scorings, not against all behavioural change.
20. **The ≤ 60 s detection budget is physically unreachable for this component, and it has no measured
    latency.** The theoretical floors are 153 s (`sliding_180s`) and 573 s (`batch_600s`), set by travel
    time to a ≥ 100 km receiver plus the record length a 20–100 s band needs. No amount of compute
    moves them.
    **The 210 s and 540 s once quoted here for Chamoli are withdrawn (2026-12-24).** Those streams began
    60 s before the origin and stopped at the first alarm. Fed data from an hour before, `sliding_180s`
    raises `mass_movement` alarms 3,360, 2,550, 1,920 and 570 s before the failure, and before the origin
    of 3 of 4 ordinary earthquakes. In 6 hours of ordinary background it raised 29, or 116 per day,
    against a ceiling of 144 (gap 86). `reports/m1/latency_chamoli-2021.json` and
    `reports/e2e/chamoli-2021.md` no longer hold the old figures; `reports/m1/superseded/` keeps them.
21. **The discriminator Zarr store is not committed**, so the byte-level re-hash assertion is
    skipped on a fresh clone. The window index and `chunk_hashes.tsv` are committed, so every
    other leakage assertion still runs.
22. **Negatives are not magnitude-matched** (ESEC publishes no magnitude), and the noise class
    means "no catalogued source", not "quiet".
23. ~~**No job manifest exists for full deep-model training.**~~ Fixed:
    `infra/jobs/discriminator-train-deep.yaml`. It is still `status: designed` and has never
    been executed, and its own notes say that executing it is expected to change nothing — the
    binding constraint on M1 is 9 held-out positives, not epochs.

86. **M1 v0's only streaming "detection" was a background alarm. It raises about 116 false
    alarms per day.**
    (Numbered 86 to stay clear of entries on branches not yet merged.) The published 210 s and
    540 s Chamoli figures came from streams that began 60 s before the origin and stopped at the
    first alarm. Fed continuous data from an hour before, `sliding_180s` raises `mass_movement`
    alarms 3,360, 2,550, 1,920 and 570 s before the failure, and before 3 of the 4 ordinary
    earthquakes streamed. A detection cannot be told apart from that. The figures are withdrawn
    everywhere they were quoted; the original reports are kept under `reports/m1/superseded/` and
    the runs are in `reports/m1/streaming_review_2026-12-24.json`. `validate-discriminator` now
    counts an alarm before the origin as a failure and a missing false-alarm rate as an unmet
    criterion. The rate is now measured: 29 `mass_movement` alarms in six hours of ordinary 2022
    background, 14 in High Mountain Asia and 15 in Alaska, or 116 per day against
    the 144 its 600 s cooldown allows. No interval is quoted: alarms that close to the ceiling are
    not independent, and both spans are the same three hours of one day. See
    `reports/m1/false_alarm_rate.json`. Publishing a rate meets one criterion;
    `false_alarm_rate_acceptable` holds it to 0.10 per day, and v0 fails that.
87. **Seven further defects of M1 v0, confirmed on 2026-12-24. The code is fixed but for (b),
    which is only tested for (corrected 2026-12-31); the committed model is not refitted.** (a) Receivers were chosen from metadata without asking which had
    data; the build now walks the ranking until twelve deliver. (b) The predicted class depends on
    where the event sits in the window: 9 of the 10 held-out earthquakes change class when the
    window moves (`reports/m1/window_shift_v0.json`). The gate now fails on that. (c) The same
    earthquake can sit in two folds under two event groups: 29 between training and validation in
    `loro_hma`, so early stopping and calibration did not see independent data. New fits link
    such groups; the gate reports the leak in the committed split. (d) Co-located sensors were
    counted as separate receivers; a receiver is now a `network.station` with a vertical.
    (e) One lost 5 s chunk emptied the live buffer, one channel without a response stopped
    scoring, and silent stations still counted. (f) Gaps were filled with zero counts before the
    mean was removed, and a response that contradicts its own sensitivity was accepted.
    (g) Features were computed 79 times per window and batch mode had no stride. The window
    processing changed, so a rebuilt dataset would not reproduce v0's committed metrics exactly.
    No committed fixture has three receivers, so the live path is tested on synthetic records.
88. **M1 v2, the continuous long-period detector meant to replace v0, stopped in development.**
    Its first registration was withdrawn after review; the second was committed before any
    threshold was chosen (`reports/m1/PREREGISTRATION_v2_2.md`). On 119.9 days of 2022 background,
    40 earthquake streams and six landslide groups, 30 of 60 threshold settings met the
    false-alarm limits and none of those found more than 2 of 6 groups; the rule asks for 3. One
    setting found 5 of 6 with one background episode more than allowed. **The test set was not
    opened**, so v2 has no detection probability and no false-alarm rate, and these in-sample
    counts must not be quoted as either. It also fails its registered gap rule: losing 5 s of
    record shifts or removes the trigger in 5 of 12 events. It reads sites 9 to 20 degrees away,
    so it needs 14 to 18 minutes (820 to 1,070 s in the five events that setting finds; the 680 to
    900 s first reported left out the trigger's refinement window). All four background episodes at
    that setting follow an M5+ earthquake. Two are M6.3 events beyond 120 degrees whose core phases
    and PP arrive before the catalogue mask opens. That is a defect of the design, it decided the
    outcome, and correcting it afterwards does not reverse the stop. The code is in the tree,
    nothing uses it, and it was not run on Chamoli or Langtang. `reports/m1/v2/REPORT.md` says
    what a third registration would need.

### M2 — force-history inversion

24. **M2 refuses every event serac cares about.** Langtang (3 contributing stations against a
    minimum of 5, 317° azimuthal gap), Chamoli (variance reduction 0.089, median pre-event SNR
    0.70, 180° gap) and Blatten (VR 0.191 against a 0.20 floor) all return
    `status: failed`. serac has produced no mass for any of them. Langtang is refused on station
    geometry, before any fit. Chamoli and Blatten are refused on a fit that used damaged kernels, and
    whether that decided either refusal is untested (gap 82). M4 would not use a mass anyway: in
    `src/serac/pipelines/e2e.py` a computed mass stops the chain, because no stage turns it into a
    release.
    **The opt-in config 0.2.1 does not change this.** With broadband stations Langtang has 10 stations, a
    131° gap and a median pre-event SNR of 7.5, so geometry no longer blocks it, but the fit does: variance
    reduction 0.164 against the 0.20 floor. The cause is not established: path error with a short source might
     explain it, and long pulses do not (gaps 90 and 92). Chamoli refuses at 0.057. Blatten computes
    2.0 × 10¹⁰ kg (2.1 × 10⁹ to 1.2 × 10¹¹) at 0.388. That mass is **exploratory only and must not feed M4 or
    M5**: 0.2.1 misses the three-reproduction bar, its two mass estimators disagree by a factor of 5.9, the
    terrain solve failed, and its kernels are damaged too. Its committed JSON file does not say so itself;
    new runs do, in `ForceHistory.notes`. The 0.1.0 count for Langtang includes G.WUS, whose record the
    fetcher had filled with 260 to 286 s of zeros, so 2 stations had usable data.
25. **`duration_s` is not a usable output.** serac returns 296 s for Taan Fiord against a
    published 90 s: the 300 s source window and the second-difference penalty spread energy
    across the whole window, so the 5 %-of-peak threshold reads back the window length. It is
    published because the contract has a field for it, and it should not be believed. The damaged
    kernels (gap 82) get worse as the force gets longer; their share of this error is not known.
    The opt-in 0.2.1 returns 291–294 s for the three events it computes.
26. **The three passing reproductions pass by interval overlap, not by agreement.** Median ÷
    published centre is 0.96 (Bingham Canyon), 1.40 (Lamplugh) and **0.36** (Taan Fiord); the
    intervals span an order of magnitude. Taan Fiord is close to the [1/3, 3] sanity edge. **All
    three were computed with damaged Green's functions, so even the overlap is not evidence that M2
    works (gap 82).** The Taan Fiord bearing, 3° from the published one, is no better: it comes from
    the same kernels and is very sensitive to them.
    **Under the opt-in config 0.2.1 only two of the four compute**, at 0.68 (Bingham Canyon) and 0.91
    (Lamplugh), both outside the published interval; Taan Fiord (0.169) and Chamoli (0.057) refuse. Lamplugh
    there also depends on a rule added after seeing it fail: channels under 1/20 of the median amplitude are
    dropped, which removes ZQ.GAGA HH2 (1/237 of the median by peak, 0.048 by trace RMS). The first run is
    kept in `reports/m2/superseded/2026-12-24-one-sided-cut/`. This is why 0.2.1 is not the default
    (ADR-0018).
27. **A systematic low bias in peak force is possible and uncorrected.** On the synthetic round
    trip the L-curve corner recovers peak force at **0.36×** and shape at r = 0.41, where a
    lightly regularised solution gives 1.09× and r = 0.81. The criterion is the one the brief
    specifies and was not changed after this was measured. This test takes its data from the damaged
    kernels, so it does not include the loss described in gap 82. With PREM kernels and recorded noise,
    the opt-in config 0.3.0 recovers 0.82–0.85 of the peak of a 2 × 10¹¹ N force lasting 90 s. The cause
    there is the damaged kernels, and the loss is larger for longer forces.
28. **One Earth model.** PREM only; the bootstrap does not resample it, so whatever a different
    model would change lies outside every published interval. On the paths to Langtang's stations PREM is
    tens of seconds early at short periods (gap 90).
29. **M2 has no measured latency that meets its target, and a cold start depends on a third-party
    service.** The committed runs took 376 to 417 s against a target of 120 s, 342 to 368 s of it a
    200-draw bootstrap run one draw at a time. The "~75 s warm, ~115 s cold" quoted here until
    2026-12-24 has no committed run behind it. The bootstrap can use threads since 2026-09-10
    (`BootstrapConfig.max_workers`); no timing that says how many it used is
    committed. The three runs of 0.2.1 that compute took 141 to 302 s. A cold start fetches Green's
    functions from Syngine, whose endpoint proved intermittent, so a per-AOI library or a local
    `instaseis` database is a **deployment prerequisite** (`infra/jobs/m2-greens-library.yaml`).
30. **Chamoli's comparison interval is derived, not published.** No paper retrieved in session
    gives a Chamoli mass; 5.9–6.5 × 10¹⁰ kg comes from a published volume and an assumed
    density range.

### M3 — slope watch

31. **The published M3 backtests are superseded and there is no current M3 result.** Found
    2026-12-24. The code that produced them:
    - flagged layover on slopes facing away from the satellite, so the frozen rule ran on the
      wrong track at Chamoli (Langtang: gap 33);
    - scored ground in layover or shadow whenever it was coherent;
    - let MintPy draw the first reference pixel at random, and at Langtang then "selected" it;
    - compared units after dividing by their own LOS sensitivity, so a shared atmospheric ramp
      did not cancel;
    - masked pixels by a coherence fitted over the whole archive, so early steps depended on later
      data;
    - reported a unit Quiet when an acquisition gap left it with no velocity.

    All six are fixed and tested. The v1 reports are kept unedited, and
    `reports/watch/PREREGISTRATION_v2.md` states each corrected rule and what it invalidates. **v2 has
    not been run**: Chamoli needs 267 HyP3 jobs on path 129, 11 to 13 GB of transfer, which is above
    the 5 GB that needs asking first. Langtang needs all 275 pairs on path 121 ordered again,
    about 11.7 GB, also above that limit. Only 19 would have been new, but v1's crops and its `jobs.jsonl` are lost: they are in
    the ledger, were never in git, and the owner confirmed on 2026-12-26 that there is no backup. v2 would be a re-analysis of known
    events, not a blind test. v1's `MIN_PIXEL_TEMPORAL_COHERENCE = 0.40` was not pre-registered and is no longer used;
    `MIN_PIXELS_PER_UNIT = 5`, `LEVEL_EPOCHS = 15`, `MIN_VELOCITY_SAMPLES = 8` and the restart of a series
    whose pixels are replaced, after 180 days without a value, are registered for v2 only. **Snow still raises false alarms**: in
    simulation, static units that lose pixels each winter are at Watch in 0.3 to 4 % of steps, against
    0.1 to 0.2 % for steady ones (`reports/watch/v2/noise_study.json`, synthetic). Units whose coherent
    pixels keep changing are mostly unmeasured, with the reason `pixel_set_changed`. **After a
    restart a tier is less reliable**: in simulation, static units are at Watch in 5 % of steps until about
    a year after it, and slow motion is Quiet more often for longer than that. **Shared atmospheric noise can hide motion completely**: with 5 mm of it per
    acquisition, 41 % of simulated units moving at 20 mm/yr reach Watch on average, and none in the
    worst draw.
32. **Whether Chamoli's source zone was observable is not known, except for the labelled unit.** In v1,
    0 of 780 source-zone units were measurable, but on the wrong track and with a mask that erased
    a pixel's early years if it decorrelated later, so the count does not stand. The labelled unit
    faces west (271°): its LOS sensitivity was −0.074 on path 56 and is about +0.11 on path 129,
    both under the 0.30 floor. **No Sentinel-1 track the rule allows can score it**, and a v2 run
    will not change that. This is an observability result and must never be reported as "no
    precursor detected".
33. **Langtang's v1 tiers have no standing, and v1 imaged a quarter of the AOI.** `su-03644` at
    Elevated and the four Quiet source-zone units rest on the defects in gap 31. The footprint
    stands: 19,385 of 26,935 units (72 %) lie outside the four path-121 bursts v1 processed. **The
    frozen rule does not decide this track.** Path 121 scores 0.4494 and path 19 scores 0.4457 at the
    subswath that would be processed or 0.4518 at the angle v1 averaged; at its delivered angle path
    121 scores 0.4457. v1's track was therefore not wrong, and v2 is registered on it because its
    interferograms mostly exist. Path 19 would cover about 80 % of the AOI. v1 also used no
    acquisition from 2026-04-26 to 2026-07-14, a 79-day hole ending six weeks before the event; v2's
    19 new pairs close it (`reports/watch/v2/network_gap.json`).
34. **The Langtang interferogram archive is truncated to 2022-01-05 → 2026-08-19**, a disclosed
    budget choice. A precursor that began before 2022 is outside what this run could have
    detected.
35. **There is no valid optical noise floor for either AOI.** v1's Langtang floor of 0.0 m came from
    ground outside the Sentinel-2 tile: it was filled with zeros, and each chip there matched itself
    at zero displacement. This entry used to blame well-correlated ground, which was wrong. Failed
    matches also counted as zero, at both AOIs. Both are fixed, and the floors have not been measured
    again. The floor is still a median and says nothing about the tail, which v1 found to be heavy
    on Chamoli. The optical layer does not enter the watch score.
36. **A Quiet tier on competent rock is weak evidence of stability.** Brittle crystalline
    failure can occur with little or no resolvable precursory displacement, and that is the
    class of event serac exists for.
37. **`insufficient_data` can be misread as safe.** A unit outside the footprint, below the
    LOS-sensitivity floor or in layover or shadow is not being watched. It is never reported Quiet, but a reader
    skimming a tier table can still mistake absence for safety.
    **Partly closed 2026-12-31:** `serac watch tiers` sorted these units last and cut the table at 25 rows, so they could vanish without a word.
    It now says first how many slopes are NOT WATCHED and that this is no sign of safety, calls them so in their row, and counts what the table leaves out.
    `contracts/README.md` tells other programs the same. **Still open:** the contract cannot force them to, and nobody outside serac has read the table.
38. **Slope units are not `r.slopeunits`** and not a hydrological half-basin delineation (GRASS
    containers are amd64-only on the dev machine), so they are not comparable with the
    published slope-unit literature.

### M4 — runout

39. **The solver is `serac-swe-voellmy` v0.7.0, NOT r.avaflow.** r.avaflow is public
    (gap 160), and was built and run here on 31 December 2026: `infra/docker/ravaflow/README.md`.
    The comparison on made-up ground ended as "comparison not done" (gap 216,
    `reports/ravaflow_comparison/README.md`).
    **Cross-validation of v0.7.0 against an independent simulator is outstanding.** Older versions met the
    two-phase code D-Claw on ideal channels and one shortened corridor, and it did not confirm them
    (`reports/runout_range/REPORT.md`; added 2026-12-31). So structural bias and implementation error cannot be separated.
40. **The frozen ensemble stops short because of its ranges and a solver error, not because
    single-phase flow cannot travel this corridor.** Corrected 2026-12-24; this entry used to say
    the corridor stops the flow and that this was the dominant finding. `mu` was sampled no lower than
    0.02, runs ended at 3600 s, and solver v0.2.0 braked confined flow (gap 74) on a bed it could not
    fully drain (gap 83). Neither widening the ranges nor fixing the flux is enough
    alone: see `reports/runout_range/REPORT.md`. How far solver v0.7.0 goes is not known until the
    ensemble is re-run. The slope measurement stands, but only bears on
    coefficients above 0.08. 87.4 % of the thalweg
    lies below **4.57°** — the slope at which a Voellmy Coulomb coefficient of 0.08 stops being
    able to drive the flow — with a median of 0.42° over 499 binned segments at 30 m. Ensemble
    reach: median 13.88 km, max 28.72 km, against a 100 km corridor whose furthest transect is
    at 97.0 km.
41. **The ensemble is not 230 equivalent 30 m runs.** 222 of 230 members ran at 60 m because a
    30 m member costs 9–11×. The 60 → 30 m convergence study justifies it (13 m of reach,
    0.09 %; inundation IoU 1.0 at 1 m) but is one parameter vector, run with solver v0.2.0. It could
    not see gap 74, which is present at both resolutions,
    because the gorge is still only one or two cells wide at 30 m.
42. **The surrogate fails one of its five gates.** 5–95 % arrival coverage **0.794** against a
    0.85–0.95 target. The arrival-MAE gate that passes (46.5 s, ≤ 90 s) **rests on 3 held-out
    members at one transect**; three of four transects scored nothing at all. Since 2026-12-24 the
    miss is an unmet criterion and no longer a warning, and so is the missing record of how often
    each side of an interval is missed. The lower depth bound is 0 m everywhere: it is a dead unit,
    never missed, and two-sided coverage of 0.914 passed with it.
43. **Modelled arrival times are biased, and how depends on the solver version.** In both versions the
    release is emplaced *at rest* at the head of the centreline, so roughly **1,300 m** of fall from the
    Langtang Lirung flank contributes no initial kinetic energy: late.
    **v0.2.0, which every committed result comes from.** In confined reaches gap 74 is the largest
    error: late. Operator splitting puts modelled terminal velocity **8.7 % below** the analytic Voellmy
    value at the production CFL of 0.45 (up to 9.8 % in other cases): late. Against that, mass outran the
    reported velocity, and that outweighed the splitting error in every front timed on open slopes
    (8 m deep, 3-20 %): all were early. This entry used to call v0.2.0 "biased late, three times over";
    the net effect on a corridor run is not known.
    **v0.7.0, which has not been run on the corridor.** Gap 74 and the splitting error are gone since v0.3.0. Channels
    that cross the grid run at 0.93 of their speed or more between high banks, but slow between low ones and in V-shaped valleys (gap 109): late. **Flow over level ground broken by
    short drops arrives early: 7 to 46 % at 60 m cells and 4 to 22 % at 30 m, on seven beds with drops
    of 4 to 100 m and four places of the grid** (gap 84; corrected 2026-12-31, gap 211). It is largest for the highest drops and depends on where the grid falls. A drainage fill
    leaves such ground. An earlier version of this entry gave flow over a lip as late; that was the
    wrong sign. The net effect is not known here either.
44. **Single-phase physics.** Ice fraction enters only through mixture density. The solver
    cannot produce a fluid-rich front running ahead of a solid-rich body, a mechanism proposed for
    the long fast runout of real rock-ice cascades, and it takes mobility as an input (`mu`) instead of
    predicting it. This limit is real, but it is not the reason the frozen ensemble stops short
    (gaps 40 and 74).
45. **`erodible_depth` is a parametric mantle, not a measurement.** 5 m maximum, tapered above
    35° slope. No sediment-thickness survey exists for this corridor.
46. **The sub-60 m gorge is unresolved.** The Bhote Koshi gorge is under 60 m wide in places, so
    it spans fewer than two cells at 30 m. Superelevation, run-up and channel blocking are not
    represented, and the damming numbers are order-of-magnitude indicators.
47. **The damming index is not a probability.** A deposit-to-channel-depth ratio through a
    logistic whose midpoint and scale were chosen, not estimated. No landslide-dam inventory
    exists for this corridor.

    **Three inputs were wrong until 2026-12-24.** Channel depth was the river's own descent over
    the 1.5 km upstream, so a bare slope with no channel at all scored up to 450 m; it is now the
    height of the lower bank, measured across the valley. Lake volume assumed a 1 % bed slope on
    reaches of 1–31 %; it is now the actual bed filled to the crest. The breach peak used
    `0.0026 (V H)^0.79`, which matches no published regression; it is now Costa's (1985) relation
    for landslide dams, published with its 90 % prediction interval, about a factor of ten either
    side. At km 7.9 the peak went from 352,244 m³/s to **at least** 8,700 (range at least 810 to
    at least 95,000): the lake there reaches the edge of the modelled corridor, so its volume is a
    lower bound, and so are the peak, both ends of its range and the drain times. The seven central
    peaks fell by factors of 2 to 40. The old report is kept in `reports/runout/superseded/`.

    Costa offers that equation for reconstructing past peaks. Where lives are at risk he recommends
    envelope curves, and the top of the interval lies above his constructed-dam envelope at all
    seven sites. The report prints the envelope beside each peak.

    Still open: `reports/runout/CASCADE_V0.md` **rests on deposits from the uncorrected v0.2.0
    solver** and on the seven sites the old rule chose, because the member profiles are not in
    this repository. Channel depth depends on how far out a bank is looked for: at 600 m instead
    of 150 m the indices fall by a factor of 4 to 12.

    **No forecast carries a damming number at present.** `RunoutSurrogate` has no valley geometry
    to give the damming rules, so `CascadeForecast.damming` is always `null` and CAP says
    `serac:damming = null`. That means "not assessed", not "no damming expected", and the
    forecast's assumptions say so.
48. **The corridor `(x, y) → (s, n)` frame is invalid outside 38.8 % of the buffer mask at
    30 m.** That set is published as `CorridorTerrain.frame_valid` rather than averaged in;
    chainage binning needs only `s` and is unaffected, but any future use of `n` must respect
    it.
    **Closed 2026-12-31.** The offset `n` is in use, by the bed repair, the barrier rule and the bed checks, and only as the distance to the river line.
    That is right in and outside the set: within 0.6 m on a 30 m lattice over the whole buffer. (A commit message says "on every cell, to 0.17 m"; that was a sample of 4,000 points.)
    Only the way back to the map is not unique. `tests/unit/models/test_runout_corridor.py` checks the distance, and fails if code outside `corridor.py` takes the way back.
    The docstring in `corridor.py` still says that only `s` is used. That file belongs to what the launch plan freezes, so it was left alone.

### M5 — avoided loss and alerting

49. **No damage or cost input was measured on this corridor, and most have no source.** Since
    2026-12-24 the settlement curve is a published one (Papathoma-Köhle et al. 2012, fitted to a
    1987 debris flow in South Tyrol) and the hydropower value range is bounded by two published
    per-megawatt costs. Applying either here is still an assumption. The other four damage
    functions and every warning-benefit share have no source. 26 assumptions are printed with every
    `underwriting-check` run. The monetary outputs are what the stated parameters imply; they
    are not a loss estimate.
50. **The avoided-loss table costs 0 of 14 Lhende assets.** 10 sit at transects no ensemble
    member reaches; 4 sit at `rasuwagadhi-gyirong`, which 45 of 230 members reach, but the
    committed artifacts record arrival times and not stages, so there is no depth to put into a
    damage function. All 14 are reported `undetermined`, **never zero**. With a depth at every
    transect five could be costed: Rasuwagadhi, Chilime, Upper Trishuli 3A, 3B and Upper Trishuli-1.
    The two Sanjen plants have a value and no transect, and seven assets have no value.
51. **Half of the assets have no value, and populations are resident ranges only.** Since 2026-12-30
    seven plants carry a published cost (`docs/ASSET_VALUES.md`). Trishuli, Devighat, the border post,
    the Miteri bridge and the three settlements have none that qualifies. Since 2026-12-24 `timure`, `syabrubesi` and `betrawati`
    carry sourced ranges with no `best`, and nothing was found for travellers, traders or workers.
    Lives-in-warned-zone is therefore still always `null`.
52. **Both end-to-end replays stop at detection, and no CAP message was produced.** The
    committed fixtures carry 2 receivers against the detector's 3-station minimum, so no window
    is ever scored on a fresh clone; and both events would stop again at M2's refusal even with
    the full receiver set. **No end-to-end latency has been measured**, and the 187.6 s
    (Langtang) / 217.1 s (Chamoli) figures in the reports are counterfactuals built from M1's
    theoretical floor and other stages' timings, never delivered lead times.
53. **The CAP signature proves bytes, not identity.** No certificate chain, no revocation, no
    trust store. A recipient who treats a valid signature as authorisation is mistaken. serac is
    not a warning authority in any jurisdiction and has no dissemination path.
54. **Totals are comonotonic**, summing interval endpoints with endpoints. That is the widest
    honest bound for parameters that move together; it is not a convolution of independent
    uncertainties and must not be read as a loss distribution. Until 2026-12-24 the *avoided*
    loss broke this rule: it subtracted opposite ends of the baseline and warned intervals, so a
    warning with no lead time was credited with up to 98.8 of a 100 million bridge. It is now the
    baseline loss times the avoidable share, and exactly zero without lead time. No published
    figure was affected, because 0 of 14 assets have ever been costed (gap 50).
    **Closed 2027-01-01 as to what a total says.** Adding ends to ends holds the true total if every
    asset's range holds its loss. The ranges are percentile intervals and assumptions, so a total has
    no stated chance, and the sentence above that it is the widest honest bound was wrong. The output
    says this now (`serac.cascade.compute`, with a derivation). The arithmetic is unchanged.
55. **`validate-e2e` passes while the chain produces nothing.** An early stop is the outcome to
    record rather than a harness failure. The suite's own warnings say so, and so does
    `reports/MODEL_CARD_cascade.md`; a green gate here is not a working system.

### Streaming, infrastructure and process

56. **Both lanes still default to `DetectorStub`.** `serac replay` and, since 2026-09-10,
    `serac stream run detector` can run the trained model with `--detector discriminator`, but `stub`
    is the default in both, and `validate-stream`'s 33 checks are checks on the stub. On the Chamoli
    fixture the trained model emits **0 detections against the stub's 4**, because two receivers are
    available and it needs three. Selectable is not retired. Given gap 86, the trained model should not
    be made the default.
57. **The detector stub is not a detector.** Run again on 2026-12-24 on both real fixtures
    (`src/serac/streaming/golden.py`). On Chamoli it fires in the first window it can score, on
    background noise before the event (`NK.KKN..BHZ` ratio 233 and `IC.LSA.00.BHZ` ratio 2056, against a
    threshold of 10, window ending 2021-02-07T04:49:59Z). On Langtang the first windows give ratios of
    0.06 and 1.6, and it first fires at 02:52:54Z on `NK.KKN..BHZ` (ratio 23), 45 s after origin. This
    entry used to say that it fires on noise in both. Firing after the origin on one record is not
    evidence that it detects anything. The threshold was deliberately not tuned.
58. ~~**No live SeedLink stream has ever reached this code.**~~ Fixed 2026-12-31, and the cause was a fault of serac: **its client could not connect to any server.**
    ObsPy 1.5.1 compares its connect time limit with a number, and serac left the limit unset. All tests used a fake client, and the online test skipped, which looked like a server that does not answer.
    `src/serac/adapters/seismic/seedlink.py` now sets the limit while connecting only. The client then received records of `GE.KBS.00.BHZ` from `geofon.gfz.de:18000` in two short trials, one and three of them, and they were not kept. What that does not show is gap 193.
59. **Redis Streams hardly tested against a live server.** Partly closed 2027-01-01: the three
    `redis`-marked tests passed on a Redis 8.10.3 on one Mac, among them a whole chain for some seconds.
    On 2027-01-02 a trial of over three hours ran on it, and it was stopped, killed, emptied, filled and
    frozen (`docs/CHAIN_REHEARSAL.md`), all on the same Mac.
    Everything else about `RedisStreamsBus` is unit-tested with fakeredis only. That includes the crash recovery and
    dead-lettering added on 2026-12-24 (ADR-0007): before it, a stage killed mid-batch never got
    the rest of the batch back. Messages in `<topic>.dead` wait for an operator; nothing reads
    them automatically. Messages trimmed before a stage read them are counted and reported but
    cannot be recovered, and that count relies on stream counters that only fakeredis has supplied
    so far. Each loss is counted once per process; a restart reports a gap that is still open again,
    and the count can be too high when more is lost before the stage has caught up. Two live
    processes need different `--consumer` names, and nothing notices when they share one. A dead
    letter carries the last error only when the process that gave up on the message also saw it fail.
60. **Docker Compose has never been run.** This entry previously read "no Docker is installed
    on the dev machine"; that stopped being true on 2026-09-04, when the deployment image was
    built and run there (Docker Engine 29.7.2). `compose.yaml` itself has still never been
    brought up, so the Redis service, its healthcheck and its volume are all unverified and
    `RedisStreamsBus` remains fakeredis-only (gap 59).
61. **No job manifest has ever been executed.** Every `estimated_core_hours` figure is an
    estimate with a stated basis. The README's table now lists all seven manifests, and
    `tests/unit/test_job_manifests.py` fails if one is added without being listed, if a cost
    figure carries no basis, or if a manifest claims to have been executed. Since gap 69 the
    same test also resolves every manifest's argv against the installed CLI, so "never
    executed" no longer implies "never checked": the commands are known to parse, and what is
    unknown is what they cost and produce when run.
62. ~~**`SourceRef` exists twice**~~ — `domain/common.py` for the event library and
    `models/lfh/references.py` for the force-history references. The LFH copy carries extra
    resolution provenance, so they are not redundant, but the duplication let a review fix land
    on one copy and silently miss the other.
    `tests/contract/test_source_ref_copies_agree.py` fails loudly on divergence.
    **Closed 2026-12-31:** URL, DOI, year, checksum and the peer-review flag have one definition, in `src/serac/domain/common.py`, that both classes use, and the test checks it.
    The classes stay apart, because one of them is part of a published contract. They still differ in `id`, `kind`, `authors` and `content_type`. No contract changed.
63. ~~**`make underwriting-check`'s help string is stale.**~~ Fixed: the Makefile, `README.md`
    and `CLAUDE.md` now describe what the target does (the Lhende avoided-loss computation,
    exit 0) rather than the Prompt 1 stub it replaced.
64. **`reports/validation/latest.json` is stale**, because `validate-serac` reaches no stamp
    while a required suite reports an unmet criterion. It records `0b70091` and seven suites.
    Do not read it as current; the per-suite reports in `reports/validation/` are.
65. **No GitHub issues have been opened.** `TODO`s reference entries in this list. (Until 2026-12-24
    this said that none could be opened without `gh auth login`; the GitHub tool is signed in on the
    machine that wrote this.)
66. ~~**Running the gates dirties the tree, and `make promote` requires a clean one.**~~ Fixed
    2026-09-10: `validate-e2e` replays into an untracked folder and compares the committed
    `reports/e2e/*` with what it just ran. See the Deferred section above.
67. **The one promotion record on disk names no approver.**
    `reports/promotion/71f3426c0d2316448647e4b9233c10fbed08dc5a.json` was written on
    2026-09-03, before `promote` required `PROMOTE_APPROVED_BY`, so it has no `approved_by`
    field. It is left exactly as written: filling one in now would be inventing a fact about
    who approved that tree. `PromotionRecord` requires the field, so this is the last record
    that can ever lack one, and any reader of that file should treat its promotion as
    unattributed rather than as approved by anybody in particular.
68. **The deployment image has never been published, and has been built for one
    architecture.** Until 2026-09-04 the tree had no `Dockerfile` at all: CLAUDE.md
    non-negotiable 5, ADR-0014 and `docs/ARCHITECTURE.md` all named a plain Docker image as the
    deployment unit, `infra/docker/README.md` said the `Dockerfile` was "not part of Prompt 1",
    and three Prompt 2 manifests named `ghcr.io/dizzy1900/serac:0.1.0`, one of them annotated
    "built from infra/docker/Dockerfile" — a tag nobody had pushed, built from a file that did
    not exist. `infra/docker/Dockerfile` now exists and was built and exercised (see the build
    record in `infra/docker/README.md`): `serac --version` reports `serac 0.1.0` inside the
    container, and `schema export --check` in the container reproduced all 22 contracts
    committed at that time (there are 23 now, and the image has not been rebuilt). What is still **not** true, and is what this entry is about:

    * **Nothing has been pushed to any registry.** No job manifest can be submitted without an
      operator building and tagging the image first. The manifests therefore name the
      unresolvable placeholder `<registry>/serac:<git-sha>` rather than a tag that would fail
      with `manifest unknown`.
    * **Only `linux/arm64` was built.** Every `aws:` annotation in `infra/jobs/` assumes amd64,
      and the arm64 build already had to compile `obspy` from its sdist for want of a wheel; an
      amd64 build has never been attempted.
    * **The ML variant has not been built.** The two GPU manifests want the image with
      `--extra ml --extra surrogate`; only the base image exists, and no GPU host has run it.

    `tests/unit/test_deployment_image.py` fails if the `Dockerfile` disappears, if it installs
    anything outside `uv sync --frozen`, if the entrypoint stops being `serac`, if a manifest
    names a resolvable image reference without `image_published:` provenance beside it, or if
    any `infra/` file points at a repository path that does not exist.
69. ~~**Two job manifests named CLI flags that never existed.**~~ Fixed 2026-09-04.
    `hyp3-insar-batch.yaml` told an operator to run `serac ingest hyp3 --watch --confirm-bytes
    N` and `s1-stack.yaml` to run `serac ingest s1 --product GRD --confirm-bytes N`, and both
    repeated the same argv in their `aws.batch_job_definition` sketches. The CLI has never had
    `--watch`, `--product` or `--confirm-bytes`, and neither command carried `--yes`, so all
    four would have exited non-zero on start; `s1-stack.yaml` also passed `--relative-orbit ""`
    to an integer option, and `runout-ensemble-10k.yaml` passed `--workers "$(NPROC)"`, which
    the exec-form `ENTRYPOINT ["serac"]` never expands. Both EO files opened with `# NOTE: the
    CLI flags below are PROPOSED; reconcile with serac ingest when the adapters land`; the
    adapters landed in Prompt 1 and the note stayed. The commands are now the real ones, the
    notes are gone, and `tests/unit/test_job_manifests.py` resolves every `command` and
    `followup_command` in every manifest against the installed CLI — sub-command, flags and
    the manifest's own parameter values — requires the `aws:` sketch to be that same argv with
    `${param}` written `Ref::param`, rejects a substitution no shell is there to expand, and
    requires an ingest job to carry exactly one of `--dry-run`/`--yes`. The manifests remain
    unexecuted (gap 61): this establishes that they would start, not that they would finish.

    Two consequences of the real CLI are now written into the manifests rather than papered
    over by the invented flag. `--confirm-bytes` was standing in for a non-interactive way past
    the 5 GiB ask-first gate; there is none, and adding one would weaken non-negotiable 7. So
    `s1-stack.yaml` records that a task must be sharded until its estimate is under the gate or
    be run with a stdin attached, and `hyp3-insar-batch.yaml` records that HyP3 publishes no
    product size before a job completes — the plan's estimate is `null`, the gate therefore
    asks on **every** run, and only its `followup_command` (`--poll`, which submits nothing and
    downloads jobs already confirmed at submission) can run unattended.
70. ~~**`docs/DATA_SOURCES.md` described a tree that had moved on.**~~ Fixed 2026-09-04. Four
    ledger sources had no section at all — `iris_syngine` (419 rows), `esec_spud` (6),
    `rgi_glaciers` (11) and `simulation_output` (1,591) — as did the burst-InSAR adapter behind
    3,619 fetched `hyp3_insar` rows, and `vendored_schema`. Two of the five FDSN data centres
    serac fetched from (RESIF, INGV) and a third that appears only in the ledger (ORFEUS) were
    absent from the FDSN heading, which named EarthScope and GEOFON only. Nine cells still
    tagged modules and fixtures "(planned)" that had been committed for weeks — the FDSN,
    SeedLink, ComCat, Overpass and `sources fetch` adapters, and the DEM, seismic, ComCat and
    Overpass fixtures. Two sentences said `h5py` was absent from the locked environment while
    `h5py` 3.16.0 was installed (gap 13 had already been corrected and the data-source document
    had not). One cell said "no real HyP3 product in the tree" beside 3,102 retained AOI crops,
    and the Sentinel-1 cell explained the synthetic cube layers by "until someone fetches"
    rather than by gap 11, which is the real reason.

    The document is now checked rather than trusted. `tests/unit/test_data_sources_doc.py`
    fails if a `source` or an `adapter` value that has written a ledger row has no section, if
    `DataSource` and the documented `Ledger source` rows differ in either direction, if a host
    serac fetched bytes from is not named, if a module under `adapters/eo`, `adapters/seismic`
    or `adapters/hydro` is neither documented nor listed as reading no source, if a repository
    path cited there does not exist, if something already in the tree is still tagged as future
    work, or if a claim that the environment lacks a package names one that imports. Every one
    of the failures above is caught by one of those nine checks. What the test cannot check is
    whether prose is *true* — only whether it is consistent with the ledger and the tree.
71. ~~**The `SLC-BURST` listing cache is written under `data/` with no ledger row.**~~
    `src/serac/adapters/eo/asf_bursts.py` writes
    `data/interim/watch/bursts/<aoi>_<start>_<end>.json` and appends no `ManifestEntry`, while
    CLAUDE.md's fixture policy says nothing may be written under `data/` without one. Its
    docstring claimed the listings were ledgered; that sentence was wrong and has been
    corrected rather than the ledger backfilled, because the listing is the input to the frozen
    M3 track-selection rule and a row written now would carry a retrieval time and a checksum
    for bytes fetched on 2026-09-03. Found while reconciling `docs/DATA_SOURCES.md` against the
    ledger (gap 70). The listing files themselves are not in git, and nothing else holds them (gap 10).
    **Closed 2026-12-31 for every new listing:** `serac watch select-track --online` appends a row with the checksum. The listings of 2026-09-03 keep none, for the reason above. Other files of the slope watch have none either (gap 192).
72. ~~**`docs/ARCHITECTURE.md` described the tree of the previous prompt.**~~ Fixed 2026-09-04.
    Dated 2026-09-03 and never revised when M1–M5 merged, it said the LFH inversion and the
    cascade surrogate were `planned (P2)` with their "module path decided in Prompt 2" while
    `src/serac/models/lfh/`, `src/serac/models/runout/` and `src/serac/cascade/` were on `main`;
    that there were 18 contracts (22) and 6 validation suites (11); that `ForceHistory` was
    interfaces only with `status: not_implemented` and avoided loss would be "populated in P2",
    after M2 and M5 had populated both; that NetCDF-4 reads need `h5py`, "not in the lock",
    which ships `h5py` 3.16.0; that HyP3 had been "exercised with a fake HyP3 only" against
    4,136 real ledger rows and 517 jobs submitted to the live service; and that "Prompt 2 owns"
    a latency measurement Prompt 2 had made. Nine packages — `src/serac/models/` and its four
    component packages, `src/serac/cascade/`, `src/serac/alerting/`,
    `src/serac/adapters/alerting/`, `src/serac/adapters/tracking/` and
    `src/serac/pipelines/layers/` — had no row at all, and six CLI sub-apps were missing from
    the entrypoint's list.

    The document now carries a dated revision, a new section 3.4 for the five model components,
    a rewritten section 4.2 for the lane as it actually runs, and a section 4.3 that reports the
    detection latency then believed measured (210 s `sliding_180s`, 540 s `batch_600s`, against a 60 s
    budget and floors of 153 s and 573 s) instead of promising the measurement. Both latencies were
    withdrawn on 2026-12-24 (gaps 20, 86).

    The deeper failure was that gap 70's fix was written for one document. Three of its checks
    were never specific to `docs/DATA_SOURCES.md` — paths resolve, nothing already in the tree
    is tagged as future work, no claim that the environment lacks a package it imports — and
    `docs/ARCHITECTURE.md` drifted all three ways because nothing generic existed. Those three
    now live in `tests/unit/doc_claims.py` and run against **every** prose document from
    `tests/unit/test_docs_consistency.py`, which also fails if a new document appears under
    `docs/` and is not listed. ADRs and model cards are dated records and are checked for paths
    and absence claims but never for deferrals; this file is checked for paths only, because it
    quotes the wording of the claims it has corrected and a checker cannot tell a quoted mistake
    from a fresh one. On top of those, `tests/unit/test_architecture_doc.py` asserts that every
    package under `src/serac/` and every command on the `serac` app is named, that the stated
    contract and suite counts equal `contracts/` and `REQUIRED_SUITES`, that every `Status` cell
    carries a tag the document's own legend defines, that nothing the ledger shows has fetched
    real bytes is described as exercised against a fake, and that the latency figures match
    `reports/m1/latency_chamoli-2021.json`. Running the same checks over the rest of the tree
    also caught a CLAUDE.md path that pointed at src/validation/ rather than
    `src/serac/validation/`, README's "Models come later" and
    its `ADR-0001 … ADR-0015` range, and a README bullet still calling the detector "planned".
    What none of it checks is whether the prose is true — only whether it is consistent with the
    tree.

73. ~~**M4 compared against four transect timings the event record does not hold.**~~ Fixed
    2026-09-04. `src/serac/models/runout/langtang.py` held
    `PUBLIC_TIMINGS_MIN = {rasuwagadhi-gyirong: 7.5, syabrubesi: 13.5, betrawati: 45.0,
    galchhi: 30.0}` with a docstring saying the same figures carried `best: null` in
    `data/events/langtang-lhende-2026.json`, `reports/runout/langtang_sanity.md` called them
    "press-attributed figures", and Known gap 7 above said the four timings M4 compares against
    are press-derived ranges. The record holds **one** of them. Rasuwagadhi and Betrawati carry
    `arrival_time_min: null` with the record's own sentence — the figures circulate publicly
    without attribution and no retrieved source states them — Galchhi's 30 minutes is the window
    of a +9 m stage rise rather than an arrival, and 13.5 was a midpoint of a span the record
    does not carry either (it holds 13). Two unattributed numbers were being reported as
    provenanced observations, and the mismatch table quoted a distance from one of them.

    The literal is gone rather than corrected, because a literal cannot be checked against
    anything. `src/serac/models/runout/observed.py` derives every comparison target from the
    event record through `MassMovementEvent`: a transect becomes a target only where the record
    holds an `arrival_time_min` `Range`, the mismatch is the signed distance from the recorded
    `low`–`high` interval rather than from a midpoint nobody published, and a transect the
    record leaves `null` carries the record's reason into the report instead of a number. Two
    new gates in `validate-runout` keep it that way: `langtang_targets_come_from_the_event_record`
    re-derives the targets and fails on any bound or `source_ref` the record does not hold, and
    `langtang_sanity_md_renders_from_its_json` re-renders the write-up from its own artifact, so
    the prose cannot drift from the gated payload by hand. At the time that left one target
    (`syabrubesi`, 13 min) that no member reached. **Updated 2026-12-24:** the record now holds a
    sourced interval at all four transects, and the comparison has been regenerated against them
    (gap 7).

74. **Every committed M4 result comes from a solver that brakes flow in a narrow channel.** Found
    2026-12-24. **Fixed in the solver the same day (v0.3.0, then v0.4.0 to v0.7.0); the results are not re-run.**
    `serac-swe-voellmy` v0.2.0 applied its Rusanov viscosity to momentum on every open face, including
    the face between a wet cell and a dry, higher bank. No mass crossed, but momentum did, and the dry
    cell discarded it. It also scaled gravity by the cosine of the full bed slope, cross-channel part
    included, so cells beside a steep bank were driven too weakly. On a 60 m grid, 8 m deep on a 3 %
    slope, the flow in a straight channel ran at 0.10 of the analytic Voellmy speed at 60 m wide,
    0.14 at 120 m, 0.52 at 240 m and 0.83 at 600 m. In a second case (60 m wide, 10 m deep, 2 % slope) it
    ran at about 7 %, and at about 98 % with the sides closed by the domain mask. v0.3.0 and later
    give 0.998 at every width, and `test_narrow_channel_reaches_the_terminal_velocity[bank]`, a strict
    expected failure for v0.2.0, now passes. The second error alone brings a channel 120 m wide with
    150 m banks to 77 % of the analytic speed. It cancels in a channel one cell wide, so that test does
    not cover it, and on this corridor it moves arrivals by about 5 % at most.
    Three more defects were found the same day by a review of the first draft of v0.3.0, and all three
    were in v0.2.0: explicit friction stalled thin flow on 10-30 % slopes at 60-90 m cells; mass
    moved 21 to 70 % faster than the reported velocity on 3-20 % slopes; and **material that had
    stopped kept sliding downhill at zero reported speed**, 3.7 km in 30 min for a 5 m slab with
    friction above gravity, so the reach of a stopped member depends partly on when its run ended. The
    cause of the last is that the mass viscosity acted on the free surface: a layer at rest crept
    downhill at about 1 m/s for 1 m of depth on a 1 % slope at 60 m.
    The errors oppose each other and neither the size nor the sign of the change in reach is known.
    Affected: the 230-member ensemble, the surrogate trained on it, the convergence study, the damming
    report, the Langtang comparison, and the committed e2e record's runout prior. All of them stay
    readable and name v0.2.0; `validate-runout` is red until an ensemble for the current solver exists,
    and until then the 10,000-member job is a no-go. The v0.2.0 verification had no case with banks,
    which is why it passed. The study of the effect on the corridor is
    `reports/runout_range/REPORT.md`; the decisions are ADR-0024 and ADR-0022.
75. **Two different requests are ledgered under one DEM path.** Found 2026-12-24. The GLO-30
    adapter's path named the AOI but not the buffer. On 2026-09-03 the runout lane fetched the
    Lhende crop with a 1,000 m buffer (`c00e9032…`, the DEM of the frozen ensemble) and the slope
    watch fetched it 106 s later with a 2,000 m buffer (`6d3bdb40…`). Both rows give the same path,
    so `validate-ingest` failed whenever the ensemble's version was the one on disk.
    **Fixed in the check:** a DVC-tracked file must match the newest row of one of the requests, and
    `ingest.paths_shared_by_requests` warns and names which. A repeat of the same request, a row
    that records no request and any committed file are still held to the newest row alone.
    **Fixed at the cause 2026-12-24:** new crops carry the buffer in their product id and path
    (`glo30_crop_<aoi>_b1000`). The two old rows stand, so the warning stays. The runout lane chooses
    its DEM in one place, `find_corridor_dem`, by the frozen ensemble's checksum and never by size or
    age, and the feature cube's DEM layer cites the row whose checksum matches the file.
    Only the Lhende corridor has a default. For another area the runout commands now stop and list its
    ledgered crops, and `--dem-sha256` or `--dem` chooses one. The largest crop used to be taken
    without comment: at 90 m the committed Chamoli fixture covers 2,156 of 12,691 corridor cells and the
    Blatten one 1,963 of 7,013. The terrain summary now counts the cells left out, as
    `corridor_cells_without_dem`.
    **Closed 2026-12-31:** the path also holds a hash of the pixels that are read, so two boxes no longer share it. The slope watch takes the crop its slope units were cut from, by checksum
    (`REGISTERED_DEM_SHA256` in `src/serac/models/watch/raster.py`), and stops if it is not on disk. In an area without a registered crop it took the largest; with more than one it now stops and lists them.
76. **Three ledger rows carry download links that have expired.** Found 2026-12-24. `serac sources
    fetch` records the address a download redirects to. For the ICIMOD synthesis and the two
    EMSR927 products that was a signed storage link, valid for an hour at most. The event record and the
    AOI now give the publishers' own addresses, which served the same bytes on 2026-12-24, and a test
    rejects signed links there. The ledger rows are append-only and were not changed: use
    `params.requested_url` in them. **The command no longer records such a link (2026-12-31):** it takes the address that was asked for, and refuses a signed one.
77. **What a cascade alert says rests on assumptions, and nobody outside serac has read one.**
    Found 2026-12-24 by an adversarial review; the rules now in force are ADR-0020. These are
    assumed: a place stays in force for 1 h after its arrival window closes, 30 min are allowed for
    getting clear of the river, the stage thresholds behind severity are round numbers, a message
    that says `Evacuate` is at least `Severe`, a dam below a probability of 0.01 is not announced
    as a hazard, and clocks may differ by 2 min.
    **Still open:** (a) nothing in the streaming lane sends an `Update` or a `Cancel`; an operator
    has to run `serac alerting cap --supersedes` or `serac alerting cancel`. (b) No model says when
    a landslide dam would breach, so its surge block has no time. (c) The surrogate gives no
    inundation footprint, and an `Actual` alert is refused without one. (d) Times are UTC and places
    are serac ids: no AOI record holds a time zone or local names. (e) Text is English only.
    (f) Software that shows only the first `info` block loses the surge warning when it expires.
    (g) A surge block has severity `Unknown`, because no surge stage is modelled, so a filter that
    passes only `Extreme` and `Severe` drops it, however probable the dam. (h) The streaming lane
    carries no forecasts yet: `CascadeForecast` is not registered with the message bus. The rules the
    CAP stage has for one are tested but unused. It refuses a v2 runout forecast (ADR-0019, "The lock"). Once it does, a forecast handled more than 30 s late
    would go out with a new identifier, so a recipient of a first copy would hold two stand-alone
    alerts, and within those 30 s the stated lead time could be up to 30 s too long. (i) Nothing checks that an `Update` concerns the same valley as the alert it
    replaces. (j) An unsigned `Test` or `Exercise` can be withdrawn on its sender name alone, which
    anyone can write. That includes a real `Actual` whose signature was removed and whose status was
    edited to `Test`: the Cancel that results is itself `Test` and `Private`, but it names the real
    alert. (k) The signature check trusts one configured key; see gap 53. (l) `delivered`
    from the HTTP sink means that the endpoint answered with a 2xx status, not that anybody was
    warned. A redirect is not followed and counts as not delivered. A request that timed out may still
    have arrived. (m) Withdrawing or replacing an alert needs the exact file that was sent. The CLI
    stores a copy before it transmits, but nothing backs that folder up: if it is lost, the alert
    can only be withdrawn with a copy from a recipient.
78. **Range bounds are checked for some quantities only.** Found 2026-12-24. Probabilities,
    fractions, volumes at source, runout, velocity and counts of people are now bounded, in the
    models and in the exported schemas. **Still open:** stages, discharges, dam dimensions and lake
    volumes may be negative, because the surrogate's lower quantiles have not been shown to stay
    above zero and refusing the forecast would be worse. Arrival times have no upper bound: one too
    far away to be a date is refused when an alert is built, but a merely absurd one gives an alert
    that expires centuries from now. The schemas do not check that the unit
    inside `estimates[]` matches the field, and `ExposedAsset` ranges carry no unit rule at all.
    **Closed 2027-01-01.** Depths, discharges, dam heights and lake volumes are refused below zero;
    arrivals and lead times are refused past 360 minutes, the length of the longest simulation;
    the schemas say the same and hold an estimate to the unit of its field; `ExposedAsset` ranges
    carry units (`tests/contract/test_bounds.py`). No forecast is clipped: the retired surrogate
    gives no stage where a quantile of it is below zero, and says so. The one time left without an
    upper limit is the time until a dam breaks (gap 287).
79. **A green gate is only as good as the reports and lists behind it.** Found 2026-12-24 by an
    adversarial review. A required check now counts only when it was reported at a severity that can
    fail its suite, and `promote` works the stamp out again from the reports. **Still open:**
    (a) Nothing tells a report a suite wrote from one typed by hand. (b) A report records the commit
    it ran at, not whether the tree was clean then; only the stamp records that. (c) The rule against
    predicted failure dates reads names. Every field of every contract and watch report has to be on
    a reviewed list (`src/serac/validation/reviewed_names.py`), but a date written into the value of
    a permitted field, or in plain words in a write-up, is not seen. It covers `contracts/`, `reports/watch/` and the
    watch model card only: such a field in any other report passes. (d) Those lists were made by the
    Claude Code session that wrote the rule, and no person has checked them.
    (e) The AOI suite requires that transects and exposed assets are not empty, not that they are
    complete: a file cut down to one asset still passes.
80. **The M3 backtest is not causal end to end, even with the fixes of gap 31.** The scoring and the
    coherence mask use only the past, and tests check both by truncating the inputs. The
    displacements come from one MintPy inversion of the whole archive, MintPy's troposphere and
    ramp fits use a mask from it, and the reference point is chosen with it. Closing this needs one
    inversion per monthly step, 56 at Chamoli and 122 at Langtang, and no new data.
81. **The cube's `s2_ndsi_t` was wrong for CDSE scenes, and `s1_los_velocity_t` was documented with
    the wrong sign.** Fixed 2026-12-24. CDSE files keep the −0.1 reflectance offset that Earth Search
    removes, and leaving it in cut the median NDSI of a real snow scene from 0.66 to 0.38; no CDSE
    scene had been fetched. HyP3's `los_disp` is positive **towards** the satellite; the layer said
    away, and its values are unchanged. Cubes built before this carry the old text.
82. **M2's Green's functions are damaged by their own filter.** Found 2026-12-24; present in
    the default 0.1.0 and the opt-in 0.2.1 and 0.3.0. **Repaired in the opt-in 0.4.0, which was not
    accepted (gap 100), so the gap stays open.** The two-way band-pass is run on
    responses that start at t = 0. What it spreads to earlier times is dropped, and its edge handling distorts the start of what is kept. The records,
    which start 120 s earlier, are not cut this way. On noise-free synthetics at the station distances
    of the three events 0.1.0 computes, peak force came back at 0.94–0.97 of the truth for a 40 s force,
    0.81–0.88 for 90 s and 0.45–0.53 for 150 s. The peak forces, masses and bearings for Bingham
    Canyon, Taan Fiord and Lamplugh are therefore unreliable, by an unknown amount, and so are
    those the opt-in versions compute, Blatten under 0.2.1 included. The synthetic
    round-trip test misses this: its data come from the same kernels. The fits on which Chamoli and
    Blatten are refused used these kernels too; whether that decided either refusal is untested.
    `test_the_true_force_explains_noise_free_data` in `tests/unit/models/lfh/test_kernel_filter.py` is a
    strict expected failure for the default and passes for 0.4.0. The scripts behind the synthetic figures above are
    not in the repository; that test and `scripts/diagnose_lfh_kernel_filter.py` show the same fault.
    Padding the responses with zeros before filtering repairs both faults on synthetics. It is **not
    applied to the default**: it is sealed, and with repaired kernels and recorded noise the
    present regularisation overshoots a known 2 × 10¹¹ N force, by 1.15 to 2.5 times for a 90 s force.
    Kernel and regularisation have to be chosen together, under a new pre-registration. Results from
    padded kernels on recorded events are not corrections. Evidence:
    `reports/m2/v0.3.0/README.md`.
    **(a) Config 0.3.0 was built, tested and not accepted.** It was pre-registered with a noise gate,
    new weights and five refusal tests. Bingham Canyon, Taan Fiord and Lamplugh compute; none of 2,012
    noise windows and none of 191 earthquake windows does. It breaks two of its six pre-seal rules, so
    it is not sealed and its ten validation events were not inverted or scored. On the multiband inputs
    no mass median lies inside its published interval, and no rule tested that.
    **(b) Every config before 0.3.0 weights each channel by one over its trace RMS, so the quietest channels
    control the fit.** A near-dead or wrongly scaled channel can force a refusal. The 20× amplitude cut
    of 0.2.1 removes only the extreme case; there the horizontals of CN.YUK4, at 0.06–0.07 of the
    median, stay in and hold Taan Fiord down. Whether this also explains Langtang's refusal under 0.2.1 is untested.
    **(c) A second, separate fault:** `rotate_to_zne` turns the responses with the azimuth at the source,
    where it needs the wave's direction of arrival at the station. At Langtang's stations the two differ
    by 3 to 8 degrees, which moves a synthetic peak force by a few per cent at most. Only 0.4.0 repairs
    it, and it is not why Langtang is refused. Gap 91 has the measurements.
83. **The corridor bed drains across corners, and it has false basins.** `priority_flood_fill` in
    `src/serac/models/runout/terrain.py` drains the bed through eight neighbours. Up to v0.3.0 the
    solver moved mass through four faces, so a valley floor one cell wide and diagonal was a dam.
    Measured 2026-12-24 (`reports/runout/connectivity.json`): 423, 640 and 1,113 cells at 90, 60 and
    30 m drain only across a corner, over sills up to 65, 44 and 28 m high. By way of faces alone,
    98, 98 and 95 % of the corridor lies behind a sill of more than 1 m. Removing them all takes
    555, 853 and 1,528 cuts. Since v0.4.0 the solver passes water across such corners itself, at 1.00 to 1.03 of the
    analytic front speed on test channels. `build_terrain(connectivity="carve")` makes the cuts; it
    is for comparison. A corner between two higher cells can also be a low point of a ridge. The
    solver keeps such a corner shut where the ground above it drains through a face: 160, 273 and 824
    of them at 90, 60 and 30 m. The rule can also shut a valley's own corner, on a filled bed too,
    where a side branch only millimetres lower leaves beside it: the front is then 6 to 36 % late.
    **Two things are open.** Two reviews of the first draft of the links found that they lowered
    oblique dams. That is fixed. A third found that climbing through a link cost nothing, also fixed
    (ADR-0022), and the reviewer has re-checked it. And the fill itself turns false basins into
    flats where friction stops a flow, the deepest raised by 410 to 422 m. The conditioned beds of gaps
    95 to 99 are the attempt to repair that; none passes its rules, and **a corridor re-run cannot be
    interpreted before it is settled.**
84. **v0.7.0 misses 38 of its verification cases.** Each is a strict expected failure with its measured
    size in the `UNMET` list of `tests/unit/models/test_runout_solver_acceptance.py` (30) or
    `test_runout_solver_channels.py` (6). v0.6.0 missed 41: seven of those are now met, one case it met is
    missed, and one of the new tests is missed (ADR-0030). Two of the 38 were added on 2026-12-31, in a third file (gap 212).
    What each does to an arrival time, or why that cannot be said, is in `reports/runout/ARRIVAL_EFFECTS.md` (gap 107).
    (a) **Flow over level ground broken by short drops arrives early**: 7 to 46 % at 60 m cells and 4 to 22 % at 30 m, on seven beds
    with drops of 4 to 100 m and the grid at four places on each, against an independent scheme at 3.75 m cells
    (`reports/runout/grid_convergence_v0.7.0.json`). v0.6.0 gives the same. At 30 m four of the seven beds are within 10 % at every place, at 15 m all,
    and at 5 m every bed is within 1.1 %. Where the grid falls on the bed moves the error by up to 16 points. At the one place that was measured first it is 9 to 36 % and
    4 to 9 % (`independent_1d_v0.7.0.json`, against that scheme at 7.5 m); at 30 m that is a good place for the highest drops, so do not quote it alone. v0.5.0 was 14 to 42 % and 7 to 13 % early there.
    Five cases are missed, all at 60 m, with a 10 % bound. Their recorded references are v0.4.0's fine-grid answers. At the place of the grid that each test uses they are 2 to 4 % earlier than the independent scheme with a wall
    at 7.5 m on four beds, and 8 to 9 % on the three with the highest drops (506.7, 570.6 and 951.8 s, worked out on 2026-12-31 with the grid moved by 45 m, in no record). So a case that is met may still be more than 10 % early.
    Up to 2026-12-31 this entry gave 7 to 51 % and 6 to 30 %, and 9 to 43 % and 6 to 19 %, against a reference that was late (gap 211, `reports/runout/DROP_REFERENCE.md`).
    (b) **A dam comes out too low at 60 m cells**: one 30 m high with 1:2 flanks holds 16 to 24 m,
    depending on its angle and its place on the grid, against a bound of 24 m (three cases). At 30 m
    cells it holds 24 to 28 m. Overtopping and barrier-lake levels must not be read off 60 m runs.
    (c) A wall one cell thick that runs diagonally leaks 24 % in 10 min.
    **Energy at a cliff** in channels that cross the grid no longer rises, except in one flow: 5 m at 30 m/s over 150 m, in a one-cell channel that steps
    up a row every six columns, gains 2.7 % of what falls at 15 m cells against 2 %. v0.6.0 gives 4.0 % there (gap 108).
    (d) A front in a channel 240 m wide at 45° is 0.2, 1.6 and 1.1 % off at 60, 30 and 15 m cells, and may grow by one point at each
    halving. **v0.6.0 met this case** (1.2, 1.6, 1.3 %). The channels at small angles, which it missed, are met (gap 109 has where the fault is left).
    (e) A one-cell channel carved through faces in a mixed pattern runs its front at 0.8996 and 0.89,
    against 10 % (v0.6.0: 0.74 and 0.79). This concerns `carve` mode only.
    (f) **Discharge over a sill** is 0.83, 0.83, 0.82 and 0.82 of the critical-flow value at 20, 10, 5 and
    2.5 m cells against 15 %, and falls as the grid is refined (five cases). v0.4.0 met it at 20 and 10 m.
    (g) **Run-up depends on the cell size**: the tip on a 10 % slope gets to 73 m at 60 m cells and 81 m at
    15 m, against 10 %. In v0.4.0 it hardly moved. Up a diagonal channel on the same slope the centre of
    mass rises 0.86 of its velocity head, against 10 %.
    (h) A slow slug going 8 m up a 5 % slope is 0.82 m off at 15 m cells, against 0.75 m. Flow on top of a 20 m
    step taken in two 15 m cells is 5.13 % fast, against 5 %.
    (i) Where a flow has stopped at the foot of a slope, 1, 1 and 10 cells more than 0.5 m deep still move at 90, 60
    and 30 m while a film drains onto them. The deposit does not creep.
    (j) Climbing adds energy: 0.5 and 2.6 % on even slopes of 10 and 20 % at 60 m cells with
    `cos(theta) = 1`, and as shipped 4.2 % on a long ramp of 31 degrees and 11.8 % on one of 45. Most
    of the last two is in the equations, which lift water `u^2 / (2 g cos(theta))`.
    (k) A side branch holds up a filled diagonal valley: 7 % late for one of 3 cells, 39 % for 14.
    (l) Three errors do not fall at every refinement, as required. All are tiny: up to 0.2 % for the mass speed in subcritical flow (two cases) and below
    0.007 % for an oblique channel.
    (m) **Rounding can move depth by metres in single cells.** The slope of the depth is off beside a cell at exactly
    zero speed, and rounding can decide which cells those are. Where a surge meets still water in a corner of a
    30 % slope, 1e-12 m of noise in the bed changed depth by up to 4.5 m in one cell for a time, and 1 % of the
    volume (v0.4.0: 0.4 m and 0.6 %). A cell depth there must not be read off one run.
    (n) **A slab whose edge is steeper than friction holds** relaxes 90 m at 30 m cells, against a bound of 30 m (two
    cases). About 45 m is right, by both versions on finer cells.
    (o) Noise at a Froude number of 1 fades to 19 % where 10 % is specified. It does not grow. **At a CFL number
    of 0.9 noise on level flow does grow**; keep to 0.8 or less. The default is 0.45.
    **Found in review of v0.6.0, not tested:** a pile just above yield starts harder than in v0.5.0 (5.7 m/s against 0.46 for a
    cone at 1.001 of yield, 60 m cells), and a disturbed pile near yield loses more of itself (0.88 % against 0.24 %).
    Both stay local and are gone well above yield (ADR-0026). At a dry front on exactly level ground the same noise moves depth at the edge
    by up to 0.8 m and the arrival in single cells by 3 to 8 s. v0.4.0 does this too, through the corner links.
    Filled terrain has such flats. Energy still peaks 0.5 % above the start, without friction, where cells
    differ by up to 1,500 m in height.
    **Found on v0.4.0, not tested, and not measured again since:** flow that climbs an even slope through a
    winding one-cell channel gets less far than it should, because a bend is charged as a step. Without
    friction the lift was 0.27 to 0.79 of the velocity head where a straight channel gives 0.75 to 0.96;
    ADR-0022 has the cases. Separately, energy could rise for one time step (4.8 % in one case) when water
    starts off moving into walls. Flow about one cell wide changed its arrival by up to 40 % with where the
    channel falls on the grid (a reviewer's measurement).
    (a), (b), (d), (f) and (g) bear on arrival time and reach, and qualify any corridor re-run.
85. **There is no usable runout forecast.** The v0 surrogate had four defects: a lower depth bound of
    0 m everywhere, checkpoints written with a key that torch's strict loader refuses, an interval
    correction written along the wrong axis, and a default grid of 30 m that nothing had been scored
    at. The last three are fixed, the first cannot be without training again, and the surrogate is
    retired: `RunoutSurrogate.predict()` refuses a checkpoint of another solver unless overridden,
    and that is every checkpoint there is. `validate-runout` had seen none of it, because it read
    `gate_pass` flags out of the file it was judging. It now works from the numbers.
    Its replacement (ADR-0019) selects and ranks members of a stored ensemble. It is built and tested
    on synthetic members with known answers, and **has no ensemble to read**. `serac runout launch-v2`
    refuses to start one until twelve pre-registered conditions hold; `--check` lists them. Run on
    2026-12-27 on this tree, **2 of the 12 hold**: L7 (the priors say what is unsourced) and L10 (disk space). The others do not:
    - record, L1, L8: the launch record in section 10 of the plan is blank. The solver in the tree (v0.7.0) is new enough.
    - L2: of the 38 cases that the solver misses, 24 have a measured effect on arrival at 60 m cells
      (`reports/runout/arrival_effects_v0.7.0.json`, gap 107). **The other 14 have none and stay refused.** None is in the launch
      evidence yet, because that file does not exist. The four criteria on creep, mass, dry banks and the diagonal channel are unmet for the same reason.
    - L3, L4, L5: no pilot member has been run, so there is no entry point, no comparison with the compiled kernel and no timing.
    - L6 holds since 2026-12-31: the owner chose 10 to 200 million m³ (Q6, amendment 16), and the two public estimates outside it are named as left out.
    - L9: four questions wait for the owner. Three are in section 9 of the plan. The fourth came with amendment 11: may this
      bed carry the ensemble, given which rules of its own design it misses? The launcher refuses until the owner has written the answer.
      What is known of `lower-of-two` (gap 95), which meets both numbers of L11 (amendment 12 lists it). A second bed, `patch-breach`, does since 2026-12-31 (gap 239):
      it fails nine rules of its own at 60 m and R4a (flat steps) too at 30 m; it changes an idealised gentle valley that needs no change (R7a);
      counted from its own floor, after the false ground is taken away, it **fails the river limit at both grids** (R13b); and a variant that keeps
      the patched ground where SRTM agrees with GLO-30 fails L11 at 30 m, so the pass rests on AW3D30 being right where two others agree. The owner accepted the licence of that source on 2026-12-27.
      **L11 counts from the raw elevation model, so it does not see fill above ground that was first lowered.** It now says how deep the river was cut: on this bed up to 204 m at 60 m and 222 m at 30 m.
    - L11: measured on the bed in the tree. At 60 m, 85.6 million m³ of fill in basins at the corridor's edge and 67.3 m deepest in the river. At
      30 m, 76.3 million m³ and 78.5 m. The limits are 0.5 million m³ and 10 m. Since amendment 12 a bed is also refused if it leaves out
      any cell of the mapped corridor, or if the map in `data/aoi` is not the one the code names. The bed in the tree leaves out none at either grid.

    Still open: **the bed**, of which 85.6 of 117.4 million m³ of fill lies in side valleys cut off by the
    corridor's edge, with up to 67 m of fill in the river (60 m grid; condition L11 refuses it); the
    pilot, which compares the compiled solver with the array one on real members and times it; the 14 cases without a measured effect on arrival, for which no rule exists; the grid of the
    main block, which is 60 m, where the solver is 7 to 46 % early over drops; and the four owner decisions, of which three are answered in words (the volume range, the chance of arrival and the two old accuracy targets). The bed is open.
    The pre-registration was amended six times on 2026-12-24, twice on 2026-12-25, twice on 2026-12-26, three times on 2026-12-27, once on 2026-12-30 and three times on 2026-12-31,
    before any member had been run.
    Limits that will remain once it has run: every v2.0 forecast is `unqualified`; an interval is the
    simulator's spread and holds **no allowance for model error**, so its early bound is not a safe
    earliest time for a real flow. Solver v0.7.0 brings flow over level ground broken by short drops
    too early, and the net direction of its errors on this corridor is not known (gap 43). After an
    arrival is observed upstream, few of 640 members match: about 12, 8 and 5 at the three
    transects below in the synthetic trial. Such an interval is the range of those members and not a
    5 % bound, and the gate on it (G-twin) has little power. The reach probability of a transect has
    no field in the contract, and the alert generator reads every listed transect as one the flow will
    reach. A test keeps alerting, avoided loss, streaming and the pipelines from importing the v2
    forecaster until that field exists.
95. **Six conditioned river beds exist and none passes its acceptance rules.** They address gap 83.
    `src/serac/models/runout/bed.py` builds them, off by default. Since 2026-12-26 a model run can use them (gap 99).
    Over the six beds and the idealised cases 154 rule outcomes pass, 62 fail and 6 could not be evaluated
    (`reports/runout_bed/RESULTS.md`; the short stability runs of the first five are from solver v0.6.0). The false walls at the corridor edge are gone, except for one
    at 92.3 km in the fill-only bed at 60 m, and no ground is wrongly drained away. The main failure is
    grid dependence: on the beds that cut, a flow 10 m deep has 1.5 times the cross-section at 60 m that it has at 30 m.
    **Two beds, `lower-of-two` and `patch-breach` (gap 239), meet both limits of launch condition L11 at 60 m and at 30 m.** `lower-of-two` fails nine of its other rules at 60 m. It
    rests on believing AW3D30 where SRTM and the patched GLO-30 agree against it: with those patches kept, it fails L11 at 30 m. Counted from its own
    floor it fails at both grids. It cuts the river ground by up to 204 m at 60 m and 222 m at 30 m. The other four beds fail the river limit.
    **No ensemble should run on any of them yet, and gap 83 stays open.**
96. **Releases on the v0.2.0 bed touched a false basin.** On its 60 m bed, 139 of 222 members placed
    release on a false basin at chainage 0.5 km: median 4.5 % and at most 8.3 % of the volume. On the
    new beds the basin is gone. An earlier version of this entry said the release region must be
    restricted because up to 36 % would drain sideways. **That was wrong:** the ground
    beyond the edge returns to the river, and the domain now includes it.
97. **Five of the six beds bias arrivals early where a barrier is real.** Cutting a barrier and
    filling the basin behind it both let a flow through too soon. Thirteen depressions that all three
    elevation sources show are cut in `glo-breach`; whether any is real is unknown. `lower-of-two` also removes a barrier wherever AW3D30 does not show it, and so a
    deposit that formed between the dates of the sources; it names each such reach (45 at 60 m, 57 at 30 m). Only the
    `kept-barriers` bed holds back what every source shows as an open basin, and it is not an upper limit on arrival time. The beds may only
    be used as a set. Open design questions: drainage across corners (the solver now passes them
    itself, gap 83), and channels narrower than a cell.
98. **Partly closed 2027-01-01: the beds are checked against measured levels, and none passes R3a at both grids.** Levels of ICESat-2 (79 passes) and SWOT (102 days), all from before 26 August 2026, reach 89 of the river's 100 km
    (`reports/river_levels/RESULTS.md`, `docs/RIVER_LEVELS.md`; rules written first in `reports/river_levels/PLAN.md`). Places within 15 m at 60 / 30 m: today's bed 65 / 75 %, `glo-breach` 83 / 83 %, `patch-breach` 84 / 84 %, `lower-of-two` 89.9 / 92 %, where 90 % is asked.
    No bed is recommended. The value of R3a in `reports/runout_bed/` was not changed and is still `null` there. No surveyed level is held. No person has reviewed the comparison. What is left is in gaps 244 to 248.
    The beds `multi-source` and `lower-of-two` also depend on AW3D30.
    The owner accepted its use under JAXA's general terms on 2026-12-27 (`docs/DATA_SOURCES.md`). They were built before that, so their cells and profiles are not committed. Their L11 numbers are. The crest and
    pond levels of the 16 mapped river structures are `null`, and no bed contains them.
99. **Closed 2026-12-26: a model run can use a conditioned bed.** The solver counts side outflow apart (ADR-0029), so rule R5a passes. `build_terrain`
    hands over the side outlets and the added ground, the bed's id and hash are in `terrain_fingerprint`, and its assumptions are in the run's.
    `RunoutRunner` refuses only a bed whose openings the terrain does not declare. No ensemble member has been run on one. What is left is in gap 104.

### M2 path calibration (numbered from 90 so that parallel branches do not collide)

90. **PREM is tens of seconds early on the paths M2 uses at Langtang, and the size of the error at
    each station is unresolved.** Measured 2026-12-24 on shallow earthquakes with published moment
    tensors (`reports/lfh_paths/RESULTS.md`). The pre-registered verdict is **UNRESOLVED** in both
    station sectors and overall: no earthquake kept three stations whose records resemble the PREM
    synthetic. An exploratory analysis, designed after seeing the delays, found that PREM explains
    3 % of the variance at 20–150 s, 35 % at 40–150 s and 74 % at 60–150 s. M2 still inverts with
    PREM at 20–150 s. No correction has been adopted. Five of the ten Langtang stations of config 0.2.1 have no
    usable calibration and nothing was tested near Langtang's source. A small part of the error is
    the synthetics and not the Earth: Syngine's `prem_a_20s`, which M2 uses, runs up to 4.6 s ahead
    of PREM over 12 degrees at 60 s and longer, where `prem_a_5s` does not
    (`reports/lfh_paths/synthetic_reference.json`).
91. **M2 rotates radial and transverse motion with the azimuth at the source, not the direction in
    which the wave arrives.** `rotate_to_zne` receives the source-to-station azimuth. At the
    Langtang stations the two differ by 3 to 8 degrees. The convention fixtures could not show it:
    their source is on the equator. In the synthetic force test at 20–150 s it moves peak force by
    3 % at most in the median and bearing by about one degree, so it is not what makes Langtang
    refuse. Fixed in the opt-in 0.4.0 only; `tests/unit/models/lfh/test_path_real_record.py` pins the true direction.
92. **M2's variance-reduction floor of 0.20 does not notice timing errors of this size, and what they
    do depends on how long the source lasts.** In the synthetic force test (`provenance: synthetic`),
    the path delays GDM52 predicts for Langtang bring a 30 s force back at 0.34 of its true peak at
    20–150 s, a 60 s force at 0.70 and a 120 s force at 1.00. No case is refused. A longer band does
    not help: at 40–150 s and longer a 30 s force is lost even without delays once there is 10 %
    noise. M2's duration is the span above 5 % of the peak, which a small tail multiplies; at half the
    peak the 60 s force reads 1.35 times too long and the 120 s force is right.
93. **IN.SHL's vertical is a quarter of a cycle late in the 2015–2020 earthquake records.** The lag is
    78 to 97 degrees at every period from 40 to 100 s, so it is a wrong response or a mislabelled
    channel and not a clock error. The cause is unknown. Its metadata has one epoch, open since 2007,
    so the 2026 records were corrected the same way. IN.SHL gave 3 of the 28 channels of the
    Langtang run of config 0.2.1. 0.4.0 leaves it out; 0.2.1 and 0.3.0 do not. It should stay out of M2 until an earthquake recorded near August 2026 shows a
    normal phase.
94. **The northwest stations cannot be calibrated with the open archive.** TJ.MANEM, TJ.MURGB and
    TJ.SAREZ have usable vertical records for at most two of the eighteen earthquakes, and KC.MRZ1
    has no open metadata, so the sector rests on II.NIL alone. TM.MHIT's sensor sat at its mechanical
    stop for most of 2022–2025. Love waves at 75 s and longer were not recovered reliably even from
    a known synthetic delay (`reports/lfh_paths/recovery.json`).

### M2 config 0.4.0 (numbered from 100)

100. **Config 0.4.0 repairs M2's kernels and was not accepted.** Tested 2026-12-26 against thirteen
    pre-registered rules; F3, F5, F10, F11 and F12 are broken (`reports/m2/v0.4.0/README.md`). Known forces
    of 60 to 150 s come back at the right size on synthetics, near and far, and no noise or earthquake
    window computes. On recorded events peak force rises by 1.7 over config 0.2.1 (Bingham Canyon,
    Lamplugh), Taan Fiord reads 1.68 times its published peak, and every mass median lies above its
    published interval. The change shows how much the older forces depended on the fault. It does
    not show that the new ones are right.
101. **M2 can report the runout backwards, and no test of its own notices.** Since 2026-12-31 the notes of every new computed run say so (`KNOWN_LIMITS` in `src/serac/models/lfh/pipeline.py`); stored records do not. In 57 of 744 computed
    synthetic cases of 60 to 150 s under 0.4.0 the bearing was 135 degrees or more out, and all of them
    passed the refusal tests. Taan Fiord's bearing is a different failure: 336 degrees against a
    published 96, on both station sets, with an interval that excludes 96. Its cause is not known. No
    bearing from M2 should be used.
    **Since 2026-12-30 the main cause of the reversals is known, and most of Taan Fiord's error goes with it (gaps 115 and 116).** Nothing is repaired yet.
102. **M2 reads short pushes low.** New runs say so in their notes since 2026-12-31 (gap 101); stored records do not. Its band starts at 20 s. Synthetic forces lasting
    30 s in all come back at 0.51 to 0.81 of their peak in the median under 0.4.0, and many of them
    compute. A peak force is a lower bound if the source may have been short.
103. **The leave-one-out test barely holds against earthquakes.** The best of 191 earthquake windows
    reaches 0.192 under 0.4.0, against a floor of 0.20 (0.17 under 0.3.0). That window also fails the
    supporting-station and amplitude tests. No other earthquake windows have been tried.

### M4 side outflow (numbered from 104)

104. **The solver counts side outflow apart; what else has to follow.** Since 2026-12-26 (ADR-0029) the solver, the
    terrain and the runner take side outlets and added ground. Beyond small synthetic grids this was run only for 300 s on the corridor, where nothing left by the side. Left open:
    (a) Done 2026-12-26: `build_terrain` sets both masks (gap 99).
    (b) **The new ensemble (ADR-0019) counts such beds since 2026-12-27**, as amendment 11 of its plan lays down. Slabs, front, bins, arrivals
    and reach use `river_mask`. A member whose volumes do not close to 1e-9 stops the ensemble. Each member stores what left downstream, what left sideways and what stood on added ground. The launch check first
    asks how the bed declares its openings, and gives no number for one that does not declare them. Tested on small synthetic grids. No member has
    been run on a conditioned river bed. On closed beds every number is the same as before: compared on 120 synthetic valleys and, for the
    measure of the bed, on the 60 and 30 m corridor. Two limits: a member whose water still stands on added ground at the end is not marked as unfinished, and
    loss sideways can shorten a reach without marking it as open. The volumes are stored, so both can be counted.
    (c) **A release may start on a side outlet.** That water would leave in the first step, as lateral outflow. On the five river beds
    it does not happen: no v0.2.0 member's release reaches a side outlet (rules R5c and R9b), and all of these lie beyond km 98. The new ensemble refuses
    it on any bed: no side outlet may lie on the river in its first 6 km, and a member whose release touches one stops the run.
    (d) **A side outlet level with the river can shut the river's corner link, and the whole river then leaves sideways.** Counted on 2026-12-26 on the
    five river beds, at 60 m and at 30 m: no link is shut, and no side outlet lies within 300 m of the river. On the sixth, `patch-breach`, no link is shut either (2026-12-31). A new bed has to be counted again
    (`corner_links` in `reports/runout_bed/results.json`). The new ensemble counts them itself, and refuses a bed on which one ends within 90 m of the centreline.
    (e) **The damming index refuses a lake that would stand over a side outlet** (`LakeBasin.fill`). How high such a lake stands has to be decided
    before the index is worked out on such a bed.
    (f) Some scripts know only closed beds. `runout_range_study.py`, and `runout_dclaw_case.py` through it, refuse others.
    `runout_compiled_report.py`, `runout_grid_cost_report.py`, `runout_stability_report.py` and `runout_step_cost_report.py` build the
    solver without side outlets. Since 2026-12-31 they refuse such a bed too. Before, the edge would have been closed without a word. Forecasts carry the standing sentence that every
    cell drains to the downstream end (`FORECAST_ASSUMPTIONS`), which is false for a surrogate trained on an open bed.

### What the missed solver cases do to an arrival (number 107)

107. **Condition L2 of the new ensemble has a number for 24 of the 38 missed cases at 60 m cells and for 22 at 30 m.** An arrival
    error was measured on the bed of 34. In 10 and 12 of them the arrival does not carry the fault of the test, so it is not that fault's effect.
    Measured 2026-12-30 on made-up beds, with v0.7.0 (`reports/runout/ARRIVAL_EFFECTS.md`, `scripts/runout_arrival_effects.py`).
    (0) Added 2026-12-31: two pools in a diagonal channel (gap 212). One is 43 % early at 60 m and carries the fault. The other has no number, because the flow of the reference stays under the 0.5 m that counts as arrival.
    (a) **Three cases have no arrival in them**: the two of the slab edge and the one of the stopped flow. The true
    arrival does not exist, so there is no fraction of it. L2 asks for a finite number and stays refused. Whether
    another kind of evidence is enough for these is a rule for the owner to change, not a measurement to make.
    **The fault is not isolated** in the six energy cases (one is new, one is met since), the two of a run-up that stays too low, the noise and the surge, nor at 30 m in the
    slow slug: without what triggers the fault, the arrival is about as wrong. **Near the greatest height the solver arrives where the
    independent scheme never does**: on
    slopes of 10 and 20 %, at 1.2 of the flow's head, at every cell size from 60 to 7.5 m. Such an arrival has no relative error.
    (b) **The errors have both signs, and 30 m cells mend only the early ones.** Drops: 14 to 47 % early at 60 m, 6 to 24 %
    at 30 m. Dams that fill: 31 to 42 % and 13 to 19 % early. Channels between high banks at a shallow angle: within
    1.5 % (v0.6.0: 5 to 17 % late). A side branch: up to 58 and 34 % late. Which sign wins on a real bed is not known. A sill is 7 and 9 % late against
    a smooth bed, and 12 and 11 % early against the independent scheme on the vertical step, where the equations have no single answer.
    (c) **A front without friction does not converge.** 8 m deep at Fr = 1 on level ground it goes from 8.7 % late at
    60 m to 4.0 % early at 3.75 m, against an exact solution. Fronts with friction on an even slope keep
    their speed to 2 % in the tests at 60 m. The cause is not known.
    (d) **Rounding can move the arrival in a single cell by up to 48 %** at 30 m, where a surge meets still water. Over a
    station 60 m wide it is below 0.03 %. An arrival must be read over a station and not in one cell.
    (e) **The creep criterion of L2 is met at 60 m and not settled at 30 m.** A layer that friction holds everywhere does not move. The slab of the
    tests, whose end is steeper than that, moves 3 cells of 30 m in its first half hour and then rests. Both fit the words of L2, which
    nothing may excuse. An amendment or the owner has to say which counts before a 30 m grid can be launched.

### The solver conditions of the hindcast benchmark (numbered from 108)

108. **v0.7.0 is refused by the hindcast benchmark: three conditions stop every event.** Measured
    2026-12-30 with `scripts/runout_benchmark_gates.py`, on made-up ground, with no event run. Values and
    bounds are in `reports/runout_benchmark/evidence/solver_gates_v0.7.0.json`; those of v0.6.0 are beside it.
    (a) **G8, energy at a cliff, is still not met, in one flow.** The bound is 2 % of what is
    available over a 150 m cliff. In the seven shapes measured for v0.6.0, where it reached 64, 111 and 203 % at 60, 30 and 15 m cells, energy
    now rises by 0.2 % at most. The measurement gained an eighth shape, a one-cell channel that steps up a row every six columns, because a
    search found the largest rise there: up to 3.2 % at 15 m cells and 4.6 % at 4 m, with 5 m of water at 30 m/s, and none at 60 and 30 m. The cause is the
    `cos(theta)` in the equations, which takes a bank on one side and a cliff on the other for one steep slope. With `cos(theta)` = 1 it does not
    happen. What it does to a runout is not measured.
    **G5, channels oblique to the grid, keeps its number and is still not met**: 0.93 or more at every angle (v0.6.0: 0.63). Four expected failures
    are behind it, and reading C5 counts them. Two are the pools of gap 212, added 2026-12-31; that they belong to G5 is a doubtful reading, taken against the solver. Gap 109 says why the number promises less than it seems.
    (b) **G3, a slab below yield, keeps its number and is still not met.** Its centre moves 0.1 cells at most.
    Its steep front edge spreads 90 m at 30 m cells, two tests expect that failure, and reading C5
    counts an expected failure against its condition. The registered words do not say whether the centre
    or the front counts. That has to be settled in `AMENDMENTS.md` before a run, not in the script.
    (c) **G12, the emplaced release, cannot be measured for five of seven events**, because their source outlines
    are not drawn. At Chamoli and Blatten the volume is exact.
    (d) **G9, run-up, misses its bound at 60 m cells** (0.72 of the value at 30 m, against 10 %). Only Langtang uses that size. At those of
    the six sites the number keeps the bound, and one expected failure is behind it.
    G13, the twin test, is met for the first time: 200 synthetic benchmarks with this solver as the
    forward model cover 88.5 % and beat B6 by a skill of 0.40. It says that the harness recovers what the solver was
    given on a coarse synthetic valley, not that the solver is right. No condition of section 12 is about
    flow that arrives early over drops (gap 84 a), the largest known early error in arrival times.
109. **Flow in a smooth valley that crosses the grid can still arrive far too late.** Solver v0.7.0 repairs channels
    that cross the grid only between banks that are walls to the water, and those are the ones that G5 and the tests measure. Found 2026-12-30 on made-up valleys
    (`scripts/runout_oblique_channels.py`, `reports/runout/oblique_channels_v0.7.0.json`), against this solver along the grid at 10 m cells:
    (a) **V-shaped valleys**, as mountain gorges are. With sides of 0.3 on a 5 % slope, arrivals are up to 89 % late at 60 m cells and 27 % at 30 m. With sides of
    1.0 the flow takes 1.5 to 3.7 times as long at 30 m cells, and at 20 and 31 degrees to the grid, and at 60 m cells at every angle from 6 to 37, nothing arrives
    within 900 s. Along the grid itself 60 m cells are 80 % late there, so part of it is that a narrow valley
    is drawn too coarsely. v0.6.0 is about the same, up to 10 points better or 7 worse. At 45 degrees it is 1 % late to 22 % early instead.
    (b) **Straight channels between banks no higher than the water** (8 m) run at 0.63 to 0.80 of the analytic speed at 60 m cells. At 20 m of bank it is 0.95 or more.
    (c) Valleys with a flat floor 120 or 200 m wide are within 9 %, and a parabola within 12 %.
    This may be larger than the early arrival over drops, and has the other sign. The benchmark has no condition for it, so a solver may pass G5 and
    still have it. Nobody has measured it on a real bed. ADR-0030 has what was tried.
    A model along the valley line was tried on 31 December 2026. It comes nearer on such valleys but missed an exact test, and is not taken up (ADR-0037, proposed; gap 204).

### M2 directions, before config 0.5.0 (numbered from 115)

Found 2026-12-30 while planning config 0.5.0. Exploratory: `reports/m2/v0.5.0/README.md`. **That plan
(`reports/m2/PREREGISTRATION_v05.md`, ADR-0031) is withdrawn**: 0.5.0 was never built. Its successor is under gap 128.

115. **M2's 300 s force window lets it turn a slide around, and its synthetic slides hid the test that shows it.** The band ends at a period of
    150 s, so a slow cycle as long as the window costs almost no fit, and it can change the sign of the momentum. On synthetics a 210 s window with
    weights that follow the noise reverses 0 of 1,583, where 0.4.0's settings reverse 81 of 1,262. With drawn directions and starts it is 13 of 1,126, with or without the new weights. The force itself shows the fault: it
    points up the slope. 0.4.0's own synthetics could not show that, because `shaped_force` in `src/serac/models/lfh/acceptance_v04.py` gives the
    vertical force the sign of a slide that goes uphill. Its results on size, bearing and mass do not depend on that sign as far as was seen. It is left as it is,
    because the 0.4.0 records depend on it.
116. **Taan Fiord's 120 degrees come from the same window, but what sets it off is not known.** Every force window of 120 to 240 s gives 101 to 127 degrees
    against a published 96. Station polarity, single stations, sensor azimuths, the rotation convention, ak135f, small delays and a moved point source do not explain it.
    The records hold something with a period near 300 s that no synthetic slide in ordinary noise reproduces. It may be noise, tilt, water in the fjord
    or a slow end of the slide. The event's answer was known when this was found. Lamplugh has the opposite problem: a steady bearing that its vertical force contradicts. The bearing is right by published sources and the test wrong (gap 128).
117. **No M2 config notices a slide that outlasts its force window.** On synthetics such a slide comes back reversed, or the right way round at about half
    its force, and passes every test of 0.4.0. With 0.4.0's 300 s window that takes a slide that ends more than 240 s after the given origin; a shorter window makes it
    likelier. The plan of 0.6.0 has a test for it (R7).
118. **A validation event lies in one of 0.3.0's noise weeks.** Mount Steele, 2015-10-12 02:01:41 UTC, one of the ten events M2 must not score, is in the week before Taan Fiord. Ten
    windows of `reports/m2/v0.3.0/null_windows.jsonl` have its signal in their records. All were refused before an inversion, so nothing about it was seen. The exploration of 0.4.0 used the same 33 h as
    noise. Whether that spoils it as a blind event is for the owner to decide. Until then the plan of 0.6.0 leaves it unopened and out of any score.

### Values of the exposed assets (numbered from 120)

120. **The recorded values are what the plants cost, not what rebuilding them would cost.** They are in
    the money of 2003 to 2026, in rupees and dollars, and most include interest during construction (Chilime,
    the low end of Upper Trishuli 3A and the lenders of Upper Trishuli-1 do not say). Nothing is converted or adjusted for inflation, so scenario totals come in one row per
    currency and price year. An old value such as Chilime's (2003) is far below today's. The owner has to
    choose a sourced price index and a method before they can be brought to one year.
121. **No source says what share of a plant a flood can destroy.** The value is the whole project, with
    tunnels, land and lines. The engine splits it 35/65 between headworks and powerhouse, which is a guess
    older than these values. The accounts give costs by component for four of the plants, but none
    says which components a flood reaches.
122. **Five of the seven values rest on owners' own accounts, one partly on press, one on lenders'
    budgets.** All have `best: null`. Upper Trishuli 3B and Upper Trishuli-1 are unfinished: 3B's range is
    spent so far to budget, and Upper Trishuli-1's is the budget of the finished plant, so it overstates what stood there.
123. **Seven assets have no usable value.** `docs/ASSET_VALUES.md` says what was found and where it was
    looked for. For these serac no longer derives a value from capacity, which affects Trishuli and
    Devighat. NEA's book figures for both contradict each other by factors of 200 and ten.

### M2 without a direction, before config 0.6.0 (numbered from 128; 125 to 127 are used on another branch)

Found 2026-12-30. Exploratory: `reports/m2/v0.6.0/README.md`. The plan is `reports/m2/PREREGISTRATION_v06.md`, the decision ADR-0033 (Proposed). Config 0.6.0 does not exist yet, and the owner has not decided whether to build it.

128. **No test tells a reversed slide from a right one well enough, so M2 is planned without a direction.** Nine were compared on synthetics that drop first, flatten, turn or rise at the end. Those that follow from a mass that ends lower miss
    11 to 23 of 36 reversed solutions. The one that catches all of them refuses 39 % of the right slides that drop first, Lamplugh among them, which slid north by published sources (doi:10.1029/2022JF006903).
129. **An Earth model that is a few seconds off can reverse a slide without any noise.** Seven of the review's 13 reversed cases are a 20 s push at Chamoli's distances, and all seven come out right when the truth uses the kernels' own Earth model. The other six
    come from one disturbed noise window. So a bound over noise windows does not cover the first cause, and on Langtang's paths the Earth model is further off (gap 90).
130. **M2's force is a lower bound.** The notes of new runs say since 2026-12-31 that short pushes come out too small (gap 101). Slides that drop within a few seconds can read 0.4 of their true peak on synthetics, because the band starts at 20 s (compare gap 102). None of 3,264 cases read more than 1.5 times too high. A peak
    force also depends on the band: Lamplugh reads 1.9 to 2.2 times the published 2.55e11 N, and 1.2 to 1.4 times in the published band of 20 to 70 s.
131. **M2's mass is wrong for slides whose slope changes, and its interval is too narrow.** Both estimators assume one slope. On synthetics that drop first the middle 95 % of the impulse mass runs from 0.3 to 4.6 times the truth, and its own interval holds the true value in 65 % of
    cases. At Lamplugh the two estimators differ by a factor of 8 to 10, and at Taan Fiord by up to 3.45 (limit 3). So config 0.6.0 is expected to break its rule G14.
132. **Lamplugh's published direction and force are not in the reference set.** `data/references/lfh_published.json` holds `null` for both, although Luo et al. 2023 give them. It was left alone because changing it changes what `validate-lfh` judges.

### What a detector within 180 s would need (numbered from 133)

Found 2026-12-30 by a design study, `docs/DETECTOR_OPTIONS.md`. Its numbers are in `reports/detector_options/study.json`. They are
arithmetic from public station lists, not measurements of a detector.

133. **In the Himalaya open live stations are too far apart for 180 s.** A first message needs a third station within about 230 km (140 to
    290, depending on how much signal is enough). Of the ground above 3,500 m in the Himalaya and southern Tibet none has one within 294 km, and no method changes that. In the Tien Shan and the Pamir
    75 % has one within 234 km. The average over High Mountain Asia, 6 % within 200 km and 9 % within 300, hides this. Networks that are not open were not
    counted, and what they could give is unknown. The study recommends building no detector now and says whom to ask (`docs/DETECTOR_STATIONS.md`).
134. **The latency table in `docs/ARCHITECTURE.md` gives travel and transport 20 s together.** With 15 s for the feed that fits a station within
    about 15 km. With the 70 s for force and forecast, the third station would have to be within about 25 km, or 85 at best. The table is left as the
    brief implies it. The owner has to decide whether to split the target.
135. **`LHZ` channels arrive too late for a live detector.** On four open servers the newest sample of a live `LHZ` stream was 154 to 241 s old in the median, against 4 to 8 s
    for `HHZ`. v2 read `LHZ`, and M2 0.1.0 reads only `LH?`. A live lane has to filter `HHZ` or `BHZ` itself. One snapshot, 31 December 2026.
136. **A public pre-trained classifier has learned from the catalogue of M1's unopened test set.** QuakeXNet's third version was trained on 1,866 ESEC waveforms, and the paper does not say from which
    events. Its earlier versions were tested on 245 ESEC events, and the Alaska detector was tuned partly on ESEC data. Scoring any of them on that test set would prove nothing.
    **Partly closed 2026-12-31:** the two functions that score a trained classifier (`evaluate` and `paired_bootstrap` in `src/serac/models/discriminator/evaluate.py`) ask for the event groups it learned from.
    No list, an empty one, or one that names a test event refuses, before the seal is written. **Still open:** an event under another name than serac's is not recognised, so a person has to match an outside list first;
    and a script with its own scoring, like that of M1 v2, does not pass through these functions. That one judges only v2's own thresholds and stays shut without a committed seal.
137. **v2's assumed 1,200 s until an earthquake is catalogued is too short for some.** For 15 earthquakes of M5 or more from September to December 2026 that the USGS national centre
    reported, the oldest solution still listed came later than that in three. An earlier one that was deleted would not show.

### M2's mass (numbered from 138)

Found 2026-12-30. Exploratory: `reports/m2/mass/README.md`, corrected in its section 6 by an independent review. The proposal is ADR-0034. Nothing of it is built.

138. **M2's two mass estimators cannot agree on slides that drop first, whatever the data.** On synthetic slides that start gently, step down or rise at the end, they differ by more than a factor 3 in every case on a perfect force. So rule G14 of the 0.6.0 plan
    would break at such slides even with perfect records. Lamplugh's factor of 8 to 10 is 3.5 to 3.7 from the slopes and 2.3 to 2.9 from comparing a peak with a mean acceleration.
139. **Estimator B reads a slope from the direction of the force and drops its sign.** `path_angle_from_force` takes the size of the vertical force. At Lamplugh that force points down while the slide speeds up, so the 32 to 34 degrees are no slope. All versions of M2 do this.
    In the default config's committed reports it happens at Taan Fiord and Lamplugh. It gets no fix of its own: at such a moment the force holds no slope, and those masses must not be used anyway (gaps 24, 26 and 82). A new config should read slopes from the momentum.
140. **No earlier synthetic test of M2's mass knew the mass.** The slides prescribed a force, and the error of a mass was one estimator on the found force over the same one on the true force. The rule G9 of the 0.6.0 plan does the same. Against known masses, the estimators of
    config 0.4.0 with their friction range hold 71 % of synthetic slides (79 % with the default's estimator B; no bootstrap in either), and the plan's factor 4 holds 69 % of those that drop first.
141. **The proposed mass needs the height fallen, and has been tried on synthetic blocks and three known slides only.** It holds a factor 3 on the kinds of slide it was studied on, and 61 % of slow slumps, which it was not. A factor 4 is enough only if the fall is known within about a factor 2.
    Right after an event nobody knows it: M2's own places are 2 to 10 km off, and whether relief can give a fall was not tested. Nothing in serac turns a mass into the volume M4 needs.
142. **The proposed mass probably reads low, and its proposed second estimator cannot show it.** On the three known slides it gives 0.56 to 0.75 of the published centres. Drag, spreading and failures in stages all lower it, and the study had none of them. The second estimator rests on the same friction
    assumption: when the first is more than a factor 2 off, the two still agree within a factor 3 in 96 % of synthetic cases. ADR-0034 lists what a new plan has to change.
143. **The two fixed numbers of the proposed mass are not what published slides give.** Its energy share of 1/3 compares with a mean of 0.24 over 29 slides (doi:10.1126/science.1232887) and single values from 0.06 to 0.31. Its 1.4 between the height from crown to toe and the fall of the centre of mass compares with
    1.4 to 4.2 at five slides. The proposed plan of config 0.7.0 (`reports/m2/PREREGISTRATION_v07.md`) carries both as ranges. It is not registered, nothing in it has been run, and it advises not to run it and to give M2 no mass. While looking for sources its author saw single published values of three validation events; section 1 there says which.

### Found by going through the September audit again (numbered from 144)

Found 2026-12-31. The verdict on each finding is at the end of `reports/AUDIT_2026-09-04.md`.

144. **Five things the brief asks of M1 are not there, and only the audit said so.** (a) The deep model
    reads waveforms, not spectrograms, and uses no SeisBench code. (b) No setting puts it into the streaming
    lane. It was not promoted, so nothing is lost by that. (c) No training command records a run through the
    `Tracker` port, and there is no Weights & Biases adapter. (d) The landslide catalogue of Ekström and Stark
    (2013) was never fetched, and no reason is recorded. (e) The committed latency reports do not come
    from `serac replay`. None of this was built on 2026-12-31. v0 is not usable in any case (gap 86).
145. **`validate-discriminator` never asks whether the deep model beats the baseline.** The brief's bar is a test F1 at
    least the baseline's. The deep model has 0.500 against 0.516, so it is not met.
    `shipped_default_f1_at_least_the_alternative` asks another question, whether the decision not to promote follows from
    the interval, and passes. A criterion for the bar would be a tenth unmet one, and CI would stay red until the
    owner accepts it by name. So it was not added.
146. **`serac cube build` breaks the rule that nothing is written under `data/` without a ledger entry.** It writes the
    cube and its catalogue to `data/features/<aoi>/` and records nothing. No cube is committed. A row is
    not enough by itself: a Chamoli cube built on a fresh clone holds the synthetic Sentinel-1 pair, and nothing synthetic may be under
    `data/`. Somebody has to decide whether such a cube goes elsewhere or is refused, and what a row for a folder hashes.
147. ~~**Two event records hold unknowns without a note, and two contradict themselves.**~~ Fixed 2026-12-31. The free text of
    `south-lhonak-2023` and `blatten-2025` no longer says `false` where the fields are `null`. The three null uncertainties
    of `langtang-lhende-2026` and `langtang-2015` have a note, and `validate-events` asks for one. No value changed. Nothing
    registered or stored holds the hash of these four records, except the index, which was rebuilt. The model itself still accepts such a null
    without a note, so that the published contract stays as it is.
148. **`CLAUDE.md` names five subagent roles and the tree uses a sixth.** The roles of the second brief are missing, among
    them `inversion`, which owns `infra/jobs/m2-greens-library.yaml`. `CLAUDE.md` is the owner's to change.

### A release volume for the runout forecast (numbered from 149)

Found 2026-12-31 by a design study, `docs/VOLUME_OPTIONS.md`. Nothing was run. The proposal is ADR-0035.

149. **Nothing gives M4 a release volume within hours.** No published way read for the study is known within a factor 2. The best seismic one, a long-period magnitude, is good to about a factor 3.3 at 90 %, for a mass, on the slides it was made from. The one that gives a volume directly is good to about 7.
    Elevation models are good to a few per cent, and their images come after days.
150. **With no volume, the 5 % bounds of a v2 forecast hold on average over the volume range and not for each size.** In stored runs of a replaced solver the largest quarter of slides breaks the early bound an estimated 12 to 19 % of the time, and up to 31 % if friction is low too. The late bound has the same fault for small slides.
    **Partly closed 2026-12-31:** with no volume known, a forecast now gives the answer for each of four volume classes as well (ADR-0035, decisions 1 to 3, 6 and 7; `volume_classes`, amendments 18 and 19). It was tried on made-up members only. Whether it mends the fault is not known until an ensemble exists (gap 234), and which bound a warning should use is not decided.
151. **A new optional field in a contract breaks readers of the older schema.** The published schemas forbid unknown fields, and serac writes empty fields out, so even an unused one is refused. **Since 2026-12-31 `contracts/README.md` tells consumers to update first**, and a test shows the refusal. The two fields of `CascadeForecast` 0.4.0, `transect_reach` and `volume_classes`, are left out while unused, so a reader of 0.3.0 accepts such a message and refuses only one that uses them. A test holds this against the old schema. Every other field is written out as before. The schemas are as strict as before, and nobody has been told in person: no consumer is known.
152. **The published event list of a seismic volume method has coordinates in the wrong rows.** In doi:10.5066/P13FCYQO several late rows carry the place of another slide. Eight of M2's ten validation events are in that list. Nothing in serac reads it.

### What a comparison with the state of the art found (numbered from 160)

Found 2026-12-31 by a literature search by an AI agent, `docs/STATE_OF_THE_ART.md`. No person has reviewed it, and no code was run for it.

160. ~~**"r.avaflow could not be obtained" was wrong when written.**~~ Version 4.0G has been on Zenodo since October 2024 (record 14005917, CC BY 4.0), and the author's site, landslidemodels.org, offers the source without a registration step on the page. The search had tried another site.
    The living documents were corrected on 2026-12-31. Some places still say it, on purpose: see gap 171. Nothing was downloaded, built or run, and the licence inside the code was not read. serac's solver is still not r.avaflow, and is still not compared with it.
    **Closed 2027-01-01:** the documents were corrected on 31 December 2026, and r.avaflow 4.0G revision 7 was built and run that day (`infra/docker/ravaflow/Dockerfile`). What came of it is gap 216.
161. **Alarms in the valley were never compared.** `docs/DETECTOR_OPTIONS.md` says it did not examine river gauges, trip wires, radar or geophones near the channel. The systems found that did warn on such flows use
    exactly those, though only one has a published count (doi:10.5194/nhess-23-3015-2023). serac has no trigger that takes such a signal.
162. **M2 was never compared with lsforce**, the open USGS package for the same task (doi:10.1785/0220210004). A published use of it explains 85 % of the Blatten records from stations 33 to 110 km away
    (doi:10.1038/s43247-026-03983-1). M2's default explains 19 % and refuses, and M2 takes no station nearer than 0.5°. Stations, band and Earth model differ, so this does not say which code is better.
163. **Damage follows from depth alone.** At Montecito only a model that used momentum flux gave the right number of damaged buildings (doi:10.5194/nhess-24-1459-2024, abstract read). M5 has no input for speed.
164. **Alert texts are in English only, and give no route or safe place.** `src/serac/alerting/generator.py` sets `en-US`, and so do
    `src/serac/streaming/cap_stage.py`, `src/serac/streaming/cap_stub.py` and the default in `src/serac/domain/cap.py`. In August 2026 the official texts in Nepal were
    criticised for being generic and in one language. serac sends nothing, so nobody was affected.
    **Partly closed on 2026-12-31:** `src/serac/alerting/texts.py` puts texts and routes that a person supplies into a `Test` message (ADR-0036, proposed). No such file exists, so every message is still English and still gives no route.
165. **The breach relation is an old one, fitted to nine dams.** Newer ones are said to rest on 42 and 52 (doi:10.1061/(asce)nh.1527-6996.0000545, doi:10.1007/s10346-011-0271-y). Neither paper was read, and serac's
    relation was never scored beside them.

### What the design study of a valley alarm found (numbered from 166)

Found 2026-12-31 by an AI agent, `docs/VALLEY_ALARM.md`. No person has reviewed it, no model was run and nobody was contacted.

166. **The study's valley is a judgement, not a result.** Of the four valleys scored with criteria fixed beforehand, three tie, and the tie rule still leaves the Seti Khola and the Dudh Koshi equal. A first draft scored
    differently, with a path rule that the criteria do not contain. In the Marsyangdi, sensors and sirens stand already. Outside the Seti, roads and borders are general knowledge and were not checked.
167. **The time bands rest on four events and are six times wide.** Their fast end comes from Huascarán 1970, seen only in a search summary of the abstract. The one check, the Seti flood of 2012, was known before the rule was
    written. With that paper's own distance the flood was slower than the rule allows.
    Nothing supports the rule beyond about 25 km, where the people live who would gain most time. Kharapani, measured at 25.2 km, was filled in although the rule leaves such cells empty.
168. **The state of the gauges on the Seti is known only from a public portal.** On 2026-12-31 it showed no reading from "Seti at Jyamirebari" since July 2022 and from "Seti at Gha Chowk" since May 2025. Whether they are broken,
    removed or only missing from the portal was not found. The first step of the study depends on it.
169. **No published false-alarm count was found for trip wires, cameras or level radars used alone, and no price for a complete station in such a valley.** The limits in section 7 of the study (two false alarms a
    monsoon, 5 % of the time dead, five years of upkeep) are therefore judgements, to be replaced by an operator before any test.

### Found while correcting these pages (numbered from 171)

171. **Every run of M4 still says that r.avaflow could not be obtained.** The sentence is in `src/serac/models/runout/params.py` (`not_ravaflow`) and in the
    docstring of `src/serac/models/runout/solver.py`. Both files are hashed byte by byte into the measured cost of the benchmark and the arrival effects, so a new word there makes serac refuse both records until they are measured again.
    The cost of solver 0.7.0 was measured on 31 December with these files (D22 of the benchmark's amendments). So mend the sentence with the next change to the solver that is needed anyway. Stored reports in `reports/runout/` and `reports/runout_range/`, and ledger rows, repeat it and stay as they are. What they say first, that the numbers are not from r.avaflow, is true.

### Found while studying what the message says (numbered from 172)

172. ~~**The headline can end in the middle of a word.**~~ Fixed 2026-12-31, generator 0.6.0. `src/serac/alerting/generator.py` cut it at 160 characters, and on the check forecast it ended with "2 of 2 tran". A longer headline now ends after a whole part, and says `[more]`. What is dropped, such as how many places are at risk, is in the description. Hazard, place and time come first and survive.
173. **serac cannot check a supplied text.** It sees that a checker is named and dated, not that the person exists, reads the language, walked the route, or saw the last version of the file. Nor can it see that a text is in the language it claims. The rules of ADR-0036 catch common placeholders and tool names, not every one and not a false statement. The message carries the file's SHA-256, so that somebody can ask.
174. **A supplied text carries no arrival time of its own.** The block has CAP's `onset` and `expires`, but the times for each place are in the English block only, in UTC. A withdrawal (`Cancel`) is in English only too.
     **Looked at again on 2026-12-31 and left open.** A time put into or beside the text makes something the checker never saw. serac knows only UTC, and no AOI record holds a time zone: a reader who takes
     a UTC time for the local one is hours wrong, and could think that the flow has passed. Somebody who knows the valley has to say how a time is written there, and check the finished message.
175. **No evidence was found that a better text moves people in such a valley.** `docs/WARNING_MESSAGE.md` rests on reviews, surveys and interviews, mostly from the USA and Switzerland. The one trial found with real events was on weather, and there richer texts did not change what people said they had done.

### Found while planning the comparison with r.avaflow (numbered from 177)

177. **r.avaflow's code is under the GNU GPL, version 3, not only CC BY 4.0.** The licence file lies in its code folder on Zenodo and, byte for byte the same, in revision 7 on the author's site. Gap 160 says that it was not read; it was read on 2026-12-31, by range requests. serac may run it as a separate program and
    store results. It may not copy, translate, link or commit its code. No source file was opened, so whether "or any later version" applies is not known.
178. ~~**A job manifest cannot describe a program that is not serac.**~~ `tests/unit/test_job_manifests.py` wants every `command` to be a `serac` sub-command. `infra/jobs/ravaflow-comparison.yaml` therefore names only `serac validate runout`, which exits non-zero today, and lists the r.avaflow steps as text that nothing checks.
    **Mostly closed 2026-12-31:** a manifest can name such a program, its licence and its argv under `spec.external_programs`, and the test checks that form. It cannot check that the program accepts the argv. `ravaflow-comparison.yaml` now names the script that starts both solvers; that r.avaflow accepts the options that script gives it is not known, because nobody has run it.
    **Closed 2027-01-01:** r.avaflow takes the command that the manifest names, after one option was renamed and one flag was added (amendment 1 of the plan).
179. ~~**The turbulent friction of r.avaflow is not defined well enough on paper to translate it.**~~ The paper (doi:10.5194/gmd-18-9879-2025, Table 1) prints the term without `g`, and the manual gives no unit. The two readings differ by a factor of 3.13 in speed. The proposed comparison (`reports/ravaflow_comparison/PREREGISTRATION.md`)
    settles it with a probe that is not scored. Published values of this number must not be copied into serac before that.
    **Closed 2027-01-01:** two probes with known answers fit ξ in m/s², entered with a minus sign, and not ξ / g: 13.06 m/s for 12.62 and 9.10 for 8.92 (`reports/ravaflow_comparison/probes.json`). This holds for revision 7 with one phase.
180. ~~**How far solver 0.6.0 misses the speed in slanting channels at 30 m cells is not stored.**~~ **Closed 2026-12-31:** `reports/runout/oblique_speeds_v0.6.0.json` and `oblique_speeds_v0.7.0.json`. In the three channels of the plan 0.6.0 is 7.3, 10.3 and 23.6 % slow at 30 m, and 0.7.0 is 0.6, 0.6 and 1.6 %.
    So a limit of 5 % on speed would show the fault of 0.6.0 at 30 m too, by a small margin in the first channel. The delay of the front, 6 to 15 %, is as it was, and a limit of 10 % on arrival would still miss two of the three. The value for the third channel was in the benchmark's evidence all along, under "4 cells of 30 m"; this gap had said that none was.
181. **On three test beds with drops, 60 m cells are too coarse for both schemes that were tried.** The independent scheme that supplies their reference arrives 10, 10 and 24 % early there on the three beds of the plan, and 3 to 4 % at 30 m. So a miss at 60 m does not by itself show a fault of serac's solver,
    although gap 84 (a) counts it as one. serac is early by more than that scheme on all seven beds of gap 84, at 60, 30 and 15 m.
182. ~~**Nothing starts either solver on the grids of the comparison with r.avaflow.**~~ The grids and the reader exist (`scripts/runout_comparison_grids.py`, `src/serac/models/runout/comparison_reader.py`) and were tried on formulas only. Not written: a program that runs serac on the files, one that runs r.avaflow, and the table of stored rows.
    That GRASS GIS reads the files is not tried either.
    **Partly closed 2026-12-31:** `scripts/runout_comparison_run.py` runs serac on the files, prepares and starts r.avaflow in a container, lets the probes decide, keeps the rows and writes the result. It refuses until the plan is registered. serac's half was tried on a tiny bed outside the plan. r.avaflow's half was tried only on files that a test wrote (gap 187).
    **Closed 2027-01-01:** both versions of serac and r.avaflow ran on all 86 runs (`reports/ravaflow_comparison/rows.jsonl`; three of r.avaflow's have no row, because they cannot be read under the plan). GRASS reads the files: r.avaflow's copy of the bed is equal to ours in every cell, to three decimals.
183. ~~**Which time r.avaflow writes on a grid, and whether an empty cell means dry ground, is not known.**~~ In case A2 one second is 5 % of the speed, which is the whole limit. The plan says what to do in each case, and the probes must settle it before anything is scored.
    **Closed 2027-01-01:** its steps do not stop at the times that were asked for, and its summary file has the true time to 0.1 s. No cell was empty in any probe (`probes.json`).
184. **In the comparison with r.avaflow "drop" is harder to reach than "keep", on purpose.** One unclear result of r.avaflow stops the first; the second needs two faults. The reasons are in section 5 of the plan. No person has agreed to them.
185. **Case H of that comparison sees which program still changes with the cells, not which is right.** A steady error is not found unless it also shows in cases C or G. The plan now says "cannot tell" in the second case. The first stays open.
186. ~~**The stored results for the beds with drops used only two different places of the grid at 30 m cells, not four.**~~ **Closed 2026-12-31:** `reports/runout/drop_places_v0.7.0.json` has seven beds at quarters of a cell, and section 7 of `reports/runout/SOLVER_CHECKS.md` sets old and new side by side.
    No worst place moves by more than a point. The medians of the two highest drops get 3 and 5 points earlier (16 to 19 % and 17 to 22 % early). The old records were not touched; `reports/runout/ARRIVAL_EFFECTS.md` says where the new one is.

### Found while writing what starts both solvers (numbered from 187)

187. ~~**What serac tells r.avaflow, and how it reads its files, was never tried on r.avaflow.**~~ `src/serac/models/runout/comparison_ravaflow.py` was written from the text of its manual, its paper and GRASS's manual, because its code is under the GPL. Each parameter is marked as stated or INFERRED.
    Inferred are, among others, three friction values for one phase, that x is east and y is north, the name of the command, and that plotting stays off without its flag. The probes test the friction, the directions, the clock and empty cells. The rest shows only when it is run.
    **Closed 2027-01-01:** it was tried. The manual was wrong, or misread, in four places: the release map is `hrelease`; without the flag `e` it also draws pictures; `vflowx` and `vflowy` hold depth times speed, pointing south and east; and the header of a grid gives its corner under the name of a cell centre. The plan's amendments 1 to 3 tell how each was found. The reader was mended, and its source was not read.
188. **r.avaflow takes a material without friction for a fluid.** Its paper says that a material is solid if its internal friction angle is above 0. So case F and probe P4 run through other terms than all the other cases. That F is right says nothing about the pressure in the others, and P4 tests the directions for a fluid only. Named in section 3 of the plan.
189. **The lock on the comparison stops mistakes, not intent.** `scripts/runout_comparison_run.py` refuses until the plan is registered, pinned and committed, and `solve` knows the plan's ground by its checksum. Somebody who calls a solver on a bed changed by a millimetre, or deletes rows before they are committed, is not stopped. Nobody but the person who runs it can vouch for that.
190. **The comparison may misjudge why r.avaflow failed or how fast it is.** If the machine kills only a part of it for lack of memory, that looks like a crash, and one failed run rules out "drop". Its time is that of the whole command, with what it writes; serac's is that of the solver alone. Both lean against r.avaflow, and the plan says so.
    **Added 2027-01-01:** r.avaflow was not timed. The plan times case H at 15 m after it has worked, and it failed there; the machine was busy as well. Every failure was one of volume, except three runs that cannot be read under the plan, and none looked like a lack of memory.
191. **The depth below which r.avaflow shows no speed was changed without knowing what else it does.** The manual says that it serves "the display of velocities and the computation of maximum velocities". The plan sets it to 0.02 m, not the default 1 m, so that no speed that is read is blank. If the maximum sets its time step, thin fast water could make its runs slower or different. Only its source or a trial can tell.

### Found while closing small gaps (numbered from 192)

192. **The slope watch writes other files under `data/` without a ledger row.** The burst listings have one now (gap 71). The slope units and their label raster, the network plan, MintPy's working files and the watch cube have none.
    None of them is committed. The single files are easy to record when they are next made; for a folder somebody has to decide what a row hashes, as in gap 146.
    **Partly closed 2027-01-01.** The network plan, the slope units, their records and label raster,
    the note beside the clipped glacier outlines and the jobs file get a row when they are written.
    The MintPy work folder and the watch cube have none; ADR-0045 proposes what a row of a folder
    would hash, and nothing of it is built. Files written before have no row. Where two working folders
    wrote different bytes to one of these files, `validate-ingest` fails after their ledgers are merged.
193. **Live reception was measured for four hours on one day, and not longer.** Partly closed 2026-12-31: delay, gaps and lost data of 15 stations are in `docs/LIVE_RECEPTION.md`, by rules written down first. serac now asks for the location code,
    and four more faults of its client are mended there. Left: weeks, storms, winters and power cuts; coming back after a break was shown live for minutes only, at one server. **A week is being measured** from 31 December 2026 to 7 January 2027, 19:12 UTC, by rules written down first (`reports/live_reception/PLAN_WEEK.md`). It has no result yet.
    The online test skipped on any error, which is how gap 58 stayed hidden. It now skips only when no server can be reached, and fails otherwise, also if a server that answers sends nothing for two minutes.

### Found while measuring live reception (numbered from 194)

194. ~~**serac's live feed gives up after about a minute without a connection, and nothing starts it again.**~~ Fixed 2026-12-31 in `src/serac/adapters/seismic/seedlink.py`. Four failed tries ended `SeedLinkFeed.run`; in the four hours that happened 144 times, 143 of them with one server.
    The feed now goes on until it is stopped, waits longer from try to try (5 s to 300 s), asks by time for what it missed, hands no record over twice, and counts what no server has any more. Most of that was tested against made-up servers; `docs/LIVE_RECEPTION.md` says what was seen live. What is left: gaps 199 and 200.
195. **serac's first default live server stopped after 35 minutes and did not answer again.** `geofon.gfz.de:18000`, 31 December 2026, for the 3 h 25 min that were left, and not at one look at 17:54 UTC. Whether the server was down or refused this computer is not known; 572 quick tries by serac's client
    may have made a refusal last. Partly closed the same day: `SERAC_SEEDLINK_SERVER` may name several servers, EarthScope's is the second by default, and the feed turns to the next after two failures in a row. EarthScope's refused serac's new connections for minutes that evening, too, so two servers can be away at once.
196. **The 15 s for the feed do not hold at most stations that matter.** At 3 of 12 in and near the high mountains of Asia nine in ten samples came within 15 s, at the five `BHZ` stations within 24 to 46 s. For the three nearest the Kyrgyz test valley the reach of a
    first message falls from 234 to about 142 km. Most of the delay arises before the server; long records add to it. Only the operators can change either. One day's figures.
197. **The detector study counts a station as live when its data are younger than ten minutes.** Partly closed 2026-12-31: a stricter rule is fixed (60 s of signal complete 60 s after their end, at 95 % of all moments and on all but one day; `reports/live_reception/PLAN_WEEK.md`). Applied to the four hours, three of the twelve Asian stations fall out: `IN.SHL`, `TJ.MURGB` and `QZ.SHLS`.
    What that does to counts and distances is added to `docs/DETECTOR_OPTIONS.md` and `docs/DETECTOR_STATIONS.md`; their tables were not worked out again. Left: the answer over days, which the week gives for these twelve; and the 43 other stations of the region, which take a new look at the servers. The rule was chosen by an agent that knew the four hours' figures.
199. ~~**Nothing starts the live feed's program again.**~~ Fixed 2027-01-01 with `serac stream supervise` (`src/serac/streaming/supervisor.py`, design in `docs/UNATTENDED_FEED.md`). Before, on 2026-12-31: with `serac stream run seedlink --state FILE` a new process asks for what was missed, hands no record over twice but at most the one in hand, and counts what is lost (`src/serac/adapters/seismic/feed_memory.py`). `serac stream feed-status FILE` tells an operator or a supervisor whether the feed lives and since when nothing came.
    The supervisor starts it again with growing pauses, ends one that hangs, waits without a limit for a full disk, a bus that is gone or a wrong clock, and gives up loudly after 40 other failures in a row. Left: no message goes to a person unless the operator connects one (gap 276), and it was tried with made-up servers only (gap 274). Without `--state` a restart forgets as before.
200. **The live feed judges a server by its silence as a whole, by numbers nobody has measured.** Partly closed 2027-01-01: it goes back to an earlier server once that has sent the same streams as fresh for ten minutes on a second connection, leaves one that sends no fresh signal for 15 minutes, or garbage, and looks elsewhere for stations that are silent for an hour. A feed that asks only for slow or quiet streams (an `LHZ` record can take minutes to fill) takes 120 s of quiet for a dead server, reconnects and may switch without need. It loses nothing by that, but it is later.
    If two servers cut a station's records differently, some samples come twice at a switch. A stream more than an hour late, or a break longer than the 10,000 records it remembers for each stream, may not be asked for in full; the loss is counted.

### Found while trying a model along the valley line (numbered from 204)

204. **The model along the valley line misses its own exact test, so nothing may be built on it.** `src/serac/models/runout/channel.py` is research code that nothing calls. The front of a dam break over dry ground without friction is 17 % late in a V and 10 % late in a
    parabola at 10 m cells, against a limit of 3 %. By its plan that means "does not help", though 18 of 21 broken valleys and all 40 read from a 30 m grid are met. ADR-0037 (proposed) advises to drop it. Going on would take a new plan with valleys not run yet.
205. **Sections read from a coarse grid hold the wrong amount of water.** For the same depth a V holds 1.3 to 1.8 times too much at 30 m cells and 1.5 to 2.6 times at 60 m, and a trough 12 to 17 % and 36 to 42 % too little. At 60 m the small errors in arrival are errors that cancel:
    with the true volume a steep V is 10 to 105 % late. The step also levels real pools away. It was tried on smooth made-up valleys only.
206. **Nobody has tested the cosine that weakens gravity on steep valley sides.** The grid solver takes `cos(theta)` from the steepest slope of the ground, sides included, and so does the model along the line. Without the sides that model is 18 to 25 % earlier than the solver in V shapes with 45 degree sides.
    Comparing the two cannot say which is right, and no exact or independent case here has such sides.
207. **The model along the line comes early, and its errors over drops depend on where the cells fall.** It is 0.4 to 11 % early in 24 of 26 cases, and 13 % with eight sharp bends. At 10 m cells, which fit the drops, the error over drops of 60 and 100 m is about 1 %; at other cells from 7.5 to 15 m it is
    up to 8 %. Depth at the station is off by up to 34 %.
208. **The grid solver has not converged at 2.5 m cells in three V-shaped valleys.** With drops, or with sides of 1.0 and gentle bends, its arrival still moves by 3.7 to 7.4 % from 5 to 2.5 m. In the V with sides of 0.3 about 3 % may be left. So there is no firm reference there, for this model or for another.

### Found while measuring what 0.7.0 left open (numbered from 211)

211. ~~**The reference for flow over drops is late in two stored records, so serac looked earlier than it is.**~~ **Closed 2026-12-31.** `scripts/runout_independent_1d.py` had no wall at the end of its grid. On six of its seven beds water runs back to the upper end and stays there, up to 5.6 % of all of it and 107 m deep, and the rest arrives later:
    12 % later on the bed with drops of 100 m, at most 2.5 % on the others. `independent_1d_v*.json` and `grid_convergence_v*.json` in `reports/runout/` carry it; `arrival_effects_v*.json` does not. "9 to 43 % early at 60 m cells, 6 to 19 % at 30 m" becomes 9 to 36 % and 4 to 9 % at that place (`reports/runout/drop_reference_wall_v0.7.0.json`), and over four places it is 7 to 46 % and 4 to 22 % (`drop_places_v0.7.0.json`).
    **Mended:** the scheme has a wall at both ends, with a test. Both records were made again as new files for v0.5.0, v0.6.0 and v0.7.0; the old ones stay. `reports/runout/DROP_REFERENCE.md` has old and new side by side. The pages and the bias text of the forecast are corrected, and ADR-0022, 0025, 0026 and the plan of the ensemble (amendment 17) have a dated note.
    **What stays wrong on purpose:** a comment in `solver.py` (the lines on flow over drops) still says 9 to 43 % and 6 to 19 %. Stored records name the hash of that file, so correct it with the next change of the solver. The scheme's own error at 60 m cells, against itself at 7.5 m at one place of the grid, becomes 6 to 26 % early on six beds (9 to 26 % on five); gap 181 gives it for three of them, and its conclusion stands. The five expected failures over drops never used this reference.
212. **Pools in a diagonal channel let water through far too early at 60 m cells.** In a channel two cells wide, with friction 0.03 and 800 m/s², water crosses one made-up bed 45 % early (v0.6.0: 38 %) and another 36 % early (34 %); by the place of the grid it is 35 to 49 %. The same floor along the grid is 2 and 36 % early, so in the second case it is mostly the cells.
    A third bed has no settled reference: the independent scheme lets nothing through in 6,000 s, and this solver does after 1,303 s at 60 m cells and 4,165 s along the grid at 7.5 m, so it may be worse still. With the low friction of the other tests three beds are within 10 % at 60 m and one is 6 or 13 % late, depending on the reference. One gets later as the cells shrink, 16 % at 15 m, for a reason not looked for. `tests/unit/models/test_runout_solver_pools.py` keeps two misses and stops them from growing.
    **Partly closed 2026-12-31:** launch condition L2 and the benchmark's conditions now read that file too, from the one list `SOLVER_TESTS` in `src/serac/models/runout/launch.py`. L2 counts 38 cases; one of the two new ones has an effect on arrival and one has none (gap 107). In the benchmark both stand behind G5, which was not met before either. The fault itself is as it was.

### Found while running the comparison with r.avaflow (numbered from 216)

216. **The comparison with r.avaflow is not done, by its own rule.** r.avaflow 4.0G revision 7 was built and run on the registered plan's made-up ground on 31 December 2026 and 1 January 2027. In 80 of 86 runs it gained or lost more than 2 % of the volume, and three more cannot be read under the plan. It failed in all 15 cases at 30 m, and more than 3 end the comparison. Nothing is recommended about serac's solver.
    It does not show that r.avaflow is at fault: the plan's ground has a rim of two cells that is at least 100 m high, and the probes had already gained 3 to 9 % along it. Its own summary leaves out the three outermost rings of cells and says 3 to 9 % lost there; the water that starts in the third ring does not move. Why is gap 281: the rim lies where r.avaflow computes nothing. Whether the rim may be widened is the owner's Q23. Since `RESULT.md` was written on 1 January 2027 speeds have been seen: serac's in every case and r.avaflow's in A2 at 60 m. `reports/ravaflow_comparison/README.md`. No person has reviewed it.
217. **The build of r.avaflow was never checked against a result of its author.** It is compiled for arm64 on Debian with GRASS 8.4.1, and a small library of ours (`infra/docker/ravaflow/segment_release_guard.c`) mends a fault of GRASS that stopped it after its work with small maps. Its probes agree with formulas on a wide slope and on level ground. The author's training data were not downloaded.
218. **serac starts too slowly on a steep slope at 60 m cells.** On a 20 % slope, from rest, with `mu` 0.1 and `xi` 500, it is 7.8 % slow after 10 s and 0.2 % after 40 s, in 0.6.0 and 0.7.0 alike; at 30 m cells 3.7 % after 10 s. r.avaflow is 1.9 % slow at 60 m, read at 11.5 and 41.0 s against the formula at those times. This is the only verdict of the comparison (case A2). It matters in the first seconds of a flow, and the error shrinks with the cells. **The cause, found on 1 January 2027 by a second AI session: the length of the time steps.** The solver takes 4 steps in the first 10 s there, and its friction is first order in time. On the same ground, without its reader, solver 0.7.0 is 6.9 % slow at 10 s with its CFL number of 0.45, and 3.1, 1.5 and 0.8 % slow with 0.2, 0.1 and 0.05; at 30 m cells 3.4, 1.5, 0.8 and 0.4 %. The balance of one column, stepped by hand in the same way, gives 6.9 and 3.4 % too. The rest of the 7.8 % comes from reading between two outputs that lie a long step apart. **What it does to an arrival was measured later that day** on smooth made-up valleys (`reports/runout/FIRST_STEPS.md`): all long steps together make the flow 1.2 to 2.4 s late 2 km down at 60 m cells, and under 0.5 % from 5 km on; the start is 0.2 to 0.5 s of it. Mends that take the error in speed to nothing exist as switches, and each makes at least one test of the solver fail that passes today, so the advice is to leave it (ADR-0047, proposed).

### Found while preparing a week of live reception (numbered from 221)

221. **The live feed's restart was never tried at a real server, and after a day it needs a person.** Partly closed 2027-01-01: after a day the feed now listens from now on and writes the hole into its file, without a person. Before: The state file was tested against made-up servers, crashes and clocks only: the week's measurement holds the one connection that serac allows itself at each server. A file older than a day is refused, so that a server is not asked for days of every stream; then nobody listens until
    somebody passes `--start-anew`, which gives up what was missed. The day is an AI agent's judgement. One file serves one list of servers and streams: adding a station means starting anew, too.

### Found while collecting arrival times of past events (numbered from 229)

Found 2026-12-31 by AI agents, `docs/ARRIVAL_TIMES.md`, by a rule fixed first (`reports/arrival_times/PLAN.md`). Not for planning: no person has checked the times. Langtang was left out.

229. **No time band can be given for any kind of flow, at any distance.** The rule asks for six valleys of one kind in one stretch of distance; the best has four, also after a second search (debris flows and lahars, 25 to 60 km). What exists beyond 25 km is a list of cases,
    most of them slower than the 13.7 m/s that `docs/VALLEY_ALARM.md` takes as slowest. The cells of its table beyond 25 km stay empty.
230. **The one cell that passes the rule should not be used.** All kinds together, 60 to 100 km: 2.2 to 16.1 m/s from seven valleys, 7.3 times wide where the limit is 10. It mixes lakes, lahars, a dam break and a fall of rock and ice, and
    whether they may be mixed could not be tested. Without witnesses, or without distances of unstated kind, too few valleys are left.
231. **The search ended at its download limit of 200 MB, not because it ran dry.** Unread, among others: the table of lahar travel times in Pierson and others 2014, a USGS report on the Mount St. Helens lahars, an Icelandic handbook on the Skaftá floods. Several publishers refused.
    `looked_at_without_result` in `reports/arrival_times/arrivals.json` lists what was tried.
    **Partly closed 2026-12-31:** a second search read a list fixed beforehand (`PLAN.md`, "Second search"). What opened was read;
    much did not open (gap 259). It gave two more places beyond 25 km and no band of one kind.
232. **Most distances and many starts are weaker than they look.** For three quarters of the places that can serve in a band the source does not say whether its distance follows the river; ±15 % is a judgement of the plan. Starts are often an explosion, an earthquake or a slide into a lake.
    At one landslide dam (Baige 2018) the papers differ by 33 hours on when the outflow began.
233. **The slow end of the valley study's time band is not the latest possible.** A front of rock and ice in Chile went slower than 13.7 m/s at 27.5 km, just beyond the rule's limit (its source doubts whether it ran without a stop), and the Seti flood itself may have. Its fast end may not be the earliest. Changes to the table of
    `docs/VALLEY_ALARM.md` are proposed in `docs/ARRIVAL_TIMES.md` and were not made: a person has to check them.

### Found while building the chance of arrival and the volume classes (numbered from 234)

234. **The chance of arrival and the volume classes were never filled from a real simulation.** Every test uses a made-up library, because no ensemble exists. Whether the classes are needed, and whether their bounds hold, is for test A of amendment 18 (`reports/runout_v2/PREREGISTRATION.md`), which needs the ensemble and its check runs.
    **Partly closed 2026-12-31:** test A is coded (`src/serac/models/runout/class_trial.py`), refuses to run before the calibration report or a second time, and was tried on made-up libraries. Nothing calls it: after the report a person runs `judge(directory)`. Every forecast with classes goes on saying that it has not been judged, and somebody has to change that sentence by hand afterwards.
235. ~~**`validate-runout` does not work out the two new fields again.**~~ Fixed 2026-12-31. The check `v2.chance_and_classes_are_the_members` works out every number of `transect_reach` and `volume_classes` of the stored forecast from the member tables, with code of its own, and compares their notes word for word. On made-up libraries it notices each number moved by a hundred-thousandth, six faults put into the forecaster's numbers and eight into its words. An AI agent found that the first version let wrong words pass. **No v2 forecast is stored, so it has checked none:** the suite warns "NOT CHECKED". A forecast without its library is an error.
236. ~~**`serac alerting` takes any valid forecast file, a v2 one too.**~~ Fixed 2026-12-31. It would have announced every place that at least one simulation reached as one the flow reaches. `build_alert` and `compute_avoided_loss` now refuse such a forecast as a whole, say why, and send nothing (ADR-0019, "The lock"). Taking out the two fields, renaming the model or an older contract version does not help. How an alert should speak of a chance is still the owner's to decide. What the lock cannot see is gap 251.
237. **`avoided-loss.v0.json` changed and its version did not.** It contains a forecast, so the two new fields are in it as well, and it still says 0.2.0. The same was done when dam-breach surges were added. A reader has to look at the version of the forecast inside. A request without the fields is accepted by the old file.
    **Closed 2027-01-01.** `avoided-loss` is 0.3.0, and a test fails when the content of any contract
    changes, also inside a nested one, and its version does not (`tests/contract/test_contract_versions.py`).
    History shows the same fault before: `manifest-entry` changed twice under 0.2.0, since passed by
    0.3.0, and several contracts changed in the first days under one number.

### Found while building a sixth river bed (numbered from 239)

239. **`patch-breach` meets both limits of L11, as expected, and that is weak evidence.** It is `glo-breach` with longer cuts through ground that GLO-30 patched from ASTER or SRTM (`reports/runout_bed/DESIGN.md`, Amendment 4; `RESULTS.md`, section 13), built because the owner chose option B of Q3. A trial had met L11 before the rule was written. It fails nine of its own rules at 60 m: R1a, R2b, R2c, R2d, R2e, R4c, R6c, R11a and R11b. If ASTER patches that SRTM agrees with are spared, it fails the river limit at 30 m, with 44.1 m of fill. It runs at the level of pits that are too deep, and cuts 13 river cells at 60 m and 61 at 30 m by more than the error below all three elevation sources. The owner has accepted no bed.
240. **The solver has never run on `patch-breach`.** The five older beds had two runs of 300 simulated seconds each for stability and volume balance, with v0.6.0. On this one none was made, because the owner allowed no run on the corridor. Nothing is known of its stability there.
241. **The rule for longer cuts has no brake of its own.** A cut may go anywhere through patched ground, and most of the river between km 6 and 45 is patched. In the diagnostic that spares some patches, the way at km 21.9 was shut and the rule dug another, up to 112 m deep at 60 m and 93 m at 30 m, partly outside the river belt. In the bed itself every longer cut stays within 90 m of the river line. The filling mask, on which the rule rests, was not checked against anything.

### Found while comparing the river beds with measured levels (numbered from 244)

244. **The measured levels are silent where it matters most, and can hardly show that a bed was cut too deep.** Of the nine barriers that the bed design suspects, those at km 5.7, 11.1, 15.2 and 24.3 have no level, and at three more the levels do not tell the two beds apart. Where the beds differ most, km 12.3 to 14.2, the levels lie in two short stretches of one ground track. At the Rasuwagadhi dam the laser saw only ground beside the river.
    A laser level is the lowest ground the beam saw, so it bounds the floor from above: it shows a bed to be too high easily and too low only where it has ground on both sides of the river line. The deep cuts of `lower-of-two` and `patch-breach` are therefore barely tested (`reports/river_levels/RESULTS.md`, section 5).
245. **The outcome of R3a turns on measurements that are not the river.** `lower-of-two` fails at 60 m by one place in 89. Five of its nine places beyond 15 m miss every bed and every elevation source by 64 to 374 m: one is cloud in the laser data, four are SWOT heights far above the gorge. The filters written beforehand let them through.
    Rules that remove them were written after a first comparison was read (Amendment 2 of the plan) and cannot carry a recommendation. That first comparison had the laser alone, and there the plan's test names `lower-of-two`; with SWOT, which arrived later and was planned from the start, it names no bed. Why SWOT scatters upward here was not found out, and whether every SWOT node lies on the main river was not checked.
246. **The levels came through convenience services, because the original files need an account.** ICESat-2 photons were taken from NASA's OpenAltimetry service, which does not name the data version in its answers; 360 river crossings without ground heights near by were not fetched. The original files, GEDI (411 files over the corridor) and SlideRule need a free Earthdata account, and agents make none.
    The licence of SWOT's river product is not stated in NASA's catalogue record; `reports/river_levels/levels.csv` holds heights derived from it.
247. **The way a level is read from photons is checked thinly.** The conversion between height systems was checked on six points of open ground (median minus 0.87 m). The level found lies a median of 1.95 m below the water height of NASA's own product for the same pass, which makes every bed look about 2 m too high. On 1 January 2027 another AI session read the level again from the raw photons at twelve places along 2.3 km of the river, with a program of its own that was not kept: eleven came within 1.3 m, and the twelfth, seen from one side only, was not counted.
    A group of three photons can be chance or cloud, and the test written for that does not allow for the many windows in each piece. The code has unit tests on made-up numbers only. No person has reviewed it.
248. **Printed levels of the river works are nearly absent and carry no height system.** Four levels could be placed on the river, all of Upper Trishuli-1 or a gauging-station list, none at a deciding place, and no document states its datum or survey. Nothing was found for Rasuwagadhi, Trishuli 3A, Trishuli and Devighat, no gauge zero and no surveyed long profile.
    Not obtained: the final environmental assessment of Upper Trishuli-1, the Rasuwagadhi annual report (40 MB), pages of the Nepal Electricity Authority, and the Trishuli 3B project report, which is only on a slide-sharing site (`reports/river_levels/printed_levels.json`).

### Found while locking alerts against forecasts of chances (numbered from 249)

249. **Two cells in the table of amendment 18 are 0.01 too high.** With 100 arrivals and a true early share of 20 % the chance to find a need is 0.97 and not 0.98, and with 120 at 12 % it is 0.47 and not 0.48. The other ten cells and the four counts come out of the code as written. No rule uses a chance, so nothing that would be decided changes. An amendment is not edited: a later one can say it.
    **Closed 2027-01-01:** written down beside the plan, `reports/runout_v2/ERRATA.md`.
250. **Passing A1 of test A will say little about a class.** About 32 check runs fall in a class, and A1's regions are wide because up to 48 counts share 1 %. With 160 arrivals in a class, a bound missed 20 % of the time instead of 5 % is found at that place with a chance of 0.09, 30 % with 0.50 and 40 % with 0.88. The amendment says that correct code passes by construction; it does not give these figures. A2 found a need up to 0.09 less often and up to 0.04 more often than its table says, in 1,000 made-up libraries a cell, because the bound itself scatters. "Judged once" rests on the file `class_trial.json` beside the library: whoever deletes it, or copies the library, can judge again.
251. **The lock on alerts knows a v2 forecast by its marks.** They are the two fields, the forecaster's name, the source its numbers name and the sentences it writes. Any one is enough. An AI agent got an alert out of the first version by four edits that left 15 of its 19 statements in the file; several of those are marks now, and a test tries each sentence alone. A file from which somebody removed every one is a list of numbers like any other, and would be announced. Nothing signs a forecast, so nothing can show where one comes from. Another forecaster that lists places by chance and does not use the two fields would not be recognised either. **Partly closed 2027-01-02** (ADR-0061): both doors now refuse every forecast whose maker is not on a list in the code, so taking the marks out is no longer enough. Whoever also writes the exact name of a known forecaster into the file still passes, as `Test` or `Exercise` and never as `Actual`.

### Found while gathering the evidence for Q5 (numbered from 252)

252. **Where a pass is higher than the flow can just climb, the solver crosses it far too early, and no per cent bounds that.** Found on 2026-12-31 on made-up beds while the evidence for Q5 was gathered (`reports/runout/L2_EVIDENCE.md`, section 4.1; plan in `L2_EVIDENCE_PLAN.md`). With the pass at 1.15 of the flow's head on a 20 % slope, solver v0.7.0 arrives 72 to 77 % early at every cell size from 60 to 7.5 m; at 1.05 and 1.1 it is 3 to 19 % early on fine cells, and the error grows as the cells shrink. At 1.2 the stored runs have the solver arrive where the reference never does. `cos(theta)` is not the cause. A second agent found the whole error hiding the fault's part from 0.95 of the head at 30 m cells, and with `mu` 0.05 the solver never arriving at 60 m where the reference does (section 10). Only a change of the solver removes it. AI agents found and checked it; no person has reviewed it.
253. **Material at rest has no independent reference, and beside a drop the coarse grid moves it where the fine grid does not.** The independent scheme has no rule for rest, so the only reference for a slab, for creep and for a stopped flow is this solver at 7.5 and 3.75 m cells (`reports/runout/L2_EVIDENCE.md`, sections 2, 5 and 7). A 5 m slab below yield on a plane stays within what an arrival needs at 60 and 30 m. With a drop of 50 m one cell below its edge, 124 m² per metre go over at 60 m cells and 65 at 30 m, where the fine grid sends 0.3; an arrival needs 30. After a flow has stopped, the deposit below a 9 km slope, on friction that barely holds, or in a hollow still changes between half an hour and six hours. The written arguments that option B of Q5 asks for cannot be given for these cases.
254. **The separate arrival errors of the solver's faults do not add up, and ten numbers that L2 holds or would hold are smaller than the fault's part.** On a made-up valley with drops, a sill and pools, in three orders, with two frictions, at 60 and 30 m, the whole error at the last station was earlier than the sum of the errors of the stretches alone in 12 of 12, by 2.3 to 12.6 points; every whole error was early, 4 to 20 % (`reports/runout/L2_EVIDENCE.md`, section 8). In one valley of a second agent they did add up. So the list of L2 is not a bound on the error of a forecast. By the stored control the five sill cases and the three higher drops carry less than the fault's part (by 4 to 7 and 2 to 3 points), and so would the run-up along a diagonal channel and the first pool at 30 m if they carried their whole error (sections 3 and 4). It is one valley, made up by the agent that measured it; its sign is not that of any real valley. ADR-0038, proposed, holds a draft of what L2 could take; the owner has not answered Q5.

### Found while making the launcher ready for either bed (numbered from 255)

255. **The gate on a river bed cannot tell who wrote the owner's answer.** Nothing of the v2 ensemble runs on the corridor until an amendment, the constant `IN_FORCE` in `src/serac/models/runout/bed_choice.py` and the owner's entry in `owner_decisions.json` all name the same bed. The program checks that the files are committed, and that a name, a date and the right hash are in them. Whoever can commit can write all three. That the entry is the owner's own rests on the rules of the project and on who merges.
256. ~~**The older v0 commands run on today's bed without any gate.**~~ Closed 2027-01-01. `serac runout run` and `serac runout study`, `scripts/runout_range_study.py` (`verify`, `run`), `scripts/runout_range_cos_probe.py`, `scripts/runout_cascade_report.py` and `scripts/runout_dclaw_case.py` (`inputs`, `read`) now refuse unless the caller passes `--run-retired-ensemble-on-refused-bed` (`src/serac/models/runout/retired.py`). With it they say on standard error, before they start, that this is the retired v0 ensemble on a refused bed and no forecast, and they write that into their reports, index rows, member records and ledger rows. What the gate does not do: it accepts no bed, they still build the filled bed, and a program that imports `run_study` or `run_ensemble` is not asked for the flag. The cascade report runs no flow itself. Reports written before carry no such notice, nor do stored members and result rows that are used again.
257. **The hashes of the two candidate beds were only ever made on Macs.** They came out the same when the beds were built again on 2026-12-31, there and on a second Mac with the same kind of processor and nearly the same system, at 60 m and 30 m. Another platform or another version of the libraries may resample the elevation models differently in the last digit. The bed is then refused, which is safe, and the run has to move back or the plan has to name another hash. Nobody has built them on Linux or another processor.
258. **The whole chain was never tried on a conditioned bed with real members.** Partly closed 2027-01-02: it was, on a made-up valley of a candidate's size, with 32 members in place of 884 (`reports/runout_v2/rehearsal/REPORT.md`; what is left is in gap 310, and the measured cost in gap 309 replaces the one here). Before that: Single members, a stop and a failure were run with the solver on small made-up valleys with cuts, added ground and side outlets. From the library on, the 640 members were made up as well. Time and disk are estimates: at 60 m about 35 core-hours, with a range of 13 to 98, against the plan's stop at 40, and at 30 m about 280, 83 to 854 (`docs/FROM_ANSWER_TO_RUN.md`). Two things rest on people: that the stability run was made and passed before any member, which the launcher does not ask, and that the evidence for L3, L4 and L5 is of the bed in force, because the launcher compares only its solver. Asking for either would change a launch condition.

### Found by the second search for arrival times (numbered from 259)

Found 2026-12-31 by AI agents, `docs/ARRIVAL_TIMES.md`. Not for planning: no person has checked the times.

259. **Many named sources on past flows did not open.** Publishers refused or asked a browser to prove itself, and some have no open copy:
    Pierson 1998, Pierson and others 1990 and the National Research Council report on Nevado del Ruiz, Cook and others 2018, both papers
    of Cenderelli and Wohl, most papers on Kolka 2002, Björnsson 2002. Nothing was worked around. Twice the tool's permission system
    refused an agent that went on to look for an open copy, and that was not tried another way. A person with a library can read them.
260. **A second source that agrees can remove a case from the bands.** A witness time printed to the minute gets ±5 minutes, readings are
    spanned, and a short time then starts below zero. Yungay, the fastest case, was out of the bands that way until the last check took
    the second reading out on another ground (it was worked out, not observed). The rule was not changed.
261. **Tables of travel times that mix observed and computed values are left out whole.** Pierson and others 2014, Table 1, and a figure
    of USGS Professional Paper 1630 do not say which value is which. They may hold several timed lahars; their originals are needed.

### Found while trying to mend the solver (numbered from 262)

Found 2027-01-01 by AI agents on made-up beds, `reports/runout/SOLVER_MEND.md`. No person has reviewed it.

262. **The solver has no thin tip, and that is what makes its error over a pass grow with finer cells.** A film thinner than `dry_depth_m`, 2 cm in the tests and in the frozen design, has no speed. Over a pass near the top of the flow's climb, without friction, the exact equations send a thin sheet far ahead; the solver's front is a wall, and its 0.5 m line is early, by more on finer cells (`reports/runout/SOLVER_MEND.md`, section 3.2; plan in `SOLVER_MEND_PLAN.md`). With 5 mm or less the error turns back below 15 m cells and is within the reference's spread at 7.5 m on ten of eleven made-up beds; at 15 m it is earlier than v0.7.0 on five of them. At 60 and 30 m it changes nothing, and one test that v0.7.0 meets is then missed, by 0.2 %, so it was refused as a candidate and nothing was changed. All of that is for an arrival read at 0.5 m: read at 0.1 m v0.7.0 is 15 to 30 % late, and read at 1 m one bed stays 65 to 72 % early whatever the dry depth (a checking agent's runs, section 10). This qualifies gap 252: the 66 to 77 % there are an arrival at a threshold, the flow beyond the pass being about as deep as the 0.5 m that counts. On five held-back passes of other shapes v0.7.0 was 2 % early to 19 % late at 60 and 30 m, and on finer cells the checking agent found the same drift to early on four of them. AI agents found it; no person has reviewed it.
263. **`cos(theta)` puts 10 to 22 % more flow over a 20 % pass than the reference's equations do, and nobody here can say which is right.** With `cos(theta)` set to 1 the solver on fine cells puts the same volume over the crest as the independent scheme, to 1 % on the 20 % bed and 2 to 7 % less on 10 % beds (`reports/runout/SOLVER_MEND.md`, section 3.1). So, against gap 252, the cosine is a part of the early crossing on a steep climb. The independent scheme has no cosine at all, so on steep ground it is not a judge of the solver. Which equations fit a real flow that climbs is a question of the model for a specialist (Q1).
264. **Pools and drops are early at 60 and 30 m cells because of the cells, and no rule of the solver's step removes that.** Twelve rules were taken away one at a time on made-up beds (`reports/runout/SOLVER_MEND.md`, sections 4 to 6). On a wavy floor none makes the error better by 5 points (first order makes it 5 to 9 worse), and how coarse cells make it early was not found. On drops the error is gone at 7.5 m, and moving the grid changes it by up to 14 points; taking away the speed given to falling water takes about two fifths of it on drops of 60 m over eight places of the grid, makes seven tests missed that v0.7.0 meets, and makes one held-back bed 246 to 392 % late, so it was refused. A fall's speed by its energy with a loss where it lands was named in the plan and not built, and neither were three other mends; "cannot be mended" is shown only for what was tried. ADR-0040, proposed.
265. **A slab beside a drop slumps on coarse cells because the ground of a cell is its mean, and no rule for making a bed at a brink exists.** With the highest ground of each cell in place of the mean, nothing slumps at 60 m on the five beds of the evidence page, where 67 to 150 m² per metre went over (`reports/runout/SOLVER_MEND.md`, section 7). It is not a mend as it stands: with the grid moved a quarter of a cell 75 m² go over, at 30 m it helps on three beds of five, with the brink close to the slab it sends too little at three places of the grid and too much at the fourth, and it would fill in every channel narrower than a cell. Nothing was tried on a river bed. So gap 253 is at least a matter of how a bed is made (Q3). Whether the solver's step has a part in it was not tested: no rule was switched on a slab, and a rule for rest at a face was named in the plan and not run.
266. **The reference for flow over drops moves by 6 to 28 % with a choice of its own, so at 30 m cells the size of the drop fault is uncertain by about as much as it is.** The independent scheme cannot hold a wall and makes a ramp of it. With the ramp half as long its arrival is 6 to 16 % later on six of seven beds, and with it twice as long 11 to 28 % sooner (`reports/runout/SOLVER_MEND.md`, section 5). Against the ramp of the tests solver v0.7.0 is 5 to 11 % early at 30 m at one place of the grid; over eight places on the 60 m drops it is 11 to 23 % early, at six of them more than the 15 % by which the longer ramp moves the reference there. The numbers that L2 holds for drops at 30 m rest on that one ramp. At 60 m on drops of 60 m and more the error is larger than the choice.

### Found while measuring what smaller cells cure and cost (numbered from 267)

Found 2027-01-01 by AI agents on made-up beds, `reports/runout/CELL_SIZE.md`. No person has reviewed it. Nothing of the solver, the design or a threshold was changed.

267. **The registered ensemble costs more than its own stop allows, by measurement on a made-up valley.** The 884 runs as registered (60 m, 32 of them at 30 m) come to about 94 core-hours on a busy laptop and by estimate 65 on a quiet one; the plan stops at 40. The estimate used before, 33, came from runs that end when the flow rests, and the registered runs go on for six hours. Everything at 30 m is about 640 core-hours, at 15 m about 5,600. ADR-0041, proposed; question Q4.
268. **Elevation data with one height every 30 m put an arrival 5 to 9 % off by themselves, early on all 22 made-up beds, and nobody has a safe way to draw the ground between the heights.** With straight lines, cells of 15 and 7.5 m are no better than 30 m, except on pools. With curves that keep each height 15 m cells come to 4 % in the median, but beside high walls the curves overshoot and 2 or 3 of 44 flows never arrive. So 30 m cells are at the plan's limit and not safely inside it. Real data also have noise, holes, trees and water for ground, which were not tried. No finer elevation data for the corridor are in this project.
269. **A steep V-shaped valley or a narrow gorge at about 20 degrees to the grid stops or delays the flow at every size tried.** Sides of 1.0: nothing arrives at 60 and 30 m, and at 7.5 m the flow is still 39 % late. A gorge 20 m wide: nothing arrives at 15 m or more. The reference is the same solver along the grid, so this is not an independent answer. It belongs with gap 208 and the making of a bed (Q3).
270. **The costs at 30 and 15 m are not firm.** Seven of ten members at 30 m and all six at 15 m were timed by pieces. On the three that also ran whole the pieces were 0.85, 1.38 and 1.36 times the truth, and the figures are divided by 1.31 for that; about a third of it was the load of the machine. Nine members that are not the most ordinary ones cost 0.7 to 1.7 times what was predicted for them. 7.5 m was not measured at all. No quiet machine, no rented one, no bed with more cells and no several processes at once were timed. Five members have to be timed on the machine that will be used before anything is promised.

### Found while asking whether steep valley sides should weaken the drive (numbered from 271)

271. **In a valley that the flow fills, steep sides should not weaken the drive along the valley, and in solver v0.7.0 they do.** The ground can only push at right angles to itself, so along a straight valley the pull is the weight times the valley's fall, whatever the sides (`reports/runout/SIDE_SLOPE_PLAN.md`, section 2.4). A slug without friction in a made-up V with sides of 45 degrees gains speed 14 % too slowly on 7.5 m cells and 21 % on 3.75 m, and a small wave in a level V-shaped canal runs 13 to 14 % too slowly on 3.75 m, where a program for the full equations gives `sqrt(g A / B)` (`reports/runout/SIDE_SLOPE.md`, sections 4 and 5). **How much it shows depends on how many cells the flow is wide and on the angle to the grid, not on the cell size**: the cells beside the lowest line of a valley along the grid do not count the sides, and across the grid they do. The drive is 2 % low at 30 m cells along the grid in a flow 2.4 cells wide, 13 to 21 % low across the grid, and 12 to 22 % low at 60 m cells in a flow three to six cells wide. In arrival it is less: in the two V-shaped valleys of gap 109 the arrival moves by 0 to 1 % at 60 m cells when the factor is changed and by 0 to 3 % at 30 m where no false pit holds the flow; with a release 90 m deep by 0 to 9 % and 3 to 12 %; and along the grid by 7 % at 10 m and 14 % at 5 m, still growing. The cosine explains none of the lateness of gap 109: it hides up to 14 points of it, against a reference that has not converged. A factor taken from the free surface (`surface cosine`, a switch that is off) is within 2.5 % of four of the five exact cases on their finest cells; the fifth was run on cells too coarse to judge. With the friction of gap 273 changed too, the arrivals at 60 and 30 m are within 2 % of v0.7.0, so whether v0.7.0 is late by this depends on that gap. ADR-0042, proposed, advises not to change the solver for this now, because of gap 273. This answers gap 206 for the drive and not for the friction. Nothing was compared with a measured flow.
272. **On a steep open slope the solver moves the flow over the map with its speed along the slope.** Its equations are those of Savage and Hutter on a plane with the map distance read as distance along the slope (`reports/runout/SIDE_SLOPE_PLAN.md`, section 2.3). Over the map that is `1 / cos(theta)` too fast: 15 % at 30 degrees and 41 % at 45, and 0.1 % in a valley that falls by 5 %. A made-up slab on a plane of 30 degrees falls 12 % further in 10 s on 7.5 m cells than it should on the map. It makes flow early on steep release slopes and does nothing in a valley. Derived and seen in one test; nothing was built, and what it does to a whole run was not measured.
273. **Nobody knows how hard a steep valley side holds a flow, and whether gap 271 makes the flow late depends on the answer.** By the derivation a side bears the flow over more ground than map, so both parts of Voellmy's friction are larger there by one over the cosine of the side; no published model that was read has that, and on a plane all agree with v0.7.0; experiments between upright walls take the pressure on the wall as the derivation does (`reports/runout/SIDE_SLOPE.md`, section 3). In a made-up V with sides of 45 degrees and `mu = 0.03` the speed after 150 s is 11.6 m/s in v0.7.0, 13.6 with the drive mended alone and 9.8 with the friction as derived on 7.5 m cells, and 12.9, 13.1 and 12.5 on 15 m cells. So mending the drive of gap 271 without this makes the flow faster than either, and if the friction is as v0.7.0 has it, v0.7.0 is late in a wide flow between steep sides by up to 12 % at 30 m cells in what was tried. No open data from a flume with sloping sides were found; one set exists on request from its authors, and nobody was asked. A measurement of a granular or debris flow in such a flume against a flat floor of the same fall would settle it. It belongs with the questions for a specialist (Q1).

### Found while making the live feed able to run unattended (numbered from 274)

Found 2027-01-01 by AI agents; design, tests and the trial to come are in `docs/UNATTENDED_FEED.md`. No person has reviewed it.

274. **The unattended feed was tried with made-up servers, clocks and disks only.** No real server was asked, because the week's measurement holds the one connection for each until 7 January 2027. Everything ran on a Mac. The files for systemd and Docker (`infra/systemd/`, `infra/docker/compose.feed.yaml`) were checked for form and never installed or started, the image was not built again, and no live Redis took part.
    `docs/UNATTENDED_FEED.md` holds the trial for after that day: commands, four days, and what counts as passed. Passing would say nothing about delay, and not that the feed is reliable.
275. **Every number by which the feed waits, gives up or turns away is a guess.** They stand in `src/serac/adapters/seismic/feed_numbers.py`; a few rest on the four hours of 31 December. Too short, and it leaves good servers; too long, and it is deaf for longer. A server that sends, but no fresh signal, is left only after 15 minutes.
276. **Nobody is told unless somebody asks.** serac sends no message to a person: the alarm unit writes into the system's log until an operator changes it, and a computer without power or line cannot tell at all, so another one has to ask. Partly closed 2027-01-01: the feed and each stage after it put a sign of life on `serac.life` every ten seconds, and `serac stream chain-status` works out whether somebody listens (`docs/SILENCE.md`, ADR-0044, proposed). Before, whoever read the bus could not tell a quiet hour from a dead feed.
277. ~~**What the bus accepts and then loses is gone, and nobody counts it.**~~ Fixed 2027-01-01: the port has the question `missing`, the feed keeps the bus's number of each record in its file, and asks at each start, after each break and every ten seconds while records come. What is gone is asked for again, as far back as an hour and as the server goes; the rest is a gap of its stream, and `feed-status` says how many the bus lost. Messages may come twice. Tried with made-up losses, and once with a real Redis that was killed and whose log was cut by a tenth: it named exactly the lost ones.

### Found by a stranger test of the pages (numbered from 278)

Found 2027-01-01 by AI agents that had only the repository. No person has reviewed it.

278. **The front page shows how the model compares with Langtang.** `README.md`, "What serac is not", sets frozen simulations beside what was recorded. `docs/OWNER_DECISIONS.md` asks the owner not to open that page while blind questions are open, but a visitor reads it first. A warning now stands at the top. Moving the comparison off the page is the owner's choice.

279. ~~**The question that holds up the first forecast is easy to miss.**~~ Fixed 2027-01-02. `docs/OWNER_SHEET.md` lists every open question, Q3 with a note that it waits for more evidence, and a test keeps it in step with
    `docs/OWNER_DECISIONS.md`. Q3 itself is still open. Was: Q3, which river bed may carry the runs, is open and the second bed is built. The summary of `docs/OWNER_DECISIONS.md` does not mark it "now" and its form has no line for it, so an owner who answers what is marked "now" leaves it out. Marks and form were not changed by this test.

280. **The pages use words before they explain them.** A reader without the field's words was stopped in `README.md` (M1, M2, solver, ensemble, CAP), `docs/FROM_ANSWER_TO_RUN.md` (member, launcher, pilot, hash) and `docs/ARRIVAL_TIMES.md`. A few words are now explained in `docs/OWNER_DECISIONS.md` and `docs/ARRIVAL_TIMES.md`; the rest is not.

### Found while searching where r.avaflow's water goes (numbered from 281)

Made-up ground of 8 to 84 cells a side, r.avaflow 4.0G revision 7 with one phase, on 1 January 2027: `reports/ravaflow_comparison/VOLUME_RESULT.md`, with its plan `VOLUME_PLAN.md` beside it, committed before the first run. AI agents made all of it, a second one tried to refute it and did not, and no person has reviewed it. Nothing in the registered comparison was changed, and gap 39 is not closed by it.

281. **The rim of the comparison lies where r.avaflow computes nothing.** r.avaflow leaves the three outermost rings of cells of its grid out of its computation: it empties the outermost and keeps the next two as they started (seen cell by cell on small grids, and read in its source, `main.c` lines 4281 to 4324 and 6896). Its manual does not say so. No option reaches it: a second agent tried some forty settings on five small cases, and none made the volume hold. The registered plan puts a rim of two cells round every bed, so the first cell of the ground is such a cell all the way round: a tap where it starts wet, a drain where it starts dry. That fits the 152 of 180 r.avaflow rows that broke the plan's limit of 2 % on volume, with either sign, when they were counted on 1 January 2027; it is inferred from small copies, and no case of the plan was run for it. On small copies of A1, B1 S, D2 and F a rim of eight cells brought the volume from +24, −31, −58 and +20 % to within 2 %. **The r.avaflow rows of the comparison therefore say very little yet about r.avaflow's physics, and to go on as registered ends in "failed" for nearly every case.** A draft of an amendment (a rim of 1,200 m, everything else unchanged) is in section 7 of the result. It is not made: it would change what r.avaflow is given after failures were seen, which the plan forbids for settings, and whether a rim is a setting is the owner's to say. It is Q23 of `docs/OWNER_DECISIONS.md`. A second AI session ran five of the small cases again: the volumes came out equal to the last digit, and the three outer rings did not change by a millimetre in any output.

282. **r.avaflow has no closed edge, and water creeps up any wall in it.** Its edge is open, three cells deep, and a wall there closes nothing. Away from the edge a lake at rest put 1 % of its water on top of a wall 100 m high in a minute, and the small cases with banks between 1 and 10 %; a rim that rose 100 m with every cell was climbed too. No setting removed it in every case. The water stays in the sum, so the 2 % limit does not see it, but it has left the flow. What is then lost to the edge grows with smaller time steps (−25 % at a CFL number of 0.1 where 0.4 gave −1.8 %) and without turbulent friction (−71 %), and shrinks with another limiter (−0.01 % with Woodward). Steps of one cell, which were the first suspect, keep the volume to within 0.05 % far from an edge. A valley with evenly rising sides kept it to 0.003 % in one run of 40 s, but a lake at rest in a bowl without walls gained 0.5 % in 300 s. So with a wider rim some cases of the plan may still fail by volume, and where they pass r.avaflow's flow will be short of water. Its authors say in general words that volume "may not fully hold" on complex ground; the three rings and a gain of volume were found in no public text.

283. **The search was small, and four things in it are open.** Nothing was run at the plan's size (up to 100,000 cells, 2,300 s), so how wide a rim is enough there is a guess; finer cells need more cells of rim, not the same number. Release by hydrograph was not tested: the program hung at its start with the file form that was inferred. Only revision 7 is in the image. The map of the loss from the program's own fluxes did not work, and the map that was made instead compares two runs. The other open programs that could judge (Kestrel first, D-Claw beside it) were compared from their documentation alone; none was installed, and Kestrel turns a cliff into a ramp.

### Found while putting signs of life on the bus (numbered from 284)

Found 2027-01-01 by AI agents; the design is in `docs/SILENCE.md`. No person has reviewed it.

284. **The signs of life were tried with made-up links and clocks, and for some seconds on one live Redis.** No real station, server or service took part, and the detector in these tests is a stand-in or the stub. Every waiting time is a guess of an AI agent (`src/serac/streaming/life_numbers.py`): a minute for a dead link, five for a silent station. A fresh agent found eight ways to make a dead or deaf chain look healthy. Seven are mended; a stage that may not write its messages on the bus was still not seen (since later that day it says so, once it has a message to write). Nobody knows how often small holes in real signal would make the chain say "partly blind", which each does for a minute. Streams with one sample a second fill a record too slowly for that and will always count as blind.
285. ~~**Nothing starts the detector stage or the alert stage again.**~~ Fixed 2027-01-01 with `serac stream supervise-stage` (`src/serac/streaming/supervisor.py`, ADR-0049, proposed), with a service file for each stage and for a timer that keeps the answer of `serac stream chain-status` in a file. Before, they were seen to be dead only if somebody asked. The detector is the stub; the services were never installed (gap 300).
286. **Nobody has decided whether and how people are told that the system is blind.** ADR-0044 (proposed) says who would have to: the project's owner, the authority that may warn, and the municipality. The way from the bus to people does not exist, so nothing watches it either.

### Found while bounding the contracts (numbered from 287)

Found 2027-01-01 by AI agents. No person has reviewed it.

287. **The time until a landslide dam breaks has no upper limit.** No simulation and no model of serac says when a dam breaks, so any limit in the contract would be taste. A forecast that lists a surge and an arrival, with an absurd breach time, gives an alert whose surge block lasts as long; a time too far to be a date is refused. Without them the block is retired after six hours, whatever the breach time says. No serac model gives a breach time today. **Partly closed 2027-01-02** (ADR-0061): an alert or a loss from a forecast that dates a breach later than 360 min after the dam formed is refused, which is the length of the longest simulation and no new number. The contract itself still has no limit. Whether the limit should be stricter is the owner's.
288. **Eight contracts carry no version of their own, and the version test cannot see an edited past.** `aoi`, `asset-scenario-loss`, `detection-location`, `grid-spec`, `mass-estimate`, `slope-unit`, `source-ref` and `transect` have no field that says a version, so a reader cannot tell two apart. Their numbers are in `tests/contract/versions.json` only. Somebody who changes an old entry of that file instead of adding one passes the test; only a reviewer sees it. A rule that only the model holds, not the schema, can change unnoticed too. Partly closed 2027-01-01: an edit of an old entry is seen where git's history is whole, as in CI, for every list that `main` held has to be the beginning of today's. In a clone of depth one nothing in the tree can see it, and the test skips there (gap 317). The eight contracts still carry no version.
289. **A scenario's lead time can be longer than the arrival it is used for, and the loss engine takes it.** `compute_avoided_loss` uses the scenario's `lead_time_min` where the forecast gives none for a place. The request has no limit on it, so a warning "before the origin" avoids as much as a long one. Refusing or capping it changes computed losses, which nobody has decided. A forecast's own lead time is held within its arrival (gap 78). **Closed 2027-01-02** (ADR-0061): where the scenario's lead time would be used and is longer than the arrival, the whole request is refused with the reason. The same rule already held a forecast's own lead time. No stored record changed.

### Found while looking for finer elevation data (numbered from 290)

Found 2027-01-01 by AI agents; `docs/BED_EVIDENCE.md` has the plain account. No person has reviewed it.

290. **No elevation model finer than 30 m is held, so no river bed was compared with one.** One family of such data covers the corridor and is independent of the four sources of the beds: NASA's High Mountain Asia 8 m stereo models of 2002 to 2016. Their data address sends a request without a login to NASA's login page, and no open copy was found. Every one of the 115 judged places is `null` and every suspected barrier `unknown` (`reports/bed_evidence/RESULTS.md`, `heights.json`). Preview pictures show strips with some data on at least three days around every place; they hold no height and cannot show that a gorge floor was seen. Closing it needs a free Earthdata account, which only the owner may make (`docs/BED_EVIDENCE.md`). AI agents did this work and no person has reviewed it.
291. **The command for an Earthdata account has never run with a token, and the part that reads what it fetches has never read a real window.** `scripts/bed_evidence_earthdata.py` was tried against made-up answers only (`tests/fixtures/synthetic/bed_evidence/`, `provenance: synthetic`) and, without a token, against NASA's public catalogue. Whether Harmony and the data host answer as the made-up answers do is not known. The reading part now exists: `scripts/bed_evidence_answer.py` runs every step from the fetched windows to a finding for each place, by `reports/bed_evidence/PLAN.md` with its Amendment 3, written on 1 January 2027 before any real height was held. It was tried on made-up valleys (gap 303). Both scripts pass `mypy --strict`, which CI does not check. AI agents wrote it and no person has reviewed it.
292. **The open laser scan of the gorge was fetched and refused, so it says nothing about a river bed.** On 1 January 2027 the four ground-based scans of 2015 to 2016 (OpenTopography) were read in memory and judged by the rule written before (`reports/bed_evidence/PLAN.md`, A3.13, A3.14, Amendment 4). The gorge scan stands 3.7 m lower than the radar's slopes (3 m allowed) and 15.9 m to the side (16 m allowed); the other three have under 200 radar cells to be checked with. Every place stays `null`. Within 90 m of the river the gorge scan has heights only at about km 47.3 to 48.1, not over km 45.7 to 49.9 as its outline said, and the floor was seen in no piece. What the heights look like stands apart from the plan in `reports/bed_evidence/RESULTS.md`, section 14, and tells the two beds no better apart. What stays open is gap 323.
293. **Two kinds of elevation data were found and left unread, and the search has holes.** NepalDTM v2.1 is open and made from the same 8 m strips; it was not used because the laser data that place its strips carry no date and the product was made after 26 August 2026, because it takes GLO-30 where a single strip differs from it by more than 40 m, and because one composite is one witness. Whether to admit it is the owner's choice. Several public records about the event of 26 August 2026 carry, by their titles, elevation models of the source area from before it; none was opened. The data centre of the Tibetan Plateau could not be searched, Zenodo's own search was down, and one licence page (the NextView guidance) did not answer (`reports/bed_evidence/SOURCES.md`).

### Found while trying to cure the slow start (numbered from 294)

Found 2027-01-01 by AI agents on made-up ground, `reports/runout/FIRST_STEPS.md`; plan in `reports/runout/FIRST_STEPS_PLAN.md`, committed before the first run. No person has reviewed it. Nothing of the solver was changed.

294. **On a bed with pools the length of the time step moves an arrival by 14 to 85 %, and the place of the grid by up to 18 %.** On the floor "4 m, 560 m" of the pool tests at 60 m cells solver v0.7.0 arrives after 1,303 s with its CFL number of 0.45, 1,484 s with 0.3, 1,687 s with 0.2 and 1,947 s with 0.1. With the grid moved by less than a cell the same solver arrives between 1,281 and 1,514 s, and shorter steps make it later at every place. On smooth valleys the step moves an arrival by 2 % at most. So the early arrivals over pools (gaps 212 and 264) may be in part the step and not only the cells. One bed was tried: nobody knows how common it is.
295. **A flow that comes to rest slides up to 28 m too far at 60 m cells, and no mend for the slow start came through the solver's tests whole.** The slide is less than half a cell. Friction exact for one column and a drive centred on the step take both errors away for a single sheet. Exact friction lets water over pools 2 to 5 % sooner and lets a deposit slump once more. The centred drive loses one test, which v0.7.0 misses too with the grid moved, and is the one to take up if a new version is made. A limit on the growth of speed lets a film on rough ground reach twice the speed its fall can give. All are switches of `src/serac/models/runout/solver_mend.py`, off, without a compiled form.
296. **Most of the step error 2 km down a smooth valley is made in the last steps before the front passes, and why is not proved.** With short steps for the first minute only, 0.9 to 1.9 s of 1.2 to 2.4 s stay at 60 m cells. It shrinks with the depth that counts as an arrival, 0.6 to 0.9 s at 4 m, so it looks like the thin toe of the front, smeared differently by short and long steps. The smearing was not measured, and fluxes of second order in time were not tried.

### Found while asking whether a forecast can carry its solver's error (numbered from 297)

Found 2027-01-01 by AI agents on made-up beds, `reports/runout/NOT_BEFORE.md`; plan in `reports/runout/NOT_BEFORE_PLAN.md`, committed before any count. A second agent overturned the first result. No person has reviewed it. No forecast, contract, solver file or registered plan was changed.

297. **No "not before" time can be given from a forecast, on any ground that was tried, and the early bound of today is usually later than the same equations on finer cells.** The raw arrival at 60 or 30 m cells was later than the reference at 60 to 75 % of the stations of 40 made-up strips along the grid and at 93 to 97 % in narrow valleys across it, and up to 91 % late behind a pass. A time `t / (1 + L)`, with `L` the largest late error that `reports/runout/SOLVER_ERRORS.md` holds for the ground on the path, was not too late at 312 stations without a pass at either cell size; a second agent then built strips without a pass on which it is up to 5 times the reference arrival at 60 m and twice at 30 m, where the flow only just crosses a sill of 7 to 13 m (`scripts/runout_not_before_refuted.py`). It was also too late in valleys at 45 degrees to the grid, and gives no time behind a rise of more than 12 m or in three quarters of the narrow valleys. A band with a latest time failed as well: drops of 69 m were 52 to 69 % early, more than any stored row. So the largest error that was measured is not a bound, and a forecast can say no more than it says today, with the reason place by place. ADR-0048, proposed, holds a wording and five questions for the owner. Every reference was a run on finer cells, none a measured flow.
298. **Where a flow only just crosses a sill, the solver at 60 and 30 m cells crosses late or never.** On seven made-up strips with a sill of 7 to 13 m and the depth of the release tuned to the limit, the coarse run arrived 1.2 to 6 times as late as the independent scheme at 3.75 m, and in 27 of 160 station runs it never arrived where the reference did (`reports/runout/not_before_refuted_v0.7.0.json`). By the second agent's runs, which were not made again, the solver at 15 and 7.5 m comes towards the reference from the late side, and the effect shows within about 5 to 10 % of the depth at which the flow just crosses. It is the late side of the fault of gap 252, and the stored rows for sills (7 to 9 % late) did not show it. A forecast made of such runs would show a later arrival, or none, for a place that the flow reaches. Only made-up beds, each tuned to fail; how often a real flow is near such a limit is not known.
299. **The ground along a path cannot be read from the run's own cells well enough to say which errors apply.** The rules of `src/serac/models/runout/not_before.py`, which nothing uses, read a V with sides of 1.0 as 40 to 80 m wide on 60 m cells where it is 20 m; find drops, pools and a pass in a smooth valley that crosses the grid, because its lowest line is a staircase with pits; miss a rise of 20 m that is spread over 3,000 m; and cannot see a side branch, a bend, a dam, or how high a rise is against the head of the flow. The first count also took rows of the table that its plan did not name, which hid two misses until the second agent found it. Nothing was tried on a path longer than 8 km, with a bend, or on real ground, and the reference for valleys with sides is this solver, which is not converged there (gap 208).

### Found while finishing the services of the chain (numbered from 300)

Found 2027-01-01 by AI agents; the trial's rules are in `docs/CHAIN_TRIAL.md`. No person has reviewed it.

300. **The restarts of both stages, their service files and the trial of the chain were tried with made-up servers, signal and bus only.** Everything ran on a Mac, except what CI runs on Linux. No real station, server or Redis took part, no service was installed, and `systemd-analyze verify` checks their form only, where it exists. The trial has run for ten minutes at most, not 96 hours; how much memory it takes then, at some records a second, was not measured. Partly closed 2027-01-02: a trial of over three hours ran on a real Redis, and its memory was measured (`docs/CHAIN_REHEARSAL.md`).
301. **What a bus has trimmed is gone for a new run of a stage, and the trained detector reads nothing back.** Partly closed 2027-01-01: a new run of the detector stage reads all that the bus holds and keeps the newest of each stream (420 s then; since ADR-0056 what a running stage would still hold), a record that is held is not taken twice, and published detections and alerts are looked for in the whole topic (ADR-0053, proposed). Left: a stream whose records the bus has trimmed starts with an empty buffer, and the chain calls it blind until a minute of it has come, as it does after every restart; the trained detector is not offered; reading a full topic took 4.7 s for 100,000 records on the bus in memory and was not tried on a Redis.
302. **The trial at real servers still rests on things that nobody has tried.** Partly closed 2027-01-01: it can be gone on with after its program died, and is then not passed; its report gives the delay of the records of each stream, without a verdict; a hung feed, a bus that does not answer and a lost line can be made with made-up servers. Left: the feed asks serac's two default servers in their order, and in the week's plan only one of the twelve stations is taken from the first, so whether it serves the others was not checked; a full disk, a clock that jumps, a bus that has lost its data and a connection that breaks are not made. Since 2027-01-02: the last two were made by hand on a real Redis (`docs/CHAIN_REHEARSAL.md`), and the chain came back.

### Found while writing the part that reads finer elevation data (numbered from 303)

Found 2027-01-01 by AI agents on made-up ground; `reports/bed_evidence/RESULTS.md`, sections 11 and 12. No real finer height was read and no person has reviewed it.

303. **The reading of finer elevation data is proven on invented valleys only, and it will often say nothing.** In `reports/bed_evidence/trial.json` 63 of 192 made-up valleys got the right verdict, 4 a wrong one (a deck of 124 m that no map shows is called a real barrier), and 125 ended as `null` or `unknown`. The ground, its noise and its gaps are the writer's idea of them. On the real river, 8 of the 29 strips whose outline crosses it have under 60 open radar cells even without a gap and cannot be tied; at km 35.1, 36.3 and 38.8 no strip exists that could show a real barrier; where the river falls by less than about 1.4 % a false barrier stays `unknown` (`reports/bed_evidence/PLAN.md`, Amendment 3). With made-up strips on the real river line the whole command gave no wrong verdict on a bed in three trials, and decided none of the nine barriers, not even a real wall 45 m high (`reports/bed_evidence/rehearsal.json`, `provenance: synthetic`).
304. **Some gaps filled from a 30 m model could still pass as measured ground.** The copy test finds fills made from GLO-30, SRTM and AW3D30. ASTER GDEM needs a login and is not held, so a cubic fill from it is not found; nor is a fill that was smoothed or warped again, or one with its own texture. The makers' guides say that the 8 m strips are not filled.
305. **Bridges, weirs and dams are flagged from OpenStreetMap only, and the rules for laser points were tried on invented files.** A work that nobody drew is not flagged, and one that covers 120 m of river or more is called a real barrier; the map is of 25 August 2026 and the strips of 2002 to 2016. The rule for a ground scan has met four real files since (gap 292); those for GEDI and original ICESat-2 photons have met none. The rules for all three follow their makers' documents, which give no height error for GEDI on steep ground; the GEDI guide was read from the Internet Archive, because NASA's page did not answer.

### Found while building a second program for valleys with sides (numbered from 306)

Found 2027-01-01 by an AI agent; plan `reports/runout/VALLEY_REFERENCE_PLAN.md`, result `reports/runout/VALLEY_REFERENCE.md`. A second agent tried to refute it. No person has reviewed it. Nothing ran on the Langtang corridor or on an event of the benchmark.

306. **In a valley with sides the solver is late against its own equations, at every cell size tried, along the grid as well as across it.** A second program of different make, on meshes that follow the valley, solves the same equations (`src/serac/models/runout/valley_reference.py`, used by nothing). Against it solver v0.7.0 along the grid arrives 9 to 100 % late at 30 m cells, 3.5 to 29 % at 15 m, 4.4 to 19 % at 7.5 m and still 3.7 to 13 % at 3.75 m, in eight made-up valleys with sides of 0.3 to 1.0, 3.3 km below the release; across the grid at 7.5 m it is later still (up to 32 %), at 60 m it mostly does not arrive, and only at 45 degrees with cells of 60 and 30 m is it early, by up to 32 %. On a case with a closed answer and no second program (flow in a V, the same all along) the solver's discharge is 4 to 15 % low with sides of 0.3 and 0.6; with sides of 1.0 it is about right because two errors offset. The run "along the grid at 10 m" that `reports/runout/SOLVER_ERRORS.md` uses as reference for 30 rows is itself 5 to 7 % late in the two valleys that were run again, so those rows understate lateness; the 18 rows for the parabola and the troughs were not judged. On a strip without sides the programs agree within 0.35 %. A cause is shown for about half of it: the solver holds one velocity per cell and lets HLL average the momentum along a face, which trades momentum between columns across a valley. The second program, switched to do the same, is late by nearly as much in two of four valleys, and a second agent that changed the solver in memory took 40 to 60 % of the lateness away in three valleys and a third in the fourth (its runs, not made again). The rest is not explained, and the four valleys with bends, a ramp or a sill, where the error is largest, rest on the second program alone. It explains gap 208 and does not close it; gaps 109 and 269 stand and grow. Nothing was changed in the solver. Only made-up smooth valleys; AI agents wrote both programs and no person has reviewed either. `reports/runout/VALLEY_REFERENCE.md`.
307. **In a steep valley the right arrival is not known within a quarter, and not even its direction from the solver's.** With the drive of ADR-0042 and the friction of v0.7.0 the second program arrives 4 % (sides 0.3) to 24 % (sides 1.0) earlier than with the solver's equations; with the same drive and the friction by the area of ground that the same derivation asks for, it arrives 2 % to 20 % later far down the valley (and slightly earlier near the release). So the solver at 7.5 m along the grid in the steep V is somewhere between 38 % late and 12 % early, depending on a question that is open (gap 273) and that no run can settle. The equations also have no stress between neighbouring columns across a valley, which a real flow has, so "late against its own equations" (gap 306) is not "late against a real flow". One pair of friction values (`mu = 0.03`, `xi = 800`) on a fall of 5 to 6 %; the effect grows as `mu` nears the fall. No measured flow was used.
308. **The second program is not a reference by its own plan's rule, and no person has checked it.** The plan asked that three meshes give an order of convergence for the arrival. They agree within 0.5 % and give an order in one case of sixteen; so the condition is not met by its letter in the other fifteen and was not relaxed. Its cases with known answers are met, three of them only after the case (not the pass mark) was designed again, with both in the record; none of them is a front with friction in a valley with sides, for which no closed answer was found. It has no rule for material at rest, no vertical drop, no side branch and only gentle bends, and on square cells as coarse as the solver's it is late too. Whether it is taken as the reference for valleys with sides is a person's decision (ADR-0050, proposed). A second agent tried to refute it and could not, with a third program of its own that is deleted and was not run again; the agent that reviewed the work wrote another (`scripts/runout_valley_third.py`), which in four straight valleys comes within 0.5 to 1.1 % of the second program on its finest mesh; it did find that arrivals were read wrongly for both programs, by up to 3 % at one station, after which every run was made again. What it found is in section 9 of `reports/runout/VALLEY_REFERENCE.md`.

### Found in the dress rehearsal of the runout ensemble (numbered from 309)

Found 2027-01-01 and 2027-01-02 by an AI agent; plan and result in `reports/runout_v2/rehearsal/`. A second agent tried to refute the cost figures and to get a forecast out of a damaged library. No person has reviewed it. Nothing ran on the Langtang corridor.

309. **The registered ensemble cannot start within its own stop on a bed of a candidate's size.** Measured with 32 members on a made-up valley with exactly the cells of a candidate bed of Q3: all 884 runs take about 136 core-hours at 60 m (80 to 200), and about 1,110 (540 to 1,980) with a main grid of 30 m and its check at 15 m. The plan stops at 40, so the pilot will project more and L5 will refuse the library. At 30 m the files also pass 512 MB. The growth from 60 to 30 m rests on four pairs, and the top of each range on a judgement. This adds to gap 267. The limits were not touched: they are the owner's (Q4).
310. **Parts of the chain have still not been rehearsed.** L2 and L4 were met by made-up evidence; the timing sweep, the comparison of the two steps, the fetching of elevation data and a growing library were left out; the allowances for grid and second bed need ten pairs and had four and three; a second verification block was refused and not run; the later mends of the launcher were tried in tests and with one real member, and no library was assembled again with them; no run lasted for days. Nobody has followed the corrected operator's page. The stop of 40 core-hours counts finished members only, so the time of a killed member is in no sum.
311. **Nothing binds `library.json` to its tables except the check.** The loader compares the hash of each table with the one in `library.json`, and nothing protects that file itself. Edited by hand (the grid, the area, the length of the corridor, whether it is synthetic) it gives a forecast with the edited values and no word about it. `serac runout validate` compares most of them. No code reads its `library_version`.

### Found while comparing the solver with measured flows (numbered from 312)

Found 2027-01-01 by an AI agent; plan `reports/runout/MEASURED_FLOWS_PLAN.md`, result `reports/runout/MEASURED_FLOWS.md`. A second agent tried to refute it. No person has reviewed it. Nothing ran on the Langtang corridor or on an event of the benchmark.

312. **The solver has now met three measured flows, and none of them is like the flow that serac is about.** They are a dam-break flood of water over 12 km of a real valley (Malpasset 1959), a dam break of water in a laboratory, and six debris flows of 8 and 10 m³ in a concrete flume. At Malpasset, with the friction that other modellers use, solver v0.7.0 brought the water to a point in the flood plain 8 to 22 % early, the same at 60, 30 and 20 m cells, and 27 % early to 3 % late over a bracket of friction that nobody measured. At a point at the edge of the flood it was 20 % early to 10 % late if the first 0.1 m of water counts as arrival and 6 % early to 37 % late if the first 0.5 m counts; turning the grid by 30 degrees moved that by 7 to 9 %. A third point, which the plan used as its clock, is reached at 82 to 94 s on 60 and 30 m cells and at 156 to 163 s on 20 m cells. Highest levels at nine gauges of a scale model were within 4 m at six of them; the source says that 1 cm there is 4 m and that its own results are far from those gauges. Nothing was compared on a path longer than 13 km, on steep real ground, with rock, ice, melt or entrainment, or with friction that the solver had to find itself. The surveyed flood marks and the gauge arrival times of Malpasset, 26 points, were not compared: no readable source was found. Malpasset's ground has no licence that could be found, so it is not in the repository and the case needs a download. A second agent found 21 faults in the first version of the result; the corrected one was not reviewed again. **None of this validates the solver.**
313. **Where the ground flattens, the solver brings a debris flow too early and does not stop it where the real one stopped, and arrival times fix its two friction numbers only weakly.** In the USGS flume (June 2016) friction fitted to two arrivals of one flow gave the first readings on the 31-degree part of five other flows within 0.5 s; the fitted flow's own measured times foretell them nearly as well, so this shows no skill. At 80 m, where the channel flattens, the model was 2 to 11 s early against the body of all six flows. On the pad at 3 degrees it ran 5 to 9 m beyond the deposits of the four flows of 8 m³ in the map reading of the ground, and in the slope reading most of the flow left the pad. Only one flow clearly reached the station on the pad, and the model was 30 % early there. The real deposits of 8 and 10 m³ ended about 10 m apart, the model's 2 m. Sixteen pairs of `mu` and `xi` fitted to one arrival differ by 0.5 s at the other, which is the error of the measurement, and their deposits run from 9 m beyond the channel to most of the flow leaving the pad. Where a flow stops is where a dam forms. What counts as the arrival of a rough flow in the laser series is itself unsure by up to 10 s below the steep part; the flume's end is uncertain by 2.5 m between two sources; and the model's pad is wider than the maps of the deposits show and closed at the sides.
314. **The speed of a front on a dry bed with little friction is set by `dry_depth_m`, not by the equations.** In a laboratory dam break the frictionless front was 6 % slower to 15 % faster than the measured one with a dry depth of 1 mm, 20 % faster again with 0.01 mm, and the exact value of the equations is 40 to 60 % above the measurement. Scaled 100 times larger the numbers are the same, so the effect is the same for 30 m of water and the matching dry depth. With strong friction, at Malpasset and in the flume, the setting moved nothing. Nobody has measured it with the forecast's own depths, frictions and 0.02 m.

### Found while mending the listening chain before its first trial (numbered from 315)

Found 2027-01-01 by AI agents; ADR-0053 (proposed) says what was decided. No person has reviewed it.

315. **A trial of the chain can pass although the chain was partly blind most of the time.** No rule asks for `listening` outside the minutes after each kill: with one station missing until shortly before the first kill, a second agent's made-up evidence was judged PASSED with 123 of 5,760 answers listening. The report now gives the longest time without it. What share a pass should demand was not chosen.
316. **The detector stub emptied its buffer for any record that did not fit on, and then forgot when it fired.** Partly closed 2027-01-01: what a stream has fired is kept apart from its samples, and a late, repeated or overlapping record is put where its time says (ADR-0056, proposed). Left: a station that runs fast by more than 1.5 samples from record to record still leaves a hole each time, and is blind; a record later than about 480 s no longer finds all around it; the counts of odd records are in the log only (gap 327).
317. **The mends of the chain of 2027-01-01 were tried with made-up servers, signal and bus only.** No real Redis, station or server took part. Partly closed 2027-01-02: the chain ran on a real Redis, and the memory of the trial's program was measured over three hours and with made-up records of four days (`docs/CHAIN_REHEARSAL.md`). How much it takes over real days was not measured, and no power cut was tried: its files are flushed, not synced to the disk. The check of `versions.json` does not see an edit made inside a merge of `main` into a branch to which `main` is then moved without a merge of its own, and no edit in a clone of depth one.

### Found while looking for the cause of the solver's errors at a rise in the floor

Found 2027-01-01 and 02 by an AI agent (`reports/runout/SILL_MEND.md`, ADR-0054, proposed), on made-up strips only. A second agent tried to refute it and overturned one of its conclusions. No person has reviewed it.

318. **Why the solver is late at a sill and early behind pools is largely known, and the one setting that removes most of it cannot be a solver version as it stands.** A surge loses depth on its way to a sill because the solver carries the speed from cell to cell without a slope; behind pools the flux's own diffusion carries thin water over crests, which by the plan's rule is a part of the cause and not a proved one. On seven made-up strips v0.7.0 needs up to 7 % more water than it should at 60 m cells and up to 5 % at 30 m before a sill is crossed, and behind pools it lets water through with 17 to 40 % less. The switches `velocity slopes`, `slopes at rest` and `wide slopes` of `solver_mend.py` together bring the sills within 2.8 % and 0.9 %, and the pools within 27 % at 60 m and 8 % at 30 m, with the grid at four places; fourteen held-back beds agree. But the setting loses twelve of the solver's own tests that v0.7.0 meets (noise on a fast flow decays much more slowly, a stopped deposit creeps, a film ahead changes a front, flow that is not along the grid gets worse twice), sends twice as much over beside a slab on one bed of five, has no compiled form and never ran on a real valley. Gaps 212, 264, 294 and 298 stay as they are. A new solver version is the owner's to ask for.
319. **The early crossing of a pass (gap 252) is not a fault of coarse cells, and no mend is known.** On 3.75 m cells v0.7.0 still crosses, in its first surge, passes 0.10 to 0.16 of the flow's head higher than the independent scheme, and the two move apart as the cells get smaller. A third scheme written by the reviewing agent agrees with the independent one; its program is not in the repository. The water is carried over by the lift that the solver gives a flow at a face for its own speed; without it too little crosses on coarse cells. The bed for a pass with friction that the plan described could not be used, so a pass with friction was not measured.
320. **What is known about rises in the floor comes from one-dimensional strips along the grid, and parts of it from one placing of the grid.** The causes were switched one at a time on three beds with the grid at one place; the hand-over that puts the sill's error "on the way" is one bed and one amount of water. A two-stage step that is sound (`gravity before` with `two stages`) was run only at 60 m and one place, and its tests were not run; the switch `two stages` alone is not a second-order step. At a vertical wall there is no reference: the two schemes settle on 0.75 and 0.82 of the discharge the formula gives. The cost of a step was measured on a busy machine. The figures on noise and on the film of water are from the messages of the tests, not from a record.

### Found while reading the open laser scans of the corridor (numbered from 321)

Found 2027-01-01 by an AI agent (`reports/bed_evidence/RESULTS.md`, section 14). No person has reviewed it.

321. **Beside mapped works no finer elevation data can get a finding, and that closes a place where the beds differ.** By the plan (`reports/bed_evidence/PLAN.md`, A3.7) river from 1 km above to 300 m below a mapped dam or hydropower site is not judged, nor three pieces at a bridge. At km 47.34 to 48.78 the works are two stretches of an underground headrace tunnel, laid by the middle of their outline 275 and 456 m off the river, and a footbridge; no dam or weir is mapped there. That takes out the whole of km 48.18 to 48.36, where `patch-breach` and `lower-of-two` differ by 16 m, so NASA's 8 m strips cannot give a finding there either. In all 18 of the 115 places have too few pieces left to get a finding: this one, the deciding place at km 17.1 to 18.3, and 16 of the deep cuts. The finding with the works counted in is recorded beside, as the plan says. Whether a tunnel should count is open: the rule was not changed after a height had been seen.
322. **The copy test takes real ground on a flat valley floor for a copy of a 30 m model.** Amendment 2's box of 80 m marked 87 cells of the gorge's laser scan at about km 47.8 to 48.0 as AW3D30, because there two honest measurements differ by an even amount; 67 cells of the Betrawati scan were marked too. A laser scan copies nobody. Marked cells become gaps, so the test can cost readings where the floor is wide and flat; the lowest height left can then lie beside the river and higher: 3 m at km 47.85. For the scans it made no difference to the outcome. The rule was left as it is, because a real height had been seen by then.
323. **Why the gorge scan does not fit the radar is not known.** It lies 12 to 18 m west against GLO-30, and against SRTM and AW3D30 too, so the radar is not the likely cause; the scan's own survey, its view of trees and cliffs from one side, or slopes that came down in the earthquake of 2015 may be. Fitted on halves of the scan, the sideways shift is 17 to 24 m each time and the height -5.1 to -0.4 m. The control points of the survey and the day of each scan are not published with it, its report states no licence where its page says CC0, and nobody was asked. Even with the answer the scan would judge none of the ten places under it (gap 321, and no heights at eight of them).

### Found while comparing the solver with a measured flood as long as the corridor (numbered from 324)

Found 2027-01-02 by an AI agent (`reports/runout/LONG_FLOOD.md`). A second agent tried to refute it and found eleven faults, which were mended or are said there. No person has reviewed it.

324. **The solver has met one measured flood of serac's own length, and its error there neither stayed nor foretold itself.** Teton Dam, Idaho, 5 June 1976: water over a plain and down a river, 180 km by the report's river miles and 138 km by straight lines from place to place. With one friction taken from the survey's own estimates and 60 m cells, solver v0.7.0 brought the front 0.4 h late after 9 miles, 0.4 h early after 31 and 7.0 h late (32 %) after 112. Over the range of those estimates the last arrival was 0.6 to 15.3 h late (120 m cells). The run that is on time at two gauges far down is 1.8 h early in between. 60 m cells were 1.7 h later than 120 m cells there, so the result has not settled with the size of the cells. No run was inside the error of the measurement at more than 5 of 10 places. The errors allowed are the author's, the author had seen the arrivals, the gauges' clock may be one hour off, and the sources contradict each other on the outflow at the dam. It says nothing about rock, ice or a gorge, and **it validates nothing** (`reports/runout/LONG_FLOOD.md`).
325. **A river bed that starts dry, and that the ground data hold too high, makes a long flood late by hours.** In the Teton comparison a start on the flowing river brought the front near Shelley 2.6 h (120 m cells) and 3.1 h (60 m cells) earlier than a start on dry ground. That river needs more than the 72 hours it was given to become steady: on 60 m cells its own slow rise near Blackfoot passed the 0.1 m that counts as an arrival, 10 hours before the flood came. The elevation data show the water surface of the day they were flown, and a mean over a cell lifts a narrow channel further: the model's ground at four river sections was 4 to 7 m above that surveyed in 1976. The corridor runs of serac start on dry ground too. What either does there has not been measured, and the figures must not be carried over to a steep valley.
326. **The peak of a long flood came far too early and too large, and a discharge read from cell centres misses water.** In the Teton comparison the largest discharge passed two gauges 14 and 24 h before the measured one and was 1.8 to 1.9 times as large, though the front there was late: the model has no fields, canals or banks that hold water back, and filling the hollows of the ground takes away more storage than the whole flood. The sum of the momentum along a line also missed 6 to 14 % of the water that had crossed it on 120 m cells, and up to 7 % on 60 m cells; the scripts of that comparison now use the balance of water. serac's own recorder (`member_outcome.py`) makes its discharges from the same cell values, averaged over a stretch of the valley and with the speed in place of its part along the valley. Nobody has compared it with a balance of water.

### Found while mending how late records are treated (numbered from 327)

Found 2027-01-01 by an AI agent; ADR-0056 (proposed) says what was decided. No person has reviewed it.

327. **The sign of life does not say how many records came twice, late or with other samples.** The detector stage counts them and logs the first of each kind and then each hundredth. The contract `sign-of-life` has no field for them, and it was not changed. It would need, on each of its `streams`, something like `records_repeated`, `records_late` and `records_replaced`.
328. **How the stub treats late and overlapping records was tried on made-up feeds only, and its new numbers are guesses.** No real station, server or Redis took part. That the record that came last is believed, that a backfill older than all that is held may give a late detection, and the 600 s, 1,800 s, 64 runs and 4 rates that are held are all choices of an AI agent. Since 2027-01-02: a new run read back a full topic of 100,000 records from a real Redis in 27 s on a busy Mac, with a beat at least every 0.2 s; with records shorter than 1 s it may be long enough for the chain to call it dead.

### Found while judging one candidate for the next solver version (numbered from 330)

Found 2027-01-02 by an AI agent (`reports/runout/CANDIDATE.md`); ADR-0057 (proposed) gives the recommendation. A second agent tried to refute it. No person has reviewed it.

330. **One candidate for a next solver version was built and judged, and it is not ready.** The candidate is two switches of `solver_mend.py`, off by default: both velocities get a limited slope in a cell, and the momentum along a face goes with the water that crosses it. It was frozen before held-back beds were run, and judged by limits that were fixed before it was built (`reports/runout/CANDIDATE.md`, ADR-0057, proposed). It brings every sill's limit inside the plan's bound on fourteen made-up sills, and in valleys with sides it is nearer to the second program in 87 of 99 runs, by a tenth of the error at 30 m cells and a fifth at 15 m. But in fast flow it makes noise grow: over five lengths of the solver's noise test, at Froude numbers of 2 and 4 on a level floor without friction, noise in the depth grows to 1.2 to 8 times, where v0.7.0 leaves at most 19 %; the test's one length does not show it, and a second agent found it. The reviewing agent saw single waves grow up to 16 times, already at a Froude number of 1.5, and none with a second stage in time, which costs 2.5 times as much a step. The one measured flood (Malpasset 1959, friction of other modellers, nothing adjusted) arrives 8 to 19 points earlier between the first water at the transformers; the least water that crosses a pass moves to the late side by up to 8 hundredths of the head; pools are not mended; one slab beside a drop sends twice as much over at one placing; and seven of the solver's 549 tests are lost, three of them of noise on a fast flow, while ten are gained. It has no compiled form and never ran on real ground but for that flood. Gaps 306, 318 and 319 stay as they are. A new solver version is the owner's to ask for.
331. **What the one measured flood says about v0.7.0 is less sure than it read.** With the momentum along a face carried by the water that crosses it, in place of HLL's average of the two sides, and nothing else changed, the Malpasset flood at 60 m cells reaches the second transformer 8 points earlier and the third 6 points earlier (`reports/runout/CANDIDATE.md`, section 3, column 2). One reading is that the 3 and 7 % of gap 312 rest in part on momentum that v0.7.0 trades between neighbouring columns, which slows the deep middle of a valley (gap 306). That is not shown: the difference between v0.7.0 and the candidate of gap 330 does not shrink from 60 to 30 m cells, as an error of the scheme should, and read at half a metre of water instead of at the first water the candidate is nearer to the measurement at the second transformer and further at the third. So the flood neither confirms v0.7.0's scheme nor refutes the candidate's; whether the friction, the ground at 10 m or the measured times explain the differences was not looked into. One flood, one friction law, a made-up grid of 60 and 30 m.
332. **In a valley with sides at 30 m cells, a better scheme for momentum gains next to nothing along the grid.** The candidate of gap 330 takes 11 to 59 % of the lateness along the grid at 15 m cells and at most 18 % at 30 m, and of eleven runs in steep valleys that never arrive at 30 m nine still do not. At 30 m the cells cannot draw the valley, and no solver version of this kind cures that. In a steep V the candidate also uncovers the second of the two errors that offset there: its discharge in the closed case with sides of 1.0 is 5 to 10 % above the exact one, because the factor on gravity does not count the sides beside the lowest line (gap 273, left as it is). Why one slab sends more over and why the flood moves by more at 30 m than at 60 m were not looked into. Valleys ran at 30 and 15 m against one second program; rises on strips along the grid only.

### Found while trying a mesh that follows the valley (numbered from 333)

Found 2027-01-02 by an AI agent (`reports/runout/VALLEY_MESH.md`, ADR-0058, proposed), on made-up valleys only. A second agent tried to refute it. No person has reviewed any of it.

333. **A mesh that follows the valley is right where the square grid is late, but only as well as its line is drawn.** A prototype (`src/serac/models/runout/valley_mesh.py`, used by nothing) solves the equations of v0.7.0 on cells along a winding valley. On 13 made-up valleys, with bends down to half a valley width, a widening, a join, a climb over a bank, a rise, a drop and a pool, cells of 30 x 10 m are within 5 % at the last station, where v0.7.0 at 30 m has a median error of 10 % and up to more than four times the right time. A line that wanders by 10 m to either side makes cells of 60 x 20 m 7 to 22 % late, and those of 30 x 10 m 2 to 11 %. Nobody has a way to draw a line that well from heights every 30 m on real ground, and cells that follow such a mesh need heights between them (gap 268). Gaps 306, 208 and 269 stay open.
334. **The prototype misses its own plan's limits for a solver.** Cells of 30 x 10 m take 4.5 times the wet cells times steps of v0.7.0 at 30 m (the plan allowed 1), and steady flow in a steep V is 2.5 % too little on them (the plan allowed 1 %). Cells of 60 x 20 m are cheap and nearer than v0.7.0, and miss in a narrow gorge, by 15 %. The width of the cells has to follow the valley, and no rule for that is written or tried. It has no entrainment, no start from a slope above the valley, no recorder for an ensemble, and refuses a valley that loops back on itself. Turning the map moves its arrivals a little, by up to 0.3 points on cells of 30 x 10 m and 0.9 on 60 x 20 m, because it limits the slopes of the speed in the map's directions and not the valley's; the reviewing agent found that, and the cure is known and not built in.
335. **Every judge of bends is a program by the same author on ground given by a formula.** The finest mesh and a scheme on square cells agree within 1 % on nine winding or uneven valleys, and the second agent's own program on a bend of its own agrees as well. They share the equations, one pair of friction values in the recorded runs, and the smooth ground. No measured flow in a bend was compared, and nothing ran on real ground.

### Found while the owner's questions were collected (336)

336. **Two mapped hydropower features on the river are not counted as works.** The comparison of the river beds with finer heights skips river near dams and hydropower works (gap 321). Its code takes a mapped feature only if it is tagged as a dam, a weir or a waterway under construction, or is named as a dam or headworks. The committed OpenStreetMap extract of 3 September 2026 also holds the weir of the Upper Trishuli-3 project, three ways near km 38.1 tagged otherwise, and a site named for the Upper Trishuli-1 project from about km 48.8 to 49.5; neither is counted. Today the project's tunnel flags the river at the weir and at km 48.18 to 48.36. If a tunnel stops counting, the weir's river would be read as ground unless it is counted by name, and km 48.18 to 48.36 would open only while the site is left uncounted. Nothing was changed; found by an AI agent by running the code's own flagging, not by looking at the places.

### Found while the page of the owner's questions was reviewed

Found 2027-01-02 by an AI agent. No person has reviewed it.

337. **Once, a live feed that was stopped in order read as alive afterwards.** Partly closed 2027-01-02: the cause is found and mended. In GitHub's checks of pull request 110 `test_killed_at_every_stage_nothing_is_lost` failed once: the supervisor had stopped and said so, but `serac stream feed-status` answered 7 ("alive, but its supervisor is not") where 4 ("stopped") is right. A stop that came just as the feed began to write in its state file left that write open, so the last line, that it had ended, could not be written. A test that stops it at each step failed on the old code and passes now. Left: a stop in the moment between opening the file and the start of the feed, or at the very beginning of ending, each less than a millisecond, still writes nothing. The status is then wrong for about three beats and after that says that nobody listens; no record is lost by it.

### Found while rehearsing the trial of the chain on a real Redis

Found 2027-01-02 by an AI agent ([`docs/CHAIN_REHEARSAL.md`](docs/CHAIN_REHEARSAL.md)), with made-up servers and signal on one Mac. No person has reviewed it.

341. **After a Redis has lost its data, a detection can get a second alert.** The feed asks for the lost records again, the detector decides about them again, and the alert stage finds no earlier alert, because what was sent is looked up on the bus only. In the rehearsal 9 of 12 detections got two alerts. Both have the same identifier, and differ in the time of sending and in the text built from it. Whoever receives one has to know that; nothing says so to them. Whether the alert stage should remember outside Redis what it sent is not decided.
342. **No program checks the settings of Redis.** A Redis without `appendonly`, with a limit of memory that is too low, or with a policy that throws messages away is taken as it is; the page for the start asks a person to look. A full one is seen: the chain says that nobody listens, and the supervisors wait until it has room. Two trials that start on one empty Redis within some seconds are refused on one computer and for one user only, and only if both name it in the same way; later the second is refused because the Redis is not empty.
343. **What the rehearsal of the trial could not show.** Four days: the longest run took a little over three hours at half the real rate, and the rest is multiplied up. Redis writing its file anew with a full topic, with the memory and disk that this takes. A kill of the detector with a full topic in a running chain; reading it back was measured apart, 27 s. Linux, a power cut, a full disk, a clock that jumps, a computer that sleeps. The real servers: which stations each has, and how they take a feed that comes back after a kill.

### Found while asking what the solver's error does to the forecast's own promise (numbered from 338)

Found 2027-01-02 by an AI agent, on made-up valleys only, in two worlds that both take the solver's equations as the truth (`reports/runout/FORECAST_WORTH.md`, ADR-0059, proposed). A second agent tried to refute it and wrote its own small version. No person has reviewed it. Nothing here is about a real flow, and nothing was run on the corridor.

338. **With solver v0.7.0 the planned forecast would not keep its own promise on ground with sides or drops.** A forecast gives an early and a late bound that are each to be missed 5 % of the time. The spread of volume and friction does not drown the solver's error: with the truth's late bound four times its early one, a solver that is 20 % late everywhere has its early bound missed 13.5 % of the time, and the bound is missed more than 10 % of the time from a lateness of about 13 % (9 % for a volume class within a friction regime). With the errors as recorded, in valleys of 6 to 12 made-up reaches: where every reach has sides along the grid, the early bound from 30 m cells is missed 15 % of the time, and about 30 % across the grid; at 60 m cells the runs mostly do not arrive, and across the grid or at 45 degrees most do not at 30 m either, so there is no 5 % bound and the share that arrive is wrong by nearly all of itself; drops break the late bound, which is missed about 10 % of the time. Even ground keeps the promise, and one sill or one pass breaks no bound. The registered grid allowance removes an error that the 30 m runs do not share and nothing of the one they do. Widening would give away 30 to 43 % of the early time on every path. How much of a real path is of which kind is unknown, so this is no error of a forecast. Closing it takes a solver that meets the requirement of ADR-0059, and whether the ensemble is run before that is the owner's (Q3 to Q5).

339. **A forecast that is restricted to the simulations matching an arrival seen upstream is far more fragile than an unrestricted one, and no requirement on the solver covered it.** Its bounds are about 1.5 apart and not 4. With the solver right down to the place seen and wrong by one factor below it, an error of 5 % takes a bound from 2 to 3 % up to about 10 %, and 10 % takes it to 26 to 39 %, for a window of 5 % either side; the tolerance is about the half-width of the window. That is for an arrival seen at the first place of a valley, the worst case; seen half way down, 5 % leaves the bound missed about 4 % of the time, and at three quarters even 10 % does (the reviewing agent's own world). With the recorded errors, also from the first place, one side is missed more than 30 % of the time in 27 % of valleys where one reach in four has sides (30 m cells) and in half of the valleys of mixed ground. Two branches are put in the wrong order in 41 % of pairs when one has sides and the other drops and their true medians are 10 to 20 % apart. The work on a next solver (`claude/solver-candidate`) judges a candidate by whether its mean error in valleys falls by a third and its worst is no worse; a candidate can do that and be far outside 5 %. ADR-0059 proposes an absolute requirement instead (every arrival within 5 %, no run that never arrives, the limit of a rise within 3 %, and errors on two beds within 3 points for a restricted forecast). It is proposed and binds nobody.

340. **What the two made-up worlds could not show, so that four of their answers rest on a convention.** (a) How the solver's error in a valley with sides changes with volume and friction is measured by nobody: its record has eight valleys with one pair of friction values, and the real runs of this work were on two strips without sides. So whether the error at a place is the same for every simulation, which decides how much of it the bounds feel at 60 m, is not known; at 30 m it does not matter, because the mean of the recorded errors is not zero. Nor is the width of the spread on a real path known: on two short strips run for real the truth's late bound was about twice its early one, in the cheap world four times, and for the narrower spread a solver has to be within 3 % and not 5 %. (b) The error of the limit of pools, 17 to 40 %, was laid on only at one rise and not in valleys of pools, so what pools do to a share along a path is not shown. (c) The stored limits are in per cent of the depth of a release; whether an error of a limit far down a path acts on the head of the flow or on its depth is not known, and the tolerance differs by a factor of two (5 or about 2.5 %). (d) "The registered forecast" of the work has the grid's allowance and not the second bed's, so the real bounds are wider by an unknown amount. (e) The cheap world's speeds are not those of a flow, and its slowing close above a sill is gentler than the stored runs. The tests make again the sweep, the widths, twelve valleys and the summaries of the real runs; the families, the share, the branches and the restricted forecast are not recomputed by any test.

### Found while attacking the alert and the loss figure (numbered from 344)

Found 2027-01-02 by an AI agent (`docs/ALERT_AUDIT.md`). No person has reviewed it.

344. **An alert does not say that the places it does not name are unknown.** It names every place that the forecast lists. It does not know which other places the valley has, and says nothing of them. Only when the forecast lists no place at all does it say that this is not a statement of safety, and its headline then says "no transect reached". The loss table says "the model does not reach it" of a place that the forecast does not list, which is more than it knows. A reader at an unnamed place can take the silence for safety. Mending it changes what every alert says, which a person has to decide. A sentence is proposed in `docs/ALERT_AUDIT.md`.
345. **A dam-breach surge without a date is as young as the forecast, not as the event.** serac announces it for six hours after the forecast was **issued**. A forecast issued today about an event of years ago gives an alert that a dam may have formed. Counting from the origin would mend that, and would also silence a real dam when a forecast is issued late. Which is worse is for a person to say.
346. **What the two doors take on trust.** The name of the forecaster is a word in a file, and nothing signs a forecast. Free text in `assumptions`, in the label of a surge and in the notes of a detection goes out as it is, whatever it says. An `Actual` alert can be built without a signature, and then cannot be withdrawn: no model may say `Actual` today. Where the forecast has a lead time of its own, a scenario's is not used, so two scenarios with different lead times give the same loss; the row of each asset says which was used.
