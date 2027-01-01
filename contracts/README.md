# For programs that read serac's messages

The `*.v0.json` files here are the JSON Schemas of everything serac hands to other programs. They are generated from `src/serac/domain/`
by `serac schema export`; do not edit them. As far as we know nobody reads them yet.

**Update every reader before the writer.** The order for any new version, a minor one too:

1. serac publishes the new schema, and names the new fields.
2. Every program that checks messages against the old file takes the new one. The new file still accepts messages without the new field.
3. Only then does the serac that sends messages get updated.

**Why.** These schemas forbid fields they do not know (`additionalProperties: false`), and serac writes most fields out even when they are empty.
So an old schema can refuse every message from a newer serac, also one that does not use the new field. The two fields below are an exception. A reader that drops what it refuses would drop a warning.

- A message says its own version in `contract_version`, where the contract has one. A reader that refuses a message should compare that with its own version first, and tell a person.
- Do not get around this by ignoring unknown fields in silence. A new field can change what the others mean.
- A new major version gets a new file name. Fields may then disappear or change their meaning, and the project's owner decides on it.

**`insufficient_data` is not an all-clear.** In `slope-watch-state` and `watch-anomaly-score` it means that the slope was not assessed: it could not be measured, or no fitted model was there. So nobody is watching it.
A `tier` of `null` in `watch-anomaly-score` means the same. Show such a slope as "not watched", never as green, blank or `quiet`, and always show how many there are.
`quiet` is no all-clear either: hard rock can fail without moving first.

## No alert is not "no danger": `sign-of-life.v0.json` and `chain-state.v0.json` (1 January 2027)

Both are new contracts, and no old one has changed. They need not be read, but **a program that reads only `serac.alerts` cannot tell a quiet valley from a dead chain**, and must not show one as the other.

- **`sign-of-life`** comes on the topic `serac.life` every ten seconds from the feed, the detector and the alert stage. It is not an alert. Do not judge by one sign: what counts is that new ones keep coming *while you watch*.
- **`chain-state`** is what `serac stream chain-status --json` prints. Show it as `nobody_is_listening` once `good_until_utc` has passed, and also if the command fails or does not answer. `listening` is the only good value, and it does not mean that a valley is safe: show `caution` with it.
- Name every station you rely on. A station that you do not name can be dead without a word. Every hole in the signal of one that you do name makes the chain partly blind for a minute, because the detector begins anew.

The rules for working it out yourself are in `docs/SILENCE.md`.

## Two new fields of `cascade-forecast.v0.json`, version 0.4.0 (31 December 2026)

Both are optional, and **serac leaves out the key of one that it does not use.** So a program with the 0.3.0 file still accepts every message that uses neither, and refuses one that uses either. Contract tests show both.
No program of serac's sends a message with them yet: they need stored simulations, and there are none. Once there are, nearly every runout forecast will use at least the first, so a program with the 0.3.0 file will refuse nearly all of them.

- **`transect_reach`: in what share of the simulations the flow arrives at a place.** It is a share of the simulations and **not a proven probability**. If some runs failed, `best` can only be too low, and `high` counts them as arrivals.
  If the field is missing, or a place is not in it, the chance is **not stated**. That never means that the flow does not arrive, and neither does a share of 0. With this field, a place in `transect_arrivals` is one that at least one run reached, however few.
- **`volume_classes`: the forecast again for each part of the volume range, when no volume is known.** Show the `label` ("class 2 of 4, volume not known") wherever you show a number of a class. **No class is called likely.** Do not pick one, and do not add up or average them.
  If `widened` is true, the numbers also describe volumes outside the class; `used_volume_m3` says which. If a class has no `transect_reach`, it gives no numbers and `shortfalls` says why; that does not rule the class out. Read `shortfalls` of every class, and the forecast's `assumptions`, which hold for every class.

`avoided-loss.v0.json` contains a forecast, so both fields are in that file too; it kept its version 0.2.0 when they came (gap 237). serac's loss calculation refuses a forecast that has them, and its alerts do too (ADR-0019, "The lock").

## Limits on values, and new versions (1 January 2027)

| Schema | Version |
|---|---|
| `cascade-forecast` | 0.4.0 → **0.5.0** |
| `avoided-loss`, `avoided-loss-response` | 0.2.0 → **0.3.0** |
| `asset-scenario-loss` | changed; it has no version of its own (gap 288) |
| `exposed-asset` | 0.2.0 → **0.3.0** |
| `mass-movement-event` | 0.2.0 → **0.3.0** (`schema_version`) |

**What is refused now**, by the schemas and by serac:

- A depth (`peak_stage_m`, `flow_depth_m`), a discharge, a dam height or a lake volume below zero.
- An arrival later than **360 minutes** after the origin, a lead time longer than 360 minutes, and a simulation horizon longer than that. That is the length of the longest simulation serac runs, so nothing it could know reaches further.
  It says nothing about when a real flow arrives. A lead time may be negative: the flow came before the alert.
- A lead time longer than its arrival: no alert is before the origin. The schemas cannot say this; serac checks it.
- A count of people, or an installed capacity, below zero or in another unit; in a row of the loss response, a wrong unit; anywhere, an `estimates[]` figure in another unit than its field.
- Also not in the schemas: an arrival later than the simulations of its own place ran (`transect_reach`). serac checks it.

**The time until a dam breaks has no upper limit** (gap 287). Nothing serac runs says when a dam breaks. Where a forecast also lists a surge at a transect and an arrival, serac's alert about the surge can last as long as that time says.

**An older file that breaks a limit** is still a message of the version it names. Read it with the schema of that version, which is in git. The schemas before this day's changes are those of commit `68a5cac`: `git show 68a5cac:contracts/<name>.v0.json`.
serac now refuses it and names the field. It changes no number in a file. No file in this repository breaks a limit, and serac's stored records are not rewritten.

**A total of losses** (`losses[]`) is the sum of the assets' low ends and of their high ends. It is not a range with a known chance, and not an expected value.

**Since this day a test fails when a schema changes and its number does not**: it compares each schema, with the contracts nested in it, with `tests/contract/versions.json`. A rule that only serac's code holds, such as the two named above, can change without it (gap 288).
