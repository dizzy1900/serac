"""Every number that decides when the live feed waits, gives up, turns away or is called bad.

**They are guesses of an AI agent, unless the line says where they were measured.** No person has
reviewed them, and none is a measured optimum. Times are in seconds.
"""

# ---------------------------------------------------------------- a connection
CONNECT_TIMEOUT_S = 10.0
ANSWER_S = 30.0
"""For one answer of the server while it is greeted and asked for the stations."""
ASKING_S = 180.0
"""For asking for all stations. Else a slow server holds the feed until it looks like a hang."""
SILENT_AFTER_S = 120.0
"""Not a byte for this long: the connection is lost. ObsPy's own limit, which the four hours of
docs/LIVE_RECEPTION.md ran with."""
NOTHING_NEW_S = 900.0
"""Bytes, but no record that goes further than the last one and is younger than `OLD_AFTER_S`. Then
the feed turns to the next server. The longest gap between two records of the slowest stream in the
four hours was 720 s. The time doubles, up to `LONGEST_LOOK_S`, until fresh signal comes."""
BAD_PACKETS = 10
"""So many packets in a row that are no records: the server sends garbage."""
FIRST_PAUSE_S = 5.0
LONGEST_PAUSE_S = 300.0
"""A dead server is asked about 50 times in 3 h 25 min; on 2026-12-31 it was 572 times."""
STEADY_S = 120.0
"""Else a server that sends a little and hangs up would be asked every few seconds, for ever."""
TRIES_PER_SERVER = 2
"""The first new try heals a connection that broke by chance, the second failure is the server's."""

# ---------------------------------------------------------------- the way back to a better server
FIRST_LOOK_S = 1800.0
"""After a change of server, before the first look at a better one."""
LONGEST_LOOK_S = 21_600.0
"""The wait doubles up to this after each look that failed."""
PROVEN_S = 600.0
"""A better server has to send for this long, without a break, beside the one in use."""
PROVEN_LAG_S = 60.0
"""And no stream of it may be this much older than the same stream from the server in use."""

# ---------------------------------------------------------------- what was missed
MARGIN_S = 300.0
"""Asked for again before the last record, for records that come out of order. The longest silence
of one station while others went on was 318 s, and then everything came late."""
LOOK_BACK_S = 3600.0
"""A stream further than this behind the newest one does not set where to go on: a dead station
would make a server send days again. The longest outage of one station in four hours was 3059 s."""
SETTLED_S = 600.0
"""Only after listening this long, over one connection or several that broke, is a server taken to
have sent what it had of the time before."""
REMEMBERED = 10_000
"""For each stream, records by which a repeated one is known: 11 hours of the shortest, 4.1 s."""
AHEAD_S = 60.0
"""Anything further in the future than this comes from a wrong clock."""

LOST_CHECK_S = 10.0
"""Between two questions to the consumer, the bus, whether it still holds what it took."""
LOST_CALM_S = 3600.0
"""So long without a loss, and the next one counts as the first. Until then each new loss doubles
the pause: a bus that loses again and again may be short of memory, and more would not help."""
LOST_CHECK_RECORDS = 5000
"""How many of the last records it is asked for after a start. More only if the oldest is gone."""

# ---------------------------------------------------------------- the state file
BEAT_S = 30.0
"""Between two signs of life. After three without one the feed counts as dead."""
TOO_OLD_S = 86_400.0
"""After more than a day, what was missed is a matter for an archive, and asking a live server for
days of every stream would burden it."""
STUCK_S = 900.0
"""The feed's own loop turns at least once in a pause, or in `SILENT_AFTER_S`. If it has not for
this long, it hangs."""

SPARSE_S = 1800.0
"""A stream that lost more than this within an hour counts as silent."""

# ---------------------------------------------------------------- the supervisor
CHECK_S = 10.0
"""Between two looks at the feed, or at a cause that it waits for."""
NO_BEAT_S = 120.0
"""No new sign of life in the file for this long: the feed is killed and started again."""
GOOD_RUN_S = 600.0
"""A feed that ran this long was no failure in a row."""
TRIES = 40
"""Failures in a row before it gives up. With the pauses above that is about three hours."""
ENOUGH_DISK = 200_000_000
"""Bytes. The state file of 22 streams takes some 20 MB, and its log as much again."""
CLOCK_WAIT_S = 3600.0
"""For a clock that is behind the state file to be put right. Then the feed listens anyway."""
STOP_AGAIN_S = 3.0
"""Until a feed that was told to stop, and did not begin to, is told again by itself."""
STOP_S = 20.0
"""For the feed to end in order before it is killed."""
SAY_AGAIN_S = 600.0
"""Between two lines about the same trouble."""

# ---------------------------------------------------------------- what an operator is told
QUIET_AFTER_S = 300.0
"""No new record of any stream."""
OLD_AFTER_S = 1800.0
"""Records come, but the newest sample of all streams is older than this."""
STREAM_QUIET_AFTER_S = 3600.0
"""One stream has sent nothing, or nothing newer, while others go on."""
