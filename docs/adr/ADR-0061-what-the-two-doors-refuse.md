# ADR-0061: What the alert and the loss figure refuse, and why

- Status: **Proposed.** It is built, and nobody is bound to it. No person has reviewed it.
- Date: 2027-01-02. Written by an AI agent. It adds to ADR-0019 ("The lock") and ADR-0020, and closes gaps 251, 287 and 289 in part.
- No serac alert was ever sent, and no model behind one is validated against events.

## Context

Everything serac computes reaches people as a CAP alert or as an avoided-loss figure. `docs/ALERT_AUDIT.md` lists 17 sentences that must always hold there, written before they were attacked. Most could be broken, some by changing two words in a file.

## Decision

**The whole is refused, with every reason.** No place is left out, no number is capped, and the reason says what would cure it. Both doors ask the same questions of a forecast (`serac.domain.door`), after the lock of ADR-0019.

| Refused | Because | What the sender can do |
|---|---|---|
| An `Actual` message of any model that is not on `MAY_SAY_ACTUAL`. **The list is empty** | The tier `high` is a word in a file. It made a public order to evacuate out of a fictional forecast | Nothing. A person adds a name, in the code, after a validation |
| A forecaster that is not on `KNOWN_FORECASTERS` | Both doors take a listed place for a reached one, and a forecaster may mean something else, as the v2 one does (gap 251) | A person looks at what it means, and adds its name |
| An alert from the design prior, and a loss from it when it has depths | It is no forecast of an event, and the prior has no depths | Nothing |
| A breach later after the dam formed than the longest simulation, 360 min | Nothing serac runs could show it, and the alert lasted as long (gap 287) | Give `null`. The surge is then announced without a time, and has to be renewed |
| A scenario's lead time longer than the arrival it is used for | No warning comes before the origin (gap 289) | Give each place its own lead time, or a scenario that fits |
| A depth of zero where the flow arrives; a replacement value of zero | Both read as "no loss", and the depth as severity `Minor` | Give `null` for what is not known |
| A forecast of a newer contract than the program knows; a file that holds one key twice | It can be read in two ways | Update the program; mend the file |
| The same surge at one place twice | Nobody can tell which counts | Mend the file |
| A detection dated more than two minutes after the message is sent | One of two clocks is wrong | Mend the clock; the stage tries again |
| A forecast that calls itself synthetic or fictional only where no reader would see it | The word would not go out with it | Say it in `assumptions` |
| A loss from a forecast that by the clock does not exist yet | The alert refused it already | Mend the clock |
| An `Update` of an alert about another valley or another event, resting on a newer forecast, given twice, or mixing a replay with a live message | It takes the earlier warning away | `serac alerting cancel`, which names one message |
| A message whose XML is not what its fields say (both sinks) | The checks read the fields and the XML goes out | Render it again |
| A reason for a withdrawal, a name of the area, or the place of a supplied route, with a line break or an invisible character | It could pass for a line of serac's | Write one line |

Some texts were false by rounding or by leaving something out, and were mended, not refused. The end of a window is given to the next whole minute and not cut to an earlier one. A depth is never shown narrower than it is. A chance just under 1 is not written as 1. A place whose surge window is over is named. A small loss is not printed as `0.00`. A place that the forecast lists for a surge only is no longer called one that the model does not reach. A detection that may come from synthetic records says so. Places whose time is over, or whose dam is unlikely, are named in the text and not only in the parameters. Two surges at one place are told apart.

## Why these limits need no number

- **The breach.** The contract already holds arrivals, and the way of a surge after the breach, to 360 min, because the longest simulation ends there. The time until the breach was the one link without a limit. It is now held to the same.
- **The lead time.** The contract already holds a forecast's own lead time to its arrival. The scenario's is held to the same rule where it is used.

## Options that are the owner's

1. **A stricter rule for the breach:** refuse when the surge would arrive later than 360 min after the **origin**. Today the three links of up to 360 min each can add up, so a surge block can last 19 hours after the origin. The stricter rule would also refuse a distant flow with an ordinary dam, and with it the warning about the flow.
2. **Cap instead of refuse:** send the alert and let the surge block end earlier. The flow's warning would go out, and the alert would end before the time it names.
3. **Before the first name goes onto `MAY_SAY_ACTUAL`:** whether an unsigned `Actual` may be sent at all. It can be built and could not be withdrawn, because serac withdraws an `Actual` only when it is signed.

## Consequences

- **An honest warning can be refused as well.** A forecast with a flow that arrives soon and a badly dated dam gives no alert until the dam's date is taken out. This was chosen because a loud refusal can be cured in a minute, and no model of serac gives a breach time.
- **The names can be forged.** Somebody who takes every mark off a v2 forecast and gives it the name of a known forecaster gets a `Test` or `Exercise` message and a loss. Nothing signs a forecast.
- **A consumer's own forecaster is refused** by `serac cascade avoided-loss` until its name is on the list. Nobody is known to use one.
- Two descriptions in the published schemas now say too much: that an alert about a surge can last as long as the breach time says, and that a scenario's lead time has no limit. Changing them needs a new version of the contract, so they wait for the next one.
- The contracts accept what they accepted. These rules are the program's, not the schema's.
