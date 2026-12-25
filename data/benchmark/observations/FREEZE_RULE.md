# How the two tracings are turned into one frozen outline

Outlines of six past landslides, traced from open Landsat and Sentinel-2 scenes before serac's
runout model was run on any of them. They are the "outlines digitised blind" of section 7 of
`reports/runout_benchmark/PREREGISTRATION.md`.

Two tracers worked separately. By their own account, each saved and hashed its lines before reading
section 7. Their files are in `tracings/`, unchanged, with the hash lists they wrote at the time.

Written 2026-12-24 and committed before any overlap was computed and before the person freezing the
outlines opened any image. That person was not blind to numbers: they had read the areas both tracers
reported and the published values in section 7. The rule is therefore mechanical, and uses no
published figure.

**1. What is compared.** The line each tracer reported as its answer, as it was drawn. Lines are not
trimmed to a shared extent first, so a disagreement about where the deposit starts counts as a
disagreement.

| Object | Tracer A | Tracer B |
|---|---|---|
| Bondo rock avalanche | best | best |
| Bondo debris flow | best (all flows to 30 Aug 2017) | best (flows to 25 Aug 2017) |
| Kolka path and deposit | best | best, "avalanche path and deposit" |
| Kolka ice dam at Karmadon | not traced | best |
| Aru-1, on land | best on land | best on land |
| Aru-2 | best | best |
| Flat Creek 2013, debris on the fan | best, north of A's own cut at 6838.4 km N | best |
| Flat Creek 2015, debris on the fan | best, north of A's own cut at 6838.4 km N | best |

**2. Overlap.** Intersection over union (IoU) of the two polygons in the local WGS84 UTM zone.

**3. Status.** `resolved` if the IoU is at least 0.7. `unresolved` if it is lower. `single_tracing` if
only one tracer drew the object.

**4. Best outline, resolved objects only.** The line midway between the two. On a 5 m grid, take each
tracer's signed distance to its own line (negative inside), average the two, and keep the cells where
the mean is zero or less. The polygon made from those cells is simplified by 2.5 m. Neither tracer is
preferred.

**5. Disagreement band, resolved objects only.** The ground inside one line and outside the other.
Its inner edge is the intersection of the two best lines and its outer edge is their union.

**6. Tracers' own uncertainty.** Kept apart from the band: the intersection of the two inner lines and
the union of the two outer lines, with the same Flat Creek cut on A's lines.

**7. Unresolved objects.** No best outline. Both lines are kept, and the benchmark falls back to the
published scalar of section 7, or to nothing where section 7 has none.

**8. Single tracings.** The line is kept and marked as having no independent check.

**9. Images.** They are used to explain a disagreement. They never move a line or change a status. If
an image shows that a frozen line is wrong, that is reported as an open problem.

**10. Extra figure, decides nothing.** The IoU inside the extent both tracers covered, to separate
"where does it start" from "where is the edge".

---

**Note added 2026-12-25 UTC. The rule above is unchanged.** The two tracers were AI agents working
separately, not human analysts. "The person freezing the outlines" was an AI agent as well. No person
has checked the lines.
