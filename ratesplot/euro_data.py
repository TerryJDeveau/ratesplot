"""The euro area's nations after Germany, Denmark, Norway, Sweden, Poland, Czechia, Hungary and Romania, and the European Union as one (batch 14.3, decisions 155, 171, 212, 215, 244): Germany's code paths with each nation's code in place of DE.

Each nation is an ``EuroNation`` (below, its sources noted above it), and the
fetchers take it: France (decision 171, 9.3), Portugal (decision 175, 9.7),
Italy (decision 177, 9.9), Spain (decision 180, 9.11), the Netherlands
(decision 182, 9.12), Finland (decision 210, 9.32), Ireland (decision 211,
9.33), and Denmark (decision 212), Norway (decision 215), Sweden, Poland, Czechia,
Hungary and Romania, in Eurostat's
tables as they are but outside the euro area, each with a currency and a
policy rate of its own (``dk_data``, ``no_data``, ``se_data``, ``ce_data``), and the European
Union, its 27 members together, in euros. All on hosts the program already asks (FRED, the ECB, Eurostat), each series measured before it was drawn:

* The 10-year yield: the OECD's long-term interest rate on FRED
  (``IRLTLT01..M156N``), a monthly average, dated by each month's first day
  (FRED's dates) and drawn across its month as steps, as the UK's monthly
  averages are. No daily yields are on those hosts. Italy's before the
  OECD's first month (1991-03): Eurostat's convergence-criterion yield
  (``irt_lt_mcby_m``), the same monthly average, from 1980 (decision 178,
  9.10; ``EuroNation.yield_history_from``).
* Portugal's yields instead (9.13, decision 183): the Banco de Portugal's
  daily yields of its Treasury bonds at 2, 3, 5, 7 and 10 years (BPstat,
  ``EuroNation.daily_yields``), drawn day by day as Germany's daily yields
  are, a gap over three rows a break. Each month's average equals the
  OECD's monthly 10-year, the one drawn before 9.13, to 0.006 in 399 of
  its 400 months (measured 2026-11-23).
* France's yields too (9.14, decision 185): the Banque de France's daily
  yields of its OATs at constant maturity (Webstat's TEC series, behind
  Terry's key) at 1, 2, 3, 5, 7, 10, 20 and 30 years, from 2004-11 (the
  30-year 2006-10); its 10-year the OECD's monthly averages before, from
  1960, as Germany's terms are monthly before their daily values.
* Spain's yields too (9.25, batch 51.3, decision 202): the Banco de España's
  daily yields of the State's bonds on the secondary market at 3, 5 and 10
  years (its table ti_1_3, one CSV for the three, ``parse_bde``), the
  3-year from 1987-08, the 5-year 1988-09, the 10-year 1991-11
  (``EuroNation.daily_from``), its OECD monthly averages before, from 1980.
  Each month's average of the 10-year equals the OECD's to 0.0006 in all
  421 months both have (measured 2026-12-02).
* Sweden's yields too: the Riksbank's daily yields of the state's bills and
  bonds, asked for by the daily job alone (``se_data``).
* Hungary's and Romania's yields too: the daily yields of Hungary's debt
  agency, before them its central bank's of the month ends, and the
  midpoints of Romania's central bank's fixing, Eurostat's months of the
  10-year before them (``ce_data``, asked for by the daily job alone).
* General government gross debt (Maastricht, consolidated): the ECB's year
  ends (``GFS``, the series Germany's chart reads, with the nation's code)
  1995 to 1999, then Eurostat's quarters (``gov_10q_ggdebt``, S13) from
  2000-Q1; Spain's quarters from 1995-Q1, before the ECB's first year end.
* Interest payable (D.41): four-quarter sums of Eurostat's quarters
  (``gov_10q_ggnfa``).
* Nominal GDP: four-quarter sums of Eurostat's quarters at current prices,
  unadjusted (``namq_10_gdp``, CP_MNAC).
* Population (-p, --population): Eurostat's quarters (``namq_10_pe``), dated
  by each quarter's middle, as Germany's are.
* Consumer prices (--constant, --inflation, --cpi): Eurostat's harmonised
  index, all items, 2025 = 100 (``prc_hicp_minr``), from 1996-01; unadjusted.
  Before it, the nation's national consumer price index as the OECD published
  it on FRED (``...CPIALLMINMEI``, from 1955-01, stopped), scaled to the
  harmonised index at its first month (``with_older_index``); a quarterly
  one held for each quarter's three months and scaled at the first month
  both measured (``EuroNation.cpi_history_quarterly``).
* Levels of government: central government (S1311) and local (S1313). No
  state level (S1312 is empty) but Spain's, its autonomous communities
  (``EuroNation.level_sectors``' "p", "n" the regional and local
  together, as Germany's); the social security funds (S1314) are no
  level of the chart, as Germany's are not. Their debt is Eurostat's
  quarters; their interest its yearly accounts (``gov_10a_main``, from 1995,
  each year dated by its last day), since France's quarterly interest is
  published for S13 alone (measured 2026-11-20); Portugal's, Italy's,
  Spain's, the Netherlands', Finland's, Ireland's, Denmark's and Norway's levels the same way, though
  Portugal's levels' quarterly interest begins only in 2008 (their debt in
  2000) and Finland's in 1999, its yearly accounts in 1975.

The policy rate is the euro area's (``rates``, Germany's functions; Denmark's
and Norway's their own central banks', ``dk_data``, ``no_data``), and the
mortgage rates the ECB's for the nation (``rates.EURO_MORTGAGE_SERIES``;
Norway's Statistics Norway's, ``no_data``). The European Union's chart draws the
euro area's policy rate too, named as such (``rates.eu_policy_target``), and no
mortgage rate. Sweden's GDP before Eurostat's is the
IMF's, by the year (``EuroNation.older_gdp``), and its levels' interest Eurostat's
quarters (``levels_by_quarter``); Poland's, Hungary's and Romania's GDP the same,
Romania's levels' interest too, and Hungary's debt before Eurostat's the BIS's on
FRED (``older_debt``).
Amounts in euros (national currency: before 1999 the nation's own currency at
its conversion rate, as the ECB and Eurostat publish them), Denmark's and
Norway's in kroner. Every series is
baked, as Germany's are (batch 14.3's fourth stage, 9.6, 2026-11-22): a
drawing asks FRED for the yield's last two months, the ECB for the debt's and
the mortgage rates' last 24 months, and Eurostat for each dataset's last 24
months, one request a dataset (``de_data.EURO_EUROSTAT_SERIES_READ``); the
national price index, stopped, is its bake alone.
"""
from __future__ import annotations

import csv
import io
from dataclasses import dataclass, field
from functools import partial
from typing import Callable

import pandas as pd

from .config import (
    AKK_NAMED,
    BDE_TABLE_URL,
    BPSTAT_DATA_URL,
    BILLION,
    BNR_YIELDS_NAMED,
    COMPONENT_LETTERS,
    CZ_DEBT_COLUMN,
    CZ_INTEREST_COLUMN,
    CZ_MARKET_DEBT_COLUMN,
    DATE_COLUMN,
    DK_DEBT_COLUMN,
    DK_INTEREST_COLUMN,
    DK_MARKET_DEBT_COLUMN,
    EU_DEBT_COLUMN,
    EU_INTEREST_COLUMN,
    FR_DEBT_COLUMN,
    FR_INTEREST_COLUMN,
    FR_MARKET_DEBT_COLUMN,
    ES_DEBT_COLUMN,
    ES_INTEREST_COLUMN,
    ES_MARKET_DEBT_COLUMN,
    FI_DEBT_COLUMN,
    FI_INTEREST_COLUMN,
    FI_MARKET_DEBT_COLUMN,
    GDP_COLUMN,
    HU_DEBT_COLUMN,
    HU_INTEREST_COLUMN,
    HU_MARKET_DEBT_COLUMN,
    IE_DEBT_COLUMN,
    IE_INTEREST_COLUMN,
    IE_MARKET_DEBT_COLUMN,
    IT_DEBT_COLUMN,
    IT_INTEREST_COLUMN,
    IT_MARKET_DEBT_COLUMN,
    NL_DEBT_COLUMN,
    NL_INTEREST_COLUMN,
    NL_MARKET_DEBT_COLUMN,
    NO_DEBT_COLUMN,
    NO_INTEREST_COLUMN,
    NO_MARKET_DEBT_COLUMN,
    PL_DEBT_COLUMN,
    PL_INTEREST_COLUMN,
    PL_MARKET_DEBT_COLUMN,
    POPULATION_COLUMN,
    PT_DEBT_COLUMN,
    PT_INTEREST_COLUMN,
    PT_MARKET_DEBT_COLUMN,
    RO_DEBT_COLUMN,
    RO_INTEREST_COLUMN,
    SE_DEBT_COLUMN,
    SE_INTEREST_COLUMN,
    SE_MARKET_DEBT_COLUMN,
    RECENT_PART_UNREVISED,
    WEBSTAT_EXPORT_URL,
    PlotConfig,
    component_column,
)
from .baked import frame_with_recent_part, read_series, with_recent_part
from .bis_data import bis_prices_baked
from .ce_data import (
    AKK_BAKED_SOURCE,
    AKK_YIELD_SERIES,
    BNR_BAKED_SOURCE,
    BNR_YIELD_SERIES,
    BNR_YIELDS_FROM,
    HU_YIELD_EARLIEST,
    MONTH_END_SERIES,
    akk_series,
    bnr_yield_series,
    month_end_series,
)
from .de_data import (
    EUROSTAT_BAKED_SOURCE,
    GENERAL_GOVERNMENT,
    EUROPEAN_UNION_GEO,
    YIELD_HISTORY_ATTR,
    ecb_history,
    eurostat_code,
    eurostat_names,
    eurostat_series,
)
from .de_data import _before as before  # Germany's join: history until the live series begins
from .de_data import _DAILY_FILL_LIMIT  # Germany's daily yields' fill: a longer gap is a break
from .frames import at_quarter_end
from .http import bde_get, bpstat_get, downloads_of, webstat_get
from .imf_data import IMF_BAKED_SOURCE
from .joins import ttm_sum
from .market_value import with_market_value
from .se_data import RIKSBANK_BAKED_SOURCE, YIELD_EARLIEST as SE_YIELD_EARLIEST, YIELD_SERIES as SE_YIELD_SERIES, riksbank_series
from .us_data import FRED_BAKED_SOURCE, fred_series

# Eurostat's monthly 10-year yield by the EMU convergence criterion, a government bond's average over the month.
CONVERGENCE_YIELD_DATASET = "irt_lt_mcby_m"
# The months a quarterly consumer price index measures, each quarter's middle one (``EuroNation.cpi_history_quarterly``).
_QUARTER_MIDDLE_MONTHS = (2, 5, 8, 11)
# A quarter's population is dated this many days after the quarter begins, as Germany's.
_QUARTER_MIDDLE_DAYS = 45
# The longest a daily yield is carried past its last figure, in days, whatever the rows between (9.25): a week.
_DAILY_CARRY_LIMIT = pd.Timedelta(days=7)

# The Banco de Portugal's BPstat (9.13, decision 183): its baked files, ``ratesplot/data/bpstat/ID.csv``, and the
# dataset of Portugal's daily yields, (domain, dataset): domain 26, the secondary market; Treasury bonds at a fixed
# rate, yields by residual maturity, daily and monthly, from LSEG (measured 2026-11-23).
BPSTAT_BAKED_SOURCE = "bpstat"
BPSTAT_YIELD_DATASET = (26, "690b7b36fd36c0dbe249c48cbbc39524")
# The Banque de France's Webstat (9.14, decision 185): its baked files, ``ratesplot/data/webstat/KEY.csv``, and the key
# of its daily OAT yield at a constant maturity of so many years (TEC, "taux de l'échéance constante"; measured
# 2026-11-24: 1, 2, 3, 5, 7, 10, 15, 20, 25 and 30 years).
WEBSTAT_BAKED_SOURCE = "webstat"
WEBSTAT_YIELD_KEY = "FM.D.FR.EUR.FR2.BB.FRMOYTEC{years}.HSTA"
# The Banco de España (9.25, batch 51.3): its baked files, ``ratesplot/data/bde/CODE.csv``, and the table of its
# Boletín Estadístico holding Spain's daily yields: ti_1_3, interest rates on the secondary market for Spanish
# securities (the State's bonds at 3, 5, 10 and 15 years and its bills at 1 to 12 months; measured 2026-12-02).
BDE_BAKED_SOURCE = "bde"
BDE_YIELD_TABLE = "ti_1_3"


