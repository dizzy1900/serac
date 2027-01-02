# What must always hold at serac's two doors, and what an attack found

Everything serac computes reaches people through two doors: the CAP alert (`src/serac/alerting/`) and the avoided-loss figure (`src/serac/cascade/`).
This page lists what must always hold there. An AI agent (Claude) wrote it on 2 January 2027. **No person has reviewed it.** It prints no arrival time and no reach at Langtang.

The list was written after reading the code and committed **before any attack was run**. The results follow below it once there are any.

## The sentences

| # | What must always hold |
|---|---|
| S1 | Every place that the forecast gives is named in the alert, with what is known of it. None is left out in silence. |
| S2 | No place is ever called safe. A place that the forecast does not know is never spoken of as one the flow does not reach. |
| S3 | No alert names a time without saying what kind of time it is and in which zone, and no window is shown narrower than the forecast gives it. |
| S4 | An alert never outlives what it rests on. |
| S5 | No alert and no loss is made for an event or from a forecast that, by the clock, does not exist yet. |
| S6 | A loss is never computed from a lead time that the forecast cannot give. |
| S7 | "Undetermined" is never added up as zero, shown as zero or left out of the count, and a zero is never taken for a value that nobody knows. |
| S8 | Nothing synthetic, fictional or from a stub goes out without the word. |
| S9 | A `Test` message can never become `Actual` by input alone. |
| S10 | An `Update` or `Cancel` always names the right earlier message: one of serac's, about the same valley, and not a newer one. |
| S11 | The signature covers what a reader sees, and what serac says about a message is what the signed document says. |
| S12 | A chance is never told as a certainty, nor counted as one. |
| S13 | The order of the places changes nothing that a reader acts on, and a place given twice is refused or both are told apart. |
| S14 | No text from an input can break the document or pass for a line of serac's own. |
| S15 | A file that can be read in two ways, or that was written for a newer contract than this code knows, is refused. |
| S16 | What one door refuses because of what the forecast **is**, the other refuses too. |
| S17 | A refusal is loud: a plain reason, an exit code that is not 0, and nothing left behind that could pass for an answer. |

## What the attack found

The attacks ran on the fictional forecast of `src/serac/alerting/example.py` and on made-up ones from a seeded generator. "Before" is the code of `main` on 2 January 2027. What is refused now, and why, is in ADR-0061 (proposed).

| # | Attack | Before | Smallest input that broke it | Now |
|---|---|---|---|---|
| S1 | one of two surge windows over; places in any order; no place at all | **broken** | two surge places, sent after the window of the first: it was not named | held for the places that the forecast lists |
| S2 | every text of 160 made-up alerts searched for "safe" and `AllClear`; a place that only a surge reaches | **broken** in the loss figure | an asset at a place that the forecast lists for a surge only: "the model does not reach it" | held for what is said. **What is not said is open:** see below |
| S3 | windows at odd seconds, other zones, a change to daylight saving | **broken** | a window that ends at 30.9 min was shown to end at 30 | held |
| S4 | breach times up to 5,000,000 min; a block without an expiry; forecasts issued late | **broken** | breach time of 5,000,000 min: an alert for 3,472 days | held for dated surges. **Open** for one without a date (gap 345) |
| S5 | `sent` and `computed_utc` before the origin and before the issue | **broken** in the loss figure | `computed_utc` nine days before the origin gave a loss | held |
| S6 | lead times of 5,000 min, just over and just equal to the arrival, negative | **broken** | lead time 5,000 min for an arrival at 10 to 30 min | held |
| S7 | values and depths of zero, missing inputs in 240 made-up requests, small amounts | **broken** | replacement value 0 to 0, or depth 0 to 0 where the flow arrives: a costed loss of 0. A loss of 4,000 was printed `0.00` | held |
| S8 | synthetic records through the detector; the word taken out of the assumptions | **broken** | the synthetic replay: its alerts did not hold the word | held for the word itself, not for a lie |
| S9 | a file edited by hand | **broken** | `provenance` to `simulator` and `confidence_tier` to `high`: a public `Actual` with `Evacuate` out of the fictional forecast | held: no model may say `Actual` |
| S10 | another valley, another event, an older forecast, the same message twice, out of order, replay against live | **broken** | an update that names another valley's alert | held |
| S11 | one letter changed in 160 signed alerts; fields that differ from the XML | signature held, **sink broken** | an alert three days old under fresh fields was transmitted | held |
| S12 | a forecaster nobody knows, without any mark of v2; a chance of 0.9999999 | **broken** | `model.name` set to any word; the chance was printed as 1 | held unless the name of a known forecaster is forged (gap 251) |
| S13 | places shuffled; a surge place twice | **broken** | the same surge at one place twice, with two times | held |
| S14 | XML in names, control and invisible characters, line breaks, Nepali script | XML held, **the rest broken** | `model.name` with a line break and "ALL CLEAR" gave a line of its own | held for names and reasons; free notes go out as they are (gap 346) |
| S15 | contract 9.0.0, older contracts, one key twice | **broken** | `contract_version` 9.0.0 was read as 0.5.0 | held |
| S16 | each refusal tried at the other door | **broken** | the loss engine took what the alert refuses for its clock | held, with one exception: the design prior may be asked for losses. It has no depths and gives none, and with added depths it is refused |
| S17 | command lines with unreadable, doubled and refused files; years 1 and 9999 | **broken** | a request with an error ended in a stack trace, and did not say that the answer file beside it was old | held |

