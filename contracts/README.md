# For programs that read serac's messages

The `*.v0.json` files here are the JSON Schemas of everything serac hands to other programs. They are generated from `src/serac/domain/`
by `serac schema export`; do not edit them. As far as we know nobody reads them yet.

**Update every reader before the writer.** The order for any new version, a minor one too:

1. serac publishes the new schema, and names the new fields.
2. Every program that checks messages against the old file takes the new one. The new file still accepts messages without the new field.
3. Only then does the serac that sends messages get updated.

**Why.** These schemas forbid fields they do not know (`additionalProperties: false`), and serac writes a field out even when it is empty.
So an old schema refuses every message from a newer serac, also one that does not use the new field. A reader that drops what it refuses would drop a warning.

- A message says its own version in `contract_version`, where the contract has one. A reader that refuses a message should compare that with its own version first, and tell a person.
- Do not get around this by ignoring unknown fields in silence. A new field can change what the others mean.
- A new major version gets a new file name. Fields may then disappear or change their meaning, and the project's owner decides on it.

**`insufficient_data` is not an all-clear.** In `slope-watch-state` and `watch-anomaly-score` it means that the slope was not assessed: it could not be measured, or no fitted model was there. So nobody is watching it.
A `tier` of `null` in `watch-anomaly-score` means the same. Show such a slope as "not watched", never as green, blank or `quiet`, and always show how many there are.
`quiet` is no all-clear either: hard rock can fail without moving first.

Two new fields are proposed for `cascade-forecast.v0.json`, `transect_reach` (ADR-0019) and `volume_classes` (ADR-0035). The owner said yes to both on 31 December 2026. Neither is in the file yet.
One of the contract tests in this repository shows the refusal.
