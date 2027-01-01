# serac's runout solver against r.avaflow: the result

Written by `scripts/runout_comparison_run.py result` from `rows.jsonl`. Made-up ground, one phase. **This is no validation on an event: two models can agree and both be wrong.** AI agents wrote the plan and the code, and no person has reviewed them.

**3 runs were not made. They count as failed.**

## serac 0.6.0

**comparison not done.**
- r.avaflow failed at 30 m in A1, A2, B1, B2, B3, C1, C2, C3, C4, D1, D2, D3, F, G, H

- **A.** A1 at 60 m: cannot tell (serac right, speed -0.7% at 58 s and -0.1% at 150 s; r.avaflow failed, run: more than 2 % of the volume lost or gained); A1 at 30 m: cannot tell (serac right, speed -0.3% at 58 s and -0.1% at 150 s; r.avaflow failed, run: more than 2 % of the volume lost or gained); A2 at 60 m: serac's is wrong here (serac wrong, speed -7.8% at 10 s and -0.2% at 40 s; r.avaflow right, speed -1.9% at 10 s and -1.9% at 40 s); A2 at 30 m: cannot tell (serac right, speed -3.7% at 10 s and -0.1% at 40 s; r.avaflow failed, run: more than 2 % of the volume lost or gained).
- **B.** B1 at 60 m: cannot tell (serac right, S -0.0%, R -0.1%; r.avaflow failed, S: more than 2 % of the volume lost or gained; R: more than 2 % of the volume lost or gained); B1 at 30 m: cannot tell (serac right, S -0.0%, R +0.3%; r.avaflow failed, S: more than 2 % of the volume lost or gained; R: more than 2 % of the volume lost or gained); B2 at 60 m: cannot tell (serac right, S -0.0%, R -0.1%; r.avaflow failed, S: more than 2 % of the volume lost or gained; R: more than 2 % of the volume lost or gained); B2 at 30 m: cannot tell (serac right, S -0.0%, R +0.3%; r.avaflow failed, S: more than 2 % of the volume lost or gained; R: more than 2 % of the volume lost or gained); B3 at 60 m: cannot tell (serac right, S -0.0%, R -0.1%; r.avaflow failed, R: more than 2 % of the volume lost or gained); B3 at 30 m: cannot tell (serac right, S -0.0%, R +0.3%; r.avaflow failed, S: more than 2 % of the volume lost or gained; R: more than 2 % of the volume lost or gained).
- **C.** C1 at 60 m: cannot tell (serac wrong, S -18.2%, R +7.3%; r.avaflow failed, S: more than 2 % of the volume lost or gained; R: more than 2 % of the volume lost or gained); C1 at 30 m: cannot tell (serac wrong, S -7.3%, R +6.5%; r.avaflow failed, S: more than 2 % of the volume lost or gained; R: more than 2 % of the volume lost or gained); C2 at 60 m: cannot tell (serac wrong, S -10.6%, R +6.1%; r.avaflow failed, S: more than 2 % of the volume lost or gained; R: more than 2 % of the volume lost or gained); C2 at 30 m: cannot tell (serac wrong, S -10.3%, R +6.1%; r.avaflow failed, S: more than 2 % of the volume lost or gained; R: more than 2 % of the volume lost or gained); C3 at 60 m: cannot tell (serac wrong, S -19.2%, R +12.1%; r.avaflow failed, S: more than 2 % of the volume lost or gained; R: more than 2 % of the volume lost or gained); C3 at 30 m: cannot tell (serac wrong, S -23.6%, R +14.9%; r.avaflow failed, S: more than 2 % of the volume lost or gained); C4 at 60 m: cannot tell (serac right, S +0.0%, R -0.9%; r.avaflow failed, S: more than 2 % of the volume lost or gained; R: more than 2 % of the volume lost or gained); C4 at 30 m: cannot tell (serac right, S +0.0%, R +0.2%; r.avaflow failed, S: more than 2 % of the volume lost or gained; R: more than 2 % of the volume lost or gained).
- **D.** D1 at 30 m: cannot tell (serac right, median -6.8% (-7.1%, -6.6%, -6.6%, -7.4%); r.avaflow failed, 0: more than 2 % of the volume lost or gained; 1: more than 2 % of the volume lost or gained; 2: more than 2 % of the volume lost or gained; 3: more than 2 % of the volume lost or gained); D2 at 30 m: cannot tell (serac right, median -8.6% (-7.3%, -7.1%, -9.9%, -10.5%); r.avaflow failed, 0: more than 2 % of the volume lost or gained; 1: more than 2 % of the volume lost or gained; 2: more than 2 % of the volume lost or gained; 3: more than 2 % of the volume lost or gained); D3 at 30 m: cannot tell (serac wrong, median -19.4% (-22.1%, -17.0%, -10.8%, -21.8%); r.avaflow failed, 0: more than 2 % of the volume lost or gained; 1: more than 2 % of the volume lost or gained; 2: more than 2 % of the volume lost or gained; 3: more than 2 % of the volume lost or gained).
- **F.** F at 15 m: cannot tell (serac right, depth error 8.6%, 5.1%, 3.0%; r.avaflow failed, run: more than 2 % of the volume lost or gained).
- **G.** G at 60 m: cannot tell (serac wrong, 20 degrees against 0: +72.9%; r.avaflow failed, 0: not run; 20: not run); G at 30 m: cannot tell (serac wrong, 20 degrees against 0: +21.1%; r.avaflow failed, 0: more than 2 % of the volume lost or gained; 20: more than 2 % of the volume lost or gained).
- **H.** H at 15 m: cannot tell (a run failed); there is no truth here.