Held before as well: numbers that are not finite, a place twice in the arrivals, times that are too far away for a date, a `Cancel` of somebody else's message, a changed signature.

Of the 68 tests written for this first round, 56 fail on the code of `main`. The other 12 pass there too. Five of them look like tests of a mend and are not: the four rounds of made-up loss requests, and the one of two alerts out of order, test what already held.

## What did not change

`serac underwriting-check`, `validate contracts`, `validate stream` and `validate e2e` were run before and after. The first two print the same, letter for letter. In the other two only measured running times differ, and in `validate e2e` the identifier of a fictional test alert, which follows the version of the generator, and the fingerprint of a key that is made new each time. No stored record was rewritten.
An alert with whole minutes and centimetres, as in the seven stored examples of `tests/unit/alerting/test_texts.py`, came out byte for byte as before. Then the version number of the generator, which stands in every alert, was raised. After the second round, the two of the seven that are sent when the flow is over changed once more: they now name the places.

## What a second agent found

A fresh agent with another model (`fable`) was given the sentences, the change and the rules, and told to break what is called held above. It broke several. Each mend below has a test that failed before it.

| # | What it found | Now |
|---|---|---|
| S2, S17 | **A mend refused an honest forecast:** one that named "synthetic aperture radar" as its source was called made up, and lost its alert and its loss | mended: the radar is known, and "synthetically", `SYNTHETIC_DATA` and "fictitious" are seen as well |
| S10 | **A mend could be walked around:** a replayed forecast replaced a live detection message, and the other way round | refused |
| S16 | The design prior with depths added by hand gave a loss of millions | refused |
| S1 | Places stood only in the machine-readable part when the dam was unlikely, when every surge window was over, or when only the surge was left | named in the text |
| S13 | Two surges at one place gave two lines that read as one place with two times; two places with the same start swapped the headline with their order | each line says where its surge starts; the headline no longer follows the order. **The identifier still does** |
| S12 | The parameter for machines still gave a chance of 0.99999999 as 1 | mended |
| S3, S7 | Parameters and the severity rule were cut to fewer digits; small depths and shares were printed as zero in the loss table | mended |
| S5 | A detection dated 99 years ahead gave an alert | refused beyond two minutes, which is what serac already allows two clocks to differ |
| S14 | The place of a route in a file of texts could hold a line break; three more invisible characters and rows of spaces passed in names | refused |
| S17 | A file nested 100,000 deep ended in a stack trace; some reasons went to the output stream | refused with exit 2, and the reason goes to the error stream |

Found as well, and **left as it is**:

- **S2. "No transect reached" and "the model does not reach it" are also said when the forecast does not know the place** (gap 344). Changing it changes what the public reads and the text of the loss table.
- S4. An alert sent a minute before its forecast goes out of date lasts six more hours. The argument `expires_after` has no upper limit in Python; no command offers it.
- S8. A note with other words ("a fake", "simulated dummy"), or beside an assumption "nothing here is synthetic", is not caught. A block in a supplied language says `TEST` and not that the forecast is fictional.
- S11. A namespace declared at the root after signing, and the name of the key, are not covered by the signature. No reader of CAP shows either.
- S14. A name or a reason may hold any words in one line, also "safe"; so may `model.version`, without spaces. A route may copy a sentence of serac's.
- S15. A time given as a number is read as seconds or milliseconds by its size, and `"10"` as 10.
- S17. A refused loss leaves the answer file of an earlier run where it is, and says so. Deleting a file that the program did not write in this run seemed worse.
- A forecast a few seconds ahead of the clock that sends is refused, and tried again only in the live stage.

A scenario's lead time is refused even when the asset at that place cannot be costed. That was reported as too strict, and stays: the row of such an asset shows the lead time too.

Not tried by the second agent: the sink that sends, the detectors, the real valleys, and each mend alone.

## What the review found

The agent that reviewed this change (Claude, `opus`) tried 1,500 made-up forecasts and 400 made-up loss requests of its own. One sentence did not hold: **S1**, for a place that the forecast lists only for the surge of a dam with a chance of exactly 0. It was not named. Now it is, with a test. Nothing else broke: no window was narrower than the forecast's, no alert ended before a window it names, and the order of places and assets changed no loss.

## Left for a person

The first two are Q31 in [`OWNER_DECISIONS.md`](OWNER_DECISIONS.md).

1. **An alert does not say that the places it does not name are unknown** (gap 344). Adding a sentence to every alert is not ours to do. Proposed: *"Places that are not named here were not assessed or were not reached in the model. That does not mean that they are safe."*
2. **A surge without a date is as young as the forecast** (gap 345): six hours from the issue, whatever the age of the event.
3. The stricter and the softer rule for a late breach, and whether an unsigned `Actual` may ever go out: ADR-0061, "Options that are the owner's".

## What was not tried

- Whether a polygon lies in the right valley, or has its coordinates the wrong way round. Nothing at the door knows the valley.
- A forecast object that Python code changes after it was checked (`model_copy`): files and the bus always check.
- Very long texts as an attack on the reader's software, and how any phone or relay shows an alert.
- A stolen key, a wrong clock on the machine that sends, and two operators at once.
- The words themselves on people who would read them (gap 77).
- Whether the assumptions behind the loss figure are right (gap 163: damage follows from depth alone). Only their use was attacked.
