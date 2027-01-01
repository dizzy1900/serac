# AGENTS.md

For any AI agent working in this repository.

1. Read `CLAUDE.md` first. Its rules apply to every agent, not only to Claude: no invented data, unknowns
   stay `null`, a source on every record, tests that run offline, and a list of things never to claim.
2. Then read `docs/HANDOVER.md`. It says where the project stands, what is open, what to do next, and which
   decisions belong to the owner.
3. `docs/NEXT_WORKFLOWS.md` has the next pieces of work, each with its steps, commands and stopping points.
   `docs/OWNER_DECISIONS.md` has the questions only the owner may answer.
4. `RELEASE_STATUS.md` is the full ledger of what works and what does not. It prints arrival times at Langtang,
   which nobody may read while choosing a grid, a bed or a parameter. `docs/KNOWN_GAPS.md` gives each gap in
   one line without them.

Merge with a merge commit only, never squash or rebase: the git history proves that plans came before
results. End each commit with a `Co-Authored-By:` line that names the model that wrote it.
