# ADR-0035 — With no volume known, a runout forecast answers for each volume class

- Status: **Accepted in part, by the owner, on 31 December 2026 (Q22): decisions 1 to 3, 6 and 7.** They are built, and tried on made-up members only. **Decisions 4 and 5 are not accepted, and nothing of them is built.**
- Date: 2026-12-31. Adds to decision 1 of ADR-0019. The rest of ADR-0019 is not touched.
- Written by an AI agent, and corrected after a second one refuted parts of it. No person has reviewed it.

> **The range** is 10 to 200 million m³, chosen by the owner the same day (Q6). The four classes are about 10 to 21, 21 to 45, 45 to 95 and 95 to 200, each a factor 2.1 wide. The figures on this page are for 10 to 160.
> **The rules as built** are in amendment 18 of `reports/runout_v2/PREREGISTRATION.md`, written before the code: the edges, a member on an edge, a class with too few members or arrivals, and test A for this range. **Amendment 19 adds when a class gives no numbers at all:** if no member inside its edges fits an observation, or if widening it ends at the whole range. That does not rule the class out.

## Context

The runout forecast takes a release volume. M2 gives none, and its latest plan advises to give it not even a mass. `docs/VOLUME_OPTIONS.md` looked for another source:

- A volume is worth having when it is known within about a factor 2 either way. Within 4, three quarters of the design's range stay.
- The best seismic way found, a long-period magnitude (doi:10.1126/science.1232887), is good to about a factor 3.3 at 90 %, for a mass, on the slides it was made from. The one that gives a volume directly (doi:10.1785/0220260018) is good to about 7.
- Elevation models give a volume within a few per cent. Their images come after days.

With no volume, ADR-0019 uses every member. Its 5 % bounds then hold on average over the range and not for each size. In stored runs of a replaced solver, the quarter with the largest slides breaks the early bound an estimated 12 to 19 % of the time, and up to 31 % if friction is low too.

## Decision (4 and 5 are proposals only)

1. **With no volume known, a forecast gives the whole range as before, and beside it four classes** of equal width in the logarithm: 10 to 20, 20 to 40, 40 to 80 and 80 to 160 million m³, or four equal parts of whatever range the owner chooses (Q6).
2. **Each class is an ordinary selection** by the rules of ADR-0019: the same ranks, the same floor of 128 members, its own chance of arrival. A class with too few arrivals for a 5 % bound says so.
3. **No class is called likely.** That each holds a quarter of the members is a convention of the design.
4. *Not accepted.* **A warning made without a volume uses the earliest early bound over all classes and both friction regimes.**
5. *Not accepted.* **A volume replaces the classes only from a source shown to be within a factor 2 for at least 17 of 20 slides** (test B of the document). A pass means that at least 66 % of slides are, at 95 % confidence. Volumes from elevation models count without that test, with their own stated error. No seismic source counts today.
6. **Contract:** one optional list, `volume_classes`, on `CascadeForecast`, in the same step as `transect_reach`. 0.3.0 becomes 0.4.0. The major version stays. The 0.3.0 schema forbids unknown fields, so its readers refuse any message with the new key, even an empty one. The key is left out when unused, and readers update first.
7. **The forecaster says "class 2 of 4, volume not known"** and never that a volume was supplied. That needed code: a window counted as a known volume. A class that has to be widened past its edge says so.

## Alternatives considered

- **The whole range only.** Simple, and right on average. It hides that the bound is weakest in one class, and nobody can use a size they learn later.
- **Five messages without a contract change.** Works today. A reader can take one class for the forecast.
- **Three classes or five.** Three are wider than a factor 2. With five, any given class falls under the floor of 128 in about half of all libraries.
- **Use the seismic estimate as it is, with its interval.** The best leaves about two thirds of the range, and its error was measured on its own slides. It would look like knowledge.
- **Weight the members by an uncertain volume** and not cut a window. Better use of a rough estimate, but the bounds are then no longer plain ranks, which is what ADR-0019 guarantees. Worth a look if a source passes test B.
- **Bounds as a curve over volume** and not four boxes. No edges, and a later volume can be looked up. Harder to read and to put in a message. The classes can grow into it.
- **Wait for a better source.** Nothing found would arrive in time.

## Consequences

- No extra run. Test A of the document asks whether the top class really breaks the whole-range bound. If not, only the whole range is published.
- The forecast gets longer: 15 intervals for each place instead of three (all, low and high friction).
- Friction stays unknown, and every forecast stays `unqualified`.
- Alerting and avoided loss refuse every v2 forecast, with classes or without (ADR-0019, "The lock").
- With a volume supplied there are no classes, whatever its source. That is not decision 5: nothing here says which source is good enough.
- Whether the classes are needed is not known. Test A needs the ensemble. It is coded since 2026-12-31 (`src/serac/models/runout/class_trial.py`), is judged once after
  the calibration report, and nothing calls it. Every forecast with classes goes on saying that it has not been judged (gap 234).
- Added 2027-01-01: two cells of the table of what test A2 can find, in amendment 18, are 0.01 too high
  (`reports/runout_v2/ERRATA.md`, gap 249).
- **What test A can see**, on made-up runs. Right bounds failed A1 in 2 of 1,200 libraries, where at most 1 % may. A bound put at the median failed it in 200 of 200. Smaller faults pass: with 160 arrivals
  in a class and 32 in its check runs, a bound that is missed 20 % of the time and not 5 % is found at that place with a chance of 0.09, and one missed 40 % of the time with 0.88. So passing A1 says little about a class (gap 250).
- **Two readings of test A were fixed where amendment 18 is silent**, before any run exists. If failed runs leave no bound at a place with 100 arrivals, that place cannot be counted. If no
  other place shows a need, A2 then has no answer and the classes stay. And while a second check block is still owed, test A is not judged.
- `validate-runout` works out the classes and chances of a stored forecast again, by code of its own, with the notes word for word (gap 235). None is stored yet, and it says that.
