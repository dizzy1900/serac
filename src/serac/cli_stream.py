"""`serac stream ...` and `serac replay ...`: the real-time lane from the command line.

Exposes:

* `app` — Typer with `run seedlink|detector|cap [--bus in_memory|redis]`, `golden`, and
  `replay`; mount as `serac stream`.
* `replay` — the command function, so `serac.cli` can also mount it at the top level as
  `serac replay` (`app.command("replay")(cli_stream.replay)`).
"""

from __future__ import annotations

import threading
import time
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Literal

import typer

from serac.adapters.bus.in_memory import InMemoryBus
from serac.domain.seismic import Sncl
from serac.pipelines.replay import ReplayConfig, parse_speed, run_replay
from serac.ports.bus import MessageBus
from serac.ports.seismic import StationRef
from serac.settings import get_settings
from serac.streaming.cap_stage import build_cap_stage, cap_lane_banner, parse_cap_kind
from serac.streaming.detector_stub import DetectorStub, DetectorStubConfig
from serac.streaming.golden import (
    DEFAULT_EVENT,
    compute_golden,
    diff_golden,
    golden_path,
    load_golden,
    write_golden,
)
from serac.streaming.replay_source import FixtureNotFetchedError
from serac.streaming.stage import DEFAULT_CONSUMER, Stage, StageRunner

BusName = Literal["in_memory", "redis"]

# Exit codes of `feed-status`. 1 is any crash of Python and 2 a wrong command line.
FEED_QUIET, FEED_DEAD, FEED_FILE_UNUSABLE = 3, 4, 5

app = typer.Typer(
    name="stream", help="Real-time lane: run stages, replay, golden.", no_args_is_help=True
)
run_app = typer.Typer(name="run", help="Run one stage against a bus.", no_args_is_help=True)
app.add_typer(run_app, name="run")

BusOption = Annotated[
    str, typer.Option("--bus", help="in_memory (single process) or redis (SERAC_REDIS_URL).")
]
RepoOption = Annotated[Path, typer.Option("--repo", help="Repository root.")]


def _consumer_name(value: str) -> str:
    if not value.strip():
        raise typer.BadParameter("a consumer needs a name")
    return value


ConsumerOption = Annotated[
    str,
    typer.Option(
        "--consumer",
        callback=_consumer_name,
        help=(
            "This process's name in the stage's consumer group. Only one live process may use a "
            "name: a second one with the same name takes the messages the first is still "
            "handling. Keep the name across restarts, so that a restart recovers its own work."
        ),
    ),
]


@app.callback()
def _group() -> None:
    """Real-time seismic lane (Test-only CAP; not an alert system)."""


def _bus(name: str) -> MessageBus:
    if name == "in_memory":
        return InMemoryBus()
    if name == "redis":
        from serac.adapters.bus.redis_streams import RedisStreamsBus

        return RedisStreamsBus.from_url(get_settings().serac_redis_url)
    raise typer.BadParameter(f"unknown bus {name!r}; use in_memory or redis")


def _run_stage(
    stage: Stage,
    bus: MessageBus,
    max_seconds: float | None,
    consumer: str = DEFAULT_CONSUMER,
) -> None:
    """Run until stopped. Exits 1 when any message was dead-lettered or lost, and says how many."""
    runner = StageRunner(bus, stage, consumer=consumer)
    deadline = None if max_seconds is None else time.monotonic() + max_seconds
    try:
        processed = runner.run_forever(
            should_stop=lambda: deadline is not None and time.monotonic() >= deadline
        )
    except KeyboardInterrupt:
        processed = runner.processed
    finally:
        bus.close()
    typer.echo(f"{stage.name}: processed {processed}, published {runner.published}")
    if runner.dead_lettered:
        typer.secho(
            f"{stage.name}: {runner.dead_lettered} message(s) DEAD-LETTERED; "
            f"see {stage.input_topic}.dead for each one and why",
            fg=typer.colors.RED,
            err=True,
        )
    if runner.lost_unread:
        typer.secho(
            f"{stage.name}: {runner.lost_unread} message(s) LOST: trimmed from "
            f"{stage.input_topic} before this stage read them",
            fg=typer.colors.RED,
            err=True,
        )
    if runner.dead_lettered or runner.lost_unread:
        raise typer.Exit(1)