Sizes without a verdict:

- C1 at 15 m, serac, no verdict: S -7.5%, R +6.6%
- C1 at 15 m, r.avaflow, no verdict: S: more than 2 % of the volume lost or gained; R: more than 2 % of the volume lost or gained
- C2 at 15 m, serac, no verdict: S -10.8%, R +6.8%
- C2 at 15 m, r.avaflow, no verdict: S: more than 2 % of the volume lost or gained; R: more than 2 % of the volume lost or gained
- C3 at 15 m, serac, no verdict: S -21.6%, R +14.8%
- C3 at 15 m, r.avaflow, no verdict: S: more than 2 % of the volume lost or gained; R: more than 2 % of the volume lost or gained
- C4 at 15 m, serac, no verdict: S +0.0%, R +0.1%
- C4 at 15 m, r.avaflow, no verdict: S: more than 2 % of the volume lost or gained; R: more than 2 % of the volume lost or gained
- D1 at 60 m, serac, no verdict: median -19.5% (-19.1%, -19.1%, -19.9%, -19.9%)
- D1 at 60 m, r.avaflow, no verdict: 0: more than 2 % of the volume lost or gained; 1: more than 2 % of the volume lost or gained; 2: more than 2 % of the volume lost or gained; 3: more than 2 % of the volume lost or gained
- D1 at 15 m, serac, no verdict: median -2.5% (-2.5%, -2.5%, -2.2%, -2.5%)
- D1 at 15 m, r.avaflow, no verdict: 0: more than 2 % of the volume lost or gained; 1: more than 2 % of the volume lost or gained; 2: more than 2 % of the volume lost or gained; 3: more than 2 % of the volume lost or gained
- D2 at 60 m, serac, no verdict: median -18.4% (-14.1%, -19.2%, -22.4%, -17.5%)
- D2 at 60 m, r.avaflow, no verdict: 0: more than 2 % of the volume lost or gained; 1: more than 2 % of the volume lost or gained; 2: more than 2 % of the volume lost or gained; 3: more than 2 % of the volume lost or gained
- D2 at 15 m, serac, no verdict: median -4.4% (-3.8%, -3.6%, -5.0%, -5.0%)
- D2 at 15 m, r.avaflow, no verdict: 0: more than 2 % of the volume lost or gained; 1: more than 2 % of the volume lost or gained; 2: more than 2 % of the volume lost or gained; 3: more than 2 % of the volume lost or gained
- D3 at 60 m, serac, no verdict: median -34.2% (-43.2%, -35.4%, -33.0%, -30.3%)
- D3 at 60 m, r.avaflow, no verdict: 0: more than 2 % of the volume lost or gained; 1: more than 2 % of the volume lost or gained; 2: more than 2 % of the volume lost or gained; 3: more than 2 % of the volume lost or gained
- D3 at 15 m, serac, no verdict: median -8.6% (-5.0%, -10.2%, -9.8%, -7.4%)
- D3 at 15 m, r.avaflow, no verdict: 0: more than 2 % of the volume lost or gained; 1: more than 2 % of the volume lost or gained; 2: more than 2 % of the volume lost or gained; 3: more than 2 % of the volume lost or gained
- H at 60 m, serac, no verdict: arrival 2400 69.0, arrival 3600 145.0, arrival 4800 223.0, depth 2400 13.1, depth 3600 11.2, depth 4800 10.2
- H at 60 m, r.avaflow, no verdict: not run
- H at 30 m, serac, no verdict: arrival 2400 75.0, arrival 3600 149.0, arrival 4800 225.0, depth 2400 16.1, depth 3600 13.9, depth 4800 12.8
- H at 30 m, r.avaflow, no verdict: more than 2 % of the volume lost or gained
- H at 15 m, serac, no verdict: arrival 2400 77.0, arrival 3600 149.0, arrival 4800 223.0, depth 2400 16.6, depth 3600 14.6, depth 4800 13.4
- H at 15 m, r.avaflow, no verdict: more than 2 % of the volume lost or gained

