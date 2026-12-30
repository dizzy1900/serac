# What the exposed assets of the Langtang corridor cost

Searched on 30 December 2026 for the 14 assets of `data/aoi/lhende-khola-trishuli/`. The records are in
`exposed_assets.geojson`, the sources with access time and sha256 in `aoi.json` and
`data/manifest.jsonl`, and the text they are built from in `src/serac/pipelines/aoi_values.py`.

**Seven assets have a value and seven do not.** If a flow depth were known at every transect, five could
be costed: Rasuwagadhi, Chilime, Upper Trishuli 3A, Upper Trishuli 3B and Upper Trishuli-1. No depth is
known today, so the table still costs none.

## What the engine needs

| Field | Rule |
|---|---|
| `low`, `high` | a range, above zero |
| `best` | null unless an agency, a dataset or a peer-reviewed paper supports it. All are null here |
| `currency`, `price_year` | as the source gives them. For a finished plant, the year it was commissioned |
| `kind` | `as_built_cost`, `under_construction_cost` or `replacement_cost` |
| `covers`, `basis` | what the figure pays for, and how low and high were read |
| `source_refs` | at least one, fetched and hashed |
| vulnerability class | follows from `asset_type`: plant (headworks and powerhouse), bridge, settlement, other |

To produce a loss the asset also needs a transect, and the forecast an arrival and a depth there.

A figure counts only if it is a cost of building the whole asset as it stands. Loans, shares and
damage estimates do not count. Nothing was worked out from capacity or from a similar plant, no money
was converted or adjusted for inflation, and nothing about the event was used to choose a value.

## Assets with a value

All seven are costs of the whole project. No source says what share a flood can reach.

| Asset | Value | Price year | What it covers | Sources |
|---|---|---|---|---|
| `rasuwagadhi-hep` | NPR 23.24–23.55 billion | 2024 | finished project with 132 kV line, land and interest | owner's audited accounts 2024/25 |
| `chilime-hep` | NPR 2.50–2.71 billion | 2003 | plant lines of the accounts; high adds project land, buildings and vehicles. The year is that of commissioning, which the report states; some equipment may be newer | owner's accounts 2019/20 |
| `upper-trishuli-3a` | NPR 14.02–17.32 billion | 2019 | finished project; high includes NPR 2.89 billion of interest. Whether the 220 kV line is included is not stated | NEA (book figure, 2022/23), press (high) |
| `upper-trishuli-3b` | NPR 7.11–8.23 billion | 2026 | unfinished: spent by July 2026, to the 2018 budget, which the company expects to exceed | owner's audited accounts and annual report |
| `upper-trishuli-1` | USD 647.4–650 million | 2019 | budget of the finished project. Whether it includes interest is not stated. The plant was unfinished | AIIB, IFC |
| `sanjen-hep` | NPR 9.57–9.78 billion | 2024 | finished project with line, land and interest. **Names no transect** | owner's annual report 2024/25 |
| `sanjen-upper-hep` | NPR 3.27–3.36 billion | 2023 | as above. **Names no transect** | owner's annual report 2024/25 |

The low end for Upper Trishuli 3A is weaker than it looks. The same NEA table has figures for Trishuli and Devighat that contradict
NEA's table of three years before, and that earlier table gives Upper Trishuli 3A only NPR 29.5 million. It is kept because the press
estimate without interest, NPR 14.43 billion, is within 3 % of it.

The USD 647.4 million is AIIB's total project cost. The loans are USD 453.2 million of it and were not used.

## Assets without a value

| Asset | What was found | Why it does not count | What was searched |
|---|---|---|---|
| `trishuli-hep` | INR 140 million (1967); book figures of NPR 1,898 million and NPR 9.3 million | the 1967 cost is of a smaller plant before its rebuilding; the book figures contradict each other | NEA reports for 2020, 2023 and 2024, press |
| `devighat-hep` | NPR 750 million (1984, press); book figures of NPR 1,375 million and NPR 13,384 million | later work is not in the 1984 cost; the book figures contradict each other | the same, and a Hydro Nepal article |
| `rasuwagadhi-kerung-border-post` | NPR 540 million contract of 2016/17 (press) | three new buildings that were never finished, not the offices in use | web in English and Nepali; government damage assessment |
| `miteri-bridge` | nothing for the present Bailey bridge | — | web in English, Nepali and Chinese |
| `timure` | nothing | the damage assessment gives costs per square foot, but serac has no count of buildings by type and size | web in English and Nepali; government damage assessment |
| `syabrubesi` | nothing | same | same |
| `betrawati` | nothing | same | same |

The government's damage assessment also puts two customs buildings at NPR 93.77 crore. That is damage
from this event, and it does not say where they stood, so it was not used.

## What could not be opened

- NEA's own site refused the connection. Its reports were read as Internet Archive copies, and its
  2025/26 annual report was not found.
- The electricity department's yearbook, ADB's project page for Upper Trishuli-1 and one trade
  magazine's bridge article returned errors.
- Chilime's 2003/04 report, which may give the original cost by component, is a scan and was not read.

## What stops the rest

1. **Depth.** No runout forecast gives one at any transect (gap 50).
2. **A transect for the Sanjen plants.** They stand on a tributary, 3 km accuracy.
3. **A value for seven assets.** The plants need an asset register from NEA; the bridge and the border post a
   contract or handover document; the settlements a building count by type.
4. **The share at risk** and **one price level** (gaps 120 and 121). Both need a sourced input or the owner's decision.
