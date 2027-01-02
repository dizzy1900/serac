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