## serac 0.7.0

**comparison not done.**
- r.avaflow failed at 30 m in A1, A2, B1, B2, B3, C1, C2, C3, C4, D1, D2, D3, F, G, H

- **A.** A1 at 60 m: cannot tell (serac right, speed -0.7% at 58 s and -0.1% at 150 s; r.avaflow failed, run: more than 2 % of the volume lost or gained); A1 at 30 m: cannot tell (serac right, speed -0.3% at 58 s and -0.1% at 150 s; r.avaflow failed, run: more than 2 % of the volume lost or gained); A2 at 60 m: serac's is wrong here (serac wrong, speed -7.8% at 10 s and -0.2% at 40 s; r.avaflow right, speed -1.9% at 10 s and -1.9% at 40 s); A2 at 30 m: cannot tell (serac right, speed -3.7% at 10 s and -0.1% at 40 s; r.avaflow failed, run: more than 2 % of the volume lost or gained).
- **B.** B1 at 60 m: cannot tell (serac right, S -1.2%, R -0.1%; r.avaflow failed, S: more than 2 % of the volume lost or gained; R: more than 2 % of the volume lost or gained); B1 at 30 m: cannot tell (serac right, S -0.7%, R +0.3%; r.avaflow failed, S: more than 2 % of the volume lost or gained; R: more than 2 % of the volume lost or gained); B2 at 60 m: cannot tell (serac right, S -0.7%, R -0.1%; r.avaflow failed, S: more than 2 % of the volume lost or gained; R: more than 2 % of the volume lost or gained); B2 at 30 m: cannot tell (serac right, S -0.4%, R +0.3%; r.avaflow failed, S: more than 2 % of the volume lost or gained; R: more than 2 % of the volume lost or gained); B3 at 60 m: cannot tell (serac right, S -0.4%, R -0.1%; r.avaflow failed, R: more than 2 % of the volume lost or gained); B3 at 30 m: cannot tell (serac right, S -0.2%, R +0.3%; r.avaflow failed, S: more than 2 % of the volume lost or gained; R: more than 2 % of the volume lost or gained).
- **C.** C1 at 60 m: cannot tell (serac right, S -3.0%, R +0.4%; r.avaflow failed, S: more than 2 % of the volume lost or gained; R: more than 2 % of the volume lost or gained); C1 at 30 m: cannot tell (serac right, S -0.6%, R +0.3%; r.avaflow failed, S: more than 2 % of the volume lost or gained; R: more than 2 % of the volume lost or gained); C2 at 60 m: cannot tell (serac right, S -1.4%, R -0.4%; r.avaflow failed, S: more than 2 % of the volume lost or gained; R: more than 2 % of the volume lost or gained); C2 at 30 m: cannot tell (serac right, S -0.6%, R +0.1%; r.avaflow failed, S: more than 2 % of the volume lost or gained; R: more than 2 % of the volume lost or gained); C3 at 60 m: cannot tell (serac right, S -3.9%, R +0.1%; r.avaflow failed, S: more than 2 % of the volume lost or gained; R: more than 2 % of the volume lost or gained); C3 at 30 m: cannot tell (serac right, S -1.6%, R +0.3%; r.avaflow failed, S: more than 2 % of the volume lost or gained); C4 at 60 m: cannot tell (serac right, S -0.0%, R -0.9%; r.avaflow failed, S: more than 2 % of the volume lost or gained; R: more than 2 % of the volume lost or gained); C4 at 30 m: cannot tell (serac right, S +0.0%, R +0.2%; r.avaflow failed, S: more than 2 % of the volume lost or gained; R: more than 2 % of the volume lost or gained).
- **D.** D1 at 30 m: cannot tell (serac right, median -6.8% (-7.1%, -6.6%, -6.6%, -7.4%); r.avaflow failed, 0: more than 2 % of the volume lost or gained; 1: more than 2 % of the volume lost or gained; 2: more than 2 % of the volume lost or gained; 3: more than 2 % of the volume lost or gained); D2 at 30 m: cannot tell (serac right, median -8.6% (-7.3%, -7.1%, -9.9%, -10.5%); r.avaflow failed, 0: more than 2 % of the volume lost or gained; 1: more than 2 % of the volume lost or gained; 2: more than 2 % of the volume lost or gained; 3: more than 2 % of the volume lost or gained); D3 at 30 m: cannot tell (serac wrong, median -19.4% (-22.1%, -17.0%, -10.8%, -21.8%); r.avaflow failed, 0: more than 2 % of the volume lost or gained; 1: more than 2 % of the volume lost or gained; 2: more than 2 % of the volume lost or gained; 3: more than 2 % of the volume lost or gained).
- **F.** F at 15 m: cannot tell (serac right, depth error 8.6%, 5.1%, 3.0%; r.avaflow failed, run: more than 2 % of the volume lost or gained).
- **G.** G at 60 m: cannot tell (serac wrong, 20 degrees against 0: +67.7%; r.avaflow failed, 0: not run; 20: not run); G at 30 m: cannot tell (serac wrong, 20 degrees against 0: +21.1%; r.avaflow failed, 0: more than 2 % of the volume lost or gained; 20: more than 2 % of the volume lost or gained).
- **H.** H at 15 m: cannot tell (a run failed); there is no truth here.