@run_app.command("seedlink")
def run_seedlink(
    stream: Annotated[
        list[str], typer.Option("--stream", help="NET.STA.LOC.CHA to subscribe (repeatable).")
    ],
    bus: BusOption = "in_memory",
    server: Annotated[
        str | None,
        typer.Option(
            "--server",
            help="host:port, or several with commas, in order; default from settings.",
        ),
    ] = None,
    max_chunks: Annotated[
        int | None, typer.Option("--max-chunks", help="Stop after N chunks.")
    ] = None,
    max_reconnects: Annotated[
        int | None,
        typer.Option(
            "--max-reconnects", help="Give up after more than N failures in a row; default never."
        ),
    ] = None,
    status_every: Annotated[
        float, typer.Option("--status-every", min=1, help="Seconds between status lines (stderr).")
    ] = 300.0,
    state: Annotated[
        Path | None,
        typer.Option(
            "--state",
            help=(
                "File in which the feed notes what it handed over, so that a restart asks for "
                "what was missed. Without it a restart forgets. One file for one program."
            ),
        ),
    ] = None,
    start_anew: Annotated[
        bool,
        typer.Option(
            "--start-anew",
            help="Rename an existing --state file and begin without a memory. For a person to "
            "decide; not for a supervisor.",
        ),
    ] = False,
    dry_run: Annotated[bool, typer.Option("--dry-run", help="Describe; do not connect.")] = False,
) -> None:
    """Ingest a SeedLink feed onto serac.waveforms (endpoint unverified; see RELEASE_STATUS).

    Runs until stopped. A lost connection is tried again, also at the next server. Nothing in
    serac starts the program again if it dies: `serac stream feed-status` says when it has.
    """
    from serac.adapters.seismic.feed_memory import FeedMemory, FeedMemoryError, set_aside
    from serac.adapters.seismic.seedlink import SeedLinkFeed
    from serac.domain.seismic import Sncl
    from serac.streaming.seedlink_ingestor import SeedLinkIngestor

    sncls = [Sncl.from_key(key) for key in stream]
    feed = SeedLinkFeed(server, max_reconnects=max_reconnects)
    feed.subscribe(sncls)
    if dry_run:
        for key, value in feed.describe().as_dict().items():
            typer.echo(f"{key}: {value}")
        return
    message_bus = _bus(bus)
    memory = None
    if state is None:
        typer.echo("no --state file: a restart will not ask for what it missed", err=True)
    else:
        try:
            if start_anew and (aside := set_aside(state, datetime.now(tz=UTC))):
                typer.echo(f"starting anew; the old state is in {aside}", err=True)
            memory = FeedMemory(
                state, servers=feed.servers, streams=stream, now=datetime.now(tz=UTC)
            )
        except (FeedMemoryError, OSError) as exc:
            message_bus.close()
            typer.secho(
                f"serac stream run seedlink: REFUSED, nothing is listening: {exc}. "
                "--start-anew puts the file aside and begins without it",
                fg=typer.colors.RED,
                err=True,
            )
            raise typer.Exit(FEED_FILE_UNUSABLE) from exc
        typer.echo(
            f"{state}: "
            + (
                "new; what came before now will not be asked for"
                if memory.recalled is None
                else f"goes on; the last sign of life was at {memory.recalled.last_beat}"
            ),
            err=True,
        )
        feed = SeedLinkFeed(server, max_reconnects=max_reconnects, memory=memory)
        feed.subscribe(sncls)
    ended = threading.Event()

    def say_status() -> None:
        while not ended.wait(status_every):
            typer.echo(feed.status().line(datetime.now(tz=UTC)), err=True)

    threading.Thread(target=say_status, name="feed-status", daemon=True).start()
    try:
        summary = SeedLinkIngestor(feed, message_bus).run(sncls, max_chunks=max_chunks)
    finally:
        ended.set()
        message_bus.close()
        if memory is not None:
            memory.close(datetime.now(tz=UTC))
        typer.echo(feed.status().line(datetime.now(tz=UTC)), err=True)
    typer.echo(f"published {summary.chunks_published} chunks from {feed.server}")