@dataclass(frozen=True, eq=False)
class EuroNation:
    """One nation drawn on Germany's code paths, of the euro area or (Denmark, Norway, Sweden, Poland, Czechia, Hungary, Romania, the European Union as one) beside it in Eurostat's tables: its codes, its series and the words its messages use."""

    # The program's key ("fr": ``config.NATIONS``), its name and adjective in messages.
    key: str
    name: str
    adjective: str
    # Eurostat's and the ECB's code for it, in place of Germany's DE in the same queries.
    geo: str
    # The yields it has on FRED (the OECD's monthly 10-year), by column, and the first month of each yield it has.
    yield_series: dict[str, str]
    yield_earliest: dict[str, pd.Timestamp]
    # The ECB's annual general government debt: Germany's series (``de_data.ECB_ANNUAL_DEBT``) with the nation's
    # code, in national currency (XDC); None where the ECB has none (Norway's, decision 215: debt from Eurostat's
    # quarters alone).
    ecb_annual_debt: tuple[str, str, str] | None
    # Levels of government (--debt:LETTERS): Eurostat's subsectors of each (several summed, as Germany's "n").
    level_sectors: dict[str, tuple[str, ...]]
    # The national consumer price index before Eurostat's harmonised one, all items, unadjusted, in the OECD's Main
    # Economic Indicators on FRED (its notes: METHODOLOGY N, the national index, not the harmonised one), and the date
    # of its last value: stopped, so it is baked and never asked (``us_data.fred_series``' ``stopped``). None for both where no
    # index goes before the harmonised one (the European Union's), or the BIS's does (``bis_cpi_history``).
    cpi_history_series: str | None
    cpi_history_stopped: pd.Timestamp | None
    # Its columns of debt and interest in the macro frame (``config``).
    debt_column: str
    interest_column: str
    # The first observation of each input but the yields, by the name the coverage warning gives it
    # (``series_earliest`` adds the chosen yields).
    series_earliest: dict[str, pd.Timestamp]
    # The first month of Eurostat's convergence-criterion yield (``irt_lt_mcby_m``) joined before the OECD's 10-year
    # (``_yield_history``; the nation's code in ``de_data.EURO_CONVERGENCE_YIELD_GEOS``), or None: no join (decision 178,
    # Italy's alone: France's runs 0.4 to 1.2 points above the OECD's 1980 to 1986, a different bond; Portugal's falls
    # 2.4 points where the OECD's begins).
    yield_history_from: pd.Timestamp | None = None
    # The 10-year drawn from that Eurostat yield alone, whole, the OECD's copy not read (decision 210; the nation's code
    # in ``de_data.EURO_CONVERGENCE_YIELD_GEOS`` too); its ``yield_series`` is then empty. With a daily 10-year in ``daily_yields``
    # (Romania's), until its days begin, from its bake alone.
    convergence_yield: bool = False
    # Daily yields, by column, drawn day by day: Portugal's from BPstat (9.13), the series ids in
    # ``BPSTAT_YIELD_DATASET``; France's from Webstat (9.14), its series keys. A column in ``yield_series`` too is
    # that monthly series until the daily one begins, drawn as steps (France's 10-year, as Germany's terms).
    daily_yields: dict[str, str] = field(default_factory=dict)
    # The service of ``daily_yields``: its baked source's name, ``BPSTAT_BAKED_SOURCE``, ``WEBSTAT_BAKED_SOURCE``,
    # ``BDE_BAKED_SOURCE``, ``se_data.RIKSBANK_BAKED_SOURCE``, or Hungary's and Romania's in ``ce_data``.
    daily_source: str = BPSTAT_BAKED_SOURCE
    # Yields at the month ends before the daily ones, by column (Hungary's to 2001-12, ``ce_data.month_end_series``), each dated by its
    # month's last day and drawn as steps, as Germany's older ones are; from their bake alone, no more of them to come.
    month_end_yields: dict[str, str] = field(default_factory=dict)
    # The first day a daily yield is drawn from, where its service's figures before it stand apart (Spain's 10-year:
    # one figure on 1989-07-18, then none until 1991-11-11); before it, the term's monthly averages in ``yield_series``,
    # if any. A term not named here is drawn from its first daily figure.
    daily_from: dict[str, pd.Timestamp] = field(default_factory=dict)
    # The national price index (``cpi_history_series``) was quarterly until the harmonised one began, each figure its
    # quarter's middle month's (``_held_by_quarter``, decision 211).
    cpi_history_quarterly: bool = False
    # The national consumer price index before the harmonised one where FRED has none, or one that begins later (Czechia's, Romania's): the BIS's
    # long series' key ("M.CZ.628"), read from its bake alone (``bis_data.bis_prices_baked``), in place of ``cpi_history_series``.
    bis_cpi_history: str | None = None
    # General government's debt before Eurostat's quarters: the BIS's by the quarter as FRED copies it, in billions, read from its bake
    # alone, and the last quarter of it drawn (Hungary's, 1969-Q4 to 1994-Q4).
    older_debt: tuple[str, pd.Timestamp] | None = None
    # GDP by the year before Eurostat's quarters, at each year's last day: the IMF's series (its World Economic Outlook's), read
    # from its bake alone, and the last year of it drawn. ⚠ Its later years, forecasts among them, are neither baked nor read.
    older_gdp: tuple[str, pd.Timestamp] | None = None
    # The levels' interest over four of Eurostat's quarters, as general government's, not by the year (Sweden's, Romania's; the nation's
    # code in ``de_data.EURO_LEVELS_BY_QUARTER_GEOS`` too).
    levels_by_quarter: bool = False
    # General government's interest before Eurostat's quarters begin: its yearly accounts, each year at its last day (the European
    # Union's, 1995 to 2001, Poland's, Czechia's and Hungary's to 1998; its code in ``de_data.EURO_YEARS_BEFORE_QUARTERS_GEOS`` too).
    years_before_quarters: bool = False
    # Eurostat's table of its balance of payments, by quarters: the nations' with the rest of the world, or the European Union's
    # with the world outside it.
    payments_dataset: str = "bop_c6_q"
    # The column of its debt at market value, the BIS's (``market_value``, batch 54.55); None: it has none (the European Union).
    market_debt_column: str | None = None

    @property
    def monthly_yields(self) -> tuple[str, ...]:
        """The columns with a monthly yield: the OECD's on FRED (``yield_series``), the 10-year from Eurostat (``convergence_yield``), or the month ends (``month_end_yields``)."""
        return (*self.yield_series, *(("10-Year",) if self.convergence_yield else ()), *self.month_end_yields)


# France (batch 14.3, decision 171, 9.3; its balance of payments 9.4, its consumer prices before 1996 9.5, its series
# baked 9.6). Measured 2026-11-19 and again 2026-11-20 (``G:\Research\Claude\ratesplot_b143\measure_fr.py``).
# The 10-year from 1960-01. Against Eurostat's convergence-criterion yield (``irt_lt_mcby_m``, from 1980;
# ``check_sources`` fr_joins): equal every month from 2000-01 (4.89 both in 2026-10), within 0.1 point 1987 to 1999,
# and 0.4 to 1.2 points above it 1980 to 1986, where the two measure different bonds. The Banque de France's Webstat
# has daily yields, behind a key Terry has not registered. Debt from 1995, GDP from 1980, interest from 1995, the
# population from 1980; francs before 1999 at 6.55957. The national price index (``FRACPIALLMINMEI``) 1955-01 to
# 2025-03; measured 2026-11-21 (``G:\Research\Claude\ratesplot_b143c\measure_fr_cpi.py``): in the 339 months both
# have a 12-month rise, the harmonised index's runs above the national one's by 0.19 point on average, by 1.04 at
# most (2023-01).
# Its yields since 9.14 (decision 185): the Banque de France's daily OAT yields at constant maturity on Webstat (TEC),
# measured 2026-11-24 (``G:\Research\Claude\ratesplot_b143fr\measure_webstat.py``, ``analyse_webstat.py``, from each
# series' whole answer), each to 2026-11-23, a row for every calendar day, a value on business days alone: 1, 2, 3, 5,
# 7, 10, 15, 20 years from 2004-11-03, about 5,645 values each; 25 years from 2006-10-24, 30 years from 2006-10-02;
# no gap over three business days but the 25-year's first week. The 10-year's monthly averages against the OECD's
# (``IRLTLT01FRM156N``, drawn alone before 9.14): within 0.005 every month from 2025, up to 0.12 apart from 2008 to
# 2023 (the OECD's a benchmark bond, Webstat's interpolated between the two OATs either side of ten years); 0.008
# apart in 2004-11, where the daily begins. So the OECD's is drawn before 2004-11 alone. The 15- and 25-year are left
# out: no such term on the chart.
FRANCE = EuroNation(
    key="fr",
    name="France",
    adjective="French",
    geo="FR",
    yield_series={"10-Year": "IRLTLT01FRM156N"},
    daily_yields={column: WEBSTAT_YIELD_KEY.format(years=years) for column, years in (
        ("1-Year", 1), ("2-Year", 2), ("3-Year", 3), ("5-Year", 5), ("7-Year", 7), ("10-Year", 10),
        ("20-Year", 20), ("30-Year", 30))},
    daily_source=WEBSTAT_BAKED_SOURCE,
    yield_earliest={"1-Year": pd.Timestamp("2004-11-03"), "2-Year": pd.Timestamp("2004-11-03"),
                    "3-Year": pd.Timestamp("2004-11-03"), "5-Year": pd.Timestamp("2004-11-03"),
                    "7-Year": pd.Timestamp("2004-11-03"), "10-Year": pd.Timestamp("1960-01-01"),
                    "20-Year": pd.Timestamp("2004-11-03"), "30-Year": pd.Timestamp("2006-10-02")},
    ecb_annual_debt=("GFS", "A.N.FR.W0.S13.S1.C.L.LE.GD.T._Z.XDC._T.F.V.N._T", "XDC"),
    level_sectors={"f": ("S1311",), "m": ("S1313",)},
    cpi_history_series="FRACPIALLMINMEI",
    cpi_history_stopped=pd.Timestamp("2025-03-01"),
    debt_column=FR_DEBT_COLUMN,
    market_debt_column=FR_MARKET_DEBT_COLUMN,
    interest_column=FR_INTEREST_COLUMN,
    series_earliest={
        "French General Government Debt (the ECB's year ends from 1995, Eurostat's quarters from 2000)": pd.Timestamp("1995-12-31"),
        "TTM Nominal GDP (Eurostat's quarters from 1980)": pd.Timestamp("1980-12-31"),
        "TTM French Interest Payable (Eurostat's quarters from 1995)": pd.Timestamp("1995-12-31"),
    },
)