Sizes without a verdict:

- C1 at 15 m, serac, no verdict: S -0.4%, R +0.4%
- C1 at 15 m, r.avaflow, no verdict: S: more than 2 % of the volume lost or gained; R: more than 2 % of the volume lost or gained
- C2 at 15 m, serac, no verdict: S -0.4%, R +0.4%
- C2 at 15 m, r.avaflow, no verdict: S: more than 2 % of the volume lost or gained; R: more than 2 % of the volume lost or gained
- C3 at 15 m, serac, no verdict: S -0.7%, R +0.5%
- C3 at 15 m, r.avaflow, no verdict: S: more than 2 % of the volume lost or gained; R: more than 2 % of the volume lost or gained
- C4 at 15 m, serac, no verdict: S +0.0%, R +0.1%
- C4 at 15 m, r.avaflow, no verdict: S: more than 2 % of the volume lost or gained; R: more than 2 % of the volume lost or gained
- D1 at 60 m, serac, no verdict: median -19.5% (-19.1%, -19.1%, -19.9%, -19.9%)
- D1 at 60 m, r.avaflow, no verdict: 0: more than 2 % of the volume lost or gained; 1: more than 2 % of the volume lost or gained; 2: more than 2 % of the volume lost or gained; 3: more than 2 % of the volume lost or gained
- D1 at 15 m, serac, no verdict: median -2.5% (-2.5%, -2.5%, -2.2%, -2.5%)
- D1 at 15 m, r.avaflow, no verdict: 0: more than 2 % of the volume lost or gained; 1: more than 2 % of the volume lost or gained; 2: more than 2 % of the volume lost or gained; 3: more than 2 % of the volume lost or gained
- D2 at 60 m, serac, no verdict: median -18.4% (-14.1%, -19.2%, -22.4%, -17.5%)
- D2 at 60 m, r.avaflow, no verdict: 0: more than 2 % of the volume lost or gained; 1: more than 2 % of the volume lost or gained; 2: more than 2 % of the volume lost or gained; 3: more than 2 % of the volume lost or gained
- D2 at 15 m, serac, no verdict: median -4.4% (-3.8%, -3.6%, -5.0%, -5.0%)
- D2 at 15 m, r.avaflow, no verdict: 0: more than 2 % of the volume lost or gained; 1: more than 2 % of the volume lost or gained; 2: more than 2 % of the volume lost or gained; 3: more than 2 % of the volume lost or gained
- D3 at 60 m, serac, no verdict: median -34.2% (-43.2%, -35.4%, -33.0%, -30.3%)
- D3 at 60 m, r.avaflow, no verdict: 0: more than 2 % of the volume lost or gained; 1: more than 2 % of the volume lost or gained; 2: more than 2 % of the volume lost or gained; 3: more than 2 % of the volume lost or gained
- D3 at 15 m, serac, no verdict: median -8.6% (-5.0%, -10.2%, -9.8%, -7.4%)
- D3 at 15 m, r.avaflow, no verdict: 0: more than 2 % of the volume lost or gained; 1: more than 2 % of the volume lost or gained; 2: more than 2 % of the volume lost or gained; 3: more than 2 % of the volume lost or gained
- H at 60 m, serac, no verdict: arrival 2400 69.0, arrival 3600 143.0, arrival 4800 223.0, depth 2400 13.1, depth 3600 11.3, depth 4800 10.3
- H at 60 m, r.avaflow, no verdict: not run
- H at 30 m, serac, no verdict: arrival 2400 75.0, arrival 3600 149.0, arrival 4800 225.0, depth 2400 16.1, depth 3600 14.0, depth 4800 12.8
- H at 30 m, r.avaflow, no verdict: more than 2 % of the volume lost or gained
- H at 15 m, serac, no verdict: arrival 2400 77.0, arrival 3600 149.0, arrival 4800 223.0, depth 2400 16.6, depth 3600 14.6, depth 4800 13.4
- H at 15 m, r.avaflow, no verdict: more than 2 % of the volume lost or gained
