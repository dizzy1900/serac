"""The account-ready fetch of `scripts/bed_evidence_earthdata.py`, offline.

Every answer of a service here is made up (`tests/fixtures/synthetic/bed_evidence/answers.json`,
`provenance: synthetic`), and so are the elevation raster and the token. Nothing was measured, and
the command has never run against the live services with a token.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import httpx
import numpy as np
import pytest
import rasterio
from rasterio.transform import from_origin

TOKEN = "made-up-token-0123456789abcdef"
SIGNATURE = "X-Amz-Signature=made-up-signature"
ELSEWHERE = "signed.example.invalid"


@pytest.fixture(scope="module")
def tool(repo_root: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "bed_evidence_earthdata", repo_root / "scripts" / "bed_evidence_earthdata.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def answers(repo_root: Path) -> dict[str, Any]:
    path = repo_root / "tests/fixtures/synthetic/bed_evidence/answers.json"
    found: dict[str, Any] = json.loads(path.read_text())
    assert found["provenance"] == "synthetic"
    return found


@pytest.fixture
def repo(tmp_path: Path, repo_root: Path) -> Path:
    """A scratch repository that has the committed river line and an empty ledger."""
    (tmp_path / "data" / "aoi").mkdir(parents=True)
    (tmp_path / "data" / "aoi" / "lhende-khola-trishuli").symlink_to(
        repo_root / "data" / "aoi" / "lhende-khola-trishuli"
    )
    return tmp_path


class Services:
    """Stands in for NASA's catalogue, for Harmony and for the store a signed link points to."""

    def __init__(self, answers: dict[str, Any], *, body: bytes = b"x" * 1000) -> None:
        self.answers = answers
        self.body = body
        self.seen: list[httpx.Request] = []
        self.to_login = False
        self.results: dict[str, list[str]] = dict(answers["harmony_results"])
        self.polls = 0

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.seen.append(request)
        host, path, query = request.url.host, request.url.path, str(request.url.query, "ascii")
        if host == "cmr.earthdata.nasa.gov":
            for name, entries in self.answers["cmr"].items():
                concept = {"MOS": "C3249536691", "_AT": "C3249536271", "_CT": "C3249546468"}.get(
                    name[-3:], "none"
                )
                if f"short_name={name}" in query or concept in query:
                    return httpx.Response(200, json={"feed": {"entry": entries}})
            return httpx.Response(200, json={"feed": {"entry": []}})
        if host == "harmony.earthdata.nasa.gov" and request.method == "POST":
            if self.to_login:
                return httpx.Response(
                    302, headers={"Location": "https://urs.earthdata.nasa.gov/oauth/authorize?x=1"}
                )
            year = request.content.decode("latin-1").split('time("')[1][:4]
            return httpx.Response(
                303, headers={"Location": f"https://harmony.earthdata.nasa.gov/jobs/job-{year}"}
            )
        if host == "harmony.earthdata.nasa.gov" and path.startswith("/jobs/"):
            self.polls += 1
            year = path[-4:]
            if self.polls % 2:
                return httpx.Response(
                    200,
                    json={"jobID": f"00000000-aaaa-4bbb-8ccc-00000000{year}", "status": "running"},
                )
            links = [
                {"rel": "data", "href": f"https://harmony.earthdata.nasa.gov/service-results/{n}"}
                for n in self.results.get(year, [])
            ]
            return httpx.Response(
                200,
                json={
                    "jobID": f"00000000-aaaa-4bbb-8ccc-00000000{year}",
                    "status": "successful",
                    "links": links,
                },
            )
        if host == "harmony.earthdata.nasa.gov" and path.startswith("/service-results/"):
            return httpx.Response(
                307, headers={"Location": f"https://{ELSEWHERE}{path}?{SIGNATURE}"}
            )
        if host == ELSEWHERE:
            return httpx.Response(200, content=self.body)
        return httpx.Response(404)

    def hosts(self) -> set[str]:
        return {r.url.host for r in self.seen}


def go(
    tool: ModuleType, repo: Path, services: Services, *argv: str, **extra: Any
) -> tuple[int, str]:
    said: list[str] = []
    run = tool.Run(
        repo=repo,
        say=said.append,
        transport=httpx.MockTransport(services),
        sleep=lambda _: None,
        free_bytes=lambda _: 50_000_000_000,
        **extra,
    )
    code = tool.main(["--repo", str(repo), *argv], run)
    return code, "\n".join(said)