# Portugal (batch 14.3, decision 175, 9.7), the second nation of the euro area's path. Measured 2026-11-22
# (``G:\Research\Claude\ratesplot_b143pt\measure_pt.py``, ``probe_pt.py``, ``measure_pt_cpi.py``). The OECD's 10-year
# from 1993-07, equal to Eurostat's convergence yield to its rounding (0.01) in all 400 months both have; Eurostat's
# runs from 1986, but falls 2.4 points from 1993-06 to 1993-07, where the OECD's and the ECB's begin: a different bond
# before. Debt from 1995 (the ECB's year ends, Eurostat's quarters from 2000), GDP and the population from 1995,
# interest from 1999 (Eurostat's quarters of S13; its levels' quarters from 2008, so their interest is the yearly
# accounts', from 1995, as France's); escudos before 1999 at 200.482. No state level (S1312 empty). Each subsector's
# debt is consolidated within it alone, so central government's runs above general government's (316 against 294
# billion in 2026-Q2). The national price index (``PRTCPIALLMINMEI``) 1955-01 to 2025-04: in the 340 months both
# have a 12-month rise, the harmonised index's runs above the national one's by 0.02 point on average, by 1.60 at
# most (2023-08).
# Its yields since 9.13 (decision 183): the Banco de Portugal's daily yields on BPstat, five terms, measured
# 2026-11-23 (``G:\Research\Claude\ratesplot_bpstat\measure_terms.py``, from the dataset's whole answer), each to
# 2026-11-13: the 10-year 8,539 days from 1993-07-16, holiday gaps alone (six days at most); the 2-year from
# 1993-07-16, gaps of five months a year to 1998 and 1998-07-24 to 1998-12-23, 2002-07-17 to 2003-02-13; the 3-year
# from 1993-07-16, gaps of five months a year to 1998; the 5-year from 1994-02-04, gaps to 1998-01; the 7-year from
# 1993-07-16, gaps 1993-10-22 to 1995-12-27 and 2015-02-03 to 2016-04-19. Each month's average equals BPstat's own
# monthly to 0.006 in 372 of 376 months (3-year), 378/378 (5-year), 361/362 (7-year), 399/400 (10-year), and the
# 10-year's the OECD's monthly (FRED ``IRLTLT01PTM156N``, drawn before 9.13) in all 400. BPstat's 4-year is left
# out: no such term on the chart. The gaps are drawn as breaks (``fetch_yields``).
PORTUGAL = EuroNation(
    key="pt",
    name="Portugal",
    adjective="Portuguese",
    geo="PT",
    yield_series={},
    daily_yields={"2-Year": "12099454", "3-Year": "12099455", "5-Year": "12099457", "7-Year": "12099458",
                  "10-Year": "12099459"},
    yield_earliest={"2-Year": pd.Timestamp("1993-07-16"), "3-Year": pd.Timestamp("1993-07-16"),
                    "5-Year": pd.Timestamp("1994-02-04"), "7-Year": pd.Timestamp("1993-07-16"),
                    "10-Year": pd.Timestamp("1993-07-16")},
    ecb_annual_debt=("GFS", "A.N.PT.W0.S13.S1.C.L.LE.GD.T._Z.XDC._T.F.V.N._T", "XDC"),
    level_sectors={"f": ("S1311",), "m": ("S1313",)},
    cpi_history_series="PRTCPIALLMINMEI",
    cpi_history_stopped=pd.Timestamp("2025-04-01"),
    debt_column=PT_DEBT_COLUMN,
    market_debt_column=PT_MARKET_DEBT_COLUMN,
    interest_column=PT_INTEREST_COLUMN,
    series_earliest={
        "Portuguese General Government Debt (the ECB's year ends from 1995, Eurostat's quarters from 2000)": pd.Timestamp("1995-12-31"),
        "TTM Nominal GDP (Eurostat's quarters from 1995)": pd.Timestamp("1995-12-31"),
        "TTM Portuguese Interest Payable (Eurostat's quarters from 1999)": pd.Timestamp("1999-12-31"),
    },
)

# Italy (batch 14.3, decision 177, 9.9), the third nation of the euro area's path. Measured 2026-11-22
# (``G:\Research\Claude\ratesplot_b143it\measure_it.py``, ``probe_it.py``, ``measure_cpi_it.py``). The OECD's 10-year
# from 1991-03, equal to Eurostat's convergence yield to 0.005 in all 428 months both have; Eurostat's runs from
# 1980-01 with no step where the OECD's begins (13.78 in 1991-02, 13.77 in 1991-03), and is joined before it since
# 9.10 (decision 178, at Terry's word: decision 177's alternative). Debt from 1995 (the ECB's year ends, Eurostat's quarters from
# 2000), GDP and the population from 1995, interest from 1999 (Eurostat's quarters of S13; the levels' interest the
# yearly accounts', from 1995, as France's); lire before 1999 at 1,936.27. No state level (S1312 empty). The national
# price index (``ITACPIALLMINMEI``) 1955-01 to 2025-03: in the 339 months both have a 12-month rise, the harmonised
# index's runs above the national one's by 0.09 point on average, by 1.43 at most (2001-02).
ITALY = EuroNation(
    key="it",
    name="Italy",
    adjective="Italian",
    geo="IT",
    yield_series={"10-Year": "IRLTLT01ITM156N"},
    yield_earliest={"10-Year": pd.Timestamp("1980-01-01")},
    ecb_annual_debt=("GFS", "A.N.IT.W0.S13.S1.C.L.LE.GD.T._Z.XDC._T.F.V.N._T", "XDC"),
    level_sectors={"f": ("S1311",), "m": ("S1313",)},
    cpi_history_series="ITACPIALLMINMEI",
    cpi_history_stopped=pd.Timestamp("2025-03-01"),
    debt_column=IT_DEBT_COLUMN,
    market_debt_column=IT_MARKET_DEBT_COLUMN,
    interest_column=IT_INTEREST_COLUMN,
    series_earliest={
        "Italian General Government Debt (the ECB's year ends from 1995, Eurostat's quarters from 2000)": pd.Timestamp("1995-12-31"),
        "TTM Nominal GDP (Eurostat's quarters from 1995)": pd.Timestamp("1995-12-31"),
        "TTM Italian Interest Payable (Eurostat's quarters from 1999)": pd.Timestamp("1999-12-31"),
    },
    yield_history_from=pd.Timestamp("1980-01-01"),
)

# Spain (batch 14.3, decision 180, 9.11), the fourth nation of the euro area's path. Measured 2026-11-23
# (``G:\Research\Claude\ratesplot_b143es\measure_es.py``, ``probe_es.py``, ``measure_cpi_es.py``). The OECD's 10-year
# from 1980-01; Eurostat's convergence yield runs from 1980-01 too, up to 1.22 points away before 1991 (91 months
# over 0.006), so not joined. Debt and interest by Eurostat's quarters from 1995-Q1 (the ECB's year ends, from 1995,
# only if Eurostat fails); GDP and the population from 1995; pesetas before 1999 at 166.386. A state level, the
# autonomous communities (S1312, 355 of 1,763 billion in 2026-Q2), drawn as Germany's Länder are; each subsector's
# debt consolidated within it alone. The national price index (``ESPCPIALLMINMEI``) 1954-03 to 2025-03: in the 339
# months both have a 12-month rise, the harmonised index's runs below the national one's by 0.01 point on average,
# 1.59 apart at most (2001-08).
# Its yields since 9.25 (batch 51.3, decision 202): the Banco de España's daily yields of the State's bonds on the
# secondary market, its table ti_1_3, measured 2026-12-02 (``G:\Research\Claude\ratesplot_b513\probe\measure_es.py``,
# from the whole table), each to 2026-11-30, three decimals: the 10-year (D_G0B1F0ZP) 8,873 figures from 1989-07-18,
# but one figure then none for 846 days, so drawn from 1991-11-11, holiday gaps alone after (8 days at most); the
# 3-year (D_G0B1F0ZN) from 1987-08-03, the 5-year (D_G0B1F0ZO) from 1988-09-12, no gap over five days since 2015,
# before 1996 a few of three to eight weeks and one of 27 (the 5-year, 1990-02-13 to 1990-08-23), drawn as breaks. Each month's average of the 10-year equals the OECD's
# monthly 10-year (``IRLTLT01ESM156N``, drawn alone before 9.25) to 0.0006 in all 421 months both have, 1989-07 to
# 2026-10, so the OECD's is drawn before 1991-11-11 alone. Left out: the 15-year (no such term on the chart) and the
# bills, quoted only on the days they trade (gaps of two to three weeks every year).
SPAIN = EuroNation(
    key="es",
    name="Spain",
    adjective="Spanish",
    geo="ES",
    yield_series={"10-Year": "IRLTLT01ESM156N"},
    daily_yields={"3-Year": "D_G0B1F0ZN", "5-Year": "D_G0B1F0ZO", "10-Year": "D_G0B1F0ZP"},
    daily_source=BDE_BAKED_SOURCE,
    daily_from={"10-Year": pd.Timestamp("1991-11-11")},
    yield_earliest={"3-Year": pd.Timestamp("1987-08-03"), "5-Year": pd.Timestamp("1988-09-12"),
                    "10-Year": pd.Timestamp("1980-01-01")},
    ecb_annual_debt=("GFS", "A.N.ES.W0.S13.S1.C.L.LE.GD.T._Z.XDC._T.F.V.N._T", "XDC"),
    level_sectors={"f": ("S1311",), "n": ("S1312", "S1313"), "p": ("S1312",), "m": ("S1313",)},
    cpi_history_series="ESPCPIALLMINMEI",
    cpi_history_stopped=pd.Timestamp("2025-03-01"),
    debt_column=ES_DEBT_COLUMN,
    market_debt_column=ES_MARKET_DEBT_COLUMN,
    interest_column=ES_INTEREST_COLUMN,
    series_earliest={
        "Spanish General Government Debt (Eurostat's quarters from 1995)": pd.Timestamp("1995-03-31"),
        "TTM Nominal GDP (Eurostat's quarters from 1995)": pd.Timestamp("1995-12-31"),
        "TTM Spanish Interest Payable (Eurostat's quarters from 1995)": pd.Timestamp("1995-12-31"),
    },
)

# The Netherlands (batch 14.3, decision 182, 9.12), the fifth nation of the euro area's path. Measured 2026-11-23
# (``G:\Research\Claude\ratesplot_b143nl\measure_nl.py``, ``probe_nl.py``, ``measure_cpi_nl.py``, ``bop_nl.py``).
# The OECD's 10-year from 1959-01, none missing; Eurostat's convergence yield runs from 1986-04, up to 0.066 points
# from it before 1993 (49 months over 0.006), so not used. Debt from 1995 (the ECB's year ends, Eurostat's quarters
# from 2000), GDP and the population from 1995, interest from 1999 (Eurostat's quarters of S13; the levels' interest
# the yearly accounts', from 1995, as France's); guilders before 1999 at 2.20371. No state level (S1312 empty). Each
# subsector's debt is consolidated within it alone, so central government's runs above general government's (582
# against 524 billion in 2026-Q2). The national price index (``NLDCPIALLMINMEI``) 1960-04 to 2025-04: in the 340
# months both have a 12-month rise, the harmonised index's runs above the national one's by 0.06 point on average,
# by 2.53 at most (2022-09).
NETHERLANDS = EuroNation(
    key="nl",
    name="Netherlands",
    adjective="Dutch",
    geo="NL",
    yield_series={"10-Year": "IRLTLT01NLM156N"},
    yield_earliest={"10-Year": pd.Timestamp("1959-01-01")},
    ecb_annual_debt=("GFS", "A.N.NL.W0.S13.S1.C.L.LE.GD.T._Z.XDC._T.F.V.N._T", "XDC"),
    level_sectors={"f": ("S1311",), "m": ("S1313",)},
    cpi_history_series="NLDCPIALLMINMEI",
    cpi_history_stopped=pd.Timestamp("2025-04-01"),
    debt_column=NL_DEBT_COLUMN,
    market_debt_column=NL_MARKET_DEBT_COLUMN,
    interest_column=NL_INTEREST_COLUMN,
    series_earliest={
        "Dutch General Government Debt (the ECB's year ends from 1995, Eurostat's quarters from 2000)": pd.Timestamp("1995-12-31"),
        "TTM Nominal GDP (Eurostat's quarters from 1995)": pd.Timestamp("1995-12-31"),
        "TTM Dutch Interest Payable (Eurostat's quarters from 1999)": pd.Timestamp("1999-12-31"),
    },
)

