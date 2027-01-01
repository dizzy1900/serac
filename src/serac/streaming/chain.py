"""Whether the chain from the stations to the alert listens, and a reader that will not guess.

`ChainWatch` looks at the bus again and again and works out one of three states (docs/SILENCE.md).
**Whatever it has not seen itself counts as bad.** So at the first look nobody is listening: a sign
counts only if it came while this object was watching, which no clock that jumps can imitate.

`AlertReader` is for whoever hands alerts on. It says "quiet" only for a time through which the
chain listened as a whole, and raises if it is asked to say so otherwise.

Neither writes anything on the bus or belongs to a consumer group, so neither takes a message away
from anybody.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from pydantic import BaseModel

from serac.domain import topics
from serac.domain.cap import CAPMessage
from serac.domain.codec import CodecError
from serac.domain.envelope import Envelope
from serac.domain.life import (
    LINKS,
    BlindStream,
    BlindValley,
    ChainCondition,
    ChainState,
    Link,
    LinkState,
    SignOfLife,
)
from serac.domain.seismic import Sncl
from serac.errors import SeracError
from serac.ports.bus import BusError, MessageBus, Stored
from serac.streaming.life_numbers import (
    CLOCKS_APART_S,
    GONE_S,
    GOOD_FOR_S,
    LATE_S,
    LOSS_TOLD_S,
    SIGN_EVERY_S,
    SIGNAL_OLD_S,
    STARTS,
    STARTS_S,
    UNBROKEN_S,
)

CAP_GROUP = "cap"
WRITES: Mapping[Link, str] = {"detector": topics.DETECTIONS, "cap": topics.ALERTS}
"""The feed asks for itself whether the bus still has what it wrote."""
PAGE = 1000


class NotQuietError(SeracError):
    """Somebody asked since when it is quiet, and that cannot be said."""


@dataclass(frozen=True)
class Plan:
    """What the chain is expected to hear. Without it a feed of one station would look whole."""

    streams: tuple[str, ...]
    valleys: Mapping[str, tuple[str, ...]] = field(default_factory=dict)

    @classmethod
    def of(
        cls, streams: Sequence[str] = (), valleys: Mapping[str, Sequence[str]] | None = None
    ) -> Plan:
        """The streams of the valleys are expected without being named again."""
        named = {name: tuple(dict.fromkeys(keys)) for name, keys in (valleys or {}).items()}
        for name, keys in named.items():
            if not name.strip() or not keys:
                raise ValueError("a valley needs a name and at least one stream")
        wanted = dict.fromkeys([*streams, *(key for keys in named.values() for key in keys)])
        if not wanted:
            raise ValueError("name at least one stream that the chain is expected to hear")
        for key in wanted:
            Sncl.from_key(key)
        return cls(tuple(wanted), named)


@dataclass
class _Heard:
    """The newest sign of one run of one link."""

    sign: SignOfLife
    at: float | None
    """When it came, by the watcher's steady clock. None if it lay on the bus before."""
    began: datetime
    """About when the run started, by its own clock."""


def looked_away(before: tuple[float, datetime], after: tuple[float, datetime]) -> bool:
    """Whether the watcher stood still between two looks, each a steady time and a clock time. The
    steady clock stops while a computer sleeps; then the other one shows it. So does a clock that
    was set."""
    steady = after[0] - before[0]
    wall = (after[1] - before[1]).total_seconds()
    return not 0 <= steady <= GONE_S or abs(wall - steady) > CLOCKS_APART_S


