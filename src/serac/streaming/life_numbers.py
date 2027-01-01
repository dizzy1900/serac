"""Every number that decides when a link of the chain counts as dead, deaf or late.

**All of them are guesses of an AI agent. None was measured, and no person has reviewed them.** Too
short, and people learn to ignore the word "blind"; too long, and a dead chain looks alive for
longer. Times are in seconds. What the feed itself waits for is in
`serac/adapters/seismic/feed_numbers.py`.
"""

SIGN_EVERY_S = 10.0
"""Between two signs of life of one link."""
GONE_S = 60.0
"""No new sign of a link for this long: it counts as dead. Six signs, so that a stage may work on
one message for a while. Also the longest that somebody may look away and still say what was."""
CLOCKS_APART_S = 60.0
"""A sign that is dated further than this from the clock of the one who reads it, or a sample that
is dated further in the future: a clock is wrong, and nothing can be said."""
SIGNAL_OLD_S = 300.0
"""The newest sample that the detector has of a stream may be this old. A slide is past by then. The
slowest main stream in four hours of live reception sent its records much closer together, but
streams with one sample a second take longer and will always count as blind."""
UNBROKEN_S = 60.0
"""A stream counts as heard only if the detector has this much of it without a hole. The stub looks
at nothing shorter, and begins anew after each hole."""
LATE_S = 30.0
"""For so long a detection may wait for the alert stage. Its own new tries take 15 s."""
LOSS_TOLD_S = 3600.0
"""For so long after a link lost a message the chain is called partly blind."""
STARTS_S = 600.0
STARTS = 3
"""A link that started more often than this within `STARTS_S` is failing again and again."""
LOOK_EVERY_S = 1.0
"""Between two looks of `serac stream chain-status`."""
BUS_ANSWER_S = 5.0
"""For one answer of the bus to that command."""
GOOD_FOR_S = 30.0
"""An answer about the chain holds for so long. Afterwards it has to be shown as unknown."""
