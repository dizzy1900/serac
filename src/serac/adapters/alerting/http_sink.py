"""POST a CAP message to an operator-supplied endpoint. Off unless somebody turns it on.

Five interlocks, because an alerting system that can send by accident is worse than one that
cannot send at all:

1. **No default endpoint.** `HttpAlertSink(endpoint=...)` is required and must be an absolute
   `http://` or `https://` URL. There is no fallback, no environment default read at import,
   and nothing in serac constructs one for you.
2. **`enabled` defaults to False.** A constructed-but-not-enabled sink returns
   `delivered=False` with `detail` saying it was not enabled. Enabling is a second, explicit
   act (`--send` on the CLI), so "I built the sink" and "I sent the message" cannot be the
   same mistake.
3. **Tests cannot reach the network.** `requests` is imported inside `deliver`, and the
   offline suite runs under pytest-socket, so a test that enabled this sink by accident fails
   mechanically rather than posting somewhere.
4. **A message that is not in force is not transmitted** (`serac.alerting.currency`). It is an
   archive once `expires` has gone by, its `urgency` is `Past` or serac marked its forecast stale;
   re-sending one would put an old warning in front of somebody as if it were current. One dated
   in the future is refused too.
5. **A redirect is not followed and does not count as delivered.** The operator named one
   endpoint. Following a 301, 302 or 303 turns the POST into a GET without the alert, so a login
   page that answers 200 used to look like a delivery; a 307 or 308 would hand the alert to a host
   nobody named.

Transport failures are returned, never raised: a POST that timed out is a fact the replay
report should carry, not an exception that loses the message.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any
from urllib.parse import urlsplit

from serac.alerting.currency import lapse_of
from serac.alerting.generator import STALE_PARAMETER, info_parameter
from serac.alerting.signing import is_signed
from serac.domain.cap import CAPMessage
from serac.ports.alert_sink import AlertDelivery, AlertSink, AlertSinkError
from serac.ports.clock import Clock, WallClock

CAP_CONTENT_TYPE = "application/cap+xml"
DEFAULT_TIMEOUT_S = 10.0
NOT_ENABLED_DETAIL = (
    "HTTP sink constructed but not enabled; nothing was sent. Pass enabled=True (the CLI's "
    "--send) to transmit."
)


def not_current_reason(message: CAPMessage, now: datetime) -> str | None:
    """Why this message warns about nothing now, or None while some block of it does."""
    dated = lapse_of(starts=message.sent, expires=None, urgency=None, stale=False, now=now)
    if dated is not None:
        return dated.reason
    reasons: list[str] = []
    for info in message.info:
        lapse = lapse_of(
            starts=info.effective,
            expires=info.expires,
            urgency=info.urgency,
            stale=info_parameter(info, STALE_PARAMETER) is not None,
            now=now,
        )
        if lapse is None:
            return None
        reasons.append(lapse.reason)
    return "; ".join(reasons) or None  # a Cancel has no info block and does not expire


def _redirect_detail(status: int, location: object) -> str:
    """Where a 3xx pointed. The host only: the rest of a login redirect can carry a token."""
    try:
        host = urlsplit(str(location or "")).hostname
    except ValueError:
        host = None
    where = f" to {host}" if host else ""
    return (
        f"HTTP {status}: the endpoint redirects{where}. The redirect was not followed, so the "
        "alert did not arrive. Give the final address as the endpoint."
    )


class HttpAlertSink(AlertSink):
    """POST the rendered CAP XML to one endpoint, only when explicitly enabled."""

    name = "http"

    def __init__(
        self,
        endpoint: str,
        *,
        enabled: bool = False,
        timeout_s: float = DEFAULT_TIMEOUT_S,
        headers: dict[str, str] | None = None,
        session: Any | None = None,
        clock: Clock | None = None,
    ) -> None:
        if not endpoint or not endpoint.startswith(("http://", "https://")):
            raise AlertSinkError(
                f"endpoint {endpoint!r} is not an absolute http(s) URL; the HTTP alert sink has "
                "no default destination and will not guess one"
            )
        self.endpoint = endpoint
        self.enabled = enabled
        self.timeout_s = timeout_s
        self.headers = {"Content-Type": CAP_CONTENT_TYPE, **(headers or {})}
        self.session = session
        self.clock = clock or WallClock()
        self.posted = 0

    def deliver(self, message: CAPMessage) -> AlertDelivery:
        attempted = self.clock.now()
        signed = is_signed(message.xml) if message.xml else False
        if not message.xml:
            return AlertDelivery(
                sink=self.name,
                identifier=message.identifier,
                delivered=False,
                target=self.endpoint,
                attempted_utc=attempted,
                detail="message carries no rendered XML; render and validate it first",
            )
        if not self.enabled:
            return AlertDelivery(
                sink=self.name,
                identifier=message.identifier,
                delivered=False,
                target=self.endpoint,
                attempted_utc=attempted,
                detail=NOT_ENABLED_DETAIL,
                signed=signed,
            )
        outdated = not_current_reason(message, attempted)
        if outdated is not None:
            return AlertDelivery(
                sink=self.name,
                identifier=message.identifier,
                delivered=False,
                target=self.endpoint,
                attempted_utc=attempted,
                detail=f"refused to transmit: {outdated}. Nothing was sent.",
                signed=signed,
            )
        poster = self.session
        if poster is None:
            import requests  # imported here so no test can reach the network by importing us

            poster = requests
        try:
            response = poster.post(
                self.endpoint,
                data=message.xml.encode("utf-8"),
                headers=self.headers,
                timeout=self.timeout_s,
                allow_redirects=False,
            )
        # Broad on purpose: every transport failure is a result to report, not a crash.
        except Exception as exc:
            return AlertDelivery(
                sink=self.name,
                identifier=message.identifier,
                delivered=False,
                target=self.endpoint,
                attempted_utc=attempted,
                detail=f"{type(exc).__name__}: {exc}",
                signed=signed,
            )
        status = int(getattr(response, "status_code", 0))
        ok = 200 <= status < 300
        detail = f"HTTP {status}"
        if 300 <= status < 400:
            detail = _redirect_detail(status, getattr(response, "headers", {}).get("Location"))
        if ok:
            self.posted += 1
        return AlertDelivery(
            sink=self.name,
            identifier=message.identifier,
            delivered=ok,
            target=self.endpoint,
            attempted_utc=attempted,
            detail=detail,
            signed=signed,
        )
