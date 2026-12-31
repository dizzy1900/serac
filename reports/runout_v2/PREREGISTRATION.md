# Runout forecast statistics v2, and the ensemble that feeds it: preregistration

Written 2026-12-24 on `feat/m4-forecast-v2` (cut from `feat/m4-solver-bank-flux` at `deb5e57`), and
committed before any v2 code, any member run and any fitted model.

> **NOT r.avaflow.** Every flow number this design will produce comes from `serac-swe-voellmy`
> v`____` (blank until launch, section 10), a single-phase depth-averaged Voellmy-Salm solver
> implemented in this repository. Cross-validation against r.avaflow is outstanding.

**What this is.** A design, with its decisions and their reasons, for (1) how serac turns an
ensemble of solver runs into a forecast, (2) what that forecast is guaranteed to cover, (3) the
gates that check it, and (4) the next ensemble. **No ensemble was run and no model was trained to
write it.** The present solver is known to be wrong (`RELEASE_STATUS.md` gaps 74 to 76) and the
v0.2.0 member outputs are not on this machine.

**Three kinds of number appear below, and each is marked.** *[measured]* comes from a committed
artefact of another study, which is named. *[exact]* follows from probability theory under stated
assumptions. *[planned]* is a target or an estimate. Planning figures taken from the low-friction
study describe a superseded scheme and are used only to size the design.

**Vocabulary.** "Calibration" in this file means one thing: whether stated frequencies match
realised frequencies. It never means adjusting a parameter to an observation. Nothing in this
design adjusts any parameter to Langtang.

## 1. The question a forecast answers

At forecast time serac knows the corridor. It may know a release-volume interval from M2, though
M2 currently refuses for Langtang (`reports/e2e/langtang-lhende-2026.md`). Later it may know when
the flow passed an upstream transect. It does not know `mu`, `xi`, the entrainment coefficient, the
ice fraction or the release band.

The solver is deterministic: one parameter vector gives one outcome. So the uncertainty in a
forecast is the uncertainty in the parameters nobody knows, pushed through the solver:

    P(outcome in a set | what is known) = prior mass of {parameters consistent with what is known
                                                         whose run lands in that set}

**v0 answered a different question.** Its quantile heads took all eight inputs, friction included,
and predicted quantiles of a deterministic function of them. Its "5 to 95 %" interval was therefore
the network's own error at a friction value that no forecaster will ever have. The coverage gate
scored that. Fixing the four confirmed defects would give a correct implementation of the wrong
quantity.

## 2. Decision 1: the forecast method

**Decision. A v2.0 forecast is computed directly from the stored ensemble, by selecting members and
taking order statistics. It uses no neural network and no fitted model.**

| Option | What it would estimate at 500 members | Finite-sample guarantee | Verdict |
|---|---|---|---|
| Neural surrogate (corridor FNO + transect regressor), as v0 | Outcome at a known friction, with intervals for its own error. About 160 members to learn a 7-parameter to 400-bin map with a discontinuity at the reach limit. | Only after a held-out split: 34 calibration members in v0. | **Not used.** Wrong quantity, too few members, and all four M4 defects were in its plumbing (heads, checkpoint, post-hoc correction, resolution input). |
| **Selecting and ranking ensemble members** | The forecast distribution of section 1, directly. Every published quantile is the output of an actual run. | **Exact, using every member, with no training** (section 3). | **Adopted.** |
| Gaussian process emulator | A smooth interpolant per scalar outcome. Needs a separate reach classifier and a censored likelihood. | None of its own; needs conformalising on held-out members. | Deferred challenger (2.8). |
| Quantile or survival forests | Adaptive weights over members. With one known input (volume) this reduces to the window of 2.3. | As above. | Deferred challenger (2.8). |
| Running the compiled solver live | One run per parameter vector. A corridor-length member took 15 to 134 s at 60 m *[measured: `reports/runout_range/results.jsonl`, branch `study/m4-low-friction-range`]*, so the first transect is reached in seconds but a distribution needs hundreds of runs. | Same as the ensemble, if runs are drawn from the same prior. | Not the first forecast. A later extension of the stored ensemble (2.8). |

Speed does not decide this. A forecast from a stored table is a filter and a sort over a few hundred
rows. What decides it is that the order-statistic forecast estimates the right quantity, carries a
guarantee at this sample size, and has no component that can fail silently.

### 2.1 Outcomes recorded per member and transect

The **horizon** `H` is 21,600 s (5.4). A transect's **slab** is every cell inside the corridor mask
whose centreline chainage is within 125 m of the transect's. The **front** is the furthest chainage
with depth above 0.5 m.

| Status | Definition |
|---|---|
| `arrived` | Depth in the slab first exceeds 0.5 m at a time `t <= H`. `t` is the arrival time. |
| `stopped_short` | No arrival, and the front advanced by less than one cell in the last 1,800 s of the run. |
| `censored` | No arrival by `H`, and the front advanced by at least one cell in the last 1,800 s. Nothing is known about this member after `H`. |
| `failed` | The run did not complete. |

An arrival time is never filled in for a member that did not arrive. v0 stored 0 s there.

### 2.2 The prior, and the two mobility regimes inside it

**The prior a forecast uses is the density the ensemble was drawn from** (5.1), so every member
carries equal weight and no reweighting is needed.

