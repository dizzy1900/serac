# Silence is not safety

Design of 1 January 2027, written by an AI agent (Claude) before the code, and brought in line with it afterwards. No person has reviewed design or code. **Nothing here shows that the chain is reliable or on time, and no real seismic server was asked.**

**What must never happen: a chain with a dead link that looks healthy.** "No alert" may only be read as "somebody is listening and sees nothing" if that was shown a moment ago. Otherwise it has to be said that nobody is listening.

**What it does not say.** "Listening" means that the detector has the last minute or more of every expected stream without a hole, and that the alert stage could make a message. The detector is a stub: it would miss most slides and cries wolf. A chain that listens is not a valley that is safe.

## Every link, and how it can be dead while the rest looks well

"Today" is before this change. "Then" is the design. The times are guesses, and come from one file (see below).

| Link | Dead, slow or blind | Who notices today, and when | What is shown then |
|---|---|---|---|
| Station | silent, or its clock is wrong | `feed-status`, after 1 hour, if somebody asks on that computer | partly blind, with its name, after 5 minutes |
| Station | sends one value for ever, because the sensor is unplugged | nobody | as if it sent nothing |
| Station, line | sends only a part of its signal | `feed-status`, if half an hour of an hour is missing | partly blind until the detector has a minute without a hole |
| Line, server | away, or sends only old signal | `feed-status`, after 5 to 30 minutes | nobody is listening, after 5 minutes |
| Feed | crashed, hangs, waits for disk | `feed-status`, after 90 s. On the bus: nobody | nobody, after 1 minute; at once if it could say that it stops |
| Feed | asked for fewer stations than people believe | nobody | partly blind: the reader has to say which stations it expects |
| Bus | away, full, refuses | the feed and the stages stop | nobody, at once |
| Bus | crashed and came back without its last records | **nobody, never** (gap 277) | the feed asks for them again or counts them; a reader begins anew |
| Bus | one topic is emptied, with a detection or an alert in it | **nobody, never** | partly blind for 1 hour: each stage says what it wrote last, and the reader asks the bus for it |
| Detector stage | not started, crashed, hangs | **nobody, never** | nobody, after 1 minute |
| Detector stage | runs, but fails on each record, or lags behind | its log | nobody, or partly blind: what counts is the newest signal that the *detector* has taken |
| Detector stage | a second one, or a replay on the same bus, takes a part of the records away | **nobody, never** | as for a stream with holes |
| Detector, alert stage | dies soon after each start | nobody | partly blind after more than three starts in ten minutes; nobody is listening if it never lives for long enough |
| Detector | takes the signal and recognises nothing | nobody. It is a stub | **not seen.** Every answer says so |
| Alert stage | not started, crashed, hangs | **nobody, never**: it has nothing to do for days | nobody, after 1 minute |
| Alert stage | runs, but could not make a message: the schema file is gone, the code fails | nobody, until the first detection | nobody: with each sign it makes a made-up message, checks it and throws it away |
| Alert stage | a detection waits, or was given up | its log | nobody while it waits for more than 30 s; partly blind for 1 hour after one was lost |
| Clocks | one jumps, or two disagree | partly | nobody, until they agree within a minute |
| Reader | its own picture is frozen | nobody | every answer carries the time until which it holds |
| Way from the bus to people | not built | nobody | **not seen** |

## How others do it