@app.command("feed-status")
def feed_status(
    state: Annotated[Path, typer.Argument(help="The --state file of `serac stream run seedlink`.")],
    quiet_after: Annotated[
        float,
        typer.Option("--quiet-after", min=1, help="Seconds without any new record that are bad."),
    ] = 300.0,
) -> None:
    """Say from its state file whether the live feed is alive, and since when nothing came.

    Exit code 0: alive, and records come. 3: alive, but no stream has brought a record for
    longer than --quiet-after. 4: not alive, or what takes the records hangs. 5: the file is
    missing, damaged or foreign, or a clock is wrong, so nobody can tell. Restart the program
    on 4 only: on 3 the servers or the
    line are at fault, and the feed goes on trying by itself.
    """
    from serac.adapters.seismic.feed_memory import AHEAD_S, FeedMemoryError, read_life

    now = datetime.now(tz=UTC)
    try:
        life = read_life(state)
    except (FeedMemoryError, OSError) as exc:
        typer.echo(f"CANNOT TELL: {exc}", err=True)
        raise typer.Exit(FEED_FILE_UNUSABLE) from exc

    def at(when: datetime | None) -> str:
        if when is None:
            return "never"
        return f"{when:%Y-%m-%dT%H:%M:%SZ} ({(now - when).total_seconds():.0f} s ago)"

    ahead = [t for t in (life.last_beat, life.no_record_since) if t is not None and t > now]
    if ahead and (max(ahead) - now).total_seconds() > AHEAD_S:
        typer.echo(f"CANNOT TELL: the file was written at {max(ahead)}, still to come", err=True)
        raise typer.Exit(FEED_FILE_UNUSABLE)
    alive, silent = life.alive(now), life.silent_s(now)
    quiet = silent > quiet_after
    typer.echo(
        ("ALIVE, BUT NOTHING COMES" if quiet else "alive")
        if alive
        else (
            "STOPPED at " + at(life.ended)
            if life.ended
            else "HANGS on one record since " + at(life.handing_since)
            if life.hangs
            else "NOT ALIVE"
        )
    )
    typer.echo(f"last sign of life: {at(life.last_beat)}")
    typer.echo(f"no new record since: {at(life.no_record_since)}")
    typer.echo(
        f"{'connected to' if alive and life.connected else 'not connected; last used'} "
        f"{life.server or 'no server yet'}"
        + (f"; last error: {life.last_error}" if life.last_error else "")
    )
    for name, stream in sorted(life.streams.items()):
        typer.echo(
            f"  {name}: last record {at(stream.arrived if stream else None)}, "
            + (f"{stream.gaps} gaps ({stream.missing_s:.0f} s)" if stream else "none so far")
        )
    if not alive:
        raise typer.Exit(FEED_DEAD)
    if quiet:
        raise typer.Exit(FEED_QUIET)


@run_app.command("detector")
def run_detector(
    bus: BusOption = "in_memory",
    consumer: ConsumerOption = DEFAULT_CONSUMER,
    max_seconds: Annotated[float | None, typer.Option("--max-seconds")] = None,
    allow_synthetic: Annotated[bool, typer.Option("--allow-synthetic")] = False,
    detector: Annotated[
        str,
        typer.Option(
            "--detector",
            help=(
                "stub (default) or discriminator. The stub stays the default while "
                "validate-discriminator reports an unmet criterion; the same rule the replay "
                "lane follows."
            ),
        ),
    ] = "stub",
    repo: RepoOption = Path("."),
    inventory: Annotated[
        Path | None,
        typer.Option(
            "--inventory",
            help="StationXML for instrument response. Required by the trained detector.",
        ),
    ] = None,
) -> None:
    """Run the detector stage (serac.waveforms -> serac.detections).

    Until 2026-09-10 this command could only run the stub, so the live lane and the replay lane
    disagreed about what serac could do: `serac replay --detector discriminator` mounted the
    trained model and `serac stream run detector` had no way to. Both now call the same factory.

    Selecting `discriminator` mounts a real model and **does not** make this an alert system: the
    CAP stage downstream still emits `status=Test` (research output, not an operational alert),
    and the model itself has never been promoted.
    """
    if detector not in {"stub", "discriminator"}:
        typer.echo(
            f"serac stream run detector: unknown detector {detector!r}; use stub or discriminator",
            err=True,
        )
        raise typer.Exit(1)
    if detector == "stub":
        _run_stage(
            DetectorStub(DetectorStubConfig(allow_synthetic=allow_synthetic)),
            _bus(bus),
            max_seconds,
            consumer,
        )
        return

    from serac.pipelines.replay import ReplayError, build_trained_detector
    from serac.streaming.detector_stage import DetectorStage

    try:
        trained = build_trained_detector("discriminator", repo_root=repo, inventory_path=inventory)
    except ReplayError as exc:
        # A missing artifact is an error, never a quiet fall back to the stub: a lane that says
        # it ran the trained model must have run it.
        typer.echo(f"serac stream run detector: {exc}", err=True)
        raise typer.Exit(1) from exc
    info = trained.info()
    typer.echo(
        f"detector={info.name} version={info.version} is_stub={info.is_stub}; the CAP stage "
        "downstream emits status=Test (research output, not an alert system)"
    )
    _run_stage(DetectorStage(trained), _bus(bus), max_seconds, consumer)


