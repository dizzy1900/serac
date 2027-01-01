# ADR-0044 — Signs of life on the bus, and who is told that the system is blind

- Status: **Proposed.** Part 1 is built; nobody is bound to it, and no person has reviewed it. **Part 2 is a question that only people can decide, and nothing of it is built.**
- Date: 2027-01-01. Written by an AI agent. It adds to ADR-0007 (the bus), ADR-0017 (test messages) and ADR-0043 (the supervisor), and changes none of them.

## Context

The bus carried records and no signs of life, so whoever read it could not tell a quiet hour from a dead feed (gap 276). In a valley below a glacier "no alert" is heard as "no danger". The design and what other warning systems do is in `docs/SILENCE.md`.

## Part 1: what is built

1. **A sign of life is a contract of its own** (`sign-of-life.v0.json`) on a topic of its own. A new field in an old contract would have broken its readers (gap 151).
2. **The state of the chain is worked out by whoever asks** (`chain-state.v0.json`, `serac stream chain-status`). It is not put on the bus, because the program that did that could die, too.
3. **There is no good default.** What the asker has not seen itself counts as "nobody is listening". What it cannot see at all is listed in `docs/SILENCE.md`.
4. **A status is never an alert.** It is no CAP message, not even one with the status `System` or `Test`: a program that shows every CAP message would show it as a warning. In Japan's drill of 2009 some took a drill message for real.

## Part 2: whether and how people should be told

**Proposed, for the decision of the people named below:**

| Who is told | What | How |
|---|---|---|
| The operator of serac | at once, each time the chain is not "listening", and again when it is | a program of the operator asks `chain-status` every minute from another computer, and calls a person. No answer is a bad answer |
| The office that warns, if one ever uses serac | the same, within a time that it sets, in words that it has chosen: since when, which valleys, until when, and who watches instead | person to person, as the Pacific centre told the national offices in January 2026 that it was down and who stood in |
| The public | **nothing from serac, ever.** Whether people are told "the alarm is out of order", by whom and how, is for the office and the municipality to decide | a sign at a horn, a call to the hamlets: not a phone alert |

**For telling people:** somebody who relies on an alarm has to know when there is none, and then watch the river or the hour himself. `docs/VALLEY_ALARM.md` proposes that the desk phones the villages when a sensor fails.

**Against it:** a message that comes often is soon ignored, and the times in `life_numbers.py` are guesses, so nobody knows how often it would come. Some may take it for a warning and run, others the later "it works again" for an all-clear. No study of this was found. And it would make a promise that serac cannot keep: today no valley relies on it, and its detector is a stub.

**Who has to decide:**

- **The project's owner:** whether serac is ever offered to anybody who would rely on it, and until then whether part 1 is accepted.
- **The authority that may warn in that country,** and nobody in this project: whether the public is told, and in which words. In Nepal the questions of `docs/WARNING_MESSAGE.md` would go to it, and this is one more: *what do you tell people today when your own system is down?*
- **The municipality and the people who live there:** what they would do with it.

## Consequences

- Each stage writes some 9,000 small messages a day; the bus keeps the last thousand.
- A program that starts or watches the chain has to name the stations it expects.
- A tested way from the bus to people is still missing, and a regular test message through the whole chain, as the tsunami centres send, is not proposed yet: with this detector it could only test the plumbing, and it would put made-up detections on the real bus.
- The numbers are guesses (gap 284), and nothing was tried on a real feed.
