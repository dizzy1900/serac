# ADR-0036: Other languages and routes come only from a file that people wrote and checked

- Status: **Proposed.** Built, off unless `--texts` is given, and used by nobody. The owner has not decided on it.
- Date: 2026-12-31. Adds to ADR-0020 and changes none of its rules.
- Written by an AI agent, and corrected after a second one had tried to break it. No person has reviewed it.

## Context

serac's alert is in English and gives no route or safe place (gap 164). `docs/WARNING_MESSAGE.md` says why both matter. serac knows neither. An AI translation of a life-safety text is not to be trusted, and an invented refuge could kill.

## Decision

1. **Words come from a file, never from serac.** `build_alert(..., texts=...)` and `serac alerting cap --texts FILE` take the file. They do not translate, shorten or complete it. The repository ships no such file and no text for a real place.
2. **Without the file the output is byte for byte what it was.** A test holds seven digests taken before the change. So `GENERATOR_VERSION` stays 0.5.0. (Later on 31 December 2026 another change, to the end of long headlines, made it 0.6.0 and renewed the digests: gap 172.)
3. **`Test` messages only.** With `Exercise` or `Actual` the build is refused. The command refuses the HTTP sink too. The streaming lane has no such option.
4. **Refused as a whole**, if one text has no named checker, no date or a date after the message, holds a line break or an invisible character, matches a list of common placeholders and tool names, is too long for a headline, or is given twice for the same place, hazard and language. One name may not stand for two places. The date may be one day ahead of UTC, because it may be tomorrow there.
5. **Marked in the message**, if a wanted language has no text (`serac:text_missing:<language>`) or a warned place has no route (`serac:route_missing:<language>:<transect>`). The English block names all of them, and `serac:routes_unused` names routes of the file that were not shown there, for example because a place is misspelt. In another language the reader sees the file's own `no_route_notice`. Nothing is filled in.
6. **One block for each language and hazard**, after serac's English blocks, with their times, urgency and polygon. It says in its own language that it is a test: that sentence is a required part of the file. It has no description, because serac's is in English.
7. **A route belongs to one place and one hazard.** One checked for the flow is not offered for the later surge. It appears only while that place is still warned. An out-of-date forecast gets no supplied text.
8. **The checker's name stays in the file.** The message carries the SHA-256 of the file and the dates of the checks.

## The file

JSON, every field required, no other field allowed:

- `format`: `serac-warning-texts/1`. `provenance`: `people` or `synthetic`. `aoi_id`: must be the forecast's. `languages_wanted`: what people there read.
- `messages`, one for each `hazard` (`flow` or `surge`) and `language`: `event`, `headline`, `instruction`, `area`, `test_notice`, `no_route_notice`, `checked_by`, `checked_on`, `checker_is_a_person_who_reads_this_language` (must be true).
- `routes`, one for each `hazard`, `language` and `transect_id`: `place`, `text`, `checked_by`, `checked_on`, `checker_is_a_person_who_knows_the_place` (must be true). Routes for the English block use `en-US`.

It is not a published contract. No contract changes: `CAPMessage` always allowed several `info` blocks.

## Alternatives considered

- **Build nothing and write only the design.** Safest, but then nobody can try a text in the format an authority would receive.
- **Fill gaps with English inside another language's block.** A reader takes it for a complete warning. Refused.
- **Placeholders for times in the supplied text.** Useful, but grammar, script and local time differ by language, and the person would then have checked a template and not the text (gap 174).
- **Read the file in the lane.** Nobody would look at the result before it went onto the bus.

## Consequences

- Software that shows only the first block still shows English.
- serac cannot tell a real checker from an invented one, or a safe route from a deadly one. **The rules catch some carelessness, not lies** (gap 173). It also takes `ne` and `nep` for two languages.
- Use beyond `Test` needs a new decision by a person, and an authority that wants it.