# Finland (batch 14.3, decision 210, 9.32), the sixth. Measured 2026-12-10 (``G:\Research\Claude\ratesplot_b143fi\``:
# ``yield_gap2.py``, ``probe_fi.py``, ``measure_cpi_fi.py``, ``bop_fi.py``, ``float_fi.py``). The 10-year Eurostat's
# convergence yield alone: 1987-11 on, none missing, equal to the ECB's copy to 0.005 in all 423 months both have;
# the OECD's on FRED (``IRLTLT01FIM156N``, from 1988-01) lacks 1990-02, stands up to 0.63 points away in ten months
# of 1990 and 1991, and gives 2.41 for 2022-12 where the other two give 2.71. Debt from 1995 (the ECB's year ends,
# Eurostat's quarters from 2000), GDP and the population from 1990, interest from 1999 (Eurostat's quarters of S13;
# the levels' interest the yearly accounts', from 1975, as France's otherwise); markkas before 1999 at 5.94573. No
# state level (S1312 empty). The national price index (``FINCPIALLMINMEI``) 1955-01 to 2025-03: in the 339 months
# both have a 12-month rise, the harmonised index's runs above the national one's by 0.04 point on average, 2.53
# apart at most (2023-11).
FINLAND = EuroNation(
    key="fi",
    name="Finland",
    adjective="Finnish",
    geo="FI",
    yield_series={},
    convergence_yield=True,
    yield_earliest={"10-Year": pd.Timestamp("1987-11-01")},
    ecb_annual_debt=("GFS", "A.N.FI.W0.S13.S1.C.L.LE.GD.T._Z.XDC._T.F.V.N._T", "XDC"),
    level_sectors={"f": ("S1311",), "m": ("S1313",)},
    cpi_history_series="FINCPIALLMINMEI",
    cpi_history_stopped=pd.Timestamp("2025-03-01"),
    debt_column=FI_DEBT_COLUMN,
    market_debt_column=FI_MARKET_DEBT_COLUMN,
    interest_column=FI_INTEREST_COLUMN,
    series_earliest={
        "Finnish General Government Debt (the ECB's year ends from 1995, Eurostat's quarters from 2000)": pd.Timestamp("1995-12-31"),
        "TTM Nominal GDP (Eurostat's quarters from 1990)": pd.Timestamp("1990-12-31"),
        "TTM Finnish Interest Payable (Eurostat's quarters from 1999)": pd.Timestamp("1999-12-31"),
    },
)

# Ireland (batch 14.3, decision 211, 9.33), the seventh. Measured 2026-12-10 (``G:\Research\Claude\ratesplot_b143ie\``:
# ``look1.py``, ``look2.py``, ``look3.py``, ``bop_ie.py``, ``float_ie.py``, ``share.py``). The 10-year the OECD's on
# FRED, 1970-12 on, none missing: equal to the ECB's and Eurostat's from 1993-01 to 0.013; in the 53 months before it
# that Eurostat's has (from 1988-08) 0.36 points above it on average, 0.94 at most (1992-09). Debt from 1995 (the ECB's
# year ends, Eurostat's quarters from 2000), GDP and the population from 1995, interest from 2002 (Eurostat's quarters
# of S13; its yearly accounts, the levels' too, from 1995); Irish pounds before 1999 at 0.787564. No state level (S1312
# empty); the social security funds owe nothing. GDP is swollen by multinationals' accounts (up 36% in 2015 alone): the
# CSO's modified GNI was 55.4% of it in 2025, so ratios to GDP read low. The national price index
# (``IRLCPIALLMINMEI``) 1955-02 to 2025-04 was quarterly until 1996-11, each figure its quarter's middle month's
# (those months alone on FRED to 1975-11, each figure repeated for its quarter's others after), so it is held by
# quarter and scaled at 1996-02: the rises of 1996 then stand 0.07 point from the national index's own on average,
# 0.82 scaled at 1996-01. In the 340 months both have a 12-month rise (from 1997-01), the harmonised index's runs
# below the national one's by 0.18 point on average, up to 3.61 apart (2009-10: mortgage interest is in the national
# index alone).
IRELAND = EuroNation(
    key="ie",
    name="Ireland",
    adjective="Irish",
    geo="IE",
    yield_series={"10-Year": "IRLTLT01IEM156N"},
    yield_earliest={"10-Year": pd.Timestamp("1970-12-01")},
    ecb_annual_debt=("GFS", "A.N.IE.W0.S13.S1.C.L.LE.GD.T._Z.XDC._T.F.V.N._T", "XDC"),
    level_sectors={"f": ("S1311",), "m": ("S1313",)},
    cpi_history_series="IRLCPIALLMINMEI",
    cpi_history_stopped=pd.Timestamp("2025-04-01"),
    cpi_history_quarterly=True,
    debt_column=IE_DEBT_COLUMN,
    market_debt_column=IE_MARKET_DEBT_COLUMN,
    interest_column=IE_INTEREST_COLUMN,
    series_earliest={
        "Irish General Government Debt (the ECB's year ends from 1995, Eurostat's quarters from 2000)": pd.Timestamp("1995-12-31"),
        "TTM Nominal GDP (Eurostat's quarters from 1995)": pd.Timestamp("1995-12-31"),
        "TTM Irish Interest Payable (Eurostat's quarters from 2002)": pd.Timestamp("2002-12-31"),
    },
)

# Denmark (batch 14.3, decision 212), not of the euro area: its amounts in kroner, its policy and overnight rates its own
# (``dk_data``), the rest Eurostat's and the ECB's for DK. Measured 2026-12-10 (``G:\Research\Claude\ratesplot_b143dk\``:
# ``look_euro.py``, ``look_mir.py``, ``measure_cpi_dk.py``). The 10-year Eurostat's convergence yield alone, as
# Finland's: 1983-06 on, none missing, equal to the OECD's on FRED (from 1987-01) and to the ECB's copy to 0.005 in
# every month; Statistics Denmark's own 10-year (MPK3, from 1987-01) is another measure, up to 0.74 points away. No
# daily yields (its table DNRENTM's stopped in 2012-11). Debt from 1995 (the ECB's year ends, Eurostat's quarters from
# 2000), GDP and the population from 1995, interest from 1999 (Eurostat's quarters of S13; the levels' interest the
# yearly accounts', from 1995, as France's). No state level (S1312 empty); the social security funds owe 0.4 billion.
# The national price index (``DNKCPIALLMINMEI``) 1967-01 to 2025-04, monthly: in the 340 months both have a 12-month
# rise, the harmonised index's runs below the national one's by 0.10 point on average, 1.26 apart at most (2022-10).
DENMARK = EuroNation(
    key="dk",
    name="Denmark",
    adjective="Danish",
    geo="DK",
    yield_series={},
    convergence_yield=True,
    yield_earliest={"10-Year": pd.Timestamp("1983-06-01")},
    ecb_annual_debt=("GFS", "A.N.DK.W0.S13.S1.C.L.LE.GD.T._Z.XDC._T.F.V.N._T", "XDC"),
    level_sectors={"f": ("S1311",), "m": ("S1313",)},
    cpi_history_series="DNKCPIALLMINMEI",
    cpi_history_stopped=pd.Timestamp("2025-04-01"),
    debt_column=DK_DEBT_COLUMN,
    market_debt_column=DK_MARKET_DEBT_COLUMN,
    interest_column=DK_INTEREST_COLUMN,
    series_earliest={
        "Danish General Government Debt (the ECB's year ends from 1995, Eurostat's quarters from 2000)": pd.Timestamp("1995-12-31"),
        "TTM Nominal GDP (Eurostat's quarters from 1995)": pd.Timestamp("1995-12-31"),
        "TTM Danish Interest Payable (Eurostat's quarters from 1999)": pd.Timestamp("1999-12-31"),
    },
)

# Norway (batch 14.3, decision 215), not of the European Union: its amounts in kroner, its policy rate the BIS's and
# its mortgage rates Statistics Norway's (``no_data``), the rest Eurostat's and FRED's for NO. Measured 2026-12-15
# (``G:\Research\Claude\ratesplot_b143no\``: ``look_no.py``, ``measure_no.py``). The 10-year the OECD's on FRED,
# 1985-01 on, none missing (Eurostat has no Norwegian convergence yield, the ECB none; Norges Bank's daily yields are
# on its data host only, which is not asked). Debt from Eurostat's quarters alone, 2000-Q1 on (the ECB has none), as
# published: it jumps by +23 to +31% in the fourth quarters of 2021 and 2023 to 2025, each falling back a quarter
# later, and in 2026-Q2. Interest from 2002 (Eurostat's quarters of S13; the levels' interest the yearly accounts', from 1995,
# as France's). GDP from 1978, the whole economy (oil and gas in it); the population from 1995. No state level (S1312
# empty), no social security funds (S1314 empty). The national price index (``NORCPIALLMINMEI``) 1955-01 to 2025-04,
# equal to Statistics Norway's own in level and in every 12-month rise from 1980; the harmonised index from 2000-01
# only, its 12-month rises 0.28 point from the national index's on average (0.99 at most, 2008-01).
NORWAY = EuroNation(
    key="no",
    name="Norway",
    adjective="Norwegian",
    geo="NO",
    yield_series={"10-Year": "IRLTLT01NOM156N"},
    yield_earliest={"10-Year": pd.Timestamp("1985-01-01")},
    ecb_annual_debt=None,
    level_sectors={"f": ("S1311",), "m": ("S1313",)},
    cpi_history_series="NORCPIALLMINMEI",
    cpi_history_stopped=pd.Timestamp("2025-04-01"),
    debt_column=NO_DEBT_COLUMN,
    market_debt_column=NO_MARKET_DEBT_COLUMN,
    interest_column=NO_INTEREST_COLUMN,
    series_earliest={
        "Norwegian General Government Debt (Eurostat's quarters from 2000)": pd.Timestamp("2000-03-31"),
        "TTM Nominal GDP (Eurostat's quarters from 1978)": pd.Timestamp("1978-12-31"),
        "TTM Norwegian Interest Payable (Eurostat's quarters from 2002)": pd.Timestamp("2002-12-31"),
    },
)

# Sweden (batch 14.3), of the European Union but not the euro area: its amounts in kronor, its yields and its policy and
# overnight rates the Riksbank's (``se_data``), the rest Eurostat's, the ECB's, the IMF's and FRED's. Measured 2026-12-26
# (``G:\Research\Claude\ratesplot_s143_sweden\survey.md``). Debt from 1995 (the ECB's year ends, Eurostat's quarters from
# 1996-Q1), equal to the BIS's in all 122 quarters; the two levels' add up to 1.5% more than the whole in 2026-Q2 and to
# 17 to 23% more until 2000, what they and the social security funds owe each other in them. Interest from 1995-Q1, its
# quarters the yearly accounts' exactly, the levels' too. GDP from 1993-Q1, before it the IMF's by the year from 1980, equal to Eurostat's sums from 1993; the population from 1993. No state level
# (S1312 empty). The national price index (``SWECPIALLMINMEI``) 1955-01 to 2025-03: in the 339 months both have a 12-month rise,
# the harmonised index's runs above the national one's by 0.16 point on average, 3.62 apart at most (2009-10: mortgage interest
# is in the national index alone, and in neither the harmonised one nor the Riksbank's own target index).
SWEDEN = EuroNation(
    key="se",
    name="Sweden",
    adjective="Swedish",
    geo="SE",
    yield_series={},
    yield_earliest=SE_YIELD_EARLIEST,
    ecb_annual_debt=("GFS", "A.N.SE.W0.S13.S1.C.L.LE.GD.T._Z.XDC._T.F.V.N._T", "XDC"),
    level_sectors={"f": ("S1311",), "m": ("S1313",)},
    cpi_history_series="SWECPIALLMINMEI",
    cpi_history_stopped=pd.Timestamp("2025-03-01"),
    debt_column=SE_DEBT_COLUMN,
    market_debt_column=SE_MARKET_DEBT_COLUMN,
    interest_column=SE_INTEREST_COLUMN,
    series_earliest={
        "Swedish General Government Debt (the ECB's year ends from 1995, Eurostat's quarters from 1996)": pd.Timestamp("1995-12-31"),
        "TTM Nominal GDP (the IMF's years from 1980, Eurostat's quarters from 1993)": pd.Timestamp("1980-12-31"),
        "TTM Swedish Interest Payable (Eurostat's quarters from 1995)": pd.Timestamp("1995-12-31"),
    },
    daily_yields=SE_YIELD_SERIES,
    daily_source=RIKSBANK_BAKED_SOURCE,
    older_gdp=("SWE.NGDP.A", pd.Timestamp("1992-12-31")),
    levels_by_quarter=True,
)

