"""Run the pre-seal rules P1-P6 of LFH config 0.3.0 and write down what happened.

    python scripts/run_lfh_acceptance.py week taan-fiord-2015 --part 0/4
    python scripts/run_lfh_acceptance.py pre chamoli-2021
    python scripts/run_lfh_acceptance.py quakes lamplugh-glacier-2016
    python scripts/run_lfh_acceptance.py synthetic chamoli-2021
    python scripts/run_lfh_acceptance.py score

Each part appends one JSON line per window to `--work` and skips lines already there, so an
interrupted run continues. `score` joins the parts with the event runs under
`reports/m2/v0.3.0/` and writes `acceptance_pre_seal.json` and `null_windows.jsonl` beside them.
It scores whatever it finds: a suite that was not run fails its rule.

The records come from `scripts/fetch_lfh_records.py`. Nothing here opens Langtang or Blatten.
"""

# ruff: noqa: T201  (a script; progress goes to stdout)
from __future__ import annotations

import argparse
import json
import time
import warnings
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
import numpy as np

from serac.adapters.seismic.syngine import (
    SyngineGreensLibrary,
    as_arrays,
    geocentric_distance_azimuth,
    nearest_request,
)
from serac.adapters.storage.manifest_ledger import JsonlManifestLedger
from serac.models.lfh import acceptance as acc
from serac.models.lfh.config import CANDIDATE_CONFIG_VERSION, config_for_version
from serac.models.lfh.gsf import GreensCache, NodeSystems, _channel_kernel, build_grid
from serac.models.lfh.references import LfhTarget, load_references
from serac.models.lfh.waveforms import StationChannel
from serac.ports.greens import EarthModel
from serac.validation.result import git_sha

warnings.simplefilter("ignore")

NULLS = Path("data/interim/lfh_nulls")
WINDOWS = Path("data/references/lfh_null_windows.json")
GREENS = Path("data/interim/greens")
REPORTS = Path(f"reports/m2/v{CANDIDATE_CONFIG_VERSION}")
MULTIBAND = ("bingham-canyon-2013-1", "taan-fiord-2015", "lamplugh-glacier-2016", "chamoli-2021")
LH_ONLY = MULTIBAND[:3]
QUAKES = ("lamplugh-glacier-2016", "bingham-canyon-2013-1")
#: Every second one of the 40 noise windows before an event carries the synthetic sources.
SYNTHETIC_STEP = 2


class Bench:
    """One station set: its records, metadata, and the Green's-function work shared by windows."""

    def __init__(self, repo: Path, event: str, version: str = CANDIDATE_CONFIG_VERSION) -> None:
        self.repo, self.event = repo, event
        self.config = config_for_version(version)
        self.target: LfhTarget = load_references(repo).target(event)
        if self.target.role == "new_event":
            raise SystemExit(f"{event} is withheld from config {version} (pre-registration)")
        self.library = SyngineGreensLibrary(repo / GREENS, repo_root=repo, allow_network=False)
        self.ledger = JsonlManifestLedger(repo / "data" / "manifest.jsonl")
        self.cache = GreensCache(self.library, self.ledger, self.config)
        self.systems = NodeSystems(self.cache, self.config, stride=5)

    def inventory(self, fixture: str) -> Any:
        from obspy import read_inventory

        return read_inventory(str(self.repo / fixture / "stations.xml.gz"))

    def stream(self, paths: list[Path]) -> Any:
        from obspy import Stream, read

        out = Stream()
        for path in paths:
            out += read(str(path))
        return out

    def prepare(self, stream: Any, inventory: Any, trial: datetime) -> list[StationChannel]:
        return acc.prepare_window(
            stream,
            inventory,
            trial_origin=trial,
            source_lat=self.target.source_latitude,
            source_lon=self.target.source_longitude,
            config=self.config,
        )

    def run(self, channels: list[StationChannel], trial: datetime) -> tuple[Any, Any]:
        return acc.run_window(
            channels,
            trial_origin=trial,
            source_lat=self.target.source_latitude,
            source_lon=self.target.source_longitude,
            config=self.config,
            cache=self.cache,
            systems=self.systems,
        )


class Rows:
    """Append-only JSON lines, one per window, keyed so a rerun skips what is done."""

    def __init__(self, path: Path) -> None:
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        self.done = {row["key"] for row in read_rows([path])}

    def add(self, key: str, row: dict[str, Any]) -> None:
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps({"key": key, **row}) + "\n")
        self.done.add(key)


