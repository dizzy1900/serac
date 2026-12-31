# What should a warning say, and where should people go?

Desk study by an AI agent (Claude), 31 December 2026, for rank 2 of `docs/STATE_OF_THE_ART.md`. A second AI agent tried to refute it, and its findings were corrected. **No person has reviewed this page, and nobody was contacted.** About ten minutes.
It prints no arrival time at Langtang. Sources marked † do: if you still have to answer the blind questions of `docs/OWNER_DECISIONS.md`, do not open them.

## The answer

1. **A message that makes people move says who is speaking, what is coming, which places, by when, and exactly what to do and where to go.** That is the most widely repeated advice. No trial was found that measured people really leaving a valley like these because of a better text.
2. **serac's message is not one to give to the public.** It names places by internal codes, gives the time in UTC, is in English, and says nothing about where to go. Its headline does not hold everything and ends with `[more]`.
3. **serac should not write the missing parts.** The safe place, the way there, the names people use and the words in their language have to come from people who live there, and one of them has to check them.
4. **What was built is only a slot for that** (`src/serac/alerting/texts.py`, ADR-0036, proposed). A person can hand serac a file of checked texts. serac puts them into a **test** message word for word, and names what is missing. No such file exists.
5. **The next step is a conversation,** not code. The questions for it are at the end.

## What is known about messages that make people move

F means that parts of the full text were read by an AI agent, A the abstract only, P an official or company page or report, N news or opinion, S a search summary only.

