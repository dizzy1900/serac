# Your questions on one page

> **If you will draw the source outlines, stop here** (the person who traces where past slides broke away) and read `docs/SOURCE_OUTLINES.md` only.

serac is a research model of avalanches of rock and ice and the floods that follow. It warns nobody today. AI agents wrote it and this page, and no person has reviewed it.
**Yes always means: do what this page recommends.** Otherwise say no, or what you want instead: "Q26 yes", "Q17 no". The numbers are only names. Leave out what you do not want to decide. Costs and risks are in [the long page](OWNER_DECISIONS.md).
**"Blind"** means: answer without having looked at how far or how fast the model or the real flow went at Langtang. This page and the long page are safe to open, but not every page the long page links. **Do not open** the repository's front page, `RELEASE_STATUS.md`, `docs/HANDOVER.md`, the Langtang event record, reports the long page does not link, the "Files changed" and "Commits" tabs of pull requests, the description of pull request 43 and its ADR-0032, `ASSET_VALUES.md`, or the map files in `data/fixtures/osm/`.
The model needs the ground under the river. Two repaired versions of that ground exist, the two **river beds**, and in places they differ by more than 100 m. **"Waiting: 2"** means that two open problems name this question as what they wait for; an answer does not mend them by itself. This repository is public, so give no names of people and no prices.

## Two things that are not questions

- **A free NASA account** ([how](BED_EVIDENCE.md)) is needed for finer ground heights, one more piece of evidence on the river beds. You would make it and run the fetch yourself; agents may not. Answer Q28 first; if yes, fetch only after an agent says that the changed rule is written down. Never paste the account's key into chat or a file.
- **The licence of those heights.** Nothing to do today. Nothing made from them should go into the repository before somebody has read the terms of the satellite pictures they come from and you have agreed; that page did not answer when it was tried.

## Sitting 1: before something else happens

- **Q26**, before 7 January. Is serac only research for now, with nobody relying on it for a warning? *Recommended:* yes. Its four-day test then runs as written, and serac tells the public nothing. *If no:* say what kind of body should rely on it. That needs the agreement of the authority that may warn there, and a way to reach people, which serac does not have. Waiting: 2.
- **Q28** (blind). A water tunnel of a power plant runs under the ground beside the river, and the rule for comparing the river beds treats it like a dam: no ground heights are judged near it. Use the heights there after all, except where something built stands on the surface? *Recommended:* yes. It loosens a rule after seeing what the rule closes, and will not open the two places that matter most to the choice: near km 48 of the river another project's site closes it, and near km 17 a real dam does. *If no:* those stretches say "cannot tell" for good. Waiting: 2.
- **Q27** (blind). Where the floor of a valley rises, the model can show the flow late, early or not at all. Shall an agent now make the model warn beside such places? *Recommended:* yes. An agent is already trying for a better version of the model; whether you take that one is asked when its result is there, and is not part of this question. *If no:* the faults stay written down and nothing warns. Waiting: 1.

## Sitting 2: the force of a slide, read from earthquake recordings

- **Q14** (a) Mend the estimate of a slide's mass before running that part's new test? A later plan for that mend was written and advises against running it, so "stop this part" is a fair answer, too. *Recommended:* yes (mend first), unless you have a use for the force without the mass; serac has none. *If no:* say "run the test", which uses up recordings kept unseen and is expected to fail on the mass, or "stop". (b) Keep giving no direction of the slide until new recordings have been tested? *Recommended:* yes. *If no:* a direction is given when an older check of the slope passes. (c) Count one test slide as already seen, because its recordings were used before? *Recommended:* yes. *If no:* it counts as unseen. The long page says a seismologist should check all three; none is there. Waiting: 30.
- **Q15.** Recordings of ten slides kept for that test may have been loaded earlier. Delete any copy and say so in the plan? *Recommended:* yes. *If no:* any copy stays where somebody may look (nobody has looked whether one exists). They can be fetched again. Waiting: 0.
- **Q18.** Stop planning another landslide detector for now (two did not pass), and first seek live data from three stations near one valley? *Recommended:* yes. A letter is drafted; you would send it, agents contact nobody. Open live stations in the Himalaya are too far apart for any design. *If no:* agents plan a third one, which must decide within three minutes. Waiting: 14.

## Sitting 3: rules and texts

