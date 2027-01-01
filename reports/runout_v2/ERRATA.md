# Wrong figures in `PREREGISTRATION.md`

The plan and its amendments are not edited after they are written. What is wrong in them is listed
here. An entry changes no rule. Written by an AI agent; no person has reviewed it.

## Amendment 18, the table of what test A2 can find (gap 249, 1 January 2027)

Two cells are 0.01 too high.

| Arrivals of the largest class | True share | The amendment says | It is |
|---|---|---|---|
| 100 | 20 % | 0.98 | 0.97 |
| 120 | 12 % | 0.48 | 0.47 |

They are the chance that a binomial count of that many arrivals reaches the number that shows a need
(13 of 100, 15 of 120): 0.9747 and 0.4745. The other ten cells and the four counts agree with the
amendment. No rule uses a chance, so nothing that is decided changes.
`serac.models.runout.class_trial.power_table` computes the table.