class ChainWatch:
    """Keep one of these and call `look` at least once a minute."""

    def __init__(
        self,
        bus: MessageBus,
        plan: Plan,
        *,
        now: Callable[[], datetime] = lambda: datetime.now(tz=UTC),
        steady: Callable[[], float] = time.monotonic,
    ) -> None:
        self._bus = bus
        self._plan = plan
        self._now = now
        self._steady = steady
        self._gone: dict[str, float] = {}
        """What a link wrote and the bus no longer has, and when that was found."""
        self._forget()

    def _forget(self) -> None:
        """Begin anew: nothing seen so far proves anything any more."""
        self._runs: dict[tuple[Link, str], _Heard] = {}
        self._last_id: str | None = None
        self._begun = False
        self._looked: tuple[float, datetime] | None = None
        self._caught_up: float | None = None

    def look(self) -> ChainState:
        """What can be said now. Never raises for a bus that fails: then nobody is listening."""
        steady, now = self._steady(), self._now()
        if self._looked is not None and looked_away(self._looked, (steady, now)):
            self._forget()  # what came meanwhile proves nothing
        try:
            self._read_signs()
            waiting = self._bus.unfinished(topics.DETECTIONS, CAP_GROUP)
            self._ask_for_outputs(steady, now)
        except (BusError, CodecError) as exc:
            self._forget()
            return self._state([f"the bus does not answer: {exc}"], {})
        self._looked = (steady, now)
        if waiting == 0:
            self._caught_up = steady
        return self._work_out(steady, waiting)

    def _read_signs(self) -> None:
        if self._last_id is not None and self._bus.missing(topics.LIFE, [self._last_id]):
            self._forget()  # the bus was emptied, or came back without its last messages
        while True:
            page = self._bus.read_after(topics.LIFE, self._last_id, count=PAGE)
            # Taken after reading, so that no sign is thought to be younger than it is by a page.
            at = self._steady() if self._begun else None
            for stored in page:
                self._last_id = stored.message_id
                self._keep(stored, at)
            if len(page) < PAGE:
                break
        self._begun = True

    def _ask_for_outputs(self, steady: float, now: datetime) -> None:
        """A topic that was emptied takes a detection or an alert with it, and tells nobody."""
        for (link, _), heard in self._runs.items():
            number, topic = heard.sign.last_output_id, WRITES.get(link)
            old = (now - heard.sign.said_at_utc).total_seconds() > LOSS_TOLD_S
            if number is None or topic is None or old:
                continue
            if f"{topic} {number}" not in self._gone and self._bus.missing(topic, [number]):
                self._gone[f"{topic} {number}"] = steady
        self._gone = {n: at for n, at in self._gone.items() if steady - at <= LOSS_TOLD_S}

    def _keep(self, stored: Stored, at: float | None) -> None:
        if stored.envelope is None or stored.envelope.replay_run_id is not None:
            return
        sign = stored.envelope.payload
        if not isinstance(sign, SignOfLife):
            return
        key = (sign.link, sign.run_id)
        known = self._runs.pop(key, None)
        if known is not None and sign.number <= known.sign.number:
            self._runs[key] = known  # said again, or an old one
            return
        before = timedelta(seconds=SIGN_EVERY_S * (sign.number - 1))
        began = known.began if known is not None else sign.said_at_utc - before
        self._runs[key] = _Heard(sign, at, began)  # the newest comes last
        if len(self._runs) > PAGE:
            self._runs.pop(next(iter(self._runs)))

    # ------------------------------------------------------------ working it out

    def _not_alive(self, heard: _Heard, steady: float, now: datetime) -> str:
        """Why this run does not count as alive, or nothing."""
        sign = heard.sign
        said = f"{sign.said_at_utc:%Y-%m-%dT%H:%M:%SZ}"
        if sign.ending:
            return f"it stopped at {said}"
        if heard.at is None:
            return f"no new sign was seen yet; the last one is from {said}"
        if sign.number < 2:
            return f"it has only just started, at {said}"
        if steady - heard.at > GONE_S:
            return f"no sign of life since {said}"
        apart = (now - sign.said_at_utc).total_seconds()
        if not -CLOCKS_APART_S <= apart <= GONE_S + CLOCKS_APART_S:
            return f"its clock and this one disagree: its sign is dated {said}"
        if sign.trouble is not None:
            return f"it runs, but: {sign.trouble}"
        return ""

    def _deaf_to(self, heard: _Heard, steady: float, now: datetime) -> list[BlindStream]:
        """The expected streams of which this run of the detector has no fresh signal, and why."""
        found = (self._blind(heard, stream, steady, now) for stream in self._plan.streams)
        return [blind for blind in found if blind is not None]

    def _blind(
        self, heard: _Heard, stream: str, steady: float, now: datetime
    ) -> BlindStream | None:
        taken = next((s for s in heard.sign.streams if s.stream == stream), None)
        if taken is None or taken.newest_sample_utc is None:
            return BlindStream(
                stream=stream, newest_sample_utc=None, why="the detector never had any signal of it"
            )
        newest = taken.newest_sample_utc
        since_sign = 0.0 if heard.at is None else max(0.0, steady - heard.at)
        still = taken.unchanged_s + since_sign
        age = (now - newest).total_seconds()
        if age < -CLOCKS_APART_S:
            why = "its newest sample is dated in the future: a clock is wrong"
        elif max(age, still) > SIGNAL_OLD_S:
            why = f"no fresh signal of it for {max(age, still):.0f} s"
        elif taken.unbroken_since_utc is None:
            why = "the last of it did not fit on, was flat or was dated in the future"
        elif (whole := (newest - taken.unbroken_since_utc).total_seconds()) < UNBROKEN_S:
            why = f"the detector has only {whole:.0f} s of it without a hole"
        else:
            return None
        return BlindStream(stream=stream, newest_sample_utc=newest, why=why)

    def _work_out(self, steady: float, waiting: int | None) -> ChainState:
        now = self._now()
        alive: dict[Link, list[_Heard]] = {link: [] for link in LINKS}
        links: dict[Link, LinkState] = {}
        for link in LINKS:
            why, last = "it never gave a sign of life", None
            for (owner, _), heard in self._runs.items():  # the newest sign comes last
                if owner != link:
                    continue
                last = heard.sign
                why = self._not_alive(heard, steady, now)
                if not why:
                    alive[link].append(heard)
            good = bool(alive[link])
            if good:
                last, why = alive[link][-1].sign, ""
            if link == "cap" and good:
                why = self._late(steady, waiting)
                good = not why
            links[link] = LinkState(
                link=link,
                alive=good,
                why=why,
                last_sign_utc=last.said_at_utc if last else None,
                last_input_at_utc=last.last_input_at_utc if last else None,
            )
        dead = [f"{name}: {state.why}" for name, state in links.items() if not state.alive]
        if dead:
            return self._state(dead, links)
        # Of several detectors the one that hears most counts, alone: one cannot use what another
        # one has. If two share the signal, each has holes. Of equals the one that spoke last.
        blind, best = min(
            ((self._deaf_to(heard, steady, now), heard) for heard in reversed(alive["detector"])),
            key=lambda found: len(found[0]),
        )
        losses = [
            f"{link} lost a message at {lost:%Y-%m-%dT%H:%M:%SZ}"
            for link in LINKS
            for (owner, _), heard in self._runs.items()
            if owner == link
            and (lost := heard.sign.last_loss_at_utc) is not None
            and (now - lost).total_seconds() <= LOSS_TOLD_S
        ]
        losses += [f"the bus has lost a message that it had: {number}" for number in self._gone]
        for link in LINKS:
            starts = sum(
                owner == link and (now - heard.began).total_seconds() <= STARTS_S
                for (owner, _), heard in self._runs.items()
            )
            if starts > STARTS:
                losses.append(f"{link} started {starts} times within {STARTS_S / 60:.0f} minutes")
        heard_of = [taken for taken in best.sign.streams if taken.stream in self._plan.streams]
        newest = [t.newest_sample_utc for t in heard_of if t.newest_sample_utc is not None]
        since = [t.unbroken_since_utc for t in heard_of if t.unbroken_since_utc is not None]
        return self._state(
            losses, links, blind, min(newest, default=None), max(since, default=None)
        )

    def _late(self, steady: float, waiting: int | None) -> str:
        if waiting is None:
            return "nobody reads the detections"
        if self._caught_up is None:
            return "detections wait for it, and it was not yet seen to finish them"
        if steady - self._caught_up > LATE_S:
            return f"detections have waited for it for {steady - self._caught_up:.0f} s"
        return ""

    def _state(
        self,
        why: list[str],
        links: Mapping[Link, LinkState],
        blind: Sequence[BlindStream] | None = None,
        heard_until: datetime | None = None,
        unbroken_since: datetime | None = None,
    ) -> ChainState:
        """`blind` is None if it was not even asked, because a link is dead."""
        missing = set(self._plan.streams) if blind is None else {b.stream for b in blind}
        if blind is None or len(missing) == len(self._plan.streams):
            condition = ChainCondition.nobody_is_listening
        elif missing or why:
            condition = ChainCondition.partly_blind
        else:
            condition = ChainCondition.listening
        now = self._now()
        unknown = "not seen yet"
        return ChainState(
            condition=condition,
            why=[*why, *(f"{b.stream}: {b.why}" for b in blind or ())],
            worked_out_at_utc=now,
            good_until_utc=now + timedelta(seconds=GOOD_FOR_S),
            links=[
                links.get(link)
                or LinkState(
                    link=link, alive=False, why=unknown, last_sign_utc=None, last_input_at_utc=None
                )
                for link in LINKS
            ],
            blind_streams=list(blind or ())
            if blind is not None
            else [
                BlindStream(stream=s, newest_sample_utc=None, why="nobody is listening")
                for s in self._plan.streams
            ],
            blind_valleys=[
                BlindValley(valley=name, missing=lost, expected=len(keys))
                for name, keys in self._plan.valleys.items()
                if (lost := [key for key in keys if key in missing])
            ],
            heard_until_utc=None if missing else heard_until,
            unbroken_since_utc=None if missing else unbroken_since,
        )