def written(repo: Path) -> str:
    """Everything the run left in the scratch repository, as text."""
    parts = []
    for path in sorted(repo.rglob("*")):
        if path.is_file() and "aoi" not in path.parts:
            parts.append(path.name + "\n" + path.read_bytes().decode("latin-1"))
    return "\n".join(parts)


def test_refuses_without_a_token_and_asks_nothing(
    tool: ModuleType, repo: Path, answers: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv(tool.ENV_TOKEN, raising=False)
    services = Services(answers)
    code, said = go(tool, repo, services)
    assert code == 2
    assert "REFUSED" in said and tool.ENV_TOKEN in said
    assert services.seen == []
    assert written(repo) == ""


def test_an_empty_token_is_no_token(
    tool: ModuleType, repo: Path, answers: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(tool.ENV_TOKEN, "   ")
    services = Services(answers)
    code, _ = go(tool, repo, services)
    assert code == 2 and services.seen == []


def test_dry_run_says_sizes_and_reads_no_token(
    tool: ModuleType, repo: Path, answers: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(tool.ENV_TOKEN, TOKEN)
    services = Services(answers)
    code, said = go(tool, repo, services, "--dry-run")
    assert code == 0
    assert services.hosts() == {"cmr.earthdata.nasa.gov"}
    assert all("authorization" not in r.headers for r in services.seen)
    assert "atl03: 2 requests" in said and "gedi: 1 requests" in said and "hma8m:" in said
    assert "MB" in said and "nothing was written" in said
    assert TOKEN not in said
    assert written(repo) == ""


def test_the_token_goes_only_to_nasa_and_is_never_written_or_said(
    tool: ModuleType, repo: Path, answers: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(tool.ENV_TOKEN, TOKEN)
    services = Services(answers)
    code, said = go(tool, repo, services, "--what", "atl03,gedi")
    assert code == 0, said
    for request in services.seen:
        has = request.headers.get("authorization")
        if request.url.host in tool.TOKEN_HOSTS:
            assert has == f"Bearer {TOKEN}"
        else:
            assert has is None, request.url.host
    assert ELSEWHERE in services.hosts()
    files = sorted(p.name for p in (repo / tool.RAW).rglob("*.h5"))
    assert len(files) == 3
    everything = said + written(repo)
    assert TOKEN not in everything
    assert SIGNATURE not in everything
    rows = [json.loads(x) for x in (repo / "data/manifest.jsonl").read_text().splitlines()]
    assert len(rows) == 3 and all(r["status"] == "fetched" and r["sha256"] for r in rows)
    assert all(r["path"].startswith(tool.RAW) and r["size_bytes"] == 1000 for r in rows)


def test_the_size_limit_drops_the_file_that_would_cross_it(
    tool: ModuleType, repo: Path, answers: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(tool.ENV_TOKEN, TOKEN)
    services = Services(answers, body=b"x" * 700_000)
    code, said = go(tool, repo, services, "--what", "atl03", "--limit-mb", "1")
    assert code == 0
    assert "stopped at its share of the size limit" in said
    files = list((repo / tool.RAW).rglob("*.h5"))
    assert len(files) == 1
    assert sum(p.stat().st_size for p in files) <= 1_000_000


def test_a_redirect_to_the_login_page_stops_the_run(
    tool: ModuleType, repo: Path, answers: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(tool.ENV_TOKEN, TOKEN)
    services = Services(answers)
    services.to_login = True
    code, said = go(tool, repo, services, "--what", "atl03")
    assert code == 2
    assert "login page" in said
    assert tool.LOGIN_HOST not in services.hosts()
    assert not list((repo / tool.RAW).rglob("*.h5"))


def test_a_result_dated_after_the_event_is_refused(
    tool: ModuleType, repo: Path, answers: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(tool.ENV_TOKEN, TOKEN)
    services = Services(answers)
    services.results["2025"] = ["ATL03_20260826000000_04560101_007_01_subsetted.h5", "odd.h5"]
    code, said = go(tool, repo, services, "--what", "atl03")
    assert code == 0
    assert said.count("refused") == 2
    assert [p.name for p in (repo / tool.RAW).rglob("*.h5")] == [
        "ATL03_20240102030405_01230101_007_01_subsetted.h5"
    ]


def test_no_request_asks_for_a_day_after_the_event(
    tool: ModuleType, repo: Path, answers: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(tool.ENV_TOKEN, TOKEN)
    services = Services(answers)
    go(tool, repo, services, "--what", "atl03,gedi")
    for request in services.seen:
        body = request.content.decode("latin-1")
        asked = str(request.url) + (body.split("time(")[1][:60] if "time(" in body else "")
        for day in ("2026-08-26", "2026-09", "2026-10", "2026-11", "2026-12", "2027-"):
            assert day not in asked


def test_elevation_windows_are_cut_and_empty_ones_skipped(
    tool: ModuleType, repo: Path, answers: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(tool.ENV_TOKEN, TOKEN)
    points, _ = tool.river(repo)
    west, north = float(points[0, 0]) - 10_000.0, float(points[0, 1]) + 10_000.0
    raster = repo / "made_up.tif"
    data = np.full((2500, 2500), -9999.0, dtype=np.float32)
    data[:1200] = np.linspace(4000.0, 3000.0, 1200, dtype=np.float32)[:, None]
    with rasterio.open(
        raster, "w", driver="GTiff", height=2500, width=2500, count=1, dtype="float32",
        crs="EPSG:32645", transform=from_origin(west, north, 8.0, 8.0), nodata=-9999.0,
    ) as out:  # fmt: skip
        out.write(data, 1)
    services = Services(answers)
    code, said = go(
        tool, repo, services, "--what", "hma8m", open_raster=lambda _url: rasterio.open(raster)
    )
    assert code == 0, said
    cut = sorted((repo / tool.RAW / "hma8m").glob("*.tif"))
    assert cut, said
    rows = [json.loads(x) for x in (repo / "data/manifest.jsonl").read_text().splitlines()]
    assert len(rows) == len(cut) < 21
    for path in cut:
        with rasterio.open(path) as src:
            band = src.read(1)
            assert (band != -9999.0).any()
            assert src.tags()["source_granule"].startswith("HMA_DEM8m_MOS")
    assert TOKEN not in said + json.dumps(rows)


def test_days_in_file_names(tool: ModuleType) -> None:
    assert tool.day_of("ATL03_20181030101112_04850107_007_01.h5") == "2018-10-30"
    assert tool.day_of("GEDI02_A_2019112000651_O02021_02_T01630_02_003_01_V002") == "2019-04-22"
    assert tool.day_of("HMA_DEM8m_AT_20161106_0456_1030010060138100_103001005E57BA00.tif") == (
        "2016-11-06"
    )
    assert tool.day_of("something_else.h5") is None
    assert tool.before_the_event("2026-08-25") and not tool.before_the_event("2026-08-26")
    assert not tool.before_the_event(None)


def test_redaction_removes_token_and_signed_queries(tool: ModuleType) -> None:
    text = f"GET https://{ELSEWHERE}/a/b.h5?{SIGNATURE}&t={TOKEN} failed for {TOKEN}"
    out = tool.redact(text, TOKEN)
    assert TOKEN not in out and SIGNATURE not in out
    assert f"https://{ELSEWHERE}/a/b.h5?[query removed]" in out


class Echoing(Services):
    """A service that refuses and repeats the Authorization header in its answer."""

    def __call__(self, request: httpx.Request) -> httpx.Response:
        if request.url.host == "harmony.earthdata.nasa.gov" and request.method == "POST":
            self.seen.append(request)
            return httpx.Response(401, text=f"bad header {request.headers.get('authorization')}")
        return super().__call__(request)


def test_a_service_that_repeats_the_token_does_not_get_it_into_the_ledger(
    tool: ModuleType, repo: Path, answers: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Found by the refuting agent: the note of a failed row was written without redaction."""
    monkeypatch.setenv(tool.ENV_TOKEN, TOKEN)
    code, said = go(tool, repo, Echoing(answers), "--what", "atl03")
    assert code == 1  # nothing came, and the command says so
    rows = (repo / "data/manifest.jsonl").read_text()
    assert '"status":"failed"' in rows.replace(" ", "")
    assert TOKEN not in said + written(repo)


@pytest.mark.parametrize("bad", ["abc\ndef", "abc def", 'abc"def', "Bearer\tabc"])
def test_a_token_with_a_break_or_a_space_is_refused_and_not_repeated(
    tool: ModuleType, repo: Path, answers: dict[str, Any], monkeypatch: pytest.MonkeyPatch, bad: str
) -> None:
    monkeypatch.setenv(tool.ENV_TOKEN, bad)
    services = Services(answers)
    code, said = go(tool, repo, services, "--what", "atl03")
    assert code == 2 and "REFUSED" in said
    assert not services.seen
    assert bad not in said and "abc" not in said


def test_redaction_reaches_a_ledger_note(tool: ModuleType, repo: Path) -> None:
    said: list[str] = []
    run = tool.Run(repo=repo, say=said.append, transport=httpx.MockTransport(lambda r: None))
    load = tool.Loader(run, TOKEN, 1_000_000)
    item = tool.Item(
        kind="atl03", name="x", day="2020-01-01", url="https://e.test/a", bytes_guess=1, exact=False
    )
    from serac.domain.manifest import ManifestStatus

    load.row(item, status=ManifestStatus.failed, notes=f"header Bearer {TOKEN} was refused")
    load.client.close()
    assert TOKEN not in (repo / "data/manifest.jsonl").read_text()


def test_a_broken_download_leaves_no_file_behind(
    tool: ModuleType, repo: Path, answers: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Found by the refuting agent: a cut-off file was taken as complete by the next run."""

    class Breaks(httpx.SyncByteStream):
        def __iter__(self) -> Any:
            yield b"x" * 500
            raise httpx.ReadError("the line dropped")

    class Dropping(Services):
        def __call__(self, request: httpx.Request) -> httpx.Response:
            if request.url.host == ELSEWHERE:
                self.seen.append(request)
                return httpx.Response(200, stream=Breaks())
            return super().__call__(request)

    monkeypatch.setenv(tool.ENV_TOKEN, TOKEN)
    go(tool, repo, Dropping(answers), "--what", "atl03")
    raw = repo / tool.RAW
    assert not [p for p in raw.rglob("*") if p.is_file()]


def test_dropped_bytes_are_reported(
    tool: ModuleType, repo: Path, answers: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(tool.ENV_TOKEN, TOKEN)
    services = Services(answers, body=b"x" * 700_000)
    code, said = go(tool, repo, services, "--what", "atl03", "--limit-mb", "1")
    assert code == 0
    assert "Kept 0.7 MB of 1 MB allowed" in said
    assert "dropped because a file would have crossed its share: 0." in said
    assert "crossed its share: 0.0 MB" not in said


def disguises(token: str) -> dict[str, str]:
    import base64
    from urllib.parse import quote

    header = f"Bearer {token}"
    return {
        "as it is": token,
        "in an address": quote(token, safe=""),
        "base64": base64.b64encode(token.encode()).decode(),
        "header in base64": base64.b64encode(header.encode()).decode(),
        "upper case": token.upper(),
        "in two parts": f"{token[:12]} {token[12:]}",
    }


@pytest.mark.parametrize("form", sorted(disguises("x" * 20)))
@pytest.mark.parametrize("where", ["message", "job number", "link"])
def test_no_form_of_an_echoed_token_is_written_or_said(
    tool: ModuleType,
    repo: Path,
    answers: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
    form: str,
    where: str,
) -> None:
    """Found by the second refuting agent: the job's own words went into the ledger."""
    token = "fake+made/up==tok.en-0123456789"
    echo = disguises(token)[form]
    good = "00000000-aaaa-4bbb-8ccc-000000000001"

    def service(request: httpx.Request) -> httpx.Response:
        if request.url.host != "harmony.earthdata.nasa.gov":
            return plain(request)
        if request.url.path.startswith("/service-results/"):
            return httpx.Response(200, content=b"x" * 10)
        link = f"https://harmony.earthdata.nasa.gov/service-results/{echo}/ATL03_20200101_{echo}.h5"
        job: dict[str, Any] = {"jobID": good, "status": "failed", "message": f"no: {echo}"}
        if where == "job number":
            job["jobID"] = echo
        if where == "link":
            job |= {"status": "successful", "links": [{"rel": "data", "href": link}]}
        return httpx.Response(200, json=job)

    plain = Services(answers)
    monkeypatch.setenv(tool.ENV_TOKEN, token)
    _, said = go(tool, repo, service, "--what", "atl03")  # type: ignore[arg-type]
    left = (said + written(repo)).lower()
    for part in {echo, *echo.split(" ")}:
        assert part.lower() not in left


@pytest.mark.parametrize(
    "address",
    [
        "https://harmony.earthdata.nasa.gov:8443/x",
        "http://harmony.earthdata.nasa.gov/x",
        "https://harmony.earthdata.nasa.gov.example.invalid/x",
    ],
)
def test_the_token_stays_away_from_other_ports_and_hosts(tool: ModuleType, address: str) -> None:
    request = httpx.Request("GET", address)
    next(tool.BearerForNasaHosts(TOKEN).auth_flow(request))
    assert "authorization" not in request.headers