Two regimes are reported separately throughout: **A**, `mu` below 0.02, and **B**, `mu` from 0.02
to 0.30. Which one a real flow belongs to is the largest unknown, and the model cannot predict it: a
low `mu` stands in for pore pressure and melt that the solver does not resolve (the low-friction
study's `REPORT.md`, "Limits of this study").

The share of the prior in each regime is a convention, not knowledge. Log-uniform `mu` from 0.001
to 0.30 puts `ln 20 / ln 300 = 0.525` in A and 0.475 in B *[exact]*. Moving the lower bound to
0.0001 would make that 0.66 and 0.34 without any new evidence. So:

- every forecast states the two shares in `assumptions[]` and calls them a convention;
- every arrival and depth interval is published for the whole prior **and** for each regime alone;
- the limits on a reach probability span both regimes (2.4).

### 2.3 Selection: what "consistent with what is known" means

- **No volume known.** All members. This is the prior predictive and its confidence tier is
  `unqualified`.
- **A volume interval `[a, b]` from M2.** Members whose release volume lies in `[a, b]`. If fewer
  than 128 members qualify, both ends are widened by 5 % steps until 128 do, and the widened
  interval is what the forecast reports as its input. With 640 members, 128 is a window of about
  a factor of 1.3 either side of a central volume *[exact]*: a tighter estimate from M2 cannot be
  honoured, and the forecast says so. If `[a, b]` lies wholly outside the design's
  volume range, no forecast is built and the caller gets an error. If it lies partly outside, the
  forecast is built on the overlap, says so, and is `unqualified`.
- **An observed arrival window `[o_lo, o_hi]` at an upstream transect.** Members whose simulated
  arrival there, widened by the grid allowance of 3.4, overlaps the window. "Not yet arrived by
  time `t`" selects members that arrive later than `t` or not at all.
- **No member matches an observation.** The forecast says the observation is outside the ensemble's
  support, falls back to the selection without it, and is `unqualified`. This is a detected model
  failure, not a missing feature.

Selection uses parameters and simulated upstream arrivals only. It never looks at the outcome
being forecast.

### 2.4 Reach is a probability

For each transect, among `n` selected members let `a` have arrived and `f` have failed, with
`n_s`, `a_s`, `f_s` the same counts inside regime `s`.

- `best` = `a/n`.
- `low` = the smaller of the two regimes' Clopper-Pearson 95 % lower limits on `a_s/n_s`.
- `high` = the larger of the two regimes' Clopper-Pearson 95 % upper limits on `(a_s + f_s)/n_s`.
  A failed member counts as a possible arrival.
- The notes give the sampling limits on `a/n` itself, and the share of members still `censored` at
  `H`. The probability is of arrival **within `H`**. The forecast says nothing about arrival after
  `H`.

`low` and `high` are wide on purpose. They say what the probability would be if the flow were known
to be in one regime or the other, which is the uncertainty that matters and that sampling limits
alone would hide.

Every transect gets a reach probability, including those the flow probably does not reach. v0
dropped any transect below a 0.5 threshold, so a 40 % chance of arrival was published as silence.

### 2.5 Arrival, peak depth and runout

**Arrival time, given arrival within `H`.** Sort the `r` arrival times of the selected members and
put `k = floor(0.05 * (r + f + 1))`. The lower bound is the `(k - f)`-th smallest and the upper
bound the `(k - f)`-th largest: a failed member is counted as if it had arrived earlier than every
other member for the lower bound, and later than every other for the upper. Each is then widened by
the grid allowance (3.4). `best` is the median.

- The same two bounds are computed inside each regime and written in the notes: "if regime A,
  `x` to `y` min; if regime B, `u` to `v` min".
- With 1 to 18 arrivals no 5 % bound exists. The minimum and maximum are published, `best` is null,
  and the level actually guaranteed, `1/(r + 1)`, is written in the notes.
- If `f >= k` the lower bound falls back to chainage divided by the solver's velocity cap, and the
  forecast is `unqualified`.
- Every bound is a run's actual output or a stated physical floor. None can be a dead network
  output. A lower bound of 0 min at a transect kilometres downstream is impossible by construction.

**Peak depth, given arrival.** The same construction on the maximum depth in the slab over the run.
It is conditional on the transect being wet and is published only with the reach probability.

**Runout distance.** Order statistics of each member's furthest chainage with depth above 1 m, which
is the quantity v0 published.
A `censored` member, or one whose front left the corridor, enters as a lower bound. If an upper
rank lands on such a member the published `high` is the corridor length and the notes say "at
least".

**Damming.** Null, with an entry in `assumptions[]` giving the reason, until the measured valley
geometry of `fix/forecast-and-avoided-loss` (`valley.py`) is in this tree. After that it is computed
per member from that member's deposit and published as the share of selected members above the
index threshold, with limits built as in 2.4. `cascade.py` is not edited here.

### 2.6 What changes in the contract

`TransectArrival.arrival_time_min` is required, so a transect with a reach probability but no
arrival interval cannot be expressed today. v2 adds one optional list, `transect_reach`, to
`CascadeForecast`: transect id, reach probability as a `Range`, horizon, censored share and the
member counts. It is additive, moves `FORECAST_CONTRACT_VERSION` from 0.2.0 to 0.3.0 and
regenerates `contracts/cascade-forecast.v0.json`. Alerting and M5 keep reading `transect_arrivals`.
**This needs the owner's agreement before it is merged**, because other open branches build
against 0.2.0.

`ForecastModel.provenance` stays `surrogate` and the name becomes `serac-swe-voellmy-ensemble`. The
numbers are solver outputs, but the forecast is a statistical summary of stored runs and not a run
for this event, so `simulator` would overclaim.

### 2.7 What happens to the v0 surrogate

- `reports/runout/surrogate.pt` and `surrogate_metrics.json` stay byte-unchanged as v0.2.0 evidence.
- `RunoutSurrogate.predict()` refuses to build a forecast when the checkpoint's solver version is
  not `SOLVER_VERSION`, unless the caller passes an explicit override, and then the forecast is
  `unqualified` and says SUPERSEDED.
- M4-2, M4-3 and M4-7 are fixed with regression tests even though the class is retired, because
  callable code with known defects is a trap. On this branch the loader already tolerates the
  `_metadata` key; `save()` still writes it and no round-trip test exists.
- M4-1 is not repaired in the network. The construction is replaced.

### 2.8 When a fitted emulator may come back

Not in v2.0. Each condition below is fixed now so that it cannot be argued afterwards.

1. An ensemble for the current solver exists and passes the member gates of section 4.
2. A learning curve of the order-statistic forecast at 64, 128, 256 and 512 members is reported
   first. If bounds have stopped moving, an emulator has nothing to add.
3. The emulator is scored on the verification block (5.3) for volume windows narrower than a factor
   of 1.3 either side and for forecasts conditioned on an upstream arrival, which is where the
   stored ensemble runs short of members. Scores are CRPS for log arrival given arrival, and the
   Brier score for reach.
4. It is adopted only if CRPS improves by at least 10 % at three of four transects **and** each
   one-sided miss rate stays inside the acceptance regions of section 4.
5. Arrival is modelled as censored: a reach model plus a conditional model, or a censored
   likelihood. Zero-filling and dropping unreached members are both forbidden.
6. Every quantile it emits either is an exact order statistic or has a non-zero gradient to its
   parameters at initialisation and after training on a synthetic set. A test asserts this.
7. Its inputs are design dimensions only. Grid resolution is not an input.
8. Training is exercised on synthetic data with known answers, labelled `provenance: synthetic`,
   generated in tests or kept under `tests/fixtures/synthetic/`.

A neural operator has one legitimate use that the stored ensemble cannot serve: generalising across
terrain to a corridor with no ensemble. That needs members from more than one corridor and is out
of scope here.

**Extending the stored ensemble with live runs** is compatible with this design: new members drawn
by the same rule from the same prior, restricted to what is known, keep the guarantee. It needs the
solver in the alerting image and is not part of v2.0.

## 3. Decision 2: calibration, and what is and is not guaranteed

### 3.1 What is guaranteed

All three statements are theorems about **the simulator at 60 m under the stated prior**. They need
one assumption, which the design makes true by construction (5.2): members are independent draws
from the prior.

1. **Each bound, separately.** A new draw from the prior restricted to the selection, run through
   the same solver, falls below the lower bound with probability at most `k/(r + 1) <= 5 %`, and
   above the upper bound with probability at most the same. This is the order-statistic argument
   behind conformal prediction (Vovk, Gammerman and Shafer 2005; Lei et al. 2018). It holds among
   members that arrive, because conditioning on a class keeps the draws exchangeable within it.
2. **Each regime, separately.** The same holds for the regime bounds of 2.5, for a truth drawn from
   that regime, wherever the regime has 19 or more arrivals.
3. **Reach.** A Clopper-Pearson interval covers the true reach probability of the population it was
   computed on, the whole prior or one regime, with probability at least 95 % (Clopper and Pearson
   1934).

Selecting on a simulated upstream arrival keeps statement 1 exact when the selection window is
exactly the error window: a truth drawn from the prior and observed with an error uniform over that
window (Wilkinson 2013). The grid allowance widens the selection beyond that, and G-twin tests the
result instead of assuming it.

How good a 5 % bound is at a given sample size *[exact; Wilks 1941, Vovk 2013]*. For `r` arrived
members, the bound's true miss probability over repeated ensembles has a Beta distribution:

| Arrived members `r` | Rank `k` | Mean miss | 95 % of ensembles miss no more than |
|---|---|---|---|
| 19 | 1 | 5.0 % | 14.6 % |
| 39 | 2 | 5.0 % | 11.6 % |
| 100 | 5 | 5.0 % | 8.9 % |
| 130 | 6 | 4.6 % | 7.9 % |
| 200 | 10 | 5.0 % | 7.7 % |
| 400 | 20 | 5.0 % | 6.9 % |

Fewer than 19 arrived members cannot support a 5 % bound at all.

### 3.2 What is not guaranteed

- **Coverage of reality.** The guarantee is about the simulator. Nothing computed from an ensemble
  can bound the difference between the simulator and a real flow.
- **A prior that is wrong.** If real flows concentrate where the prior is thin, with a density at
  most `rho` times the prior's, each side's miss probability is bounded by `rho` times the stated
  one *[exact]*. A truth that is always in regime A gives at most 9.5 % a side for the whole-prior
  interval, and one always in regime B at most 10.5 %. That is why the regime intervals are
  published beside it.
- **Coverage at one particular parameter vector.** No distribution-free method gives that with
  finite samples (Foygel Barber et al. 2020).
- **Joint coverage across transects.** Each transect is covered separately.
- **Anything after `H`.**
- **The central value.** `best` is an estimate with no guarantee.

### 3.3 The model-error statement every forecast carries

Every forecast carries exactly one of two sentences in `assumptions[]`, and a forecast with neither
fails validation.

> **S-none.** No model-error term. Each interval is the spread of serac-swe-voellmy v`X` at 60 m
> under the stated prior, widened only by the measured 30 m to 60 m grid factor. It contains no
> allowance for the difference between this simulator and a real flow.

> **S-term.** Model-error term: arrival bounds are multiplied by `exp(-d_early)` and
> `exp(+d_late)`, measured on `n` reference events other than this one (`<report path>`).

**v2.0 ships S-none.** S-term may replace it only when the multi-event benchmark
(`feat/m4-hindcast-benchmark`) supplies `d` from at least five events, none of which was used to
set a prior bound, under a rule preregistered there.

Known directions of bias are listed beside it whichever sentence applies: release at rest and the
unmodelled fall from the detachment make modelled arrivals **late**; momentum lost at grid corners
makes them **late**; downhill creep of a resting layer makes them **early** unless solver v0.4
removes it. **Under S-none the published early bound is not a safe earliest time for a real
flow.** A consumer that issues warnings from it must know that.

### 3.4 The grid allowance

From the paired 30 m block (5.3), at each transect, over pairs where both runs arrive:
`g_early` is the order-statistic 90 % bound on `ln(T60/T30)` and `g_late` the same on
`ln(T30/T60)`, each floored at zero. Lower bounds are multiplied by `exp(-g_early)` and upper bounds
by `exp(+g_late)`, capped at `H`. A transect with fewer than ten such pairs takes the largest
allowance of any transect and is flagged. This is measured, not guaranteed. It is grid
sensitivity, not convergence: the gorge is under 60 m wide in places and the elevation model is
30 m, so neither grid resolves it.

### 3.5 The calibration report

One row per transect, population (whole prior, regime A, regime B) and selection, written to
`reports/runout_v2/calibration.json` and rendered to markdown from it:

selected, arrived, stopped short, censored, failed; reach probability with its limits; rank `k`;
lower and upper bound before and after the grid allowance; the Beta 95 % limit on each side's miss
probability; **lower misses and upper misses as separate counts**, cross-verified (4, G-cov) and on
the verification block (4, G-ver), each beside its acceptance region.

The file holds numbers only. It holds no pass or fail flag.

## 4. Decision 3: gates

Rules for every gate: the verdict is recomputed from numbers and from threshold constants in code;
the recomputation in `src/serac/validation/` is written separately from the forecast module and
does not call it; no stored boolean is read; thresholds of the brief are not loosened; nothing is
added to CI's `--allow-unmet` list. An *error* means broken. A *criterion* means a target of the
brief or of this file is not reached.

| Gate | Checks | Fails when | Kind |
|---|---|---|---|
| **G-prereg** | this file, with the values of section 10 blanked again, is byte-identical to the version first committed | the design was edited after seeing results | error |
| **G-design** | every member's parameters recomputed from seed and index equal those in its `run.json`; every design index is present as completed or failed; none extra | members were added, dropped or redrawn | error |
| **G-solver** | library manifest, every `run.json` and every forecast name the same solver version and source hash, and both equal the tree's | the solver moved and the library did not | criterion when the recorded version is listed as superseded, else error |
| **G-refuse** | building a forecast from a library whose solver version is not `SOLVER_VERSION` raises unless overridden, and the override forces `unqualified` and SUPERSEDED | a stale library can be used silently | error |
| **G-member** | per member: mass error at most 1e-9 relative; arrivals at the four transects increase downstream; no velocity clipping after 300 s; end status recorded | a member's numbers are not trustworthy. Flagged members stay in the ensemble | error above 5 % flagged |
| **G-failed** | failed members at most 2 % of the ensemble and of each regime | failures are common enough to move a bound | error |
| **G-rank** | for each transect and population, the count of arrived members strictly below the lower bound, and above the upper, equals `k - f - 1` up to ties | an off-by-one, a wrong axis, or a bound that is not an order statistic. A zero lower bound fails here | error |
| **G-cov** | eight folds by member index. Bounds from seven folds, misses counted on the eighth. Per transect with at least 100 arrived members: two-sided coverage in [0.85, 0.95], the brief's gate, **and** each one-sided miss rate in [0.02, 0.08] | intervals are too wide, too narrow, or one-sided. v0's dead lower head gives a lower miss rate of 0 | criterion |
| **G-size** | every transect whose reach share is at least 0.10 has at least 100 arrived members | too few members to assess the far transects. Triggers the extension of 5.3 | criterion |
| **G-ver** | on the verification block, lower misses, upper misses and arrivals each lie in the exact 99 % region given the library (Beta-binomial for misses; hypergeometric for arrivals) | the library and a fresh block from the same design disagree: a non-deterministic solver, a changed pipeline, or a sampling error | error |
| **G-twin** | each verification member plays the truth. Its volume and its first-transect arrival are each displaced by a seeded uniform log error, of half-width `ln 1.5` and 0.13 (half the log width of the recorded Rasuwagadhi window); the forecast is built from windows of those half-widths around the displaced values; downstream misses are counted per side against the Beta-binomial region | conditioning on volume or on an upstream arrival breaks coverage | criterion |
| **G-grid** | paired 30 m block, per transect: median absolute log ratio of arrival at most 0.10, 90th percentile at most 0.20, at most 3 of 32 pairs disagree on reach | arrival at that transect is not resolved by the grid. Its forecasts become `unqualified` | criterion |
| **G-step** | eight pairs at half the CFL number and eight at a 5 mm dry depth: largest absolute log ratio of arrival at most 0.05 | arrival depends on a numerical setting | criterion |
| **G-repeat** | four members re-run give byte-identical outcome rows | the solver is not deterministic, which voids section 3 | error |
| **G-horizon** | censored share at each transect at most 0.10 | `H` is too short for that transect | criterion |
| **G-bounds** | every published arrival `low` is at least chainage over the velocity cap and above zero; `low < best < high` wherever 59 or more members arrive | a degenerate or impossible interval | error |
| **G-says** | every forecast validates against the contract and states the solver version, NOT r.avaflow, the prior, the selection with its member counts, `H`, and exactly one of S-none and S-term | a forecast hides what it is | error |
| **G-default** | all of the above are evaluated through `predict()` called with its defaults. It has no resolution argument | the scored path is not the shipped path (M4-7) | error |
| **G-load** | `validate-runout` loads the committed library from disk, checks its sha256 against the manifest, builds one forecast and compares it byte for byte with one built before saving | the artefact cannot be loaded (M4-2) | error |
| **G-latency** | p95 of load plus forecast on the default path at most 2 s, the brief's gate | | criterion |
| **G-iou**, **G-mae** | the brief's median inundation IoU at 1 m of at least 0.70, and arrival MAE per transect of at most 90 s, scored on the default path against verification members | see below | criterion |
| **G-evidence** | sha256 of the v0.2.0 ensemble and surrogate files under `reports/runout/` equal a committed list | v0.2.0 evidence was rewritten | error |
| **G-mutate** | tests corrupt each number in the calibration report, the library hash and the solver version in turn, and assert the suite goes red | a gate cannot fail (AG-5) | test |

**G-iou and G-mae will very probably be reported unmet, and that is stated here before any run.**
Both were written for an emulator scored at a known friction. A forecast that does not know the
friction cannot place an arrival to within 90 s when arrivals at one transect span hours, and its
most likely footprint cannot overlap 70 % with a member from the other mobility regime. v0 passed
both on a superseded solver, on a test split in which no member reached past Rasuwagadhi. They
stay in the suite at the brief's thresholds, are not added to `--allow-unmet`, and are reported
twice: for the default forecast, and after conditioning on the first-transect arrival. Whether they
remain promotion criteria is the owner's decision.

**Power, stated honestly** *[exact]*. Where about 620 library members and 124 verification members
arrive, as planned at Rasuwagadhi, G-ver accepts 1 to 14 misses a side: it rejects a bound that
nothing falls below, and detects a true miss rate of 20 % with probability 0.99. Where about 130
and 26 arrive, as planned at Galchhi, it accepts 0 to 5 and detects 20 % with probability 0.42 and
30 % with 0.84. It cannot detect a dead bound in a small cell. G-rank does that deterministically.
With true coverage of exactly 90 %, a scored coverage lands in the brief's [0.85, 0.95] window with
probability 0.75 on 20 members, 0.94 on 100 and 0.99 on 200, which is why G-cov scores every member
by folds and needs 100 arrivals.

## 5. Decision 4: the next ensemble

### 5.1 Priors and their sources

DOIs were resolved through the Crossref API on 2026-12-24 (section 12). The two preprints were read
by the low-friction study, not re-read here; what they say is quoted from its
`reports/runout_range/REPORT.md` (branch `study/m4-low-friction-range`, `15a12bc`). Volume and ice
figures are the attributed estimates in `data/events/langtang-lhende-2026.json` on
`integrate/evidence-and-runout-study`, which is not yet in this tree (5.6, L6).

| Parameter | Range and sampling | Source, and what it does not support |
|---|---|---|
| `mu` | 0.001 to 0.30, log-uniform, one draw across both regimes | see the next two rows |
| `mu`, regime A | 0.001 to 0.02 | Park (preprint, 10.31223/x5250r): at most 0.005. Dahal et al. (preprint, 10.31223/x5rr8v): 0.0041 below the border. **Both were inferred from this event's arrival times.** The floor of 0.001 is the study's lowest grid value and has no source; the study found 0.001 and 0.0025 nearly indistinguishable. |
| `mu`, regime B | 0.02 to 0.30 | The frozen v0 design, which calls it "the published spread" and records no citation. Dahal's upper-reach values, 0.095 and 0.17, fall inside it. **Unsourced until L7 is met.** |
| `xi` (m/s²) | 500 to 6,500, log-uniform | Park: Manning n about 0.021, so about 5,000 to 6,300 at 10 to 20 m depth. Dahal: about 1,300 to 4,000. The lower bound of 500 is the study's choice and has no source. Also inferred from this event. |
| Release volume (million m³) | 10 to 160, log-uniform | Carlà et al. (peer reviewed, first hand, 10.1007/s10346-026-02886-8): from 10 to more than 100, rock only. Park: 18 to 35 from flow heights, and 100 to 160 to explain the seismic force. Wu et al. (preprint): 78. Dahal: 115. Mehraj et al. (preprint): 116 to 123. ICIMOD (agency, "requires validation"): 132. Joshi et al. (peer reviewed, second hand): 152. **Left out:** 200 to 490, a seismic force equivalent quoted second hand, and 233, adopted for a model run in a report that is not peer reviewed. |
| Ice fraction | 0.10 to 0.35, uniform | The record's rock fractions of 0.655 to 0.90. It enters this solver only through bulk density, and is kept so that its effect is measured. |
| Entrainment `c_e` | 1e-4 to 3e-2, log-uniform | No measured coefficient exists for this closure. Park's erosion rate belongs to a different closure. **Unsourced.** A paired block at zero measures what it does (5.3). |
| Release band | base 3,600 to 4,600 m, width 400 to 1,200 m, uniform | A modelling device from the frozen design, not an observation. Depends on the fix to M4-4 (5.6). |
| Critical shear | fixed at 500 Pa | As frozen. No measurement to sample against. |

**The volume range differs from the study's 18 to 120, on purpose.** 120 cuts through Mehraj's own
interval and leaves out two attributed estimates; 18 is a preprint's lower figure while the one
first-hand peer-reviewed estimate starts at 10. The wider range costs members per unit of volume:
the log range goes from 1.90 to 2.77 *[exact]*. A forecast for a volume outside 10 to 160 million
m³ is refused (2.3). This is a library for this corridor at this event's scale, not for the brief's
5 to 300.

### 5.2 Sampling scheme and seeds

- **Independent random draws from the prior of 5.1, not a Latin hypercube or a Sobol sequence.**
  Section 3 and the Clopper-Pearson limits both require independent draws. A space-filling design
  is not exchangeable with a new draw, which the v0 conformal module conceded in its own docstring.
  The outcomes of interest are indicator-like (reached or not, below a bound or not), for which
  space-filling designs gain little in seven dimensions.
- **No oversampling of low friction.** The study proposed two thirds of members below `mu` 0.02.
  Drawing from the prior itself puts 52.5 % there and keeps every weight equal to one, so the
  guarantees of section 3 need no reweighting argument. The members that oversampling would have
  bought are bought with a larger ensemble instead (5.3).
- **Member `j` is a pure function of `(seed, j)`**, drawn from
  `numpy.random.Generator(PCG64(SeedSequence([seed, j])))`. Adding members never changes existing
  ones, so the ensemble can be extended without redrawing.
- Seeds: library `20261224`, verification block `20261225`. The solver has no random state. G-repeat
  checks that.

### 5.3 Blocks, member counts and the precision targets behind them

| Block | Runs | Purpose |
|---|---|---|
| Library | 640 at 60 m | The forecast |
| Verification | 128 at 60 m | G-ver and G-twin. Run only after the library's sha256 is committed. Merged into the library afterwards, making 768 |
| Grid | the first 32 library members again at 30 m | G-grid and the grid allowance |
| No entrainment | the same 32 with `c_e = 0` | The paired effect of the entrainment closure, reported and not used in a forecast |
| Step and dry depth | the first 8 regime-A library members at half the CFL number, and again at a 5 mm dry depth | G-step |
| Repeat | 4 members run twice | G-repeat |
| **Total** | **852** | |

Precision targets *[exact]*, and what they need:

1. **Reach probability: 95 % half-width at most 0.04 for the whole prior and 0.06 inside a regime.**
   At a share of 0.5 that needs 620 members, and about 280 in a regime. 640 members give 0.039, and
   the expected 336 and 304 in the regimes give 0.055 and 0.058.
2. **A 5 % arrival bound at the furthest transect that misses no more than 9 % in 95 % of
   ensembles.** That needs 100 arrived members (table in 3.1).
3. **G-cov assessable at every transect:** 100 arrived members.

Planning counts, from the study's runs with the corrected flux at a four-hour limit *[measured,
superseded scheme]*. Of 60 low-friction members all reached Rasuwagadhi and Syabrubesi, 49 Betrawati
and 23 Galchhi, with 40 fronts still moving. Of 74 replayed frozen members, which have `mu` in
regime B, 71, 11, 1 and 0 did.

