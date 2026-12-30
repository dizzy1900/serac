"""Published costs of the exposed assets of the Lhende / Trishuli corridor.

Every source here was retrieved on 2026-12-30; `sha256` is the digest of the bytes and the rows are
in `data/manifest.jsonl`. The rules a figure had to meet to become a `replacement_value`:

1. it is a cost of building the whole asset, not a loan, an equity share or a damage estimate;
2. it describes the asset as it stands, not an earlier or smaller one;
3. it belongs to one currency and one price year, as the source gives them. Nothing is converted,
   adjusted for inflation, or worked out from capacity or from another asset;
4. nothing about the Langtang event chose it: no arrival, reach or damage.

What fails a rule stays null, with the figures that were found in `replacement_value_note`.
`best` is null everywhere: the figures are owners' accounts, budgets or press, and none of them is
a statement of what rebuilding would cost. `docs/ASSET_VALUES.md` has the table and the searches.
"""

# ruff: noqa: E501  (quoted figures and URLs are kept on one line)
from __future__ import annotations

from datetime import datetime

from serac.domain.common import (
    AttributedEstimate,
    FieldNote,
    FieldNoteReason,
    SourceKind,
    SourceRef,
)
from serac.domain.geo import SourcedValue, ValuationKind

_NEA_ARCHIVE = "https://web.archive.org/web/{stamp}id_/https://www.nea.org.np/admin/assets/uploads/annual_publications/{name}"


def _source(
    source_id: str,
    title: str,
    url: str,
    accessed: str,
    sha256: str,
    *,
    publisher: str,
    year: int,
    supports: tuple[str, ...],
    excerpt: str | None = None,
    kind: SourceKind = SourceKind.operator_statement,
    content_type: str = "application/pdf",
    licence: str = "No licence stated in the document; cited, not redistributed",
) -> SourceRef:
    return SourceRef(
        id=source_id,
        kind=kind,
        title=title,
        url=url,
        year=year,
        publisher=publisher,
        accessed_utc=datetime.fromisoformat(accessed),
        sha256=sha256,
        content_type=content_type,
        licence=licence,
        claims_supported=[f"exposed_assets.{path}" for path in supports],
        excerpt=excerpt,
        peer_reviewed=False,
    )


