"""Whether a message still warns about anything: one rule for the HTTP sink and for `verify`.

The two used to disagree about the same message. The sink refused one built from an out-of-date
forecast while `serac alerting verify` called it in force.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from serac.domain.cap import CAPInfo, CAPMessage

STALE_PARAMETER = "serac:stale_forecast"
"""The parameter serac puts on a block that was built from an out-of-date forecast."""

CLOCK_SKEW_ALLOWANCE = timedelta(minutes=2)
"""How far ahead of this clock a message may be dated and still count. **An assumption**: two
machines never agree exactly, and a warning must not be refused over a few seconds."""


@dataclass(frozen=True)
class Lapse:
    """Why one block of a message is not to be acted on now."""

    label: str
    reason: str


@dataclass(frozen=True)
class Currency:
    """What is left of a message at one moment."""

    dated: Lapse | None
    """Why the message as a whole does not count yet, or None."""

    blocks: tuple[tuple[CAPInfo, Lapse | None], ...]
    """Every `info` block with why it has lapsed, or None while it has not."""

    @property
    def in_force(self) -> bool:
        """Whether anything in it still applies. A Cancel has no block and does not expire."""
        lapsed = [lapse for _, lapse in self.blocks if lapse is not None]
        return self.dated is None and (not self.blocks or len(lapsed) < len(self.blocks))

    @property
    def reason(self) -> str:
        """Why it is not in force; empty while it is."""
        if self.in_force:
            return ""
        if self.dated is not None:
            return self.dated.reason
        return "; ".join(lapse.reason for _, lapse in self.blocks if lapse is not None)


def info_parameter(info: CAPInfo, name: str) -> str | None:
    """The value of one `parameter` of a block, or None when the block does not carry it."""
    return next((p.value for p in info.parameter if p.value_name == name), None)


def currency_of(message: CAPMessage, now: datetime) -> Currency:
    """What of `message` is in force at `now`."""
    return Currency(
        dated=lapse_of(starts=message.sent, expires=None, urgency=None, stale=False, now=now),
        blocks=tuple(
            (
                info,
                Lapse("NO EXPIRY", "it does not say how long it holds")
                if info.expires is None
                else lapse_of(
                    starts=info.effective or message.sent,
                    expires=info.expires,
                    urgency=info.urgency,
                    stale=info_parameter(info, STALE_PARAMETER) is not None,
                    now=now,
                ),
            )
            for info in message.info
        ),
    )


def lapse_of(
    *,
    starts: datetime | None,
    expires: datetime | None,
    urgency: str | None,
    stale: bool,
    now: datetime,
) -> Lapse | None:
    """Why a block is not in force at `now`, or None. `starts` is `effective`, or else `sent`."""
    if expires is not None and expires <= now:
        return Lapse("EXPIRED", f"it expired at {expires.isoformat()}")
    if starts is not None and starts > now + CLOCK_SKEW_ALLOWANCE:
        return Lapse("NOT YET", f"it is dated {starts.isoformat()}, which has not come yet")
    if urgency == "Past":
        return Lapse("PAST", "its urgency is Past: the arrivals it describes are over")
    if stale:
        return Lapse("OUT OF DATE", "it was built from an out-of-date forecast")
    return None