def read_rows(paths: list[Path]) -> list[dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for path in sorted(paths):
        if path.exists():
            for line in path.read_text(encoding="utf-8").splitlines():
                row = json.loads(line)
                out[row["key"]] = row
    return [out[key] for key in sorted(out)]


def _windows(
    bench: Bench, suite: str, stream: Any, inventory: Any, trials: list[datetime], rows: Rows
) -> None:
    started = time.perf_counter()
    for count, trial in enumerate(trials):
        key = f"{suite}/{bench.event}/{trial.isoformat()}"
        if key in rows.done:
            continue
        outcome, _ = bench.run(bench.prepare(stream, inventory, trial), trial)
        rows.add(key, outcome.as_dict())
        if count % 20 == 0:
            print(
                f"  {suite} {count}/{len(trials)} {time.perf_counter() - started:.0f} s", flush=True
            )


def run_week(bench: Bench, part: tuple[int, int], work: Path) -> None:
    folder = bench.repo / NULLS / "week" / bench.event
    stream = bench.stream(sorted(folder.glob("*.mseed")))
    trials = acc.week_origins(bench.target.origin_utc)[part[0] :: part[1]]
    rows = Rows(work / f"week.{bench.event}.{part[0]}of{part[1]}.jsonl")
    _windows(
        bench, "week", stream, bench.inventory(f"data/fixtures/lfh/{bench.event}"), trials, rows
    )


def run_pre(bench: Bench, part: tuple[int, int], work: Path) -> None:
    stream = bench.stream([bench.repo / NULLS / "pre" / bench.event / "a.mseed"])
    trials = acc.pre_origins(bench.target.origin_utc)[part[0] :: part[1]]
    rows = Rows(work / f"pre.{bench.event}.{part[0]}of{part[1]}.jsonl")
    inventory = bench.inventory(f"data/fixtures/lfh/multiband/{bench.event}")
    _windows(bench, "pre", stream, inventory, trials, rows)


def run_quakes(bench: Bench, part: tuple[int, int], work: Path) -> None:
    listing = json.loads((bench.repo / WINDOWS).read_text(encoding="utf-8"))["sets"][bench.event]
    inventory = bench.inventory(listing["stations_from"])
    rows = Rows(work / f"quakes.{bench.event}.{part[0]}of{part[1]}.jsonl")
    chosen = [w for w in listing["windows"] if w["usable"]][part[0] :: part[1]]
    for window in chosen:
        key = f"quakes/{bench.event}/{window['kind']}/{window['comcat_id']}"
        if key in rows.done:
            continue
        stream = bench.stream([bench.repo / NULLS / "quakes" / bench.event / window["file"]])
        trial = datetime.fromisoformat(window["trial_origin_utc"].replace("Z", "+00:00"))
        outcome, _ = bench.run(bench.prepare(stream, inventory, trial), trial)
        extra = {"magnitude": window["magnitude"], "distance_deg": window["distance_deg"]}
        rows.add(key, outcome.as_dict() | extra)
    print(f"quakes {bench.event} part {part[0]}: {len(chosen)} windows", flush=True)


def _truth_kernels(
    bench: Bench, channels: list[StationChannel], model: EarthModel
) -> dict[str, np.ndarray]:
    """Unfiltered responses at the catalogue position, in the Earth model of the truth."""
    out = {}
    for channel in channels:
        distance, azimuth = geocentric_distance_azimuth(
            bench.target.source_latitude,
            bench.target.source_longitude,
            channel.latitude,
            channel.longitude,
        )
        greens = bench.library.get(_truth_request(bench, distance, model), bench.ledger)
        out[channel.key] = _channel_kernel(as_arrays(greens), channel, azimuth)
    return out


def _truth_request(bench: Bench, distance_deg: float, model: EarthModel) -> Any:
    return nearest_request(
        distance_deg,
        model=model,
        source_depth_m=1000.0,
        dt_s=bench.config.dt_s,
        duration_s=bench.config.greens_duration_s,
        step_deg=bench.config.greens_step_deg,
        min_deg=bench.config.stations.min_distance_deg,
        max_deg=bench.config.stations.max_distance_deg,
    )


def _truth_model(event: str) -> EarthModel:
    return EarthModel.ak135f_5s if event == "chamoli-2021" else EarthModel.prem_a_20s


def run_synthetic(bench: Bench, part: tuple[int, int], work: Path) -> None:
    """SYNTHETIC sources in recorded noise. PREM truth near field, ak135f truth at Chamoli."""
    far = bench.event == "chamoli-2021"
    forces = acc.P5_FAR_FORCES_N if far else acc.P5_NEAR_FORCES_N
    stream = bench.stream([bench.repo / NULLS / "pre" / bench.event / "a.mseed"])
    inventory = bench.inventory(f"data/fixtures/lfh/multiband/{bench.event}")
    rows = Rows(work / f"synthetic.{bench.event}.{part[0]}of{part[1]}.jsonl")
    model = _truth_model(bench.event)
    trials = acc.pre_origins(bench.target.origin_utc)[::SYNTHETIC_STEP]
    for trial in trials[part[0] :: part[1]]:
        names = {f: f"synthetic/{bench.event}/{f:.0e}/{trial.isoformat()}" for f in forces}
        if all(name in rows.done for name in names.values()):
            continue
        noise = bench.prepare(stream, inventory, trial)
        kernels = _truth_kernels(bench, noise, model)
        for peak, name in names.items():
            force = acc.synthetic_force(peak, bench.config)
            channels = [acc.add_synthetic(c, kernels[c.key], force, bench.config) for c in noise]
            outcome, result = bench.run(channels, trial)
            row = outcome.as_dict() | {"provenance": "synthetic", "true_peak_n": peak}
            row["truth_model"] = model.value
            recovered = acc.recovered_peak(result)
            if recovered is not None:
                row["peak_over_truth"] = round(recovered / peak, 4)
            rows.add(name, row)
    print(f"synthetic {bench.event} part {part[0]} done", flush=True)


def fetch_greens(repo: Path) -> None:
    """Fetch every Green's function the runs above can ask for and do not have. Network."""
    needed: dict[str, Any] = {}
    for event in MULTIBAND:
        bench = Bench(repo, event)
        fixtures = [f"data/fixtures/lfh/multiband/{event}"]
        fixtures += [f"data/fixtures/lfh/{event}"] if event in LH_ONLY else []
        places = {
            (float(s.latitude), float(s.longitude))
            for fixture in fixtures
            for network in bench.inventory(fixture)
            for s in network
        }
        nodes = build_grid(
            bench.target.source_latitude, bench.target.source_longitude, bench.config
        )
        depths = {*bench.config.grid.depths_m, *bench.config.bootstrap.depths_m}
        for latitude, longitude in places:
            for node in nodes:
                distance, _ = geocentric_distance_azimuth(
                    node.latitude, node.longitude, latitude, longitude
                )
                for depth in depths:
                    request = bench.cache.request_for(distance, depth)
                    needed[request.cache_key()] = request
            distance, _ = geocentric_distance_azimuth(
                bench.target.source_latitude, bench.target.source_longitude, latitude, longitude
            )
            truth = _truth_request(bench, distance, _truth_model(event))
            needed[truth.cache_key()] = truth
    client = httpx.Client(
        follow_redirects=True, timeout=180.0, headers={"User-Agent": "generic-syngine-client/1.0"}
    )
    library = SyngineGreensLibrary(repo / GREENS, repo_root=repo, client=client)
    missing = [r for r in needed.values() if not library.cache_path(r).exists()]
    print(f"{len(needed)} needed, {len(missing)} to fetch", flush=True)
    ledger = JsonlManifestLedger(repo / "data" / "manifest.jsonl")
    for request in missing:
        library.get(request, ledger)
    client.close()


def _event_run(repo: Path, station_set: str, event: str) -> dict[str, Any] | None:
    path = repo / REPORTS / station_set / f"{event}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def _median(run: dict[str, Any] | None, field: str) -> float | None:
    if run is None or run["force_history"]["status"] != "computed":
        return None
    return float(run["force_history"][field]["p50"])


def score(repo: Path, work: Path) -> None:
    config = config_for_version(CANDIDATE_CONFIG_VERSION)

    def rows(suite: str, event: str) -> list[dict[str, Any]]:
        return read_rows(list(work.glob(f"{suite}.{event}.*.jsonl")))

    week = {e: rows("week", e) for e in LH_ONLY}
    pre = {e: rows("pre", e) for e in MULTIBAND}
    quakes = {e: rows("quakes", e) for e in QUAKES}
    synthetic = {e: rows("synthetic", e) for e in MULTIBAND}
    runs = {(s, e): _event_run(repo, s, e) for s in ("multiband", "lh") for e in LH_ONLY}
    chamoli = _event_run(repo, "multiband", "chamoli-2021")

    near = {
        (e, f): [
            r["peak_over_truth"]
            for r in synthetic[e]
            if r["true_peak_n"] == f and "peak_over_truth" in r
        ]
        for e in LH_ONLY
        for f in acc.P5_NEAR_FORCES_N
    }
    far = synthetic["chamoli-2021"]
    taan = runs["multiband", "taan-fiord-2015"]
    bearing = taan["screening"]["runout_bearing_deg"] if taan else None
    azimuth = _median(taan, "force_azimuth_deg")
    peaks = {key: _median(run, "peak_force_n") for key, run in runs.items()}

    def ratio(event: str) -> float | None:
        lh, multiband = peaks["lh", event], peaks["multiband", event]
        return lh / multiband if lh and multiband else None

    everything = [r for e in LH_ONLY for r in week[e]]
    rules = [
        acc.rule_p1(everything, pre),
        acc.rule_p2(
            quakes[QUAKES[0]],
            quakes[QUAKES[1]],
            chamoli is not None and chamoli["force_history"]["status"] == "failed",
        ),
        acc.rule_p3(
            {
                e: (run["force_history"]["status"] if run else "not run")
                for (s, e), run in runs.items()
                if s == "multiband"
            }
        ),
        acc.rule_p4(
            _median(taan, "peak_force_n"),
            bearing["p50"] if bearing else None,
        ),
        acc.rule_p5(near, [r["peak_over_truth"] for r in far if r["computed"]], len(far)),
        acc.rule_p6({e: ratio(e) for e in LH_ONLY}),
    ]
    payload = {
        "pre_registration": "reports/m2/PREREGISTRATION_v03.md",
        "config_version": config.config_version,
        "config_hash": config.config_hash(),
        "git_sha": git_sha(repo),
        "scored_at_utc": datetime.now(tz=UTC).isoformat(),
        "accepted_for_sealing": all(rule.holds for rule in rules),
        "rules": [rule.as_dict() for rule in rules],
        "reported_only": {
            "taan_bearing_by_the_definition_of_validate_lfh_deg": (
                None if azimuth is None else round((azimuth + 180.0) % 360.0, 1)
            ),
            "why": (
                "validate-lfh compares the force azimuth turned by 180 degrees with the "
                "published bearing. ADR-0021 reading 10, fixed before the run, uses the net "
                "displacement instead, and rule P4 is scored on that."
            ),
        },
        "counts": {
            "week_all": acc.tally(everything),
            **{f"week/{e}": acc.tally(r) for e, r in week.items()},
            **{f"pre/{e}": acc.tally(r) for e, r in pre.items()},
            **{f"quakes/{e}": acc.tally(r) for e, r in quakes.items()},
        },
        "synthetic": {
            f"{e} {f:.0e} N": _synthetic_summary([r for r in synthetic[e] if r["true_peak_n"] == f])
            for e in MULTIBAND
            for f in (acc.P5_FAR_FORCES_N if e == "chamoli-2021" else acc.P5_NEAR_FORCES_N)
        },
        "notes": [
            "Neighbouring windows share most of their noise history, so the binomial bounds are "
            "narrower than the evidence supports.",
            "R2-R5 are counted over windows that reached an inversion; R1 over usable windows.",
            "Synthetic rows are modelled forces added to recorded noise.",
            "Langtang 2026 and Blatten 2025 were scored under 0.2.1 and are not blind. Neither "
            "was read or inverted here.",
        ],
    }
    out = repo / REPORTS
    out.mkdir(parents=True, exist_ok=True)
    (out / "acceptance_pre_seal.json").write_text(
        json.dumps(payload, indent=2) + "\n", encoding="utf-8"
    )
    lines = [
        json.dumps(row, separators=(",", ":"))
        for group in (week, pre, quakes, synthetic)
        for rows_ in group.values()
        for row in rows_
    ]
    (out / "null_windows.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
    for rule in rules:
        print("HOLDS " if rule.holds else "BROKEN", rule.name, "|", rule.detail)


def _synthetic_summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    inverted = [r["peak_over_truth"] for r in rows if "peak_over_truth" in r]
    computed = [r["peak_over_truth"] for r in rows if r["computed"]]

    def spread(values: list[float]) -> list[float] | None:
        return [min(values), float(np.median(values)), max(values)] if values else None

    return {
        "realisations": len(rows),
        "inverted": len(inverted),
        "computed": len(computed),
        "peak_over_truth_min_median_max_inverted": spread(inverted),
        "peak_over_truth_min_median_max_computed": spread(computed),
    }


SUITES = {"week": run_week, "pre": run_pre, "quakes": run_quakes, "synthetic": run_synthetic}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("suite", choices=[*SUITES, "greens", "score"])
    parser.add_argument("event", nargs="?")
    parser.add_argument("--part", default="0/1", help="i/n: every n-th window from the i-th")
    parser.add_argument("--repo", type=Path, default=Path("."))
    parser.add_argument("--work", type=Path, default=Path("data/interim/lfh_acceptance"))
    args = parser.parse_args()
    repo = args.repo.resolve()
    if args.suite == "score":
        score(repo, args.work)
    elif args.suite == "greens":
        fetch_greens(repo)
    else:
        index, count = (int(x) for x in args.part.split("/"))
        SUITES[args.suite](Bench(repo, args.event), (index, count), args.work)


if __name__ == "__main__":
    main()