| | Rasuwagadhi | Syabrubesi | Betrawati | Galchhi |
|---|---|---|---|---|
| Planned reach share under the prior | 0.98 | 0.60 | 0.43 | 0.20 |
| Planned arrivals among 640 | 628 | 381 | 279 | 129 |
| Planned arrivals among 512 | 502 | 305 | 223 | 103 |

**That is why the library is 640 and not 200 to 500.** At 512 the furthest transect has no margin
over targets 2 and 3; at 640 it has 129 planned arrivals, and 121 if the regime-A count comes out
at its 5th percentile. In regime B about 45 of 304 members would reach Syabrubesi and almost none
Betrawati, so regime B's own arrival bounds there will rest on few members, and the forecast will
say so.

**Extension rule, fixed now and blind to everything but counts.** If G-size is unmet after the
library completes, add members 128 at a time, continuing the index, to at most 640 more. Stopping
on a count biases the reach estimate slightly. That is accepted and stated.

### 5.4 Time limit, stop rule and arrival definition

- **Time limit: 21,600 s.** The recorded Galchhi window is 96 to 132 min. The study's slowest
  corrected arrival was at 238 of 240 min with 40 of 60 fronts still moving, so four hours was
  binding and G-horizon checks whether six is.
- **Stop rule: none but the time limit and an empty domain.** The v0 kinetic stop at 1e-3 of peak
  would have fired in 40 of 60 corrected low-friction members, and in 27 of those the front went on
  more than 1 km *[measured]*. A member is classed `stopped_short` or `censored` from its last
  1,800 s (2.1), not stopped early. An at-rest stop may be added only under L2.
- **Arrival: first depth above 0.5 m in the transect slab** (2.1). v0 used first wetting at 2 cm,
  which a film satisfies. Arrivals at 2 cm and at 2 m are recorded too, to report how much the
  definition matters.
- **Outputs per member:** `run.json` with parameters, solver version, source hash, mass balance and
  end status; per transect the status, three arrival times, peak depth, peak discharge and a 30 s
  hydrograph; per 250 m corridor bin the maximum depth, 0.5 m arrival and final deposit depth; the
  front chainage every 60 s; and the rasters the runner already writes.

### 5.5 Storage and compute on this Mac

Measured basis: the study's 276 four-hour members took 2.6 core-hours in total with a compiled
kernel on this machine while it was busy. Low-friction members took a median of 49 to 69 s and at
most 134 s; the frozen-parameter replay a median of 16 s; one 30 m member 274 s
*[measured: `results.jsonl`]*. Scaled by 1.5 for six hours and rounded up:

| Block | Runs | Seconds each *[planned]* | Core-hours |
|---|---|---|---|
| Library | 640 | 100 in regime A, 30 in B; 67 on average | 11.9 |
| Verification | 128 | as library | 2.4 |
| Grid, 30 m | 32 | 6 to 10 times the 60 m cost | 3.6 to 6.0 |
| No entrainment | 32 | as library | 0.6 |
| Step, dry depth, repeat | 20 | 70 to 200 | 0.8 |
| **Total** | **852** | | **about 20, range 15 to 30** |

- **Budget stop: 40 core-hours.** If the timing pilot of L5 projects more, nothing further is run
  and the plan goes to a job manifest (`infra/jobs/runout-ensemble-v2.yaml`, AWS-annotated, to be
  written). A paid cloud run needs the owner's agreement first.
- **One member at a time, each through the shared slot, released between members.** No worker
  pool. The driver already resumes by input hash. At a full core that is about a day of wall
  clock; at the 0.35 core share measured during the v0 ensemble (`reports/runout/timing.json`) it
  is nearer three days.
- **Storage:** v0 members averaged 168 kB (`ensemble_summary.json`). Planned at most 0.4 MB per
  60 m member and 1.5 MB per 30 m member, so about 380 MB at most. **Cap 512 MB.** Members go under
  `data/interim/runout_v2/` (git-ignored, ledgered). Only the design, the index and one outcome
  table of well under 1 MB are committed. The disk had 12 GB free when this was written; launch
  needs at least 2 GB.
- **These figures assume a compiled kernel for solver v0.4.** The study's kernel implements the
  v0.2.0 scheme and is stale. The production numpy solver takes "the better part of an hour" for a
  corridor-length run (kernel docstring), which would put this design at several hundred core-hours
  and off this machine. `numba` is not a project dependency, and adding it is a decision for the
  solver branch.

### 5.6 What depends on solver v0.4, and what must hold before launch