@dataclass(frozen=True)
class Answer:
    """What may be told. Ask `quiet_since` and nothing else whether it is quiet."""

    new_alerts: tuple[Envelope[BaseModel], ...]
    """Messages that this reader had not given before, whatever the chain is like. Nobody has to
    wait for a healthy chain to hear an alert. After a crash of the bus some may come again."""
    chain: ChainState
    why_not_quiet: tuple[str, ...]
    _quiet_since: datetime | None

    @property
    def quiet_since(self) -> datetime:
        """Since when the whole chain has listened without an alert. It holds until
        `chain.good_until_utc`, and for signal up to `chain.heard_until_utc`. Raises
        `NotQuietError` if that cannot be said. **Quiet does not mean safe:** see
        `chain.caution`."""
        if self._quiet_since is None:
            raise NotQuietError("; ".join(self.why_not_quiet))
        return self._quiet_since


class AlertReader:
    """Alerts from the bus, and "quiet" only when that was seen. Call `ask` at least once a
    minute: what was while nobody asked is not known."""

    def __init__(
        self,
        bus: MessageBus,
        plan: Plan,
        *,
        now: Callable[[], datetime] = lambda: datetime.now(tz=UTC),
        steady: Callable[[], float] = time.monotonic,
    ) -> None:
        self._bus = bus
        self._now = now
        self._watch = ChainWatch(bus, plan, now=now, steady=steady)
        self._last_id: str | None = None
        self._whole_since: datetime | None = None
        self._in_force: dict[str, datetime | None] = {}
        """Alerts and when each expires; None for one that never does, or cannot be read."""

    def ask(self) -> Answer:
        chain = self._watch.look()  # says "nobody" if this reader looked away for too long
        why = list(chain.why)
        alerts: list[Envelope[BaseModel]] = []
        try:
            # In this order: a detection is acknowledged only after its alert is on the bus.
            waiting = self._bus.unfinished(topics.DETECTIONS, CAP_GROUP)
            if self._last_id is not None and self._bus.missing(topics.ALERTS, [self._last_id]):
                self._whole_since, self._last_id = None, None
                why.append("the bus has lost alerts that it had; all it holds are given again")
            alerts = self._new_alerts()
        except (BusError, CodecError) as exc:
            waiting = None
            why.append(f"the alerts cannot be read: {exc}")
        now = self._now()
        if chain.condition is not ChainCondition.listening:
            self._whole_since = None
        elif self._whole_since is None or self._whole_since > now:
            self._whole_since = now
        if waiting != 0:
            why.append("a detection is not yet turned into an alert")
        self._in_force = {i: end for i, end in self._in_force.items() if end is None or end > now}
        why += [f"alert {name} is in force" for name in self._in_force]
        if chain.condition is not ChainCondition.listening or why:
            return Answer(tuple(alerts), chain, tuple(why) or ("the chain is not whole",), None)
        # A hole may have come and gone between two looks.
        since = max(filter(None, (self._whole_since, chain.unbroken_since_utc)), default=None)
        return Answer(tuple(alerts), chain, (), since)

    def _new_alerts(self) -> list[Envelope[BaseModel]]:
        found: list[Envelope[BaseModel]] = []
        while True:
            page = self._bus.read_after(topics.ALERTS, self._last_id, count=PAGE)
            for stored in page:
                self._last_id = stored.message_id
                message = stored.envelope.payload if stored.envelope else None
                if stored.envelope is not None:
                    found.append(stored.envelope)
                if isinstance(message, CAPMessage):
                    ends = [info.expires for info in message.info]
                    known = [end for end in ends if end is not None]
                    end = max(known) if known and len(known) == len(ends) else None
                    self._in_force[message.identifier] = end
                else:  # an alert that cannot be read is still one
                    self._in_force[f"{stored.message_id}, unreadable"] = None
            if len(page) < PAGE:
                return found
