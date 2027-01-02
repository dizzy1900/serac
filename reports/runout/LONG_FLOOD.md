# Solver 0.7.0 against a measured flood as long as the corridor

Written by an AI agent (Claude), 1 and 2 January 2027. No person has reviewed it. Solver:
`serac-swe-voellmy` v0.7.0, as it ships. It is **NOT r.avaflow**. The stored ensemble is from solver
v0.2.0 and plays no part here. Plan, pushed before the program that runs the flood existed:
`LONG_FLOOD_PLAN.md`. Every table is made by `scripts/long_flood_tables.py` from the records in
`long_flood/`; all of them together are in `LONG_FLOOD_TABLES.md`.

> **Nothing here shows that the solver is validated.** It is one flood of water on a broad plain. No
> number of the model was adjusted to a measured arrival. I had seen the measured arrivals before I
> chose the inputs. No Langtang arrival or reach was read or computed.

## 1. In plain words

SUMMARY

## 2. What was compared

Teton Dam in Idaho failed on 5 June 1976 at 11:57. The reservoir's 296 million m³ ran through 8 km
of canyon, over a plain up to 10 km wide and down the Snake River. The Geological Survey printed
when the leading edge reached ten places (Ray and Kjelstrom 1978, Open-File Report 77-765). The last
of them, the gauge near Blackfoot, is 112 miles (180 km) from the dam by that report.

The first four times are marked "estimated" there. The report gives no error for any; the ones used
here are mine and were set before the runs (plan, section 4). The eleventh time, at American Falls
Reservoir, is **not compared**: the gauge stands in a full lake that the ground data do not show.

## 3. The runs

<!-- table:runs -->
<!-- /table -->

`middle` has the friction n = 0.035 at 3 m and the inflow with its peak at 13:00. `rough` and
`smooth` change the friction only, `early` and `record` the inflow only. `unfilled` leaves the closed
hollows in the ground. `river` starts on a river that already flows. Mass is kept to rounding in all.

## 4. Arrivals

Model less measurement. Italics: outside the error allowed, early or late.

<!-- table:arrivals_120 -->
<!-- /table -->

<!-- table:arrivals_60 -->
<!-- /table -->

By other rules of arrival, in hours after 11:57:

<!-- table:depths_120 -->
<!-- /table -->

<!-- table:depths_60 -->
<!-- /table -->

The two gauges, by the same rise in the record and in the model:

<!-- table:gauges -->
<!-- /table -->

## 5. How the error grows

The time that the front takes from one place to the next, model over measurement. 1 is right, 2 is
half the speed.

<!-- table:reaches -->
<!-- /table -->

GROWTH

## 6. The peak and the high water

<!-- table:peaks -->
<!-- /table -->

PEAK

<!-- table:high_water -->
<!-- /table -->

WATER

## 7. The predictions of the plan

<!-- table:predictions -->
<!-- /table -->

## 8. Where this departs from the plan

- **Two runs at 60 m, not four, and shorter.** A run at 120 m cost 0.9 core-hours, not 20 minutes;
  the estimate came from a small made-up plain. Four runs at 60 m would have broken the limit of 20
  core-hours. `rough` and `smooth` were dropped at 60 m, and the two that were kept end after 36 and
  30 hours, not 40. So the 60 m runs do not always show the peak near Blackfoot.
- **18 cross-sections, not 19.** The point first taken for section 25 lay on dry land beside the
  river. The report places it by a river distance only, so it was left out, after the first two runs
  had shown it dry. Section 12 could not be placed from the start.

## 9. What it says about 100 km, and what not

ABOUT

## 10. What the independent check found

CHECK