| Choice | Depends on v0.4 because |
|---|---|
| The six-hour limit | The study treats arrivals after about three hours as uncertain while a resting layer creeps downhill. If creep stays, `H` falls to three hours and Galchhi cannot be forecast |
| `stopped_short` against `censored` | With creep every front "moves" for ever: 66 of the 74 replayed members were still moving at four hours |
| No kinetic stop | May be revisited once a layer below its friction angle stays put |
| The 0.5 m arrival threshold | Needs first-exceedance time per cell, which only the study's kernel records |
| The release band dimensions | The M4-4 fix may change how and where mass is emplaced |
| Grid allowance and G-grid thresholds | Corner losses and the bank-slope term change how 30 m and 60 m differ |
| Velocity-cap check | The corrected flux touched the cap in 10 of 60 members, none after 134 s |
| Every figure in 5.5 | Kernel speed |

**Launch conditions.** All must hold, and each is recorded in the launch record.

- **L1.** Solver v0.4 is merged, `SOLVER_VERSION` is bumped, and the version and source hash are
  written into section 10. That is the only edit this file may receive.
- **L2.** v0.4 meets its own verification criteria, or each one it misses is listed in the launch
  record with its measured effect on arrival. In particular: a layer below its friction angle on a
  slope moves less than one cell in six simulated hours; mass error is at most 1e-9; straight
  channels between dry banks run at 0.95 or more of the analytic speed; the loss in a diagonal
  one-cell channel is measured and written down.
- **L3.** M4-4 is fixed or measured: each member records where its release enters the channel.
- **L4.** A compiled kernel reproduces the v0.4 production solver on at least eight members: reach
  within one cell, arrival within 1 %.
- **L5.** A timing pilot of library members 0 to 7 projects at most 40 core-hours and 512 MB.
- **L6.** The updated Langtang record is in the tree, and a gate confirms each bound of 5.1
  against it.
- **L7.** The three unsourced ranges (`mu` in regime B, `c_e`, the `xi` lower bound) each have a
  fetched source recorded in the frozen design, or are recorded there as unsourced with a note.
- **L8.** The forecast statistics and the gates are merged and green on synthetic known-answer
  tests, and their source hash is in the launch record, **before any member is run**.
- **L9.** The owner has decided the three open questions of section 9.
- **L10.** At least 2 GB of disk is free.

If v0.4 changes what a parameter means, the design is amended before launch (section 11). No
outcome exists at that point, so nothing is being tuned.

## 6. What a Langtang comparison can and cannot show

**Said plainly: the low friction values in this prior were inferred by two preprints from the
timing of this event. So were the upper values of `xi`. The volume range is this event's own
estimates. An ensemble drawn from this prior is not independent of Langtang.**

It **cannot** show:

- that serac predicts arrival times. Parameters that others chose to match these arrivals will tend
  to match these arrivals;
- that the prior is right, or that the regime shares are;
- that the intervals cover reality. One event gives four correlated observations, which is one
  draw;
- anything about the release, the fall from the source or the mobility regime, which are inputs.

It **can** show:

- **failure.** If a recorded window lies wholly outside the envelope of all members at any transect,
  and above all if the flow arrived before the earliest member, the solver with this prior is
  refuted on this corridor. That finding would be strong, and it is the one this comparison is
  able to deliver;
- **agreement between codes.** Park and Dahal used different models. If serac reproduces the
  timings with their friction values, the three codes agree, which a gross numerical error such as
  v0.2.0's bank flux would prevent. That is a check on numerics, not on skill;
- **whether one uniform friction is enough.** Dahal needed three friction values along the path.
  serac has one. Condition on the Rasuwagadhi window alone (6.8 to 8.8 min) and ask whether the
  selected members also meet the windows at Syabrubesi (12.8 to 22.8), Betrawati (37.8 to 52.8) and
  Galchhi (96 to 132). A miss says that uniform single-phase friction cannot carry the timing along
  the whole corridor. A hit is still the same event.

**Fixed in advance.** Per transect: the rank of each recorded window in the prior predictive and in
the forecast conditioned on Rasuwagadhi, reported as inside the published interval, inside the
envelope of all members, or outside it. No member, bound, share or allowance is chosen or changed
afterwards. Targets are read from the event record by the existing
`verify_targets_against_record` gate. Evidence that is independent of this prior can come only
from other events, which is the benchmark's job.

## 7. Where each confirmed defect is closed

| Defect | Closed by |
|---|---|
| **M4-1** dead 5th-percentile head; arrival lower bound of 0 min | No heads. Bounds are order statistics (2.5). G-rank, G-bounds and the one-sided limits in G-cov each fail on a zero or one-sided bound |
| **M4-2** checkpoint cannot be loaded | The library is a parquet table and a JSON manifest with a sha256. G-load loads it from disk inside `validate-runout`. `save()` and a round-trip test are fixed for the retired class (2.7) |
| **M4-3** correction applied along the wrong axis | No post-hoc correction of a fitted model. The grid allowance is a per-transect scalar that the gate recomputes independently. The retired `_calibrated` is fixed with a test against `apply_correction` |
| **M4-7** `predict()` defaults to an unscored 30 m | Resolution is not an input. G-default scores the default path. Inputs outside the design are refused (2.3) |
| **AG-5** gates read stored flags and ignore the solver version | No flags are stored (3.5). G-solver, G-refuse and G-load check version and hash. G-mutate proves the gates can fail |
| Arrival coverage 0.794 | Coverage is exact by construction for the simulator, measured per side, and promoted from a warning to a criterion (G-cov) |
| `damming` is null | Stays null with a stated reason until `valley.py` is merged, then becomes a per-member computation aggregated as a share (2.5) |

## 8. Order of work

This file is committed first. Then, each as its own small commit with tests:

1. ADR-0019: the quantity a forecast estimates, the method, and the retirement of the v0 surrogate.
2. Order statistics, Clopper-Pearson and Beta limits in plain numpy with no new dependency, tested
   against tabulated values and against synthetic simulators with known answers generated inside
   the tests.
3. The member outcome table and library manifest: schema, parquet, sha256, solver version, hash.
4. The independent-draw design and its freeze into `reports/runout_v2/`, with the sources of 5.1
   as fields.
5. The forecaster: selection, bounds for the whole prior and for each regime, refusals,
   assumptions, damming reason.
6. The additive contract change of 2.6, once agreed.
7. The retired surrogate: refusal on a solver mismatch, and the M4-2, M4-3 and M4-7 regressions.
8. The v2 gates in `validate-runout`, with G-mutate, and the evidence checksum list.
9. Runner outputs of 5.4. The first-exceedance arrival needs the v0.4 solver.
10. Launch, when section 5.6 holds: pilot, library, commit the library hash, verification, paired
    blocks, reports.
11. The Langtang comparison of section 6.

Steps 2 to 8 need no solver and no ensemble. `solver.py`, `terrain.py`, `release.py`, `cascade.py`
and `src/serac/cascade/` are not edited by this work.

## 9. Open questions for the owner

1. **The contract change of 2.6** (0.2.0 to 0.3.0, additive).
2. **G-iou and G-mae.** They will be reported unmet. Do they remain promotion criteria for a
   forecast that does not know the friction?
3. **The volume range:** 10 to 160 million m³ as argued in 5.1, or the study's 18 to 120.

## 10. Launch record

Filled at launch and not before. Filling these blanks is the only permitted edit to this file.

| Field | Value |
|---|---|
| `SOLVER_VERSION` | `__________` |
| Solver source sha256 (`solver.py`, `terrain.py`, `release.py`, kernel) | `__________` |
| Launch commit | `__________` |
| Forecast statistics and gates source sha256 (L8) | `__________` |
| sha256 of this file at the commit that added it | `__________` |
| Design hash, library | `__________` |
| Design hash, verification block | `__________` |
| Corridor elevation model sha256 | `__________` |
| Library outcome table sha256, committed before the verification block ran | `__________` |
| v0.4 verification criteria missed, with their effect on arrival (L2) | `__________` |
| Timing pilot: projected core-hours and bytes (L5) | `__________` |
| Launch date (UTC) | `__________` |

## 11. Amendments

None. A change after this commit is appended here with its date, its reason and whether any member
outcome existed when it was made. Earlier text is never rewritten.

### Amendment 1 (2026-12-24): the bed the ensemble runs on

- sha256 of this file before it: `7438b88f00aac42004efdb8dc4923233ce346439df749208fb3b14f7f30f515b`
- Touches the design: yes
- Member outcomes existed: no

**Why.** This file never mentions the bed. The elevation model's closed basins are filled to their
rims (`terrain.py`), and most of that fill is not real. *[measured with
`src/serac/models/runout/bed_check.py` on the corridor elevation crop, sha256 `c00e9032...`]*

| Grid | Fill | of which in basins touching the corridor's edge | Deepest fill within 90 m of the centreline |
|---|---|---|---|
| 60 m | 117.4 million m³ | 85.6 million m³ (73 %) | 67.3 m |
| 30 m | 109.8 million m³ | 76.3 million m³ (69 %) | 78.5 m |

A side valley cut off by the edge of the corridor has no outlet inside it, and a gorge narrower than
a cell shows a wall across the river. Filled ground is nearly flat, and flat ground holds back a
flow. The expected errors are reach probabilities too low, arrivals too late and a damming index too
high. Their size has not been measured. All of L1 to L10 could hold with this bed in place.

**L11, a new launch condition.** On the bed in the tree, at 60 m and at 30 m, measured by the
launcher itself each time and not read from a file:

- fill in basins that touch the corridor's edge is at most 0.5 million m³, which is 5 % of the
  smallest release in the design;
- the deepest fill within 90 m of the centreline is at most 10 m, the lower end of the flow depths
  behind the `xi` prior (5.1). A flat reach made by a deeper fill is as large as the flow.

Both limits are choices, made without a member. Neither may be excused by a measured effect, as L2
allows for solver criteria. The pilot is refused too.

**Which bed it was.** "Corridor elevation model sha256" in section 10 is the sha256 over every array
of the conditioned 60 m bed that the solver reads (`bed_check.fingerprint`), not of the elevation
file. It must equal both the hash of the bed in the tree and the constant `BED_SHA256` in the code.
The library manifest records it, every forecast states it, and a forecast from a library of another
bed is refused exactly as for another solver source.

**A paired block, `bed_alt`.** The first 32 library members again at 60 m on a second bed. The second
bed is the elevation model with obstacles cut through instead of filled up to. If the bed in the tree
is itself exactly that one, the second bed is the filled one. Nothing else differs. This gives 884
runs instead of 852, about 0.6 core-hours more *[planned]*.

- **Bed allowance:** computed from these pairs as the grid allowance is from the 30 m pairs (3.4),
  and applied on top of it: the two log factors are added.
- **G-bed** (criterion): the limits of G-grid, including at most 3 of 32 pairs that disagree on reach.
  A transect that misses them is named in every forecast as not resolved by the bed.
- Until the block exists, every forecast says that its guarantee is conditional on one bed.

The bed is not sampled per member, and no noise is added to the elevation model. Sampling it would be
considered only if this block shows that the bed matters more than the grid.

### Amendment 2 (2026-12-24): sample size, failed members, and what follows a failed check

- sha256 of this file before it: `209b3320c5a5cedcbb2980e15e5f9d2db68fb0e29207889b7d797a6ebe2ee732`
- Touches the design: yes
- Member outcomes existed: no

**Why.** Section 5.3 and the gates left choices open that could have been made after seeing results.

**Extension.** The library grows by 128 only if G-size is unmet at its present size. It stops at the
first size that meets G-size, or at 1,280. It ends before the library's hash is written into section
10, and that blank is filled once. G-design checks each step again from the table: a library of 768 is
an error if 640 already met G-size. The launcher applies the rule. Nobody chooses.

**A failed member** (it raised, or ended early while still wet) is run once more at half the CFL
number of its block. That result stands, whatever it is. The CFL number each outcome was run at is a
column of the table. The rule is the same for every draw, so members stay exchangeable.

