# Finer elevation data and the two river beds

For a reader who does not work on the model. 1 January 2027. AI agents (Claude) wrote this and did the
work behind it, and **no person has reviewed it.** The full account is in
[`reports/bed_evidence/RESULTS.md`](../reports/bed_evidence/RESULTS.md); the rules, written before
anything was compared, are in [`reports/bed_evidence/PLAN.md`](../reports/bed_evidence/PLAN.md); the
list of everything that was found is [`reports/bed_evidence/SOURCES.md`](../reports/bed_evidence/SOURCES.md).
It follows [Measured river levels and the two river beds](RIVER_LEVELS.md).

## Why this was done

Two repaired river beds exist, `patch-breach` and `lower-of-two`. In places they differ by more than
100 m. Asked on 1 January 2027 which one may carry the runs, you answered: wait for more evidence.
The satellite river levels could show that a bed is too high. They hardly test whether a bed was cut
too deep, and four of the nine suspected barriers have no level at all.

Every bed is made from elevation data with cells of 30 m. This work looked for elevation data with
finer cells, made from other measurements, that could look into the gorges.

## What was found

**Nothing that could be used. No finding about a bed came out, and no bed is recommended.**

- **One family of finer data covers the whole corridor and is independent of the beds' sources:**
  NASA's "High Mountain Asia" elevation models with cells of 8 m, made from pairs of satellite
  pictures of 2002 to 2016. Over the corridor there are 53 dated strips and a mosaic of them.
- **They need a free NASA account.** Without one the data address leads to NASA's login page. This
  work may not make an account or log in, so it stopped there. No open copy exists on the six other
  hosts that were tried.
- **One open product is made from those strips**, "NepalDTM v2.1", by one author, published in
  November 2026 with a paper that has not been reviewed. It was **not used**, for reasons given
  below. Whether it may be used is your choice.
- **Four small laser scans from the ground** (2015 to 2016, after the earthquake) are open. They were
  fetched later the same day, and **they tell nothing** (next section).
- Everything else needs an account or a purchase, lies in the Langtang side valley, or is made from
  the same four sources as the beds. No surveyed cross-section of the river is published.

## The laser scans from the ground

**The laser scan from the ground tells you nothing about which river bed is right: it could not be
shown to lie where it says it lies, so by the rules it does not count, and it saw nothing at the one
place under it where the two beds differ by more than 15 m. Question Q3 stands exactly where it
stood, and the next evidence that could move it still needs the free NASA account.**

- One scan stands over the gorge below km 45. The rule for it was written before anybody saw a height:
  it must fit the radar's ground on the slopes, to 3 m in height and 16 m sideways. It stands 3.7 m too
  low, so it is refused. It also seems to lie 15.9 m to the side, just inside the limit. Why is not known.
- The other three have too little radar ground under them to be checked, so they are refused too. They
  have no height at the river at any of the judged places.
- **Even an accepted scan would have said nothing.** It reaches the river only between about km 47.3 and
  48.1. Of the ten judged places under its outline it has heights at one stretch, km 47.4 to 47.6, and there
  the rules allow no finding, because the map shows a hydropower tunnel in the rock beside the river. The rule
  was made for dams and counts every hydropower work.
- Its heights, looked at apart from the rules: near km 47.7 both beds lie a few metres above the lowest
  surface seen, and there the two beds are nearly the same. So that does not help you to choose either.
- The data page and the public registry say the data are free to use (CC0); the report inside the
  data says "Not Provided". So no point of the scan is in this repository.

Details: [results, section 14](../reports/bed_evidence/RESULTS.md).

## What can be said without the data

NASA publishes a small shaded picture of each file without a login. A picture holds no height. It
shows only where a file has data at all. Laid on the river:

- at every one of the 115 places that the plan judges, strips have some data on at least three
  different days. So an account may give the two independent looks that the plan asks for;
