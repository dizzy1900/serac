"""The two M5 sub-apps, exercised as `serac.cli` would mount them.

`serac.cli` is owned by the orchestrator, so these tests drive `cli_cascade.app` and
`cli_alerting.app` directly. If the mounting lines land as reported, `serac cascade …` and
`serac alerting …` behave exactly as asserted here.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
import requests
from click.testing import Result
from typer.testing import CliRunner

from serac.cli_alerting import app as alerting_app
from serac.cli_cascade import app as cascade_app

runner = CliRunner()


def test_keygen_writes_a_keypair_and_prints_no_private_material(tmp_path: Path) -> None:
    private = tmp_path / "cap.pem"
    result = runner.invoke(alerting_app, ["keygen", "--out", str(private)])
    assert result.exit_code == 0, result.output
    assert private.exists()
    assert (tmp_path / "cap.pub.pem").exists()
    assert "PRIVATE KEY" not in result.output
    assert private.read_text(encoding="utf-8") not in result.output
    assert "fingerprint : sha256:" in result.output
    assert "SERAC_CAP_SIGNING_KEY" in result.output


def test_keygen_refuses_to_clobber_an_existing_key(tmp_path: Path) -> None:
    private = tmp_path / "cap.pem"
    assert runner.invoke(alerting_app, ["keygen", "--out", str(private)]).exit_code == 0
    again = runner.invoke(alerting_app, ["keygen", "--out", str(private)])
    assert again.exit_code == 2
    assert "refusing to overwrite" in again.output


def test_cap_then_verify_round_trips(tmp_path: Path, repo_root: Path) -> None:
    private = tmp_path / "cap.pem"
    runner.invoke(alerting_app, ["keygen", "--out", str(private)])
    out_dir = tmp_path / "cap"
    built = runner.invoke(
        alerting_app,
        [
            "cap",
            "--repo",
            str(repo_root),
            "--out-dir",
            str(out_dir),
            "--sign",
            "--signing-key",
            str(private),
        ],
    )
    assert built.exit_code == 0, built.output
    assert "status     : Test" in built.output
    assert "signed     : True" in built.output
    assert "FICTIONAL check forecast" in built.output

    written = next(p for p in out_dir.iterdir() if p.suffix == ".xml")
    checked = runner.invoke(
        alerting_app,
        [
            "verify",
            str(written),
            "--repo",
            str(repo_root),
            "--public-key",
            str(tmp_path / "cap.pub.pem"),
        ],
    )
    assert checked.exit_code == 0, checked.output
    assert "signature  : VALID" in checked.output
    assert "xsd        : valid" in checked.output


def test_verify_exits_nonzero_on_an_unsigned_message(tmp_path: Path, repo_root: Path) -> None:
    out_dir = tmp_path / "cap"
    runner.invoke(
        alerting_app, ["cap", "--repo", str(repo_root), "--out-dir", str(out_dir), "--no-sign"]
    )
    written = next(p for p in out_dir.iterdir() if p.suffix == ".xml")
    result = runner.invoke(alerting_app, ["verify", str(written), "--repo", str(repo_root)])
    assert result.exit_code == 1
    assert "ABSENT" in result.output


def test_the_http_sink_needs_an_endpoint(tmp_path: Path, repo_root: Path) -> None:
    result = runner.invoke(
        alerting_app,
        ["cap", "--repo", str(repo_root), "--sink", "http", "--out-dir", str(tmp_path)],
    )
    assert result.exit_code == 2
    assert "no default" in result.output


def _write_forecast(path: Path, origin: datetime) -> Path:
    """A low-tier (Exercise) copy of the fictional check forecast with a chosen origin."""
    from serac.alerting.example import check_forecast
    from serac.domain.forecast import ConfidenceTier, ModelProvenance

    forecast = check_forecast(
        provenance=ModelProvenance.surrogate, confidence_tier=ConfidenceTier.low
    ).model_copy(update={"origin_time_utc": origin, "issued_utc": origin, "damming": None})
    path.write_text(forecast.model_dump_json(), encoding="utf-8")
    return path


def _recording_post(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    posted: list[str] = []

    class Response:
        status_code = 202

    def post(url: str, **kwargs: Any) -> Response:
        posted.append(kwargs["data"].decode("utf-8"))
        return Response()

    monkeypatch.setattr(requests, "post", post)
    return posted


def _send(repo_root: Path, forecast: Path) -> list[str]:
    return [
        "cap",
        "--repo",
        str(repo_root),
        "--forecast",
        str(forecast),
        "--sink",
        "http",
        "--endpoint",
        "https://example.invalid/cap",
        "--send",
        "--out-dir",
        str(forecast.parent / "copies"),
    ]


def test_cap_never_back_dates_or_transmits_an_old_forecast(
    tmp_path: Path, repo_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`sent` was the forecast's own issue time, so a forecast from 2000 went out as current."""
    posted = _recording_post(monkeypatch)
    old = _write_forecast(tmp_path / "old.json", datetime(2000, 1, 1, tzinfo=UTC))
    result = runner.invoke(alerting_app, _send(repo_root, old))
    assert posted == [], "a forecast whose arrivals passed years ago was transmitted"
    assert result.exit_code != 0
    assert "urgency    : Unknown" in result.output
    assert "out-of-date" in result.output


