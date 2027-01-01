# Which valley, whose stations, and what to write

The practical next step from `docs/DETECTOR_OPTIONS.md`, for the owner. Written on 31 December 2026 by an AI agent from public pages and open
station lists. **Nobody has been contacted**, and no person has checked this page. Only institutions are named.

A first message within 180 s needs three live broadband stations within about 200 km, best on different sides of the valley. That is
arithmetic, not a tested detector. Nothing here predicts a collapse.

## In short

1. **Write to Nepal's earthquake centre first.** The upper Trishuli already has two open live stations. One more could be enough.
2. **Write to India's two network operators second.** Stations were near enough at Chamoli in 2021, but not live or not open.
3. **For a test, no letter is needed.** In northern Kyrgyzstan nine open live stations lie within 200 km of one valley today.

## Three valleys

Distances are to rounded valley coordinates, from `reports/detector_options/study.json`. "Live" means data less than ten minutes old on 31 December 2026.

| | Upper Trishuli, Nepal | Rishiganga and Dhauliganga, India | Ala-Archa, Kyrgyzstan (test site) |
|---|---|---|---|
| **Why** | serac's main valley; only one station short | serac's second valley; the 2021 flow was seen by stations nearby | stations already open and live. Its slopes were not assessed |
| **Open and live within 200 km** | `NK.KKN` 46 km, `IO.EVN` 141 km | none. The nearest is 605 km away | nine, the first three at 10, 31 and 79 km |
| **Third live station today** | 704 km: about 5.6 min to a first message | 733 km: about 5.8 min | 79 km: about 2.1 min |
| **What is missing** | **one** station within 200 km, best to the west or north | three live stations | nothing on paper |
| **Known but not open** | Nepal's centre reports 51 stations, ten of them built with China's earthquake administration and ten with Japan's aid agency. The page does not say which are broadband, live or near | the national network, live to New Delhi, and 17 broadband stations of a research institute, 29 to 196 km from the 2021 source | more open stations are listed but were not seen live |

**Added on 31 December 2026: by a stricter rule for "live"** (`docs/LIVE_RECEPTION.md`, gap 197), applied to four hours of twelve stations and therefore provisional, `IN.SHL`, `TJ.MURGB` and `QZ.SHLS` fall out. The table above is left as it was.

- **Upper Trishuli:** the third live station was `IN.SHL`. The next one in the study is `MM.NGU` at 1,236 km, which was not measured: about 8.6 min to a first message instead of 5.6. `NK.KKN` and `IO.EVN` stay, so still **one** near station is missing.
- **Rishiganga:** nothing changes. Its three nearest, `NK.KKN`, `II.NIL` and `IO.EVN`, stay.
- **Ala-Archa:** the first three (`II.AAK`, `KR.FRU1`, `KR.ARLS`) stay, and so does the fourth, `KR.BOOM` at 118 km. Which others of the nine would stay is not known. Its 2.1 min rest on 15 s for the feed, which these three did not keep: with the 46 s measured it is about 2.7 min.
- **Lunana:** `IN.SHL`, the nearest live one at 317 km, falls out. The third is then `MM.NGU` at 893 km instead of `NK.KKN` at 484 km.

If the missing Trishuli station were 141 km away or nearer, the arithmetic gives a first message after about 149 s. At 200 km it is 169 s, which leaves almost nothing.

**Keep Bhutan in mind.** For the Lunana valley the open lists hold three broadband stations of the Department of Geology and Mines (`K5.WANG`, `K5.TRON`, `K5.MONG`)
at 63, 64 and 125 km. None was on the four live servers. There the question is only whether a live feed can be shared.

## Who to ask