**G-failed is tightened.** Two per cent of 640 is 12 members, but each failed member is charged against
each bound at every transect. With the 129 arrivals planned at Galchhi, 6 failures leave no lower bound
*[exact]*. The 2 % limits stay, and in addition, at every transect with at least 100 arrived members,
`(k - f)/(r + f + 1)` must be at least 0.02. That is the lowest miss rate the bounds could have if
every failed member would have arrived beyond them, and it is G-cov's own lower limit, so the two
gates no longer contradict each other. At Galchhi it allows 3 failures. At a transect with fewer
arrivals, `f >= k` still means that no bound is published (2.5), and the forecast says so.

**After a failure of G-ver, G-cov or G-twin.** Running the same seed again is not a new test, and no
member is added, dropped or redrawn. One further block may be run, and only then: `verification2`, 128
members, seed `20261226`, same solver, same library. It is run once, and both results are reported side
by side.

- G-ver and G-twin then take their verdict from the second block, which must pass at every transect.
  A correct library fails at least one of the 12 counts of G-ver up to 11 % of the time *[exact, if
  they were independent]*, which is why a second look is allowed. Its price is that a wrong library
  also gets a second chance.
- G-cov is scored on the library itself, so no block can change it. Its failure stands.
- Running `verification2` when the first block had passed is an error.
- If the second block fails, this library is not used. A corrected solver or a new library needs a new
  pre-registration.

**Creep.** Section 5.6 says that `H` falls to three hours if a resting layer still creeps, and L2 lets
a missed criterion pass with its measured effect. Those two conflict. The creep criterion of L2 can no
longer be excused: with creep of a cell or more in six hours nothing is launched under this design, and
a shorter `H` needs a further amendment before any member runs.

**The volume estimates.** The updated event record (`integrate/evidence-and-runout-study`) now also
holds 10 to 40, 100 and 110 million m³, inside the range of 5.1, and 100 to 200 million m³, a press
report quoting an ICIMOD researcher, partly outside it. This amendment does not settle whether to leave
that last one out or to widen the range. It is part of question 3 of section 9. L6 blocks launch until
the owner has answered and the answer is written here.

### Amendment 3 (2026-12-24): what a forecast publishes

- sha256 of this file before it: `33e2cb786a069cbedd5b73162d1287d31ab5d30d1f30b89b51079d7f47c86bb0`
- Touches the design: yes
- Member outcomes existed: no

**Confidence tier.** Under S-none **every v2.0 forecast is `unqualified`**, whatever was known and
however many members it rests on. Sections 2.3 to 2.5 name cases that lose a higher tier. There is no
higher tier to lose. The reasons are still found and listed in `assumptions[]`: a bound from fewer than
19 members, in the whole selection or in a regime, is one of them.

**Consumers.** No v2 forecast is connected to alerting or to avoided loss until the contract has the
reach field of 2.6 and both consumers weight by it. Both read a listed transect as one the flow will
reach. v2 lists every transect that any selected member reached.

**Building the library.** The step that assembles the library from finished members needs the same
complete launch record as the launch.

**G-bounds.** The published `low` must be at least chainage over the velocity cap, with no exception. The
forecaster publishes what the members did, even if that is faster than the cap allows, and the gate then
fails. **G-member** also flags a member that arrives sooner than the cap allows from where its release
entered: `(chainage - 125 m - release entry) / cap`, the 125 m being the half-width of the slab.

**Censoring.** The upper arrival bound holds among members that arrive within `H`. A flow that arrives
later lies above it, and counting such members the true miss rate is higher: 8 % instead of 5 % at the
last transect in one synthetic trial.

- **G-horizon** now limits, at each transect, `censored / (arrived + censored)` to 0.10. It used to divide
  by all members. At a reach share of 0.20 that let a third of the possible arrivals be cut off.
- Where a selection exceeds 0.10, the published `high` is `H`, the notes say "at least", and the forecast
  lists the transect. The same holds for each regime.
- The table stores how far each front advanced in the last 1,800 s, taken from the front series. The gate
  works every `censored` and `stopped_short` out again from that number and compares it with the run's end
  status. One disagreement is an error.

This makes G-horizon stricter. At four hours 40 of 60 low-friction fronts were still moving (5.3), so it
may well be unmet at Galchhi.

**Peak depth.** Section 3.4 gave depth no allowance, while S-none says that each interval is widened. The
gorge is narrower than a cell in places, so depth depends on the grid most of all. It now gets the same
treatment, from the same pairs (`grid30` and `bed_alt`): the order-statistic 90 % bounds on
`ln(D60/D30)` and on its inverse, each floored at zero. The published `low` never falls below 0.5 m, the
depth that defines arrival. **G-depth** (criterion): at each transect the median absolute log ratio is at
most 0.20 and the 90th percentile at most 0.40, twice the limits for arrival. Those limits are a choice.
A transect that misses them is named in every forecast as having no resolved depth. Runout distance has
no allowance, and S-none says so.

### Amendment 4 (2026-12-24): scoring rules that existed only in code

- sha256 of this file before it: `a52e923b2c873eb9fb959745182f09229aae088c8c2c75e41f9b076cedcac42d`
- Touches the design: yes
- Member outcomes existed: no

**Misses are counted before the allowances.** The members that play the truth are 60 m runs on the bed in
the tree. The allowances are for the difference to another grid and another bed. Counting after them would
hide a bound that is wrong.

**G-cov does not go through `predict()`.** Each fold's bounds come from the order-statistic functions the
forecaster calls, applied to seven eighths of the library. That departs from G-default. G-rank and the
comparison of the report with the tables cover the step from those functions to the published interval.

**G-twin's acceptance region** is taken at the median, over the twins, of the number of arrived members
and of the rank, as if all twins shared one bound. It is wider than the truth and has little power. The
report also gives the number of misses the forecasts themselves stated.

**The Langtang windows (section 6).** A recorded window `[a, b]` against an interval `[x, y]`:

- **inside:** `x <= a` and `b <= y`;
- **outside:** `b < x` or `a > y`;
- **overlapping:** anything else. It is reported as overlapping and never counted as inside.

Each window gets one of the three words against the published interval and one against the envelope of all
members. Only "outside" the envelope refutes the solver with this prior. If more than 10 % of the possible
arrivals at a transect are censored, the envelope has no upper end there, and a window later than all
members is "not assessed".

### Amendment 5 (2026-12-24): what the hashes cover, what a failure is, and two promises of 5.3

- sha256 of this file before it: `ae8ac58d3679fd6cae1c54f5efad6aa508d95b7bf3e55ab96d65bf3611758705`
- Touches the design: yes
- Member outcomes existed: no

**Why.** A review of the code found places where a member could be kept that should not be, and two
sentences of section 5.3 that the code did not carry out. No member of any block has been run.

**Solver source sha256 (section 10, L1)** also covers `params.py`, which holds gravity, the densities
and the default settings, and the source of any kernel. The name of the field cannot be edited and
still lists the shorter set.

**When a stored member may be used again.** Only if the code that reduced its run to a row is unchanged
too: `member_outcome.py`, `member_run.py`, `runner.py`, `corridor.py`, and the depths, slab width and time
window of sections 2.1 and 5.4. `run.json` records them. Otherwise the member is run again. The hash of
L8 now includes `params.py`, `runner.py` and `corridor.py` as well.

**A failed member.** In amendment 2, "it raised" means that the solver raised while it was advancing the
member. An error in setting a run up, in reducing it or in writing it stops the ensemble, and nothing is
stored for that member. Such an error is a mistake in the code or in the configuration, not an outcome.

**The verification block is not merged into the library.** Section 5.3 says that it is, making 768. That
is withdrawn. The library's hash is written once (amendment 2), and members that have judged a library
may not then become part of it. The precision targets of 5.3 were worked out for 640 members and do not
change.

**The effect of entrainment** (block `no_entrainment`) is in `calibration.json`: at each transect, over the
pairs that ran, how many arrive with entrainment only and without it only; and over the pairs where both
arrive, the median of `ln(T/T0)` and of `ln(D/D0)` with its sign, and the 90th percentile of the size of
each, where `T0` and `D0` are arrival and peak depth without entrainment. The gate works the numbers out
again. No limit applies to them and no forecast uses them.

**Between the library and the verification block** the library is committed alone (section 5.3), so there
is nothing yet to score it with. `validate-runout` then checks the library itself and says that the
statistical gates are unscored. A calibration report or a verification table that the manifest does not
list is an error.

**`design.json`** no longer says that nothing has been launched, which would have become false. It points to
section 10. The priors, seeds, blocks and design hashes are unchanged.

### Amendment 6 (2026-12-24): promises the code did not keep, untracked files, and side outlets

- sha256 of this file before it: `2aca0d3d5ab977ee2539c9d7db3f4d4a7d73548a4590c5cd5d6e6a7b3b433008`
- Touches the design: yes
- Member outcomes existed: no

**Why.** A second review compared this file with the code. No member of any block has been run, and
nobody has seen a result. No threshold, prior, seed, block or design hash changes.

**Arrival per bin (section 5.4)** was promised and not recorded. It now is: for each corridor bin, the first
time the depth anywhere in the bin is above 0.5 m, to the nearest second. It is 0 in a bin where the
release itself is that deep, and null in a bin that never is. No forecast uses it.

**The calibration report as markdown (section 3.5)** was promised and not written. `calibration.md` is now
made from `calibration.json` alone, and the gate fails if it is not exactly that. The report also gains two
things this file promised: the reach probability of each regime with its limits (section 3.5), and what
the 0.5 m definition of arrival changes (section 5.4). The second is given as the number of library
members that pass 2 cm, 0.5 m and 2 m at each transect, and the median of `ln(T/T0.5)` for the other two
depths. No limit applies to it.

**G-repeat** compared four columns of the members that are run twice. Section 4 says identical rows, so it
now compares every column.

**A failed member** is also one whose depths or volumes are not numbers when the run ends. No comparison
with such a depth is true, so the run would have been taken for a corridor that had emptied.

**L8** compared `src` with the launch commit using `git diff`, which does not see a file that was never
committed. L8 now also fails while there is an untracked file under `src`. An ignored file counts if Python
could import it, except for bytecode in `__pycache__`.

**Side outlets and added ground.** Another branch builds beds that open the edge of the corridor and add
ground beside it. The transect slabs, the front, the bins and the outflow total of this design assume one
way out, at the downstream end, and no added ground. On such a bed a flow in a side valley would count as
an arrival on the river, and volume could leave sideways without being noticed. So:

- a bed that has a side outlet or added ground does not meet L11, and no member is run on it;
- if the solver closes its volume balance with a term that is not stored, the ensemble stops and nothing
  is stored for that member;
- a table with a column that the forecaster does not read is refused.

To run on such a bed, the added ground must first be left out of slabs, front and bins, side outflow must
be counted apart, and an amendment made before any member runs must say how.

### Amendment 7 (2026-12-25): solver v0.4.0 is in the tree

- sha256 of this file before it: `91f198480a11e4529c65588a4b1a22656e69b36ccc11609398436a5317c597bf`
- Touches the design: no
- Member outcomes existed: no

**Why.** Solver v0.4.0 has been merged into this branch, and some sentences above describe the tree as it
was before. No member of any block has been run, and nobody has seen a result. No threshold, prior, seed,
block or design hash changes.

**Gap numbers.** The header names gaps 74 to 76 of `RELEASE_STATUS.md`. The last two are now 83 (the
corridor bed) and 84 (the cases that solver v0.4.0 misses).

**Known directions of bias (section 3.3).** Loss of momentum at grid corners and creep of a resting layer
belonged to earlier solvers. For v0.4.0 the list is:

- late: the release at rest and the unmodelled fall, as before; and channels at a small angle to the grid,
  which run 10 to 15 % slow;