def test_cap_transmits_a_current_forecast_stamped_with_the_real_send_time(
    tmp_path: Path, repo_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    posted = _recording_post(monkeypatch)
    before = datetime.now(tz=UTC)
    origin = before - timedelta(minutes=5)
    fresh = _write_forecast(tmp_path / "fresh.json", origin)
    result = runner.invoke(alerting_app, _send(repo_root, fresh))
    assert result.exit_code == 0, result.output
    assert len(posted) == 1
    sent = datetime.fromisoformat(posted[0].split("<sent>")[1].split("</sent>")[0])
    assert sent >= before.replace(microsecond=0), "sent is the forecast's issue time, not now"


def test_cap_refuses_a_forecast_from_the_future_without_a_traceback(
    tmp_path: Path, repo_root: Path
) -> None:
    ahead = _write_forecast(tmp_path / "ahead.json", datetime.now(tz=UTC) + timedelta(days=1))
    result = runner.invoke(
        alerting_app,
        ["cap", "--repo", str(repo_root), "--forecast", str(ahead), "--out-dir", str(tmp_path)],
    )
    assert result.exit_code == 2
    assert "precedes origin_time_utc" in result.output


def test_cascade_e2e_prints_where_the_chain_stops(tmp_path: Path, repo_root: Path) -> None:
    result = runner.invoke(
        cascade_app,
        [
            "e2e",
            "--repo",
            str(repo_root),
            "--event",
            "langtang-lhende-2026",
            "--reports-dir",
            str(tmp_path),
            "--no-execute-lfh",
        ],
    )
    assert result.exit_code == 0, result.output
    assert "The chain stops at 'detection'" in result.output
    assert "No cascade forecast and no CAP alert exist" in result.output
    assert (tmp_path / "langtang-lhende-2026.md").exists()


def test_cascade_e2e_refuses_an_unknown_event(repo_root: Path) -> None:
    result = runner.invoke(cascade_app, ["e2e", "--repo", str(repo_root), "--event", "nope"])
    assert result.exit_code == 2
    assert "unknown e2e event" in result.output


def test_cascade_underwriting_table_prints_the_header(repo_root: Path, tmp_path: Path) -> None:
    out = tmp_path / "response.json"
    result = runner.invoke(
        cascade_app, ["underwriting-table", "--repo", str(repo_root), "--out", str(out)]
    )
    assert result.exit_code == 0, result.output
    assert "INPUT PROVENANCE" in result.output
    payload = json.loads(out.read_text(encoding="utf-8"))
    # The Lhende run costs nothing: the computation ran and its inputs did not arrive.
    assert payload["status"] == "insufficient_input"
    assert payload["by_asset"], "the sidecar per-asset table must be written"


def test_cascade_avoided_loss_evaluates_a_supplied_request(repo_root: Path, tmp_path: Path) -> None:
    from serac.alerting.example import check_request

    request_path = tmp_path / "request.json"
    request_path.write_text(check_request().model_dump_json(indent=2), encoding="utf-8")
    out = tmp_path / "response.json"
    result = runner.invoke(
        cascade_app,
        [
            "avoided-loss",
            "--repo",
            str(repo_root),
            "--request",
            str(request_path),
            "--out",
            str(out),
        ],
    )
    assert result.exit_code == 0, result.output
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload["status"] == "computed"
    assert payload["losses"]
    # The CLI says where each per-asset view lives. It claimed `by_asset` was outside the
    # contract until 2026-09-10, when the contract had declared it since 0.1.0.
    assert "part of contract 0.1.0" in result.output
    assert payload["by_asset"], "a computed response carries the rows behind its total"


def _signed_alert(tmp_path: Path, repo_root: Path, *, age: timedelta) -> tuple[Path, Path]:
    """A genuine signed Exercise alert sent `age` ago, and the public key to check it with."""
    from serac.alerting.example import check_forecast
    from serac.alerting.generator import build_alert
    from serac.alerting.keys import generate_keypair, write_public_key
    from serac.domain.forecast import ConfidenceTier, ModelProvenance

    sent = datetime.now(tz=UTC) - age
    key = generate_keypair()
    forecast = check_forecast(
        provenance=ModelProvenance.surrogate,
        confidence_tier=ConfidenceTier.low,
        origin_time_utc=sent,
    )
    xsd = repo_root / "contracts" / "vendor" / "cap" / "CAP-v1.2.xsd"
    message = build_alert(forecast, sent=sent, private_key=key, xsd_path=xsd).message
    path = tmp_path / "alert.cap.xml"
    path.write_text(message.xml or "", encoding="utf-8")
    return path, write_public_key(key.public_key(), tmp_path / "k.pub.pem")


def _verify(alert: Path, public: Path, repo_root: Path) -> Result:
    return runner.invoke(
        alerting_app, ["verify", str(alert), "--public-key", str(public), "--repo", str(repo_root)]
    )


def test_verify_does_not_pass_off_an_expired_alert_as_current(
    tmp_path: Path, repo_root: Path
) -> None:
    """An old alert sent again verifies exactly as well as a new one."""
    result = _verify(*_signed_alert(tmp_path, repo_root, age=timedelta(days=30)), repo_root)
    assert "signature  : VALID" in result.output
    assert "EXPIRED" in result.output and "NOT CURRENT" in result.output
    assert result.exit_code == 3

    fresh = _verify(*_signed_alert(tmp_path, repo_root, age=timedelta(0)), repo_root)
    assert fresh.exit_code == 0, fresh.output
    assert "Exercise Alert, sent" in fresh.output and "in force" in fresh.output


def _alert_and_key(tmp_path: Path, repo_root: Path, tier: str = "low") -> tuple[Path, Path]:
    """A signed alert written five minutes ago, and the private key it was signed with."""
    from serac.alerting.example import check_forecast
    from serac.alerting.generator import build_alert
    from serac.alerting.keys import generate_keypair, write_private_key
    from serac.domain.forecast import ConfidenceTier, ModelProvenance

    sent = datetime.now(tz=UTC) - timedelta(minutes=5)
    forecast = check_forecast(
        provenance=ModelProvenance.surrogate,
        confidence_tier=ConfidenceTier(tier),
        origin_time_utc=sent,
    )
    key = generate_keypair()
    xsd = repo_root / "contracts" / "vendor" / "cap" / "CAP-v1.2.xsd"
    message = build_alert(forecast, sent=sent, private_key=key, xsd_path=xsd).message
    alert = tmp_path / "alert.cap.xml"
    alert.write_text(message.xml or "", encoding="utf-8")
    return alert, write_private_key(key, tmp_path / "k.pem", allow_tracked=True)


def _withdraw(
    command: str, alert: Path, tmp_path: Path, repo_root: Path, *options: str
) -> tuple[Result, list[str]]:
    """Run `cancel` or `cap --supersedes` on one stored alert; return what it wrote."""
    out = tmp_path / f"out-{len(list(tmp_path.glob('out-*')))}"
    if command == "cancel":
        args = ["cancel", str(alert), "--reason", "The dam did not form."]
    else:
        origin = datetime.now(tz=UTC) - timedelta(minutes=1)
        forecast = _write_forecast(tmp_path / "f.json", origin)
        args = ["cap", "--forecast", str(forecast), "--supersedes", str(alert)]
    result = runner.invoke(
        alerting_app, [*args, "--repo", str(repo_root), "--out-dir", str(out), *options]
    )
    return result, [p.read_text(encoding="utf-8") for p in out.glob("*.cap.xml")]


@pytest.fixture(autouse=True)
def _no_configured_keys(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("SERAC_CAP_SIGNING_KEY", "SERAC_CAP_PUBLIC_KEY"):
        monkeypatch.delenv(name, raising=False)


def test_cancel_withdraws_a_stored_alert_and_is_not_an_all_clear(
    tmp_path: Path, repo_root: Path
) -> None:
    alert, key = _alert_and_key(tmp_path, repo_root)
    result, written = _withdraw("cancel", alert, tmp_path, repo_root, "--signing-key", str(key))
    assert result.exit_code == 0, result.output
    (xml,) = written
    assert "<msgType>Cancel</msgType>" in xml and "<status>Exercise</status>" in xml
    assert "The dam did not form." in xml and "not an all-clear" in xml
    assert "serac-cascade-fictional-check-forecast" in xml.split("<references>")[1]


def test_cap_can_replace_a_stored_alert(tmp_path: Path, repo_root: Path) -> None:
    alert, key = _alert_and_key(tmp_path, repo_root)
    result, _ = _withdraw("cap", alert, tmp_path, repo_root, "--signing-key", str(key))
    assert result.exit_code == 0, result.output
    assert "update     : of cap@serac.invalid,serac-cascade-" in result.output


@pytest.mark.parametrize("command", ["cancel", "cap"])
def test_a_message_that_could_not_be_written_is_not_a_success(
    command: str, tmp_path: Path, repo_root: Path
) -> None:
    """A script used to see exit 0 and believe the withdrawal was stored."""
    alert, key = _alert_and_key(tmp_path, repo_root)
    (tmp_path / "out-0").write_text("a file where the folder should be", encoding="utf-8")
    blocked = str(tmp_path / "out-0" / "cap")
    result, _ = _withdraw(
        command, alert, tmp_path, repo_root, "--signing-key", str(key), "--out-dir", blocked
    )
    assert "delivered=False" in result.output and "NOT DELIVERED" in result.output
    assert result.exit_code == 1


def test_an_http_sink_left_off_on_purpose_is_not_a_failure(
    tmp_path: Path, repo_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    posted = _recording_post(monkeypatch)
    fresh = _write_forecast(tmp_path / "fresh.json", datetime.now(tz=UTC) - timedelta(minutes=5))
    command = [option for option in _send(repo_root, fresh) if option != "--send"]
    result = runner.invoke(alerting_app, command)
    assert (result.exit_code, posted) == (0, [])
    assert "delivered=False" in result.output and "not enabled" in result.output


HTTP_SEND = ("--sink", "http", "--endpoint", "https://example.invalid/cap", "--send")


def test_an_alert_sent_over_http_can_be_withdrawn_from_what_is_left_on_disk(
    tmp_path: Path, repo_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Nothing was kept, and a withdrawal needs the exact signed document."""
    posted = _recording_post(monkeypatch)
    _, key = _alert_and_key(tmp_path, repo_root)
    forecast = _write_forecast(tmp_path / "f.json", datetime.now(tz=UTC) - timedelta(minutes=5))
    result = runner.invoke(
        alerting_app, [*_send(repo_root, forecast), "--sign", "--signing-key", str(key)]
    )
    assert result.exit_code == 0, result.output
    (copy,) = (tmp_path / "copies").glob("*.cap.xml")
    assert copy.read_text(encoding="utf-8") == posted[0]
    assert copy.name in result.output.replace("\n", "")

    result, (cancel_copy,) = _withdraw(
        "cancel", copy, tmp_path, repo_root, "--signing-key", str(key), *HTTP_SEND
    )
    assert result.exit_code == 0, result.output
    assert posted[1] == cancel_copy
    identifier = posted[0].split("<identifier>")[1].split("</identifier>")[0]
    assert "<msgType>Cancel</msgType>" in posted[1]
    assert identifier in posted[1].split("<references>")[1]


def test_without_a_stored_copy_an_alert_is_held_and_a_cancel_is_not(
    tmp_path: Path, repo_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    posted = _recording_post(monkeypatch)
    alert, key = _alert_and_key(tmp_path, repo_root)
    (tmp_path / "file").write_text("not a folder", encoding="utf-8")
    options = ("--signing-key", str(key), *HTTP_SEND, "--out-dir", str(tmp_path / "file" / "cap"))

    result, _ = _withdraw("cap", alert, tmp_path, repo_root, *options)
    assert (result.exit_code, posted) == (1, [])
    assert "NO COPY STORED" in result.output and "NOT SENT" in result.output

    result, _ = _withdraw("cancel", alert, tmp_path, repo_root, *options)
    assert result.exit_code == 0, result.output
    assert len(posted) == 1 and "<msgType>Cancel</msgType>" in posted[0]
    assert "NO COPY STORED" in result.output


@pytest.mark.parametrize("command", ["cancel", "cap"])
@pytest.mark.parametrize("sink", [(), ("--sink", "file")])
@pytest.mark.parametrize(
    "ignored",
    [("--send",), ("--endpoint", "https://example.invalid/cap"), ("--endpoint", ""), HTTP_SEND[2:]],
)
def test_asking_to_send_without_the_http_sink_is_refused(
    ignored: tuple[str, ...],
    sink: tuple[str, ...],
    command: str,
    tmp_path: Path,
    repo_root: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """It wrote a file, printed delivered=True and exited 0: the withdrawal had gone nowhere."""
    posted = _recording_post(monkeypatch)
    alert, key = _alert_and_key(tmp_path, repo_root)
    result, written = _withdraw(
        command, alert, tmp_path, repo_root, "--signing-key", str(key), *sink, *ignored
    )
    assert (result.exit_code, written, posted) == (2, [], []), result.output
    assert "--sink http" in result.output and ignored[0] in result.output
    assert "delivered=True" not in result.output


def test_an_alert_signed_before_a_key_change_can_still_be_withdrawn(
    tmp_path: Path, repo_root: Path
) -> None:
    """`keygen --force` destroyed the old public key, and the refusal did not say what was wrong."""
    from serac.alerting.keys import load_public_key, public_key_fingerprint

    alert, key = _alert_and_key(tmp_path, repo_root)
    public = tmp_path / "k.pub.pem"
    result = runner.invoke(alerting_app, ["keygen", "--out", str(key), "--force"])
    assert result.exit_code == 0, result.output
    (old,) = (p for p in tmp_path.glob("k.*.pub.pem") if p != public)
    assert old.name in result.output.replace("\n", "")
    old_name, new_name = (public_key_fingerprint(load_public_key(p)) for p in (old, public))
    assert old.name.split(".")[1] in old_name and old_name != new_name

    result, written = _withdraw("cancel", alert, tmp_path, repo_root, "--signing-key", str(key))
    assert (result.exit_code, written) == (2, [])
    said = result.output.replace("\n", "")
    assert old_name in said and new_name in said and "--public-key" in said

    result, written = _withdraw(
        "cancel", alert, tmp_path, repo_root, "--signing-key", str(key), "--public-key", str(old)
    )
    assert result.exit_code == 0, result.output
    assert new_name in written[0], "the Cancel is signed with the key now in use"


def test_keygen_keeps_every_old_public_key_and_replaces_a_damaged_pair(tmp_path: Path) -> None:
    out, public = tmp_path / "k.pem", tmp_path / "k.pub.pem"
    first = runner.invoke(alerting_app, ["keygen", "--out", str(out)])
    assert "old public" not in first.output
    genuine = public.read_bytes()
    out.write_text("damaged", encoding="utf-8")
    result = runner.invoke(alerting_app, ["keygen", "--out", str(out), "--force"])
    assert result.exit_code == 0, result.output
    assert [p.read_bytes() for p in tmp_path.glob("k.*.pub.pem") if p != public] == [genuine]

    out.write_text("damaged", encoding="utf-8")
    public.write_text("damaged", encoding="utf-8")
    result = runner.invoke(alerting_app, ["keygen", "--out", str(out), "--force"])
    assert result.exit_code == 0 and "NOT KEPT" in result.output


@pytest.mark.parametrize("command", ["cancel", "cap"])
def test_withdrawing_a_signed_alert_signs_unless_told_not_to(
    command: str, tmp_path: Path, repo_root: Path
) -> None:
    alert, key = _alert_and_key(tmp_path, repo_root)
    _, (signed,) = _withdraw(command, alert, tmp_path, repo_root, "--signing-key", str(key))
    assert "SignatureValue" in signed

    public = tmp_path / "k.pub.pem"
    from serac.alerting.keys import load_private_key, write_public_key

    write_public_key(load_private_key(key).public_key(), public)
    result, written = _withdraw(command, alert, tmp_path, repo_root, "--public-key", str(public))
    assert (result.exit_code, written) == (2, [])
    assert "--no-sign" in result.output

    result, (unsigned,) = _withdraw(
        command, alert, tmp_path, repo_root, "--public-key", str(public), "--no-sign"
    )
    assert result.exit_code == 0, result.output
    assert "SignatureValue" not in unsigned
    assert "UNSIGNED" in result.output


@pytest.mark.usefixtures("may_say_actual")
@pytest.mark.parametrize("command", ["cancel", "cap"])
def test_the_cli_refuses_to_withdraw_what_serac_did_not_write(
    command: str, tmp_path: Path, repo_root: Path
) -> None:
    """These used to exit 0 and write a signed Actual/Public Cancel in the other sender's name."""
    alert, key = _alert_and_key(tmp_path, repo_root, tier="high")
    genuine = alert.read_text(encoding="utf-8")
    foreign = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<alert xmlns="urn:oasis:names:tc:emergency:cap:1.2"><identifier>NOT-SERAC</identifier>'
        "<sender>warnings@authority.example</sender><sent>2026-12-24T10:00:00+05:45</sent>"
        "<status>Actual</status><msgType>Alert</msgType><scope>Public</scope></alert>\n"
    )
    for xml in (
        foreign,
        genuine.replace("cap@serac.invalid", "someone@else.invalid"),
        genuine.split("<ds:Signature")[0] + "</alert>",
        "",
    ):
        alert.write_text(xml, encoding="utf-8")
        result, written = _withdraw(command, alert, tmp_path, repo_root, "--signing-key", str(key))
        assert result.exit_code == 2, result.output
        assert written == []


@pytest.mark.parametrize(
    ("sent_ago", "origin_ago", "says"),
    [
        (timedelta(0), timedelta(hours=3), "OUT OF DATE"),
        (timedelta(days=-1), timedelta(days=-1), "NOT YET"),
    ],
)
def test_verify_and_the_http_sink_agree_that_a_message_is_not_current(
    sent_ago: timedelta, origin_ago: timedelta, says: str, tmp_path: Path, repo_root: Path
) -> None:
    from serac.adapters.alerting.http_sink import HttpAlertSink
    from serac.adapters.cap.cap12 import read_header
    from serac.alerting.example import check_forecast
    from serac.alerting.generator import build_alert
    from serac.alerting.keys import generate_keypair, write_public_key
    from serac.domain.forecast import ConfidenceTier, ModelProvenance

    now = datetime.now(tz=UTC)
    key = generate_keypair()
    forecast = check_forecast(
        provenance=ModelProvenance.surrogate,
        confidence_tier=ConfidenceTier.low,
        origin_time_utc=now - origin_ago,
    ).model_copy(update={"damming": None})
    xsd = repo_root / "contracts" / "vendor" / "cap" / "CAP-v1.2.xsd"
    message = build_alert(forecast, sent=now - sent_ago, private_key=key, xsd_path=xsd).message
    path = tmp_path / "alert.cap.xml"
    path.write_text(message.xml or "", encoding="utf-8")
    result = _verify(path, write_public_key(key.public_key(), tmp_path / "k.pub.pem"), repo_root)
    assert "signature  : VALID" in result.output
    assert says in result.output and "NOT CURRENT" in result.output
    assert result.exit_code == 3

    class NeverPosts:
        def post(self, *args: object, **kwargs: object) -> object:  # pragma: no cover
            raise AssertionError("a message that is not in force must not be posted")

    sink = HttpAlertSink("https://example.invalid/cap", enabled=True, session=NeverPosts())
    assert "refused to transmit" in sink.deliver(message).detail
    assert read_header((message.xml or "").encode()).identifier == message.identifier


@pytest.mark.parametrize(
    "bad", ["missing alert", "not XML", "bad public key", "missing public key", "wrong repo"]
)
def test_verify_exits_2_when_it_could_not_check(bad: str, tmp_path: Path, repo_root: Path) -> None:
    """A traceback exits 1, which means unsigned or invalid: a wrong path looked like a forgery."""
    alert, public = _signed_alert(tmp_path, repo_root, age=timedelta(0))
    if bad == "missing alert":
        alert = tmp_path / "nowhere.xml"
    elif bad == "not XML":
        alert.write_text("hello", encoding="utf-8")
    elif bad == "bad public key":
        public.write_text("hello", encoding="utf-8")
    elif bad == "missing public key":
        public = tmp_path / "nowhere.pem"
    result = _verify(alert, public, tmp_path if bad == "wrong repo" else repo_root)
    assert result.exit_code == 2, result.output
    named = {"missing alert": alert, "not XML": alert, "wrong repo": tmp_path}.get(bad, public)
    assert named.name in result.output, "the reason must name what could not be used"


@pytest.mark.parametrize("content", [None, "{not json", "[]", '{"forecast_id": "x"}'])
def test_cap_exits_2_on_a_forecast_it_cannot_read(
    content: str | None, tmp_path: Path, repo_root: Path
) -> None:
    path = tmp_path / "forecast.json"
    if content is not None:
        path.write_text(content, encoding="utf-8")
    out = tmp_path / "cap"
    result = runner.invoke(
        alerting_app,
        ["cap", "--repo", str(repo_root), "--forecast", str(path), "--out-dir", str(out)],
    )
    assert result.exit_code == 2, result.output
    assert "forecast.json" in result.output
    assert not out.exists()


def test_other_unusable_arguments_exit_2_with_a_reason(tmp_path: Path, repo_root: Path) -> None:
    key = tmp_path / "k.pub.pem"
    key.write_text("hello", encoding="utf-8")
    result = runner.invoke(alerting_app, ["fingerprint", "--public-key", str(key)])
    assert result.exit_code == 2 and "not a readable public key" in result.output
    http = ["cap", "--repo", str(repo_root), "--sink", "http", "--endpoint", "not-a-url"]
    result = runner.invoke(alerting_app, http)
    assert result.exit_code == 2 and "not an absolute http(s) URL" in result.output