# Poland (batch 14.3), of the European Union but not the euro area: its amounts in złotys, its policy rate the BIS's and its overnight rate
# Narodowy Bank Polski's (``ce_data``), the rest Eurostat's, the ECB's, the IMF's and FRED's. It, Czechia, Hungary and Romania measured 2026-12-27
# (``G:\Research\Claude\ratesplot_s143_visegrad_ro\survey.md``). The 10-year Eurostat's convergence yield alone, 2001-01 on, none missing: ⚠ its
# daily yields, the exchange's fixing, may be passed on only under a licence. Debt from 1995 (the ECB's year ends, Eurostat's quarters from 2000, equal
# at every year end); the two levels' add up to 4.5% more than the whole in 2026-Q2, what they and the social security funds owe each other in
# them. Interest by the year from 1995 and by the quarter from 1999-Q1, its levels' by the year alone. GDP from 1995-Q1, before it the
# IMF's by the year from 1980, 0.979 to 1.000 of Eurostat's sums from 1995. ⚠ Local interest of 1996, as Eurostat has it, is 27.7 billion, more than the
# whole's 19.3; and the population falls by 772,000 from 2019-Q4 to 2020-Q1 and rises by 908,000 from 2021-Q4 to 2022-Q1, counts changed, not people. ⚠ Every amount in the złoty of 1995, 10,000 of those before it. No state
# level (S1312 empty). The national price index (``POLCPIALLMINMEI``) 1989-01 to 2025-03: up 1,200% in the year to 1990-03; its 12-month rises are 0.15 to 0.34
# point from the harmonised index's on average in the four nations, 3.08 apart at most (Hungary's, 2022-08).
POLAND = EuroNation(
    key="pl",
    name="Poland",
    adjective="Polish",
    geo="PL",
    yield_series={},
    convergence_yield=True,
    yield_earliest={"10-Year": pd.Timestamp("2001-01-01")},
    ecb_annual_debt=("GFS", "A.N.PL.W0.S13.S1.C.L.LE.GD.T._Z.XDC._T.F.V.N._T", "XDC"),
    level_sectors={"f": ("S1311",), "m": ("S1313",)},
    cpi_history_series="POLCPIALLMINMEI",
    cpi_history_stopped=pd.Timestamp("2025-03-01"),
    debt_column=PL_DEBT_COLUMN,
    market_debt_column=PL_MARKET_DEBT_COLUMN,
    interest_column=PL_INTEREST_COLUMN,
    series_earliest={
        "Polish General Government Debt (the ECB's year ends from 1995, Eurostat's quarters from 2000)": pd.Timestamp("1995-12-31"),
        "TTM Nominal GDP (the IMF's years from 1980, Eurostat's quarters from 1995)": pd.Timestamp("1980-12-31"),
        "TTM Polish Interest Payable (Eurostat's years from 1995, its quarters from 1999)": pd.Timestamp("1995-12-31"),
    },
    older_gdp=("POL.NGDP.A", pd.Timestamp("1994-12-31")),
    years_before_quarters=True,
)

# Czechia (batch 14.3), as Poland, in koruny: its overnight rate the Czech National Bank's (``ce_data``). The 10-year Eurostat's, 2000-04 on, none
# missing; no daily yields were found that a program may read. Debt, interest and the population as Poland's; the levels' debts add up to 3.5% more than the whole; the levels' interest
# by the year from 1995, though its quarters have it from 2003, so that the line is one. GDP from 1995-Q1: the IMF has none before. The national price index
# the BIS's (``M.CZ.628``) from 1990-01: FRED's begins 1991-01, after the 27% of that month.
CZECHIA = EuroNation(
    key="cz",
    name="Czechia",
    adjective="Czech",
    geo="CZ",
    yield_series={},
    convergence_yield=True,
    yield_earliest={"10-Year": pd.Timestamp("2000-04-01")},
    ecb_annual_debt=("GFS", "A.N.CZ.W0.S13.S1.C.L.LE.GD.T._Z.XDC._T.F.V.N._T", "XDC"),
    level_sectors={"f": ("S1311",), "m": ("S1313",)},
    cpi_history_series=None,
    cpi_history_stopped=None,
    bis_cpi_history="M.CZ.628",
    debt_column=CZ_DEBT_COLUMN,
    market_debt_column=CZ_MARKET_DEBT_COLUMN,
    interest_column=CZ_INTEREST_COLUMN,
    series_earliest={
        "Czech General Government Debt (the ECB's year ends from 1995, Eurostat's quarters from 2000)": pd.Timestamp("1995-12-31"),
        "TTM Nominal GDP (Eurostat's quarters from 1995)": pd.Timestamp("1995-12-31"),
        "TTM Czech Interest Payable (Eurostat's years from 1995, its quarters from 1999)": pd.Timestamp("1995-12-31"),
    },
    years_before_quarters=True,
)

# Hungary (batch 14.3), as Poland, in forints: its yields its debt agency's days (``ce_data.akk_series``) from 2002-01-03, the 20-year from 2020-05-20, and before them the
# Magyar Nemzeti Bank's of the month ends, from 1997-02, the 10-year from 1999-01, drawn as steps; its overnight rate that bank's. The 10-year's monthly means are Eurostat's
# (``irt_lt_mcby_m``) within 0.016. Debt by Eurostat's quarters from 1995-Q1, and before them the BIS's from 1969-Q4, on FRED (``QHUGANXDCA``), 0.974 to 1.000 of
# Eurostat's since: ⚠ 12% up in 1995-Q1; the two levels' add up to 1.4% more than the whole. Interest as Poland's. GDP from 1995-Q1, before it the IMF's by the
# year from 1980, 0.997 to 1.001 of Eurostat's sums from 1995. The national price index (``HUNCPIALLMINMEI``) 1980-01 to 2025-04.
HUNGARY = EuroNation(
    key="hu",
    name="Hungary",
    adjective="Hungarian",
    geo="HU",
    yield_series={},
    yield_earliest=HU_YIELD_EARLIEST,
    ecb_annual_debt=None,
    level_sectors={"f": ("S1311",), "m": ("S1313",)},
    cpi_history_series="HUNCPIALLMINMEI",
    cpi_history_stopped=pd.Timestamp("2025-04-01"),
    debt_column=HU_DEBT_COLUMN,
    market_debt_column=HU_MARKET_DEBT_COLUMN,
    interest_column=HU_INTEREST_COLUMN,
    series_earliest={
        "Hungarian General Government Debt (the BIS's quarters from 1969, Eurostat's from 1995)": pd.Timestamp("1969-12-31"),
        "TTM Nominal GDP (the IMF's years from 1980, Eurostat's quarters from 1995)": pd.Timestamp("1980-12-31"),
        "TTM Hungarian Interest Payable (Eurostat's years from 1995, its quarters from 1999)": pd.Timestamp("1995-12-31"),
    },
    daily_yields=AKK_YIELD_SERIES,
    daily_source=AKK_BAKED_SOURCE,
    month_end_yields=MONTH_END_SERIES,
    older_debt=("QHUGANXDCA", pd.Timestamp("1994-12-31")),
    older_gdp=("HUN.NGDP.A", pd.Timestamp("1994-12-31")),
    years_before_quarters=True,
)

# Romania (batch 14.3), as Poland, in lei: its yields the midpoints of the bid and the ask of its central bank's daily fixing
# (``ce_data.bnr_yield_series``) from 2011-01-10, the 10-year's before them Eurostat's monthly averages from 2005-04; its overnight rate that bank's rate of the
# deals between banks. ⚠ The 10-year's midpoints stand within 0.12 of Eurostat's months by the year to 2022, and 0.33 to 0.54 above them since; Eurostat's of 2011-01, the
# last drawn, is 6.66 between 7.09 and 7.03, a notch in the line where its days begin at 7.21. Debt and GDP as
# Poland's, the IMF's years 0.957 to 1.020 of Eurostat's sums; the levels' debts add up to 3.7% more than the whole now and to as much as 31%. Interest by
# the quarter from 1995-Q1, the levels' too: ⚠ the local one is 0 in the first years. ⚠ Every amount in the leu of 2005-07-01, 10,000 of those before it. The national price
# index the BIS's (``M.RO.628``) from 1990-10, up 317% in the year to 1993-11; FRED has none.
ROMANIA = EuroNation(
    key="ro",
    name="Romania",
    adjective="Romanian",
    geo="RO",
    yield_series={},
    convergence_yield=True,
    yield_earliest={**dict.fromkeys(BNR_YIELD_SERIES, BNR_YIELDS_FROM), "10-Year": pd.Timestamp("2005-04-01")},
    ecb_annual_debt=("GFS", "A.N.RO.W0.S13.S1.C.L.LE.GD.T._Z.XDC._T.F.V.N._T", "XDC"),
    level_sectors={"f": ("S1311",), "m": ("S1313",)},
    cpi_history_series=None,
    cpi_history_stopped=None,
    bis_cpi_history="M.RO.628",
    debt_column=RO_DEBT_COLUMN,
    interest_column=RO_INTEREST_COLUMN,
    series_earliest={
        "Romanian General Government Debt (the ECB's year ends from 1995, Eurostat's quarters from 2000)": pd.Timestamp("1995-12-31"),
        "TTM Nominal GDP (the IMF's years from 1980, Eurostat's quarters from 1995)": pd.Timestamp("1980-12-31"),
        "TTM Romanian Interest Payable (Eurostat's quarters from 1995)": pd.Timestamp("1995-12-31"),
    },
    daily_yields=BNR_YIELD_SERIES,
    daily_source=BNR_BAKED_SOURCE,
    older_gdp=("ROU.NGDP.A", pd.Timestamp("1994-12-31")),
    levels_by_quarter=True,
)

# The European Union (batch 14.3, decision 244), its 27 members of today at every date (Eurostat's EU27_2020, the ECB's B6), never
# the UK. Measured 2026-12-26 (``G:\Research\Claude\ratesplot_s143_eu\survey.md``). The 10-year Eurostat's convergence yield, the
# members' average and no bond that trades, 2001-01 on, none missing (the ECB's own table has the euro area's, not the Union's). Debt
# from 1995 (the ECB's year ends, Eurostat's quarters from 2000, within 0.08% at every year end): the members' added up, not the Union's own
# bonds; its three levels add up to 0 to 2.9% more than the whole, with the social security funds 3 to 6%, what they owe each other in them. Interest by
# the quarter from 2002-Q1, before it by the year from 1995, which the quarters add up to within 0.04%; its levels' by the year. GDP
# and the population from 1995, the people of 2022 3.3 million more, Ukraine's refugees counted. State government (S1312) is
# Germany's, Austria's, Belgium's and Spain's. The harmonised index from 1999-12 alone: Eurostat's of the Union with the members of
# each date, from 1996, is up to 1.75 points a year from it. The balance of payments with the world outside the Union, from 1999.
EUROPEAN_UNION = EuroNation(
    key="eu",
    name="European Union",
    adjective="EU",
    geo=EUROPEAN_UNION_GEO,
    yield_series={},
    convergence_yield=True,
    yield_earliest={"10-Year": pd.Timestamp("2001-01-01")},
    ecb_annual_debt=("GFS", "A.N.B6.W0.S13.S1.C.L.LE.GD.T._Z.XDC._T.F.V.N._T", "XDC"),
    level_sectors={"f": ("S1311",), "n": ("S1312", "S1313"), "p": ("S1312",), "m": ("S1313",)},
    cpi_history_series=None,
    cpi_history_stopped=None,
    debt_column=EU_DEBT_COLUMN,
    interest_column=EU_INTEREST_COLUMN,
    series_earliest={
        "EU General Government Debt (the ECB's year ends from 1995, Eurostat's quarters from 2000)": pd.Timestamp("1995-12-31"),
        "TTM Nominal GDP (Eurostat's quarters from 1995)": pd.Timestamp("1995-12-31"),
        "TTM EU Interest Payable (Eurostat's years from 1995, its quarters from 2002)": pd.Timestamp("1995-12-31"),
    },
    years_before_quarters=True,
    payments_dataset="bop_eu6_q",
)