- early: flow over level ground broken by short drops, by 22 to 29 % at 60 m cells on three test beds,
  and by 12 to 58 % on other beds in a review. A drainage-filled bed has such ground;
- dams and barriers hold back too little at 60 m cells: one 30 m high held 16 to 24 m.

The net direction on this corridor is not known. That the early bound is not a safe earliest time for a
real flow stands. The 30 m block (section 3.4) does not settle this: a 30 m run is 12 to 17 % early on the
same three beds, so agreement between the two grids is not evidence that either is right.

**L2.** v0.4.0 misses 25 of its own verification cases. L2 says that each miss is listed in the launch record
with its measured effect on arrival. None has been measured on the corridor. The launch program checks
four criteria by name and does not ask for these 25, so its answer on L2 alone is not enough. That has to
be settled, in the code and by an amendment, before anything is launched.

**Hashes.** The solver source hash also covers `connectivity.py`, which now decides which cells exchange
flow. The bed fingerprint also covers the connectivity of a bed that was carved. A bed that was only
filled keeps its fingerprint: the bed of amendment 1 was built again at 60 m with this code, from the same
elevation model, and is the same to the bit.

**The contract field for reach (sections 2.6 and 9)** was to be version 0.3.0 of `CascadeForecast`. Another
change has taken that number, so the field would come with the next one. The decision is still the owner's.

### Amendment 8 (2026-12-25): solver v0.4.0 was fixed again, and misses 41 cases, not 25

- sha256 of this file before it: `07a2779e9aba2f441de432cd3e830701ebdd4d1bbab7af790e8de76159e58097`
- Touches the design: no
- Member outcomes existed: no

**Why.** A third review of solver v0.4.0 found two faults: water leaving a cliff edge felt the whole drop, and
climbing through a grid corner cost nothing. Both are fixed in the tree. The version number did not change,
because no ensemble has been run with any v0.4.0. More verification cases were also recorded. No member of any
block has been run, and nobody has seen a result. No threshold, prior, seed, block or design hash changes, and
no other value of the design does.

**L2.** v0.4.0 now misses 41 of its own verification cases (`RELEASE_STATUS.md` gap 84), where amendment 7
says 25. What amendment 7 says of the 25 holds for all 41: their effect on arrival has not been measured on
the corridor, the launch program does not ask for them by name, and that has to be settled before anything
is launched.

**Known directions of bias (section 3.3).** The list of amendment 7 stands, with these changes:

- early: the 12 to 58 % at 60 m cells is now measured in the repository, on four beds with drops of 30 to
  100 m. At 30 m cells it is 9 to 31 % on the same four. It grows with the drop, and moves by up to 13
  points with where the grid falls on the bed;
- late, and new: a side branch only millimetres lower can shut the corner that a filled diagonal valley
  drains through. The front was 6 % late beside a branch of 3 cells and 36 % late beside one of 14.

The net direction on this corridor is still not known.

**Hashes.** The solver source hash is that of the fixed code. No launch record, library or launch evidence
holds the earlier one. The bed is unchanged.

### Amendment 9 (2026-12-26): solver v0.6.0 is in the tree, and L2 asks for every case it misses

- sha256 of this file before it: `15a5a8a9ed41ed53073afaa16ec470357432a9507e7e23a40f84a8fa342764b7`
- Touches the design: no
- Member outcomes existed: no

**Why.** Solvers v0.5.0 and v0.6.0 have followed v0.4.0 (ADR-0025, ADR-0026), and v0.6.0 is merged into this
branch. No member of any block has been run, and nobody has seen a result. No threshold, prior, seed, block or
design hash changes. The owner has accepted v0.5.0 and not yet v0.6.0.

**L2.** v0.6.0 misses 41 of its verification cases, not the same ones as v0.4.0. The launch program now reads the
names of all of them from the committed lists beside the tests. It refuses until the launch evidence holds a measured effect on arrival for each,
and the launch record states the same. The four criteria it already checked stand. So amendments 7 and 8 no longer hold where they say that
the program does not ask for the missed cases by name. The value in the launch record may
now name a test with its parameters, as in `test_name[60.0]=-0.1`. None of these effects has been measured.

**Known directions of bias (section 3.3).** The list of amendments 7 and 8 stands, with these figures for v0.6.0:

- early: flow over level ground broken by drops of 4 to 100 m, by 7 to 51 % at 60 m cells and 6 to 30 % at 30 m, on
  seven beds with the grid at four places on each, against an independent one-dimensional scheme;
- late: channels at a small angle to the grid run 11 to 19 % slow.

The net direction on this corridor is still not known.

**The grid, left open.** The main block runs at 60 m cells. There only one of the seven beds is within 10 % at every place of the grid.
At 30 m four are. The bed study also found that a channel carries about 1.5 times the cross-section at 60 m that it has at 30 m. The
grid allowance of section 3.4 does not mend this, because a 30 m run is early on the same beds. Before
launch the main block should be moved to 30 m, or its 60 m grid defended. Either touches the
design or its cost, so it needs its own amendment and the owner's word. This one only says so.

**Hashes.** The solver source hash is that of v0.6.0. No launch record, library or launch evidence holds an earlier one.

### Amendment 10 (2026-12-26): what a second review found in the gates and in conditioned forecasts

- sha256 of this file before it: `9ef6f41493beefed7fb2d7268b37a577ea9732a257924c9cb37cda65a465d8a3`
- Touches the design: yes
- Member outcomes existed: no

**Why.** A review of the code found gates that could not fail where they should, and two kinds of observation
that a forecast handled badly. No member of any block has been run, and nobody has read a result. No
threshold, prior, seed, block or design hash changes. Every change makes a gate or a forecast stricter.

**The manifest (G-design).** The horizon, velocity cap, chainages and bins that other gates use come from the
library's manifest, and nothing compared them with the design. An error is now raised where the manifest's
design hash, AOI, resolution, horizon, velocity cap, transects or bins are not those of the design and of the AOI.

**Runout (G-rank).** The published runout interval was compared with nothing but itself. The gate now works it out
again from the members: its ends, its centre, and whether there is a centre.

**A transect that no library member reaches (G-ver).** It has no bound, and so it was left out, however many fresh
members arrived there. The number of fresh arrivals is now held to the same exact 99 % region as at every other
transect.

**A twin that arrives where none of its selected members does (G-twin).** It was reported and not judged. It is now
counted as a miss on each side, as a failed member is counted against each bound (2.5), and it is included in the
number of twins that the region is worked out for. A correct library produces some of these where few members
match, so this makes the gate harder to pass.

**What a forecast says of its library, and when it is refused.** Amendment 2 says that a library is not used if the
second block fails. The forecaster now enforces it: it judges the counts of the calibration report itself, and refuses.
The override for superseded libraries lifts this too, and the forecast then says NOT TO BE USED. Every forecast also
lists, among its reasons for being `unqualified`: that no fresh members have been compared with the library; that a
block disagreed with it, or that G-cov is missed, and where; and that it holds fewer members than the design. A report about other
tables, or one that leaves out a transect, is an error, and a library with a second block and no report is refused. The reference forecast of G-load is therefore made after the report, still from the library in memory
and not from one read back.

**Nothing earlier than the observations allow (2.3, 2.5).** The grid allowance lets in members that arrive a little before
the time by which the flow was seen not to have arrived, and widens the bound downwards again. So a lower bound could
lie in the past. An observation that starts at `o_lo` is now a floor for arrival at that transect and at
every one below it, also where no member reproduces it. A median below the floor is left out. If the
upper bound is below it too, the members say nothing about what is left: the upper end is `H`, and the forecast says so.

**Observations and the horizon (2.3).** An observation that starts after `H`, or "not yet arrived" at `H` or later, is
refused: no member says anything about it. Before, the forecast called it a failure of the model. If the window
runs across `H`, the forecast says that members arriving after `H` cannot be recognised. If then no selected member
matches and some were still under way, that is said and it is not called a failure of the model.

### Amendment 11 (2026-12-27): how a bed with side outlets and added ground is counted

- sha256 of this file before it: `fa161af9508e25d24489b88512e16a5989daacfe1c76e756e07d02ab47ec0737`
- Touches the design: yes
- Member outcomes existed: no

**Why.** Amendment 6 refuses every bed that has a side outlet or added ground, until an amendment says how they are
counted. The solver now counts side outflow apart (ADR-0029), so this one says it. No member of any block has been run,
and nobody has seen a result. It was written before the code that carries it out. No threshold, prior, seed, block or design
hash changes. An open bed was refused outright and can now be measured. Every other condition stays as it was or gets stricter.

**What was already known when this was written.** Pull request 14 has built five such beds and measured them, at 60 m and at 30 m:

- one of them, `lower-of-two`, meets both numbers of L11 at both grids. The other four do not;
- the same bed fails nine of that branch's own rules for a bed at 60 m. It rests on believing one elevation source against
  two others, and the owner has not yet accepted the licence of that source;
- on all five, every side outlet lies beyond km 98.7, none lies within 300 m of the river, none shuts a corner link, and no
  release of the old ensemble reaches one. So the rules below on these things refuse none of the five, and that was known.

**The river** is the corridor of this design as it always was: the domain without the added ground (`river_mask`). A side valley
inside the corridor's 1.5 km buffer is still part of it, as on the bed of today. Only the river counts for:

- the slabs of the transects, and so arrival at each depth, peak depth, discharge and the hydrograph;
- the front, its advance in the last 1,800 s, and so the status of a member;
- the corridor bins, the runout, and the length of the corridor.

Added ground carries the chainage of the nearest river point, so a flow there would otherwise be an arrival on a river it has not
reached. When that water comes back into the corridor it counts from then on.

Three things still look at the whole domain, because they say whether a run can be trusted: the volume balance, the velocity cap,
and whether everything has run dry.

**What is stored for each member**, in its row and in `run.json`:

| Quantity | On a closed bed |
|---|---|
| volume that left at the downstream end | a number |
| volume that left by the side outlets | null. Zero means that the bed has side outlets and nothing left by them |
| volume on added ground when the run ended | null. Zero means that there is added ground and it is dry |

The volumes put in, entrained and repaired must equal what left by both ways and what is still there, on the river and on
added ground, to 1e-9. If they do not, or if the solver names a term that is not in this table, the ensemble stops and nothing is
stored for that member. Volume that left sideways does not make a runout open, because that water did not pass the downstream end.
`left_corridor` keeps its meaning: water left downstream.

Water that is still on added ground at the horizon does not make a member `censored`, because the status follows the front on the
river. That can call a member `stopped_short` although some of its water has yet to come back. The stored volume shows how much. No
rule is made of it.

**A release cell on a side outlet or on added ground.** Neither happens. The release takes river cells only, so added ground
is never used. A bed is refused if a side outlet lies on a river cell in the first 6 km, where a release may start. That water
would leave in the first step, and the member would then not have the volume that it was drawn with and that a forecast selects
it by. Moving the release would make its place depend on where the outlets are. As a last guard, a member whose release does
touch one is an error, and stops the ensemble.

**Corner links that side outlets shut** (ADR-0029). They are counted on each bed, and the count is in the answer of L11 and in
each `run.json`. One that shuts away from the river is only reported. One with an end within 90 m of the centreline refuses the bed,
because the whole river could then leave sideways.

**What L11 asks of a bed's declarations before it is measured.** At each grid, all of these; otherwise the bed is refused and no number is given:

1. every opening is in the two masks that the solver reads. An opening under any other name, or one that the bed names
   and the masks do not hold, refuses it;
2. every cell of the domain outside the mapped corridor is declared as added ground, and no cell of the corridor is;
3. the downstream outlets lie at the end of the river: within three cells of its furthest chainage;
4. every side outlet lies on the edge of the domain, and none within 90 m of the centreline;
5. no side outlet lies where a release may start;
6. no corner link within 90 m of the centreline is shut by a side outlet. This is asked of the second bed of `bed_alt` too,
   which has the same openings and is drained by cutting to them as well.

