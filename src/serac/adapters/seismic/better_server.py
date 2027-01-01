"""A look at a better SeedLink server, beside the connection in use.

The feed names its servers in order. When an earlier one failed and a later one took over, somebody
has to find out whether the earlier one is good again. Breaking off to try would make the feed deaf
on purpose. So a `Look` opens a second connection and only counts what comes: nothing of it is
handed over. The feed goes back only if the server sent, for `PROVEN_S` without a break, every
stream that the server in use sent in that time, and none of them more than `PROVEN_LAG_S` older.

The same look serves when streams are silent at the server in use: another one, also a later one,
takes over if it sends all that this one sends and at least one of the silent ones.
"""

from __future__ import annotations

import contextlib
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING

from obspy import Trace

from serac.adapters.seismic.feed_numbers import (
    AHEAD_S,
    OLD_AFTER_S,
    PROVEN_LAG_S,
    PROVEN_S,
    SILENT_AFTER_S,
)
from serac.adapters.seismic.obspy_codec import sncl_of
from serac.domain.seismic import Sncl
from serac.ports.clock import Clock

if TYPE_CHECKING:
    from serac.adapters.seismic.seedlink import SeedLinkClientLike

Newest = Mapping[str, datetime]


class Waited:
    """Time that has passed, on a clock that may jump or sleep.

    Between two questions never less than nothing, and never more than `SILENT_AFTER_S`: a server
    that sends nothing for that long has lost the connection anyway.
    """

    def __init__(self, clock: Clock) -> None:
        self._clock = clock
        self.again()

    def again(self) -> None:
        self._seconds, self._last = 0.0, self._clock.now()

    def seconds(self) -> float:
        now = self._clock.now()
        self._seconds += min(max((now - self._last).total_seconds(), 0.0), SILENT_AFTER_S)
        self._last = now
        return self._seconds


class _LookIsOverError(Exception):
    """Raised inside a callback to leave the client."""


class Look:
    """One connection to one server. `over`, `proven` and `why` may be read from another thread."""

    def __init__(
        self,
        server: str,
        sncls: Sequence[Sncl],
        factory: Callable[[str], SeedLinkClientLike],
        clock: Clock,
        silent: Sequence[str] = (),
    ) -> None:
        self.server = server
        self._silent = tuple(silent)
        self.over = False
        self.proven = False
        self.why = "has not answered yet"
        self._sncls = list(sncls)
        self._factory = factory
        self._clock = clock
        self._client: SeedLinkClientLike | None = None
        self._stopped = False

    def run(self, in_use: Callable[[], Newest]) -> None:
        """Listen, judge, and hang up. `in_use` gives the newest sample of each stream that the
        feed has. Raises nothing."""
        before = dict(in_use())
        newest: dict[str, datetime] = {}
        wanted = {sncl.key for sncl in self._sncls}
        try:
            client = self._client = self._factory(self.server)
            for sncl in self._sncls:
                client.select_stream(sncl.network, sncl.station, sncl.location + sncl.channel)
            client.go_on({}, {})
            waited = Waited(self._clock)

            def judge() -> None:
                if self._stopped:
                    raise _LookIsOverError
                if waited.seconds() >= PROVEN_S:
                    self.why = compare(before, in_use(), newest)
                    if not self.why and self._silent:
                        fresh = self._clock.now() - timedelta(seconds=OLD_AFTER_S)
                        if not any(newest.get(key, fresh) > fresh for key in self._silent):
                            self.why = f"does not send {', '.join(self._silent)} either"
                    self.proven = not self.why
                    raise _LookIsOverError

            def take(trace: Trace) -> None:
                key = sncl_of(trace).key
                end = trace.stats.endtime.datetime.replace(tzinfo=UTC)
                if key in wanted and end <= self._clock.now() + timedelta(seconds=AHEAD_S):
                    newest[key] = max(end, newest.get(key, end))
                judge()

            client.on_bytes, client.on_data = judge, take
            client.run()
            self.why = "ended the stream"
        except _LookIsOverError:
            pass
        except Exception as exc:  # whatever it is, the feed stays where it is
            self.why = f"is no better: {exc}"
        finally:
            self._hang_up()
            self.over = True

    def stop(self) -> None:
        self._stopped = True
        self._hang_up()

    def _hang_up(self) -> None:
        client, self._client = self._client, None
        if client is not None:
            with contextlib.suppress(Exception):
                client.close()


def compare(before: Newest, now: Newest, look: Newest) -> str:
    """Why the server that was looked at is no better, or nothing if it is good."""
    sent = {key: end for key, end in now.items() if key not in before or end > before[key]}
    missing = sorted(sent.keys() - look.keys())
    if missing:
        return f"does not send {', '.join(missing)}"
    lag = timedelta(seconds=PROVEN_LAG_S)
    late = sorted(key for key, end in sent.items() if end - look[key] > lag)
    if late:
        return f"is more than {PROVEN_LAG_S:g} s behind with {', '.join(late)}"
    if not any(key not in now or end > now[key] - lag for key, end in look.items()):
        return "sends nothing new"
    return ""