# The euro area's nations, by their keys (``config.EURO_NATION_KEYS``).
EURO_NATIONS = {nation.key: nation for nation in (FRANCE, PORTUGAL, ITALY, SPAIN, NETHERLANDS, FINLAND, IRELAND)}
# Every nation of this module, by its key (``config.EUROSTAT_NATION_KEYS``): the euro area's, then Denmark, Norway, Sweden, Poland, Czechia, Hungary and Romania, and
# the European Union.
EUROSTAT_NATIONS = {**EURO_NATIONS, **{nation.key: nation for nation in (DENMARK, NORWAY, SWEDEN, POLAND, CZECHIA, HUNGARY, ROMANIA, EUROPEAN_UNION)}}


def series_earliest(nation: EuroNation, config: PlotConfig) -> dict[str, pd.Timestamp]:
    """Return the first observation of the nation's inputs, by name, for the coverage warning: the chosen yields it has, then the rest."""
    daily_name = _DAILY_SOURCE_NAMES[nation.daily_source]
    earliest = {
        (f"{column} Yield (Eurostat's convergence yield, monthly average, then daily, {daily_name})" if nation.convergence_yield and column in nation.daily_yields and column in nation.monthly_yields
         else f"{column} Yield (Eurostat's convergence yield, monthly average)" if nation.convergence_yield and column not in nation.daily_yields
         else f"{column} Yield (the month ends, then daily, {daily_name})" if column in nation.month_end_yields
         else f"{column} Yield (Eurostat's convergence yield, then the OECD's; monthly averages)" if nation.yield_history_from
         else f"{column} Yield (the OECD's monthly averages, then the {daily_name}'s daily)"
         if column in nation.daily_yields and column in nation.yield_series
         else f"{column} Yield ({daily_name}, daily)" if column in nation.daily_yields
         else f"{column} Yield (OECD, monthly average)"): nation.yield_earliest[column]
        for column in config.fetched_yield_columns
        if column in nation.monthly_yields or column in nation.daily_yields
    }
    return {**earliest, **nation.series_earliest}


# The name of each service of daily yields (``EuroNation.daily_source``) in messages.
_DAILY_SOURCE_NAMES = {BPSTAT_BAKED_SOURCE: "Banco de Portugal", WEBSTAT_BAKED_SOURCE: "Banque de France",
                       BDE_BAKED_SOURCE: "Banco de España", RIKSBANK_BAKED_SOURCE: "Riksbank",
                       AKK_BAKED_SOURCE: AKK_NAMED, BNR_BAKED_SOURCE: BNR_YIELDS_NAMED}


def parse_bpstat(data: dict, series_id: str) -> pd.Series:
    """Return one BPstat series from its JSON-stat 2.0 answer: dated by each reference day, in percent.

    The answer must hold that series alone (``extension.series``), daily, in
    percent ("Percentage"), every dimension but ``reference_date`` of one
    category: so the values, a flat list, are the series' own in the order of
    its days. A day without a value is left out. No day at all (asked from a
    day after its last) is an empty series.
    """
    listed = [str(entry.get("id")) for entry in (data.get("extension") or {}).get("series", [])]
    if listed and listed != [series_id]:
        raise ValueError(f"expected BPstat series {series_id} alone, found {listed}")
    ids, sizes = data.get("id", []), data.get("size", [])
    if "reference_date" not in ids or len(ids) != len(sizes):
        raise ValueError("expected a JSON-stat dataset with a reference_date dimension")
    labels = {}
    for dim, size in zip(ids, sizes):
        if dim == "reference_date":
            continue
        if size != 1:
            raise ValueError(f"expected one category of BPstat's dimension {dim}, found {size}")
        dimension = data["dimension"][dim]
        labels[dimension.get("label")] = next(iter(dimension["category"].get("label", {}).values()), None)
    if labels.get("Periodicity") != "Daily" or labels.get("Unit of measure") != "Percentage":
        raise ValueError(f"expected BPstat series {series_id} daily in percent, found {labels.get('Periodicity')} in "
                         f"{labels.get('Unit of measure')}")
    index = data["dimension"]["reference_date"]["category"].get("index", [])
    days = sorted(index, key=index.get) if isinstance(index, dict) else list(index)
    values = data.get("value", [])
    if isinstance(values, dict):  # JSON-stat's sparse form, by position
        values = [values.get(str(position)) for position in range(len(days))]
    if len(values) != len(days):
        raise ValueError(f"BPstat series {series_id}: {len(values)} values for {len(days)} days")
    numbers = pd.to_numeric(pd.Series(values, dtype=object), errors="coerce").to_numpy(dtype=float)
    return pd.Series(numbers, index=pd.DatetimeIndex(days, name=DATE_COLUMN)).dropna().sort_index()


def bpstat_download(series_id: str, start: pd.Timestamp | None = None) -> pd.Series:
    """Ask BPstat for one series of ``BPSTAT_YIELD_DATASET``, from ``start`` (an ISO day, ``obs_since``) or whole (``parse_bpstat``)."""
    domain, dataset = BPSTAT_YIELD_DATASET
    params = {"lang": "EN", "series_ids": series_id}
    if start is not None:
        params["obs_since"] = f"{start:%Y-%m-%d}"
    response = bpstat_get(BPSTAT_DATA_URL.format(domain=domain, dataset=dataset), params)
    return parse_bpstat(response.json(), series_id)


def bpstat_series(series_id: str) -> pd.Series:
    """Return one BPstat series: its baked history (``ratesplot/data/bpstat/``), then its last two months asked for.

    As every live source (``baked.with_recent_part``): market yields, not
    revised, so the recent part is the last two months; with BPstat failing,
    the bake alone, with a warning; a series not baked is asked for whole.
    """
    return with_recent_part(
        BPSTAT_BAKED_SOURCE,
        series_id,
        f"Banco de Portugal {series_id}",
        lambda start: bpstat_download(series_id, start),
        RECENT_PART_UNREVISED,
    )


def parse_webstat(rows: object, series_key: str) -> pd.Series:
    """Return one Webstat series from its export's JSON answer: each day dated by itself, in percent.

    The answer is a list of rows, each with ``series_key``, ``time_period``
    (an ISO day) and ``obs_value``. Every row must be of that series and
    dated by a day (a daily series); a day without a value (``obs_value``
    null: each Saturday, Sunday and holiday, status M) is left out. No row at
    all (asked from a day after its last) is an empty series.
    """
    if not isinstance(rows, list):
        raise ValueError(f"expected Webstat's export of {series_key} as a list of rows, found {type(rows).__name__}")
    others = {str(row.get("series_key")) for row in rows} - {series_key}
    if others:
        raise ValueError(f"expected Webstat series {series_key} alone, found {sorted(others)[:3]}")
    days = pd.to_datetime([row["time_period"] for row in rows], format="%Y-%m-%d")
    values = pd.to_numeric(pd.Series([row.get("obs_value") for row in rows], dtype=object), errors="coerce")
    return pd.Series(values.to_numpy(dtype=float), index=pd.DatetimeIndex(days, name=DATE_COLUMN)).dropna().sort_index()


def webstat_download(series_key: str, start: pd.Timestamp | None = None) -> pd.Series:
    """Ask Webstat for one series, from ``start`` (a day, ``time_period_start``) or whole (``parse_webstat``)."""
    where = f'series_key="{series_key}"'
    if start is not None:
        where += f" and time_period_start>=date'{start:%Y-%m-%d}'"
    params = {"select": "series_key,time_period,obs_value", "where": where, "order_by": "time_period_start"}
    return parse_webstat(webstat_get(WEBSTAT_EXPORT_URL, params).json(), series_key)


def webstat_series(series_key: str) -> pd.Series:
    """Return one Webstat series: its baked history (``ratesplot/data/webstat/``), then its last two months asked for.

    As ``bpstat_series``: market yields, not revised; with Webstat failing, or
    no key (``http.webstat_key``), the bake alone, with a warning.
    """
    return with_recent_part(
        WEBSTAT_BAKED_SOURCE,
        series_key,
        f"Banque de France {series_key}",
        lambda start: webstat_download(series_key, start),
        RECENT_PART_UNREVISED,
    )


# The Banco de España's months, as its tables write them in Spanish ("30 NOV 2026").
_BDE_MONTHS = {name: number for number, name in enumerate(
    ("ENE", "FEB", "MAR", "ABR", "MAY", "JUN", "JUL", "AGO", "SEP", "OCT", "NOV", "DIC"), start=1)}
# The rows of a Banco de España table before its days, by the first cell's words, and the words its series must have.
_BDE_CODE_ROW = "CÓDIGO DE LA SERIE"
_BDE_UNITS_ROW = "DESCRIPCIÓN DE LAS UNIDADES"
_BDE_FREQUENCY_ROW = "FRECUENCIA"
_BDE_PERCENT = "Porcentaje"
_BDE_DAILY = "DIARIA"
# A day without a figure.
_BDE_NO_VALUE = "_"


def parse_bde(text: str, codes: tuple[str, ...]) -> pd.DataFrame:
    """Return series ``codes`` of a Banco de España table from its CSV: a column each, every day dated by itself, in percent.

    The table's first row names its series (``CÓDIGO DE LA SERIE``); rows
    describing them follow, each named in its first cell, then a row a day
    ("30 NOV 2026", every calendar day), then the rows of its sources and
    notes, which name no day. Each of ``codes`` must be among the series, in
    percent ("Porcentaje") and daily ("DIARIA"). A day without a figure
    ("_") is NaN; a day none of ``codes`` has a figure for is left out.
    """
    rows = list(csv.reader(io.StringIO(text)))
    if not rows or rows[0][0].strip() != _BDE_CODE_ROW:
        raise ValueError(f"expected a Banco de España table, its first row {_BDE_CODE_ROW!r}")
    named = [cell.strip() for cell in rows[0]]
    missing = [code for code in codes if code not in named]
    if missing:
        raise ValueError(f"Banco de España series not in the table: {', '.join(missing)}")
    places = [named.index(code) for code in codes]
    described = {row[0].strip(): row for row in rows[1:] if row and row[0].strip() in (_BDE_UNITS_ROW, _BDE_FREQUENCY_ROW)}
    for row_name, wanted in ((_BDE_UNITS_ROW, _BDE_PERCENT), (_BDE_FREQUENCY_ROW, _BDE_DAILY)):
        found = [described.get(row_name, [])[place].strip() if place < len(described.get(row_name, [])) else None
                 for place in places]
        if any(value != wanted for value in found):
            raise ValueError(f"expected Banco de España series {', '.join(codes)} {wanted}, found {found}")
    days, values = [], []
    for row in rows[1:]:
        parts = row[0].split() if row else []
        if len(parts) != 3 or parts[1] not in _BDE_MONTHS or not parts[0].isdigit() or not parts[2].isdigit():
            continue
        days.append(pd.Timestamp(int(parts[2]), _BDE_MONTHS[parts[1]], int(parts[0])))
        values.append([None if place >= len(row) or row[place].strip() in ("", _BDE_NO_VALUE) else row[place].strip()
                       for place in places])
    frame = pd.DataFrame(values, index=pd.DatetimeIndex(days, name=DATE_COLUMN), columns=list(codes), dtype=object)
    frame = frame.apply(pd.to_numeric, errors="raise").astype(float)
    return frame.dropna(how="all").sort_index()