| System | What it does | Taken over here |
|---|---|---|
| Earthworm, used by many seismic networks | Each module puts heartbeats on the same ring as its data. `statmgr` watches them and reports one that stops. By default it sees one ring only, so modules on others go unwatched unless told. `statmgr` in turn sends a heartbeat to the pager system, which reports *its* silence ([overview](https://folkworm.ceri.memphis.edu/ew-doc/ovr/statmgr_ovr.html), [commands](https://folkworm.ceri.memphis.edu/ew-doc/cmd/statmgr_cmd.html)) | signs on the same bus as the data; absence is the alarm; an answer expires, so that a dead watcher shows, too |
| ShakeAlert, USA | Partners are told to check their connection by a stream of heartbeats ([guide, 2025](https://www.shakealert.org/wp-content/uploads/2025/03/ShakeAlert_TE_Start-up_Guide_March-2025.pdf)). The display has a light: green, yellow for "only partially operational" or a clock problem, red or grey for no connection ([guide, 2024](https://www.shakealert.org/wp-content/uploads/2024/01/EEWDisplay_OperationsGuide_V2-8-0_-202401-mvcf1.pdf), pages 19 and 20) | three states, a wrong clock is not green |
| ShakeAlert, one event | One of the closest stations "was not operational at the time of the earthquake" in a case with wrong public alerts ([Lux et al. 2024](https://doi.org/10.1785/0120230259)). The paper does not say that this alone caused them | name the stations that are missing |
| Japan, 11 March 2011 | After the main shock contact with all of the agency's seismographs in three prefectures was lost, "which severely hindered" early warning there ([JMA report, abstract](https://www.jma.go.jp/jma/kishou/books/gizyutu/133/ABSTE.pdf)) | the event itself can blind the system, so the age of the last news has to be short |
| Tsunami centres, USA | Tests to all main recipients at least every quarter, and the results are written down. If one centre is disabled the other issues for it, also unasked when contact is lost and a time limit has passed ([NWS 10-701](https://www.weather.gov/media/directives/010_pdfs/pd01007001curr.pdf), 1.3 and 2.6) | silence has a time limit. serac has no second centre |
| Pacific centre, January to March 2026 | After a flood and a fire the centre was down. The national authorities were told that it was, who stood in, and when it was back ([slides](https://oceanexpert.net/downloadFile/61942)) | tell the authorities, not the public: see ADR-0044 |
| Japan, drills | In the drill of 2009 some took the drill message for real, and in 2010 some receivers could not take a real warning while the drill ran. So a flag was put into the header ([technical note 357, 2012, in Japanese](https://www.data.jma.go.jp/suishin/jyouhou/pdf/357.pdf)) | **a sign of life is not an alert, not even a test one** |
| CAP 1.2, the format | `status` can be `System`, "for messages that support alert network internal functions", and `Test`, "all recipients disregard" ([section 3.2.1](https://docs.oasis-open.org/emergency/cap/v1.2/CAP-v1.2.html)) | not used: a program that does not look at `status` would show it as an alert |

These pages were opened on 1 January 2027 and searched for these passages, not read whole. The DOI was resolved through Crossref that day. Not found: how long these systems wait before they call a link dead, and a study of what people do when told that a warning system is down.

## Design

**1. A sign of life,** a message of its own (`sign-of-life.v0.json`) on a topic of its own (`serac.life`), every 10 seconds, from the feed, the detector stage and the alert stage. It says: which link, which run of the program, a running number, when; for each stream the newest sample it has *taken* and for how long that has not moved on, counted by a clock that cannot jump; since when that stream has come without a hole; when it last lost a message; which message it wrote last; what is wrong with it; and whether it is ending.
- A stage speaks from the loop that does its work, never from a thread beside it. A stage that hangs is silent.
- The feed speaks from a thread, because its loop may rightly wait two minutes for a server. If that loop hangs, its streams do not move on, and that shows.
- Replays and made-up signal do not count as having heard a station. Neither does a record in which every sample is the same, or one from the future.

**2. The state of the chain is worked out by whoever asks,** and never put on the bus: a program that did that would be one more link that can die. There are three states, and nothing else:

| State | When |
|---|---|
| **listening** | each link gave a *new* sign *while the asker was watching*, and not its first, no link reports trouble, the alert stage has nothing waiting, and the detector has fresh signal of every expected stream, at least a minute of it without a hole |
| **partly blind** | the same, but some streams are missing (they and their valleys are named), or a message was lost within the last hour, or a link starts again and again |
| **nobody is listening** | everything else: also "not yet seen", "the bus does not answer" and "the clocks disagree" |

The asker has to name the streams it expects. There is no default, because a feed that was started with one station of twelve would look whole. Old signs on the bus tell when a link was last heard; they never count as life.

**3. `serac stream chain-status`** watches until each link has spoken, at most a minute. Exit code 0: listening. 3: partly blind. 4: nobody is listening. Anything else is bad, too. `--json` prints a `chain-state.v0.json`, for programs that are not written in Python.

**4. A reader for consumers** gives one of three answers: *alerts*, *quiet since T, heard up to U*, or *cannot say, because*. "Quiet" needs a chain that listened all the time since T, asked at least once a minute, no hole in the signal since T, and no alert in force. An alert is handed on whatever the state is.

**5. Gap 277.** The port is asked which of some messages the bus no longer holds, though it did not trim them. The feed keeps the bus's number of each record. It asks at each start, after each break and every 10 seconds while records come. What was lost is forgotten as "handed over", so the next connection asks the server for it again; what no server has, what came late or with a wrong date, and what belongs to a stream that is no longer wanted is counted as a gap. Messages may come twice. Each new loss within an hour doubles the pause before the server is asked.

**6. What does not change:** the detector, the old contracts, and the rule that a status is never an alert.

## The numbers

Every waiting time is a guess of an AI agent. They stand in one file, `src/serac/streaming/life_numbers.py`; what the feed itself waits for, also between two questions to the bus, is in `src/serac/adapters/seismic/feed_numbers.py`, as before. Too short, and people learn to ignore it; too long, and a dead chain looks alive for longer.

## What an attack on it found

On the same day a fresh AI agent, given this design and the code only, tried to build a chain that is dead and looks healthy. It found eight ways, and four other faults in the feed and in the counting. The worst: only the newest sample counted, so that two detectors that shared the signal, or a stream of which 96 % was missing, looked whole. Seven of the eight are mended, and so are the four, though a bus that empties itself again and again is now only filled more slowly. Each mend has a test that fails without it, and the agent's scripts were run again afterwards. The eighth way is the third point below.

## What an attack on the restarts and the trial found

Later on 1 January 2027 a fresh AI agent, which had not written the code, was given the change and tried to break it, with made-up signal and a made-up bus. It reported eleven faults:

| Fault | Now |
|---|---|
| A record that had been given up killed every later start of the detector | mended: it is not read back, and no record can end the reading |
| A bus that refused an alert but took signs of life had it given up after five starts | mended: the stage waits and says so |
| 5,000 records over all streams were too few after a burst of late ones | ten times as many are read back; a limit stays (gap 301) |
| A long record that was on the bus twice gave one alert twice | mended in the alert stage; the detector stub makes one detection since ADR-0056 (proposed) |
| One record dated in the future blinded rule 5 of the trial | mended |
| The trial passed with deaths that it had not made, and with alerts that had no detection or could not be read | mended: rules 7 and 9 |
| A used Redis falsified the trial's evidence | the trial refuses a bus that is not empty |
| The trial passed over messages when the bus failed while it read | mended |
| One slow `feed-status` ended the trial | mended |
| A trial that was killed left all its programs running | mended: its supervisors end with it |
| The script of the trial did not exist yet | it does, `scripts/chain_trial.sh` |

It also read two things in the service files: the answer for the chain was out of date half the time, because it was asked once a minute and holds for 30 seconds (now every 20), and the installation left out the extra that the alert stage needs (added). It found no way to make a dead stage look alive beyond the minute described above. The mends have tests; the agent's own scripts were not run again.

## What stays unseen

- A detector that takes signal and recognises nothing; whether enough stations are heard to decide at all.
- The way from the bus to people: none is built.
- A detector or alert stage that may not write its messages is seen only from the first message that it has to write. Until then it looks well.
- An alert that is written and lost again before the next sign, so for up to ten seconds; and a loss that was told only by a program that has ended, once its signs have left the bus, after about an hour.
- On a Redis older than version 7, what was trimmed before a stage read it.
- A link dies and is still shown as alive for up to a minute, and an answer may be shown for half a minute more.
- A link that lies in every respect. A sign is believed if it does not contradict the clock, the bus and the other links.
- Who has to be told that the system is blind, and how: proposed in ADR-0044, and for people to decide.

## How to use it

```bash
serac stream supervise --stream NK.KKN..BHZ --stream IO.EVN..HHZ --state FILE   # the feed
serac stream supervise-stage detector --run-dir DIR                             # a stub
serac stream supervise-stage cap --run-dir DIR                                  # test messages only
serac stream chain-status --valley "upper=NK.KKN..BHZ" --valley "lower=NK.KKN..BHZ,IO.EVN..HHZ"
```

Since later on 1 January 2027 the two stages are started again when they die or hang (`supervise-stage`, ADR-0049, proposed), and there are service files for them and for a timer that asks for the chain; none was ever installed. `--write FILE` keeps the answer of `chain-status` in a file, which holds only until its `good_until_utc`. How the whole chain is tried: [`CHAIN_TRIAL.md`](CHAIN_TRIAL.md). In Python, `serac.streaming.chain.AlertReader` is the reader of point 4; `quiet_since` raises unless quiet was seen.