RGHPCL_AR = _source(
    "rghpcl-annual-report-2081-82",
    "Rasuwagadhi Hydropower Company Limited: 13th annual report, FY 2081/82 (2024/25), audited accounts",
    "https://rghpcl.com.np/media/2026/01/13th-Annual-Report_RGHPCL.pdf",
    "2026-12-30T20:49:58+00:00",
    "133d26fd8f87e071a24c43ec8208dc6df8e5227b31c8d347d079c822a700fce7",
    publisher="Rasuwagadhi Hydropower Company Limited",
    year=2026,
    supports=("rasuwagadhi-hep.replacement_value",),
    excerpt="amount of CWIP has been capitalized under PPE amounting NPR. 23,235,910,072.25",
)
CHILIME_AR = _source(
    "chilime-annual-report-2019-20",
    "Chilime Hydropower Company Limited: annual report 2019/2020, note 1.2, property, plant and equipment",
    "https://www.chilime.com.np/media/Noticeboard/Annual-report-2019_2020-EN.pdf",
    "2026-12-30T20:47:23+00:00",
    "81f5c1e03c514992473aeb8c2ab08fa90709644de8065edd999ea3c3a0daa105",
    publisher="Chilime Hydropower Company Limited",
    year=2020,
    supports=("chilime-hep.replacement_value",),
)
SJCL_AR = _source(
    "sjcl-annual-report-2081-82",
    "Sanjen Jalavidhyut Company Limited: 15th annual report, FY 2081/82 (2024/25), audited accounts",
    "https://sjcl.com.np/wp-content/uploads/final-annual-report-2081-082_compressed.pdf",
    "2026-12-30T20:49:59+00:00",
    "54aa889bd6a910ce90b10cc26615d37d1ed4ed4ab867015f70ca1483895a6fbb",
    publisher="Sanjen Jalavidhyut Company Limited",
    year=2025,
    supports=("sanjen-hep.replacement_value", "sanjen-upper-hep.replacement_value"),
)
TJVCL_AR = _source(
    "tjvcl-annual-report-2081-82",
    "Trishuli Jalvidhyut Company Limited: annual report FY 2081/82 (2024/25)",
    "https://tjvcl.com/wp-content/uploads/2026/01/Annual-Report-2081-82.pdf",
    "2026-12-30T20:50:04+00:00",
    "12c7cc442d93ebffb33218caca7d91a4ec84afd5496205ee10055ae43d4aa26c",
    publisher="Trishuli Jalvidhyut Company Limited",
    year=2026,
    supports=("upper-trishuli-3b.replacement_value",),
)
TJVCL_ACCOUNTS = _source(
    "tjvcl-audited-accounts-2082-83",
    "Trishuli Jalvidhyut Company Limited: audited accounts as at 16 July 2026 (FY 2082/83)",
    "https://tjvcl.com/wp-content/uploads/2026/12/Audited-Financial-FY-2082.83.pdf",
    "2026-12-30T20:48:59+00:00",
    "f2f50bb69a9baa90141cbdd78f448b62781736c06db2739d46434c7dac8acbcd",
    publisher="Trishuli Jalvidhyut Company Limited",
    year=2026,
    supports=("upper-trishuli-3b.replacement_value",),
)
NEA_GENERATION_2023 = _source(
    "nea-generation-2079-80",
    "NEA Generation Directorate 2079/2080, 15th issue: operation and generation cost FY 2022/23 (Internet Archive copy)",
    _NEA_ARCHIVE.format(stamp="20230923020417", name="Generation_2080.pdf"),
    "2026-12-30T20:56:15+00:00",
    "8968f7a690d6c70d8a5b7db75a29008bc2e69eaeae7f4436874212897cea57fd",
    publisher="Nepal Electricity Authority",
    year=2023,
    supports=(
        "upper-trishuli-3a.replacement_value",
        "trishuli-hep.replacement_value_note",
        "devighat-hep.replacement_value_note",
    ),
)
NEA_GENERATION_2020 = _source(
    "nea-generation-2076-77",
    "NEA Generation Directorate 2076/2077, 12th issue: project data and generation cost FY 2019/20 (Internet Archive copy)",
    _NEA_ARCHIVE.format(stamp="20200901060809", name="Generation_NEA_Final_book_2077.pdf"),
    "2026-12-30T20:54:00+00:00",
    "f14b95a626d77f55e552993e3ada0f0791fd6051b2cb2e6f6f4c16f9c37e6d84",
    publisher="Nepal Electricity Authority",
    year=2020,
    supports=(
        "upper-trishuli-3a.replacement_value",
        "trishuli-hep.replacement_value_note",
        "devighat-hep.replacement_value_note",
    ),
)
ONLINEKHABAR_HYDRO = _source(
    "onlinekhabar-2026-hydropower-investment",
    "Online Khabar (Nepali), 22 Sep 2026: investment in the hydropower projects of the Rasuwa corridor",
    "https://www.onlinekhabar.com/2026/09/2022943/investments-worth-rs-1-5-trillion-from-ifc-to-provident-fund-at-risk-as-rasuwa-floods-wipe-out-hydropower",
    "2026-12-30T20:49:58+00:00",
    "68ae3c85c08231a602f65ceb4743e2bf5be678b80d56d7407f5c598aa0ad4c8b",
    publisher="Online Khabar",
    year=2026,
    supports=(
        "upper-trishuli-3a.replacement_value",
        "devighat-hep.replacement_value_note",
    ),
    kind=SourceKind.press_report,
    content_type="text/html",
    licence="Copyright Online Khabar; press report",
)
AIIB_UT1_2019 = _source(
    "aiib-p000085-upper-trishuli-1-2019",
    "Project Summary Information P000085: Nepal Upper Trishuli-1 Hydropower Project (11 September 2019)",
    "https://www.aiib.org/en/projects/approved/2019/_download/nepal/Nepal-Upper-Trishuli-P00085-Sept-2019.pdf",
    "2026-12-30T20:58:38+00:00",
    "dd9f2553e320a2e5832d6982d6965a70b23e3efa526de6b5d19b32cfc1573b7c",
    publisher="Asian Infrastructure Investment Bank",
    year=2019,
    supports=("upper-trishuli-1.replacement_value",),
    excerpt="Total project cost: USD647.4 million",
    kind=SourceKind.agency_official,
)
IFC_UT1 = _source(
    "ifc-sii-35701-upper-trishuli-1",
    "IFC Summary of Investment Information 35701: Upper Trishuli-1 (disclosed 30 July 2018)",
    "https://disclosures.ifc.org/project-detail/SII/35701/upper-trishuli-1",
    "2026-12-30T20:52:33+00:00",
    "6e449bf5809dd5c07bea23784977a3359cc404e5b10c00410ee2554268b5f3f1",
    publisher="International Finance Corporation",
    year=2018,
    supports=("upper-trishuli-1.replacement_value",),
    excerpt="Project cost is estimated at about $650 million.",
    kind=SourceKind.agency_official,
    content_type="text/html;charset=utf-8",
    licence="Copyright International Finance Corporation; cited, not redistributed",
)
NEPALNEWS_CUSTOMS = _source(
    "nepalnews-2026-customs-building",
    "Nepal News (Nepali), 28 Jul 2026: the integrated customs building at Rasuwagadhi, unfinished after 10 years",
    "https://nepalnews.com/2026/07/28/rasuwagadhi-integrated-customs-building-which-was-supposed-to-be-completed-in-3-years-has-been-incomplete-for-10-years-photos/",
    "2026-12-30T20:49:58+00:00",
    "d956d2ca5af71ca127ab1ccb1a80e9584d6f31fb9e90afd337b8a442384e5e50",
    publisher="Nepal News",
    year=2026,
    supports=("rasuwagadhi-kerung-border-post.replacement_value_note",),
    kind=SourceKind.press_report,
    content_type="text/html; charset=UTF-8",
    licence="Copyright Nepal News; press report",
)

