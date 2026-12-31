# ADR-0034 — M2's mass comes from the momentum and the height fallen

- Status: **Proposed.** Nothing here is built. It takes effect only if the owner agrees, a new plan is registered, and the config that carries it passes that plan.
- Date: 2026-12-30. Would replace the mass part of ADR-0033. The rest of ADR-0033 (window, weights, no direction) is not touched.
- **Reviewed on 2026-12-30: not to be built as written.** The last section says what has to change.
- A plan that answers that section is proposed in `reports/m2/PREREGISTRATION_v07.md` (2026-12-31). It replaces the two constants below by ranges from published sources, and advises not to run it now.

## Context

The plan of config 0.6.0 is expected to fail its own mass rule G14: the two estimators differ by a factor of 8 to 10 at Lamplugh, and the limit is 3. `reports/m2/mass/README.md` found out why:

- Estimator A puts the peak force on the average slope of the whole path. Estimator B reads a slope from the direction of the force, which on a bending path is not the slope. One uses the peak acceleration and the other the mean.
- For slides that start gently, step down or rise at the end, the two disagree by more than a factor 3 on every synthetic case **even when the force is perfect**. Better records cannot mend that.
- The interval varies friction only, and holds the known mass of 69 % of synthetic slides on a perfect force.

Ten candidates were compared on synthetic slides of known mass. The rule for choosing was pushed first (commit 9839893).

## Proposed decision

- **Mass = largest momentum / sqrt(2 g x fall / 3)**, where the fall is the reported height from crown to toe divided by 1.4.
- **Second estimator**, for the ratio G14 asks for: the largest gain of momentum along the way the slide moves, over half of g sin(slope), with the slope read from the direction of the momentum.
- **Interval**: at least a factor 4 either way, as in the 0.6.0 plan. Synthetics say 3.
- **No fall, no mass.** Force and momentum are still given. A plan may test the second estimator alone for that case.
- **A new plan and version number.** The 0.6.0 plan is not edited and should not be run. Its held-out records are unopened, and the new plan can take them over.
- **No registered bound moves**: G14 keeps its factors 2 and 3, and G9 its 0.67 to 1.5 and factor 4. G9 is asked of the known mass as well.

No contract changes: the method is `impulse_over_velocity`, and `a_eff` may be left out.

## Consequences

- G14 can hold or break on its merits. On the three known slides the first half was met, 0.56 to 0.75 of the published centres. That is not evidence, because they were known. The second half was not looked at.
- M2 then needs one number from outside, the fall. It needs no direction and no runout length.
- The constant 1/3 was fixed before the study and not fitted. All six values on real slides are low by about a third, and that is left so.
- M4 cannot use the mass yet. Nothing turns it into a volume.

## Alternatives looked at

- **Keep A and B and widen the interval**: a factor 4 round their middle holds only 69 % of slides that drop first.
- **Impulse with path length and duration**: a little better on synthetics (2.4 against 2.6), by less than the rule asks for needing two numbers more likely to be missing.
- **Momentum over path length**: as good on most slides, worse at far stations, because it leans on the slowest motion.
- **Read everything from the force**: friction cannot be told from mass that way. The best such formula is 3.4 times off at worst, and is kept as the second estimator.
- **No mass**: stays the answer if the new plan fails.

## Independent review, 2026-12-30

By another AI session (`reports/m2/mass/README.md`, section 6). The study's numbers and its choice hold, and the 0.6.0 plan should stay unrun. The text above is kept as it was. The new plan has to:

1. **State the 1/3 as an assumption with a range.** The square root is physics, the 3 is not. The study's own slides keep 0.08 to 0.69 of the energy of their fall as motion, and the three real ones 0.10 to 0.19 if their published masses are right. The value is fixed before the run, from sources and not from these three slides.
2. **Take the fall as an interval with a source**, and widen the mass with it. A factor 4 is enough only if the fall is known within about a factor 2.
3. **Say who gives the fall, and when.** M2's own place is 2 to 10 km off. If the relief is to give it, that is tested first, on slides whose fall is known.
4. **Replace the second estimator.** `slope_then` shares the friction assumption and agrees with a wrong mass in 96 % of cases. Use one without friction, such as momentum x duration / (2 x length), or drop the second half of G14 openly and say that a check is lost.
5. **Test on slides with drag, spreading, failures in stages, a slow slump, a climb and mass growing 3 times and more**, with known masses, and judge every kind with a wrong fall, not all kinds together.
6. **Test the whole method**: a searched place, the full solver, the bootstrap and unseen noise. The study had none of these.
7. **Bound the bias as well as the spread**: how often the true mass lies above the interval, because a mass that is too low is the unsafe side.
8. **Say which mass it is**: released, or moving when fastest. They differ by the growth on the way, and there is no lower bound without friction for the released one.
9. **Count the three known slides as no evidence**, keep G14's bounds, and report Taan Fiord against both published masses (1.25e11 and 1.8e11 kg).
10. **Say what the mass is for.** Runout needs a volume, so a density range comes on top, and a factor 4 can cover the whole range of the planned runout library. The owner decides whether that is worth the held-out records.