- where the two beds differ most (km 5.9 to 6.8 and km 0.5 to 1.0) there are 9 and 12 such days.
  Between km 12 and km 44, where most barriers are suspected, there are 3 to 6;
- at three of the nine barriers (km 35.1, 36.3, 38.8) only one of those days is outside winter, and
  that strip has data in a small part of the place; at km 24.3 there are two. Snow can look like a
  wall, so evidence for a *real* wall would be thin there.

**These figures are the most that an account could add, not what it will add.** One pixel of a
picture is 53 m wide for a strip and 162 m for the mosaic; a gorge floor can be narrower. Whether a strip saw the
floor of the gorge, and not a gap or a shadow, is not known until the data are read. The makers
say that pictures were first laid onto an older 30 m model; where that model is wrong by a hundred
metres the method may fail and leave a gap. That would be at the very places in question.

## What it means for the two beds

Nothing new, also after the laser scans. Nothing found speaks for or against `patch-breach` or `lower-of-two`. What the river
levels said stands as it was ([RIVER_LEVELS.md](RIVER_LEVELS.md)).

The plan's own rule also says: even with the finer data, no bed can be *recommended* by it while no
bed passes rule R3a on both grids, and none does. The finer data could speak *against* a bed at a
place, call a suspected barrier false or real, and so narrow your choice. They could not make it.

## If you want the 8 m data: what you would have to do

Nobody has done any of this. The command has never run with a token, so its first real run may
fail and need a fix by an agent.

1. **Make a NASA Earthdata account.** Go to `https://urs.earthdata.nasa.gov/users/new`. The form asks
   for a user name, a password, your name, an e-mail address, your country and what kind of user you
   are. It is free. NASA's privacy notice is linked on that page.
2. **Read the terms of the data.** There are three, and the first two are short:
   - NASA's record of the 8 m models says: "These data are available to use provided that you cite
     the data according to the recommended citation … and follow the DigitalGlobe copyright and NGA
     NextView license guidance … for proper attribution and sharing of all image data."
   - the citation rules: `https://nsidc.org/about/data-use-and-copyright`
   - the NextView guidance that the record links to:
     `https://cad4nasa.gsfc.nasa.gov/images/NextViewLicenseGuide.png`. **This address did not answer
     when it was tried, so the agent has not read it.** It governs the satellite pictures; the record
     applies it to "image data". Whether figures derived from the elevation models may be published
     in this public repository should be clear to you before they are committed.
   - After the first login NASA may ask you to approve the data centre's application or a further
     page of terms. **That could not be checked without an account.**
3. **Make a token.** Log in, open `https://urs.earthdata.nasa.gov/profile`, choose "Generate Token",
   then "Show Token". NASA's help page says a token is valid for 60 days and that you can hold two.
4. **Give the token to the command, not to a file and not to an agent.** In a terminal, in the
   repository:

   ```
   read -s EARTHDATA_TOKEN && export EARTHDATA_TOKEN
   uv run python scripts/bed_evidence_earthdata.py --dry-run
   uv run python scripts/bed_evidence_earthdata.py
   ```

   The first line lets you paste the token without showing it. The second says what would be loaded
   and how large it is, and needs no token. The third loads it: windows of the 8 m strips along the
   river (about 283 MB by the dry run), and the original laser data of ICESat-2 and GEDI cut to the
   river (about 375 MB, a guess). **With its default limit of 400 MB it loads only part:** by the dry
   run 94 of the 134 windows, the dated strips newest first, so the oldest strips and the mosaic are
   left out, and 70 of the 168 laser passes. `--limit-mb 700` would load all; the computer had about
   8 GB free on 1 January. The command takes the token out of everything it says and writes, sends it
   only to two NASA hosts, and asks for nothing dated on or after 26 August 2026.