| Question | What was found | How sure |
|---|---|---|
| **What must it contain?** | Five things: the hazard, the place, the time, what to do, and who says so ([Mileti and Peek 2000](https://doi.org/10.1016/s0304-3894(00)00179-5), F; [NIST 2018](https://doi.org/10.6028/nist.tn.2008), F). For up to 280 characters NIST gives this order: source, hazard, place, time, what to do. For 90 it puts what to do second | reviews, mostly from the USA |
| **How long?** | **The evidence conflicts.** Longer texts made people search less for confirmation ([Wood et al. 2017](https://doi.org/10.1177/0013916517709561), A), and longer tsunami texts were better understood ([Sutton et al. 2017](https://doi.org/10.1175/wcas-d-17-0032.1), A). A later test with 481 people found 360 characters no better than 90 ([Carlson et al. 2024](https://doi.org/10.1111/1468-5973.12587), A) | all measured what people said they would do |
| **Say what to do?** | Yes. In a Swiss survey, advice on what to do improved by itself how people saw the warning and what they meant to do ([Weyrich et al. 2018](https://doi.org/10.1175/wcas-d-18-0038.1), A). NIST: not only "evacuate", but which way and how | survey, and expert advice |
| **Describe the damage?** | Helped in that survey. In a field trial with real weather it did **not** change what people said they had done. A shorter time to the event did ([Weyrich et al. 2020](https://doi.org/10.5194/nhess-20-2811-2020), F) | the only trial found with real events, in Switzerland. People reported their own actions |
| **Names of places** | Landmarks and names that people know: a town or suburb and not a county (NIST 2018), a road, a river or a well-known boundary (Mileti and Peek) | reviews |
| **Language** | In western Nepal, a study of people with chronic illness found that warnings mostly in Nepali left out speakers of Tharu and Achhami, and texts left out people who cannot read ([study summary, 2025](https://preparecenter.org/wp-content/uploads/2025/04/Executive-Summary-barriers-to-EWS-among-PLWNCDs-in-Nepal.pdf), P). In the West Rapti basin language, literacy and the network decided who was reached ([Shrestha et al., conference abstract](https://doi.org/10.5194/egusphere-egu24-9073), A). In Madagascar people asked for the local dialect ([GSMA 2026](https://www.gsma.com/solutions-and-impact/connectivity-for-good/mobile-for-development/wp-content/uploads/2026/08/GSMA_Madagascars-Early-Warning-System-An-Assessment-of-SMS-Alert-Performance.pdf), P) | consistent, but interviews |
| **Translation by machine** | Researchers asked for people in translating, editing and checking wherever possible, and did not want to recommend language models ([Wilson et al. 2026](https://aclanthology.org/2026.lt4cpr-1.6.pdf), F). Canada's CAP rules recommend marking machine-translated text ([CAP-CP](https://www.securitepublique.gc.ca/cnt/rsrcs/pblctns/capcp-ntro-rl-st/capcp-ntro-rl-st-1-en.pdf), F). **serac refuses it** | recent, few languages |
| **One message or several?** | Several. People seldom act on the first, but ask others and wait for confirmation. Say again what holds, what has changed and why (Mileti and Peek). In Madagascar all 24 groups would confirm a text by radio or with a local leader. How often to repeat: NIST calls it unanswered | reviews and interviews |
| **When it is not over** | NIST lists "all clear" or "remain alert" among the open questions. Madagascar has a colour for it: blue, to stay watchful after the event (GSMA). On rivers like these it matters: the Seti flood of 2012 came in about 20 surges over some five hours ([Dwivedi and Neupane 2013](https://doi.org/10.3126/jngs.v46i0.31576), read for `docs/VALLEY_ALARM.md`, not again here) | **no tested wording found** |
| **False alarms** | Less harmful if somebody explains afterwards why it was false (Mileti and Peek). A review reports a tornado study that found no sign of complacency ([Sadiq et al. 2023](https://doi.org/10.1007/s11069-023-05926-x), F) | mixed |

**CAP, the format, does not choose the words.** It wants one `info` block for each language, and each language's blocks must stand alone ([CAP 1.2](https://docs.oasis-open.org/emergency/cap/v1.2/CAP-v1.2-os.html), section 3.2.2, F).
It suggests 160 characters for a headline. The World Meteorological Organization's guide of 2013 ([WMO-No. 1109](https://etrp.wmo.int/mod/resource/view.php?id=10866), searched for these words) mentions alerts in several languages, and gives no advice on wording that we found.

**Nepal, August 2026.** The official text was criticised as generic, in Nepali only and without places ([Mongabay](https://news.mongabay.com/2026/09/during-nepal-floods-decentralized-community-based-warning-saved-lives/)†, N, S). A columnist asked what a text about a river's danger level tells anybody: go upstairs or leave? by which road? to where? ([Kathmandu Post](https://kathmandupost.com/columns/2026/11/04/improving-disaster-communication)†, N).
A study of whether people understood it: not found. Complaints about a missing Tamang text: not found.

## What serac's message says today

This is a real run of the generator on the **fictional** forecast in `src/serac/alerting/example.py`, "sent" two minutes after the start. It is about no real place. `tests/unit/alerting/test_texts.py` compares it with this page. First the headline, then the description, then the instruction of the first block:

```text
TEST: Rock-ice avalanche and debris flow may reach fictional-transect-a from 2000-01-01 00:10 UTC; dam-breach surge possible (probability 0.05-0.4) [more]

Rock-ice avalanche and debris flow, modelled arrivals:
  fictional-transect-a: flow front arrives between 2000-01-01 00:10 UTC and 2000-01-01 00:30 UTC (8 to 28 min after this message was sent), peak stage 1.00-6.00 m
  fictional-transect-b: flow front arrives between 2000-01-01 00:40 UTC and 2000-01-01 01:30 UTC (38 to 88 min after this message was sent), peak stage 0.50-2.00 m
A landslide dam holding 10000-200000 m3 may have formed (modelled probability 0.05-0.4). If it formed and breaches, a surge follows at fictional-transect-b.
  fictional-transect-b: surge possible between 2000-01-01 00:35 UTC and 2000-01-01 05:50 UTC, only if the dam forms and breaches
Modelled in AOI fictional-check-aoi, origin 2000-01-01 00:00 UTC, by serac-fictional-check v0 (provenance stub), confidence tier unqualified, which gives CAP status Test.
serac has no model validated against events (RELEASE_STATUS.md). This message reports what a model produced; it is not evidence that the model is right.
serac is a modelling system, not an official warning authority for any jurisdiction.

No action. This is a test message.
```

Left out here: a second block about the surge, and 57 technical parameters. No model of serac has ever led to a message, and none was ever sent.

## What is missing

| Missing | Why it matters | Who can supply it |
|---|---|---|
| a sender people know | serac is no authority, and says so. An authority's own system has to speak | the authority |
| names people use | `fictional-transect-a` means nothing to anybody | residents |
| local time | no area file of serac holds a time zone, and a reader in Nepal has to add 5 hours 45 minutes | easy, but the authority should choose the form |
| where to go, and which way | no route or refuge is known to serac, and an invented one could kill | residents and engineers, on foot, also at night and in rain |
| other languages | English only without a file | speakers, one writing and another checking |
| short, plain words | about 1,100 characters with "peak stage" and "probability" | the authority, after trying them on people |
| a complete headline | CAP suggests 160 characters. Since 31 December 2026 a longer one ends after a whole part and says `[more]` (gap 172) | a shorter text, from the authority |
| the next message | serac does not send again as the flow gets nearer, and a withdrawal is in English only | the authority's desk |
| other ways than a phone | no siren, radio, loudspeaker or call chain hangs on it | the authority |

**With a file of checked texts** the test message gets a block for each language, and a line "place: where to go" for each place still warned. A missing text, or a place without a route in any wanted language, is named in the English block. A reader whose place has no route sees a sentence that says so, which the file has to supply. Times stay in the English block only (gap 174). A file is refused whole if a checker is not named, a text appears twice, or a common placeholder or tool name is found.
serac cannot see whether the named person really checked, whether the route is safe, or whether the text is in the language it claims (gap 173). For the format, see ADR-0036.

**Only local people can supply:** the place names in use; the languages at each place, visitors and seasonal workers included; who is believed; which ground stayed dry before, and which bridge or path is cut first; who cannot walk there alone; and which words frighten, confuse or sound like the usual monsoon text.

## Questions for an authority or a municipality

One page, for the owner to use. Nothing has been sent, and no answer is assumed. Say first that serac is unproven research, warns nobody and asks for nothing to be installed.

**To the office that issues flood warnings**
1. May anybody but you send a warning to the public? If not, what could a project like this usefully give **you**?
2. Which texts do you send today, in which languages, and who approves them? May we see one?
3. A flow of rock, ice and mud can arrive faster than a monsoon flood. Do you have, or want, a separate text for it?
4. Who writes and who checks a translation? What happens at night?
5. How do you say that it is not over, and who says that it is? Do you send a second message, and when?
6. After a false alarm, who explains it to people?

**To the municipality or ward, and its disaster committee**
7. Which places by the river would need a warning, and what do people there call them?
8. For each place: where do people go, and by which way? Who has walked it at night and in the rain, with children and old people? How long did it take?
9. Which bridge, path or road is cut first? Is there a place from which no way out exists in time?
10. Which languages are spoken at each place, and who cannot read? Who else is there by season: workers, traders, pilgrims, trekkers?
11. Who would write the text in each language, and who else would check it? May that person's name be kept on file, and who replaces them?
12. Who is believed? How does news travel now: phone, loudspeaker, radio, a neighbour?

**To people who live or work by the river** (asked by somebody they know, not by us)
13. Read or hear this text. What is happening? Where? What would you do first, and where would you go?
14. What would make you wait? What was missing? Which word is wrong?
15. After the last warning, what did you do, and why?

**To whoever keeps sirens, radio or phone lists**
16. What reaches people who have no phone, no signal or no power? When was it last tried?

**What would end this:** if the authority already has such texts, serac should use nothing of its own and leave it at that. If nobody will check a text by name, there is no text.

## Not found, and not verified

- **Not found:** a trial that counted people leaving because of a better text, on any fast flow; a tested wording for "it is not over"; a test of understanding in Nepali, Tamang or Sherpa; published templates for rock-ice avalanches; how much a stated route by itself changes what people do.
- **Not verified:** most studies are from the USA and Switzerland, on phones and with hours of notice or none real. Whether they hold in a Himalayan valley is unknown. Interviews and intentions are not behaviour.
- The Red Cross ([IFRC 2018](https://www.ifrc.org/sites/default/files/PAPE-2.0-English.pdf), F in small parts) advises to translate key messages and settle them in workshops with local agencies. That is close to what the questions above are for.
- Every DOI was resolved through Crossref on 31 December 2026. The two CAP documents, the Canadian rules, Wilson et al., GSMA and the study of western Nepal have no DOI there, and were opened.
