# serac

Open-source model of high-mountain rock-ice avalanche cascades: bedrock and hanging-glacier
failure, frictional-melt rock-ice avalanche, bulked debris flow, landslide-dam formation and
secondary outburst surges, propagating tens to a hundred kilometres downstream in hours.

Motivating event: Langtang Lirung / Lhende Khola / Bhote Koshi / Trishuli, 26 August 2026
(USGS `us7000tbwb`). Reference events include Chamoli 2021, Sedongpu 2017–2018, Aru Co 2016,
Blatten 2025 and Kolka 2002.

serac is a standalone project: no parent organisation, no private dependencies. Downstream
consumers integrate through the versioned JSON Schemas in `contracts/`, never by importing
`serac` internals. They have to update before serac does: `contracts/README.md` says why.

> **Two readers stop here.** If you will draw the source outlines, read `docs/SOURCE_OUTLINES.md` and nothing
> else. If you are the owner and still have blind questions to answer, go straight to
> [`docs/OWNER_DECISIONS.md`](docs/OWNER_DECISIONS.md): this page says how the model compares with Langtang.

> **Status on 30 December 2026: research code. Do not use it for warnings or decisions.**
> No model has been validated against events and none has been promoted. AI agents wrote and reviewed
> this work; no person has reviewed it. Start with [`docs/HANDOVER.md`](docs/HANDOVER.md).

## What serac is

Four layers, from slow to fast:

| Layer | Horizon | What it should do | Where it stands |
|---|---|---|---|
| L0 Inventory | years → months | list the slopes that deserve monitoring | **Design only** (ADR-0023). Nothing is built |
| L1 Watch | months → days | rank slopes by satellite-measured movement | **No current result.** The code was repaired on 24 December 2026, the published backtests were withdrawn, and the corrected version has not been run |
| L2 Detect | seconds → 3 min | recognise a mass movement in seismic records (M1) and estimate its force and mass (M2) | **Not usable.** M1 raised 29 false alarms in 6 hours of ordinary background, and the detector meant to replace it stopped in development. M2's forces, masses and bearings are unreliable because of a filter fault, and the version that repairs it failed its own tests (known gaps 82 and 100) |
| L3 Cascade | seconds → hours | estimate how far and how fast the flow runs, write an alert, estimate avoided loss | **Not usable.** The frozen runs stop short of the motivating event because of the ranges tried and a fault of solver v0.2.0. Solver v0.7.0 does not have that fault. A forecast is to be read off a stored ensemble of runs with it (ADR-0019), and none has been run. No alert has been produced for a real event, and no loss has been costed for any asset (costs are published for 7 of the 14 at Langtang, `docs/ASSET_VALUES.md`) |

What does work: 14 event records with a source for every number, a ledger of where all data came from,
refusals when the data cannot support an answer, alert messages that follow the CAP 1.2 standard, and
checks that go red when a model misses its target. Three of the eleven validation suites are red today, for
that reason. `RELEASE_STATUS.md` has the details.

## What serac is not

- serac does **not** predict the day or hour of a bedrock collapse from satellites. That is not a
  goal and it is not a claim anywhere in this code, documentation or output.
- It is not an alert system. The live lane emits `status=Test`, `scope=Private` messages without an
  area, and runs a placeholder detector by default. Nothing has been sent anywhere.
- It has no measured warning time. The ≤ 180 s from detachment to alert is a design budget. The
  detection of Chamoli 2021 at 210 s that this file used to quote is **withdrawn**: the test stream began
  60 s before the event and stopped at the first alarm, and on longer records the same detector raises
  four alarms in the hour before the event (`reports/m1/streaming_review_2026-12-24.json`). The 60 s
  detection budget is out of reach for this design in any case (`docs/ARCHITECTURE.md` §4.3).
- It has no runout forecast for a real event. Of 230 older, frozen simulations of the Langtang corridor, 45 reach
  the first river transect, 6 to 41 minutes later than recorded, and none reaches the other three
  (`reports/runout_range/REPORT.md`). A benchmark on six other past sites has its rules fixed
  (`reports/runout_benchmark/PREREGISTRATION.md`) and its code written, but no runout model has been scored on it.
- It does not fill gaps with guesses. A number is `null` when no reliable estimate exists or when published
  ones disagree too widely. The Langtang 2026 volume is `null`: thirteen attributed estimates differ by
  more than a factor of ten.
- serac owns no satellites and no seismic network.

## Quickstart