def bde_download(codes: tuple[str, ...], start: pd.Timestamp | None = None) -> pd.DataFrame:
    """Ask the Banco de España for table ``BDE_YIELD_TABLE``, always whole, and return series ``codes`` of it (``parse_bde``), from ``start`` if given."""
    response = bde_get(BDE_TABLE_URL.format(table=BDE_YIELD_TABLE))
    # ISO 8859-15, as the Bank writes its tables (its €STR is byte A4); the series codes and figures are ASCII.
    frame = parse_bde(response.content.decode("iso-8859-15"), codes)
    return frame if start is None else frame.loc[frame.index >= start]


def bde_frame(codes: tuple[str, ...]) -> pd.DataFrame:
    """Return series ``codes`` of the Banco de España's table: their baked history (``ratesplot/data/bde/``), then their last two months, from one request.

    As every live source (``baked.frame_with_recent_part``: one request gives
    the table's series together): market yields, not revised, so the recent
    part is the last two months; with the Bank failing, the bake alone, with
    a warning; a series not baked has the table asked for whole.
    """
    return frame_with_recent_part(
        BDE_BAKED_SOURCE,
        codes,
        f"Banco de España table {BDE_YIELD_TABLE}",
        lambda start: bde_download(codes, start),
        RECENT_PART_UNREVISED,
    )


def bde_series(code: str) -> pd.Series:
    """Return one series of the Banco de España's table (``bde_frame``), a day without a figure left out."""
    return bde_frame((code,))[code].dropna()


# Each service of daily yields (``EuroNation.daily_source``): one of its series, by its code.
_DAILY_SERIES = {BPSTAT_BAKED_SOURCE: bpstat_series, WEBSTAT_BAKED_SOURCE: webstat_series, BDE_BAKED_SOURCE: bde_series,
                 RIKSBANK_BAKED_SOURCE: riksbank_series, AKK_BAKED_SOURCE: akk_series, BNR_BAKED_SOURCE: bnr_yield_series}


def daily_series(nation: EuroNation, column: str) -> pd.Series:
    """One of the nation's daily yields (``daily_yields``) from its service, as drawn: its bake and recent part."""
    return _DAILY_SERIES[nation.daily_source](nation.daily_yields[column])


def daily_source_name(nation: EuroNation) -> str:
    """The name of the service of the nation's daily yields in messages: "Banco de Portugal", "Banque de France", "Banco de España", "Riksbank", "National Bank of Romania and LSEG"."""
    return _DAILY_SOURCE_NAMES[nation.daily_source]


def _daily_reader(nation: EuroNation, columns: list[str]) -> Callable[[str], pd.Series]:
    """Return the reader of the nation's daily yields among ``columns``, a term at a time (``daily_series``).

    The Banco de España's table gives every term in one answer: it is asked
    once, at the first term read, for all the daily terms of ``columns``
    (``bde_frame``), and its failure is raised again for each, so a drawing
    with the download cache off (a command line with -s) downloads it once,
    not once a term. Every other service is asked a term at a time.
    """
    if nation.daily_source != BDE_BAKED_SOURCE:
        return lambda column: daily_series(nation, column)
    codes = tuple(nation.daily_yields[column] for column in columns if column in nation.daily_yields)
    answer: list[pd.DataFrame | Exception] = []

    def read(column: str) -> pd.Series:
        if not answer:
            try:
                answer.append(bde_frame(codes))
            except Exception as exc:
                answer.append(exc)
        if isinstance(answer[0], Exception):
            raise answer[0]
        return answer[0][nation.daily_yields[column]].dropna()

    return read


def fetch_yields(nation: EuroNation, config: PlotConfig) -> pd.DataFrame:
    """Return the nation's yields, date-indexed: each term's monthly averages (FRED; Finland's, Eurostat), drawn as steps, its daily yields (Portugal's, BPstat; France's, Webstat; Spain's, the Banco de España), or both.

    The columns are the chosen ones it has (``config.fetched_yield_columns``),
    trimmed to the window; ``attrs[YIELD_HISTORY_ATTR]`` gives each column's
    last monthly date (its values to there drawn as steps); a daily column has
    none, so it is drawn as a line (``plotting.add_stepped_yield_lines``). A
    term with both (France's 10-year, 9.14; Spain's, 9.25) is its monthly
    averages until the daily series begins, as Germany's terms are
    (``de_data.fetch_de_yields``), the daily series from its day in
    ``EuroNation.daily_from`` where it has one.
    A daily term is carried over a missing day for three rows at most, as
    Germany's daily yields are, so a longer gap is a break. A term whose
    series fails is drawn from the other, or left out, with a warning.
    """
    chosen = [column for column in config.fetched_yield_columns
              if column in nation.monthly_yields or column in nation.daily_yields]
    absent = [column for column in config.yield_columns
              if column not in nation.monthly_yields and column not in nation.daily_yields]
    if absent and len(absent) < len(config.yield_columns):  # none left: plotting._warn_no_yields
        print(f"  Note: no {nation.adjective} {', '.join(absent)} yield; the {nation.adjective} chart is drawn without it.")
    columns: dict[str, pd.Series] = {}
    history_through: dict[str, pd.Timestamp] = {}
    daily_columns: list[str] = []
    read_daily = _daily_reader(nation, chosen)
    for column in chosen:
        daily = monthly = None
        both = column in nation.daily_yields and column in nation.monthly_yields
        then = "drawn without it" if both else "not drawn"
        if column in nation.daily_yields:
            series_id = nation.daily_yields[column]
            try:
                daily = read_daily(column)
            except Exception as exc:
                print(f"  Warning: {daily_source_name(nation)} {series_id} ({nation.adjective} {column} "
                      f"yield) unavailable ({exc}); {then}.")
            if daily is not None and column in nation.daily_from:
                daily = daily.loc[daily.index >= nation.daily_from[column]]
            if daily is not None and daily.empty:
                daily = None
        if column in nation.monthly_yields:
            name = (f"Eurostat {CONVERGENCE_YIELD_DATASET}" if nation.convergence_yield
                    else f"the month ends' {nation.month_end_yields[column]}" if column in nation.month_end_yields else f"FRED {nation.yield_series[column]}")
            try:
                values = _monthly_yield(nation, column)
            except Exception as exc:
                print(f"  Warning: {name} ({nation.adjective} {column} yield) unavailable ({exc}); {then}.")
            else:
                if column == "10-Year" and nation.yield_history_from is not None:
                    values = before(_yield_history(nation), values)
                if daily is not None:  # the monthly averages until the daily series begins
                    values = values.loc[values.index < daily.index[0]]
                monthly = values if not values.empty else None
        if monthly is None and daily is None:
            continue
        columns[column] = pd.concat([part for part in (monthly, daily) if part is not None])
        if monthly is not None:
            history_through[column] = monthly.index[-1]
        if daily is not None:
            daily_columns.append(column)
    if not columns:
        return pd.DataFrame()
    frame = pd.concat(columns, axis=1).sort_index()
    # A daily term is carried over the rows of the other daily terms alone, never into a row that is only another
    # term's monthly figure (Spain's 10-year before 1991-11, its first of each month): carried there, a 3-year quoted
    # three weeks before would be read as that day's (9.25). Portugal and France have no such row.
    daily_rows = frame.index.isin(pd.DatetimeIndex(sorted(set().union(*(
        columns[column].index[columns[column].index > history_through.get(column, pd.Timestamp.min)]
        for column in daily_columns)))))
    # Nor is a term carried more than a week of days past its last figure, however few rows lie between: Spain's terms
    # before 1996 are each quoted on days the others are not, so three rows could be weeks (9.25). Portugal's and
    # France's carries are 6 days at most (measured 2026-12-02), so theirs are unchanged.
    for column in daily_columns:
        daily_part = daily_rows & (frame.index > history_through.get(column, pd.Timestamp.min))
        values = frame.loc[daily_part, column]
        last_figure = pd.Series(values.index.where(values.notna()), index=values.index).ffill()
        stale = values.isna() & ((values.index - last_figure) > _DAILY_CARRY_LIMIT)
        frame.loc[daily_part, column] = values.ffill(limit=_DAILY_FILL_LIMIT).mask(stale)
    frame = frame.rename_axis(DATE_COLUMN).loc[config.start : config.end]
    frame.attrs[YIELD_HISTORY_ATTR] = history_through
    return frame


def _monthly_yield(nation: EuroNation, column: str) -> pd.Series:
    """Return one of the nation's monthly yields, each month dated by its first day: the OECD's on FRED, or the 10-year from Eurostat (``EuroNation.convergence_yield``), from its bake alone where its days follow it; or its month ends, each at its month's last day (``month_end_yields``); raises if its source has nothing."""
    if column in nation.month_end_yields:
        return month_end_series(nation.month_end_yields[column])
    if nation.convergence_yield:
        held = read_series(EUROSTAT_BAKED_SOURCE, eurostat_code(CONVERGENCE_YIELD_DATASET, **eurostat_names(nation.geo))) if column in nation.daily_yields else None
        return _by_first_day(eurostat_series(CONVERGENCE_YIELD_DATASET, geo=nation.geo) if held is None or held.empty else held)
    series_id = nation.yield_series[column]
    frame = fred_series(series_id, revised=False)
    values = pd.to_numeric(frame.set_index(DATE_COLUMN)[series_id], errors="coerce").dropna()
    return values.set_axis(pd.DatetimeIndex(values.index, name=DATE_COLUMN))


def _by_first_day(months: pd.Series) -> pd.Series:
    """Return Eurostat's months, dated by their last days, dated by their first, as FRED dates the OECD's; a month without a value left out."""
    months = months.dropna()
    return months.set_axis(pd.DatetimeIndex(months.index).to_period("M").to_timestamp().rename(DATE_COLUMN))


def _yield_history(nation: EuroNation) -> pd.Series | None:
    """Return Eurostat's convergence-criterion yield for the nation from ``yield_history_from``, each month dated by its first day, as FRED dates the OECD's: the 10-year before the OECD's begins (decision 178).

    Read from its bake alone, with no request: only its months before the
    OECD's first are drawn (``de_data._before``), and those (1980 to 1991)
    are long past revision, so a drawing asking Eurostat for its newest
    months would bring nothing it draws. The daily job keeps the bake, as it
    keeps every Eurostat series read (``de_data.EURO_CONVERGENCE_YIELD_READ``).
    With no bake, the dataset is asked for whole (``eurostat_series``); if
    that fails, a warning, and the OECD's alone.
    """
    dataset = CONVERGENCE_YIELD_DATASET
    values = read_series(EUROSTAT_BAKED_SOURCE, eurostat_code(dataset, **eurostat_names(nation.geo)))
    if values is None or values.empty:
        try:
            values = eurostat_series(dataset, geo=nation.geo)
        except Exception as exc:
            print(f"  Warning: Eurostat {dataset} ({nation.adjective} 10-year before the OECD's) unavailable ({exc}); "
                  "the OECD's alone.")
            return None
    return _by_first_day(values).loc[nation.yield_history_from:]


def _quarterly_debt(nation: EuroNation, sectors: tuple[str, ...]) -> pd.Series:
    """Return the gross debt of these Eurostat subsectors together, at each quarter's end, in euros."""
    parts = [eurostat_series("gov_10q_ggdebt", geo=nation.geo, sector=sector) for sector in sectors]
    return pd.concat(parts, axis=1).sum(axis=1, min_count=len(parts)).dropna()


