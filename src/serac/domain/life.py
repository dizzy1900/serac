"""Signs of life on the bus, and the state of the whole chain worked out from them.

**Neither is an alert, and neither says that a valley is safe.** `SignOfLife` is what each link of
the chain puts on `serac.life`. `ChainState` is what somebody who watched these signs may say, and
nobody puts it on the bus: a state that lies there is old news. The rules are in docs/SILENCE.md.

Every field that could say something good has to be given: none has a good default.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

LIFE_CONTRACT_VERSION = "0.1.0"
CHAIN_STATE_CONTRACT_VERSION = "0.1.0"

Link = Literal["feed", "detector", "cap"]
LINKS: tuple[Link, ...] = ("feed", "detector", "cap")
"""From the station to the alert. A chain without one of them is no chain."""

CAUTION = (
    "Listening is not safety: the detector is an unvalidated stub that misses slides and raises "
    "false alarms, and no way from the bus to people is watched."
)


class HeardStream(BaseModel):
    """How far one link has taken one stream."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    stream: str = Field(min_length=1, description="NET.STA.LOC.CHA")
    newest_sample_utc: AwareDatetime | None = Field(
        description="End of the newest record that this link has taken; null if none."
    )
    unchanged_s: float = Field(
        ge=0,
        description="For how long that has not moved on, by a clock that cannot be set.",
    )
    unbroken_since_utc: AwareDatetime | None = Field(
        description="For `detector`: it has taken every sample from here to the newest. Null if "
        "the last record it took did not fit on, was flat or was dated in the future; always null "
        "for `feed`."
    )


class SignOfLife(BaseModel):
    """One link says that it works, and what it last saw. Not an alert, and not an all-clear."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    contract_version: str = LIFE_CONTRACT_VERSION
    link: Link
    run_id: str = Field(min_length=1, description="New at each start of the program.")
    number: int = Field(ge=1, description="Goes up by one with each sign of a run.")
    said_at_utc: AwareDatetime
    ending: bool = Field(description="True in the last sign of a program that stops in order.")
    trouble: str | None = Field(
        description="Why this link cannot do its work though it runs; null if it knows of nothing."
    )
    last_input_at_utc: AwareDatetime | None = Field(
        description="When it last finished a message of its input. Null if never in this run: for "
        "`cap` that is usual, because detections are rare."
    )
    last_loss_at_utc: AwareDatetime | None = Field(
        description="When it last gave up a message, or found that some were gone."
    )
    last_output_id: str | None = Field(
        description="The bus's number of the last message that this run of `detector` or `cap` "
        "wrote. Who reads this can ask the bus whether it is still there."
    )
    streams: list[HeardStream] = Field(
        description="For `feed` each stream that it asks for, for `detector` each that it has "
        "taken, for `cap` none."
    )


class ChainCondition(StrEnum):
    """Whether somebody listens. There is no value for "quiet" or "safe"."""

    listening = "listening"
    partly_blind = "partly_blind"
    nobody_is_listening = "nobody_is_listening"


class LinkState(BaseModel):
    """What the one who watched knows of one link."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    link: Link
    alive: bool
    why: str = Field(description="Why it does not count as alive; empty if it does.")
    last_sign_utc: AwareDatetime | None
    last_input_at_utc: AwareDatetime | None


class BlindStream(BaseModel):
    """An expected stream of which the detector has no fresh signal."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    stream: str
    newest_sample_utc: AwareDatetime | None
    why: str


class BlindValley(BaseModel):
    """A valley of which at least one expected stream is missing."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    valley: str
    missing: list[str] = Field(min_length=1)
    expected: int = Field(ge=1)


class ChainState(BaseModel):
    """Whether the chain from the stations to the alert listens. **Not valid after `good_until_utc`:
    show it then as `nobody_is_listening`.** `listening` does not mean that a valley is safe."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    contract_version: str = CHAIN_STATE_CONTRACT_VERSION
    condition: ChainCondition
    why: list[str] = Field(description="Empty only if the condition is `listening`.")
    worked_out_at_utc: AwareDatetime
    good_until_utc: AwareDatetime
    links: list[LinkState]
    blind_streams: list[BlindStream]
    blind_valleys: list[BlindValley]
    heard_until_utc: AwareDatetime | None = Field(
        description="The detector has taken the signal of every expected stream at least up to "
        "here. Null if one is missing."
    )
    unbroken_since_utc: AwareDatetime | None = Field(
        description="It has taken that signal without a hole since then. Null if one is missing."
    )
    caution: str = CAUTION


CONTRACTS: dict[str, type[BaseModel]] = {
    "sign-of-life": SignOfLife,
    "chain-state": ChainState,
}
