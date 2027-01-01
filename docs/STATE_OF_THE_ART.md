# serac beside the state of the art

Search of 31 December 2026, by an AI agent (Claude). A second AI agent then tried to refute it, and 13 points were corrected. **No person has reviewed this page.** It compares serac with published methods and with systems that really run, and ends with
[a ranked list of work](#what-to-do-ranked). About fifteen minutes.

> **Before you follow links.** This page prints no arrival time or reach at Langtang. Sources marked † do. If you still have to answer the blind questions of
> `docs/OWNER_DECISIONS.md`, do not open them. If you will draw source outlines, stop here.

## In short

1. **serac warns nobody, and none of its models is validated on events.** The systems below that did help people worked with **instruments near the slope or the river, and people who decide**. None that we found rests on a runout model running live after a seismic detection, which is serac's design.
2. **The most promising gain is an alarm in the valley, and serac has never compared one.** In Tibet geophones, cameras and a water-level gauge flagged ten collapses and flows of the kind serac is about. That is one site, and nobody has published how many people such an alarm saved.
3. **A faster detector alone would not have been enough at Langtang.** The official text message reached 679,295 phones after the upper gauges were gone. It was generic and in one language, and phone calls from upstream arrived first for some people. A model study says many people had no complete route to safety.
4. **serac wrote its own version of three things that exist in the open:** a runout solver (r.avaflow, D-Claw), a force inversion (lsforce) and a loss engine (CLIMADA). Its records said that r.avaflow cannot be obtained. **That was already wrong when it was written,** and was corrected after this search (gap 160).
5. Where serac can show something better, it is in how it works (rules fixed first, refusals, sources), not in what it achieves.

**How to read the tables.** "Gap" says what is missing most: data, method, stations, people or proof. "Like with like" says whether the numbers may be compared at all: mostly they may not.
In the source list, F means that parts of the full text were read, A the abstract only, P an official or company page, N news.

## L0: which slopes deserve attention

| Reference | What it achieves, on what test | serac | Like with like? | Gap |
|---|---|---|---|---|
| [Hanging glaciers of the Alaknanda basin](https://doi.org/10.1038/s44304-026-00205-8) (F) | 219 glaciers mapped, with ice volume, r.avaflow runs and people exposed downstream. Not tested against failures | a design (ADR-0023), nothing built | no: serac has no result | method, proof |
| [Rock and ice avalanches of High Mountain Asia](https://doi.org/10.1007/s10346-024-02421-7) (A) | 60 large events with 23 possible factors. 86 % began on slopes steeper than 30° | uses the same list, and plans relief as its only candidate order | no | data: too few events to test a ranking |

Nobody we found shows that such a ranking picks the next slope. The inventories tell where people are exposed, and that is worth having without a ranking.

## L1: slopes that move

| Reference or system | What it achieves, on what test | serac | Like with like? | Gap |
|---|---|---|---|---|
| **Blatten, Switzerland, 2025** ([review](https://doi.org/10.1038/s43247-026-03352-y), F) | movement seen from the village, radar brought in quickly, about 300 people evacuated on 19 May, nine days before the collapse. One person missing | satellite watch, no current result | no: one slope, on the ground, already suspected | people, instruments |
| **Veslemannen, Norway** ([Kristensen et al. 2021](https://doi.org/10.1007/s10346-020-01609-x), A) | five years of monitoring, 16 red alerts with evacuation, then failure of 54,000 m³ in 2019. So most evacuations came without a failure | none | no | people |
| **Failure-time method** ([Leinauer et al. 2023](https://doi.org/10.1038/s43247-023-00909-z), A) | 14 past failures replayed, time found within −1 ± 17 h with dense data, **after** acceleration had begun | gives no failure date, on purpose | no | data: needs instruments on the slope |
| **Routine 12-day satellite radar** ([Sah 2026](https://doi.org/10.31223/X58J72), preprint, A) | routine products of single image pairs showed no precursor at Langtang or Chamoli. Published precursors all came from series over years | a series over years, with optical tracking; no current result | no: single pairs against a long series | method, data |
| **Chamoli in optical images** ([Van Wyk de Vries et al. 2022](https://doi.org/10.5194/nhess-22-3309-2022), A) | the block moved more than 10 m in the five years before. Found afterwards. The authors say that the timing "could likely not have been forecast from satellite data alone" | the same kind of tracking; its first test was withdrawn | **closest**: same slope and method, but they knew where to look | method, proof |
| **NISAR radar at Langtang** ([Kutoğlu et al. 2026](https://doi.org/10.3390/rs18213727), A; [Meena 2026](https://doi.org/10.5194/egusphere-2026-5462), preprint, A) | the first reports movement before the event. The second finds none that stands out from its surroundings | NISAR only listed, never fetched | no | proof: contested |

Warnings that worked came from instruments on a slope that somebody already suspected. Satellites have shown a slope moving years before it fell, once people knew where to look, but not when it would fall. None of it supports predicting a collapse from satellites, and serac does not claim that.

## L2: seeing that it has happened

`docs/DETECTOR_OPTIONS.md` has the wider list of regional detectors. This table keeps the systems in use and adds alarms in the valley, which that study left out.

| Reference or system | What it achieves, on what test | serac | Like with like? | Gap |
|---|---|---|---|---|
| **Sedongpu, Tibet**: alarm in the valley ([Yang et al. 2023](https://doi.org/10.5194/nhess-23-3015-2023), F) | flagged 3 collapses that blocked the river and 7 smaller ones. From May to December 2022, 12 signals passed the threshold: 9 collapses, 1 earthquake, 2 false. **The threshold was then chosen from those same signals**, and none of the nine blocked the river much. Two experts check, then tell the local government. An earlier station was destroyed by the flow of 2021 | no trigger from a geophone or gauge | no: metres to kilometres away, not hundreds | **stations, people** |
| **Bondo, Switzerland** ([operator](https://www.geopraevent.ch/project/rockfall-and-debris-flow-monitoring-bondoval-bondasca/?lang=en), P) | radar gauges, seismometers and trip wires 2 and 4 minutes above the village. On 23 August 2017 roads closed by themselves "as scheduled". Eight people higher up were killed | none | no | stations, people |
| **Mount Rainier, USA** ([USGS](https://www.usgs.gov/volcanoes/mount-rainier/monitoring-lahars-mount-rainier), P; [Kramer et al. 2024](https://doi.org/10.1785/0220240112), A) | running since 1998 for volcanic mudflows: ground sensors and trip wires, automatic alerts to centres staffed day and night, then sirens. Designed to detect within 5 to 10 minutes. 25 broadband stations added. No large mudflow has tested it that we know of | none | no: a volcano with towns prepared for it | stations, people |
| **Illgraben, Switzerland** ([Chmiel et al. 2021](https://doi.org/10.1029/2020GL090874), A) | seismometers and machine learning: all 13 debris flows of 2020 found, no false alarm. One well-known torrent | M1 v0: 29 false alarms in 6 hours. v2: 2 of 6 groups found | no: a torrent with many events, not a rare collapse | data, stations |
| **Alaska**, regional network ([2024](https://doi.org/10.1785/0320230044), A; [centre's page](https://earthquake.alaska.edu/what-it-takes-catch-landslide-alaska), P; [2026 report](https://alaskapublic.org/news/alaska-desk/2026-07-23/alaskas-seismic-network-is-now-on-the-lookout-for-landslides-too), N) | 28 slides caught live from August 2023 to July 2025 with several dozen stations; about 200 now. On nine slides used to tune it: place within a few kilometres and a rough volume, from three minutes of records. No count of misses or false alarms. "It could be years" before it can feed a warning | same goal, no working detector | **closest**, but serac's test used stations about 1,700 km away | stations |
| **Chamoli replayed** ([Cook et al. 2021](https://doi.org/10.1126/science.abj1227), A) | a regional network saw every phase from up to 100 km, and "could have" warned within minutes. After the event, not live. A lake outburst in Bhutan in 1994 was also found in distant records ([Maurer et al. 2020](https://doi.org/10.1126/sciadv.aba3645), A) | refuses Chamoli: open stations too far | no: other stations | stations |
| **Force history of Blatten** ([Kang et al. 2026](https://doi.org/10.1038/s43247-026-03983-1), F) | **lsforce** explains 85 % of the records, from stations 33 to 110 km away | M2's default refused Blatten: 19 %, against its floor of 20 %. A later exploratory setting explains 39 %. M2 takes no station nearer than 0.5° (about 55 km) | partly: same event, other stations, band and Earth model | method, stations |

## L3: how far, how fast, and the lake behind the dam

| Reference | What it achieves, on what test | serac | Like with like? | Gap |
|---|---|---|---|---|
| **r.avaflow 4** ([Mergili et al. 2025](https://doi.org/10.5194/gmd-18-9879-2025), F) | three phases, lakes, erosion. Used for Bondo after the event ([2020](https://doi.org/10.5194/nhess-20-505-2020), A) and at Alaknanda | own one-phase solver, tested on made-up ground only | tried on 31 December 2026 on made-up ground, with one phase: **not done**, r.avaflow did not keep the volume there ([what came out](../reports/ravaflow_comparison/README.md)) | method, proof |
| **Past cases to forecast** ([Aaron et al. 2022](https://doi.org/10.1007/s10346-022-01939-y), A) | 31 rock avalanches refitted, two then treated as forecasts. Friction along the path dominates the error. An expert's judgement narrows it | the same idea with six sites, **not run** | no | proof, people |
| **Three models, one event** ([Barnhart et al. 2021](https://doi.org/10.1029/2021JF006245), A) | RAMMS, FLO-2D and D-Claw did about equally well at Montecito. The volume mattered more than flow properties | much work on the solver; 13 volume estimates at Langtang differ by more than ten times | no: another kind of flow | data (volume) |
| **Before Blatten** ([news](https://www.swissinfo.ch/eng/climate-adaptation/unstable-slopes-and-warming-peaks-scientists-race-to-understand-blatten-collapse/90574505), N) | a model of 10 million m³ run days earlier is said to have matched well. No paper found | nothing run before an event | no | proof, on both sides |
| **Breach of landslide dams** ([Peng and Zhang](https://doi.org/10.1007/s10346-011-0271-y); [Froehlich 2022](https://doi.org/10.1061/(asce)nh.1527-6996.0000545); neither read) | relations said to rest on 52 and 42 dams | [Costa 1985](https://doi.org/10.3133/ofr85560), fitted to nine | yes in kind, not scored side by side | method |

**serac's own simple laws are the only forecasts it has scored.** For all four arrivals at the two sites with times (Chamoli and Blatten), the band from the mean front speed of the other events overlaps what was observed. The upper end of a band is two to three times its lower end
(`reports/runout_benchmark/baselines.md`). That is weak evidence. Three of the four arrivals are one event. At the farthest point, about 24 km out, the middle of the band is far too early (563 s, against 879 to 1,663 s observed). Its simple laws for reach and area often miss.

## Warning people

| Reference or system | What it achieves, on what test | serac | Gap |
|---|---|---|---|
| **Nepal, 26 August 2026** ([news](https://www.spotlightnepal.com/2026/08/28/bhotekoshi-flood-warning-came-telephone/)†, [news](https://news.mongabay.com/2026/09/during-nepal-floods-decentralized-community-based-warning-saved-lives/)†, N; [preprint](https://doi.org/10.31223/x5hn5h)†, A) | officials learned of the flood by telephone; the river gauges were destroyed below their own alarm level. 679,295 messages, sent late for the upper valley, in Nepali only and without places. Informal calls came first for some. Officials say lives were saved farther down; nobody has counted | test messages in the CAP format, sent nowhere | people, method |
| **Escape in time?** ([Wang et al. 2026](https://arxiv.org/abs/2612.48382)†, preprint, A) | a model of 8,354 people: 48 % did not get out, most for want of a complete route. Very early warning **and** guidance raised success from 52 to 63 %. Beyond 50 km earlier warnings added nothing. In six other corridors, cut routes, late warnings and missing guidance each decided somewhere | nothing on routes | data, people |
| **Bhutan** ([study](https://www.ncl.ac.uk/press/articles/latest/2026/08/bhutanglofearlywarningsystem/), P; [press](https://asianews.network/nepal-flood-exposes-gaps-in-bhutans-early-warning-systems/)†, N) | sirens and gauges exist. At Lunana in 2019 and 2023 no siren sounded: once below the threshold, once the sensors were destroyed. In October 2026 a lake outburst led to alerts in India ([ICIMOD](https://www.icimod.org/press-release/bhutan-glof-triggers-downstream-alerts), search summary only) | none | people |
| **India after Chamoli** ([government, 2022](https://www.pib.gov.in/PressReleseDetailm.aspx?PRID=1812034), P) | at the Tapovan dam, watch by people, and automatic flood warning "under implementation at 6 locations". Later status only from the [maker](https://lotuswireless.com/blogs/ntpc-tapovan-vishnugad-flood-early-warning-system) (P) | none | proof: no public evaluation |
| **Vasundhara lake, India, 2026** ([news](https://www.etvbharat.com/en/bharat/early-warning-system-installed-at-vasundhra-lake-in-chamoli-enn26101404107), N) | a pilot with tilt, water-level and outlet sensors and a satellite link, for INR 6.1 million by a state institute. Firms had asked about INR 80 million | none | proof: a pilot |
| **Nepal's river forecasts** ([Smith et al. 2017](https://doi.org/10.5194/nhess-17-423-2017), A) | lead time in the Karnali from 2–3 to 7–8 hours. Rain floods, not collapses | none | method does not transfer to collapses |

CAP is not the missing piece. India's [SACHET](https://sachet.ndma.gov.in/) (P) uses it nationally. In Nepal it was [not in use](https://www.un-soff.org/wp-content/uploads/2025/08/Nepal-Country-Hydromet-Diagonistics.pdf) in 2025 (P), and the world weather body [is helping](https://wmo.int/media/project-update/wmo-strengthens-early-warning-services-nepal) (P) to introduce it.

## Loss

| Reference | What it achieves, on what test | serac | Gap |
|---|---|---|---|
| **CLIMADA** ([2019](https://doi.org/10.5194/gmd-12-3085-2019), [2021](https://doi.org/10.5194/gmd-14-351-2021), A) | damage of hurricane Irma close to what was reported; compares measures by cost | 0 of 14 assets costed | data: no depth, no curves for these assets |
| **Buildings hit by debris flow** ([Barnhart et al. 2024](https://doi.org/10.5194/nhess-24-1459-2024), A) | three models at Montecito. Only D-Claw with **momentum flux** (depth times speed squared) gave the right number of damaged buildings, and it named half of them correctly | four of five curves are assumptions, and all use depth alone | method, data |

No amount of loss accounting warns anybody. It comes last.

## Where serac is ahead, and can show it

- **Rules before results.** The benchmark's rules, its later changes and the simple laws to beat were committed before any model run (`reports/runout_benchmark/PREREGISTRATION.md`), and a test pins them. We did not look systematically for others who do this.
- **Refusals and withdrawals.** M2 refuses events it cannot resolve. M1's detection of Chamoli was withdrawn when it proved to be chance. The Alaska pages we read print no misses or false alarms; serac prints both.
- **Sources.** Every number of 14 event records has a source, and unknowns stay empty.

None of this makes a forecast better, and AI agents alone did and checked all of it.

## What already exists in the open

| serac's part | Open implementation | Licence | What adopting it takes |
|---|---|---|---|
| runout solver | **r.avaflow 4.0G**: [code on Zenodo](https://zenodo.org/records/14005917) (revision 6, 328 MB with data), and revision 7 of September 2025 on the [author's page](https://www.landslidemodels.org/r.avaflow/direct.php), without a registration step on the page | the Zenodo package is CC BY 4.0, but its code folder holds the GNU GPL, version 3 (read later on 31 December, gap 177) | Linux and GRASS GIS. Run it as a separate program. Better physics on paper; whether it is better **here** is not known |
| the same | **[D-Claw](https://github.com/geoflows/dclaw)** (USGS) | BSD-3-Clause | serac has built it once. It was far too slow in channels one to three cells wide that cross the grid (`reports/runout_range/REPORT.md`), so it needs finer cells |
| the same, for avalanches | **[AvaFrame](https://github.com/OpenNHM/AvaFrame)** ([paper](https://doi.org/10.5194/gmd-16-7013-2023), A), made with Austria's avalanche service | EUPL-1.2 | made for snow avalanches; good tests to borrow, less suited to 100 km of river |
| force inversion (M2) | **[lsforce](https://github.com/DOI-USGS/lsforce)** (USGS; [paper](https://doi.org/10.1785/0220210004), A), used in print for Lamplugh and Blatten | public domain, CC0 | a Python package that fetches the same Green's functions. **Probably the safer start**, because M2's default filter damages them (gap 82). The two were never compared on the same records |
| loss engine (M5) | **[CLIMADA](https://github.com/CLIMADA-project/climada_python)** | GPL-3.0 | keep it a separate program: its licence does not fit inside Apache-2.0 code. It brings no curves for Himalayan dams either |

## What to do, ranked

Ranked by lives, then by proof. "Agent" work costs little but its review by a person does not; costs to people are not known unless a figure is given.

| | Work | What it brings downstream | Evidence that it can work | Cost | Waits for | First step |
|---|---|---|---|---|---|---|
| **1** | **An alarm in one valley**: geophones and water-level gauges high up, two kinds at two places, a satellite link, and a named person who decides | minutes for the settlements below the instruments. Little or nothing for those nearest the source | Sedongpu: the one system on such flows with a count, its threshold fitted to the same events. Bondo closed roads once as designed. Rainier has run since 1998. No minutes gained or lives saved are published | one lake pilot in India: INR 6.1 million by a state institute, about 80 million by firms, upkeep perhaps over 10 million. Nothing found for a river | an operator with the right to build there. For the Lhende the best sites are in China | an agent's page comparing instruments, sites and failure modes for one valley that lies wholly in Nepal, for example the Marsyangdi. Then the owner looks for a partner |
| **2** | **What the message says and where people go**: short texts by place and language, routes and high ground, more than one channel | turns minutes into people who move | Langtang 2026 and Lunana show the failure. In the model study, routes, guidance or the minute decides, depending on the place. No trial of better texts was found | small for drafts; mostly time of local people | Nepal's hydrology department, disaster authority or a municipality, and speakers of the languages | the owner asks one of them what they need. An agent drafts a one-page question list |
| **3** | **Time bands from past events** for that valley: how long from source to each settlement, from published front speeds only | shows where an alarm can help and where only moving or refuges can | weak. A search of 31 December 2026 found 21 timed places in 13 valleys beyond 25 km, and **no band for any kind of flow** (`docs/ARRIVAL_TIMES.md`). Most were slower than the rule used up to 25 km | an agent's session; no computing | nothing, if it is not Langtang's valley. A person must check it before anybody plans with it | write the rule first, then the table for the valley of 1 |
| **4** | **A specialist's review and the source outlines**, then the benchmark | the first proof that a runout forecast is worth using, or that it is not | Aaron et al.: this kind of test can be done, and expert judgement helps | about two days of a specialist by our guess, and the budget of 120 core-hours | nobody is asked for now: the owner's answers to Q1 and Q9 | send the invitation that is ready (`docs/SPECIALIST_INVITATION.md`) |
| **5** | **r.avaflow as a second model** | shows whether serac's solver is wrong in ways its own tests cannot see. If r.avaflow does as well, drop serac's own | two independent models disagree or agree on the same made-up valleys; D-Claw already found a fault this way | a Linux container and a few gigabytes of disk | reading the code's licence | the straight and slanting channels of `reports/runout_range/REPORT.md`. No event, no Langtang |
| **6** | **Ask for live stations** near one valley | a second, independent trigger that no flow can destroy | Chamoli replayed; Alaska live. No false-alarm count | a letter; then months of waiting | the owner (Q18) | send the letter in `docs/DETECTOR_STATIONS.md` |
| **7** | **A list of exposed places under hanging ice**, without a ranking | tells where 1 and 2 should go next | done for the Alaknanda in 2026; not proven to pick the next slope | open data; an agent's work and a person's check | the choice of valley in 1; the owner on L0 (Q19) | check whether the authors' outlines and licence are open |
| **8** | **Better dam-breach relation** | a less wide range for the second flood, as in a blocked river | more dams behind the newer relations; not read here | small, and a paper behind a paywall | access to both papers; the ensemble to feed it | score three relations on dams outside all three fits |

Numbers 1 to 3 belong together and need no model of serac to work. They could end with the finding that somebody else should build the alarm. That would be a good result.

### What should stop

These are recommendations. Where a question of the owner's is named, it stays the owner's.

- **M2, its mass and its direction** (Q14). Config 0.4.0 broke five of its rules, the plan for 0.5.0 was withdrawn, and the plan for 0.7.0 advises against itself. If a force is ever needed, start from lsforce.
- **A third detector by serac**, until live stations exist (Q18). Alaska's is years ahead.
- **More versions of the solver after 0.7.0.** Its remaining faults are worth less than a second model and a person's eye. 0.7.0 itself was accepted on 31 December 2026.
- **The new satellite run of the slope watch** (Q17): 11.7 GB to look again at a known event. It could show whether the slope moved, as at Chamoli, but it warns nobody.
- **More on costs of assets and avoided loss**, until a forecast gives a depth and a speed.
- **The 180 s as a goal for the forecast.** It was a design figure. Ask instead how many minutes each settlement has.

The ensemble at Langtang need not stop, but it is no longer the shortest way to a warning. `docs/NEXT_WORKFLOWS.md` calls it the shortest way to a first usable result of the **model**, which is something else.

## What was not found or not done

- **Not found:** a national service that warns the public of landslides from seismic records (Rainier does so for volcanic mudflows, together with its county); false-alarm counts for Alaska, Bondo, Rainier or any Himalayan system except Sedongpu's two; a public evaluation of what was built at Chamoli or in Sikkim (in 2023 the South Lhonak system was [unfinished](https://india.mongabay.com/2023/10/no-early-warning-system-and-insufficient-dam-safety-turned-sikkim-flood-deadly/), N, and we could not confirm one today); a count of lives saved by the 2026 messages; costs of a river alarm in Nepal; damage curves for Himalayan hydropower.
- **Could not be opened:** the Swiss agencies' pages on Blatten, full texts of the Alaska papers, Aaron et al. and Cook et al., both newer dam papers, and an evaluation of infrasound alarms for avalanches. Search summaries say that the last found large snow avalanches near the array well, with false alarms. It was left out of the tables.
- **Read only through an AI summary:** the web and news pages. Papers marked F were read as text, in parts.
- **Not done:** no code was run or installed, no data were fetched, and nobody was asked. Chinese-language sources were not searched, which matters for Sedongpu and the upper Lhende. The Caucasus, the Andes and Pakistan's glacier-lake projects were left out.
- Many papers on August 2026 are preprints four months old. Expect them to change.

Every DOI above was resolved through Crossref on 31 December 2026, except two that Crossref does not hold: the Zenodo package was checked at DataCite, and the arXiv preprint at arXiv.
Gaps 160 to 165 in `RELEASE_STATUS.md` record what this search found wrong or missing in serac.