VALUE_SOURCES: tuple[SourceRef, ...] = (
    RGHPCL_AR,
    CHILIME_AR,
    SJCL_AR,
    TJVCL_AR,
    TJVCL_ACCOUNTS,
    NEA_GENERATION_2023,
    NEA_GENERATION_2020,
    ONLINEKHABAR_HYDRO,
    AIIB_UT1_2019,
    IFC_UT1,
    NEPALNEWS_CUSTOMS,
)


def _figure(
    source: SourceRef, unit: str, low: float, qualifier: str, high: float | None = None
) -> AttributedEstimate:
    return AttributedEstimate(
        low=low,
        high=low if high is None else high,
        unit=unit,
        source_ref=source.id,
        qualifier=qualifier,
    )


REPLACEMENT_VALUES: dict[str, SourcedValue] = {
    "rasuwagadhi-hep": SourcedValue(
        kind=ValuationKind.as_built_cost,
        low=23_235_910_072.0,
        high=23_545_038_158.0,
        currency="NPR",
        price_year=2024,
        covers="the whole project: headworks, tunnels, powerhouse, equipment, land and 132 kV line, with interest during construction",
        basis="low is the amount capitalised on commissioning (31 Dec 2024); high is the gross cost of all project property at 16 July 2025 (note 1.1.1)",
        source_refs=[RGHPCL_AR.id],
        estimates=[
            _figure(RGHPCL_AR, "NPR", 16_456_475_106.0, "civil structures only"),
            _figure(RGHPCL_AR, "NPR", 1_830_245_434.0, "hydromechanical equipment only"),
            _figure(RGHPCL_AR, "NPR", 4_380_306_991.0, "electromechanical equipment only"),
            _figure(RGHPCL_AR, "NPR", 605_746_431.0, "132 kV line only"),
        ],
    ),
    "upper-trishuli-3a": SourcedValue(
        kind=ValuationKind.as_built_cost,
        low=14_022_458_000.0,
        high=17_320_000_000.0,
        currency="NPR",
        price_year=2019,
        covers="the whole project; the project data include the 220 kV line to Kathmandu, and the two figures do not say whether they do",
        basis="low is the owner's 'fixed assets' of the plant in FY 2022/23, which does not say gross or net; high is the completion cost with NPR 2.89 billion of interest, press only. The owner's table of FY 2019/20 has NPR 29.5 million for this plant, with no depreciation, and the table that gives low has figures for Trishuli and Devighat that contradict the earlier one. Low is kept because the press estimate without interest is within 3 % of it",
        source_refs=[NEA_GENERATION_2023.id, NEA_GENERATION_2020.id, ONLINEKHABAR_HYDRO.id],
        estimates=[
            _figure(NEA_GENERATION_2023, "NPR", 14_022_458_000.0, "fixed assets, FY 2022/23"),
            _figure(
                NEA_GENERATION_2020,
                "NPR",
                29_522_110.0,
                "fixed assets, FY 2019/20, with no depreciation: not the cost of the plant",
            ),
            _figure(
                ONLINEKHABAR_HYDRO, "NPR", 14_430_000_000.0, "estimate without interest; press"
            ),
            _figure(ONLINEKHABAR_HYDRO, "NPR", 17_320_000_000.0, "completed, with interest; press"),
            _figure(
                NEA_GENERATION_2020,
                "USD",
                125_775_000.0,
                "estimated project cost; older than completion, and not converted. The press report gives the same amount as the Chinese loan",
            ),
        ],
    ),
    "chilime-hep": SourcedValue(
        kind=ValuationKind.as_built_cost,
        low=2_497_506_233.0,
        high=2_709_751_328.0,
        currency="NPR",
        price_year=2003,
        covers="the whole plant: headworks, canal, reservoir, tunnel, powerhouse and equipment; high adds project land, buildings, vehicles and tools",
        basis="gross cost in the 2019/20 accounts, dated to commissioning, 25 August 2003 in the same report; the main civil lines carry 17 to 19 years of depreciation at July 2020. Later purchases in the other lines cannot be separated. Low is the sum of the eight plant lines of note 1.2; high is the company total less the NPR 183,373,609 of land not related to the project",
        source_refs=[CHILIME_AR.id],
        estimates=[
            _figure(CHILIME_AR, "NPR", 245_085_627.0, "headworks only"),
            _figure(CHILIME_AR, "NPR", 1_068_168_971.0, "headrace tunnel only"),
            _figure(CHILIME_AR, "NPR", 175_639_691.0, "powerhouse building only"),
            _figure(CHILIME_AR, "NPR", 808_673_810.0, "electromechanical works only"),
        ],
    ),
    "upper-trishuli-3b": SourcedValue(
        kind=ValuationKind.under_construction_cost,
        low=7_114_435_622.0,
        high=8_227_440_673.89,
        currency="NPR",
        price_year=2026,
        covers="the whole project, unfinished, with interest during construction and the owner's administration",
        basis="low is the capital work in progress at 16 July 2026; high is the estimated total of the 2018 loan agreement, which the company expects to be exceeded",
        source_refs=[TJVCL_ACCOUNTS.id, TJVCL_AR.id],
    ),
    "upper-trishuli-1": SourcedValue(
        kind=ValuationKind.under_construction_cost,
        low=647_400_000.0,
        high=650_000_000.0,
        currency="USD",
        price_year=2019,
        covers="the whole project when finished; neither lender says whether interest during construction is in it. The plant was still being built, and no source says how much had been spent",
        basis="budget of the lenders: USD 647.4 million (AIIB, September 2019, repeated in October 2025) and about USD 650 million (IFC, 2018). It is the project cost, not the USD 453.2 million of loans",
        source_refs=[AIIB_UT1_2019.id, "aiib-psi-000085-upper-trishuli-1", IFC_UT1.id],
    ),
    "sanjen-hep": SourcedValue(
        kind=ValuationKind.as_built_cost,
        low=9_567_278_741.48,
        high=9_783_401_979.81,
        currency="NPR",
        price_year=2024,
        covers="the whole project: civil structures, equipment, buildings, land and transmission line, with interest during construction",
        basis="low is the amount capitalised on 16 December 2024; high is the gross cost of the project assets at 16 July 2025",
        source_refs=[SJCL_AR.id],
    ),
    "sanjen-upper-hep": SourcedValue(
        kind=ValuationKind.as_built_cost,
        low=3_267_747_306.0,
        high=3_355_237_040.90,
        currency="NPR",
        price_year=2023,
        covers="the whole project: civil structures, equipment, buildings, land and transmission line, with interest during construction",
        basis="low is the amount capitalised in October 2023; high is the gross cost of the project assets at 16 July 2025",
        source_refs=[SJCL_AR.id],
    ),
}