| Network | Operator | Open? | Where to write |
|---|---|---|---|
| `NK`, and Nepal's national network | National Earthquake Monitoring and Research Center, Department of Mines and Geology, Lainchour, Kathmandu | `NK.KKN` is open and live. The rest is not in the open lists | info@seismonepal.gov.np. Its [data page](https://seismonepal.gov.np/en/pages/resources-5109) has a **data request form**: use it as well |
| `IO` | National Institute of Oceanography and Applied Geophysics (OGS), Italy, for the station near Everest | open and live | [ogs.it](https://www.ogs.it/en). Ask only whether the feed will stay |
| India's national network (`IN`) | National Center for Seismology, Ministry of Earth Sciences, Mausam Bhavan, Lodhi Road, New Delhi 110003 | of its [170 observatories](https://pib.gov.in/PressReleasePage.aspx?PRID=2247533) two were seen live in the open feeds, neither near | by post, or through its [contact page](https://seismo.gov.in/contact-us), which prints telephone numbers |
| Uttarakhand research network | CSIR National Geophysical Research Institute, Hyderabad | three hours of 7 February 2021 are [public](https://www.ngri.res.in/datarepository/uttarakhand/landslide/Data_Description_Article.pdf). The note says data were **collected by hand every three months**, so ask whether a live link exists now | [ngri.res.in](https://www.ngri.res.in/) |
| `KR` | Institute of Seismology, National Academy of Sciences, Bishkek | open and live through EarthScope | [seismo.kg](https://www.seismo.kg/). A courtesy note before a long test |
| `KC` | Central-Asian Institute for Applied Geosciences, Bishkek | in the open lists, not seen live | caiag@caiag.kg |
| `K5` | Department of Geology and Mines, Ministry of Energy and Natural Resources, Thimphu | in the open lists, not seen live | through the [ministry](https://www.moenr.gov.bt/) |
| (its detector, not stations) | Alaska Earthquake Center, University of Alaska Fairbanks | no public code was found | uaf-aec@alaska.edu |

Operators of `NK`, `IO`, `KR`, `KC`, `K5` and `IN` are from the [FDSN network list](https://www.fdsn.org/networks/).

## Draft letter to Nepal's centre

Fill in the brackets, read it as if you had written it, and send it yourself.

> **Subject: Request for real-time data from one to three broadband stations near the upper Trishuli**
>
> Dear Director,
>
> I maintain serac, an open-source research project on rock and ice avalanches in high mountains and the floods they cause (https://github.com/dizzy1900/serac).
> We want to find out whether seismic stations could show, within a few minutes, that a very large slide has started above a valley.
>
> **This is research. We have no working detector.** We would issue no warnings, and we do not claim to predict collapses.
>
> For the upper Trishuli we find two open live stations within 200 km: your station at Kakani (NK.KKN) and the station near Everest (IO.EVN).
> At least three are needed to say where a slide is. May I ask:
>
> 1. Do you operate broadband stations within about 200 km of 28.2° N, 85.4° E, best to the west or north of it?
> 2. Could you share the vertical channel of one to three of them in real time (for example by SeedLink), at 20 samples a second or more?
> 3. If real time is not possible, could we have 30 days of recorded background data, to learn how noisy the sites are?
> 4. What conditions apply: agreement, fee, acknowledgement, limits on passing data on?
>
> We would keep the data private if you wish, name your centre in anything we publish, and send you our results before we publish them, also if they show that it does not work.
> If you or a partner already work on this, we would rather help than repeat it.
>
> I will also fill in the data request form on your website. A short reply, even a no, would help us.
>
> Kind regards,
> [name]
> [role, and organisation if any]
> [e-mail address for replies]

**For the other operators change three things.** India: ask about stations within 200 km of 30.35° N, 79.78° E, and whether the Uttarakhand stations now send data live. Bhutan: name the
three `K5` stations and ask only for a live feed. Alaska: ask for the detector's code or a description, its count of misses and false alarms, its licence, and the list of slides it was
tuned on, because serac's closed test set must not contain them.

**Before sending,** decide whether you can keep the promises in the letter: private storage, results shown first, and somebody who answers mail.

## After an answer

1. Check the distance and the direction before anything else. A third station beside Kakani would not help.
2. Log the age of the newest sample for 30 days. The bar is under 20 s on at least 95 % of them.
3. No waveform of the Langtang 2026 event is needed for any of this. Do not ask for it: serac keeps it out of design and tuning.

## Not verified

- Which stations of Nepal's and India's networks are broadband, live or within 200 km. No open list says so. An answer in India's parliament is said to list stations in Uttarakhand, but the
  document refused our request.
- The Wadia Institute of Himalayan Geology in Dehradun also runs stations in the region. Its website did not answer, so it is not in the table.
- India's rules on sharing seismic data. Expect the answer to need the ministry.
- Whether anyone will answer, and whether an address is still read.
