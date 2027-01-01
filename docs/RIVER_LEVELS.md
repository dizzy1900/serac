# Measured river levels and the two river beds

For a reader who does not work on the model. 1 January 2027. AI agents (Claude) wrote this and did the
work behind it, and **no person has reviewed it.** The full account is in
[`reports/river_levels/RESULTS.md`](../reports/river_levels/RESULTS.md); the rules, written before any
level was compared with a bed, are in [`reports/river_levels/PLAN.md`](../reports/river_levels/PLAN.md).

## Why this was done

serac's model needs the ground of the valley. The free elevation data draw walls across narrow gorges
that are not there, and water in the model would pile up behind them. Two repaired river beds exist,
`patch-breach` and `lower-of-two`. Both pass the test that lets a simulation start, and in places they
differ by more than 100 m. The owner has to choose one (question Q3 of
[`OWNER_DECISIONS.md`](OWNER_DECISIONS.md)). Until now nothing that was *measured* had been held
against either.

The question was whether free measurements of the river's height exist for this valley at all, and if
so, what they say.

## What was found

**They exist.** Two satellites measure heights directly, without an elevation model in between:

- **ICESat-2** is a laser. It draws thin lines across the ground, a few times a year. Where a line
  crosses the river, the lowest ground or water it saw is a level. 79 of its passes between 2018 and
  August 2026 gave one.
- **SWOT** is a radar made for rivers. It gave water heights on 102 days, but only downstream of km 20 of
  the corridor, and in this gorge many of its heights are plainly wrong (see below).

Together they reach 89 of the river's 100 kilometres. Printed papers were searched too: only one
hydropower project and one list of gauging stations gave a level that can be placed on the river, four
levels in all, and none says which height system it uses.

Only measurements from before 26 August 2026 were used. Nothing here shows or uses what the event of
that day did to the valley.

## What the levels say about each bed

serac has a rule for this, called R3a, set long before: over all places, the typical difference between
bed and measured level must be at most 5 m, and nine places in ten must be within 15 m.

| Bed | R3a on the coarse grid (60 m) | R3a on the fine grid (30 m) |
|---|---|---|
| Today's bed | fails: 65 % within 15 m | fails: 75 % |
| `glo-breach` | fails: 83 % | fails: 83 % |
| `patch-breach` | fails: 84 % | fails: 84 % |
| `lower-of-two` | fails, by one place in 89: 89.9 % | passes: 92 % |

**No bed passes on both grids, so by the plan's own test no bed is recommended.**

That is the result by the letter. What lies behind it:

- **`patch-breach` fails in nearly every way of reading the levels that was tried.** It passes in one:
  with the doubtful measurements left out *and* the bed allowed to be compared 90 m up or down the
  river. `lower-of-two` passes in that one too.
- **`lower-of-two` fails on the coarse grid by a single place, and five of its nine misses are
  measurements that are not the river.** One is a cloud. Four are radar heights hundreds of metres
  above the gorge. They disagree with *every* bed and every elevation source alike. With those left
  out, `lower-of-two` passes on both grids. But the rule for leaving them out was written after a first
  result had been seen, so it cannot carry a recommendation, and it is not used as one. Two of the nine
  misses are sound laser levels 16 and 17 m below that bed.
- **The order of events matters, and is told here plainly.** The radar heights arrived late. The first
  comparison that was read had the laser alone, and on the laser alone the plan's test names
  `lower-of-two`. With the radar, which the plan included from the start, it names no bed. The radar
  heights are the doubtful ones. Nothing is recommended, because the plan's test is the one with the
  radar; the owner may weigh this differently.
- **Where the two beds differ most, the laser sides against `patch-breach`.** Between km 12.3 and 14.2,
  and at a suspected wall at km 11.9, the laser found the valley floor 21 to 68 m *below*
  `patch-breach`, on two and three different days. `lower-of-two` is within 12 m there on the fine grid.
  On the coarse grid it too is up to 22 m above the measured floor. These levels come from one laser
  track at each place, in short stretches: between km 12.3 and 13.5 there is none.
- **Further down, at km 39 to 43, the radar says the same:** `patch-breach` is about 16 to 26 m above
  the water, `lower-of-two` 5 to 9 m. At the suspected wall at km 42.3 this speaks against
  `patch-breach` by the plan's rule. It rests mostly on SWOT.
- **Elsewhere the two beds are the same, or the levels cannot tell them apart.** At the Rasuwagadhi
  dam (km 17.1 to 18.3) the laser only saw ground beside the river.

A bed that stands too high holds water back in the model where the real valley lets it through.

## What the levels cannot say

- **Whether a wall across the river is real.** A level says how high the floor or the water was at one
  spot. Of the nine places where the bed design suspects a barrier, four have no level at all, and at
  three more the levels do not tell the two beds apart.
- **Whether `lower-of-two` is right.** It follows one elevation source, AW3D30, and that source agrees
  best with the levels. That is one finding, not two. Where that bed was cut deep, nearly no level
  checks the depth of the cut: the laser gives the lowest ground *it saw*, which can lie above the
  true floor, so it shows a bed to be too high far more easily than too low.
- **How deep the water was.** Laser and radar see the surface. The bed is below it by an unknown depth,
  most of all in the ponds behind dams.
- **Anything about the flow.** No simulation was run, and none may be until the owner has chosen.

## How sure is this

Less than the numbers look.

- No person has checked the work. A second AI agent was set to refute it. It confirmed the figures and
  found faults in the account, which were corrected; they are listed in section 7 of the results.
- The laser levels sit about 2 m below the water height that NASA's own product gives for the same
  pass. That makes every bed look about 2 m too high.
- The check that heights were converted correctly rests on only six points of open ground.
- The laser data came through a convenience service of NASA, because the original files need an
  account. About 360 river crossings could not be used for that reason. With an account (free,
  Earthdata) they and a second laser, GEDI, could be added.
- The radar's wrong heights were noticed, not explained.

## What the owner may take from it

The answer to Q3 stays the owner's. The levels give a measured ground for the choice that was missing:
they speak against `patch-breach` at the place that matters most, and they do not clear `lower-of-two`
by the rule as written. What they mean for each option is set out under Q3 in
[`OWNER_DECISIONS.md`](OWNER_DECISIONS.md).

**Afterwards** elevation data with finer cells were looked for, to test what the levels cannot: whether a
bed was cut too deep, and whether the suspected barriers are real. None could be read without an
account: [Finer elevation data and the two river beds](BED_EVIDENCE.md).
