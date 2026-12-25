"""`serac alerting`: keys, CAP generation, signature verification and dispatch.

Nothing in this module transmits anything unless the operator passes both `--sink http` and
`--send`, with an explicit `--endpoint`. The default sink writes files.

Key handling, in one place so an operator can follow it:

    serac alerting keygen --out secrets/cap-signing.pem
    export SERAC_CAP_SIGNING_KEY=secrets/cap-signing.pem
    export SERAC_CAP_PUBLIC_KEY=secrets/cap-signing.pub.pem

`keygen` refuses to write a private key anywhere git would track it, writes it 0600, and
prints only the path and the public fingerprint -- never the key. `.gitignore` carries `*.pem`
and `secrets/`. Distribute the **public** PEM to anyone who must verify serac's messages;
`serac alerting verify` takes it with `--public-key`.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated

import typer
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)
from lxml import etree

from serac.adapters.alerting.file_sink import FileAlertSink
from serac.adapters.alerting.http_sink import HttpAlertSink
from serac.adapters.cap.cap12 import CAP_NS, read_header
from serac.alerting.currency import lapse_of
from serac.alerting.example import check_forecast
from serac.alerting.generator import (
    STALE_PARAMETER,
    CapGenerationError,
    build_alert,
    build_cancel,
    info_parameter,
)
from serac.alerting.keys import (
    PUBLIC_KEY_ENV,
    SIGNING_KEY_ENV,
    generate_keypair,
    load_private_key,
    load_public_key,
    public_key_fingerprint,
    resolve_key_location,
    write_private_key,
    write_public_key,
)
from serac.alerting.signing import is_signed, signature_key_name, verify_cap_signature
from serac.domain.cap import CAPMessage
from serac.domain.forecast import CascadeForecast
from serac.errors import SeracError
from serac.ports.alert_sink import AlertSink
from serac.validation.cap import CapValidator

app = typer.Typer(help="CAP 1.2 alerting: signing keys, message generation, sinks.")

REPO_OPTION = typer.Option(Path(), "--repo", help="Repository root.")
DEFAULT_KEY_PATH = Path("secrets") / "cap-signing.pem"
SignOption = Annotated[
    bool | None,
    typer.Option(
        "--sign/--no-sign",
        help="Sign with the CAP key. Default: only when withdrawing or replacing a signed alert.",
    ),
]
PublicKeyOption = Annotated[
    Path | None,
    typer.Option(
        "--public-key",
        help="PEM that an earlier alert must verify against; "
        f"defaults to ${PUBLIC_KEY_ENV}, then to the signing key's own public half.",
    ),
]
EXIT_NOT_CURRENT = 3
"""`verify`: the signature is genuine and nothing in the message is still in force."""


@app.command("keygen")
def keygen(
    out: Annotated[Path, typer.Option("--out", help="Private key PEM (gitignored).")] = (
        DEFAULT_KEY_PATH
    ),
    public_out: Annotated[
        Path | None, typer.Option("--public-out", help="Public key PEM; defaults beside --out.")
    ] = None,
    force: Annotated[bool, typer.Option("--force", help="Overwrite an existing key.")] = False,
) -> None:
    """Generate an Ed25519 CAP signing keypair. The private key is never printed."""
    if out.exists() and not force:
        typer.secho(
            f"{out} exists; refusing to overwrite a signing key without --force",
            fg=typer.colors.RED,
        )
        raise typer.Exit(2)
    public_path = public_out or out.with_suffix("").with_suffix(".pub.pem")
    key = generate_keypair()
    try:
        write_private_key(key, out)
    except SeracError as exc:
        typer.secho(str(exc), fg=typer.colors.RED)
        raise typer.Exit(2) from exc
    write_public_key(key.public_key(), public_path)
    typer.echo(f"private key : {out} (mode 0600, never printed, never committed)")
    typer.echo(f"public key  : {public_path} (safe to publish)")
    typer.echo(f"fingerprint : {public_key_fingerprint(key.public_key())}")
    typer.echo("")
    typer.echo(f"export {SIGNING_KEY_ENV}={out}")
    typer.echo(f"export {PUBLIC_KEY_ENV}={public_path}")


@app.command("fingerprint")
def fingerprint(
    public_key: Annotated[
        Path | None, typer.Option("--public-key", help=f"PEM; defaults to ${PUBLIC_KEY_ENV}.")
    ] = None,
) -> None:
    """Print the fingerprint of a public key."""
    location = resolve_key_location(public_path=public_key)
    if location.public_path is None:
        typer.secho(f"no public key: pass --public-key or set {PUBLIC_KEY_ENV}", fg="red")
        raise typer.Exit(2)
    typer.echo(public_key_fingerprint(load_public_key(location.public_path)))


@app.command("cap")
def cap(
    forecast_json: Annotated[
        Path | None,
        typer.Option("--forecast", help="A CascadeForecast JSON file; omit for the check fixture."),
    ] = None,
    repo: Path = REPO_OPTION,
    out_dir: Annotated[
        Path | None, typer.Option("--out-dir", help="Where the file sink writes.")
    ] = None,
    sign: SignOption = None,
    signing_key: Annotated[
        Path | None, typer.Option("--signing-key", help=f"PEM; defaults to ${SIGNING_KEY_ENV}.")
    ] = None,
    public_key: PublicKeyOption = None,
    sink: Annotated[str, typer.Option("--sink", help="file | http")] = "file",
    endpoint: Annotated[
        str | None, typer.Option("--endpoint", help="Required for --sink http.")
    ] = None,
    send: Annotated[
        bool, typer.Option("--send", help="Actually transmit on the HTTP sink. Off by default.")
    ] = False,
    supersedes: Annotated[
        list[Path] | None,
        typer.Option(
            "--supersedes", help="CAP XML of an earlier message this one replaces (repeatable)."
        ),
    ] = None,
) -> None:
    """Build a CAP 1.2 message from a forecast, validate it, and hand it to a sink."""
    sent = datetime.now(tz=UTC)
    forecast = _load_forecast(forecast_json, now=sent)
    earlier = [_read_file(path) for path in supersedes or []]
    keys = _keys(earlier, sign=sign, signing_key=signing_key, public_key=public_key)
    validator = CapValidator(repo / "contracts" / "vendor" / "cap" / "CAP-v1.2.xsd")
    # The real clock, never the forecast's own issue time: a forecast read back from a file may
    # be minutes or years old, and its urgency, expiry and lead time depend on how old.
    try:
        build = build_alert(
            forecast,
            sent=sent,
            validator=validator,
            private_key=keys.signing,
            public_key=keys.verifying,
            allow_unsigned=sign is False,
            supersedes=earlier,
        )
    except CapGenerationError as exc:
        typer.secho(str(exc), fg=typer.colors.RED)
        raise typer.Exit(2) from exc
    typer.echo(f"identifier : {build.message.identifier}")
    typer.echo(f"status     : {build.message.status}  ({build.status_rule})")
    if build.message.references:
        typer.echo(f"{build.message.msg_type.lower():<11}: of {build.message.references}")
    for info in build.message.info:
        typer.echo(f"-- {info.event}: {'/'.join(info.response_type)}")
        for name, value in (
            ("severity", info.severity),
            ("urgency", info.urgency),
            ("certainty", info.certainty),
            ("expiry", info.expires),
        ):
            rule = info_parameter(info, f"serac:{name}_rule")
            typer.echo(f"{name:<11}: {value}" + (f"  ({rule})" if rule else ""))
        typer.echo(f"area       : {info_parameter(info, 'serac:area_rule')}")
    typer.echo(f"signed     : {build.signed}")
    if build.stale_reason is not None:
        typer.secho(f"stale      : {build.stale_reason}", fg=typer.colors.YELLOW)

    _deliver(build.message, repo=repo, out_dir=out_dir, sink=sink, endpoint=endpoint, send=send)


@app.command("cancel")
def cancel(
    earlier: Annotated[Path, typer.Argument(help="CAP XML of the message to withdraw.")],
    reason: Annotated[str, typer.Option("--reason", help="Why; it goes into the message.")],
    repo: Path = REPO_OPTION,
    out_dir: Annotated[Path | None, typer.Option("--out-dir")] = None,
    sign: SignOption = None,
    signing_key: Annotated[
        Path | None, typer.Option("--signing-key", help=f"PEM; defaults to ${SIGNING_KEY_ENV}.")
    ] = None,
    public_key: PublicKeyOption = None,
    sink: Annotated[str, typer.Option("--sink", help="file | http")] = "file",
    endpoint: Annotated[
        str | None, typer.Option("--endpoint", help="Required for --sink http.")
    ] = None,
    send: Annotated[
        bool, typer.Option("--send", help="Actually transmit on the HTTP sink. Off by default.")
    ] = False,
) -> None:
    """Withdraw one of serac's own messages with a CAP `Cancel`. This is not an all-clear.

    Refuses a message from another sender, one whose signature does not verify, and an unsigned
    Actual one. The Cancel of a signed message is signed unless --no-sign says otherwise.
    """
    document = _read_file(earlier)
    keys = _keys([document], sign=sign, signing_key=signing_key, public_key=public_key)
    try:
        message = build_cancel(
            document,
            sent=datetime.now(tz=UTC),
            reason=reason,
            private_key=keys.signing,
            public_key=keys.verifying,
            allow_unsigned=sign is False,
            validator=CapValidator(repo / "contracts" / "vendor" / "cap" / "CAP-v1.2.xsd"),
        )
    except CapGenerationError as exc:
        typer.secho(str(exc), fg=typer.colors.RED)
        raise typer.Exit(2) from exc
    typer.echo(f"identifier : {message.identifier}")
    typer.echo(f"cancels    : {message.references}")
    _deliver(message, repo=repo, out_dir=out_dir, sink=sink, endpoint=endpoint, send=send)


@dataclass(frozen=True)
class _Keys:
    signing: Ed25519PrivateKey | None
    verifying: Ed25519PublicKey | None


def _keys(
    earlier: list[bytes], *, sign: bool | None, signing_key: Path | None, public_key: Path | None
) -> _Keys:
    """The key to sign with, if any, and the key the earlier messages have to verify against."""
    location = resolve_key_location(private_path=signing_key, public_path=public_key)
    withdraws_signed = any(_has_signature(xml) for xml in earlier)
    if withdraws_signed and sign is False:
        typer.secho(
            "UNSIGNED by request: a recipient that checks signatures will ignore this message and "
            "keep the alert it is about",
            fg=typer.colors.YELLOW,
        )
    try:
        signing = None
        if sign or (withdraws_signed and sign is None):
            if location.private_path is None:
                why = "--sign" if sign else "the earlier message is signed, so this one"
                raise SeracError(
                    f"{why} needs a key: pass --signing-key or set {SIGNING_KEY_ENV}"
                    + ("" if sign else ", or pass --no-sign")
                )
            signing = load_private_key(location.private_path)
        verifying = None
        if earlier and location.public_path is not None:
            verifying = load_public_key(location.public_path)
    except SeracError as exc:
        typer.secho(str(exc), fg=typer.colors.RED)
        raise typer.Exit(2) from exc
    return _Keys(signing, verifying)


def _has_signature(xml: bytes) -> bool:
    try:
        return is_signed(xml)
    except SeracError:
        return False  # not XML at all, which the generator refuses with the reason


def _read_file(path: Path) -> bytes:
    try:
        return path.read_bytes()
    except OSError as exc:
        typer.secho(f"{path}: cannot be read: {exc}", fg=typer.colors.RED)
        raise typer.Exit(2) from exc


def _deliver(
    message: CAPMessage,
    *,
    repo: Path,
    out_dir: Path | None,
    sink: str,
    endpoint: str | None,
    send: bool,
) -> None:
    """Hand the message to the sink. Exits 1 when it did not end up where it was meant to go.

    Only an HTTP sink left off without `--send` may deliver nothing and exit 0: that is what the
    operator asked for. A file that could not be written is a lost message, and for a withdrawal it
    means the alert still stands.
    """
    target = _sink(sink, out_dir or (repo / "reports" / "e2e" / "cap"), endpoint, send)
    delivery = target.deliver(message)
    typer.echo(
        f"delivery   : sink={delivery.sink} delivered={delivery.delivered} {delivery.detail}"
    )
    if delivery.target:
        typer.echo(f"             -> {delivery.target}")
    if not delivery.delivered and (send or sink == "file"):
        typer.secho(
            f"NOT DELIVERED: {message.identifier} did not reach the {sink} sink",
            fg=typer.colors.RED,
            err=True,
        )
        raise typer.Exit(1)


def _sink(kind: str, directory: Path, endpoint: str | None, send: bool) -> AlertSink:
    if kind == "file":
        return FileAlertSink(directory, log=True)
    if kind == "http":
        if not endpoint:
            typer.secho("--sink http requires --endpoint; there is no default", fg="red")
            raise typer.Exit(2)
        if send:
            typer.secho(
                f"--send is set: this will POST the message to {endpoint}", fg=typer.colors.YELLOW
            )
        return HttpAlertSink(endpoint, enabled=send)
    typer.secho(f"unknown sink {kind!r}; use 'file' or 'http'", fg="red")
    raise typer.Exit(2)


@app.command("verify")
def verify(
    xml_path: Annotated[Path, typer.Argument(help="A CAP XML file.")],
    public_key: Annotated[
        Path | None, typer.Option("--public-key", help=f"PEM; defaults to ${PUBLIC_KEY_ENV}.")
    ] = None,
    repo: Path = REPO_OPTION,
) -> None:
    """Verify a CAP message's signature and XSD validity, and whether it is still in force.

    Exits 0 when genuine and in force, 1 when unsigned or invalid, 2 when there is no public key to
    check with, 3 when genuine but expired, built from an out-of-date forecast or dated in the
    future.
    """
    xml = xml_path.read_bytes()
    validator = CapValidator(repo / "contracts" / "vendor" / "cap" / "CAP-v1.2.xsd")
    problems = validator.errors(xml)
    typer.echo(f"xsd        : {problems if problems else 'valid'}")
    if not is_signed(xml):
        typer.secho("signature  : ABSENT — this message is unsigned", fg=typer.colors.YELLOW)
        raise typer.Exit(1)
    typer.echo(f"key name   : {signature_key_name(xml)}")
    location = resolve_key_location(public_path=public_key)
    if location.public_path is None:
        typer.secho(
            f"signature  : cannot check — pass --public-key or set {PUBLIC_KEY_ENV}", fg="red"
        )
        raise typer.Exit(2)
    check = verify_cap_signature(xml, load_public_key(location.public_path))
    colour = typer.colors.GREEN if check.valid else typer.colors.RED
    typer.secho(f"signature  : {'VALID' if check.valid else 'INVALID'} — {check.reason}", fg=colour)
    if not check.valid or problems or check.verified_xml is None:
        raise typer.Exit(1)
    # A genuine signature says who wrote the message, not that it still applies: an old alert
    # sent again verifies exactly as well as a new one.
    if not _report_currency(check.verified_xml, now=datetime.now(tz=UTC)):
        raise typer.Exit(EXIT_NOT_CURRENT)


def _report_currency(xml: bytes, *, now: datetime) -> bool:
    """Print what the verified message says and until when; False when none of it applies now."""
    alert = etree.fromstring(xml)
    header = read_header(xml)
    typer.echo(f"message    : {header.status} {header.msg_type}, sent {header.sent.isoformat()}")
    dated = lapse_of(starts=header.sent, expires=None, urgency=None, stale=False, now=now)
    infos = alert.findall(f"{{{CAP_NS}}}info")
    current = not infos  # a Cancel has no info block and does not expire
    for info in infos:
        event, urgency, effective, until = (
            info.findtext(f"{{{CAP_NS}}}{name}")
            for name in ("event", "urgency", "effective", "expires")
        )
        names = [e.text for e in info.findall(f"{{{CAP_NS}}}parameter/{{{CAP_NS}}}valueName")]
        lapse = lapse_of(
            starts=datetime.fromisoformat(effective) if effective else header.sent,
            expires=datetime.fromisoformat(until) if until else None,
            urgency=urgency,
            stale=STALE_PARAMETER in names,
            now=now,
        )
        current = current or lapse is None
        typer.secho(
            f"{'in force' if lapse is None else lapse.label:<11}: {event}; urgency {urgency}, "
            f"expires {until}" + ("" if lapse is None else f"; {lapse.reason}"),
            fg=typer.colors.GREEN if lapse is None else typer.colors.RED,
        )
    if dated is not None:
        typer.secho(f"{dated.label:<11}: {dated.reason}", fg=typer.colors.RED)
    if dated is not None or not current:
        typer.secho("NOT CURRENT: do not act on this message as a warning", fg=typer.colors.RED)
        return False
    return True


def _load_forecast(path: Path | None, *, now: datetime) -> CascadeForecast:
    if path is None:
        typer.secho(
            "no --forecast given: using the FICTIONAL check forecast from "
            "serac.alerting.example. It describes no real place or event.",
            fg=typer.colors.YELLOW,
        )
        return check_forecast(origin_time_utc=now)
    return CascadeForecast.model_validate(json.loads(path.read_text(encoding="utf-8")))