def _ttm_interest(nation: EuroNation, sectors: tuple[str, ...]) -> pd.Series:
    """Return the interest payable (D.41) by these Eurostat subsectors together, summed over four quarters, in euros."""
    parts = [eurostat_series("gov_10q_ggnfa", geo=nation.geo, sector=sector) for sector in sectors]
    return ttm_sum(pd.concat(parts, axis=1).sum(axis=1, min_count=len(parts)).dropna())


def _yearly_interest(nation: EuroNation, sectors: tuple[str, ...]) -> pd.Series:
    """Return the interest payable (D.41) by these subsectors together in each calendar year, dated by its last day, in euros (Eurostat's yearly accounts).

    A level's: Eurostat's quarters hold the interest of S13 alone for France.
    A year's sum is the trailing twelve months at its end, as a quarter's TTM is.
    """
    parts = [eurostat_series("gov_10a_main", geo=nation.geo, sector=sector) for sector in sectors]
    return pd.concat(parts, axis=1).sum(axis=1, min_count=len(parts)).dropna()


@downloads_of("ECB and Eurostat government debt")
def fetch_debt(nation: EuroNation, config: PlotConfig) -> pd.DataFrame | None:
    """Return general government's debts chosen (``--aggregate:LIST``): gross debt (``_gross_debt``), and at market value, but for the European Union and Romania, which have none, the BIS's (``market_value``, batch 54.55)."""
    return with_market_value(nation.key, nation.market_debt_column, config, partial(_gross_debt, nation)) if config.include_debt else None


def _gross_debt(nation: EuroNation) -> pd.DataFrame | None:
    """General government gross debt: the ECB's year ends (1995-1999), then Eurostat's quarters (2000-).

    Either alone, with a warning, if the other fails; None if both do. A
    nation the ECB has no year ends of (Norway's): Eurostat's quarters alone.
    Before them the BIS's quarters where the nation has them (``_older_debt``: Hungary's).
    """
    try:
        annual = None if nation.ecb_annual_debt is None else ecb_history(*nation.ecb_annual_debt)
    except Exception as exc:
        print(f"  Warning: ECB annual {nation.adjective} debt unavailable ({exc}); drawn from 2000.")
        annual = None
    try:
        quarterly = _quarterly_debt(nation, (GENERAL_GOVERNMENT,))
    except Exception as exc:
        print(f"  Warning: Eurostat quarterly {nation.adjective} debt unavailable ({exc}); the year-end figures alone.")
        quarterly = None
    joined = before(annual, quarterly)
    if nation.older_debt is not None:
        try:
            joined = before(_older_debt(nation), joined)
        except Exception as exc:
            print(f"  Warning: the BIS's {nation.adjective} debt to {nation.older_debt[1]:%Y} (FRED {nation.older_debt[0]}) unavailable ({exc}); drawn without it.")
    return joined.rename(nation.debt_column).to_frame() if joined is not None else None


def _older_debt(nation: EuroNation) -> pd.Series:
    """The nation's debt before Eurostat's quarters, each at its quarter's last day (``EuroNation.older_debt``), from its bake alone; raises if it is not baked."""
    code, last = nation.older_debt
    held = read_series(FRED_BAKED_SOURCE, code)
    if held is None or held.dropna().empty:
        raise ValueError("not in the program's history")
    held = held.dropna() * BILLION
    return held.set_axis(at_quarter_end(held.index).rename(DATE_COLUMN)).loc[:last]


@downloads_of("Eurostat GDP")
def fetch_gdp(nation: EuroNation, config: PlotConfig) -> pd.DataFrame | None:
    """Return trailing-twelve-month nominal GDP: four-quarter sums of Eurostat's quarters, and before them the nation's years where it has them (``_older_gdp``: Sweden's, Poland's, Hungary's and Romania's); None, with a warning, if Eurostat fails."""
    if not config.needs_gdp:
        return None
    try:
        quarters = eurostat_series("namq_10_gdp", geo=nation.geo)
    except Exception as exc:
        print(f"  Warning: Eurostat {nation.adjective} GDP unavailable ({exc}); not drawn.")
        return None
    sums = ttm_sum(quarters)
    if nation.older_gdp is not None:
        try:
            sums = pd.concat([_older_gdp(nation), sums])
        except Exception as exc:
            print(f"  Warning: the IMF's {nation.adjective} GDP before {quarters.index[0]:%Y} unavailable ({exc}); drawn without it.")
    return sums.rename(GDP_COLUMN).rename_axis(DATE_COLUMN).to_frame()


def _older_gdp(nation: EuroNation) -> pd.Series:
    """The nation's GDP by the year before Eurostat's quarters, each at its last day (``EuroNation.older_gdp``), from its bake alone; raises if it is not baked."""
    key, last = nation.older_gdp
    held = read_series(IMF_BAKED_SOURCE, key)
    if held is None or held.dropna().empty:
        raise ValueError("not in the program's history")
    return held.dropna().loc[:last]


@downloads_of("Eurostat interest outlays")
def fetch_interest(nation: EuroNation, config: PlotConfig) -> pd.DataFrame | None:
    """Return trailing-twelve-month general government interest payable: four-quarter sums of Eurostat's quarters, and before them the yearly accounts where the nation has them read (``years_before_quarters``: the European Union's, Poland's, Czechia's and Hungary's); None, with a warning, if Eurostat's quarters fail."""
    if not config.include_interest:
        return None
    try:
        values = _ttm_interest(nation, (GENERAL_GOVERNMENT,))
    except Exception as exc:
        print(f"  Warning: Eurostat quarterly {nation.adjective} interest unavailable ({exc}); not drawn.")
        return None
    if nation.years_before_quarters:
        try:
            values = before(_yearly_interest(nation, (GENERAL_GOVERNMENT,)), values)
        except Exception as exc:
            print(f"  Warning: Eurostat's yearly {nation.adjective} interest before {values.index[0]:%Y} unavailable ({exc}); drawn without it.")
    return values.rename(nation.interest_column).to_frame()


@downloads_of("Eurostat debt and interest by level of government")
def fetch_components(nation: EuroNation, config: PlotConfig) -> pd.DataFrame | None:
    """Return debt and TTM interest by level of government (--debt:LETTERS): debt from Eurostat's quarters (from 2000; Spain's and Hungary's from 1995, Sweden's 1996), interest from its years (from 1995; Finland's from 1975), Sweden's and Romania's from its quarters.

    A level whose series fails is left out, with a warning. A sum of nothing
    (Romania's local interest, in four of its quarters to 1999 or another) is
    left out too: the axis is in logarithms.
    """
    columns: list[pd.Series] = []
    for letter in COMPONENT_LETTERS:
        if letter not in config.components or letter not in nation.level_sectors:
            continue
        sectors = nation.level_sectors[letter]
        for kind, include, fetch in (("debt", config.include_debt, _quarterly_debt), ("interest", config.include_interest, _ttm_interest if nation.levels_by_quarter else _yearly_interest)):
            if not include:
                continue
            try:
                values = fetch(nation, sectors)
            except Exception as exc:
                print(f"  Warning: Eurostat {nation.adjective} {kind}, level {letter} ({'+'.join(sectors)}) unavailable ({exc}); not drawn.")
                continue
            columns.append(values.loc[values >= 1].rename(component_column(kind, letter)))  # under one unit of money: zeros added up
    return pd.concat(columns, axis=1).sort_index() if columns else None


def with_older_index(nation: EuroNation, harmonised: pd.Series) -> pd.Series:
    """Return the nation's consumer price index carried back to 1955-01 by its national index, on the harmonised index's base; from its own first month, unchanged.

    The national index (``EuroNation.cpi_history_series``, or the BIS's,
    ``bis_cpi_history``) is scaled to the
    harmonised one at the month where the harmonised one begins, so each keeps
    its own rises and no level is lost, as Germany's older indexes are joined
    (``de_data.with_west_germany``). A quarterly index
    (``cpi_history_quarterly``) is held for each quarter's three months and
    scaled at the first month both measured, a quarter's middle one: at the
    harmonised index's first month it has that quarter's figure, of a month
    later. The rises of the first 12 months after
    the join are the harmonised index over the scaled national one a year
    before. If the national index cannot be read, or does not hold the
    harmonised index's first month, ``harmonised`` is returned alone, with a
    warning.
    """
    code, source = (nation.cpi_history_series, "FRED") if nation.bis_cpi_history is None else (nation.bis_cpi_history, "BIS")
    if code is None:  # no index before the harmonised one (the European Union)
        return harmonised
    try:
        if source == "BIS":
            national = bis_prices_baked(code)
        else:
            frame = fred_series(code, revised=False, stopped=nation.cpi_history_stopped)
            national = pd.to_numeric(frame.set_index(DATE_COLUMN)[code], errors="coerce").dropna()
    except Exception as exc:
        print(f"  Warning: {source} {code} ({nation.name}'s consumer prices before {harmonised.index[0]:%Y-%m}) unavailable ({exc}); drawn without them.")
        return harmonised
    national = national.set_axis(pd.DatetimeIndex(national.index, name=DATE_COLUMN).to_period("M").start_time)
    first = join = harmonised.index[0]
    if nation.cpi_history_quarterly:
        national = _held_by_quarter(national)
        join = harmonised.index[harmonised.index.month.isin(_QUARTER_MIDDLE_MONTHS)][0]
    if join not in national.index:
        print(f"  Warning: {nation.name}'s harmonised consumer prices begin {first:%Y-%m-%d}, where {source} {code} has no value; drawn without it.")
        return harmonised
    older = national * (harmonised.loc[join] / national.loc[join])
    return pd.concat([older.loc[older.index < first], harmonised]).rename(harmonised.name)


def _held_by_quarter(index: pd.Series) -> pd.Series:
    """Return a quarterly price index (month starts) by month: each quarter's figure, its middle month's, held for its three months, as Australia's is (``au_data.with_quarterly_index``).

    FRED's copy may hold the middle months alone, or repeat each for its
    quarter's others: only the middle months are read.
    """
    middles = index.loc[index.index.month.isin(_QUARTER_MIDDLE_MONTHS)]
    held = {day + pd.DateOffset(months=offset): value for day, value in middles.items() for offset in (-1, 0, 1)}
    return pd.Series(held, dtype=float).rename_axis(index.index.name).rename(index.name)


@downloads_of("Eurostat consumer prices")
def fetch_consumer_prices(nation: EuroNation) -> pd.Series:
    """Return the nation's consumer price index (2025 = 100), each month dated by its first day: Eurostat's harmonised index, all items, from 1996-01, carried back to 1955-01 by the national index (``with_older_index``); raises if Eurostat has none.

    Unadjusted: no seasonally adjusted index is published with it (--cpi:sa
    is not offered, as for the UK).
    """
    index = eurostat_series("prc_hicp_minr", geo=nation.geo)
    harmonised = index.set_axis(pd.DatetimeIndex(index.index.to_period("M").start_time, name=DATE_COLUMN)).rename("prc_hicp_minr")
    return with_older_index(nation, harmonised)


@downloads_of("Eurostat population")
def fetch_population(nation: EuroNation) -> pd.Series | None:
    """Return the nation's population for -p: Eurostat's quarters (thousands), each dated by the quarter's middle; None, with a warning, if Eurostat fails."""
    try:
        quarterly = eurostat_series("namq_10_pe", geo=nation.geo)
    except Exception as exc:
        print(f"  Warning: Eurostat {nation.adjective} population unavailable ({exc}); not drawn.")
        return None
    middles = quarterly.index.to_period("Q").start_time + pd.Timedelta(days=_QUARTER_MIDDLE_DAYS)
    return quarterly.set_axis(pd.DatetimeIndex(middles, name=DATE_COLUMN)).rename(POPULATION_COLUMN)
