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


def test_cancel_withdraws_a_stored_alert_and_is_not_an_all_clear(
    tmp_path: Path, repo_root: Path
) -> None:
    alert, _ = _signed_alert(tmp_path, repo_root, age=timedelta(hours=1))
    out = tmp_path / "out"
    args = ["cancel", str(alert), "--repo", str(repo_root), "--out-dir", str(out)]
    result = runner.invoke(alerting_app, [*args, "--reason", "The dam did not form."])
    assert result.exit_code == 0, result.output
    (written,) = out.glob("*.cap.xml")
    xml = written.read_text(encoding="utf-8")
    assert "<msgType>Cancel</msgType>" in xml and "<status>Exercise</status>" in xml
    assert "The dam did not form." in xml and "not an all-clear" in xml
    assert "serac-cascade-fictional-check-forecast" in xml.split("<references>")[1]


def test_cap_can_replace_a_stored_alert(tmp_path: Path, repo_root: Path) -> None:
    alert, _ = _signed_alert(tmp_path, repo_root, age=timedelta(minutes=5))
    forecast = _write_forecast(tmp_path / "f.json", datetime.now(tz=UTC) - timedelta(minutes=1))
    args = ["cap", "--repo", str(repo_root), "--forecast", str(forecast)]
    result = runner.invoke(
        alerting_app, [*args, "--supersedes", str(alert), "--out-dir", str(tmp_path / "out")]
    )
    assert result.exit_code == 0, result.output
    assert "update     : of cap@serac.invalid,serac-cascade-" in result.output
