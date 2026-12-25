"""Whether a message still warns about anything: one rule for the HTTP sink and for `verify`.

The two used to disagree about the same message. The sink refused one built from an out-of-date
forecast while `serac alerting verify` called it in force.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

CLOCK_SKEW_ALLOWANCE = timedelta(minutes=2)
"""How far ahead of this clock a message may be dated and still count. **An assumption**: two
machines never agree exactly, and a warning must not be refused over a few seconds."""


@dataclass(frozen=True)
class Lapse:
    """Why one block of a message is not to be acted on now."""

    label: str
    reason: str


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
