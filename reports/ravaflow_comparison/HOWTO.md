# From the plan to the result, step by step

The rules are in `PREREGISTRATION.md`. AI agents wrote all of this and no person has reviewed it. r.avaflow was first run by serac on 31 December 2026; section 11 of the plan says what had to be mended.
Run everything from the top of the repository, on one machine, with nothing else heavy running. `run` below stands for `python scripts/runout_comparison_run.py`.

1. **Look first.** `run show --all --zeta xi` prints every parameter of both programs and starts nothing. *INFERRED* marks what the manual does not say in so many words.
2. **Register** (the owner, or a session that is told to). Section 8 of the plan has the conditions. Name there, by at least ten characters, the commit that holds the solver version that is not in this tree. Change `PROPOSED` to `REGISTERED`. Then:
   `cd reports/ravaflow_comparison && shasum -a 256 PREREGISTRATION.md > PREREGISTRATION.sha256`, and commit both files in one commit. Any later change to the plan is an amendment: it says what had been seen, and the hash is made again.
3. **Make the grids:** `python scripts/runout_comparison_grids.py write`, a few seconds, 40 MB. If it lists a file as wrong, stop, and do not use `--new-list`: the code that makes grids has changed since the checksums were committed.
4. **Build the container:** `docker build -t serac-ravaflow:local infra/docker/ravaflow` (built on 31 December 2026: 2.5 GB, a few minutes). Needs 15 GB of disk, Docker and the network. Put the download into `data/manifest.jsonl`. Never publish the image, and commit nothing of r.avaflow's. Prefer an image for this machine's own processor: if it is emulated, the times cannot be compared and nothing is recommended.
5. **Probes:** `run probes --container IMAGE`. If revision 7 cannot be built: `--release "4.0G revision 6"`, and the plan needs the words `Amendment: revision 6 of r.avaflow is run.`
   - *"r.avaflow was not reached"*: the container, GRASS or the name of the command is at fault. Mend it and start again; nothing was counted.
   - *"crashed"*: `log` in `rows.jsonl` has the last lines. If it rejects an option, our translation is wrong: amend section 3, mend the code, and start again.
6. **Compare the parameters** in `parameters/` with those of `run show P1-60m P2-60m P3-60m P4-east-60m P4-north-60m`. In the second round add `--zeta "xi/g"`. A value that differs, or friction values in another order, means: amend, mend, back to 5. Also look whether pictures are switched on (flag `v`): they would add to its time.
7. **Decide:** `run decide --echo-read` writes `probes.json`.
   - *"repeat": true*: do 5 to 7 once more. P1 and P2 then get the other friction value.
   - *"stop"*: no case may run. Find out why; if only r.avaflow's source can tell, whoever opens it does not work on serac's solver. Amend the plan with what was found, mend the code, remove `probes.json` in the same commit, back to 5. All probes then run again, because the plan has another hash.
   - *"empty": "an empty cell is dry ground"*: the plan needs an amendment with these words, or the next steps refuse: `Amendment: an empty cell in r.avaflow's grids is dry ground.`
   - Commit `probes.json`, `rows.jsonl` and `parameters/`. The next steps ask for it. From now on neither the image nor what r.avaflow is told may change.
8. **serac, both versions:** `run serac --all`, then `run serac --all --solver COMMIT`. An hour or two each, by estimate.
9. **r.avaflow:** `run ravaflow --all --container IMAGE`. Up to 11 hours by estimate, or more.
10. **Times:** `run serac --timing`, the same with `--solver COMMIT`, and `run ravaflow --timing --container IMAGE`. Without them nothing can be recommended.
11. **Result:** `run result` writes `RESULT.md`. Commit it with `rows.jsonl` and `parameters/`, whatever it says, and edit `infra/docker/ravaflow/README.md`.

**Commit `rows.jsonl` and `parameters/` after each step.** Rows that were committed and are gone stop everything.
**When steps 8 to 10 are interrupted,** see that no container `serac-ravaflow` is still at work (`docker ps`), then give the same command again: a run that worked is skipped, one that failed is repeated once, and one that left no row starts anew. Say in the result if that happened.
**"refused"** says why, and nothing was started. *Files differ from the commit*: commit them first. *Core-hours used*: the plan stops there; `run result --unfinished` counts what is left as failed. After `RESULT.md` is written nothing more is run.
**If r.avaflow's output cannot be read** during step 9, its folder stays in `work/r.avaflow/` and the other runs go on. Mend the reader, commit, give the command again: it reads the folder and does not start that run anew. Do not change a limit. **Never** delete rows, change a setting to rescue a run, or look at readings before step 11.
