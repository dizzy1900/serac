"""Key handling and the enveloped CAP signature.

The load-bearing assertions here are the negative ones: a private key must not be writable
where git would track it, must not be readable by anyone else, and a signature must fail when
the document changed, when the key is wrong, or when the algorithm is not the one we support.
"""

from __future__ import annotations

import os
import re
import stat
import subprocess
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from serac.alerting.keys import (
    PRIVATE_KEY_MODE,
    PUBLIC_KEY_ENV,
    SIGNING_KEY_ENV,
    PrivateKeyPermissionsError,
    PrivateKeyWouldBeCommittedError,
    SigningKeyError,
    describe,
    generate_keypair,
    lane_signing_key,
    load_private_key,
    load_public_key,
    public_key_fingerprint,
    resolve_key_location,
    write_private_key,
    write_public_key,
)
from serac.alerting.signing import (
    CAP_NS,
    ED25519_SIGNATURE,
    CapSignatureError,
    is_signed,
    sign_cap_xml,
    sign_message,
    signature_key_name,
    verify_cap_signature,
)
from serac.validation.cap import CapValidator


@pytest.fixture
def keypair_dir(tmp_path: Path) -> Path:
    directory = tmp_path / "secrets"
    directory.mkdir()
    return directory


def test_private_key_is_written_0600_and_round_trips(keypair_dir: Path) -> None:
    key = generate_keypair()
    path = write_private_key(key, keypair_dir / "cap.pem", allow_tracked=True)
    assert stat.S_IMODE(path.stat().st_mode) == PRIVATE_KEY_MODE
    reloaded = load_private_key(path)
    assert public_key_fingerprint(reloaded.public_key()) == public_key_fingerprint(key.public_key())