_SETTLEMENT_SEARCH = (
    "Searched 2026-12-30: web searches in English and Nepali for house, market and building values, "
    "and the government's damage assessment (ndrrma-2026-rdna). That document gives building costs "
    "per square foot and assumed floor areas for houses the flood damaged. serac holds no count of "
    "this settlement's buildings by type and size, and a value built from damaged houses would use "
    "the event itself, so neither was done."
)


def _no_settlement_value() -> FieldNote:
    return FieldNote(reason=FieldNoteReason.not_public, notes=_SETTLEMENT_SEARCH)


REPLACEMENT_VALUE_NOTES: dict[str, FieldNote] = {
    "trishuli-hep": FieldNote(
        reason=FieldNoteReason.disputed_beyond_range,
        public_estimates=[
            _figure(
                NEA_GENERATION_2020,
                "INR",
                140_000_000.0,
                "original cost, 1967, at 21 MW; upgraded to 24 MW in 1995",
            ),
            _figure(NEA_GENERATION_2020, "NPR", 1_898_393_210.0, "fixed assets, FY 2019/20"),
            _figure(NEA_GENERATION_2023, "NPR", 9_283_000.0, "fixed assets, FY 2022/23"),
        ],
        notes=(
            "The 1967 cost is of a smaller plant, before its rebuilding in 1995. The owner's two book "
            "figures differ by a factor of 200, mix the money of five decades and do not say whether "
            "they are gross or net. Searched 2026-12-30: NEA annual and generation reports for 2020, "
            "2023 and 2024 (Internet Archive; NEA's own site refused the connection), and press."
        ),
    ),
    "devighat-hep": FieldNote(
        reason=FieldNoteReason.disputed_beyond_range,
        public_estimates=[
            _figure(ONLINEKHABAR_HYDRO, "NPR", 750_000_000.0, "original cost, 1984; press"),
            _figure(NEA_GENERATION_2020, "NPR", 1_374_869_940.0, "fixed assets, FY 2019/20"),
            _figure(NEA_GENERATION_2023, "NPR", 13_383_901_000.0, "fixed assets, FY 2022/23"),
        ],
        notes=(
            "The owner's two book figures differ by a factor of ten, so at least one is misprinted, and "
            "the lower is nearly twice the cost of 1984: later work is in it, in the money of other "
            "years. Neither says gross or net. Searched 2026-12-30: the same NEA reports as for "
            "Trishuli, a Hydro Nepal article that repeats NPR 750 million, and press."
        ),
    ),
    "rasuwagadhi-kerung-border-post": FieldNote(
        reason=FieldNoteReason.not_public,
        public_estimates=[
            _figure(
                NEPALNEWS_CUSTOMS,
                "NPR",
                540_000_000.0,
                "2016/17 contract for three new buildings, 65 % built in July 2026; press",
            ),
        ],
        notes=(
            "The contract is for a customs building and two buildings for security agencies that were "
            "never finished, not for the offices in use. No cost of those was found. The government's "
            "figure for two customs buildings (ndrrma-2026-rdna) is a damage estimate for this event and "
            "does not say where they stood. The Chinese-funded dry port at Timure is another asset. "
            "Searched 2026-12-30: web searches in English and Nepali for customs, immigration, "
            "check-post and dry-port costs."
        ),
    ),
    "miteri-bridge": FieldNote(
        reason=FieldNoteReason.not_public,
        notes=(
            "No cost of the present Bailey bridge was found; press says China paid for it. A trade "
            "magazine's cost for an earlier 100 m bridge could not be opened (the page is gone) and "
            "would be for a different structure. Searched 2026-12-30: web searches in English, Nepali "
            "and Chinese."
        ),
    ),
    "timure": _no_settlement_value(),
    "syabrubesi": _no_settlement_value(),
    "betrawati": _no_settlement_value(),
}