5. **Then one more command gives the answer.** It needs no login. `../bed-work` may be any empty
   folder outside the repository:

   ```
   uv run python scripts/bed_evidence_answer.py --dry-run
   uv run python scripts/bed_evidence_answer.py --work ../bed-work
   ```

   The first line lists the steps. The second runs them: it loads the 30 m tiles that serac's ledger
   already names (up to 380 MB, from public addresses), rebuilds the two beds to check that they are
   the ones on record, ties each 8 m strip to open ground, and writes for every place and every
   suspected barrier what the strips say, or `null` with the reason, into
   `reports/bed_evidence/heights.json`. The laser data go into `laser.json`. It decides nothing for
   you and can recommend no bed. **Settle the NextView question of step 2 before you commit those files.**
6. You can delete the token on the profile page afterwards.

**How far the reading part can be trusted.** It was written on 1 January 2027, before any real height
was held, so that it could not be bent to a wished answer. It was tried on made-up valleys whose truth
is known ([results, section 11](../reports/bed_evidence/RESULTS.md)). A second agent got several
wrong verdicts out of it; they were mended, one kind is left: a deck or roof over more than 120 m of
river that no map shows is called a real wall. So look at a picture of a place before you believe a
"real". It often said "I cannot tell": at every gap, at every filled gap, under snow and at a lake.
Made-up valleys are kinder than real ones. Expect many places to
stay `null`.

**The whole command was tried once more in a later review** ([results, section 13](../reports/bed_evidence/RESULTS.md)),
with made-up strips on the real river line and one of the two beds as the truth. It gave no wrong
verdict on a bed. Two things to know when you read its answers:

- **"agrees" means the typical height of a place is within about 15 m.** Inside such a place a bed can
  still lie tens of metres too deep or too high over 200 m of river;
- **all nine suspected barriers stayed `unknown`** in every trial, also a real wall 45 m high. So
  expect help with the question which bed is nearer, and little help with the barriers.

The account costs nothing. A Sentinel-1 download in this project uses the same kind of account
([CREDENTIALS.md](CREDENTIALS.md)).

## Choices that are yours

None of these is answered here.

1. **Make the account, or not.**
2. **May NepalDTM v2.1 be read?** It is open and would need no account. Against it:
   - the plan written beforehand uses only data measured before 26 August 2026. The satellite
     pictures in this product are from 2002 to 2016, but each strip was shifted to fit laser
     measurements whose dates are not given, and the product was made in November 2026. A few late
     laser points would hardly move it. It cannot be shown that there are none;
   - where it differs from the 30 m data by more than 40 m and only one strip saw the ground, it
     uses the 30 m data instead. At the suspected walls that may be exactly the case;
   - it is one combined picture without dates, so by the plan it is one witness and could decide no
     place alone. It could show where to look.
   If you allow it, the plan needs an amendment that says how it is read, before a height is opened.
3. **May the records about the event be opened for their older elevation models?** Several public
   records about the event of 26 August 2026 carry, by their titles, elevation models of the source
   area from 2019 and 2022 and composites of 2012 to 2016. The agents opened none of them, because
   you still answer some questions blind. By their titles they concern the mountain, not the gorge.
4. **Ask for data that are not public.** A 2 m product of the same kind exists (EarthDEM) and is
   released only to researchers funded by the United States government. A hydropower engineering
   company published drone pictures of Rasuwagadhi to Timure and of Simle to Betrawati, taken in
   September 2025 by their own statement; the surface models behind them are not published. Nobody
   was contacted.

## How sure is this

- Two agents searched for one day. Two sites could not be searched: the data centre of the Tibetan
  Plateau, and Zenodo's own search, which was down. Something may exist that was not found.
- Where each source has data comes from its stated outline or from small pictures, not from the data.
- Licences were read on public pages. One licence page did not answer.
- A second AI agent tried to refute this work. The result above held. It found faults in the rules
  for reading the data, in the command (as first written, a failed request could have carried the
  token into a file that is committed) and in this page's figures on days. They were corrected
  before any data were read; the corrections themselves were checked only by the agent that made
  them ([results, section 10](../reports/bed_evidence/RESULTS.md)).
- **Unknown, as before:** the true level of the river bed in the gorges.