@run_app.command("cap")
def run_cap(
    bus: BusOption = "in_memory",
    consumer: ConsumerOption = DEFAULT_CONSUMER,
    max_seconds: Annotated[float | None, typer.Option("--max-seconds")] = None,
    repo: RepoOption = Path("."),
    cap: Annotated[
        str,
        typer.Option(
            "--cap",
            help=(
                "xsd (default): real CAP 1.2 generator via serac.adapters.cap.cap12.render. "
                "stub: CapStub, for golden fixtures that pin stub XML."
            ),
        ),
    ] = "xsd",
) -> None:
    """Render detections to CAP 1.2 (status=Test). This is not an alert system."""
    try:
        kind = parse_cap_kind(cap)
    except ValueError as exc:
        typer.echo(f"serac stream run cap: {exc}", err=True)
        raise typer.Exit(1) from exc
    xsd = repo / "contracts" / "vendor" / "cap" / "CAP-v1.2.xsd"
    typer.echo(cap_lane_banner(kind))
    _run_stage(build_cap_stage(kind, xsd_path=xsd), _bus(bus), max_seconds, consumer)


@app.command("golden")
def golden(
    event: Annotated[str, typer.Option("--event")] = DEFAULT_EVENT,
    update: Annotated[bool, typer.Option("--update", help="Rewrite the golden file.")] = False,
    repo: RepoOption = Path("."),
) -> None:
    """Check (or --update) the detector stub's golden ratio record for a real fixture."""
    path = golden_path(repo, event)
    actual = compute_golden(repo, event)
    if update:
        write_golden(actual, path)
        typer.echo(f"wrote {path} ({actual['n_ratios']} ratios, {actual['n_fired']} fired)")
        return
    if not path.exists():
        typer.echo(f"{path} missing; run with --update", err=True)
        raise typer.Exit(code=1)
    diff = diff_golden(load_golden(path), actual)
    if diff:
        for line in diff:
            typer.echo(line, err=True)
        raise typer.Exit(code=1)
    typer.echo(f"golden matches {path}")


@app.command("replay")
def replay(
    event: Annotated[str, typer.Option("--event", help="Fixture event id or synthetic-lp-burst.")],
    speed: Annotated[str, typer.Option("--speed", help="1.0 (paced) or max.")] = "max",
    chunk_seconds: Annotated[float, typer.Option("--chunk-seconds")] = 5.0,
    detector: Annotated[
        str,
        typer.Option(
            "--detector",
            help=(
                "stub (default) or discriminator. The stub remains the default while "
                "validate-discriminator reports an unmet criterion."
            ),
        ),
    ] = "stub",
    cap: Annotated[
        str,
        typer.Option(
            "--cap",
            help=(
                "xsd (default): real CAP 1.2 generator. stub: CapStub, for fixtures that "
                "pin stub XML."
            ),
        ),
    ] = "xsd",
    bus: BusOption = "in_memory",
    report_dir: Annotated[Path | None, typer.Option("--report-dir")] = None,
    online: Annotated[
        bool, typer.Option("--online", help="Fetch from FDSN if no fixture.")
    ] = False,
    repo: RepoOption = Path("."),
) -> None:
    """Replay an event window through the lane and write reports/replay/<event>.json.

    CAP messages are status=Test. This is not an alert system.
    """
    if bus not in ("in_memory", "redis"):
        raise typer.BadParameter(f"unknown bus {bus!r}; use in_memory or redis")
    try:
        cap_kind = parse_cap_kind(cap)
    except ValueError as exc:
        typer.echo(f"serac replay: {exc}", err=True)
        raise typer.Exit(1) from exc
    config = ReplayConfig(
        event_id=event,
        speed=parse_speed(speed),
        chunk_seconds=chunk_seconds,
        bus="redis" if bus == "redis" else "in_memory",
        detector_kind="discriminator" if detector == "discriminator" else "stub",
        cap_kind=cap_kind,
        report_dir=report_dir,
        online=online,
        repo_root=repo,
    )
    try:
        report = run_replay(config, fetch_online=_fetch_online if online else None)
    except FixtureNotFetchedError as exc:
        typer.echo(f"not fetched: {exc}", err=True)
        raise typer.Exit(code=2) from exc
    out = (report_dir or repo / "reports" / "replay") / f"{event}.json"
    c = report.counts
    typer.echo(
        f"{event}: {report.status}; chunks {c.chunks_published}/{c.chunks_consumed} "
        f"(published/consumed), pending {c.pending_after_drain}, detections "
        f"{c.detections_emitted}, cap {c.cap_messages_emitted}; "
        f"detector={report.detector.name} stub={report.detector.is_stub} -> {out}"
    )
    typer.echo(cap_lane_banner(cap_kind))
    if report.status != "completed":
        typer.echo(f"error: {report.error}", err=True)
        raise typer.Exit(code=1)


