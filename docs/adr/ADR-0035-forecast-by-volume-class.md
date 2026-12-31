# ADR-0035 — With no volume known, a runout forecast answers for each volume class

- Status: **Proposed.** Nothing here is built. It takes effect only if the owner agrees, the contract field exists, and the registered design is amended before any ensemble member is run.
- Date: 2026-12-31. Would add to decision 1 of ADR-0019. The rest of ADR-0019 is not touched.
- Written by an AI agent and challenged by a second one. No person has reviewed it.

## Context

The runout forecast takes a release volume. M2 gives none, and its latest plan advises to give it not even a mass. `docs/VOLUME_OPTIONS.md` looked for another source:

- A volume is worth having when it is known within about a factor 2 either way. Within 4, three quarters of the design's range stay.
- The best seismic method without an inversion (doi:10.1785/0220260018) is worth about a factor 4.7 at 90 %, worked out from its abstract and its published event list. It was fitted with stations within 300 km.
- Elevation models give a volume within a few per cent, but days later.

With no volume, ADR-0019 uses every member. Its 5 % bounds then hold on average over the range. In one quarter of the range they can miss up to 20 %.

## Proposed decision

1. **With no volume known, a forecast gives the whole range as before, and beside it four classes** of equal width in the logarithm: 10 to 20, 20 to 40, 40 to 80 and 80 to 160 million m³, or four equal parts of whatever range the owner chooses (Q6).
2. **Each class is an ordinary selection** by the rules of ADR-0019: the same ranks, the same floor of 128 members, its own chance of arrival. A class with too few arrivals for a 5 % bound says so.
3. **No class is called likely.** That each holds a quarter of the members is a convention of the design.
4. **A warning made without a volume uses the earliest early bound of all classes.**
5. **A volume replaces the classes only from a source shown to be within a factor 2** for at least 17 of 20 slides (test B of the document). Volumes from elevation models count without that test, with their own stated error. No seismic source counts today.
6. **Contract:** one optional list, `volume_classes`, on `CascadeForecast`, in the same step as `transect_reach`. 0.3.0 becomes 0.4.0. The major version stays. Readers that check against the 0.3.0 schema refuse messages that use the list, because the schema forbids unknown fields, so they update first.

## Alternatives considered

- **The whole range only.** Simple, and right on average. It hides that the bound is weakest in one class, and nobody can use a size they learn later.
- **Five messages without a contract change.** Works today. A reader can take one class for the forecast.
- **Three classes or five.** Three are wider than a factor 2. With five, any given class falls under the floor of 128 in about half of all libraries.
- **Use the seismic estimate as it is, with its interval.** It leaves on average 77 % of the range, and in High Mountain Asia it is used outside its distances. It would look like knowledge.
- **Wait for a better source.** Nothing found would arrive in time.

## Consequences

- No extra run. Test A of the document judges the classes on the library and the verification block. If it fails, only the whole range is published.
- The forecast gets longer: five answers for each place instead of one.
- Friction stays unknown, and every forecast stays `unqualified`.
- Alerting and avoided loss still read no v2 forecast (ADR-0019, decision 10).