**The two numbers of L11 and their limits stay as they are.** They are counted over the whole domain, added ground included, and the edge is
that of the domain. So false ground cannot be hidden by declaring it added. Pull request 14 measured its beds in this way.

**May a bed that meets L11 but fails its own design rules carry the ensemble? That is the owner's decision, and it is not made here.** It
is a fourth question beside the three of section 9. L9 stays unmet until it is answered in `owner_decisions.json`, which no program may write:
`"bed": {"sha256": "...", "may_carry_the_ensemble": true}`. The hash is that of the 60 m bed, so the answer holds for one bed and not for the next.
The question is asked of every bed, so that no program has to judge whether a bed fails its own rules. `false` refuses the bed.

**L2, how it is read.** The effects on arrival are now measured (`reports/runout/arrival_effects_v0.6.0.json`). For some of the 41 cases that file
gives none, and says why. L2 takes the effect of a case only if that file gives the same number at the grid of the library, for the solver source in the
tree. A case without one stays unmet, whatever the launch evidence says of it. What other evidence could be enough for those cases is
not decided here.

**What a forecast says.** A forecast from an open bed no longer says that every cell drains to the downstream end. It says how many
of the members it used lost volume sideways, and the largest such loss as a share of that member's release.

**A closed bed** must give exactly the numbers it gave before. That is compared and not argued.

### Amendment 12 (2026-12-27): what a review of amendment 11 found

- sha256 of this file before it: `2c130c2a30361d80927842b1c317c0e24ef1cba29157ee751ee682f528461d72`
- Touches the design: yes
- Member outcomes existed: no

**Why.** An AI review of amendment 11 and of its code found that the code kept one promise only in part, that a rule on beds could be
passed by leaving ground out, and that amendment 11 did not list everything that was known when it was written. No member of
any block has been run, and nobody has seen a result. No threshold, prior, seed, block or design hash changes. Every change
makes a condition stricter. It is written before the code that carries it out. The text of amendment 11 is not touched.

**A volume balance that does not close stops the ensemble.** This is what amendment 11 says. The code compared its sum only with the
error that the solver reported. So a run that lost water, and said so, was stored. It now stops when the reported
error is above 1e-9 of the volume supplied, and nothing is stored for that member. Two things follow:

- G-member in section 4 says that a member with a larger mass error is flagged and stays in the ensemble. For the volume balance
  amendment 11 holds instead, and it said nothing of this conflict. The gate still reads the stored column, as a check on the table.
  The other reasons for a flag stand, and those members still stay in.
- Such a run is not tried again at half the CFL number. That is for a run that raised or broke off. A run whose numbers are not finite is
  still a failed attempt, as before.

**A bed may not leave out part of the mapped corridor.** Amendment 11 asks for ground that was added without a word. It
did not ask for ground that is missing. On the 60 m bed of today, taking 379 cells of edge basins out of the domain brought the edge
fill of L11 from 85.6 million m³ to 0, and no rule objected. L11 now also refuses a bed, at either grid, if:

- any cell of the mapped corridor is not in the domain, or the corridor runs off the grid of the bed. The limit is zero cells. A cell
  without an elevation counts as missing;
- the downstream outlets are more than three cells short of the furthest chainage of the mapped corridor. This is rule 3 of amendment 11,
  which took the end of the river from the bed itself. So a river that was cut short ended at its own outlets, and passed.

The bed of today misses no cell at 60 m or at 30 m. In the review the same was found for `fill-open`, one of the five beds of pull request 14. The other
four have not been counted.

**The map is named.** The corridor, the centreline and the transects decide what is river, what is added ground and where an arrival is read. They
are read from `data/aoi/lhende-khola-trishuli/`, and L8 covers `src` only. The code now names one sha256 over the three
files `corridor.geojson`, `river_centreline.geojson` and `transects.geojson`, beside that of the bed. L11 refuses while the files are not those. The files of today give
`f8c4e993a2b03b23963f90ad9ffedef0e42fbcef791ce403aba2ebe0b1dd005e`.

**What was known of the beds of pull request 14, and not said in amendment 11.** The results of that branch were committed before
amendment 11 (`reports/runout_bed/RESULTS.md` at `3f94731`, sections 1, 2 and 12). Of `lower-of-two`, the only one that meets both numbers of
L11, they also say:

- **It fails the river limit at both grids when fill is counted from the bed's own floor** (its rule R13b), after the false ground has been taken
  away. That branch had expected it. The numbers of L11 count from the raw elevation model;
- at 30 m it fails R4a too: more than 5 % of the steps along the river are nearly flat. Amendment 11 gave the count at 60 m only;
- it fails R7a, on an idealised valley: a gentle valley that needs no change is changed at 60 m;
- a variant that keeps patched ground where SRTM shows the same height as GLO-30 fails the river limit of L11 at 30 m. So the pass rests on
  one source, AW3D30, being right where the two others agree.

**So L11 does not see fill above ground that was first lowered.** It takes the bed the solver runs on, less the raw model. Where a bed was cut by 50 m
and then filled by 40 m, that is a cut of 10 m and no fill. Amendment 11 is right that false ground cannot be hidden by declaring it added. It
can be hidden by lowering the ground first. Meeting both numbers is therefore weaker evidence for a bed that was carved or lowered than for one that was only
filled. The rule and its limits stay as they are, and L11 now also says how deep the river was cut. It is part of the owner's fourth question
whether that is enough.

### Amendment 13 (2026-12-27): the river beds are in the tree

- sha256 of this file before it: `1ba3f50ffbf4e5466879188a15d1b560604ee8b7be18b3672965f9767217fe50`
- Touches the design: yes
- Member outcomes existed: no

**Why.** The river beds of pull request 14 (`src/serac/models/runout/bed.py`) are now in the same tree as this plan. No member of any block
has been run. No threshold, prior, seed, block or design hash changes, and today's bed, the one the launcher builds, stays the same and keeps its hash.

**The solver source sha256 (section 10, L1)** also covers `bed.py`, because `terrain.py` now imports it and it can change the ground a member
runs on. The effects of L2 were measured again, so that their record names this source.

**The hash of a bed** (L11, and the ground of a stored member) also covers the name of a conditioned river bed. Two beds that leave some
ground alike are therefore told apart. A bed that was only filled keeps the hash it had.

**L11 on the river beds** was measured again with the code of amendment 12, at 60 m and 30 m (`reports/runout_bed/l11.json`). The results were
known when this was written: `lower-of-two` is the only bed that could be used and meets it. That does not choose it. Which bed the ensemble runs on is
still the owner's fourth question, and needs an amendment of its own.

**Decided by the project's owner on 27 December 2026.** AW3D30, on which `lower-of-two` rests, may be used under JAXA's general terms. CI
may pass while two checks of the *retired* surrogate, `arrival_interval_coverage` and `each_side_of_the_intervals_is_missed_as_stated`, are not
met. Neither is a gate of this plan, and none of this plan's gates may be excused in that way.

### Amendment 14 (2026-12-30): solver v0.7.0 is in the tree

- sha256 of this file before it: `fda68cd691c9b093b91736c2f94a5910fe7e142073014ac5b15a6e3abbcf39a2`
- Touches the design: no
- Member outcomes existed: no

**Why.** Solver v0.7.0 follows v0.6.0 (ADR-0030). It mends energy that appeared at cliffs in channels joined at corners, and slow flow in channels
that cross the grid between high banks. No member of any block has been run, and no Langtang arrival or reach was read. No threshold, prior, seed, block
or design hash changes. **The owner had not accepted v0.7.0 when this was written.** It holds only in a tree that has that solver.

**L2.** v0.7.0 misses 36 of its verification cases, where v0.6.0 missed 41. Seven are met, one that v0.6.0 met is missed, and one new test is missed.
The effects were measured again for all 36 (`reports/runout/arrival_effects_v0.7.0.json`): 23 have a number at 60 m cells and 22 at 30 m. The
others have none, so L2 stays refused.

**Known directions of bias (section 3.3).** The figures of amendment 9 for flow over drops stand: v0.7.0 gives the same arrivals on those beds. The other figure is replaced:

- late: a channel that crosses the grid between banks no higher than its flow runs 20 to 37 % slow at 60 m cells;
- late: arrivals down smooth V-shaped test valleys that cross the grid were up to 89 % late at 60 m cells with gentle sides. With steep sides they took up
  to 3.7 times as long at 30 m cells, or never came (gap 109). v0.6.0 has this fault too. It was not known when the grid and the ranges of this plan were chosen.

The net direction on this corridor is still not known.

**Hashes.** The solver source hash is that of v0.7.0. No launch record, library or launch evidence holds an earlier one. The bed is unchanged.

### Amendment 15 (2026-12-31): the owner chose the volume range, 10 to 490 million m³

- sha256 of this file before it: `f82b7cae85df4de3e47d4732324b91b1e6836394db42062733719d82aaf2424a`
- Touches the design: yes
- Member outcomes existed: no

**Why.** Section 9 left the range of release volumes to the owner (question 3). On 31 December 2026 the owner chose 10 to 490 million m³, in words, to an AI agent that had put three
ranges to them: 10 to 160, 10 to 200 (which the agent recommended) and 10 to 490. The owner gave no reason. They were told to look nothing up, and asked to say if they had seen or remembered when
the flood arrived or how the model's flow went at Langtang. They named nothing. No member of any block has been run.

**What changes.** In the table of 5.1 the release volume is 10 to 490 million m³, log-uniform. Nothing is left out any more: 200 to 490 (a mass inferred from seismic force, quoted second hand)
and 233 (adopted for a model run, not peer reviewed) are inside, and so is a press estimate of 100 to 200. They are as weak as before. The range says which volumes are simulated, not which are likely.
Seeds, blocks, sizes, thresholds and every other range stay. A member keeps its other values, and its volume moves with the range.