You need [`uv`](https://docs.astral.sh/uv/) and git.

```bash
git clone https://github.com/dizzy1900/serac && cd serac
# macOS only: brew install libomp
uv sync --all-extras        # locked environment, Python 3.12
make help                   # list make targets
make lint typecheck test    # ruff, mypy --strict, offline tests (network blocked)
uv run serac --help         # CLI entrypoint
uv run serac validate all   # every suite, offline; exit code 3 is expected today (unmet criteria)
```

To build a small feature cube from the committed samples (a fresh clone has no `data/raw`, so without
`--raw-root` every layer that needs a fetched file stays empty and the build warns):

```bash
uv run serac cube build --aoi chamoli-rishiganga --from 2021-01-01 --to 2021-02-15 --raw-root data/fixtures
```

The result is a test of the plumbing, not a data set: its two radar (InSAR) layers are **synthetic**, its
elevation layers cover only part of the area, and the layers that were never fetched are empty.
`reports/cube/chamoli-rishiganga.json`, which the command writes, says which is which.

No credentials and no data download are needed for any of these after the first install. To resume the
work, read [`docs/HANDOVER.md`](docs/HANDOVER.md).

Make targets:

| Target | Purpose |
|---|---|
| `make test` | offline suite; any network socket fails the test |
| `make smoke-online` | network tests with `SERAC_ONLINE=1`; allowed to skip |
| `make validate-events` / `validate-aoi` / `validate-ingest` / `validate-cube` / `validate-stream` / `validate-contracts` / `validate-lfh` / `validate-discriminator` / `validate-runout` / `validate-watch` / `validate-e2e` | the eleven individual suites |
| `make validate-serac` | every suite, all of them even when one fails, then a validation stamp |
| `make promote` | refuses unless `validate-serac` passed on a clean tree at HEAD **and** `PROMOTE_APPROVED_BY` names the human approving it; the name goes into the promotion record |
| `make underwriting-check` | avoided loss for the Lhende AOI on the Langtang replay; uncostable assets are `undetermined`, not zero |
| `make replay EVENT=chamoli-2021 SPEED=max` | replay archived waveforms through the lane; writes `reports/replay/<event>.json` |
| `make dvc-remote` | configure the DVC remote from `DVC_REMOTE_URL` |

The alerts of `make replay` come from the placeholder detector. They are `Test` messages, it can fire on
background noise, and they show that the parts connect, not that an event was detected.

`make validate-lfh`, `make validate-discriminator`, `make validate-runout` and `make validate-serac` fail today, on criteria that
are not met. `make promote` is therefore blocked. `RELEASE_STATUS.md` explains each one.

Credentials (none needed for `make test`; all believed free, verify on registration): copy `.env.example` to `.env`
and see `docs/CREDENTIALS.md`. Local Redis for the streaming lane:
`docker compose -f infra/docker/compose.yaml up -d` (written and never brought up: `infra/docker/README.md`).

The deployment unit is a plain Docker image built from the repository root:
`docker build -f infra/docker/Dockerfile -t serac:$(git rev-parse --short HEAD) .`
**No image has been pushed to any registry**, so the tags in `infra/jobs/*.yaml` are
deliberately unresolvable placeholders; build and tag your own (`RELEASE_STATUS.md`
Known gap 68).

## Documentation

| Document | Contents |
|---|---|
| `docs/HANDOVER.md` | **start here**: where the project stands, what to do next, which decisions are the owner's |
| `docs/NEXT_WORKFLOWS.md` | the next pieces of work, each ready to pick up |
| `docs/FROM_ANSWER_TO_RUN.md` | the steps from the owner's choice of a river bed to the first run of the ensemble |
| `docs/OWNER_DECISIONS.md` | every question that waits for the owner, with a form to answer it |
| `docs/SPECIALIST_REVIEW.md`, `docs/SPECIALIST_INVITATION.md`, `docs/SOURCE_OUTLINES.md` | what to give an outside specialist, and the person who draws the source outlines |
| `RELEASE_STATUS.md` | maturity ledger and numbered known gaps |
| `CLAUDE.md` | how to work in this repo: non-negotiables, rules, things never to claim. `AGENTS.md` points other AI agents to it |
| `docs/ARCHITECTURE.md` | C4 L1–L3, the batch EO lane and the real-time seismic lane, latency budget, observation cadence |
| `docs/adr/` | one record per decision |
| `docs/CREDENTIALS.md` | every `.env` variable, where to get it, which adapter needs it |
| `docs/DATA_SOURCES.md` | every data source: URL, licence, cadence, latency, credentials, known gaps |
| `docs/KNOWN_GAPS.md` | every known gap in one line: whether it is closed, what it touches, who can close it, and the ten that matter most |
| `docs/STATE_OF_THE_ART.md` | serac beside published methods and systems that really run, with a ranked list of what would help most |
| `docs/WARNING_MESSAGE.md` | what a warning should say and where people should go, what serac's says, and questions for an authority |
| `docs/VALLEY_ALARM.md` | what an alarm in one valley of Nepal could look like, whom it could help, and what would show that it is not worth building. Not for planning |
| `docs/ARRIVAL_TIMES.md` | when past flows and floods reached places down their valleys, and why that gives no time band yet. Not for planning |
| `docs/ASSET_VALUES.md` | published costs of the Langtang assets |
| `docs/EVENT_LIBRARY.md` | how to add an event; `Range` / `FieldNote` / `SourceRef`; the fourteen records |
| `reports/` | model cards (`reports/MODEL_CARD_*.md`), pre-registrations and results |
| `CONTRIBUTING.md` | ground rules and workflow |
| `infra/docker/README.md`, `infra/jobs/README.md` | deployment image and dev compose; portable job manifests for scaled runs |

## Layout

```
contracts/            published JSON Schemas (generated)
data/events, data/aoi event records and AOI definitions (committed)
data/fixtures/        tiny real samples for offline tests
data/benchmark/       event packs for the runout benchmark: inputs and outcomes kept apart
data/raw|interim|features   gitignored; meant for DVC, which has recorded nothing yet (gap 10)
data/manifest.jsonl   provenance ledger
src/serac/{domain,ports,adapters,pipelines,streaming,validation,cli.py}
src/serac/models/{discriminator,lfh,watch,runout}, src/serac/cascade, src/serac/alerting
src/serac/benchmark/  hindcast benchmark for the runout model (no model scored yet)
tests/{unit,integration,contract}; tests/fixtures/synthetic (the only home for synthetic data)
infra/{docker,jobs}
```

Licence: Apache-2.0.