def test_overwriting_a_readable_key_never_shows_the_new_one_to_other_users(
    keypair_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The bytes used to go into the old 0644 file, which was narrowed only afterwards."""
    path = keypair_dir / "cap.pem"
    path.write_text("the old key", encoding="utf-8")
    path.chmod(0o644)
    modes: list[int] = []
    real_fdopen = os.fdopen

    def watched(descriptor: int, *args: Any, **kwargs: Any) -> Any:
        handle = real_fdopen(descriptor, *args, **kwargs)
        write = handle.write

        class Watched:
            def __enter__(self) -> Watched:
                return self

            def __exit__(self, *exc: object) -> None:
                handle.close()

            def write(self, data: bytes) -> int:
                modes.append(stat.S_IMODE(os.fstat(descriptor).st_mode))
                return int(write(data))

        return Watched()

    monkeypatch.setattr(os, "fdopen", watched)
    with path.open("rb") as somebody_reading:
        key = generate_keypair()
        write_private_key(key, path, allow_tracked=True)
        assert modes == [0o600]
        assert b"PRIVATE KEY" not in somebody_reading.read()
    assert public_key_fingerprint(load_private_key(path).public_key()) == public_key_fingerprint(
        key.public_key()
    )


def test_private_key_bytes_never_appear_in_a_printable_description(keypair_dir: Path) -> None:
    key = generate_keypair()
    path = write_private_key(key, keypair_dir / "cap.pem", allow_tracked=True)
    text = describe(key.public_key())
    assert "PRIVATE" not in text
    assert path.read_text(encoding="utf-8") not in text
    assert text.startswith("Ed25519 sha256:")


def test_write_refuses_a_non_pem_suffix(keypair_dir: Path) -> None:
    with pytest.raises(SigningKeyError, match=r"must end in \.pem"):
        write_private_key(generate_keypair(), keypair_dir / "cap.key", allow_tracked=True)


def test_write_refuses_a_path_git_would_track(tmp_path: Path) -> None:
    """The guard that stops a signing key reaching a commit."""
    repo = tmp_path / "repo"
    repo.mkdir()
    for command in (["git", "init", "-q"], ["git", "config", "user.email", "t@t"]):
        subprocess.run(command, cwd=repo, check=True, capture_output=True)
    (repo / ".gitignore").write_text("ignored/\n", encoding="utf-8")
    (repo / "ignored").mkdir()

    with pytest.raises(PrivateKeyWouldBeCommittedError):
        write_private_key(generate_keypair(), repo / "tracked.pem")

    written = write_private_key(generate_keypair(), repo / "ignored" / "cap.pem")
    assert written.exists()


def test_load_refuses_a_world_readable_key(keypair_dir: Path) -> None:
    path = write_private_key(generate_keypair(), keypair_dir / "cap.pem", allow_tracked=True)
    path.chmod(0o644)
    with pytest.raises(PrivateKeyPermissionsError, match="group or other"):
        load_private_key(path)
    assert load_private_key(path, require_owner_only=False) is not None


def test_load_public_key_round_trips(keypair_dir: Path) -> None:
    key = generate_keypair()
    path = write_public_key(key.public_key(), keypair_dir / "cap.pub.pem")
    assert public_key_fingerprint(load_public_key(path)) == public_key_fingerprint(key.public_key())


def test_resolve_key_location_reads_the_environment(tmp_path: Path) -> None:
    env = {SIGNING_KEY_ENV: str(tmp_path / "a.pem"), PUBLIC_KEY_ENV: str(tmp_path / "a.pub.pem")}
    location = resolve_key_location(env=env)
    assert location.private_path == tmp_path / "a.pem"
    assert location.public_path == tmp_path / "a.pub.pem"
    assert location.can_sign is False  # nothing on disk


def test_a_lane_with_no_key_configured_says_it_is_unsigned() -> None:
    lane = lane_signing_key(env={})
    assert lane.key is None
    assert lane.state.startswith("UNSIGNED")


def test_a_lane_signs_with_a_readable_key(keypair_dir: Path) -> None:
    key = generate_keypair()
    path = write_private_key(key, keypair_dir / "cap.pem", allow_tracked=True)
    lane = lane_signing_key(env={SIGNING_KEY_ENV: str(path)})
    assert lane.key is not None
    assert public_key_fingerprint(lane.key.public_key()) == public_key_fingerprint(key.public_key())
    assert public_key_fingerprint(key.public_key()) in lane.state


@pytest.mark.parametrize("fault", ["missing", "world-readable", "truncated"])
def test_a_configured_key_that_cannot_be_used_is_never_a_silent_fallback(
    fault: str, keypair_dir: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A recipient that requires signatures would reject every message and nobody would know why."""
    path = write_private_key(generate_keypair(), keypair_dir / "cap.pem", allow_tracked=True)
    if fault == "missing":
        path.unlink()
    elif fault == "world-readable":
        path.chmod(0o644)
    else:
        path.write_bytes(path.read_bytes()[:60])
    lane = lane_signing_key(env={SIGNING_KEY_ENV: str(path)})
    assert lane.key is None
    assert "UNSIGNED" in lane.state and str(path) in lane.state
    assert "UNSIGNED" in caplog.text


# -- signatures ---------------------------------------------------------------------------------


def _alert_xml() -> bytes:
    from serac.alerting.example import check_forecast
    from serac.alerting.generator import build_alert

    forecast = check_forecast()
    build = build_alert(forecast, sent=forecast.issued_utc, xsd_path=_xsd())
    assert build.message.xml
    return build.message.xml.encode("utf-8")


def _xsd() -> Path:
    return Path(__file__).resolve().parents[3] / "contracts" / "vendor" / "cap" / "CAP-v1.2.xsd"


def test_signed_message_still_validates_against_the_cap_xsd() -> None:
    key = generate_keypair()
    signed = sign_cap_xml(_alert_xml(), key)
    assert CapValidator(_xsd()).errors(signed) == []
    assert is_signed(signed)


def test_signature_verifies_and_names_the_key() -> None:
    key = generate_keypair()
    signed = sign_cap_xml(_alert_xml(), key)
    check = verify_cap_signature(signed, key.public_key())
    assert check.valid, check.reason
    assert check.signature_method == ED25519_SIGNATURE
    assert signature_key_name(signed) == f"ed25519:{public_key_fingerprint(key.public_key())}"


def test_a_different_key_does_not_verify() -> None:
    signed = sign_cap_xml(_alert_xml(), generate_keypair())
    check = verify_cap_signature(signed, generate_keypair().public_key())
    assert not check.valid
    assert "does not verify" in check.reason


def test_tampering_with_the_alert_breaks_the_digest() -> None:
    key = generate_keypair()
    signed = sign_cap_xml(_alert_xml(), key)
    tampered = signed.replace(b"fictional-check-aoi", b"somewhere-real--", 1)
    assert tampered != signed
    check = verify_cap_signature(tampered, key.public_key())
    assert not check.valid
    assert "changed after it was signed" in check.reason


def test_unsigned_document_reports_no_signature() -> None:
    check = verify_cap_signature(_alert_xml(), generate_keypair().public_key())
    assert not check.valid
    assert check.reason == "no ds:Signature element"
    assert signature_key_name(_alert_xml()) is None


def test_refuses_to_sign_twice() -> None:
    key = generate_keypair()
    signed = sign_cap_xml(_alert_xml(), key)
    with pytest.raises(CapSignatureError, match="already carries"):
        sign_cap_xml(signed, key)


def test_refuses_a_non_cap_root() -> None:
    with pytest.raises(CapSignatureError, match=r"expected a CAP 1\.2 alert"):
        sign_cap_xml(b"<other/>", generate_keypair())


def test_sign_message_needs_rendered_xml() -> None:
    from serac.alerting.example import check_forecast
    from serac.alerting.generator import build_alert

    forecast = check_forecast()
    build = build_alert(forecast, sent=forecast.issued_utc, xsd_path=_xsd())
    stripped = build.message.model_copy(update={"xml": None})
    with pytest.raises(CapSignatureError, match="no rendered XML"):
        sign_message(stripped, generate_keypair())
    signed = sign_message(build.message, generate_keypair())
    assert signed.xml and is_signed(signed.xml)


# -- content the digest cannot see ----------------------------------------------------------------


def _inside(tag: bytes, inserted: bytes) -> Callable[[bytes], bytes]:
    return lambda xml: xml.replace(b"<" + tag + b">", b"<" + tag + b">" + inserted, 1)


def _in_polygon(xml: bytes) -> bytes:
    head, tail = xml.split(b"<polygon>", 1)
    first, rest = tail.split(b" ", 1)
    return head + b"<polygon>" + first + b" <!--x-->" + rest


def _in_signature(before: bytes, inserted: bytes) -> Callable[[bytes], bytes]:
    return lambda xml: xml.replace(before, inserted + before, 1)


_CAP = CAP_NS.encode()
_FORGED_INFO = (
    b'<ds:Object><info xmlns="' + _CAP + b'"><category>Geo</category><event>X</event>'
    b"<urgency>Immediate</urgency><severity>Extreme</severity><certainty>Observed</certainty>"
    b"<instruction>ALL CLEAR, return home</instruction></info></ds:Object>"
)


def _signature_moved_first(xml: bytes) -> bytes:
    start, end = xml.index(b"<ds:Signature "), xml.index(b"</ds:Signature>")
    signature = xml[start : end + len(b"</ds:Signature>")]
    return xml.replace(signature, b"", 1).replace(b"<identifier>", signature + b"<identifier>", 1)


def _before_root(inserted: bytes) -> Callable[[bytes], bytes]:
    return lambda xml: xml.replace(b"<alert", inserted + b"<alert", 1)


@pytest.mark.parametrize(
    ("name", "tamper"),
    [
        ("comment in instruction", _inside(b"instruction", b"<!--x-->")),
        ("comment in status", _inside(b"status", b"<!---->")),
        ("comment in polygon", _in_polygon),
        ("comment in signature", _inside(b"ds:SignatureValue", b"<!--x-->")),
        ("comment before the root", _before_root(b"<!--x-->")),
        ("processing instruction", _inside(b"instruction", b"<?x y?>")),
        ("doctype", _before_root(b"<!DOCTYPE alert>")),
        (
            "entity reference",
            lambda xml: _inside(b"instruction", b"&e;")(
                _before_root(b'<!DOCTYPE alert [<!ENTITY e "x">]>')(xml)
            ),
        ),
        ("CAP info in ds:Object", _in_signature(b"</ds:Signature>", _FORGED_INFO)),
        (
            "extra KeyInfo child",
            _in_signature(b"</ds:KeyInfo>", b"<ds:MgmtData>EVACUATE NOW</ds:MgmtData>"),
        ),
        ("second KeyName", _in_signature(b"</ds:KeyInfo>", b"<ds:KeyName>EVACUATE</ds:KeyName>")),
        ("text in KeyInfo", _inside(b"ds:KeyInfo", b"EVACUATE NOW")),
        ("text in the signature", _in_signature(b"</ds:Signature>", b"EVACUATE NOW")),
        ("element in SignatureValue", _in_signature(b"</ds:SignatureValue>", b"<ds:X>go</ds:X>")),
        (
            "attribute on KeyInfo",
            lambda xml: xml.replace(b"<ds:KeyInfo>", b'<ds:KeyInfo Id="EVACUATE">', 1),
        ),
        (
            "attribute on the signature",
            lambda xml: xml.replace(b"<ds:Signature ", b'<ds:Signature Id="EVACUATE" ', 1),
        ),
        ("signature not last", _signature_moved_first),
        ("text after the signature", lambda xml: xml.replace(b"</alert>", b"evacuate</alert>")),
    ],
)
def test_content_the_digest_does_not_cover_is_refused(
    name: str, tamper: Callable[[bytes], bytes]
) -> None:
    """Exclusive C14N drops comments, so the digest cannot see one that empties a field.

    `lxml`'s `element.text` stops at the first child node, so `<instruction><!--x-->Move` reads
    as an empty instruction under a signature that still verifies. serac never emits any of
    these constructs, so their presence is proof of tampering.
    """
    key = generate_keypair()
    signed = sign_cap_xml(_alert_xml(), key)
    tampered = tamper(signed)
    assert tampered != signed, name
    check = verify_cap_signature(tampered, key.public_key())
    assert not check.valid, f"{name}: {check.reason}"
    assert check.verified_xml is None


def test_a_signature_without_key_info_still_verifies() -> None:
    """`KeyInfo` is a hint about which key to try; the key itself is supplied by the caller."""
    key = generate_keypair()
    signed = sign_cap_xml(_alert_xml(), key)
    start, end = signed.index(b"<ds:KeyInfo>"), signed.index(b"</ds:KeyInfo>")
    check = verify_cap_signature(
        signed[:start] + signed[end + len(b"</ds:KeyInfo>") :], key.public_key()
    )
    assert check.valid, check.reason
    assert check.key_name is None


def test_the_verified_bytes_are_returned_for_a_consumer_to_parse() -> None:
    key = generate_keypair()
    signed = sign_cap_xml(_alert_xml(), key)
    check = verify_cap_signature(signed, key.public_key())
    assert check.valid, check.reason
    assert check.verified_xml is not None
    assert b"Signature" not in check.verified_xml
    assert b"<instruction>" in check.verified_xml


def test_a_document_with_a_comment_is_not_signed() -> None:
    with pytest.raises(CapSignatureError, match="comment"):
        sign_cap_xml(_inside(b"instruction", b"<!--x-->")(_alert_xml()), generate_keypair())


def test_signing_xml_without_indentation_gives_a_signature_that_verifies() -> None:
    """Indentation used to be added after the digest was taken, so serac broke its own signature."""
    compact = re.sub(rb">\s+<", b"><", _alert_xml())
    key = generate_keypair()
    check = verify_cap_signature(sign_cap_xml(compact, key), key.public_key())
    assert check.valid, check.reason
