# Amendments, readings and disclosures

Section 16 of `PREREGISTRATION.md` requires every departure to be written here before the run it
affects. This harness has not run the solver on any benchmark event, so every entry below comes
before the first run.

These entries were written by the author of the harness while building it (2026-12-24, in the commit
that adds this file). **Nobody else has reviewed them.** They should be accepted or changed before
the freeze of section 14, step 5. None changes a number in `protocol.json`, so its hash stands.

## Departure from the protocol

**A1. Flat Creek 2015 uses the ArcticDEM strip of 2014-10-12, not the one of 2015-05-22.**
The registered strip is empty over 54% of the window and covers neither the source nor the fan.
Section 4 says strip coverage had only been checked over boxes placed by eye. The 2014 strip is
empty over 17% of the window and covers the whole path. Both predate the 30 July 2015 detachment.
The cost is a longer gap: the glacier moved between October 2014 and July 2015, and the terrain does
not show it.

## Readings, where the protocol leaves a choice

**C1. Solver version.** The protocol asks for "a new solver version" and gives no number. Section 12
records v0.3.0 as failing and section 6 calls v0.2.0 wrong, so the runner admits only versions newer
than 0.3.0, and only with a gate report of their own.

**C2. Chamoli chainages.** Section 7 quotes chainages (T3 at 16.0 to 19.1 km) from the published
profile. That line is a staircase of 2 m steps, which makes it 19.1 km long where the same line
sampled every 200 m is 16.2 km. The harness traces its own path, averaged over 200 m. The transects
stay at the same places on the map and get new chainages: T2 8.8 to 10.5 km, T3 13.9 to 16.6 km,
T4 22.9 to 24.8 km. The phrase "to 29 km" in sections 10 and 11 should read "to about 25 km".

**C3. Middle of an observed interval.** The scoring window of section 8 is anchored on the observed
value. For an interval the harness uses its geometric middle.

**C4. Baseline B2.** It is fitted to all five other sites, although at Chamoli, Aru and Flat Creek
the flow was stopped or changed by a river, a lake or a second process, so their H/L is a bound and
not a stopping angle.

**C5. Gate G14.** An expected failure in the solver's test suite is counted as a failure of the gate
that test belongs to. It then blocks what that gate blocks.

**C6. Time limits.** Section 13 gives costs, not limits. The packs use 1800 s for Chamoli and Bondo,
1200 s for Kolka and Flat Creek, 900 s for Aru and 600 s for Blatten. R1's test for "still moving"
is what shows if one is too short.

**C7. Flat Creek 2013.** The inference has one likelihood for each site, and the protocol does not
say how two events in one valley would share it. Only the 2015 event, which holds the primary
endpoint, enters the likelihood and the rules. The 2013 members are run and hashed with the rest,
but the harness does not score them.

**C8. Which members a likelihood run draws.** The second-stage members are chosen at the 0.5 m wet
depth and tier A, and reused for the depth sensitivities, which would otherwise triple the runs.

**C9. Kolka's H/L.** The baselines use a drop of 3,000 m, from the headwall at about 4,300 m to about
1,300 m at Karmadon, over the registered 18 to 19.5 km. Huggel et al. give 20 km, which lies outside
the registered interval. The interval is unchanged.

## Disclosures

**D1. The harness and the observations share an author.** Section 14 says the harness is written
without reading an observation file. The same session wrote the harness, read the papers and built
the packs. The code keeps them apart (`serac.benchmark.runner` cannot open `observations.json`, and a
test checks that), but the author was not blind.

**D2. Baselines were scored before the freeze.** They do not use the solver, and running them was
part of this task. Whoever runs the solver can therefore see what M4 has to beat
(`reports/runout_benchmark/baselines.md`).

**D3. Blatten's terrain holds knowledge from after the collapse.** Section 4 leaves open what the
published surface `z.d` contains. It is the failure surface: the released mass is already taken out
of it, and the rockfall that loaded the glacier is in the release grid. So the shape of the scar
comes from a survey made after the event, which section 4 otherwise bars. The corridor below the
scar is the 2024 surface. This should be read with Blatten's result.

**D4. Blatten hashes.** Section 17 says the hashes of the files inside the Blatten archive were in a
ledger. They were not. They are now in `reports/runout_benchmark/evidence/ledger_harness.tsv`.

**D5. The baselines miss what they are meant to describe in some places.** B3 stops at 2.6 km on
Chamoli, before the first trimline at 2.9 km, and at 3.1 km on Flat Creek, before the fan at 6.7 km.
It is applied as registered. Beating it at those two sites says little.

**D6. How much a perfect model could win by.** The error added to every M4 prediction (section 6.4)
leaves a score that no model can go below. At Chamoli the best baseline scores 0.097 and the floor
is 0.075, so R3, which needs a win at all six sites, may fail there for a good model. The table is
in `reports/runout_benchmark/baselines.md`.

**D7. 128 members are too few at every site.** Published volumes are known to a few percent, while
the design spreads volume over a factor of 16, so few members fall near the published value. In a
twin test with volumes known to 10%, the first 128 members had a median effective sample size of 3,
against the 40 that R1 needs. One top-up of 64 brought every forecast above 40, and every likelihood
used both of its permitted top-ups. Section 13 allows this but its cost table leaves it out. With it
a scored event needs 384 members and not 192. The half-cell pairs do not grow, so the upper bound for
the whole run rises from about 90 to about 127 core-hours, before any top-ups for the sensitivities.
That is past the 120 at which section 13 shrinks every event, and should be settled before the
freeze. The protocol also does not say what happens when a likelihood is still under 20 after two
top-ups; the harness goes on with what it has.