**What it costs** *[computed from the design's own draws]*:

- The logarithm of the range goes from 2.77 to 3.89, so each part of it holds 29 % fewer members. Of the 640 library members, 29 % are above 160 million m³ and 24 % above 200.
- A window of 128 members (2.3, 2.8) is now a factor of about 1.5 either side of a central volume, not 1.3. An estimate tighter than that cannot be honoured.
- Larger volumes may take longer to compute. The estimates of 5.5 did not count on them. L5 measures it on members 0 to 7 before anything else runs, and its limits stay.

**Does such a volume fit at the start?** Yes, for all 640 library members, on the 60 m bed in the tree: no volume is lost, and no elevation band had to be widened. Above 300 million m³ the release is
64 m deep in the middle case and 162 m at most; the code caps it at 300 m. With the old range the most was 56 m. A layer that deep, at rest on the river, is far from what a depth-averaged model is made for.
No flow was computed for this.

**L6 and L9.** L6 no longer has a list of estimates that may lie outside: every one in the event record must be inside the range. L9 stays unmet. Its answers count only from `owner_decisions.json`,
which the owner writes, and three of the four are open.

**Hashes.** The design is version 2.2.0 and every block has a new design hash (`design.json`). No library, launch record or launch evidence holds an earlier one.

### Amendment 16 (2026-12-31): the owner changed the volume range to 10 to 200 million m³

- sha256 of this file before it: `dadb17d5399d9a657f365c08912e9ed3273fd69ce433592679737c778db6df5d`
- Touches the design: yes
- Member outcomes existed: no

**Why.** Within the hour after amendment 15 the owner changed their mind, in words and without a reason: 10 to 200 million m³, the range the agent had recommended. Amendment 15 stands as it was
written, and this one replaces its range. No member of any block has been run.

**What the owner had been told in between**, by the same agent: that with 490 about a quarter of the runs would lie above 200 million m³, where only the two weakest estimates are; that the largest
releases would start up to 162 m deep; and, for the question on volume classes (Q22), that a study of old runs with 10 to 160 million m³ puts the misses of the 5 % early bound at an estimated 12 to 19 % for the largest slides.
From that study's page the owner could also have learned how strongly volume moves the model's arrivals. They were told no arrival time and no reach at Langtang, and named none.

**What changes.** The release volume is 10 to 200 million m³, log-uniform. **Left out again,** as in 5.1: 200 to 490, a seismic force equivalent quoted second hand, and 233, adopted for a model run
in a report that is not peer reviewed. The press estimate of 100 to 200 is inside. If the slide was larger than 200, no member has its size. Everything else in amendment 15 that is not about the number stays.

**What it costs** *[computed from the design's own draws]*, against the 10 to 160 of 5.1:

- The logarithm of the range goes from 2.77 to 3.00, so each part of it holds 7 % fewer members. Of the 640 library members, 8 % are above 160 million m³.
- A window of 128 members is a factor of about 1.35 either side of a central volume, not 1.3.
- All 640 library volumes fit at the start on the 60 m bed in the tree, without loss and without a wider band. The deepest release is 69 m, against 56 m. No flow was computed for this.

**L6 and L9.** L6 has its list of the two estimates left out again, and holds. L9 stays unmet, as in amendment 15.

**Hashes.** The design is version 2.3.0, and every block has a new design hash (`design.json`). Version 2.2.0 was never merged or run.

### Amendment 17 (2026-12-31): the reference for flow over drops was late, and L2 reads two more cases

- sha256 of this file before it: `753195c5ee433282005b588c3547d9fdc73f4b8ea176a95cdb1f8ee901494922`
- Touches the design: no
- Member outcomes existed: no

**Why.** The independent scheme behind the figures for flow over drops had no wall at the end of its grid, so it arrived late and the solver looked earlier
than it is (gap 211). The solver has not changed. No member of any block has been run, and no Langtang arrival or reach was read. No threshold, prior, seed, block or design hash changes.

**Known directions of bias (section 3.3).** This replaces the first figure of amendment 9, which amendment 14 let stand:

- early: flow over level ground broken by drops of 4 to 100 m, by 7 to 46 % at 60 m cells and 4 to 22 % at 30 m, on seven beds with the grid at four places on
  each, against the independent scheme at 3.75 m cells with a wall at both ends (`reports/runout/grid_convergence_v0.7.0.json`). v0.6.0 gives the same;
- early, and not listed before: water in a channel two cells wide at 45 degrees crosses pools too early at 60 m cells, by 34 to 47 % on the one test bed where the effect on arrival could be measured (gap 212).

The net direction on this corridor is still not known. What amendment 9 says of the grid stands: at 60 m one of the seven beds is within 10 % at every place of the grid, at 30 m four.

**L2.** The launch program now also reads the missed cases of `tests/unit/models/test_runout_solver_pools.py`, two pools in a diagonal channel. So it counts 38 cases, not 36.
24 have a number at 60 m cells and 22 at 30 m (`reports/runout/arrival_effects_v0.7.0.json`). The others have none, one of the two new ones among them, so L2 stays refused.

### Amendment 18 (2026-12-31): the chance of arrival is published, and four volume classes beside the whole range

- sha256 of this file before it: `1b9b1e89025703fb7df45fd045dee7aeacb21dba1d14b00358d30e912b73adf1`
- Touches the design: yes
- Member outcomes existed: no

**Why.** On 31 December 2026 the owner said yes to two fields of the published forecast: the chance that the flow arrives at a place (question 1 of section 9) and, when no volume is
known, an answer for each of four volume classes (ADR-0035, decisions 1 to 3, 6 and 7). Its decisions 4 and 5, on warnings and on sources of a volume, are not accepted and nothing here rests on them.
An AI agent wrote this amendment before the code. No member of any block has been run. No prior, seed, block, size, gate, threshold or design hash changes.

**The chance of arrival (2.4, 2.6).** `CascadeForecast` gets the optional list `transect_reach`: place, the range of 2.4, the horizon, and how many runs were used, arrived, stopped short, were still moving
and failed. The censored share of 2.6 follows from the counts. The version goes from 0.3.0 to 0.4.0. The chance is a **share of simulations** and not a proven probability. `best` stays `a/n`:
a failed run is not known to have arrived, so with failures `best` can only be too low, and `high` counts them all as arrivals. A place that no run reaches is listed with a share of 0 and its upper limit.

**The classes.** With no volume supplied, the forecast gives the whole range as before, and beside it the list `volume_classes`:

- Four equal parts of the logarithm of the design's volume range. The edges are `low * (high / low)**(k / 4)`, worked out in code from the range of 5.1. For 10 to 200 million m³ they are
  about 21.1, 44.7 and 94.6, and each class is a factor 2.11 wide.
- A run exactly on an inner edge belongs to the class above it. So every run is in one class before any widening.
- Each class is an ordinary selection by 2.3 to 2.5: the same ranks, regimes, allowances and observations, its own chance of arrival. Damming and runout distance are given for the whole range only.
- **Too few members.** A class with fewer than 128 is widened by the rule of 2.3. It then publishes the edges of the class and the wider range its runs came from, and says that it was widened.
  Its runs then overlap with those of its neighbours.
- **Too few arrivals.** With 1 to 18 arrivals the class gives its smallest and largest, no central value, and says that they are too few for a 5 % bound. With none it gives the share of 0 and no arrival time, and says so.
  If its failed runs leave no bound (2.5), it says that.
- **An observation that no run of the class reproduces** is not used for that class, and the class says that its numbers ignore it. This is not called a failure of the model while other classes reproduce it.
- Every class carries the words "class k of 4, volume not known". **No class is called likely.** That each holds about a quarter of the runs is a convention of the design.
- With a volume supplied there are no classes. Every forecast stays `unqualified` (amendment 3).

**What it costs** *[computed from the design's own draws, parameters only]*. The 640 library members fall into the classes as 160, 154, 163 and 163, and the 128 of the verification block as 30, 34, 25 and 39.
These counts do not depend on the range, because a member's volume moves with it. The chance that a given class of a library of 640 has fewer than 128 is 0.12 %.

**Test A: do the classes work, and are they needed?** From `docs/VOLUME_OPTIONS.md`, section 4, written again for this range. Data: the library and the verification block. No extra run. It is judged once,
after the calibration report. It is **not a gate** of section 4, and no code counts it yet.

- **A1, does the code do what it says?** For each class and place: fresh arrivals before the lower bound, fresh arrivals after the upper bound, and the number of fresh arrivals, each against its region of G-ver.
  The regions are widened so that all counts together (at most 48) fail a correct library 1 % of the time: each is taken at 1 % divided by the number of counts. If one fails, the same is done once with
  `verification2`, which is run only if G-ver, G-cov or G-twin had already asked for it (amendment 2); without it, or if it fails too, no classes are published until a further amendment
  says why. Fresh members count for the range a class drew from. Correct code passes by construction: this is no evidence about real slides.
- **A2, are classes needed?** At each place where the class with the largest volumes has 100 arrivals or more: the eight folds of G-cov, the lower bound from all members of seven folds, and the arrivals of that class in the eighth
  that come before it. The place shows a need if that count would come up at a true share of 5 % with a chance of at most 0.25 %. **If no such place shows it, only the whole range is published from then on.**
  If no place has 100 arrivals, A2 has no answer, the classes stay, and the forecast says so.

| Arrivals of the largest class | Early ones that show a need | Found if the true share is 12 % | 15 % | 20 % |
|---|---|---|---|---|
| 100 | 13 | 0.42 | 0.75 | 0.98 |
| 120 | 15 | 0.48 | 0.81 | 0.99 |
| 140 | 16 | 0.62 | 0.91 | 1.00 |
| 160 | 18 | 0.65 | 0.93 | 1.00 |

*[exact, binomial; the folds share members, so it is close and not exact for them]*

**Against the study's numbers, which were for 10 to 160 million m³.** Changed: the edges (20, 40 and 80 there) and the width of a class (2.0 there). Unchanged, computed again: 160 members a class on average, 0.12 % (the study
rounds it to 0.1 %), 18 early ones among 160, and the chances 0.93 and 0.65. **Not computed again:** the study's estimate that the largest class breaks the early bound 12 to 19 % of the time. It rests on stored runs of a replaced
solver on the Langtang corridor, whose arrivals were not to be read for this. So nobody knows it for 10 to 200, and the table gives the power for several shares instead. New here: what follows when A1 fails twice, and what
follows when no place has 100 arrivals.

**Until test A is judged, every forecast with classes says that it has not been.**

### Amendment 19 (2026-12-31): when a volume class gives no numbers

- sha256 of this file before it: `3788b31893d31c9638add54996e5c8af5a6772230e14effa6aca2c3a0fa4976b`
- Touches the design: yes
- Member outcomes existed: no

**Why.** A second AI agent tried to break the code of amendment 18 on made-up runs. A class whose runs all contradicted an observation still published narrow intervals, and looked better supported than the one class that fitted.
A widened class could answer from borrowed runs only. In a library with fewer than 128 members every class was the whole range under another name. No member of any block has been run. No prior, seed, block, size, gate, threshold or design hash changes.

**A class now gives no chance and no arrival time**, says why, and counts 0 runs, in these cases. They replace what amendment 18 says of an observation that no run of a class reproduces.

- **An observation that no run inside the edges of the class reproduces**, together with the observations before it. Runs borrowed by widening do not count for this, and neither do failed runs, of which nothing is known. The same holds
  if the observed window runs past `H` and no such run arrives in the part before it.
- **Widening that ends at the whole range.** The class would only repeat the whole-range forecast.

"Nothing given" means that the simulations say nothing usable for that class. It does not rule the class out, and the forecast says so. The whole range keeps the rules of 2.3 and amendment 10.

**Test A** leaves such a class out. It is judged without observations, so only the second case could matter there.

**An empty mobility regime.** After an observation no selected run may be left in a regime. The limits of 2.4 then cover the other regime only, and the forecast says so. The numbers are as before.

## 12. References

DOIs resolved through `https://api.crossref.org/works/<doi>` on 2026-12-24.

- Clopper and Pearson (1934), Biometrika. 10.1093/biomet/26.4.404
- Wilks (1941), Annals of Mathematical Statistics. 10.1214/aoms/1177731788
- Vovk, Gammerman and Shafer (2005), *Algorithmic Learning in a Random World*. 10.1007/b106715
- Vovk (2013), Machine Learning. 10.1007/s10994-013-5355-6
- Wilkinson (2013), Statistical Applications in Genetics and Molecular Biology.
  10.1515/sagmb-2013-0010
- Lei, G'Sell, Rinaldo, Tibshirani and Wasserman (2018), JASA. 10.1080/01621459.2017.1307116
- Foygel Barber, Candès, Ramdas and Tibshirani (2020), Information and Inference.
  10.1093/imaiai/iaaa017
- Park (2026), preprint. 10.31223/x5250r
- Dahal, Dangol, Khatiwada and Pudasaini (2026), preprint. 10.31223/x5rr8v
- Carlà, Tofani and Casagli (2026), Landslides. 10.1007/s10346-026-02886-8
- Wu, Jiao, Gautam and Thapa (2026), preprint. 10.21203/rs.3.rs-11386405/v1
- Mehraj et al. (2026), preprint. 10.21203/rs.3.rs-11990148/v1
- ICIMOD (2026), report. 10.53055/icimod.1150
- Joshi, Bohara and Pandeya (2026), Momentum International Journal of Civil Engineering.
  10.64123/mijce.v3.i1.1