- **Q30.** May agents propose corrections to their rule book, `CLAUDE.md` (one wrong sentence, the list of helper roles, some counts and lists), and add one missing check of the landslide detector, each shown to you and void until you accept it? *Recommended:* yes. The check will fail, and the tests on GitHub stay red until you accept that by name. *If no:* both stay as they are. Waiting: 2.
- **Q21.** Part of Q30: correct one wrong sentence in that book about the placeholder detector. *Recommended:* yes. Nothing more to answer if you said yes to Q30. Waiting: 1.
- **Q31.** What alerts say, today only in tests. (a) Add to every alert: "Places that are not named here were not assessed or were not reached in the model. That does not mean that they are safe"? (b) Leave as it is that a flood from a broken dam, when nobody can date it, is announced for six hours after the forecast, however old the event is? *Recommended:* yes to both. *If no:* (a) silence about a place can be read as safety; (b) an old event no longer raises it, and a late forecast about a real dam would not either. Waiting: 2.
- **Q29.** Move the comparison with the real Langtang event off the repository's front page to a page of its own? *Recommended:* yes. Do not open the front page until an agent has moved it and a second one has checked that. *If no:* it stays under a warning, where you may see it by accident. Waiting: 1.
- **Q24.** Add to every forecast from now on that a real flow may come sooner than the earliest time shown, and may reach places not shown? *Recommended:* yes. Saying for each place why no limits can be given waits until the published format changes anyway. *If no:* forecasts keep only their present label, "unqualified". Waiting: 1.

## Sitting 4: data and money

- **Q23** (no money). Another flow model was to check serac's, and failed because the maps we gave it have too narrow an edge, where it gains or loses water. Widen the edge and run it again, after one trial case? *Recommended:* yes. This changes the set-up after a failure was seen, and takes more than 20 hours of computing. *If no:* serac stays unchecked by another model; you can also ask for another program instead. Waiting: 3.
- **Q16**, costs of power plants and other works. (a) Leave prices of different years unadjusted until a sourced price index exists? (b) Keep the guess, marked as one, of how a plant's value splits between its two parts? (c) Stop making up a value from a plant's size where nobody has searched for its cost? *Recommended:* yes to all three. *If no:* say which. Waiting: 2.
- **Q17.** Wait, and do not order free satellite data of more than 5 GB to look again at the slopes? *Recommended:* yes, because it only re-examines a known event. *If no:* the order is placed, Langtang first. Waiting: 6.
- **Q19.** Accept the plan for a list of slopes that could fail, to be built later? *Recommended:* yes; building takes under 400 MB and no money, and its own test will probably not settle anything. *If no:* the plan stays a proposal. Waiting: 0.

## Sitting 5: the test against past events (it stands still until somebody draws the outlines)

- **Q11** (blind). The test's ground has hollows that do not exist, which disturb the flow. (a) Leave them in and only say so? *Recommended:* yes. (b) Still run the check against Langtang on that ground, with a note? *Recommended:* yes. *If no:* (a) agents try once to fill them; (b) the check is reported as not done. Waiting: 0.
- **Q12** (blind). (a) Count extra runs of the test in its computing budget? *Recommended:* yes. *If no:* only the main runs have to fit, and the true cost stays hidden. (b) How large may that budget be? Answer (a) first. Then ask for (b): the long page shows the computed cost, and knowing it could steer your answer to (a). Waiting: 0.
- **Q13.** Will you try to get, from a library or its authors, the paper that may settle when the 2021 Chamoli flood reached one place? *Recommended:* yes, and buy nothing yet. *If no:* one rule of the test can only end "inconclusive". Waiting: 0.

## Nothing to answer today

- **Q3** (blind). Which river bed may carry the runs. You said: wait for more evidence. It holds up the first forecast. Three smaller choices come with it (more sources of ground heights); the long page lists them under Q3. Waiting: 19.
- **Q4** (blind, after Q3). Squares of 30 or 60 m in the model, and how much computing. A timing test comes first. Waiting: 10.
- **Q5** (blind, after Q4). What proof is enough for faults of the model whose effect cannot be measured. A specialist should sign the answer, and there is none: you said to go on without one, and can change that any day. Waiting: 3.
- **Q10** (blind). What counts as the model passing each condition of the test. It waits for a specialist, too. Waiting: 1.
- Also yours, with no hurry: free accounts for weather and satellite data, described in `docs/CREDENTIALS.md`.