REPLAY_MAX_SITES = 6


def nearest_site_channels(stations: Sequence[StationRef], *, max_sites: int) -> list[Sncl]:
    """All components of one sensor at each of the nearest `max_sites` sites.

    A site is `network.station`. Slicing the channel list instead returned four channels, which
    can be a single station, and the discriminator needs three.
    """
    sites: dict[str, list[StationRef]] = {}
    for ref in sorted(stations, key=lambda r: (r.distance_km or 0.0, r.sncl.key)):
        sites.setdefault(f"{ref.sncl.network}.{ref.sncl.station}", []).append(ref)
    chosen: list[Sncl] = []
    for refs in list(sites.values())[:max_sites]:
        sensor = min((r.sncl.channel[:1], r.sncl.location) for r in refs)
        chosen += sorted(
            {
                r.sncl.key: r.sncl for r in refs if (r.sncl.channel[:1], r.sncl.location) == sensor
            }.values(),
            key=lambda s: s.key,
        )
    return chosen


def _fetch_online(config: ReplayConfig) -> Path:
    """FDSN fetch for a replay with no fixture: needs an event record for time and place."""
    from datetime import timedelta

    from serac.adapters.seismic.fdsn import FdsnWaveformArchive
    from serac.adapters.storage.manifest_ledger import JsonlManifestLedger
    from serac.pipelines.replay import ReplayError, load_origin
    from serac.ports.seismic import StationQuery, WaveformRequest

    origin = load_origin(config.repo_root, config.event_id)
    if origin.origin_time_utc is None or origin.latitude is None or origin.longitude is None:
        raise ReplayError(
            f"--online needs data/events/{config.event_id}.json with time and source_location"
        )
    archive = FdsnWaveformArchive(repo_root=config.repo_root)
    start = origin.origin_time_utc - timedelta(minutes=2)
    end = origin.origin_time_utc + timedelta(minutes=6)
    stations = archive.search_stations(
        StationQuery(
            latitude=origin.latitude,
            longitude=origin.longitude,
            max_radius_km=500,
            channels=["BH?", "HH?"],
            start_utc=start,
            end_utc=end,
        )
    )
    if not stations:
        raise ReplayError("no open broadband channels within 500 km for the window")
    request = WaveformRequest(
        event_id=config.event_id,
        sncls=nearest_site_channels(stations, max_sites=REPLAY_MAX_SITES),
        start_utc=start,
        end_utc=end,
    )
    plan = archive.plan(request)
    typer.echo(
        f"fetching ~{plan.estimated_bytes} B from {plan.data_centre} ({plan.estimate_basis})"
    )
    dest = config.repo_root / "data" / "raw" / "fdsn_waveforms" / config.event_id
    ledger = JsonlManifestLedger(config.repo_root / "data" / "manifest.jsonl")
    archive.fetch(plan, dest, ledger)
    return dest


if __name__ == "__main__":  # pragma: no cover
    app()
