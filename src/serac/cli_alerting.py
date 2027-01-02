"""`serac alerting`: keys, CAP generation, signature verification and dispatch.

Nothing in this module transmits anything unless the operator passes both `--sink http` and
`--send`, with an explicit `--endpoint`. The default sink writes files. `--send` or `--endpoint`
without `--sink http` is refused, because the operator may believe that something went out. What is
transmitted is stored in `--out-dir` first: `cancel` and `--supersedes` need the exact document.

Key handling, in one place so an operator can follow it:

    serac alerting keygen --out secrets/cap-signing.pem
    export SERAC_CAP_SIGNING_KEY=secrets/cap-signing.pem
    export SERAC_CAP_PUBLIC_KEY=secrets/cap-signing.pub.pem

`keygen` refuses to write a private key anywhere git would track it, writes it 0600, and
prints only the path and the public fingerprint -- never the key. `.gitignore` carries `*.pem`
and `secrets/`. Distribute the **public** PEM to anyone who must verify serac's messages;
`serac alerting verify` takes it with `--public-key`. `keygen --force` keeps the old public key,
under a name with its fingerprint: withdrawing an alert signed before the change needs it.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated

import typer
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)

from serac.adapters.alerting.file_sink import FileAlertSink
from serac.adapters.alerting.http_sink import HttpAlertSink
from serac.adapters.cap.cap12 import read_message
from serac.alerting.currency import currency_of, info_parameter
from serac.alerting.example import check_forecast
from serac.alerting.generator import (
    CapGenerationError,
    ChanceOnlyForecastError,
    UnusableForecastError,
    build_alert,
    build_cancel,
    refuse_chance_only,
    refuse_unusable,
)
from serac.alerting.keys import (
    PUBLIC_KEY_ENV,
    SIGNING_KEY_ENV,
    generate_keypair,
    load_private_key,
    load_public_key,
    public_key_fingerprint,
    resolve_key_location,
    retain_public_keys,
    write_private_key,
    write_public_key,
)
from serac.alerting.signing import is_signed, signature_key_name, verify_cap_signature
from serac.domain.cap import CAPMessage
from serac.domain.door import no_repeated_key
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
OUT_DIR_HELP = "Where the message is written; with --sink http --send, where its copy is kept."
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
    replacing = out.exists() or public_path.exists()
    with _bad_input():
        kept = retain_public_keys(out, public_path)
        write_private_key(key, out)
        write_public_key(key.public_key(), public_path)
    if replacing and not kept:
        typer.secho(
            "old public  : NOT KEPT, no key could be read from the files that were replaced. An "
            "alert signed with it cannot be withdrawn without another copy of its public key",
            fg=typer.colors.YELLOW,
        )
    for old in kept:
        typer.secho(
            f"old public  : {old} (keep it: an alert signed before this change can only be "
            "withdrawn or replaced with it as --public-key)",
            fg=typer.colors.YELLOW,
        )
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
    with _bad_input():
        typer.echo(public_key_fingerprint(load_public_key(location.public_path)))


@app.command("cap")
def cap(
    forecast_json: Annotated[
        Path | None,
        typer.Option("--forecast", help="A CascadeForecast JSON file; omit for the check fixture."),
    ] = None,
    repo: Path = REPO_OPTION,
    out_dir: Annotated[Path | None, typer.Option("--out-dir", help=OUT_DIR_HELP)] = None,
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
    texts: Annotated[
        Path | None,
        typer.Option(
            "--texts",
            help="JSON of texts and routes that people wrote and checked (ADR-0036). Test "
            "messages and the file sink only.",
        ),
    ] = None,
) -> None:
    """Build a CAP 1.2 message from a forecast, validate it, and hand it to a sink.

    Refuses a forecast that gives only shares of simulations, as the v2 runout forecast does
    (ADR-0019, decision 10), and one from which a false alert would follow (ADR-0061), and exits 2.
    Nothing is written or sent then.
    """
    if texts is not None and sink != "file":
        typer.secho(
            "--texts works with the file sink only: a text on trial is not to be sent to anybody",
            fg=typer.colors.RED,
        )
        raise typer.Exit(2)
    route = _route(sink, repo=repo, out_dir=out_dir, endpoint=endpoint, send=send)
    supplied = None if texts is None else _read_file(texts)
    sent = datetime.now(tz=UTC)
    forecast = _load_forecast(forecast_json, now=sent)
    try:
        refuse_chance_only(forecast)  # before a missing key or file can give another reason
        refuse_unusable(forecast)
    except (ChanceOnlyForecastError, UnusableForecastError) as exc:
        _refused(exc, supersedes or [])
        raise typer.Exit(2) from exc
    earlier = [_read_file(path) for path in supersedes or []]
    keys = _keys(earlier, sign=sign, signing_key=signing_key, public_key=public_key)
    # The real clock, never the forecast's own issue time: a forecast read back from a file may
    # be minutes or years old, and its urgency, expiry and lead time depend on how old.
    try:
        with _bad_input():
            build = build_alert(
                forecast,
                sent=sent,
                validator=_validator(repo),
                private_key=keys.signing,
                public_key=keys.verifying,
                allow_unsigned=sign is False,
                supersedes=earlier,
                texts=supplied,
            )
    except typer.Exit as exc:
        _still_stands(supersedes or [])
        raise exc
    typer.echo(f"identifier : {build.message.identifier}")
    typer.echo(f"status     : {build.message.status}  ({build.status_rule})")
    if build.message.references:
        typer.echo(f"{build.message.msg_type.lower():<11}: of {build.message.references}")
    for info in build.message.info:
        if info_parameter(info, "serac:text_checked_on") is not None:
            typer.echo(f"-- [{info.language}] {info.event}: supplied text")
            continue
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
        for mark in info.parameter:
            if mark.value_name.startswith(("serac:text_missing:", "serac:route")):
                typer.secho(f"supplied   : {mark.value_name}: {mark.value}", fg="yellow")
    typer.echo(f"signed     : {build.signed}")
    if build.stale_reason is not None:
        typer.secho(f"stale      : {build.stale_reason}", fg=typer.colors.YELLOW)

    _deliver(build.message, route)


def _refused(exc: CapGenerationError, earlier: list[Path]) -> None:
    """Say on the error stream, which is not redirected with the output, what still stands."""
    typer.secho(str(exc), fg=typer.colors.RED, err=True)
    _still_stands(earlier)


def _still_stands(earlier: list[Path]) -> None:
    typer.secho("NOTHING WAS WRITTEN OR SENT", fg=typer.colors.RED, err=True)
    for path in earlier:
        typer.secho(
            f"NOT REPLACED: {path} stands as it was sent, and nothing here confirms it",
            fg=typer.colors.RED,
            err=True,
        )


@app.command("cancel")
def cancel(
    earlier: Annotated[Path, typer.Argument(help="CAP XML of the message to withdraw.")],
    reason: Annotated[str, typer.Option("--reason", help="Why; it goes into the message.")],
    repo: Path = REPO_OPTION,
    out_dir: Annotated[Path | None, typer.Option("--out-dir", help=OUT_DIR_HELP)] = None,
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
    route = _route(sink, repo=repo, out_dir=out_dir, endpoint=endpoint, send=send)
    document = _read_file(earlier)
    keys = _keys([document], sign=sign, signing_key=signing_key, public_key=public_key)
    with _bad_input():
        message = build_cancel(
            document,
            sent=datetime.now(tz=UTC),
            reason=reason,
            private_key=keys.signing,
            public_key=keys.verifying,
            allow_unsigned=sign is False,
            validator=_validator(repo),
        )
    typer.echo(f"identifier : {message.identifier}")
    typer.echo(f"cancels    : {message.references}")
    _deliver(message, route)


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
    with _bad_input():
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
    return _Keys(signing, verifying)


def _has_signature(xml: bytes) -> bool:
    try:
        return is_signed(xml)
    except SeracError:
        return False  # not XML at all, which the generator refuses with the reason


@contextmanager
def _bad_input(what: str = "") -> Iterator[None]:
    """Print why an argument, or the file it names, cannot be used, and exit 2.

    An uncaught exception exits 1, which `verify` uses for an alert that is not genuine: a script
    could not tell a mistyped path from a forgery.
    """
    try:
        yield
    except (SeracError, ValueError, OSError, RecursionError) as exc:
        # pydantic's ValidationError is a ValueError; json raises RecursionError on deep nesting
        typer.secho(f"{what}: {exc}" if what else str(exc), fg=typer.colors.RED, err=True)
        raise typer.Exit(2) from exc


def _read_file(path: Path) -> bytes:
    with _bad_input(f"{path}: cannot be read"):
        return path.read_bytes()


def _validator(repo: Path) -> CapValidator:
    return CapValidator(repo / "contracts" / "vendor" / "cap" / "CAP-v1.2.xsd")


@dataclass(frozen=True)
class _Route:
    sink: AlertSink
    archive: FileAlertSink | None
    """Where a copy goes before the message is transmitted; None when nothing will be."""

    may_stay_here: bool
    """The operator chose the HTTP sink and left `--send` off, so nothing is meant to arrive."""


def _route(
    kind: str, *, repo: Path, out_dir: Path | None, endpoint: str | None, send: bool
) -> _Route:
    """Where the message will go, settled before anything is built. Exits 2 on a contradiction."""
    if kind not in ("file", "http"):
        typer.secho(f"unknown sink {kind!r}; use 'file' or 'http'", fg="red")
        raise typer.Exit(2)
    files = FileAlertSink(out_dir or (repo / "reports" / "e2e" / "cap"), log=True)
    if kind == "file":
        given = {"--send": send, "--endpoint": endpoint is not None}
        ignored = [name for name, was_given in given.items() if was_given]
        if ignored:
            typer.secho(
                f"{' and '.join(ignored)} would do nothing here: the file sink sends nothing "
                "anywhere. Add --sink http to transmit. Nothing was written or sent",
                fg=typer.colors.RED,
            )
            raise typer.Exit(2)
        return _Route(files, None, may_stay_here=False)
    if not endpoint:
        typer.secho("--sink http requires --endpoint; there is no default", fg="red")
        raise typer.Exit(2)
    with _bad_input():
        sink = HttpAlertSink(endpoint, enabled=send)
    return _Route(sink, files if send else None, may_stay_here=not send)


def _keep_copy(message: CAPMessage, archive: FileAlertSink) -> None:
    """Store what is about to be transmitted. Exits 1 when an alert could not be stored.

    Withdrawing or replacing an alert takes the exact document, so one sent without a copy could
    not be taken back. Nothing has been sent yet, and another `--out-dir` puts it right. A Cancel
    goes out regardless: it cannot be withdrawn itself, and holding it back leaves the alert up.
    """
    copy = archive.deliver(message)
    if copy.delivered:
        typer.echo(f"copy       : {copy.target}")
        if message.msg_type != "Cancel":
            typer.echo("             keep it: `serac alerting cancel` needs this exact file")
        return
    withdrawal = message.msg_type == "Cancel"
    typer.secho(
        f"NO COPY STORED of {message.identifier} at {copy.target}: {copy.detail}. "
        + (
            "Sending it all the same, because the alert it withdraws still stands"
            if withdrawal
            else "NOT SENT: without a copy it could not be withdrawn. Name a folder that can be "
            "written with --out-dir"
        ),
        fg=typer.colors.RED,
        err=True,
    )
    if not withdrawal:
        raise typer.Exit(1)


def _deliver(message: CAPMessage, route: _Route) -> None:
    """Hand the message to the sink. Exits 1 when it did not end up where it was meant to go.

    Only an HTTP sink left off without `--send` may deliver nothing and exit 0: that is what the
    operator asked for. A file that could not be written is a lost message, and for a withdrawal it
    means the alert still stands.
    """
    if route.archive is not None:
        _keep_copy(message, route.archive)
    if isinstance(route.sink, HttpAlertSink) and route.sink.enabled:
        typer.secho(
            f"--send is set: this will POST the message to {route.sink.endpoint}",
            fg=typer.colors.YELLOW,
        )
    delivery = route.sink.deliver(message)
    typer.echo(
        f"delivery   : sink={delivery.sink} delivered={delivery.delivered} {delivery.detail}"
    )
    if delivery.target:
        typer.echo(f"             -> {delivery.target}")
    if not delivery.delivered and not route.may_stay_here:
        typer.secho(
            f"NOT DELIVERED: {message.identifier} did not reach the {delivery.sink} sink",
            fg=typer.colors.RED,
            err=True,
        )
        raise typer.Exit(1)


@app.command("verify")
def verify(
    xml_path: Annotated[Path, typer.Argument(help="A CAP XML file.")],
    public_key: Annotated[
        Path | None, typer.Option("--public-key", help=f"PEM; defaults to ${PUBLIC_KEY_ENV}.")
    ] = None,
    repo: Path = REPO_OPTION,
) -> None:
    """Verify a CAP message's signature and XSD validity, and whether it is still in force.

    Exits 0 when genuine and in force, 1 when unsigned or invalid, 2 when it could not be checked
    (a file cannot be read or is not XML, or there is no usable public key), 3 when genuine but
    expired, built from an out-of-date forecast or dated in the future.
    """
    xml = _read_file(xml_path)
    with _bad_input(f"{xml_path}: cannot be checked"):
        problems = _validator(repo).errors(xml)
        signed = is_signed(xml)
    typer.echo(f"xsd        : {problems if problems else 'valid'}")
    if not signed:
        typer.secho("signature  : ABSENT — this message is unsigned", fg=typer.colors.YELLOW)
        raise typer.Exit(1)
    typer.echo(f"key name   : {signature_key_name(xml)}")
    location = resolve_key_location(public_path=public_key)
    if location.public_path is None:
        typer.secho(
            f"signature  : cannot check — pass --public-key or set {PUBLIC_KEY_ENV}", fg="red"
        )
        raise typer.Exit(2)
    with _bad_input():
        verifying = load_public_key(location.public_path)
    check = verify_cap_signature(xml, verifying)
    colour = typer.colors.GREEN if check.valid else typer.colors.RED
    typer.secho(f"signature  : {'VALID' if check.valid else 'INVALID'} — {check.reason}", fg=colour)
    if not check.valid or problems or check.verified_xml is None:
        raise typer.Exit(1)
    # A genuine signature says who wrote the message, not that it still applies: an old alert
    # sent again verifies exactly as well as a new one.
    with _bad_input(f"{xml_path}: cannot be read as an alert"):
        message = read_message(check.verified_xml)
    if not _report_currency(message, now=datetime.now(tz=UTC)):
        raise typer.Exit(EXIT_NOT_CURRENT)


def _report_currency(message: CAPMessage, *, now: datetime) -> bool:
    """Print what a verified message says and until when; False when none of it applies now."""
    typer.echo(f"message    : {message.status} {message.msg_type}, sent {message.sent.isoformat()}")
    currency = currency_of(message, now)
    for info, lapse in currency.blocks:
        until = info.expires.isoformat() if info.expires else None
        typer.secho(
            f"{'in force' if lapse is None else lapse.label:<11}: {info.event}; "
            f"urgency {info.urgency}, expires {until}"
            + ("" if lapse is None else f"; {lapse.reason}"),
            fg=typer.colors.GREEN if lapse is None else typer.colors.RED,
        )
    if currency.dated is not None:
        typer.secho(f"{currency.dated.label:<11}: {currency.dated.reason}", fg=typer.colors.RED)
    if not currency.in_force:
        typer.secho("NOT CURRENT: do not act on this message as a warning", fg=typer.colors.RED)
    return currency.in_force


def _load_forecast(path: Path | None, *, now: datetime) -> CascadeForecast:
    if path is None:
        typer.secho(
            "no --forecast given: using the FICTIONAL check forecast from "
            "serac.alerting.example. It describes no real place or event.",
            fg=typer.colors.YELLOW,
        )
        return check_forecast(origin_time_utc=now)
    document = _read_file(path)
    with _bad_input(f"{path}: not a CascadeForecast"):
        return CascadeForecast.model_validate(
            json.loads(document, object_pairs_hook=no_repeated_key)
        )
