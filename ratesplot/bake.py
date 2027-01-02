"""The bake: download terminated StatCan tables and embed the rows.

Run by ``tools/bake_archives.py``, a maintenance step rather than an option of
the program (it was ``--bake-archives`` until 2026-09-27). The archived tables
never change, so their relevant rows are written once into
``ratesplot/cdn_archive_data.py`` as Python literals. Normal runs then read
that module instead of downloading a dozen multi-megabyte files. Bake again
only when an extraction changes or a source is added.

Two layers of history are baked, each joined to the next at run time (see
``cdn_data``), never here, so the module holds the sources' own values:

* 1961-1994: the national balance sheets (debt) and government sector
  accounts (interest), which the live tables take over from 1990.
* Before 1961: the 1968-SNA national accounts (GDP and interest, annual from
  1926, quarterly from 1947 or 1950), *Historical Statistics of Canada* (debt: federal
  from 1867, all governments from 1933), the Bank of Canada's term-band yields
  (stand-ins for the 2- and 5-year benchmarks before they begin) and the
  annual population estimates from 1867.

The UK's, the U.S.' and Germany's archives are baked the same way, each into
its own data module. The live sources' history (batch 19.2) is baked
differently: every value of each series, one data file per series under
``ratesplot/data/`` (``ratesplot.baked``), re-baked daily, so that a drawing
asks only for the recent part. Begun with the Bank of England's database
(``bake_boe_history``), then the Bank of Canada's Valet (``bake_boc_history``),
FRED (``bake_fred_history``), the ECB's Data Portal (``bake_ecb_history``),
Eurostat (``bake_eurostat_history``), the ONS (``bake_ons_history``), which
cannot be asked for a recent part: a drawing asks it for the whole series, as
before, and takes only the recent part of the answer; the Bundesbank's
time-series database (``bake_bbk_history``); and Statistics Canada's live
tables (``bake_statcan_history``), a file per vector read.
"""

from __future__ import annotations

import calendar
import csv
import datetime as dt
import hashlib
import io
import os
import py_compile
import re
import runpy
import shutil
import subprocess
import tempfile
import textwrap
import time
import zipfile
from dataclasses import dataclass, field
from functools import partial
from pathlib import Path
from typing import Callable, Collection

import numpy as np
import pandas as pd
import requests

from . import alberta_data, bake_asker, baked, http
from .cdn_data import (
    ARCHIVED_PAYMENTS_READ,
    BOC_3M_AUCTION_SERIES,
    BOC_3M_TBILL_SERIES,
    BOC_BAKED_SOURCE,
    BOC_BENCHMARK_COLUMNS,
    BOC_BENCHMARK_GROUP,
    BOC_BILL_SERIES,
    BOC_VALET_FROM,
    CDN_REAL_RETURN_VECTOR,
    FRED_CDN_GDP_SERIES,
    CDN_SECURITIES_ESTIMATE,
    CDN_SECURITIES_MARKET_ESTIMATE,
    GFS_VECTORS,
    STATCAN_BAKED_SOURCE,
    STATCAN_PAYMENTS_ACCOUNTS,
    STATCAN_PAYMENTS_SIDES,
    STATCAN_SERIES_READ,
    _statcan_vectors,
    statcan_whole,
    statcan_zip_table,
    statcan_zip_table_with_metadata,
    valet_download,
    valet_group_download,
)
from .config import (
    COMPANY_NAMES,
    GENERAL_LEVEL,
    nation_by_key,
    RIKSBANK_NAMED,
    AKK_NAMED,
    BNR_NAMED,
    BNR_YIELDS_NAMED,
    CNB_NAMED,
    MNB_NAMED,
    NBP_NAMED,
    STATICE_NAMED,
    ECB_BAKE_PASS_SECONDS,
    ECB_BAKE_PAUSE_SECONDS,
    ECB_BAKE_SECOND_PASS_SECONDS,
    ECB_BAKE_TIMEOUT_SECONDS,
    ECB_HOST,
    BANXICO_NAMED,
    MOFCN_BUDGET_URL,
    MOFCN_RELEASES_URL,
    ARCHIVE_BEGIN_MARKER,
    RBA_HISTORY_URLS,
    ARCHIVE_CALIBRATION_END_YEAR,
    ARCHIVE_END_MARKER,
    ARCHIVED_CDN_FEDERAL_DEBT_TABLE,
    ARCHIVED_CDN_FEDERAL_DEBT_URL,
    ARCHIVED_CDN_INTEREST_TABLE,
    ARCHIVED_CDN_INTEREST_URL,
    ARCHIVED_CDN_LOCAL_DEBT_TABLE,
    ARCHIVED_CDN_PAYMENTS_TABLE,
    ARCHIVED_CDN_PAYMENTS_URL,
    ARCHIVED_CDN_PROV_LOCAL_DEBT_TABLE,
    ARCHIVED_CDN_PROV_LOCAL_DEBT_URL,
    ARCHIVED_CDN_PROVINCIAL_DEBT_TABLE,
    BOC_FINANCIAL_MARKET_TABLE,
    BOE_IADB_FROM,
    CDN_DEBT_COLUMN,
    CDN_FEDERAL_DEBT_COLUMN,
    CDN_INTEREST_COLUMN,
    CDN_MORTGAGE_HISTORY_TABLE,
    CDN_MORTGAGE_HISTORY_VECTOR,
    CENSUS_HIST_FIN_URL,
    CENSUS_OLD_ESTIMATES_URL,
    CENSUS_TABLES_URL,
    BUNDESBANK_LONG_SERIES_PDF_URL,
    BUNDESBANK_OLD_SERIES_URL,
    BUNDESBANK_SERIES_URL,
    DE_ARCHIVE_BEGIN_MARKER,
    DE_ARCHIVE_END_MARKER,
    DEM_PER_EUR,
    DESTATIS_CPI_LONG_SERIES_URL,
    DESTATIS_DETAILED_YEARS_URL,
    DESTATIS_NATIONAL_ACCOUNTS_URL,
    DESTATIS_PUBLIC_DEBT_URL,
    DESTATIS_REVISED_QUARTERS_URL,
    DESTATIS_REVISED_YEARS_URL,
    DATE_COLUMN,
    GDP_COLUMN,
    HISTORICAL_CDN_GDP_ANNUAL_TABLE,
    HISTORICAL_CDN_GDP_QUARTERLY_TABLE,
    HISTORICAL_CDN_INTEREST_ANNUAL_TABLE,
    HISTORICAL_CDN_INTEREST_QUARTERLY_TABLE,
    HISTORICAL_CDN_POPULATION_TABLE,
    HSC_CAD_PER_USD,
    HSC_EXCHANGE_RATE_SERIES,
    HSC_FEDERAL_DEBT_SERIES,
    HSC_LOCAL_DEBT_SERIES,
    HSC_PROVINCIAL_DEBT_SERIES,
    HSC_URL,
    MILLION,
    ONS_TIMESERIES_URL,
    POPULATION_COLUMN,
    STATCAN_CDN_CPI_SA_TABLE,
    STATCAN_CDN_CPI_SA_VECTOR,
    STATCAN_CDN_CPI_TABLE,
    STATCAN_CDN_CPI_VECTOR,
    STATCAN_CDN_DEBT_TABLE,
    STATCAN_CDN_DEBT_VECTOR,
    STATCAN_CDN_SECURITIES_MARKET_VECTOR,
    STATCAN_CDN_SECURITIES_VECTOR,
    STATCAN_CDN_GDP_TABLE,
    STATCAN_CDN_GDP_VECTOR,
    STATCAN_CDN_INTEREST_TABLE,
    STATCAN_CDN_PAYMENTS_TABLE,
    STATCAN_CDN_PAYMENTS_VECTORS,
    STATCAN_CDN_POPULATION_TABLE,
    STATCAN_CDN_POPULATION_VECTOR,
    STATCAN_TABLE_URL,
    THOUSAND,
    UK_ARCHIVE_BEGIN_MARKER,
    UK_ARCHIVE_END_MARKER,
    UK_MILLENNIUM_URL,
    US_ARCHIVE_BEGIN_MARKER,
    US_ARCHIVE_END_MARKER,
    METAL_CODES,
    METAL_NAMES,
    RECENT_PART_REVISED,
    USGS_SILVER_URL,
)
from .de_data import (
    BUNDESBANK_BAKED_SOURCE,
    BUNDESBANK_TERM_STRUCTURE_FLOW,
    DE_CPI_SA_SERIES,
    DE_CPI_SERIES,
    DE_YIELD_SERIES,
    ECB_ANNUAL_DEBT,
    ECB_BAKED_SOURCE,
    EURO_CONVERGENCE_YIELD_GEOS,
    EURO_OVERNIGHT_GEOS,
    EURO_AREA_GEO,
    EUROSTAT_BAKED_SOURCE,
    EUROSTAT_DATASET_URL,
    EUROPEAN_UNION_GEO,
    EUROSTAT_SERIES_READ_BY_GEO,
    ICELAND_GEO,
    SWISS_GEO,
    EUROSTAT_UNIT_DIMENSIONS,
    TERM_STRUCTURE_FREQUENCIES,
    DE_LINKED_BOND_FLOW,
    DE_LINKED_BONDS,
    DE_PAYMENTS_SERIES,
    bundesbank_download,
    linked_bond_key,
    ECB_EXCHANGE_RATES_FLOW,
    ecb_download_together,
    eurostat_code,
    eurostat_download,
    eurostat_names,
    eurostat_query,
    parse_bundesbank_csv,
    parse_jsonstat,
    term_structure_key,
)
from . import companies_abroad, companies_sources
from .companies import COMPANIES_BAKED_SOURCE, EARNINGS, OLDER_EARNINGS, PRICE, REPORTED_IN, REVENUE, listed_on, share_code
from .equities import AREAS, OECD_BAKED_SOURCE, SHARES_BASE_YEAR, shares_download
from .euro_data import (
    BDE_BAKED_SOURCE,
    BDE_YIELD_TABLE,
    BPSTAT_BAKED_SOURCE,
    BPSTAT_YIELD_DATASET,
    EUROSTAT_NATIONS,
    WEBSTAT_BAKED_SOURCE,
    bde_download,
    bpstat_download,
    webstat_download,
)
from .ecb_stand_ins import stand_ins
from .commodities import AECO_FROM, AECO_SERIES, ALBERTA_AVERAGE_SERIES, ALBERTA_BAKED_SOURCE, ALBERTA_MARKET_SERIES, ALBERTA_SERIES_READ, ALBERTA_WORKED_OUT_SERIES, WORKED_OUT_WITHIN, DAILY_FROM, OIL_BAKED_SOURCE, OLD_GAS_SERIES, OLD_WTI_SERIES, SPOT_SERIES, WCS_SERIES, WTI_FUTURE_SERIES, WTI_SPOT_FROM, parse_eia_future, parse_wellhead_years
from .fx import ECB_RATES_READ, ECU_SERIES, FX_SERIES, G5_BAKED_SOURCE, IMF_RATES_READ, IMF_RATES_TO, OWN_CURRENCY
from .au_data import (
    ABS_BAKED_SOURCE,
    AU_FACE_VALUE_DEBT_SERIES,
    AU_POPULATION_SERIES,
    ABS_PAYMENT_ITEMS,
    ABS_PAYMENTS_FLOW,
    ABS_SERIES_READ,
    ABS_SHEET_SERIES_READ,
    ABS_SHEETS,
    ABS_SHEETS_SOURCE,
    RBA_BAKED_SOURCE,
    RBA_HISTORY_SOURCE,
    RBA_TABLES,
    abs_code,
    abs_download,
    abs_payments_key,
    rba_download,
    sheets_download,
)
from .dk_data import CERTIFICATES_RATE, DESTR, DISCOUNT_RATE, PRE_DESTR, STATBANK_BAKED_SOURCE, STATBANK_RATES_TABLE, STATBANK_SERIES_READ, statbank_download
from . import revenue_sources
from . import listed_sources
from .listed import LISTED_BAKED_SOURCE
from .revenue import REVENUE_BAKED_SOURCE, revenue_code
from .metals import (
    IMF_MONTHS,
    BOE_GOLD_SERIES,
    FRANKFURTER_BAKED_SOURCE,
    FRANKFURTER_FROM,
    NBER_SILVER_SERIES,
    UNSETTLED_DAYS,
    USGS_BAKED_SOURCE,
    USGS_SILVER_CODE,
    WORLD_BANK_BAKED_SOURCE,
    WORLD_BANK_COLUMNS,
    frankfurter_download,
    parse_usgs,
    world_bank_download,
)
from .bis_data import BIS_BAKED_SOURCE, BIS_POLICY_FLOW, BIS_PRICES_FLOW, bis_bulk_download, bis_code, bis_download
from .no_data import (
    BIS_POLICY_CODE,
    BIS_POLICY_KEY,
    SSB_BAKED_SOURCE,
    SSB_MORTGAGE_BANDS,
    SSB_MORTGAGE_TABLE,
    SSB_SERIES_READ,
    ssb_code,
    ssb_download,
)
from .imf_data import IMF_BAKED_SOURCE, IMF_COMMODITY_FLOW, IMF_CPI_FLOW, IMF_EXCHANGE_RATES_FLOW, IMF_OUTLOOK_FLOW, imf_download, imf_monthly_download
from .jp_data import (
    BOJ_BAKED_SOURCE,
    BOJ_SERIES_READ,
    IMF_CPI_KEY,
    JP_FACE_VALUE_DEBT_SERIES,
    JP_GDP_SERIES,
    JP_POPULATION_SERIES,
    JP_YIELD_COLUMNS,
    MOF_BAKED_SOURCE,
    boj_download,
    mof_download,
)
from . import banxico_data, bcb_data, br_data, ce_data, ch_data, is_data, mofcn_data, mx_data, nz_data, qpsd_data, rbi_data, se_data, snb_data, tesouro_data, za_data
from .cn_data import (
    CENTRAL_DEBT_CODE,
    CN_CPI_KEY,
    CN_FRED_SERIES,
    CN_GDP_KEY,
    CN_IMF_DEBT_SERIES,
    CN_IMF_READ,
    CN_POLICY_KEY,
    CN_POPULATION_SERIES,
    MOFCN_BAKED_SOURCE,
    MOFCN_LOCAL_DEBT,
    MOFCN_SERIES_READ,
    MOFCN_SPECIAL_INTEREST,
    MOFCN_YIELD_SERIES,
    QPSD_BAKED_SOURCE,
)
from .in_data import (
    IN_CPI_KEY,
    IN_DEBT_SERIES,
    IN_FRED_SERIES,
    IN_IMF_READ,
    IN_OLDER_GDP_SERIES,
    IN_POLICY_KEY,
    IN_POPULATION_SERIES,
    RBI_BAKED_SOURCE,
    RBI_CALL_RATE,
    RBI_DEBT_SERIES,
    RBI_HOUSING_LOANS,
    RBI_INTEREST_SERIES,
    RBI_REPO_RATE,
    RBI_SERIES_READ,
    RBI_YIELD_SERIES,
)
from .kr_data import (
    KR_CPI_KEY,
    KR_DEBT_SERIES,
    KR_FRED_SERIES,
    KR_IMF_READ,
    KR_POLICY_KEY,
    KR_POPULATION_SERIES,
)
from .payments import US_MONTHLY_TRADE_SERIES, US_OLD_BALANCE_SERIES, US_OLD_PAYMENTS_SERIES, US_PAYMENTS_SERIES
from .http import SourceRefused, au_get, canadian_get, de_get, fetch_fred_csv, get_if_published, metals_get, uk_get
from .latest import TREASURY_BAKED_SOURCE, TREASURY_DEBT_BAKED_FROM, TREASURY_DEBT_CODE, treasury_debt_download
from .rates import (
    CDN_BANK_RATE_SERIES,
    CDN_CORRA_SERIES,
    CDN_MORTGAGE_SERIES,
    CDN_TARGET_SERIES,
    CDN_WEEKLY_BANK_RATE_SERIES,
    DE_EONIA,
    DE_ESTR,
    DE_MORTGAGE_FLOW,
    DE_MORTGAGE_SERIES,
    DE_MORTGAGE_UNIT,
    DE_POLICY_FIXED,
    DE_POLICY_MINIMUM_BID,
    EURO_MORTGAGE_SERIES,
    UK_MARKET_SERIES,
    UK_MORTGAGE_SERIES,
    UK_POLICY_SERIES,
    US_MARKET_SERIES,
    US_MONTHLY_EFFECTIVE_SERIES,
    US_MORTGAGE_SERIES,
    US_TARGET_RANGE_SERIES,
    US_TARGET_SERIES,
)
from . import uk_curves
from .uk_curves import BOE_BAKED_SOURCE, curve_code
from .uk_data import (
    ONS_BAKED_SOURCE,
    ONS_SERIES,
    ONS_SERIES_READ,
    UK_BILLS_SERIES,
    iadb_download,
    ons_download,
)
from .level_prices import LEVEL_PRICE_CODES, LEVEL_PRICE_SERIES
from .market_value import MARKET_VALUE_FRED_SERIES
from .us_data import (
    FRED_BAKED_SOURCE,
    US_DEBT_SERIES_ID,
    US_FEDERAL_INTEREST_SERIES_ID,
    US_FEDERAL_MARKET_VALUE_SERIES_ID,
    US_GDP_SERIES_ID,
    US_INTEREST_SERIES_ID,
    US_LOCAL_INTEREST_SERIES_ID,
    US_CPI_SA_SERIES_ID,
    US_CPI_SERIES_ID,
    US_POPULATION_SERIES_ID,
    US_STATE_INTEREST_SERIES_ID,
    US_STATE_LOCAL_DEBT_SERIES_ID,
    US_STATE_LOCAL_INTEREST_SERIES_ID,
    US_YIELD_SERIES,
)

# Balance-sheet members that constitute marketable debt securities.
DEBT_SECURITY_CATEGORIES = ("Short-term paper", "Bonds")

# 1968-SNA member names (tables 36-10-0137/0142/0150/0177).
_SAAR = "Seasonally adjusted at annual rates"
_GDP_MARKET_PRICES = "Gross domestic product (GDP) at market prices"
_INTEREST_ON_PUBLIC_DEBT = "Interest on the public debt"
_TOTAL_GOVERNMENT = "Total government"
# Levels of government for the component lines, keyed like the --debt:fpm letters.
# 36-10-0245 (1961-1994): federal + provincial + local = total.
_LEVELS_1961 = {"f": "Federal government", "p": "Provincial government", "m": "Local government"}
# 1968 SNA (1926-1994): hospitals are a level of their own from 1961 and part of
# provincial government in the later accounts, so they are counted as provincial.
_LEVELS_1968_SNA = {
    "f": ("Federal government",),
    "p": ("Provincial government", "Hospital"),
    "m": ("Local government",),
}

# Historical Statistics of Canada, section H: the series summed as debt
# securities outstanding, the nearest match to the balance sheets'
# liability-side "Short-term paper" + "Bonds" (at 1961-1975, where both
# exist, the balance sheets are 3.0-7.6 % higher; ``cdn_data`` joins them).
#   federal:    H37 unmatured bonded debt less sinking funds + H38 treasury bills
#   provincial: H384 funded debt less sinking funds + H385 short-term treasury bills
#   local:      H400 funded debt less sinking funds
# Figures are at the fiscal year end nearest 31 December of the year named
# (federal and provincial) or at 31 December (local), so all are stamped at
# year end like the balance sheets. Millions of dollars.
_HSC_FEDERAL_SECURITIES = ("H37", "H38")
_HSC_PROVINCIAL_SECURITIES = ("H384", "H385")
_HSC_LOCAL_SECURITIES = ("H400",)
# Treasury bills (H38, H385) did not exist in the earliest years; a blank there
# means none. The funded/bonded debt series must be present.
_HSC_MAY_BE_BLANK = ("H38", "H385")

# Bank of Canada term bands (table 10-10-0122) standing in for the 2- and
# 5-year benchmarks, used only for months before the benchmark begins.
_YIELD_BAND_FOR_BENCHMARK = {
    "2-Year": (
        "Government of Canada marketable bonds, average yield: 1-3 year",
        "Selected Government of Canada benchmark bond yields: 2 year",
    ),
    "5-Year": (
        "Government of Canada marketable bonds, average yield: 3-5 year",
        "Selected Government of Canada benchmark bond yields: 5 year",
    ),
}


# ---------------------------------------------------------------------------
# StatCan metadata parsing
# ---------------------------------------------------------------------------


def _metadata_section(metadata_csv: str, header_prefix: str) -> list[dict[str, str]]:
    """Return the rows of the metadata section whose header starts with ``header_prefix``.

    A StatCan ``*_MetaData.csv`` is several independent CSV tables separated by
    blank lines, each with its own header row.
    """
    lines = metadata_csv.splitlines()
    for index, line in enumerate(lines):
        if line.startswith(header_prefix):
            section: list[str] = []
            for body_line in lines[index:]:
                if not body_line.strip():
                    break
                section.append(body_line)
            return list(csv.DictReader(io.StringIO("\n".join(section))))
    raise ValueError(f"Metadata section starting with {header_prefix!r} not found")


def liability_member_ids(metadata_csv: str, member_names: tuple[str, ...]) -> set[int]:
    """Return the ``Categories`` member IDs of ``member_names`` under *Liabilities*.

    The national balance sheet lists the same instrument names (e.g. "Bonds")
    twice: once under *Total financial assets* (securities the government
    holds) and once under *Liabilities* (securities it has issued). Only the
    liability side is debt, and the two are distinguishable only by the
    member's parent in the metadata, which is what this resolves.
    """
    dimensions = _metadata_section(metadata_csv, '"Dimension ID","Dimension name"')
    categories_dimension = next(
        row["Dimension ID"] for row in dimensions if row["Dimension name"] == "Categories"
    )
    members = [
        row
        for row in _metadata_section(metadata_csv, '"Dimension ID","Member Name"')
        if row["Dimension ID"] == categories_dimension
    ]
    liabilities_id = next(
        row["Member ID"] for row in members if row["Member Name"] == "Liabilities"
    )
    ids = {
        int(row["Member ID"])
        for row in members
        if row["Parent Member ID"] == liabilities_id and row["Member Name"] in member_names
    }
    if len(ids) != len(member_names):
        raise ValueError(
            f"Expected liability members {member_names} in metadata, found IDs {sorted(ids)}"
        )
    return ids


# ---------------------------------------------------------------------------
# Row extraction from the archived tables
# ---------------------------------------------------------------------------


def _require_columns(table: pd.DataFrame, required: set[str], what: str) -> None:
    missing = required.difference(table.columns)
    if missing:
        raise KeyError(f"Archived {what} table is missing columns: {sorted(missing)}")


def _extract_archived_cdn_interest(table: pd.DataFrame, level: str = "Total government") -> pd.DataFrame:
    """Extract TTM interest on public debt for one level of government from table 36-10-0245.

    The source is a seasonally adjusted *annual-rate* flow, so each quarter's
    value is divided by four before the trailing four-quarter sum. Its levels
    are total, federal, provincial and local government and the two pension
    plans; federal + provincial + local equals the total in every quarter.
    """
    _require_columns(table, {"Seasonal adjustment", "Levels of government", "Sector accounts", "REF_DATE", "VALUE"}, "interest")

    mask = (
        table["Seasonal adjustment"].eq("Seasonally adjusted at annual rates")
        & table["Levels of government"].eq(level)
        # The member was renamed at some point; accept either spelling.
        & table["Sector accounts"].isin(["Interest on public debt", "Interest on the public debt"])
    )
    selected = table.loc[mask, ["REF_DATE", "VALUE"]]
    ttm = _ttm_from_saar_quarters(selected)
    return ttm.rename(CDN_INTEREST_COLUMN).rename_axis(DATE_COLUMN).to_frame()


def _ttm_from_saar_quarters(selected: pd.DataFrame) -> pd.Series:
    """Return the trailing-twelve-month level of a quarterly SAAR series in dollars.

    ``selected`` holds ``REF_DATE`` (``YYYY-MM``, the quarter's first month)
    and ``VALUE`` in millions at annual rates. A quarter's actual amount is a
    quarter of its annual rate, so TTM is the sum of four quarters divided by
    four. Stamped at the start of the fourth quarter, like the live series.
    """
    dates = pd.PeriodIndex(selected["REF_DATE"].astype(str), freq="Q").to_timestamp(how="start")
    quarterly = (pd.to_numeric(selected["VALUE"], errors="coerce") * MILLION / 4.0).set_axis(dates).sort_index()
    return quarterly.rolling(4, min_periods=4).sum().dropna()


def _extract_archived_cdn_debt(table: pd.DataFrame, metadata_csv: str) -> pd.DataFrame:
    """Extract book-value debt securities (liability side) from an archived balance sheet.

    Rows are selected by member ID (the last component of ``COORDINATE``) so
    that only the *Liabilities* "Short-term paper" and "Bonds" are counted, not
    the identically named asset holdings. Annual values are stamped at year end.
    """
    _require_columns(table, {"Valuation", "Categories", "COORDINATE", "REF_DATE", "VALUE"}, "debt")

    member_ids = liability_member_ids(metadata_csv, DEBT_SECURITY_CATEGORIES)
    category_member = table["COORDINATE"].astype(str).str.rsplit(".", n=1).str[-1].astype(int)
    mask = (
        table["Valuation"].eq("Book value")
        & table["Categories"].isin(DEBT_SECURITY_CATEGORIES)
        & category_member.isin(member_ids)
    )
    selected = table.loc[mask, ["REF_DATE", "VALUE"]]
    dates = pd.to_datetime(selected["REF_DATE"].astype(str) + "-12-31", errors="coerce")
    values = pd.to_numeric(selected["VALUE"], errors="coerce") * MILLION
    annual = values.groupby(dates.to_numpy()).sum()
    return annual.rename(CDN_DEBT_COLUMN).rename_axis(DATE_COLUMN).to_frame().sort_index()


# ---------------------------------------------------------------------------
# Row extraction: history before 1961
# ---------------------------------------------------------------------------


def _one_row_per_period(table: pd.DataFrame, mask: pd.Series, what: str, scalar_factor: str) -> pd.DataFrame:
    """Return the ``REF_DATE``/``VALUE`` rows ``mask`` selects, checked to be one per period.

    Raises if nothing is selected, if a period is selected twice (the filter
    left a dimension unpinned) or if the values are not in ``scalar_factor``
    units ("millions", "thousands", "units"; StatCan pads some with spaces).
    """
    selected = table.loc[mask, ["REF_DATE", "VALUE", "SCALAR_FACTOR"]]
    if selected.empty:
        raise RuntimeError(f"{what}: the filter selected no rows")
    repeated = selected["REF_DATE"].duplicated()
    if repeated.any():
        raise RuntimeError(
            f"{what}: {int(repeated.sum())} periods selected more than once, "
            f"e.g. {selected.loc[repeated, 'REF_DATE'].iloc[0]}"
        )
    scales = set(selected["SCALAR_FACTOR"].astype(str).str.strip())
    if scales != {scalar_factor}:
        raise RuntimeError(f"{what}: expected values in {scalar_factor}, found {sorted(scales)}")
    return selected[["REF_DATE", "VALUE"]]


def _annual_as_ttm(selected: pd.DataFrame) -> pd.Series:
    """Return calendar-year totals (``REF_DATE`` = ``YYYY``, millions) in dollars, stamped 1 October.

    A calendar year is the TTM ending with its fourth quarter, and TTM values
    are stamped at the start of that quarter, so the annual figure goes where
    the quarterly TTM series would put it.
    """
    dates = pd.to_datetime(selected["REF_DATE"].astype(str) + "-10-01")
    return (pd.to_numeric(selected["VALUE"], errors="coerce") * MILLION).set_axis(dates).sort_index()


def _annual_then_quarterly_ttm(annual: pd.DataFrame, quarterly: pd.DataFrame) -> pd.Series:
    """Use annual totals up to the first quarterly TTM value, and the quarterly TTM from there.

    Both come from the same 1968-SNA accounts: in the years both cover, the
    mean of the four SAAR quarters matches the annual figure within 1 %. The
    quarterly tables start in 1947, but a series may be blank at first
    (interest is ".." until 1950), so the switch happens where the quarterly
    TTM actually begins.
    """
    quarterly_ttm = _ttm_from_saar_quarters(quarterly)
    expected = pd.date_range(quarterly_ttm.index.min(), quarterly_ttm.index.max(), freq="QS")
    if len(quarterly_ttm) != len(expected):
        missing = expected.difference(quarterly_ttm.index)
        raise RuntimeError(f"Quarterly TTM has gaps after it begins, e.g. {missing[0]:%Y-%m-%d}")
    annual_ttm = _annual_as_ttm(annual).dropna()
    return pd.concat([annual_ttm.loc[annual_ttm.index < quarterly_ttm.index.min()], quarterly_ttm]).sort_index()


def _extract_historical_gdp(annual_table: pd.DataFrame, quarterly_table: pd.DataFrame) -> pd.DataFrame:
    """Extract TTM nominal GDP at market prices, 1926 onwards, from the 1968-SNA tables.

    Annual 36-10-0150 until 1946, then quarterly current-price SAAR 36-10-0137.
    """
    _require_columns(annual_table, {"Estimates", "REF_DATE", "VALUE", "SCALAR_FACTOR"}, "annual GDP")
    _require_columns(
        quarterly_table,
        {"Expenditure-based estimates", "Prices", "Seasonal adjustment", "REF_DATE", "VALUE", "SCALAR_FACTOR"},
        "quarterly GDP",
    )
    annual = _one_row_per_period(
        annual_table, annual_table["Estimates"].eq(_GDP_MARKET_PRICES), "annual GDP", "millions"
    )
    quarterly = _one_row_per_period(
        quarterly_table,
        quarterly_table["Expenditure-based estimates"].eq(_GDP_MARKET_PRICES)
        & quarterly_table["Prices"].eq("Current prices")
        & quarterly_table["Seasonal adjustment"].eq(_SAAR),
        "quarterly GDP",
        "millions",
    )
    ttm = _annual_then_quarterly_ttm(annual, quarterly)
    return ttm.rename(GDP_COLUMN).rename_axis(DATE_COLUMN).to_frame()


def _levels_summed(table: pd.DataFrame, base_mask: pd.Series, levels: tuple[str, ...], what: str) -> pd.DataFrame:
    """Return ``REF_DATE``/``VALUE`` rows for the sum of ``levels``, each checked to be one row per period.

    With one level this is just that level's rows. A level after the first
    that is blank in some periods counts as zero there (in the 1968-SNA
    tables hospitals are a level of their own only from 1961); the first
    level must be present, or the sum is blank.
    """
    parts = [
        _one_row_per_period(table, base_mask & table["Levels of government"].eq(level), f"{what} ({level})", "millions")
        for level in levels
    ]
    if len(parts) == 1:
        return parts[0]
    values = pd.concat(
        [pd.to_numeric(part.set_index("REF_DATE")["VALUE"], errors="coerce") for part in parts], axis=1
    )
    summed = values.iloc[:, 0] + values.iloc[:, 1:].fillna(0.0).sum(axis=1)
    return summed.rename("VALUE").rename_axis("REF_DATE").reset_index()


def _extract_historical_interest(
    annual_table: pd.DataFrame, quarterly_table: pd.DataFrame, levels: tuple[str, ...] = (_TOTAL_GOVERNMENT,)
) -> pd.DataFrame:
    """Extract TTM interest on the public debt, 1926 onwards (1968 SNA), summed over ``levels``.

    Annual 36-10-0177 until 1949, then quarterly SAAR 36-10-0142 (blank for
    1947-1949, so its first four-quarter total is 1950). "Total
    government" is federal, provincial, local, hospitals and the pension plans,
    as in the 1961-1994 archive (36-10-0245).
    """
    _require_columns(annual_table, {"Levels of government", "Estimates", "REF_DATE", "VALUE", "SCALAR_FACTOR"}, "annual interest")
    _require_columns(
        quarterly_table,
        {"Seasonal adjustment", "Levels of government", "Estimates", "REF_DATE", "VALUE", "SCALAR_FACTOR"},
        "quarterly interest",
    )
    annual = _levels_summed(
        annual_table, annual_table["Estimates"].eq(_INTEREST_ON_PUBLIC_DEBT), levels, "annual interest"
    )
    quarterly = _levels_summed(
        quarterly_table,
        quarterly_table["Seasonal adjustment"].eq(_SAAR) & quarterly_table["Estimates"].eq(_INTEREST_ON_PUBLIC_DEBT),
        levels,
        "quarterly interest",
    )
    ttm = _annual_then_quarterly_ttm(annual, quarterly)
    return ttm.rename(CDN_INTEREST_COLUMN).rename_axis(DATE_COLUMN).to_frame()


def parse_hsc_table(text: str, series: str, unit: str = "millions of dollars") -> pd.DataFrame:
    """Parse a *Historical Statistics of Canada* CSV into a year-indexed frame of its series.

    The files are laid out for print: title and heading rows, one row of
    series numbers (e.g. ``,,35,36,37,…``) that fixes which column holds which
    series, then one row per year with the year in the second column, blank
    spacer rows and footnotes. Cells carry thousands separators; unnumbered
    columns hold footnote markers; a dash means "none" (".." in section J).
    Anything that is not a number becomes NaN. Columns are named by the
    section's letter and the number (``H37``, ``J562``).

    ``series`` is the file's name, e.g. ``"H35_51"``; the title must name it,
    its first rows must state ``unit``, and the numbers row must run from its
    first to its last series, so a moved or reworked file is rejected rather
    than misread.
    """
    section = series[0]
    first, last = (number.lstrip(section) for number in series.split("_"))
    rows = list(csv.reader(io.StringIO(text)))
    title = f"Series {section}{first}-{last}."
    if not any(title in cell for row in rows[:3] for cell in row):
        raise RuntimeError(f"{series}: no title naming {title!r}; the file may have moved or changed")
    if not any(unit in cell for row in rows[:3] for cell in row):
        raise RuntimeError(f"{series}: values are no longer stated in {unit}")

    numbers_row = next(
        (row for row in rows if first in (cell.strip() for cell in row) and last in (cell.strip() for cell in row)),
        None,
    )
    if numbers_row is None:
        raise RuntimeError(f"{series}: no row of series numbers {first} … {last}")
    columns = {index: f"{section}{cell.strip()}" for index, cell in enumerate(numbers_row) if cell.strip().isdigit()}

    data: dict[int, dict[str, float]] = {}
    for row in rows:
        year_text = row[1].strip() if len(row) > 1 else ""
        if not (year_text.isdigit() and len(year_text) == 4):
            continue
        if int(year_text) in data:
            raise RuntimeError(f"{series}: year {year_text} appears twice")
        values: dict[str, float] = {}
        for index, name in columns.items():
            cell = row[index].replace(",", "").strip() if index < len(row) else ""
            try:
                values[name] = float(cell)
            except ValueError:
                values[name] = float("nan")
        data[int(year_text)] = values
    return pd.DataFrame.from_dict(data, orient="index").sort_index()


def _hsc_securities(table: pd.DataFrame, series_names: tuple[str, ...]) -> pd.Series:
    """Sum the named series per year, in dollars; NaN in a year where a required series is blank."""
    parts = [table[name].fillna(0.0) if name in _HSC_MAY_BE_BLANK else table[name] for name in series_names]
    return sum(parts[1:], parts[0]) * MILLION


def _extract_hsc_debt(federal: pd.DataFrame, provincial: pd.DataFrame, local: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return ``(aggregate, federal_only)`` debt securities at year end from the HSC tables.

    The aggregate (federal + provincial + local) exists only where all three
    do: 1933, 1937, 1939, 1941, 1943, then every year 1945-1975. Federal debt
    alone goes back to 1867; it is returned for the years before the
    aggregate begins, as a separate series (it is only about half of the
    aggregate: 53 % in 1933).
    """
    federal_debt = _hsc_securities(federal, _HSC_FEDERAL_SECURITIES)
    aggregate = (
        federal_debt
        + _hsc_securities(provincial, _HSC_PROVINCIAL_SECURITIES)
        + _hsc_securities(local, _HSC_LOCAL_SECURITIES)
    ).dropna()
    if aggregate.empty:
        raise RuntimeError("Historical Statistics of Canada: no year has federal, provincial and local debt")
    federal_only = federal_debt.loc[federal_debt.index < aggregate.index.min()]
    if federal_only.isna().any():
        raise RuntimeError(f"H35_51: federal debt blank in {list(federal_only.index[federal_only.isna()])}")

    return _at_year_end(aggregate, CDN_DEBT_COLUMN), _at_year_end(federal_only, CDN_FEDERAL_DEBT_COLUMN)


def _at_year_end(series: pd.Series, column: str) -> pd.DataFrame:
    """Turn a year-indexed series into a frame stamped at 31 December of each year."""
    dates = pd.to_datetime([f"{year}-12-31" for year in series.index])
    return series.set_axis(dates).rename(column).rename_axis(DATE_COLUMN).to_frame()


def _extract_hsc_debt_by_level(
    federal: pd.DataFrame, provincial: pd.DataFrame, local: pd.DataFrame
) -> dict[str, pd.DataFrame]:
    """Return each level's debt securities at year end from the HSC tables, keyed "f", "p", "m".

    The same series as the aggregate (``_HSC_*_SECURITIES``), kept apart:
    federal for every year 1867-1975, provincial and local for the years
    they exist (1933, 1937, 1939, 1941, 1943, then 1945-1975).
    """
    levels = {
        "f": _hsc_securities(federal, _HSC_FEDERAL_SECURITIES),
        "p": _hsc_securities(provincial, _HSC_PROVINCIAL_SECURITIES),
        "m": _hsc_securities(local, _HSC_LOCAL_SECURITIES),
    }
    if levels["f"].isna().any():
        raise RuntimeError(f"H35_51: federal debt blank in {list(levels['f'].index[levels['f'].isna()])}")
    return {key: _at_year_end(series.dropna(), CDN_DEBT_COLUMN) for key, series in levels.items()}


# J560-567's unit, as its second row states it (checked by ``parse_hsc_table``).
_HSC_EXCHANGE_RATE_UNIT = "Canadian dollars per unit of foreign currency"
# J562's years (measured 2026-10-23): every year 1913 to 1977, none blank.
_HSC_CAD_PER_USD_YEARS = (1913, 1977)


def _extract_hsc_cad_per_usd(table: pd.DataFrame) -> pd.DataFrame:
    """Return J562, Canadian dollars per U.S. dollar, each year's average of daily noon rates, dated 1 January (batch 18.4).

    Dated by the first day of the year averaged, as FRED dates an average.
    Every year of ``_HSC_CAD_PER_USD_YEARS`` must have a value between 0.8
    and 1.3, else it raises: the file has changed. ``fx`` reads it only for
    1913 to 1962. Measured 2026-10-23 against the millennium workbook's
    monthly rates (M14 over M15): 1963 to 1969 within 0.5 % of their yearly
    means, but 1970's 1.0769 is 3 % above theirs (1.0440), its high and low
    (1.0822, 1.0725) near 1969's: it misses the float of May 1970.
    """
    first, last = _HSC_CAD_PER_USD_YEARS
    values = table[HSC_CAD_PER_USD]
    years = list(values.dropna().index)
    if years != list(range(first, last + 1)):
        raise RuntimeError(f"{HSC_EXCHANGE_RATE_SERIES}: {HSC_CAD_PER_USD} holds the years {years[:3]} … {years[-3:]}, not {first}-{last}")
    outside = values[(values < 0.8) | (values > 1.3)]
    if len(outside):
        raise RuntimeError(f"{HSC_EXCHANGE_RATE_SERIES}: {HSC_CAD_PER_USD} {outside.index[0]}: {outside.iloc[0]} is not a plausible rate")
    dates = pd.to_datetime([f"{year}-01-01" for year in values.index])
    return values.set_axis(dates).rename("value").rename_axis(DATE_COLUMN).to_frame()


def _extract_historical_population(table: pd.DataFrame) -> pd.DataFrame:
    """Extract the annual population estimates (as at 1 June) from table 17-10-0063, in persons."""
    _require_columns(table, {"Estimates", "REF_DATE", "VALUE", "SCALAR_FACTOR"}, "population")
    selected = _one_row_per_period(
        table, table["Estimates"].eq("Estimated population"), "population", "thousands"
    )
    dates = pd.to_datetime(selected["REF_DATE"].astype(str) + "-06-01")
    values = (pd.to_numeric(selected["VALUE"], errors="coerce") * 1_000).set_axis(dates).sort_index()
    return values.rename(POPULATION_COLUMN).rename_axis(DATE_COLUMN).to_frame()


def _extract_archived_cdn_payments(table: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Return each vector read of the archived balance of payments table 36-10-0047 (batch 23), keyed by vector.

    The vectors of ``config.ARCHIVED_CDN_PAYMENTS_VECTORS``, each pair's
    receipts then payments, found by the labels 36-10-0018 shares and checked
    as a live table's are (``cdn_data._statcan_vectors``: the vector declared
    and no other, ``UOM`` Dollars, ``SCALAR_ID`` 6, one row per quarter).
    Every quarter the table gives, in millions of dollars a quarter, the
    table's unit, dated by the quarter's first day as Statistics Canada dates
    it; ``payments`` reads them only before 1981. Each must run quarter by
    quarter with no gap and no quarter without a value, else it raises.
    """
    columns = _statcan_vectors(table, ARCHIVED_CDN_PAYMENTS_TABLE, ARCHIVED_PAYMENTS_READ)
    result: dict[str, pd.DataFrame] = {}
    for vector in ARCHIVED_PAYMENTS_READ.vectors:
        values = columns[vector]
        quarters = pd.date_range(values.index.min(), values.index.max(), freq="QS")
        if values.isna().any() or not values.index.equals(quarters):
            raise RuntimeError(f"Statistics Canada {ARCHIVED_CDN_PAYMENTS_TABLE} {vector}: not one value for every quarter")
        result[vector] = _require_rows(values.rename("value").rename_axis(DATE_COLUMN).to_frame(), f"Archived balance of payments {vector}")
    return result


def _extract_yield_stand_ins(table: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Return each term band's monthly yields for the months before its benchmark begins.

    Keyed by chart column ("2-Year", "5-Year"). ``REF_DATE`` is ``YYYY-MM``;
    rows are stamped on the first of the month, like the transcribed history.
    """
    _require_columns(table, {"Rates", "REF_DATE", "VALUE", "SCALAR_FACTOR"}, "financial market")
    has_value = table["VALUE"].notna()
    result: dict[str, pd.DataFrame] = {}
    for column, (band, benchmark) in _YIELD_BAND_FOR_BENCHMARK.items():
        band_rows = _one_row_per_period(table, table["Rates"].eq(band) & has_value, band, "units")
        benchmark_rows = _one_row_per_period(table, table["Rates"].eq(benchmark) & has_value, benchmark, "units")
        first_benchmark = benchmark_rows["REF_DATE"].astype(str).min()
        before = band_rows.loc[band_rows["REF_DATE"].astype(str) < first_benchmark]
        dates = pd.to_datetime(before["REF_DATE"].astype(str) + "-01")
        values = pd.to_numeric(before["VALUE"], errors="coerce").set_axis(dates).sort_index()
        result[column] = values.rename(column).rename_axis(DATE_COLUMN).to_frame()
    return result


# ---------------------------------------------------------------------------
# Source generation
# ---------------------------------------------------------------------------


def _format_embedded_rows(frame: pd.DataFrame, value_column: str) -> str:
    """Format a date-indexed frame as indented ``("YYYY-MM-DD", value),`` lines."""
    # ``.10g`` is more significant figures than any source value carries, so
    # nothing is rounded away.
    return "\n".join(
        f'    ("{index:%Y-%m-%d}", {float(value):.10g}),'
        for index, value in frame[value_column].dropna().items()
    )


def _write_validated(source_path: Path, source_text: str) -> None:
    """Replace ``source_path`` with ``source_text`` only if the new text compiles.

    The text goes to a sibling temporary file first; ``py_compile`` validates
    it; only then is it atomically moved over the real module. A failed bake
    therefore never leaves an import-breaking data module behind.
    """
    temp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", suffix=".py",
            prefix=source_path.stem + "_bake_", dir=source_path.parent, delete=False,
        ) as temp_file:
            temp_file.write(source_text)
            temp_path = Path(temp_file.name)
        py_compile.compile(str(temp_path), doraise=True)
        os.replace(temp_path, source_path)
        temp_path = None
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)


def _replace_generated_block(source_path: Path, begin_marker: str, end_marker: str, block: str) -> None:
    """Put ``block`` (markers included) in place of the generated block of ``source_path``.

    The rest of the module (its docstring) is kept; a module without the
    markers gets the block appended. Written by ``_write_validated``.
    """
    source_text = source_path.read_text(encoding="utf-8")
    # Anchor both markers as complete lines so only the generated block is replaced.
    block_pattern = re.compile(
        rf"(?ms)^[ \t]*{re.escape(begin_marker)}[ \t]*\r?\n.*?^[ \t]*{re.escape(end_marker)}[ \t]*$"
    )
    if block_pattern.search(source_text):
        # A callable replacement avoids re.sub interpreting backslashes in the data.
        source_text = block_pattern.sub(lambda _match: block, source_text, count=1)
    else:
        source_text = source_text.rstrip() + "\n\n" + block + "\n"
    _write_validated(source_path, source_text)


def _hsc_url(series: str) -> str:
    return HSC_URL.format(section=series[0].lower(), series=series)


def _download_hsc_table(series: str, unit: str = "millions of dollars") -> pd.DataFrame:
    """Download and parse one *Historical Statistics of Canada* CSV (``parse_hsc_table``)."""
    print(f"Downloading Historical Statistics of Canada {series} …")
    response = canadian_get(_hsc_url(series))
    # The files are Windows-1252 (the "none" dash is byte 0x97).
    return parse_hsc_table(response.content.decode("cp1252", errors="replace"), series, unit)


def _require_rows(frame: pd.DataFrame, what: str) -> pd.DataFrame:
    if frame.empty:
        raise RuntimeError(f"{what} extraction returned no observations; data module not modified.")
    return frame


def _embedded_list(name: str, comment: str, frame: pd.DataFrame, value_column: str) -> str:
    """Return one ``NAME = [...]`` assignment, preceded by its ``#`` comment lines."""
    comment_lines = "\n".join(f"# {line}" for line in comment.splitlines())
    return f"{comment_lines}\n{name} = [\n{_format_embedded_rows(frame, value_column)}\n]\n"


def _embedded_level_dict(name: str, comment: str, frames: dict[str, pd.DataFrame], value_column: str) -> str:
    """Return one ``NAME = {"f": [...], ...}`` assignment (a list per level), preceded by its comment."""
    comment_lines = "\n".join(f"# {line}" for line in comment.splitlines())
    body = "".join(
        f'    "{key}": [\n{textwrap.indent(_format_embedded_rows(frame, value_column), "    ")}\n    ],\n'
        for key, frame in frames.items()
    )
    return f"{comment_lines}\n{name} = {{\n{body}}}\n"


def _through_calibration_end(frames: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    """Keep rows up to ``ARCHIVE_CALIBRATION_END_YEAR``; raise if a level is left empty."""
    kept = {key: frame.loc[frame.index.year <= ARCHIVE_CALIBRATION_END_YEAR] for key, frame in frames.items()}
    for key, frame in kept.items():
        _require_rows(frame, f"Level {key!r} after the calibration cutoff")
    return kept


def _table_url(table_id: str) -> str:
    return STATCAN_TABLE_URL.format(table_id=table_id)


def bake_canadian_archives(source_path: Path | None = None) -> None:
    """Download the archived tables and embed the needed rows as Python literals.

    Writes into ``ratesplot/cdn_archive_data.py`` unless ``source_path`` is given.
    Rows after ``ARCHIVE_CALIBRATION_END_YEAR`` are dropped from the series
    that overlap the live tables: the live series is authoritative from 1990,
    and the history only needs to overlap it (or the 1961-1994 archive) long
    enough for the splice ratio to be estimated. Nothing is written unless
    every source is extracted successfully.
    """
    source_path = source_path or Path(__file__).resolve().with_name("cdn_archive_data.py")

    print("Downloading archived Canadian interest data …")
    archived_interest_table = statcan_zip_table(ARCHIVED_CDN_INTEREST_TABLE)
    interest = _require_rows(_extract_archived_cdn_interest(archived_interest_table), "Archived Canadian interest")
    interest_by_level = {
        key: _require_rows(_extract_archived_cdn_interest(archived_interest_table, level), f"Archived {level} interest")
        for key, level in _LEVELS_1961.items()
    }

    print("Downloading archived Canadian federal debt data …")
    federal = _require_rows(
        _extract_archived_cdn_debt(*statcan_zip_table_with_metadata(ARCHIVED_CDN_FEDERAL_DEBT_TABLE)),
        "Archived Canadian federal debt",
    )

    print("Downloading archived Canadian provincial/local debt data …")
    provincial_local = _require_rows(
        _extract_archived_cdn_debt(*statcan_zip_table_with_metadata(ARCHIVED_CDN_PROV_LOCAL_DEBT_TABLE)),
        "Archived Canadian provincial/local debt",
    )

    print("Downloading archived Canadian provincial and local debt data, each level alone …")
    debt_by_level = {
        "f": federal,
        "p": _require_rows(
            _extract_archived_cdn_debt(*statcan_zip_table_with_metadata(ARCHIVED_CDN_PROVINCIAL_DEBT_TABLE)),
            "Archived Canadian provincial debt",
        ),
        "m": _require_rows(
            _extract_archived_cdn_debt(*statcan_zip_table_with_metadata(ARCHIVED_CDN_LOCAL_DEBT_TABLE)),
            "Archived Canadian local debt",
        ),
    }

    # Aggregate public debt = federal + provincial/local securities outstanding.
    debt = federal.add(provincial_local, fill_value=0.0)

    debt = debt.loc[debt.index.year <= ARCHIVE_CALIBRATION_END_YEAR]
    interest = interest.loc[interest.index.year <= ARCHIVE_CALIBRATION_END_YEAR]
    if debt.empty or interest.empty:
        raise RuntimeError("Archived Canadian data became empty after the calibration cutoff; data module not modified.")
    debt_by_level = _through_calibration_end(debt_by_level)
    interest_by_level = _through_calibration_end(interest_by_level)

    print("Downloading 1968-SNA national accounts (GDP and government interest from 1926) …")
    gdp_history = _require_rows(
        _extract_historical_gdp(
            statcan_zip_table(HISTORICAL_CDN_GDP_ANNUAL_TABLE), statcan_zip_table(HISTORICAL_CDN_GDP_QUARTERLY_TABLE)
        ),
        "Historical GDP",
    )
    annual_interest_table = statcan_zip_table(HISTORICAL_CDN_INTEREST_ANNUAL_TABLE)
    quarterly_interest_table = statcan_zip_table(HISTORICAL_CDN_INTEREST_QUARTERLY_TABLE)
    early_interest = _require_rows(
        _extract_historical_interest(annual_interest_table, quarterly_interest_table), "Historical interest"
    )
    early_interest_by_level = _through_calibration_end(
        {
            key: _require_rows(
                _extract_historical_interest(annual_interest_table, quarterly_interest_table, levels),
                f"Historical interest ({', '.join(levels)})",
            )
            for key, levels in _LEVELS_1968_SNA.items()
        }
    )
    gdp_history = gdp_history.loc[gdp_history.index.year <= ARCHIVE_CALIBRATION_END_YEAR]
    early_interest = early_interest.loc[early_interest.index.year <= ARCHIVE_CALIBRATION_END_YEAR]

    hsc_tables = [
        _download_hsc_table(series)
        for series in (HSC_FEDERAL_DEBT_SERIES, HSC_PROVINCIAL_DEBT_SERIES, HSC_LOCAL_DEBT_SERIES)
    ]
    early_debt, federal_only_debt = _extract_hsc_debt(*hsc_tables)
    early_debt_by_level = _extract_hsc_debt_by_level(*hsc_tables)

    cad_per_usd = _extract_hsc_cad_per_usd(_download_hsc_table(HSC_EXCHANGE_RATE_SERIES, _HSC_EXCHANGE_RATE_UNIT))

    print("Downloading historical population estimates …")
    population = _require_rows(
        _extract_historical_population(statcan_zip_table(HISTORICAL_CDN_POPULATION_TABLE)), "Historical population"
    )

    print("Downloading Bank of Canada financial market statistics …")
    stand_ins = _extract_yield_stand_ins(statcan_zip_table(BOC_FINANCIAL_MARKET_TABLE))
    for column, frame in stand_ins.items():
        _require_rows(frame, f"{column} stand-in yields")

    print("Downloading the archived balance of payments (BPM5, 1946-2012) …")
    payments_history = _extract_archived_cdn_payments(statcan_zip_table(ARCHIVED_CDN_PAYMENTS_TABLE))

    hsc_urls = "\n".join(
        _hsc_url(series) for series in (HSC_FEDERAL_DEBT_SERIES, HSC_PROVINCIAL_DEBT_SERIES, HSC_LOCAL_DEBT_SERIES)
    )
    lists = [
        _embedded_list(
            "EMBEDDED_CDN_INTEREST_HISTORY",
            f"Interest on the public debt, all governments, TTM, 1961-{ARCHIVE_CALIBRATION_END_YEAR}:\n"
            f"{ARCHIVED_CDN_INTEREST_URL}",
            interest,
            CDN_INTEREST_COLUMN,
        ),
        _embedded_list(
            "EMBEDDED_CDN_DEBT_HISTORY",
            "Liability-side 'Short-term paper' + 'Bonds' at book value, federal plus\n"
            f"provincial/local, at year end, 1961-{ARCHIVE_CALIBRATION_END_YEAR}:\n"
            f"{ARCHIVED_CDN_FEDERAL_DEBT_URL}\n{ARCHIVED_CDN_PROV_LOCAL_DEBT_URL}",
            debt,
            CDN_DEBT_COLUMN,
        ),
        _embedded_list(
            "EMBEDDED_CDN_GDP_HISTORY",
            f"GDP at market prices, TTM, 1968 SNA: calendar years (stamped 1 October) until\n"
            f"the quarterly SAAR series has four quarters, then that:\n"
            f"{_table_url(HISTORICAL_CDN_GDP_ANNUAL_TABLE)}\n{_table_url(HISTORICAL_CDN_GDP_QUARTERLY_TABLE)}",
            gdp_history,
            GDP_COLUMN,
        ),
        _embedded_list(
            "EMBEDDED_CDN_EARLY_INTEREST_HISTORY",
            "Interest on the public debt, all governments, TTM, 1968 SNA: calendar years\n"
            "(stamped 1 October) until the quarterly SAAR series has four quarters, then that:\n"
            f"{_table_url(HISTORICAL_CDN_INTEREST_ANNUAL_TABLE)}\n{_table_url(HISTORICAL_CDN_INTEREST_QUARTERLY_TABLE)}",
            early_interest,
            CDN_INTEREST_COLUMN,
        ),
        _embedded_list(
            "EMBEDDED_CDN_EARLY_DEBT_HISTORY",
            "Debt securities of all governments at year end, Historical Statistics of Canada:\n"
            "federal H37+H38, provincial H384+H385, local H400 (1933, 1937, 1939, 1941, 1943,\n"
            f"then yearly):\n{hsc_urls}",
            early_debt,
            CDN_DEBT_COLUMN,
        ),
        _embedded_list(
            "EMBEDDED_CDN_FEDERAL_DEBT_HISTORY",
            "Federal debt securities alone (H37+H38) at year end, for the years before any\n"
            f"provincial and local figures:\n{_hsc_url(HSC_FEDERAL_DEBT_SERIES)}",
            federal_only_debt,
            CDN_FEDERAL_DEBT_COLUMN,
        ),
        _embedded_list(
            "EMBEDDED_CDN_POPULATION_HISTORY",
            f"Estimated population of Canada at 1 June:\n{_table_url(HISTORICAL_CDN_POPULATION_TABLE)}",
            population,
            POPULATION_COLUMN,
        ),
    ]
    for column, frame in stand_ins.items():
        band, benchmark = _YIELD_BAND_FOR_BENCHMARK[column]
        lists.append(
            _embedded_list(
                f"EMBEDDED_CDN_{column.split('-')[0]}Y_STAND_IN",
                f"{band}, monthly (last Wednesday),\n"
                f"for the months before '{benchmark}' begins:\n{_table_url(BOC_FINANCIAL_MARKET_TABLE)}",
                frame,
                column,
            )
        )
    # Each level of government alone, for the component lines (--debt:fnpm).
    # Keys: "f" federal, "p" provincial, "m" local (municipal); "n" is p + m,
    # formed at run time. Same definitions and sources as the aggregates above.
    lists += [
        _embedded_level_dict(
            "EMBEDDED_CDN_DEBT_HISTORY_BY_LEVEL",
            f"EMBEDDED_CDN_DEBT_HISTORY by level, 1961-{ARCHIVE_CALIBRATION_END_YEAR}: federal, provincial and\n"
            "local balance sheets (provincial + local = the combined table exactly):\n"
            f"{ARCHIVED_CDN_FEDERAL_DEBT_URL}\n{_table_url(ARCHIVED_CDN_PROVINCIAL_DEBT_TABLE)}\n"
            f"{_table_url(ARCHIVED_CDN_LOCAL_DEBT_TABLE)}",
            debt_by_level,
            CDN_DEBT_COLUMN,
        ),
        _embedded_level_dict(
            "EMBEDDED_CDN_INTEREST_HISTORY_BY_LEVEL",
            f"EMBEDDED_CDN_INTEREST_HISTORY by level (federal, provincial, local government), 1961-"
            f"{ARCHIVE_CALIBRATION_END_YEAR}:\n{ARCHIVED_CDN_INTEREST_URL}",
            interest_by_level,
            CDN_INTEREST_COLUMN,
        ),
        _embedded_level_dict(
            "EMBEDDED_CDN_EARLY_DEBT_HISTORY_BY_LEVEL",
            "Historical Statistics of Canada debt securities by level: federal H37+H38 (1867-1975),\n"
            f"provincial H384+H385 and local H400 (1933-1975, yearly from 1945):\n{hsc_urls}",
            early_debt_by_level,
            CDN_DEBT_COLUMN,
        ),
        _embedded_level_dict(
            "EMBEDDED_CDN_EARLY_INTEREST_HISTORY_BY_LEVEL",
            "EMBEDDED_CDN_EARLY_INTEREST_HISTORY by level (1968 SNA): federal; provincial plus\n"
            "hospitals (a level of their own there from 1961, part of provincial in later accounts);\n"
            f"local:\n{_table_url(HISTORICAL_CDN_INTEREST_ANNUAL_TABLE)}\n{_table_url(HISTORICAL_CDN_INTEREST_QUARTERLY_TABLE)}",
            early_interest_by_level,
            CDN_INTEREST_COLUMN,
        ),
        # Read by ``fx``, not ``cdn_data`` (batch 18.4).
        _embedded_list(
            "EMBEDDED_CDN_PER_USD_HISTORY",
            f"Canadian dollars per U.S. dollar, {HSC_CAD_PER_USD}: each year's average of daily noon spot rates on\n"
            f"the inter-bank market, dated 1 January, {_HSC_CAD_PER_USD_YEARS[0]}-{_HSC_CAD_PER_USD_YEARS[1]}:\n"
            f"{_hsc_url(HSC_EXCHANGE_RATE_SERIES)}",
            cad_per_usd,
            "value",
        ),
        # Read by ``payments``, not ``cdn_data`` (batch 23; Terry, 2026-11-11: stored here, never asked for again).
        _embedded_level_dict(
            "EMBEDDED_CDN_PAYMENTS_HISTORY",
            "Balance of international payments, current account, seasonally adjusted, quarterly, BPM5, archived:\n"
            "the receipts and payments of the total current account and of goods and services, keyed by\n"
            "vector (config.ARCHIVED_CDN_PAYMENTS_VECTORS), millions of dollars a quarter, dated by the\n"
            "quarter's first day:\n"
            f"{ARCHIVED_CDN_PAYMENTS_URL}",
            payments_history,
            "value",
        ),
    ]

    block = (
        f"{ARCHIVE_BEGIN_MARKER}\n"
        f"# Generated from archived StatCan tables on {dt.date.today():%Y-%m-%d}.\n"
        f"# These are historical observations only, in each source's own terms; the\n"
        f"# live modern series remain responsible for current data, and cdn_data joins\n"
        f"# the layers at run time.\n\n"
        + "\n".join(lists)
        + f"{ARCHIVE_END_MARKER}"
    )
    _replace_generated_block(source_path, ARCHIVE_BEGIN_MARKER, ARCHIVE_END_MARKER, block)

    print(f"Embedded archived Canadian data into {source_path}")
    summary = [
        ("Interest 1961-", interest),
        ("Debt 1961-", debt),
        ("GDP history", gdp_history),
        ("Interest history", early_interest),
        ("Debt history (all governments)", early_debt),
        ("Federal debt alone", federal_only_debt),
        ("Population", population),
        *((f"{column} stand-in", frame) for column, frame in stand_ins.items()),
    ]
    for name, by_level in (
        ("Debt 1961- by level", debt_by_level),
        ("Interest 1961- by level", interest_by_level),
        ("Debt history by level", early_debt_by_level),
        ("Interest history by level", early_interest_by_level),
        ("Balance of payments", payments_history),
    ):
        summary += [(f"{name} [{key}]", frame) for key, frame in by_level.items()]
    summary.append(("Canadian dollars per U.S. dollar", cad_per_usd))
    for label, frame in summary:
        print(f"  {label + ':':32} {len(frame):4,} rows, {frame.index.min():%Y-%m-%d} to {frame.index.max():%Y-%m-%d}")


# ---------------------------------------------------------------------------
# U.S. state and local debt apart (Census Bureau)
# ---------------------------------------------------------------------------

# The historical database: one table per level of government, one row per
# finance item, one column per fiscal year ("STA-2008", "Loc-2008",
# "S&L-2008"), $ thousands; negative values flag figures not published.
_HIST_FIN_TABLES = {"p": "4_State Governments", "m": "5_Local Governments", "sl": "3_State & Local Government Total"}
_HIST_FIN_TOTAL_DEBT = "C1203"  # "Total Debt Outstanding" at the end of the fiscal year
_HIST_FIN_LAST_YEAR = 2008
# The yearly estimates, fixed-width: state code (columns 1-2; "00" is the
# whole country), level (3: "1" state and local, "2" state, "3" local), item
# (5-7), amount in $ thousands (9-20). Total debt outstanding is long-term
# debt for private purposes (44T, folded into 49U from 2022), other long-term
# debt (49U) and short-term debt at the year end (64V): the historical
# database's C1203 is this sum (2005-2008 agree to 0.7 %, the state share to
# 0.13 points). Before 2005 the estimates files are not on this basis, so the
# historical database is used through 2008.
_CENSUS_LEVEL_CODES = {"sl": "1", "p": "2", "m": "3"}
_CENSUS_DEBT_ITEMS = ("44T", "49U", "64V")
# The Census year is the fiscal year ending by 30 June (as most states' do),
# so each year's figures are stamped then.
_CENSUS_FISCAL_YEAR_END = (6, 30)
# State + local may differ from the published total by rounding only.
_CENSUS_SUM_TOLERANCE = 1e-4


def _census_fiscal_year_end(year: int) -> pd.Timestamp:
    month, day = _CENSUS_FISCAL_YEAR_END
    return pd.Timestamp(year=year, month=month, day=day)


def _check_levels_add_up(levels: dict[str, pd.Series], what: str) -> None:
    """Raise unless state + local equals the state-and-local total in every year both are given."""
    total = levels["sl"]
    gap = ((levels["p"] + levels["m"] - total).abs() / total).dropna()
    if gap.empty or gap.max() > _CENSUS_SUM_TOLERANCE:
        raise RuntimeError(f"{what}: state + local differs from the total by up to {gap.max():.4%}; data module not modified.")


def _read_census_hist_fin(mdb_path: Path) -> dict[str, dict[int, float]]:
    """Return total debt outstanding by fiscal year for "p" state, "m" local and "sl" both, in $ thousands as the database gives them.

    Reads the Census historical database, an Access file, through the
    Microsoft Access ODBC driver (installed with Microsoft Office);
    ``pyodbc`` is needed only for this (``--us-hist-fin``). A year the
    table leaves empty, or flags as not published (a negative figure), is
    left out.
    """
    try:
        import pyodbc
    except ImportError as exc:
        raise RuntimeError(
            "Reading the Census historical database needs pyodbc (pip install pyodbc) and the Microsoft Access ODBC driver."
        ) from exc
    connection = pyodbc.connect(f"Driver={{Microsoft Access Driver (*.mdb, *.accdb)}};Dbq={mdb_path};")
    levels: dict[str, dict[int, float]] = {}
    try:
        for key, table in _HIST_FIN_TABLES.items():
            cursor = connection.cursor()
            cursor.execute(f"SELECT * FROM [{table}] WHERE [SAS Var] = ?", _HIST_FIN_TOTAL_DEBT)
            columns = [description[0] for description in cursor.description]
            rows = cursor.fetchall()
            if len(rows) != 1:
                raise RuntimeError(f"Census {table}: {len(rows)} rows for {_HIST_FIN_TOTAL_DEBT}, expected 1")
            record = dict(zip(columns, rows[0]))
            if str(record["Name"]).strip() != "Total Debt Outstanding" or str(record["State Code"]).strip() != "00":
                raise RuntimeError(f"Census {table}: {_HIST_FIN_TOTAL_DEBT} is {record['Name']!r}, not the national total debt")
            levels[key] = {
                int(column[-4:]): float(record[column])
                for column in columns
                if re.fullmatch(r"[A-Za-z&]+-\d{4}", column) and record[column] is not None and record[column] >= 0
            }
    finally:
        connection.close()
    return levels


def _census_history_levels(thousands: dict[str, dict[int, float]], what: str) -> dict[str, pd.Series]:
    """The historical database's national totals (``thousands``, $ thousands by fiscal year) as dollars by year, each level checked to add up."""
    levels = {key: pd.Series({year: value * THOUSAND for year, value in by_year.items()}, dtype=float).sort_index()
              for key, by_year in thousands.items()}
    _check_levels_add_up(levels, what)
    return levels


# The historical database's part, frozen (plan item 23.3): the database is no
# longer updated, and reading it needs the Microsoft Access ODBC driver, which
# only Windows has. So its national totals of item C1203 are kept as an extract,
# which the U.S. bake reads; the bake then needs only the yearly estimates
# files, and the daily job (on Linux) can run it when the Census adds a year.
# ``tools/bake_archives.py --only us --us-hist-fin`` reads the database again
# and writes the extract (Windows only); git shows whether it changed.
US_CENSUS_HISTORY_EXTRACT = Path(__file__).resolve().parents[1] / "tools" / "us_fixtures" / "census_hist_fin_debt.csv"
_HIST_FIN_EXTRACT_COLUMNS = {"p": "state", "m": "local", "sl": "state and local"}
_HIST_FIN_EXTRACT_HEADER = ["fiscal year", *_HIST_FIN_EXTRACT_COLUMNS.values()]


def _extract_cell(value: float | None) -> str:
    """A figure as the extract writes it: a whole number of thousands as an integer, any other as its exact float; blank if none."""
    if value is None:
        return ""
    return str(int(value)) if float(value).is_integer() else repr(float(value))


def _write_census_hist_fin_extract(thousands: dict[str, dict[int, float]], zip_bytes: bytes, path: Path) -> None:
    """Write the historical database's national totals (``_read_census_hist_fin``) as the extract the U.S. bake reads.

    The comment lines say where it came from; the rows hold every fiscal year
    any level has, a level's cell blank where the database has no figure.
    Written as text, so with the platform's line endings (git's autocrlf).
    """
    years = sorted(set().union(*thousands.values()))
    comment = (
        "The Census Bureau's historical database of government finances, Hist_Fin.mdb in\n"
        f"{CENSUS_HIST_FIN_URL}\n"
        f"({len(zip_bytes):,} bytes, md5 {hashlib.md5(zip_bytes).hexdigest()}): item {_HIST_FIN_TOTAL_DEBT}, \"Total Debt Outstanding\" at the end of\n"
        "each fiscal year, the United States (State Code 00), $ thousands as the database gives them, from its\n"
        f"tables {', '.join(repr(table) for table in _HIST_FIN_TABLES.values())}.\n"
        "A year a table leaves empty, or flags as not published (a negative figure), is blank.\n"
        f"Written on {dt.date.today():%Y-%m-%d} by tools/bake_archives.py --only us --us-hist-fin (Windows: pyodbc and\n"
        "the Microsoft Access ODBC driver). The database is no longer updated, so the U.S. bake reads this file\n"
        f"(through fiscal {_HIST_FIN_LAST_YEAR}; the yearly estimates after it) and needs neither (plan item 23.3)."
    )
    text = io.StringIO()
    text.write("".join(f"# {line}\n" for line in comment.splitlines()))
    writer = csv.writer(text, lineterminator="\n")
    writer.writerow(_HIST_FIN_EXTRACT_HEADER)
    for year in years:
        writer.writerow([year, *(_extract_cell(thousands[key].get(year)) for key in _HIST_FIN_EXTRACT_COLUMNS)])
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.getvalue(), encoding="utf-8")
    print(f"Wrote the historical database's extract, {len(years)} fiscal years, to {path}")


def parse_census_hist_fin_extract(text: str) -> dict[str, dict[int, float]]:
    """Return the extract's figures (``_write_census_hist_fin_extract``) by level and fiscal year, in $ thousands.

    Lines starting with ``#`` are its notes. Raises if the heading is not the
    extract's, a year is not four digits or does not follow the one before,
    a figure is not a number of at least zero, or a level has no figure, so a
    damaged file cannot shift a curve.
    """
    rows = [row for row in csv.reader(io.StringIO(text)) if row and not row[0].startswith("#")]
    if not rows or rows[0] != _HIST_FIN_EXTRACT_HEADER:
        raise RuntimeError(f"The Census historical database's extract: the heading reads {rows[:1]}, not {_HIST_FIN_EXTRACT_HEADER}; data module not modified.")
    thousands: dict[str, dict[int, float]] = {key: {} for key in _HIST_FIN_EXTRACT_COLUMNS}
    previous = 0
    for row in rows[1:]:
        if len(row) != len(_HIST_FIN_EXTRACT_HEADER) or not re.fullmatch(r"\d{4}", row[0]) or int(row[0]) <= previous:
            raise RuntimeError(f"The Census historical database's extract: the row {row} is not a fiscal year after {previous} and three figures; data module not modified.")
        previous = int(row[0])
        for key, cell in zip(_HIST_FIN_EXTRACT_COLUMNS, row[1:]):
            if not cell:
                continue
            try:
                value = float(cell)
            except ValueError:
                value = float("nan")
            if not value >= 0:  # NaN fails too
                raise RuntimeError(f"The Census historical database's extract: {cell!r} for fiscal {previous} is not a figure of at least zero; data module not modified.")
            thousands[key][previous] = value
    empty = [key for key, by_year in thousands.items() if not by_year]
    if empty:
        raise RuntimeError(f"The Census historical database's extract: no figures for {empty}; data module not modified.")
    return thousands


def _parse_census_estimates(text: str, year: int) -> dict[str, float]:
    """Return the country's total debt outstanding (dollars) at each level from one year's estimates."""
    totals = {key: 0.0 for key in _CENSUS_LEVEL_CODES}
    seen: set[tuple[str, str]] = set()
    codes = {code: key for key, code in _CENSUS_LEVEL_CODES.items()}
    for line in text.splitlines():
        if len(line) < 20 or line[0:2] != "00" or line[2] not in codes or line[4:7] not in _CENSUS_DEBT_ITEMS:
            continue
        key = codes[line[2]]
        totals[key] += int(line[8:20]) * THOUSAND
        seen.add((key, line[4:7]))
    missing = [key for key in totals if (key, "49U") not in seen]
    if missing:
        raise RuntimeError(f"Census {year} estimates: no long-term debt (49U) for {missing}")
    return totals


def census_estimates_url(year: int) -> str | None:
    """Return the URL of a fiscal year's "Individual Unit File" ZIP (2011 on), or None if the Census has not listed one.

    The ZIP's name and folder vary by year, so it is found in the listing.
    Also used by ``tools/check_sources.py`` to see whether a new year is out.
    """
    for folder in (f"{CENSUS_TABLES_URL}{year}/", f"{CENSUS_TABLES_URL}{year}/summary-tables/"):
        listing = get_if_published(folder)
        found = re.search(r'href="([^"]*Individual_Unit_[Ff]iles?\.zip)"', listing.text) if listing else None
        if found:
            return folder + found.group(1)
    return None


def census_years_listed(baked_year: int) -> list[int]:
    """The next two fiscal years after ``baked_year`` that the Census lists an estimates file for: years to bake.

    Up to four small requests (each year's folder and its summary tables).
    Used by ``tools/check_sources.py`` and by the daily job (``tools/rebake.py``),
    which bakes the U.S. again when this is not empty (plan item 23.3).
    """
    return [year for year in (baked_year + 1, baked_year + 2) if census_estimates_url(year)]


def baked_census_debt(source_path: Path | None = None) -> dict[str, list[tuple[str, float]]]:
    """``EMBEDDED_US_DEBT_BY_LEVEL`` as the module file holds it now (``ratesplot/us_archive_data.py`` unless ``source_path``).

    Read from the file, not imported, so that a bake in the same process is seen.
    """
    source_path = source_path or Path(__file__).resolve().with_name("us_archive_data.py")
    return runpy.run_path(str(source_path))["EMBEDDED_US_DEBT_BY_LEVEL"]


def _census_estimates_text(year: int) -> str | None:
    """Download one fiscal year's estimates by state and type of government; None if not published."""
    short = f"{year % 100:02d}"
    if year <= 2010:
        candidates = [f"{CENSUS_OLD_ESTIMATES_URL}{short}statetypepu.zip", f"{CENSUS_OLD_ESTIMATES_URL}{short}statetypepu.txt"]
    else:
        listed = census_estimates_url(year)
        candidates = [listed] if listed else []
    for url in candidates:
        response = get_if_published(url)
        if response is None:
            continue
        content = response.content
        if content[:2] == b"PK":
            archive = zipfile.ZipFile(io.BytesIO(content))
            names = [name for name in archive.namelist() if re.search(r"statetype\w*pu\w*\.txt$", name, re.IGNORECASE)]
            if len(names) != 1:
                raise RuntimeError(f"Census {year}: {url} holds {len(names)} state-by-type estimates files, expected 1")
            content = archive.read(names[0])
        return content.decode("latin-1")
    return None


def _census_summary_table(year: int) -> pd.DataFrame | None:
    """Download one fiscal year's summary Table 1 (state and local finances by level); None if absent.

    Needed only for the years without an estimates file (2011 is ``.xls``,
    which pandas reads with ``xlrd``; 2016 is ``.xlsx``).
    """
    for folder in (f"{CENSUS_TABLES_URL}{year}/summary-tables/", f"{CENSUS_TABLES_URL}{year}/"):
        listing = get_if_published(folder)
        found = re.search(rf'href="({year % 100:02d}slsstab1a\.xlsx?)"', listing.text) if listing else None
        if found:
            response = get_if_published(folder + found.group(1))
            if response is not None:
                return pd.read_excel(io.BytesIO(response.content), header=None)
    return None


def _parse_census_summary_table(table: pd.DataFrame, year: int) -> dict[str, float]:
    """Return the country's total debt outstanding (dollars) at each level from a summary Table 1.

    The layout shifts between years, so the table is read by its labels: the
    "Description" header, the level names under it ("State & local",
    "State", "Local"), the "amount" columns (the others are coefficients of
    variation) and the "Debt outstanding" row. The United States block comes
    first, before the states'. Amounts are $ thousands.
    """
    cells = table.astype(str).apply(lambda column: column.str.strip())
    header = [(row, column) for row, column in zip(*np.nonzero(cells.eq("Description").to_numpy()))]
    if not header:
        raise RuntimeError(f"Census {year} summary table: no Description header")
    header_row, label_column = header[0]
    levels_row, units_row = cells.iloc[header_row + 1], cells.iloc[header_row + 3]
    columns: dict[str, int] = {}
    for key, name in (("sl", "State & local"), ("p", "State"), ("m", "Local")):
        for column in range(label_column + 1, label_column + 7):
            if levels_row.iloc[column] == name and units_row.iloc[column].lower().startswith("amount"):
                columns[key] = column
                break
        else:
            raise RuntimeError(f"Census {year} summary table: no United States {name} amount column")
    debt_rows = cells.index[cells.iloc[:, label_column].str.lower().eq("debt outstanding")]
    if len(debt_rows) != 1:
        raise RuntimeError(f"Census {year} summary table: {len(debt_rows)} 'Debt outstanding' rows, expected 1")
    row = table.loc[debt_rows[0]]
    return {key: float(row.iloc[column]) * THOUSAND for key, column in columns.items()}


def bake_us_archives(source_path: Path | None = None, *, read_database: bool = False, extract_path: Path | None = None) -> None:
    """Embed the Census counts of state and of local government debt, downloading each year's estimates.

    Writes into ``ratesplot/us_archive_data.py`` unless ``source_path`` is
    given. The Federal Reserve's quarterly state-and-local debt (FRED
    SLGSDODNS) is not split by level; ``us_data`` splits it by these yearly
    shares. Every fiscal year from 1902 (annual from 1952) to the latest the
    Census has published: through 2008 from the historical database's
    extract (``US_CENSUS_HISTORY_EXTRACT``, or ``extract_path``), then each
    year's estimates. The years without an estimates file (2011, 2016) are
    read from that year's summary Table 1 instead; a year with neither is
    left out, and ``us_data`` interpolates across it. Needs ``xlrd`` for
    2011's table. ``read_database`` first downloads the historical database
    itself and writes the extract from it: that needs ``pyodbc`` with the
    Microsoft Access ODBC driver (Windows).
    """
    source_path = source_path or Path(__file__).resolve().with_name("us_archive_data.py")
    extract_path = extract_path or US_CENSUS_HISTORY_EXTRACT

    if read_database:
        print("Downloading the Census historical government finance database …")
        content = canadian_get(CENSUS_HIST_FIN_URL).content
        archive = zipfile.ZipFile(io.BytesIO(content))
        with tempfile.TemporaryDirectory() as folder:
            database = _read_census_hist_fin(Path(archive.extract("Hist_Fin.mdb", folder)))
        _census_history_levels(database, "Census historical database")  # checked before it is written
        _write_census_hist_fin_extract(database, content, extract_path)
    print(f"Reading the Census historical database's extract, {extract_path.name} …")
    history = _census_history_levels(
        parse_census_hist_fin_extract(extract_path.read_text(encoding="utf-8")), "Census historical database's extract"
    )
    levels = {key: series.loc[series.index <= _HIST_FIN_LAST_YEAR] for key, series in history.items()}

    later: dict[int, dict[str, float]] = {}
    from_summary_tables: list[int] = []
    unpublished: list[int] = []
    for year in range(_HIST_FIN_LAST_YEAR + 1, dt.date.today().year + 1):
        print(f"Downloading the Census estimates for fiscal {year} …")
        text = _census_estimates_text(year)
        if text is not None:
            later[year] = _parse_census_estimates(text, year)
            continue
        table = _census_summary_table(year)
        if table is not None:
            later[year] = _parse_census_summary_table(table, year)
            from_summary_tables.append(year)
        else:
            unpublished.append(year)
    if not later:
        raise RuntimeError("No Census estimates after 2008 were found; data module not modified.")
    for key in levels:
        levels[key] = pd.concat([levels[key], pd.Series({year: totals[key] for year, totals in later.items()})])
    _check_levels_add_up(levels, "Census estimates")

    frames = {
        key: pd.DataFrame(
            {"value": levels[key].to_numpy()},
            index=pd.DatetimeIndex([_census_fiscal_year_end(year) for year in levels[key].index], name=DATE_COLUMN),
        )
        for key in ("p", "m")
    }
    first, last = min(levels["p"].index), max(levels["p"].index)
    missing = [year for year in unpublished if year < last]
    block = (
        f"{US_ARCHIVE_BEGIN_MARKER}\n"
        f"# Generated from Census Bureau files on {dt.date.today():%Y-%m-%d}.\n"
        f"# Historical observations in the source's own terms; us_data applies them\n"
        f"# to the Federal Reserve's quarterly state-and-local debt at run time.\n\n"
        + _embedded_level_dict(
            "EMBEDDED_US_DEBT_BY_LEVEL",
            f"State (\"p\") and local (\"m\") governments' total debt outstanding at the end of\n"
            f"each fiscal year (stamped 30 June), dollars, {first}-{last}. Census Bureau: the\n"
            f"historical database of national totals, item {_HIST_FIN_TOTAL_DEBT}, through {_HIST_FIN_LAST_YEAR}\n"
            f"(selected years before 1952):\n{CENSUS_HIST_FIN_URL}\n"
            f"then each year's estimates by state and type of government, items\n"
            f"{' + '.join(_CENSUS_DEBT_ITEMS)} for the whole country:\n{CENSUS_OLD_ESTIMATES_URL}\n{CENSUS_TABLES_URL}"
            + (
                f"\n(fiscal {', '.join(map(str, from_summary_tables))}: the summary Table 1, \"Debt outstanding\")"
                if from_summary_tables
                else ""
            )
            + (f"\nNo figures for fiscal {', '.join(map(str, missing))}." if missing else ""),
            frames,
            "value",
        )
        + f"{US_ARCHIVE_END_MARKER}"
    )
    _replace_generated_block(source_path, US_ARCHIVE_BEGIN_MARKER, US_ARCHIVE_END_MARKER, block)

    print(f"Embedded Census state and local debt into {source_path}")
    share = levels["p"] / (levels["p"] + levels["m"])
    for key, name in (("p", "State"), ("m", "Local")):
        print(f"  {name + ' debt:':32} {len(levels[key]):4,} years, {first} to {last}")
    print(f"  State share of the two:          {share.iloc[0]:.1%} in {first}, {share.loc[1966]:.1%} in 1966, {share.iloc[-1]:.1%} in {last}")
    if from_summary_tables:
        print(f"  From the summary tables:         fiscal {', '.join(map(str, from_summary_tables))}")
    if unpublished:
        print(f"  Not published:                   fiscal {', '.join(map(str, unpublished))}")


# ---------------------------------------------------------------------------
# The UK: the Bank of England's "A millennium of macroeconomic data" (batch 3)
# ---------------------------------------------------------------------------
# Version 3.1, 109 sheets, last modified 2024-09-26: no longer updated, so it
# is baked whole. Each column read is located by its sheet, its 1-based
# column and its first data row, as measured from the laptop on 2026-10-06
# (tools/uk_fixtures/README.md, section 4), and checked: the date its first
# value describes and its number of values must be those measured, the
# dates must run forward (not month by month: the 20-year has no values for
# May-July 2007) and the values lie in a plausible range. A difference
# means the workbook is laid out otherwise, and nothing is written.
#
# A row's period is read from its first two cells (columns A and B), which
# hold, by sheet: "1690/91" and "End September" (a financial year and the
# day it ends), "1700" (a year), "1753" and "Aug" (a month; a row whose
# year cell is blank takes the year of the row before, moving on at
# January), a date (a day), or a month's last day (M14's months: read as
# the month, batch 18.4). Written against the extract saved from the
# laptop, then run on the full workbook (on the laptop 2026-10-06; on
# Buddug 2026-10-23, batch 18.4).

_MONTHS = {name.lower(): number for number, name in enumerate(calendar.month_abbr) if name}


@dataclass(frozen=True)
class _MillenniumColumn:
    """One column of the millennium workbook, where it is and what it must hold."""

    sheet: str  # the code the sheet's name begins with: "A29" for "A29. The National Debt"
    column: int  # 1-based
    first_row: int  # 1-based, its first value's row
    # How columns A and B write the date: "fy" a financial year, "year" (dated
    # 31 December), "midyear" (a year's mid-year estimate, dated 30 June),
    # "month" (dated its first day) or "day".
    period: str
    first: str  # the date its first value describes, as dated here (checked)
    count: int  # how many dated values it holds (checked)
    plausible: tuple[float, float]  # every value lies in this range, in the source's unit
    header: str  # what the column is, for the data module's comment
    # Keep only the values that differ from the one before (the days a rate
    # changed): D1 writes Bank Rate on every day, 67,518 rows (Terry's bake,
    # 2026-10-06), of which 821 are changes. ``count`` counts those kept.
    changes_only: bool = False


_UK_MILLENNIUM = {
    "debt": _MillenniumColumn(
        "A29", 36, 9, "fy", "1691-09-30", 327, (0.5, 5e6),
        "A29 col 36: spliced consolidated UK national debt incl. terminable annuities "
        "(PSND ex public sector banks from 2007/8), £m, end of each financial year",
    ),
    "gdp": _MillenniumColumn(
        "A9", 35, 18, "year", "1700-12-31", 317, (10.0, 1e7),
        "A9 col 35: composite estimate of UK nominal GDP at market prices, £m, calendar years",
    ),
    "population_gb": _MillenniumColumn(
        "A18", 2, 627, "midyear", "1707-06-30", 95, (1_000.0, 100_000.0),
        "A18 col 2: population of Great Britain, thousands, 1707-1801",
    ),
    "population_uk_ireland": _MillenniumColumn(
        "A18", 3, 721, "midyear", "1801-06-30", 122, (1_000.0, 100_000.0),
        "A18 col 3: population of the UK of Great Britain and Ireland, thousands, 1801-1922",
    ),
    "population_uk": _MillenniumColumn(
        "A18", 4, 842, "midyear", "1922-06-30", 95, (1_000.0, 100_000.0),
        "A18 col 4: population of the UK of Great Britain and Northern Ireland, thousands, 1922-2016",
    ),
    "10y": _MillenniumColumn(
        "M10", 31, 2191, "month", "1935-01-01", 987, (0.0, 25.0),
        "M10 col 31: spliced 10-year gilt yield, monthly average, percent",
    ),
    "20y": _MillenniumColumn(
        "M10", 24, 2527, "month", "1963-01-01", 573, (0.0, 25.0),
        "M10 col 24: 20-year gilt redemption yield, monthly average, percent",
    ),
    "bank_rate": _MillenniumColumn(
        "D1", 3, 9, "day", "1833-01-01", 821, (0.0, 20.0),
        "D1 col 3: Bank Rate (1833-1972), Minimum Lending Rate (1972-81) and their successors, "
        "percent, on each day it changed",
        changes_only=True,
    ),
    "mortgage": _MillenniumColumn(
        "M12", 17, 135, "month", "1939-09-01", 931, (0.0, 25.0),
        "M12 col 17: spliced variable mortgage rate, monthly, percent",
    ),
    # The consumer price index before the ONS's 12-month rate begins (batch
    # 13.1, --inflation; Terry chose the spliced index from 1914, 2026-11-03).
    # Measured that day: every month 1914-07 to 2017-03; equal to column 18,
    # the ONS's CPI estimates, in every month from 1949-01, its cost-of-living
    # index before; its 12-month rise within 0.28 of the ONS's D7G7 in each of
    # the 339 months both have (1989-01 to 2017-03).
    "cpi": _MillenniumColumn(
        "M6", 19, 1503, "month", "1914-07-01", 1233, (1.0, 200.0),
        "M6 col 19: spliced monthly consumer price index, 2015=100 (the ONS's CPI from 1949, "
        "the cost-of-living index before)",
    ),
    # The exchange rates ``fx`` reads before FRED's begin (batch 18.4;
    # measured 2026-10-23: M15 every month 1791-01 to 2017-01, within 0.3 % of
    # FRED's DEXUSUK averaged by month over 1971-2017, median 0.002 %; M14's
    # Canadian dollar every month 1963-01 to 2017-03, its mark 1963-01 to
    # 1998-12, each month dated by its last day).
    "usd_per_gbp": _MillenniumColumn(
        "M15", 3, 7, "month", "1791-01-01", 2713, (1.0, 15.0),
        "M15 col 3: U.S. dollars per pound, monthly (Craighead 2010, Federal Reserve Board and ONS)",
    ),
    "cad_per_gbp": _MillenniumColumn(
        "M14", 2, 7, "month", "1963-01-01", 651, (1.0, 5.0),
        "M14 col 2: Canadian dollars per pound, monthly average",
    ),
    "dem_per_gbp": _MillenniumColumn(
        "M14", 7, 7, "month", "1963-01-01", 432, (2.0, 15.0),
        "M14 col 7: Deutsche marks per pound, monthly average",
    ),
}
# Population: each part covers the years up to the next part's first.
_UK_POPULATION_PARTS = (("population_gb", 1801), ("population_uk_ireland", 1922), ("population_uk", 9999))
_FY_PERIOD = re.compile(r"^(\d{4})/(\d{2})\s+(.+)$")
_FY_END_DAY = re.compile(r"^(?:(\d{1,2})(?:st|nd|rd|th)?|end)\s+([a-z]+)$")


def _cell_text(value: object) -> str:
    """A period cell as text: "" when empty, a whole number without ".0"."""
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def _millennium_date(kind: str, cells: tuple[object, object], previous: pd.Timestamp | None) -> pd.Timestamp | None:
    """Return the date a row's period cells describe, or None when they name no period; raise on one not understood."""
    first, second = cells
    if kind == "day" and isinstance(first, (dt.datetime, dt.date)):
        return pd.Timestamp(first).normalize()
    if kind == "month" and isinstance(first, (dt.datetime, dt.date)):
        # M14 dates each month by its last day ("1963-01-31"): the month.
        return pd.Timestamp(year=first.year, month=first.month, day=1)
    a, b = _cell_text(first), _cell_text(second)
    text = " ".join(part for part in (a, b) if part)
    if not text:
        return None
    if kind == "day":
        return pd.Timestamp(dt.datetime.strptime(text.split()[0], "%d/%m/%Y"))
    if kind in ("year", "midyear"):
        match = re.match(r"^(\d{4})\b", text)
        if not match:
            raise ValueError(f"not a year: {text!r}")
        return pd.Timestamp(year=int(match.group(1)), month=12 if kind == "year" else 6, day=31 if kind == "year" else 30)
    if kind == "month":
        match = re.match(r"^(?:(\d{4})\s+)?([A-Za-z]{3})", text)
        if not match or match.group(2).lower() not in _MONTHS:
            raise ValueError(f"not a month: {text!r}")
        month = _MONTHS[match.group(2).lower()]
        if match.group(1):
            year = int(match.group(1))
        elif previous is not None:
            year = previous.year + (1 if month <= previous.month else 0)
        else:
            raise ValueError(f"a month without a year, first in its column: {text!r}")
        return pd.Timestamp(year=year, month=month, day=1)
    match = _FY_PERIOD.match(text)
    if not match:
        raise ValueError(f"not a financial year: {text!r}")
    start, end_digits, ending = int(match.group(1)), int(match.group(2)), match.group(3).strip().lower()
    if (start + 1) % 100 != end_digits:
        raise ValueError(f"a financial year whose years do not follow: {text!r}")
    day_month = _FY_END_DAY.match(ending)
    if not day_month or day_month.group(2)[:3] not in _MONTHS:
        raise ValueError(f"a financial year's end not understood: {text!r}")
    month = _MONTHS[day_month.group(2)[:3]]
    day = int(day_month.group(1)) if day_month.group(1) else calendar.monthrange(start + 1, month)[1]
    return pd.Timestamp(year=start + 1, month=month, day=day)


def _extract_millennium_column(workbook, name: str, spec: _MillenniumColumn) -> pd.Series:
    """Return one column's values, dated (see the section's comment); raise RuntimeError on anything unexpected."""
    sheets = [sheet for sheet in workbook.sheetnames if sheet.split(".")[0].strip() == spec.sheet]
    if len(sheets) != 1:
        raise RuntimeError(f"millennium {name}: expected one sheet {spec.sheet}, found {sheets}; data module not modified.")
    dates: list[pd.Timestamp] = []
    values: list[float] = []
    undated: list[int] = []
    last_dated_row = 0
    previous: pd.Timestamp | None = None
    rows = workbook[sheets[0]].iter_rows(min_row=spec.first_row, values_only=True)
    for row_number, row in enumerate(rows, start=spec.first_row):
        cells = (row + (None,) * spec.column)[: max(spec.column, 2)]
        value = cells[spec.column - 1]
        try:
            date = _millennium_date(spec.period, (cells[0], cells[1]), previous)
        except ValueError as exc:
            raise RuntimeError(f"millennium {name}, row {row_number}: {exc}; data module not modified.") from None
        if date is not None:
            previous = date
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            continue  # blank, or a note in the column
        if date is None:
            undated.append(row_number)
            continue
        dates.append(date)
        values.append(float(value))
        last_dated_row = row_number
    series = pd.Series(values, index=pd.DatetimeIndex(dates, name=DATE_COLUMN), dtype=float)
    if spec.changes_only:
        series = series[series.ne(series.shift())]
    problems = []
    if series.empty or series.index[0] != pd.Timestamp(spec.first):
        problems.append(f"its first value is dated {series.index[0].date() if len(series) else None}, not {spec.first}")
    if len(series) != spec.count:
        problems.append(f"it holds {len(series)} dated values, not {spec.count}")
    if not series.index.is_monotonic_increasing or series.index.duplicated().any():
        problems.append("its dates do not run forward")
    low, high = spec.plausible
    outside = series[(series < low) | (series > high)]
    if len(outside):
        problems.append(f"{len(outside)} values outside {low:g}-{high:g} (first {outside.index[0].date()}: {outside.iloc[0]:g})")
    # A value with no period is allowed only after the last dated one: M10's
    # columns hold one more value in a row with no period (README, section 4).
    if len(undated) > 1 or any(row < last_dated_row for row in undated):
        problems.append(f"values without a period in rows {undated[:5]}")
    if problems:
        raise RuntimeError(f"millennium {name} ({spec.header}): {'; '.join(problems)}; data module not modified.")
    return series


def _uk_population(columns: dict[str, pd.Series]) -> pd.Series:
    """Join the three political areas' populations: each part until the next begins (Great Britain to 1800, ...)."""
    parts = []
    start = 0
    for name, until in _UK_POPULATION_PARTS:
        part = columns[name]
        parts.append(part.loc[(part.index.year >= start) & (part.index.year < until)])
        start = until
    return pd.concat(parts)


def bake_uk_archives(source_path: Path | None = None, workbook_path: Path | None = None) -> None:
    """Extract the UK history from "A millennium of macroeconomic data" and embed it into ``ratesplot/uk_archive_data.py``.

    ``workbook_path`` reads a copy already on disk instead of downloading
    the 27.5 MB workbook. Needs ``openpyxl`` (only this bake does).
    """
    import openpyxl  # the bake's own dependency; the program does not need it

    source_path = source_path or Path(__file__).resolve().with_name("uk_archive_data.py")
    if workbook_path is None:
        print("Downloading the Bank of England's millennium dataset (27.5 MB) …")
        content = uk_get(UK_MILLENNIUM_URL).content
        source_name = UK_MILLENNIUM_URL
    else:
        content = Path(workbook_path).read_bytes()
        source_name = Path(workbook_path).name
    workbook = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    try:
        columns = {name: _extract_millennium_column(workbook, name, spec) for name, spec in _UK_MILLENNIUM.items()}
    finally:
        workbook.close()

    def frame(series: pd.Series, multiplier: float = 1.0) -> pd.DataFrame:
        return (series * multiplier).rename("value").to_frame()

    specs = _UK_MILLENNIUM
    lists = (
        ("EMBEDDED_UK_DEBT_HISTORY", f"Debt in pounds, dated by the end of each financial year.\n{specs['debt'].header}",
         frame(columns["debt"], MILLION)),
        ("EMBEDDED_UK_GDP_HISTORY", f"GDP in pounds, dated 31 December.\n{specs['gdp'].header}", frame(columns["gdp"], MILLION)),
        ("EMBEDDED_UK_POPULATION_HISTORY",
         "Population in persons, dated 30 June: Great Britain to 1800, with all of Ireland\n1801-1921, "
         "with Northern Ireland only from 1922.\n"
         + "\n".join(specs[name].header for name, _until in _UK_POPULATION_PARTS),
         frame(_uk_population(columns), THOUSAND)),
        ("EMBEDDED_UK_10Y_HISTORY", f"Dated by the first day of the month averaged.\n{specs['10y'].header}", frame(columns["10y"])),
        ("EMBEDDED_UK_20Y_HISTORY", f"Dated by the first day of the month averaged.\n{specs['20y'].header}", frame(columns["20y"])),
        ("EMBEDDED_UK_BANK_RATE_HISTORY", f"Each value holds from its date until the next.\n{specs['bank_rate'].header}",
         frame(columns["bank_rate"])),
        ("EMBEDDED_UK_MORTGAGE_HISTORY", f"Dated by the first day of the month.\n{specs['mortgage'].header}",
         frame(columns["mortgage"])),
        ("EMBEDDED_UK_CPI_HISTORY", f"Dated by the first day of the month.\n{specs['cpi'].header}", frame(columns["cpi"])),
        ("EMBEDDED_UK_USD_PER_GBP_HISTORY", f"Dated by the first day of the month.\n{specs['usd_per_gbp'].header}",
         frame(columns["usd_per_gbp"])),
        ("EMBEDDED_UK_CAD_PER_GBP_HISTORY", f"Dated by the first day of the month averaged.\n{specs['cad_per_gbp'].header}",
         frame(columns["cad_per_gbp"])),
        ("EMBEDDED_UK_DEM_PER_GBP_HISTORY", f"Dated by the first day of the month averaged.\n{specs['dem_per_gbp'].header}",
         frame(columns["dem_per_gbp"])),
    )
    block = (
        f"{UK_ARCHIVE_BEGIN_MARKER}\n"
        f"# Generated on {dt.date.today():%Y-%m-%d} from the Bank of England's \"A millennium of\n"
        f"# macroeconomic data for the UK\" (version 3.1), read from:\n# {source_name}\n"
        f"# Historical observations in the source's own terms; uk_data and rates join\n"
        f"# them to the live series at run time.\n\n"
        + "\n".join(
            _embedded_list(name, "\n".join(textwrap.fill(line, 86) for line in comment.splitlines()), data, "value")
            for name, comment, data in lists
        )
        + f"{UK_ARCHIVE_END_MARKER}"
    )
    _replace_generated_block(source_path, UK_ARCHIVE_BEGIN_MARKER, UK_ARCHIVE_END_MARKER, block)

    print(f"Embedded the millennium dataset's UK history into {source_path}")
    for name, _comment, data in lists:
        print(f"  {name:32} {len(data):5,} values, {data.index[0]:%Y-%m-%d} to {data.index[-1]:%Y-%m-%d}")


# ---------------------------------------------------------------------------
# Germany (batch 4)
# ---------------------------------------------------------------------------

# The Bundesbank's former database (BBK01): the monthly average yield on
# public debt securities outstanding, from 1956 (frozen at 2020-04).
DE_PUBLIC_DEBT_YIELD_SERIES = "BBK01.WU0004"
# The Bundesbank's discount rate (batch 9.6), 1948-07 to 1998-12, Germany's
# official rate before the ECB's: its database (flow BBIN1, "Central bank
# rates") holds it as end-of-month values only, but the download's comments
# give the day each change took effect ("Comment on 1995-03: From 31 March
# 4.00%"). Measured 2026-10-21: 94 comments, one in each month whose value
# changed and in the first. Terminated, so baked. (The Lombard rate, BBKLOM,
# is not: its month-end values hold the special Lombard rate in 1973-74 and
# 1981-82, and one month has two changes; ``parse_bundesbank_change_days``
# refuses it.)
DE_DISCOUNT_RATE_SERIES = ("BBIN1", "M.DE.BBK.BBKDIS.DEM.ME")
_CHANGE_COMMENT = re.compile(
    r"^Comment on (\d{4})-(\d{2}): From (\d{1,2}) ([A-Za-z]+)(?: (\d{4}))?(?: to \d{1,2} [A-Za-z]+ \d{4})? (\d+(?:\.\d+)?)%$"
)


def parse_bundesbank_change_days(text: str) -> pd.Series:
    """Return a Bundesbank rate's changes, dated by the day each took effect, from a download's comments.

    Each comment, "Comment on 1995-03: From 31 March 4.00%" (the last "From
    19 April 1996 to 31 December 1998 2.50%"), gives a day and the rate from
    it. Checked against the download's own end-of-month values, else it
    raises: one comment for each month whose value differs from the month
    before's (and for the first), each day in its comment's month, the days
    ascending, and every month's end-of-month value the rate then in effect.
    """
    month_end = parse_bundesbank_csv(text)
    rows = list(csv.reader(io.StringIO(text.lstrip("﻿"))))
    comments = [row[1].strip() for row in rows if len(row) > 1 and not row[0].strip() and row[1].strip().startswith("Comment on ")]
    changes: dict[pd.Timestamp, float] = {}
    for comment in comments:
        match = _CHANGE_COMMENT.match(comment)
        if match is None:
            raise ValueError(f"{month_end.name}: a comment that is not one change: {comment!r}")
        year, month, day, month_name, its_year, rate = match.groups()
        when = pd.Timestamp(dt.datetime.strptime(f"{day} {month_name} {its_year or year}", "%d %B %Y"))
        if (when.year, when.month) != (int(year), int(month)):
            raise ValueError(f"{month_end.name}: {comment!r} names a day outside its month")
        changes[when] = float(rate)
    dates = list(changes)
    if not dates or dates != sorted(dates):
        raise ValueError(f"{month_end.name}: the changes are missing or out of order")
    days = pd.Series(changes, dtype=float).rename(month_end.name)
    by_month = month_end.set_axis(month_end.index.to_period("M"))
    changed = [period for position, period in enumerate(by_month.index) if position == 0 or by_month.iloc[position] != by_month.iloc[position - 1]]
    if changed != [day.to_period("M") for day in days.index]:
        raise ValueError(f"{month_end.name}: the months that changed and the months with a change differ")
    in_effect = days.reindex(by_month.index.end_time.normalize(), method="ffill")
    if not (in_effect.to_numpy() == by_month.to_numpy()).all():
        raise ValueError(f"{month_end.name}: a month's end-of-month value is not the rate its comments put in effect")
    return days


def _bundesbank_text(series: tuple[str, str], saved: Path | None) -> tuple[str, str]:
    """Return ``(the download's text, where it was read from)``: from the Bundesbank, or the copy ``saved``."""
    flow, key = series
    url = f"{BUNDESBANK_SERIES_URL.format(flow=flow, key=key)}?format=csv&lang=en"
    if saved is None:
        print(f"Downloading the Bundesbank's {flow}.{key} …")
        return de_get(BUNDESBANK_SERIES_URL.format(flow=flow, key=key), {"format": "csv", "lang": "en"}).text, url
    return Path(saved).read_text(encoding="utf-8-sig"), f"{Path(saved).name} (saved from {url})"


# West Germany's consumer prices (batch 16). The Federal Statistical Office's
# "Verbraucherpreisindizes für Deutschland, Lange Reihen ab 1948", its last
# edition (December 2022; measured 2026-11-04): sheet "Monate", a row per month
# from 1948-01, a column per index, all 1995 = 100, to a tenth, "-" where an
# index has no value. Terminated, so baked. West Germany's two indexes read:
# all private households, 1962-01 to 1999-12, and before it, as the Bundesbank's
# own long series joins them, four-person households of workers and employees on
# a middle income, 1948-06 to 1999-12. Each kept to the month it is joined at:
# the first of the next index, which ``de_data.with_west_germany`` scales it to.
DE_WEST_CPI_SHEET = "Monate"
_DE_WEST_CPI_COLUMNS = {
    "all_households": (4, "Alle privaten Haushalte", pd.Timestamp("1962-01-01"), pd.Timestamp("1991-01-01")),
    "four_person": (6, "4-Personen-Haushalte von Arbeitern und Angestellten mit mittlerem Einkommen", pd.Timestamp("1948-06-01"), pd.Timestamp("1962-01-01")),
}
_GERMAN_MONTHS = {
    name: number
    for number, name in enumerate(("Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"), 1)
}


def _workbook_heading(cell: object) -> str:
    """Return a heading of the workbook as one line, its words broken at line ends put together."""
    return " ".join(str(cell if cell is not None else "").replace("-\n", "").split())


def parse_west_german_prices(workbook) -> dict[str, pd.Series]:
    """Return West Germany's two consumer price indexes from the long series' workbook, each month dated by its first day, 1995 = 100.

    Keyed as ``_DE_WEST_CPI_COLUMNS``, each to the month it is joined at.
    Raises if a heading has moved, an index begins elsewhere than measured or
    a month is missing, so a changed table cannot shift a curve.
    """
    rows = list(workbook[DE_WEST_CPI_SHEET].iter_rows(values_only=True))
    found: dict[str, pd.Series] = {}
    for name, (column, title, first, last) in _DE_WEST_CPI_COLUMNS.items():
        headings = [_workbook_heading(rows[0][4]), _workbook_heading(rows[1][4]), _workbook_heading(rows[2][column]), _workbook_heading(rows[3][4])]
        if headings != ["Früheres Bundesgebiet", "Preisindex für die Lebenshaltung", title, "1995 = 100"]:
            raise RuntimeError(f"West German prices, {name}: the headings are now {headings}; data module not modified.")
        year = None
        values: dict[pd.Timestamp, float] = {}
        for row in rows[4:]:
            label = str(row[0] if row[0] is not None else "").strip()
            year = int(label) if re.fullmatch(r"\d{4}", label) else year
            month = _GERMAN_MONTHS.get(str(row[1] if row[1] is not None else "").strip())
            if year is not None and month is not None and isinstance(row[column], (int, float)):
                values[pd.Timestamp(year, month, 1)] = float(row[column])
        series = pd.Series(values, dtype=float).sort_index()
        if series.empty or series.index[0] != first or not series.index.equals(pd.date_range(first, series.index[-1], freq="MS")) or series.index[-1] < last:
            raise RuntimeError(f"West German prices, {name}: not every month from {first:%Y-%m} to {last:%Y-%m}; data module not modified.")
        found[name] = series.loc[:last]
    return found


# www.destatis.de's robots.txt asks for 30 s between requests (measured 2026-11-04),
# and a bake asking for everything makes three.
_DESTATIS_CRAWL_DELAY_SECONDS = 30
_destatis_last_request: float | None = None


def _destatis_content(url: str) -> bytes:
    """Return what the Federal Statistical Office serves at ``url``, its robots.txt's delay kept since the last request of this bake."""
    global _destatis_last_request
    if _destatis_last_request is not None:
        time.sleep(max(0.0, _destatis_last_request + _DESTATIS_CRAWL_DELAY_SECONDS - time.monotonic()))
    content = de_get(url).content
    _destatis_last_request = time.monotonic()
    return content


def _west_german_prices(saved: Path | None) -> tuple[dict[str, pd.Series], str]:
    """Return ``(West Germany's two indexes, where they were read from)``: from the Federal Statistical Office, or the copy ``saved``."""
    import openpyxl  # the bake's own dependency, as the UK's: the program does not need it for this

    if saved is None:
        print("Downloading the Federal Statistical Office's long series of consumer prices …")
        content, source_name = _destatis_content(DESTATIS_CPI_LONG_SERIES_URL), DESTATIS_CPI_LONG_SERIES_URL
    else:
        content, source_name = Path(saved).read_bytes(), f"{Path(saved).name} (saved from {DESTATIS_CPI_LONG_SERIES_URL})"
    workbook = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    try:
        return parse_west_german_prices(workbook), source_name
    finally:
        workbook.close()


# West Germany's population before Eurostat's counts begin at 1960-01-01 (batch
# 16). The Bundesbank's "Lange Zeitreihen" of 2020-09-01, part V table 1, page 29
# of the PDF: annual averages in thousands, "49.989" meaning 49,989 thousand, a
# year to a row from 1950 to 2019, West Germany to 1991 and all of Germany from
# 1992. Terminated, so baked. pdftotext -layout shifts the rows against the year
# labels, so a value's year is its place in the column; the first figure for all
# of Germany falling at 1992, as the table's note says, proves the places.
# Measured 2026-11-04: on the whole territory throughout, the Saarland and West
# Berlin included, with no step at 1960 (batch16.md).
_DE_LONG_SERIES_POPULATION_PAGE = 29
_DE_LONG_SERIES_POPULATION_YEARS = (1950, 2019)
_DE_LONG_SERIES_FIRST_UNIFIED_YEAR = 1992
_DE_WEST_POPULATION_LAST_YEAR = 1959
# Its last years for West Germany alone, which West Germany's GDP is divided by while
# the population drawn has reached all of Germany's (``de_data.west_german_gdp_population``).
_DE_WEST_POPULATION_AT_UNIFICATION_YEARS = (1989, 1990, 1991)
_DE_LONG_SERIES_POPULATION_HEADINGS = (
    "1. Bevölkerung und Arbeitsmarkt",
    "Jahresdurchschnitte",
    "Anzahl in Tsd",
    "Bis 1991 Westdeutschland, ab 1992 Deutschland",
)
# A row of the table: a year's label or none, the population, then the labour force.
_DE_LONG_SERIES_POPULATION_ROW = re.compile(r"^\s*(?:\d{4}\s+)?(\d\d\.\d{3})\s+\d\d\.\d{3}\s")


def parse_long_series_population(text: str) -> pd.Series:
    """Return the long series' population column in thousands, each year's annual average dated by its 1 July, from the page's text.

    Raises if a heading has moved, a row is missing or added, or all of Germany
    does not begin where the table says, so a changed table cannot shift a curve.
    """
    flat = " ".join(text.split())
    missing = [heading for heading in _DE_LONG_SERIES_POPULATION_HEADINGS if heading not in flat]
    if missing:
        raise RuntimeError(f"the Bundesbank's long series: {missing} not found on the page; data module not modified.")
    values = [float(found.group(1).replace(".", "")) for found in map(_DE_LONG_SERIES_POPULATION_ROW.match, text.splitlines()) if found]
    first, last = _DE_LONG_SERIES_POPULATION_YEARS
    if len(values) != last - first + 1:
        raise RuntimeError(f"the Bundesbank's long series: {len(values)} years of population, not {last - first + 1}; data module not modified.")
    population = pd.Series(values, index=pd.DatetimeIndex([pd.Timestamp(year, 7, 1) for year in range(first, last + 1)], name=DATE_COLUMN), dtype=float)
    # Unification, 17 million in one year, is the one rise of that size.
    unified = population.index[population.diff() > 10_000]
    if len(unified) != 1 or unified[0].year != _DE_LONG_SERIES_FIRST_UNIFIED_YEAR:
        raise RuntimeError(f"the Bundesbank's long series: all of Germany begins at {list(unified)}, not {_DE_LONG_SERIES_FIRST_UNIFIED_YEAR}; data module not modified.")
    return population


def _west_german_population(saved: Path | None) -> tuple[pd.Series, pd.Series, str]:
    """Return ``(West Germany's population 1950 to 1959, and at unification, where it was read from)``: from the Bundesbank's PDF, through pdftotext, or the page's text ``saved``."""
    if saved is not None:
        text = Path(saved).read_text(encoding="utf-8")
        source_name = f"{Path(saved).name} (page {_DE_LONG_SERIES_POPULATION_PAGE}, by pdftotext -layout, of {BUNDESBANK_LONG_SERIES_PDF_URL})"
    else:
        reader = shutil.which("pdftotext")
        if reader is None:
            raise RuntimeError("the Bundesbank's long series is a PDF, and pdftotext is not installed: give the page's text (tools/de_fixtures); data module not modified.")
        print("Downloading the Bundesbank's long series …")
        with tempfile.TemporaryDirectory() as folder:
            pdf = Path(folder) / "lange_zeitreihen.pdf"
            pdf.write_bytes(de_get(BUNDESBANK_LONG_SERIES_PDF_URL).content)
            page = str(_DE_LONG_SERIES_POPULATION_PAGE)
            text = subprocess.run([reader, "-layout", "-enc", "UTF-8", "-f", page, "-l", page, str(pdf), "-"], capture_output=True, check=True).stdout.decode("utf-8")
        source_name = BUNDESBANK_LONG_SERIES_PDF_URL
    population = parse_long_series_population(text)
    at_unification = population.loc[population.index.year.isin(_DE_WEST_POPULATION_AT_UNIFICATION_YEARS)]
    return population.loc[population.index.year <= _DE_WEST_POPULATION_LAST_YEAR], at_unification, source_name


# Germany's mortgage rates before the ECB's reported ones begin (batch 16). The
# Bundesbank's older lending rate statistics, flow BBIB1, terminated: the effective
# rate on new mortgages secured by residential property with the rate fixed for 5
# and for 10 years, an average of what the banks reported in the two middle weeks
# of each month, 1982-06 to 2003-06, 253 months (measured 2026-11-04), so baked.
# The banks of the new Länder from 1991-01. Kept whole; ``rates`` chooses where they
# join the ECB's (``rates.DE_MORTGAGE_JOIN``). Each name's series, in percent a year:
DE_MORTGAGE_HISTORY_SERIES = {
    "EMBEDDED_DE_MORTGAGE_5Y_HISTORY": ("BBIB1", "M.DE.B.S.DNB.HYP.F05J.A.E1.11A"),
    "EMBEDDED_DE_MORTGAGE_10Y_HISTORY": ("BBIB1", "M.DE.B.S.DNB.HYP.F10J.A.E1.11A"),
}
_DE_MORTGAGE_YEARS = {"EMBEDDED_DE_MORTGAGE_5Y_HISTORY": 5, "EMBEDDED_DE_MORTGAGE_10Y_HISTORY": 10}
_DE_MORTGAGE_HISTORY_MONTHS = pd.date_range("1982-06-01", "2003-06-01", freq="MS")


def parse_german_mortgage_history(text: str, series: tuple[str, str]) -> pd.Series:
    """Return one of BBIB1's mortgage rates from its download, each month dated by its first day.

    Raises if the answer is another series, or holds other months than those
    measured, so a changed series cannot shift a curve.
    """
    values = parse_bundesbank_csv(text)
    if values.name != ".".join(series):
        raise RuntimeError(f"expected {'.'.join(series)}, read {values.name}; data module not modified.")
    monthly = values.set_axis(pd.DatetimeIndex(values.index.to_period("M").start_time, name=DATE_COLUMN))
    if not monthly.index.equals(_DE_MORTGAGE_HISTORY_MONTHS):
        raise RuntimeError(f"{values.name}: {len(monthly)} months, {monthly.index[0]:%Y-%m} to {monthly.index[-1]:%Y-%m}, not every month as measured; data module not modified.")
    return monthly


# West Germany's GDP before Eurostat's unified sums begin (batch 16). The Federal
# Statistical Office's table 81000-117, in the long form of its "Statistischer
# Bericht" on the national accounts, each row naming its territory and span, in
# billions of euros at 1.95583 and in euros per person: 1950 to 1960 without West
# Berlin and the Saarland, 1960 to 1970 the whole former territory, 1970 to 1991
# after the revision of 2005. West Germany's own figures stop at 1991, so baked.
# Kept here: the narrow years to 1959 and what they were per person, and the whole
# territory on the old basis to 1970, whose last figure is only for the ratio to the
# revised one (``de_data.west_german_gdp``). A territory is read by its name, so a
# table that moved one would be refused. Each name: its territory, its span's label,
# the measure and unit, the years kept.
DE_WEST_GDP_SHEET = "csv-81000-117"
_DE_WEST_GDP_HEADING = ("Statistik", "Gebiet1", "Gebiet2", "Merkmal1", "Merkmal2", "Masseinheit", "Jahr", "Wert")
_DE_WEST_GDP_MEASURE = "Bruttoinlandsprodukt"
_DE_WEST_GDP_TOTAL = ("in jeweiligen Preisen", "Mrd. EUR")
_DE_WEST_GDP_EACH = ("in jeweiligen Preisen je Einwohner", "EUR")
_DE_WEST_GDP_NARROW_TERRITORY = ("Früheres Bundesgebiet (ohne Berlin-West und Saarland)", "1950-1960")
_DE_WEST_GDP_TABLES = {
    "narrow": (*_DE_WEST_GDP_NARROW_TERRITORY, _DE_WEST_GDP_TOTAL, 1950, 1959),
    "per_person": (*_DE_WEST_GDP_NARROW_TERRITORY, _DE_WEST_GDP_EACH, 1950, 1959),
    "old_basis": ("Früheres Bundesgebiet", "1960-1970", _DE_WEST_GDP_TOTAL, 1960, 1970),
}
# The quarters, Fachserie 18 Reihe S.27, sheet 1.1, its third column: the unadjusted
# values ("Ursprungswerte"), billions of euros, 88 quarters. Their four-quarter sums
# equal table 81000-117's revised years (``check_de_parsers``).
DE_WEST_GDP_QUARTERS_SHEET = "1.1"
_DE_WEST_GDP_QUARTERS_HEADINGS = ["Früheres Bundesgebiet", "1.1 Bruttoinlandsprodukt", "In jeweiligen Preisen", "Ursprungswerte", "Mrd. EUR"]
_DE_WEST_GDP_QUARTERS = pd.date_range("1970-03-31", "1991-12-31", freq="QE")


def parse_west_german_gdp(rows) -> dict[str, pd.Series]:
    """Return West Germany's yearly GDP from table 81000-117's long form (its rows, the heading first), keyed as ``_DE_WEST_GDP_TABLES``, each year dated by 31 December.

    Raises if the heading has moved, a measure is in another unit, or a span
    named by its territory lacks a year, so a changed table cannot shift a curve.
    """
    rows = iter(rows)
    heading = tuple(next(rows))
    if heading != _DE_WEST_GDP_HEADING:
        raise RuntimeError(f"West German GDP: the columns are now {heading}; data module not modified.")
    table = [tuple(row) for row in rows]
    found: dict[str, pd.Series] = {}
    for name, (territory, span, (kind, unit), first, last) in _DE_WEST_GDP_TABLES.items():
        values: dict[pd.Timestamp, float] = {}
        for _statistic, where, when, measure, what, in_unit, year, value in table:
            if (where, when, measure, what) == (territory, span, _DE_WEST_GDP_MEASURE, kind) and first <= int(year) <= last:
                if in_unit != unit:
                    raise RuntimeError(f"West German GDP, {name}: {year} is in {in_unit}, not {unit}; data module not modified.")
                values[pd.Timestamp(int(year), 12, 31)] = round(float(value), 2)
        series = pd.Series(values, dtype=float).sort_index().rename_axis(DATE_COLUMN)
        if list(series.index.year) != list(range(first, last + 1)):
            raise RuntimeError(f"West German GDP, {name}: not every year from {first} to {last} under {territory!r}, {span}; data module not modified.")
        found[name] = series
    return found


def parse_west_german_quarterly_gdp(rows) -> pd.Series:
    """Return West Germany's quarterly GDP, 1970 to 1991, in billions of euros, each quarter dated by its last day, from the rows of Fachserie 18 Reihe S.27's sheet 1.1.

    Raises if a heading has moved or a quarter is missing or added, so a changed
    table cannot shift a curve.
    """
    table = [cells for cells in ([_workbook_heading(cell) for cell in row[:3]] for row in rows) if any(cells)]
    headings = [table[0][0], table[2][0], table[3][2], table[4][2], table[6][2]]
    if headings != _DE_WEST_GDP_QUARTERS_HEADINGS:
        raise RuntimeError(f"West German quarterly GDP: the headings are now {headings}; data module not modified.")
    year = None
    values: dict[pd.Timestamp, float] = {}
    for label, quarter, value in table[7:]:
        year = int(label) if re.fullmatch(r"\d{4}", label) else year
        number = re.fullmatch(r"([1-4])\.\s*Vj", quarter)
        if year is not None and number:
            values[pd.Period(f"{year}Q{number.group(1)}").end_time.normalize()] = round(float(value), 2)
    series = pd.Series(values, dtype=float).sort_index().rename_axis(DATE_COLUMN)
    if not series.index.equals(_DE_WEST_GDP_QUARTERS):
        raise RuntimeError(f"West German quarterly GDP: {len(series)} quarters, not every quarter of 1970 to 1991; data module not modified.")
    return series


# Germany's public debt by level (batch 16), the Federal Statistical Office's Fachserie
# 14 Reihe 5, 2021, sheet 1.1.1: debt to the non-public sector, millions of euros at
# 1.95583 and euros per person. Dated 31 March to 1959 and 31 December from 1960, with no
# 1959-12 or 1960-03. By its footnotes West Berlin is in from 1952, the Saarland from 1960,
# the federal special funds from 1954, all of Germany from 1991. The rows are the table's
# own, each column named above it, so a table that moved one would be refused. Kept: the
# total to 1991, the year it overlaps the ECB's; the levels to 2000, the year they overlap
# Eurostat's; the total per person to 1959 (``de_data.west_german_debt_population``).
DE_DEBT_SHEET = "1.1.1"
_DE_DEBT_TITLE = "1.1.1 Schulden beim nicht-öffentlichen Bereich insgesamt *"
_DE_DEBT_HEADINGS = ["Stichtag", "Insgesamt", "", "Bund", "", "Länder", "", "Gemeinden/Gv.", ""]
_DE_DEBT_UNITS = ["", *(["Mill. EUR", "je Einwohner in EUR"] * 4)]
_DE_DEBT_DATES = pd.DatetimeIndex([pd.Timestamp(year, 3, 31) for year in range(1950, 1960)] + [pd.Timestamp(year, 12, 31) for year in range(1960, 2001)])
_DE_DEBT_TOTAL_LAST = pd.Timestamp("1991-12-31")
_DE_DEBT_EACH_LAST = pd.Timestamp("1959-03-31")
# The levels add up to the total exactly, but for 1951 to 1954, whose federal and local
# columns are rounded to the million (measured 2026-11-05: 2.51 million at most, in 1954).
_DE_DEBT_LEVELS_ADD_UP_WITHIN = 3.0


def _german_debt_date(label: str) -> pd.Timestamp | None:
    """Return the day a row of the debt table describes, its label written ``1950-03-31 00:00:00`` or ``31.03.1952 5`` (a footnote's number after it); None for another row."""
    iso = re.match(r"(\d{4})-(\d{2})-(\d{2})\b", label)
    if iso:
        return pd.Timestamp(int(iso.group(1)), int(iso.group(2)), int(iso.group(3)))
    german = re.match(r"(\d{2})\.(\d{2})\.(\d{4})\b", label)
    return pd.Timestamp(int(german.group(3)), int(german.group(2)), int(german.group(1))) if german else None


def parse_german_debt(rows) -> dict[str, pd.Series]:
    """Return Germany's debt from the rows of Fachserie 14 Reihe 5's sheet 1.1.1, keyed ``total``, ``per_person``, ``federal``, ``states``, ``local``.

    Millions of euros to two places (per person: euros to four), each dated as the
    table dates it. Raises if a heading or unit has moved, a date is missing or added,
    or the levels no longer add up to the total, so a changed table cannot shift a curve.
    """
    table = [cells for cells in ([_workbook_heading(cell) for cell in row[:9]] for row in rows) if any(cells)]
    if table[2][0] != _DE_DEBT_TITLE:
        raise RuntimeError(f"German debt: the sheet's title is now {table[2][0]!r}; data module not modified.")
    headings = [re.sub(r"\s+\d+$", "", cell) for cell in table[3]]
    if headings != _DE_DEBT_HEADINGS or table[4] != _DE_DEBT_UNITS:
        raise RuntimeError(f"German debt: the headings are now {headings}, {table[4]}; data module not modified.")
    values: dict[pd.Timestamp, list[float]] = {}
    for cells in table[5:]:
        date = _german_debt_date(cells[0])
        if date is not None and date <= _DE_DEBT_DATES[-1]:
            values[date] = [float(cell) for cell in cells[1:]]
    read = pd.DataFrame.from_dict(values, orient="index", columns=["total", "per_person", "federal", "federal_each", "states", "states_each", "local", "local_each"]).sort_index().rename_axis(DATE_COLUMN)
    if not read.index.equals(_DE_DEBT_DATES):
        raise RuntimeError(f"German debt: {len(read)} dates, not every 31 March of 1950 to 1959 and 31 December of 1960 to 2000; data module not modified.")
    apart = (read["total"] - read[["federal", "states", "local"]].sum(axis=1)).abs().max()
    if apart > _DE_DEBT_LEVELS_ADD_UP_WITHIN:
        raise RuntimeError(f"German debt: the levels differ from the total by up to {apart:g} million; data module not modified.")
    return {
        "total": read.loc[: _DE_DEBT_TOTAL_LAST, "total"].round(2),
        "per_person": read.loc[: _DE_DEBT_EACH_LAST, "per_person"].round(4),
        "federal": read["federal"].round(2),
        "states": read["states"].round(2),
        "local": read["local"].round(2),
    }


# Germany's interest paid (batch 16, 16.6): the Federal Statistical Office's national
# accounts of government, billions of euros at 1.95583 a year, the spending side's line 40,
# "Vermögenseinkommen" (property income paid), which for government is its interest. Measured
# 2026-11-10: in Reihe S.29 the levels of 1980 add up to the 16.74 its sheet 3.4.1.2 calls the
# Staat's "Geleistete Zinsen", and in Reihe 1.4 every figure from 1999, the total and each
# level, is Eurostat's D41PAY of the same sector. The receipts side's line named "Zinsen" is
# interest received. Each level's sheet is that level's own, not consolidated with the others,
# as Eurostat's subsectors are; the total's is consolidated. Two workbooks: Fachserie 18 Reihe
# S.29, West Germany ("Früheres Bundesgebiet") 1970 to 1991 after the revision of 2005, three
# blocks of years side by side; Reihe 1.4, its 2025 edition, all of Germany from 1991, one
# block, its years written as days (1991-01-01). Kept: West Germany's to 1990, the year before
# all of Germany's begins; all of Germany's total to 1995 and its levels to 2002, the first
# years of Eurostat's annual total and of its quarters' sums, for the check that they agree.
DE_INTEREST_SHEETS = {
    "total": ("3.4.3.2", "des Staates (konsolidiert)"),
    "federal": ("3.4.3.4", "des Bundes"),
    "states": ("3.4.3.5", "der Länder"),
    "local": ("3.4.3.6", "der Gemeinden"),
}
_DE_INTEREST_TITLE = "{sheet} Einnahmen und Ausgaben sowie Finanzierungssaldo {who}"
_DE_INTEREST_UNIT = "Mrd. EUR"
_DE_INTEREST_HEADING = "Gegenstand der Nachweisung"
_DE_INTEREST_SPENDING = ("36", "Ausgaben")
_DE_INTEREST_LINE = ("40", "Vermögenseinkommen")
_DE_WEST_TERRITORY = "Früheres Bundesgebiet"
_DE_WEST_INTEREST_YEARS = (1970, 1991)
_DE_WEST_INTEREST_LAST_KEPT = 1990
_DE_INTEREST_FIRST_YEAR = 1991
_DE_INTEREST_LAST_KEPT = {"total": 1995, "federal": 2002, "states": 2002, "local": 2002}


def _heading_year(cell: object) -> int | None:
    """Return the year a heading cell names: 1970, a day such as 1991-01-01 (Reihe 1.4's), or either as an extract's text; None for another cell."""
    if isinstance(cell, dt.datetime):
        return cell.year if (cell.month, cell.day) == (1, 1) else None
    if isinstance(cell, (int, float)) and not isinstance(cell, bool):
        return int(cell) if float(cell).is_integer() and 1900 < cell < 2100 else None
    match = re.fullmatch(r"(\d{4})(?:\.0)?|(\d{4})-01-01(?: 00:00:00)?", _workbook_heading(cell))
    return int(match.group(1) or match.group(2)) if match else None


def _line_key(cells: list[str]) -> tuple[str, str]:
    """A row's line number and label (its first and third cells), the number as the table writes it (``40``, not ``40.0``)."""
    number = re.sub(r"\.0$", "", cells[0]) if cells else ""
    return number, cells[2] if len(cells) > 2 else ""


def parse_government_interest(sheets: dict[str, list], territory: str | None, first: int, last: int | None, places: int) -> dict[str, pd.Series]:
    """Return government's interest paid from the rows of each sheet of ``DE_INTEREST_SHEETS`` (its name -> its rows), keyed as that is, billions of euros to ``places``, each year dated by 31 December.

    Every year from ``first`` to ``last`` (None: to the sheet's last year), no
    other. ``territory``: what the first row names (Reihe S.29), or None, where the
    first row is the title (Reihe 1.4, all of Germany). Raises if a title, the unit,
    the heading or the spending side's line has moved, or a year is missing, given
    twice or not a number, so a changed table cannot shift a curve.
    """
    found: dict[str, pd.Series] = {}
    for name, (sheet, who) in DE_INTEREST_SHEETS.items():
        rows = [list(row) for row in sheets[sheet]]
        text = [[_workbook_heading(cell) for cell in row] for row in rows]
        title = _DE_INTEREST_TITLE.format(sheet=sheet, who=who)
        top = [territory, title, _DE_INTEREST_UNIT] if territory is not None else [title, _DE_INTEREST_UNIT]
        read_top = [cells[0] if cells else "" for cells in text[: len(top)]]
        if read_top != top:
            raise RuntimeError(f"German interest, sheet {sheet}: its first rows read {read_top}, not {top}; data module not modified.")
        heading = next((i for i, cells in enumerate(text) if len(cells) > 2 and cells[2] == _DE_INTEREST_HEADING), None)
        spending = next((i for i, cells in enumerate(text) if heading is not None and i > heading and _line_key(cells) == _DE_INTEREST_SPENDING), None)
        line = next((i for i in range(spending + 1, len(text)) if _line_key(text[i]) == _DE_INTEREST_LINE), None) if spending is not None else None
        if line is None:
            raise RuntimeError(f"German interest, sheet {sheet}: no heading, or no line {' '.join(_DE_INTEREST_LINE)} under {' '.join(_DE_INTEREST_SPENDING)}; data module not modified.")
        values: dict[int, float] = {}
        for column, cell in enumerate(rows[heading]):
            year = _heading_year(cell)
            if year is None:
                continue
            if year in values:
                raise RuntimeError(f"German interest, sheet {sheet}: {year} is in the heading twice; data module not modified.")
            value = rows[line][column] if column < len(rows[line]) else None
            try:
                values[year] = round(float(value), places)
            except (TypeError, ValueError):
                raise RuntimeError(f"German interest, sheet {sheet}: {year} reads {value!r}, not a number; data module not modified.") from None
        years = sorted(values)
        if not years or years != list(range(first, (last if last is not None else years[-1]) + 1)):
            raise RuntimeError(f"German interest, sheet {sheet}: the years {years[:1]} to {years[-1:]}, not every year from {first} to {last or 'the last'}; data module not modified.")
        found[name] = pd.Series({pd.Timestamp(year, 12, 31): values[year] for year in years}, dtype=float).rename_axis(DATE_COLUMN)
    return found


def parse_west_german_interest(sheets: dict[str, list]) -> dict[str, pd.Series]:
    """Return West Germany's interest paid, 1970 to 1990, in total (consolidated) and by level, from the rows of Fachserie 18 Reihe S.29's sheets (``parse_government_interest``)."""
    read = parse_government_interest(sheets, _DE_WEST_TERRITORY, *_DE_WEST_INTEREST_YEARS, places=2)
    return {name: values.loc[: pd.Timestamp(_DE_WEST_INTEREST_LAST_KEPT, 12, 31)] for name, values in read.items()}


def parse_german_interest(sheets: dict[str, list]) -> dict[str, pd.Series]:
    """Return all of Germany's interest paid from 1991, the total (consolidated) to 1995 and each level to 2002, from the rows of Fachserie 18 Reihe 1.4's sheets (``parse_government_interest``)."""
    read = parse_government_interest(sheets, None, _DE_INTEREST_FIRST_YEAR, None, places=3)
    return {name: values.loc[: pd.Timestamp(_DE_INTEREST_LAST_KEPT[name], 12, 31)] for name, values in read.items()}


# West Germany's interest before 1970 (16.7, 2026-11-11): Fachserie 18 Reihe S.7, "Lange Reihen
# 1950 bis 1984" (1985), table 23 "Ausgaben des Staates nach Ausgabearten", column 11 "Zinsen auf
# öffentliche Schulden", general government as a whole, millions of DM; no level of government
# apart. Its PDF is on www.statistischebibliothek.de, which refuses scripts (fetched once, at
# Terry's request), and its table pages have no usable text, so the figures were typed from the page
# image into a transcription kept with the extracts, checked against the same column in table 14.3
# and the table's own index rows. The bake reads only the transcription. 1950 to 1959 without the
# Saarland and West Berlin, 1960 both ways: kept, the narrow years to 1959 and the whole territory
# from 1960 to 1970. Its 1970, the first year of Reihe S.29, only for the ratio by which de_data
# bridges the older years to the revised level (decision 118's ramp, at Terry's word) and for the
# check that the two editions meet there (6,550 against 6,513 million DM, 0.57 %; later years differ
# by up to 10 %, the 2005 revision's concepts, which the join never reaches).
DE_EARLY_INTEREST_TRANSCRIPTION = Path(__file__).resolve().parents[1] / "tools" / "de_fixtures" / "raw" / "destatis_fs18_s7_interest.csv"
_DE_EARLY_INTEREST_HEADER = ["Jahr", "Gebiet", "Mill. DM"]
_DE_EARLY_INTEREST_NARROW = "ohne Saarland und Berlin"
_DE_EARLY_INTEREST_WHOLE = "mit Saarland und Berlin"
_DE_EARLY_INTEREST_WHOLE_FROM = 1960
_DE_EARLY_INTEREST_YEARS = (1950, 1970)
# The most the transcription's 1970 may differ from Reihe S.29's: more is a misread or another column.
_DE_EARLY_INTEREST_MEETS_WITHIN = 0.01


def parse_west_german_interest_before_1970(rows: list[list[str]]) -> pd.Series:
    """Return West Germany's interest paid 1950 to 1970 from the transcription's rows: millions of DM, each year dated by 31 December.

    Lines starting with ``#`` are the transcription's notes. Every year from 1950 to
    1970 once without the Saarland and West Berlin up to 1960 and once with them from
    1960, no other row; the narrow years kept to 1959, the whole territory's from 1960.
    Raises if the heading, a territory or a year is wrong, missing or given twice, or a
    figure is not a whole number of millions, so a slip in the typing cannot shift a curve.
    """
    body = [row for row in rows if row and not row[0].startswith("#")]
    if not body or body[0] != _DE_EARLY_INTEREST_HEADER:
        raise RuntimeError(f"West Germany's interest before 1970: the heading reads {body[:1]}, not {_DE_EARLY_INTEREST_HEADER}; data module not modified.")
    first, last = _DE_EARLY_INTEREST_YEARS
    expected = [(year, _DE_EARLY_INTEREST_NARROW) for year in range(first, _DE_EARLY_INTEREST_WHOLE_FROM + 1)]
    expected += [(year, _DE_EARLY_INTEREST_WHOLE) for year in range(_DE_EARLY_INTEREST_WHOLE_FROM, last + 1)]
    read: dict[tuple[int, str], float] = {}
    for row in body[1:]:
        if len(row) != len(_DE_EARLY_INTEREST_HEADER) or not re.fullmatch(r"\d{4}", row[0]) or not re.fullmatch(r"\d+", row[2]):
            raise RuntimeError(f"West Germany's interest before 1970: the row {row} is not a year, a territory and a whole number of millions; data module not modified.")
        key = (int(row[0]), row[1])
        if key in read:
            raise RuntimeError(f"West Germany's interest before 1970: {key} is given twice; data module not modified.")
        read[key] = float(row[2])
    if list(read) != expected:
        raise RuntimeError(f"West Germany's interest before 1970: the rows {list(read)} are not {expected}; data module not modified.")
    kept = {pd.Timestamp(year, 12, 31): value for (year, territory), value in read.items() if (territory == _DE_EARLY_INTEREST_WHOLE) == (year >= _DE_EARLY_INTEREST_WHOLE_FROM)}
    return pd.Series(kept, dtype=float).rename_axis(DATE_COLUMN)


def _west_german_interest_before_1970(saved: Path | None, west_total: pd.Series) -> tuple[pd.Series, str]:
    """Return ``(West Germany's interest 1950 to 1970, where it was read from)``: the transcription, its 1970 checked against Reihe S.29's (``west_total``, billions of euros)."""
    saved = Path(saved or DE_EARLY_INTEREST_TRANSCRIPTION)
    with saved.open(encoding="utf-8", newline="") as file:
        early = parse_west_german_interest_before_1970(list(csv.reader(file)))
    at_1970 = early.loc[pd.Timestamp(_DE_EARLY_INTEREST_YEARS[1], 12, 31)]
    revised = west_total.loc[pd.Timestamp(_DE_EARLY_INTEREST_YEARS[1], 12, 31)] * THOUSAND * DEM_PER_EUR
    if abs(at_1970 / revised - 1) > _DE_EARLY_INTEREST_MEETS_WITHIN:
        raise RuntimeError(f"West Germany's interest of 1970: {at_1970:,.0f} million DM in the transcription against {revised:,.0f} in Reihe S.29, more than {_DE_EARLY_INTEREST_MEETS_WITHIN:.0%} apart; data module not modified.")
    return early, f"{saved.name} (typed from table 23 of Fachserie 18 Reihe S.7, 1950 bis 1984, its 1970 {at_1970 / revised - 1:+.2%} from Reihe S.29's)"


def _rows_of_sheets(content: bytes, sheets: tuple[str, ...]) -> dict[str, list[tuple]]:
    """Return each named sheet's rows of a workbook served as ``content``."""
    import openpyxl  # the bake's own dependency, as the UK's: the program does not need it for this

    workbook = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    try:
        return {sheet: list(workbook[sheet].iter_rows(values_only=True)) for sheet in sheets}
    finally:
        workbook.close()


def _rows_of_sheet(content: bytes, sheet: str) -> list[tuple]:
    """Return one sheet's rows of a workbook served as ``content``."""
    return _rows_of_sheets(content, (sheet,))[sheet]


def _sheets_of_extract(saved: Path) -> dict[str, list[list[str]]]:
    """Return an extract's rows by sheet: each row of the CSV is its sheet's name, then its cells."""
    sheets: dict[str, list[list[str]]] = {}
    with Path(saved).open(encoding="utf-8", newline="") as file:
        for row in csv.reader(file):
            sheets.setdefault(row[0], []).append(row[1:])
    return sheets


def _west_german_gdp(saved_annual: Path | None, saved_quarterly: Path | None) -> tuple[dict[str, pd.Series], pd.Series, list[str]]:
    """Return ``(West Germany's years, its quarters, where each was read from)``: from the Federal Statistical Office, or the extracts ``saved``."""
    if saved_annual is None:
        print("Downloading the Federal Statistical Office's national accounts (50 MB) …")
        annual_rows, annual_name = _rows_of_sheet(_destatis_content(DESTATIS_NATIONAL_ACCOUNTS_URL), DE_WEST_GDP_SHEET), DESTATIS_NATIONAL_ACCOUNTS_URL
    else:
        with Path(saved_annual).open(encoding="utf-8", newline="") as file:
            annual_rows = list(csv.reader(file))
        annual_name = f"{Path(saved_annual).name} (extracted from sheet {DE_WEST_GDP_SHEET} of {DESTATIS_NATIONAL_ACCOUNTS_URL})"
    if saved_quarterly is None:
        print("Downloading the Federal Statistical Office's revised quarters of 1970 to 1991 …")
        quarter_rows, quarter_name = _rows_of_sheet(_destatis_content(DESTATIS_REVISED_QUARTERS_URL), DE_WEST_GDP_QUARTERS_SHEET), DESTATIS_REVISED_QUARTERS_URL
    else:
        with Path(saved_quarterly).open(encoding="utf-8", newline="") as file:
            quarter_rows = list(csv.reader(file))
        quarter_name = f"{Path(saved_quarterly).name} (extracted from sheet {DE_WEST_GDP_QUARTERS_SHEET} of {DESTATIS_REVISED_QUARTERS_URL})"
    return parse_west_german_gdp(annual_rows), parse_west_german_quarterly_gdp(quarter_rows), [annual_name, quarter_name]


def _german_debt(saved: Path | None) -> tuple[dict[str, pd.Series], str]:
    """Return ``(Germany's debt by level, where it was read from)``: from the Federal Statistical Office, or the extract ``saved``."""
    if saved is None:
        print("Downloading the Federal Statistical Office's public debt, Fachserie 14 Reihe 5 …")
        return parse_german_debt(_rows_of_sheet(_destatis_content(DESTATIS_PUBLIC_DEBT_URL), DE_DEBT_SHEET)), DESTATIS_PUBLIC_DEBT_URL
    with Path(saved).open(encoding="utf-8", newline="") as file:
        rows = list(csv.reader(file))
    return parse_german_debt(rows), f"{Path(saved).name} (extracted from sheet {DE_DEBT_SHEET} of {DESTATIS_PUBLIC_DEBT_URL})"


def _german_interest(saved_west: Path | None, saved_unified: Path | None) -> tuple[dict[str, pd.Series], dict[str, pd.Series], list[str]]:
    """Return ``(West Germany's interest by level, all of Germany's, where each was read from)``: from the Federal Statistical Office, or the extracts ``saved``."""
    sheets = tuple(sheet for sheet, _who in DE_INTEREST_SHEETS.values())
    names = []
    read: list[dict[str, pd.Series]] = []
    for saved, url, parse, what in (
        (saved_west, DESTATIS_REVISED_YEARS_URL, parse_west_german_interest, "Fachserie 18 Reihe S.29, West Germany's years of 1970 to 1991"),
        (saved_unified, DESTATIS_DETAILED_YEARS_URL, parse_german_interest, "Fachserie 18 Reihe 1.4, Germany's years from 1991"),
    ):
        if saved is None:
            print(f"Downloading the Federal Statistical Office's {what} …")
            read.append(parse(_rows_of_sheets(_destatis_content(url), sheets)))
            names.append(url)
        else:
            read.append(parse(_sheets_of_extract(saved)))
            names.append(f"{Path(saved).name} (extracted from sheets {', '.join(sheets)} of {url})")
    return read[0], read[1], names


def bake_german_archives(
    source_path: Path | None = None,
    saved_csv: Path | None = None,
    saved_discount_csv: Path | None = None,
    saved_cpi_workbook: Path | None = None,
    saved_population_text: Path | None = None,
    saved_mortgage_csvs: dict[str, Path] | None = None,
    saved_gdp_annual_csv: Path | None = None,
    saved_gdp_quarterly_csv: Path | None = None,
    saved_debt_csv: Path | None = None,
    saved_interest_west_csv: Path | None = None,
    saved_interest_csv: Path | None = None,
    transcribed_interest_csv: Path | None = None,
) -> None:
    """Extract the Bundesbank's yield on public debt securities, discount rate and older mortgage rates, and West Germany's consumer prices, population and GDP, and Germany's debt and interest, and embed them into ``ratesplot/de_archive_data.py``.

    ``saved_csv``, ``saved_discount_csv``, ``saved_cpi_workbook``,
    ``saved_population_text``, ``saved_mortgage_csvs`` (each name of
    ``DE_MORTGAGE_HISTORY_SERIES`` -> its file), ``saved_gdp_annual_csv``,
    ``saved_gdp_quarterly_csv``, ``saved_debt_csv``, ``saved_interest_west_csv`` and
    ``saved_interest_csv`` read the downloads already on disk (as saved in
    ``tools/de_fixtures``) instead of fetching them. The interest (batch 16, 16.6) is in
    the source's billions of euros, each year dated by 31 December; ``de_data`` joins it.
    Its years before 1970 (16.7) are always read from a transcription, which no script may
    download (``DE_EARLY_INTEREST_TRANSCRIPTION`` unless ``transcribed_interest_csv``
    names another), in the source's millions of DM. The yield is a monthly average, so each month is dated by
    its first day; every value the series has is kept (to 2020-04), and
    ``de_data`` uses the months before the term structure begins. The discount
    rate is kept on the days it changed (``parse_bundesbank_change_days``);
    ``rates`` draws it before the ECB's rate (batch 9.6). The consumer prices
    (batch 16) are in the source's 1995 = 100, each index to the month it is
    joined at; ``de_data`` scales them when it joins them. The population (batch
    16) is the Bundesbank's annual averages to 1959, in thousands, dated 1 July.
    The GDP (batch 16) is in the source's billions of euros and euros per person,
    each year dated by 31 December and each quarter by its last day; ``de_data``
    sums and joins it.
    """
    source_path = source_path or Path(__file__).resolve().with_name("de_archive_data.py")
    if saved_csv is None:
        print(f"Downloading the Bundesbank's {DE_PUBLIC_DEBT_YIELD_SERIES} …")
        params = {"tsId": DE_PUBLIC_DEBT_YIELD_SERIES, "its_csvFormat": "en", "its_fileFormat": "csv", "mode": "its"}
        text = de_get(BUNDESBANK_OLD_SERIES_URL, params).text
        source_name = f"{BUNDESBANK_OLD_SERIES_URL}?tsId={DE_PUBLIC_DEBT_YIELD_SERIES}"
    else:
        text = Path(saved_csv).read_text(encoding="utf-8-sig")
        source_name = f"{Path(saved_csv).name} (saved from {BUNDESBANK_OLD_SERIES_URL}?tsId={DE_PUBLIC_DEBT_YIELD_SERIES})"
    values = parse_bundesbank_csv(text)
    if values.name != DE_PUBLIC_DEBT_YIELD_SERIES:
        raise RuntimeError(f"expected {DE_PUBLIC_DEBT_YIELD_SERIES}, read {values.name}; data module not modified.")
    monthly = values.set_axis(values.index.to_period("M").start_time)
    data = _require_rows(monthly.rename("value").to_frame(), DE_PUBLIC_DEBT_YIELD_SERIES)
    comment = (
        "Dated by the first day of the month averaged.\n"
        f"{DE_PUBLIC_DEBT_YIELD_SERIES}: yields on debt securities outstanding issued by residents, public debt\n"
        "securities, monthly average, percent"
    )
    discount_text, discount_name = _bundesbank_text(DE_DISCOUNT_RATE_SERIES, saved_discount_csv)
    discount = parse_bundesbank_change_days(discount_text)
    if discount.name != ".".join(DE_DISCOUNT_RATE_SERIES):
        raise RuntimeError(f"expected {'.'.join(DE_DISCOUNT_RATE_SERIES)}, read {discount.name}; data module not modified.")
    discount_data = _require_rows(discount.rename("value").to_frame(), discount.name)
    discount_comment = (
        "The day each change took effect, from the download's comments, checked against its\n"
        "end-of-month values. The Bank deutscher Länder's rate until the Bundesbank took over in\n"
        "1957; replaced by the ECB's rates from 1999-01-01.\n"
        f"{discount.name}: discount rate of the Bundesbank, percent per year"
    )
    west_prices, west_prices_name = _west_german_prices(saved_cpi_workbook)
    west_all = _require_rows(west_prices["all_households"].rename("value").to_frame(), "West German prices, all private households")
    west_four = _require_rows(west_prices["four_person"].rename("value").to_frame(), "West German prices, four-person households")
    west_people, west_people_unification, west_people_name = _west_german_population(saved_population_text)
    west_population = _require_rows(west_people.rename("value").to_frame(), "West Germany's population")
    west_population_unification = _require_rows(west_people_unification.rename("value").to_frame(), "West Germany's population at unification")
    mortgages: dict[str, pd.DataFrame] = {}
    mortgage_names: list[str] = []
    for name, series in DE_MORTGAGE_HISTORY_SERIES.items():
        mortgage_text, mortgage_name = _bundesbank_text(series, (saved_mortgage_csvs or {}).get(name))
        mortgage_names.append(mortgage_name)
        mortgages[name] = _require_rows(parse_german_mortgage_history(mortgage_text, series).rename("value").to_frame(), ".".join(series))
    west_years, west_quarters, west_gdp_names = _west_german_gdp(saved_gdp_annual_csv, saved_gdp_quarterly_csv)
    west_narrow = _require_rows(west_years["narrow"].rename("value").to_frame(), "West Germany's GDP without the Saarland and West Berlin")
    west_each = _require_rows(west_years["per_person"].rename("value").to_frame(), "West Germany's GDP per person")
    west_old_basis = _require_rows(west_years["old_basis"].rename("value").to_frame(), "West Germany's GDP on the old basis")
    west_gdp_quarters = _require_rows(west_quarters.rename("value").to_frame(), "West Germany's quarterly GDP")
    debt, debt_name = _german_debt(saved_debt_csv)
    debts = {name: _require_rows(values.rename("value").to_frame(), f"Germany's debt, {name}") for name, values in debt.items()}
    west_interest, unified_interest, interest_names = _german_interest(saved_interest_west_csv, saved_interest_csv)
    early_interest, early_interest_name = _west_german_interest_before_1970(transcribed_interest_csv, west_interest["total"])
    interest_names.append(early_interest_name)
    interests = {
        "EMBEDDED_DE_WEST_INTEREST_BEFORE_1970": _require_rows(early_interest.rename("value").to_frame(), "West Germany's interest before 1970"),
        **{f"EMBEDDED_DE_WEST_INTEREST_{name.upper()}": _require_rows(values.rename("value").to_frame(), f"West Germany's interest, {name}") for name, values in west_interest.items()},
        **{f"EMBEDDED_DE_INTEREST_{name.upper()}": _require_rows(values.rename("value").to_frame(), f"Germany's interest, {name}") for name, values in unified_interest.items()},
    }
    whose_interest = {"total": "general government's, consolidated", "federal": "the Bund's", "states": "the Länder's", "local": "the Gemeinden's"}
    block = (
        f"{DE_ARCHIVE_BEGIN_MARKER}\n"
        f"# Generated on {dt.date.today():%Y-%m-%d} from the Deutsche Bundesbank and the Federal Statistical Office, read from:\n# {source_name}\n"
        f"# {discount_name}\n"
        f"# {west_prices_name}\n"
        f"# {west_people_name}\n"
        + "".join(f"# {name}\n" for name in mortgage_names)
        + "".join(f"# {name}\n" for name in west_gdp_names)
        + f"# {debt_name}\n"
        + "".join(f"# {name}\n" for name in interest_names)
        + "# Historical observations in the source's own terms; de_data and rates join\n"
        "# them to the live series at run time.\n\n"
        + _embedded_list("EMBEDDED_DE_PUBLIC_DEBT_YIELD_HISTORY", comment, data, "value")
        + "\n"
        + _embedded_list("EMBEDDED_DE_DISCOUNT_RATE_CHANGES", discount_comment, discount_data, "value")
        + "\n"
        + _embedded_list(
            "EMBEDDED_DE_WEST_CPI_ALL_HOUSEHOLDS",
            "West Germany's cost-of-living index, all private households, 1995 = 100, to a tenth, each\n"
            "month dated by its first day, to the first month of the index for all of Germany.",
            west_all,
            "value",
        )
        + "\n"
        + _embedded_list(
            "EMBEDDED_DE_WEST_CPI_FOUR_PERSON",
            "West Germany's cost-of-living index, four-person households of workers and employees on a\n"
            "middle income, 1995 = 100, to a tenth, each month dated by its first day, to the first\n"
            "month of the index for all private households.",
            west_four,
            "value",
        )
        + "\n"
        + _embedded_list(
            "EMBEDDED_DE_WEST_POPULATION",
            "West Germany's population, the Saarland and West Berlin included, the annual average in\n"
            "thousands, each year dated by 1 July, to the year before Eurostat's counts begin.",
            west_population,
            "value",
        )
        + "\n"
        + _embedded_list(
            "EMBEDDED_DE_WEST_POPULATION_AT_UNIFICATION",
            "The same column's last years for West Germany alone, for its GDP's figures per person.",
            west_population_unification,
            "value",
        )
        + "\n"
        + "\n".join(
            _embedded_list(
                name,
                f"{'.'.join(series)}: the effective rate on new mortgages fixed for {_DE_MORTGAGE_YEARS[name]} years, percent\n"
                "a year, an average of what the banks reported in the two middle weeks of the month, each\n"
                "month dated by its first day; the banks of the new Länder from 1991-01.",
                mortgages[name],
                "value",
            )
            for name, series in DE_MORTGAGE_HISTORY_SERIES.items()
        )
        + "\n"
        + _embedded_list(
            "EMBEDDED_DE_WEST_GDP_NARROW",
            "West Germany's GDP at current prices without the Saarland and West Berlin, billions of euros\n"
            "at 1.95583, each year dated by 31 December.",
            west_narrow,
            "value",
        )
        + "\n"
        + _embedded_list(
            "EMBEDDED_DE_WEST_GDP_PER_PERSON",
            "The same territory's GDP per person, as published, in euros, each year dated by 31 December.",
            west_each,
            "value",
        )
        + "\n"
        + _embedded_list(
            "EMBEDDED_DE_WEST_GDP_OLD_BASIS",
            "West Germany's GDP at current prices, the whole former territory, before the revision of\n"
            "2005, billions of euros, each year dated by 31 December; its last year only for the ratio to\n"
            "the revised figure.",
            west_old_basis,
            "value",
        )
        + "\n"
        + _embedded_list(
            "EMBEDDED_DE_WEST_GDP_QUARTERS",
            "West Germany's GDP at current prices, the whole former territory, after the revision of 2005,\n"
            "not seasonally adjusted, billions of euros, each quarter dated by its last day.",
            west_gdp_quarters,
            "value",
        )
        + "\n"
        + _embedded_list(
            "EMBEDDED_DE_DEBT_TOTAL",
            "Public debt to the non-public sector, the Federal Statistical Office's, millions of euros at\n"
            "1.95583, dated 31 March to 1959 and 31 December from 1960: West Berlin in from 1952, the\n"
            "Saarland from 1960, all of Germany from 1991, whose figure is only for the ratio to the ECB's.",
            debts["total"],
            "value",
        )
        + "\n"
        + _embedded_list(
            "EMBEDDED_DE_DEBT_PER_PERSON",
            "The same total per person, as published, in euros, to 1959.",
            debts["per_person"],
            "value",
        )
        + "\n"
        + "\n".join(
            _embedded_list(
                f"EMBEDDED_DE_DEBT_{name.upper()}",
                f"{who}, from the same table, on the same dates, to 2000, whose figure is only for the ratio\n"
                "to Eurostat's.",
                debts[name],
                "value",
            )
            for name, who in (
                ("federal", "The Bund's, its special funds in from 1954"),
                ("states", "The Länder's"),
                ("local", "The Gemeinden's and their associations'"),
            )
        )
        + "\n"
        + _embedded_list(
            "EMBEDDED_DE_WEST_INTEREST_BEFORE_1970",
            "West Germany's interest on public debt, general government's as a whole (Fachserie 18 Reihe\n"
            "S.7, 1950 bis 1984, table 23, typed from its page), millions of DM as published, each year\n"
            "dated by 31 December: without the Saarland and West Berlin to 1959, with them from 1960, to 1970,\n"
            "whose figure is only for the ratio to Reihe S.29's.",
            interests["EMBEDDED_DE_WEST_INTEREST_BEFORE_1970"],
            "value",
        )
        + "\n"
        + "\n".join(
            _embedded_list(
                f"EMBEDDED_DE_WEST_INTEREST_{name.upper()}",
                f"West Germany's interest paid, {whose_interest[name]}, the Federal Statistical Office's (Fachserie 18\n"
                "Reihe S.29, after the revision of 2005), billions of euros at 1.95583, each year dated by 31\n"
                "December, to 1990.",
                interests[f"EMBEDDED_DE_WEST_INTEREST_{name.upper()}"],
                "value",
            )
            for name in DE_INTEREST_SHEETS
        )
        + "\n"
        + "\n".join(
            _embedded_list(
                f"EMBEDDED_DE_INTEREST_{name.upper()}",
                f"All of Germany's interest paid, {whose_interest[name]}, the Federal Statistical Office's (Fachserie 18\n"
                "Reihe 1.4), billions of euros at 1.95583, each year dated by 31 December, from 1991 to\n"
                f"{_DE_INTEREST_LAST_KEPT[name]}, whose figure is only for the check that it is Eurostat's.",
                interests[f"EMBEDDED_DE_INTEREST_{name.upper()}"],
                "value",
            )
            for name in DE_INTEREST_SHEETS
        )
        + f"{DE_ARCHIVE_END_MARKER}"
    )
    _replace_generated_block(source_path, DE_ARCHIVE_BEGIN_MARKER, DE_ARCHIVE_END_MARKER, block)
    print(f"Embedded the Bundesbank's yield on public debt securities, discount rate and older mortgage rates, West Germany's consumer prices, population and GDP, and Germany's debt and interest by level, into {source_path}")
    print(f"  EMBEDDED_DE_PUBLIC_DEBT_YIELD_HISTORY {len(data):5,} values, {data.index[0]:%Y-%m-%d} to {data.index[-1]:%Y-%m-%d}")
    print(f"  EMBEDDED_DE_DISCOUNT_RATE_CHANGES     {len(discount_data):5,} changes, {discount_data.index[0]:%Y-%m-%d} to {discount_data.index[-1]:%Y-%m-%d}")
    print(f"  EMBEDDED_DE_WEST_CPI_ALL_HOUSEHOLDS   {len(west_all):5,} months, {west_all.index[0]:%Y-%m-%d} to {west_all.index[-1]:%Y-%m-%d}")
    print(f"  EMBEDDED_DE_WEST_CPI_FOUR_PERSON      {len(west_four):5,} months, {west_four.index[0]:%Y-%m-%d} to {west_four.index[-1]:%Y-%m-%d}")
    print(f"  EMBEDDED_DE_WEST_POPULATION           {len(west_population):5,} years, {west_population.index[0]:%Y-%m-%d} to {west_population.index[-1]:%Y-%m-%d}")
    print(f"  EMBEDDED_DE_WEST_POPULATION_AT_UNIFICATION {len(west_population_unification):3,} years, {west_population_unification.index[0]:%Y-%m-%d} to {west_population_unification.index[-1]:%Y-%m-%d}")
    for name, frame in mortgages.items():
        print(f"  {name:37} {len(frame):5,} months, {frame.index[0]:%Y-%m-%d} to {frame.index[-1]:%Y-%m-%d}")
    for name, what, frame in (
        ("EMBEDDED_DE_WEST_GDP_NARROW", "years", west_narrow),
        ("EMBEDDED_DE_WEST_GDP_PER_PERSON", "years", west_each),
        ("EMBEDDED_DE_WEST_GDP_OLD_BASIS", "years", west_old_basis),
        ("EMBEDDED_DE_WEST_GDP_QUARTERS", "quarters", west_gdp_quarters),
        *((f"EMBEDDED_DE_DEBT_{name.upper()}", "dates", frame) for name, frame in debts.items()),
        *((name, "years", frame) for name, frame in interests.items()),
    ):
        print(f"  {name:37} {len(frame):5,} {what}, {frame.index[0]:%Y-%m-%d} to {frame.index[-1]:%Y-%m-%d}")


# ---------------------------------------------------------------------------
# The live sources' history as data files (batch 19.2)
# ---------------------------------------------------------------------------
# Unlike the archives above, these sources are live: the bake writes every
# value each series has, one file per series under ratesplot/data/
# (``ratesplot.baked``), and a drawing asks only for the recent part. Re-baked
# daily (Terry, decision 49); each run says what changed in each file, every
# revision with its size, so a revision is seen before it is committed.
# Begun with the Bank of England's database (2026-10-21); the Bank of
# Canada's Valet, FRED, the ECB's Data Portal, Eurostat, the ONS and the
# Bundesbank next (2026-10-22). Each source's bake is a call of
# ``_bake_live_series`` with its list of series and its download.

# Each Bank of England database series the program reads, for its file's
# first line. A series read but not named here stops the bake (KeyError).
_BOE_SERIES_TITLES = {
    "IUDBEDR": "Official Bank Rate; daily",
    "IUDSOIA": "SONIA, the Sterling Overnight Index Average; daily",
    "IUMBV34": "quoted rate on a 2-year fixed-rate mortgage at 75% loan to value; monthly",
    "IUMBV37": "quoted rate on a 3-year fixed-rate mortgage at 75% loan to value; monthly",
    "IUMBV42": "quoted rate on a 5-year fixed-rate mortgage at 75% loan to value; monthly",
    "IUMTLMV": "quoted standard variable mortgage rate; monthly",
    BOE_GOLD_SERIES: "gold, the London afternoon price, U.S. dollars per troy ounce; daily, ended 2017-05-26",
    UK_BILLS_SERIES: "rate of discount of 3-month Treasury bills, sterling, at the month's end, ended 2017-06; ratesplot works its yield out of it",
    **{curve_code(column): f"real spot yield, {years} years, from the Bank's fitted curve of index-linked gilts; daily"
       for column, years in uk_curves.REAL.terms.items()},
    **{curve_code(column): f"nominal par yield, {years} year{'s' if years > 1 else ''}, WORKED OUT by ratesplot from the Bank's fitted spot curve of gilts; daily"
       for column, years in uk_curves.NOMINAL.terms.items()},
    **{curve_code(column): f"overnight index swap rate, {months} month{'s' if months > 1 else ''}, the Bank's spot curve made a simple yearly rate by ratesplot; daily"
       for column, months in uk_curves.SWAPS.terms.items()},
}
# How many revised values a re-bake lists one by one before giving only their count.
_REVISIONS_LISTED = 20
_NO_DATES = pd.DatetimeIndex([])


def boe_baked_codes() -> list[str]:
    """Every Bank of England series the program reads: Bank Rate, SONIA and the mortgage rates (``rates``) of its database, the Treasury bills' discount to 2017 (``uk_data``), gold's price to 2017 (``metals``); the yields, terms of its curves, from its Yield curves page (batch 13.3, 50.4, 50.6; ``uk_curves``)."""
    return sorted({
        UK_BILLS_SERIES, UK_POLICY_SERIES, UK_MARKET_SERIES, *UK_MORTGAGE_SERIES.values(), BOE_GOLD_SERIES,
        *(curve_code(column) for curve in uk_curves.CURVES for column in curve.terms),
    })


def _dates_text(dates: pd.Index, most: int = 5) -> str:
    shown = ", ".join(f"{day:%Y-%m-%d}" for day in dates[:most])
    return shown + (", …" if len(dates) > most else "")


@dataclass
class SeriesChanges:
    """What re-baking one series changes (``bake_changes``): its dates by kind, and lines that say so.

    ``lost``: baked dates the download lacks; the download may be cut short,
    or the source may have withdrawn values. ``filled``: dates within the
    bake's span that it lacked. ``revised``: values whose float differs at
    all, a value given where the bake had a date without one (FRED's empty
    rows), and a value the source no longer gives on a date it still lists.
    ``added``: dates after the bake's last. The last line sums them up.
    """

    new_file: bool = False
    added: pd.DatetimeIndex = field(default_factory=lambda: _NO_DATES)
    revised: pd.DatetimeIndex = field(default_factory=lambda: _NO_DATES)
    filled: pd.DatetimeIndex = field(default_factory=lambda: _NO_DATES)
    lost: pd.DatetimeIndex = field(default_factory=lambda: _NO_DATES)
    lines: list[str] = field(default_factory=list)

    @property
    def refused(self) -> str | None:
        """Why a person should look before the file is written: baked dates the download lacks; None if there are none."""
        return f"{len(self.lost):,} baked dates are not in the download ({_dates_text(self.lost)})" if len(self.lost) else None

    @property
    def history_changed(self) -> bool:
        """A value revised, a date added within the bake, or baked dates withdrawn: more than new values at its end."""
        return bool(len(self.revised) or len(self.filled) or len(self.lost))


def _revision_line(day: pd.Timestamp, old: float, new: float) -> str:
    """One revised value: the two floats as written and the change, or which of them is a date without a value."""
    if pd.isna(old):
        return f"revised {day:%Y-%m-%d}: no value -> {float(new)!r}"
    if pd.isna(new):
        return f"revised {day:%Y-%m-%d}: {float(old)!r} -> no value"
    return f"revised {day:%Y-%m-%d}: {float(old)!r} -> {float(new)!r} ({new - old:+.6g})"


def bake_changes(old: pd.Series | None, new: pd.Series) -> SeriesChanges:
    """What re-baking one series changes, from its baked values (``old``; None: no file yet) to the download (``new``).

    Dates without a value (FRED's empty rows) are dates like the others; on
    one date two of them are the same, and one beside a value is a revision.
    """
    if old is None:
        return SeriesChanges(new_file=True, added=new.index, lines=[f"new file, {new.count():,} values"])
    lost = old.index.difference(new.index)
    kept = old.index.intersection(new.index)
    before, after = old.loc[kept].to_numpy(), new.loc[kept].to_numpy()
    revised = kept[(before != after) & ~(pd.isna(before) & pd.isna(after))]
    inserted = new.index.difference(old.index)
    added = inserted[inserted > old.index[-1]]
    filled = inserted[inserted <= old.index[-1]]
    changes = SeriesChanges(added=added, revised=revised, filled=filled, lost=lost)
    lines = [changes.refused] if changes.refused else []
    lines += [_revision_line(day, old[day], new[day]) for day in revised[:_REVISIONS_LISTED]]
    if len(revised) > _REVISIONS_LISTED:
        largest = (new.loc[revised] - old.loc[revised]).abs().max()
        lines.append(f"and {len(revised) - _REVISIONS_LISTED:,} more revised, to {revised[-1]:%Y-%m-%d}; the largest change {largest:.6g}")
    if len(filled):
        lines.append(f"{len(filled):,} values on dates within the bake that it lacked ({_dates_text(filled)})")
    lines.append(
        f"{len(added):,} new" + (f" ({added[0]:%Y-%m-%d} to {added[-1]:%Y-%m-%d})" if len(added) else "")
        + f", {len(revised):,} revised" + (f", {len(lost):,} withdrawn" if len(lost) else "")
    )
    changes.lines = lines
    return changes


@dataclass
class SeriesBake:
    """One series' bake (``_bake_live_series``): its file, what changed, and whether the file was written."""

    source: str
    code: str
    path: Path
    changes: SeriesChanges | None = None  # None: the download failed (``error``)
    error: str | None = None
    written: bool = False
    stand_in: str | None = None  # where the values came from, if not from the source itself (54.33, the ECB's)
    values: int = 0  # in the download
    last: pd.Timestamp | None = None  # the download's last date


def _bake_live_series(
    source: str,
    titles: dict[str, str],
    download: Callable[[str], pd.Series],
    comment: Callable[[str, str], str],
    folder: Path | None,
    accept_withdrawn: bool,
) -> list[SeriesBake]:
    """Bake each series of ``titles`` (code -> its title), whole, into ``ratesplot/data/SOURCE/``: the bake of every live source.

    ``download(code)`` asks the source for every value of one series,
    without missing days (and, FRED's, with the dates it lists without a
    value, as NaN); ``comment(code, title)`` is its file's comment.
    ``folder`` writes the files there instead. Each series is a file and is
    written on its own. One whose download fails keeps its file as it was;
    so does one whose download lacks baked dates (``SeriesChanges.refused``),
    unless ``accept_withdrawn``: the daily job (tools/rebake.py) writes it
    then, for a pull request a person merges or not. What changed in each
    file is printed, and returned, a ``SeriesBake`` per series.
    """
    results = []
    for code, title in titles.items():
        path = folder / f"{code}.csv" if folder is not None else baked.data_file(source, code)
        result = SeriesBake(source, code, path)
        results.append(result)
        try:
            new = download(code)
        except Exception as exc:
            result.error = str(exc) or type(exc).__name__
            print(f"  {code}: not baked ({result.error}); its file is left as it was.")
            continue
        result.values, result.last = new.count(), new.last_valid_index()
        old = baked.parse_series(path.read_text(encoding="utf-8"), code) if path.exists() else None
        result.changes = changes = bake_changes(old, new)
        if changes.refused and not accept_withdrawn:
            print(f"  {code}: not baked: {changes.refused}; its file is left as it was.")
            continue
        baked.write_series(path, new, comment(code, title))
        result.written = True
        print(f"  {code}: {new.count():,} values, {new.index[0]:%Y-%m-%d} to {new.last_valid_index():%Y-%m-%d}"
              + (f" ({len(new) - new.count():,} dates without one)" if new.hasnans else "") + f"; {changes.lines[-1]}")
        for line in changes.lines[:-1]:
            print(f"      {line}")
    return results


def _curve_for_the_bake(curve: uk_curves.Curve) -> pd.DataFrame:
    """Every day of one of the Bank's curves that it publishes or the bake holds: a column per chart column.

    The current month's file, which the Bank adds to each day, is read at
    every bake. The archive, 12 to 39 MB, holds the months finished, and is read
    only at the first bake of a month, or with a term not baked yet (Terry, 2026-10-28,
    decision 89: "We only poll for data we need"); it may lag the month's
    turn, so the days baked after its last are kept. Where it lags with days
    the bake has not either, the bake waits for them, the new month's days
    left out (``uk_curves.ARCHIVE_AWAITED`` at most): put in after later days,
    they would be a change of history, which a person has to merge.
    """
    latest = uk_curves.curve_latest(curve)
    bakes = {column: baked.read_series(BOE_BAKED_SOURCE, curve_code(column)) for column in curve.terms}
    known = {column: series for column, series in bakes.items() if series is not None}
    held = pd.DataFrame(known, columns=list(curve.terms), dtype=float) if known else latest.iloc[:0]
    this_month = latest.index.min() if not latest.empty else pd.Timestamp.now().normalize()
    if len(known) < len(curve.terms) or held.index.max().to_period("M") != this_month.to_period("M"):
        archive = uk_curves.curve_archive(curve)
        held = pd.concat([archive, held.loc[held.index > archive.index.max()]])
    held = held.loc[held.index < this_month]
    absent = uk_curves.trading_days_between(held.index.max(), this_month) if len(held) else ()
    if len(absent) and not latest.empty and latest.index.max() - this_month.replace(day=1) < uk_curves.ARCHIVE_AWAITED:
        print(f"      the Bank's archive has not yet its {curve.called}'s days from {absent[0]:%Y-%m-%d} to {absent[-1]:%Y-%m-%d}: baked to {held.index.max():%Y-%m-%d} until it has")
        return held.sort_index()
    return pd.concat([held, latest]).sort_index()


def bake_boe_history(folder: Path | None = None, *, accept_withdrawn: bool = False) -> list[SeriesBake]:
    """Bake every Bank of England series the program reads, whole, into ``ratesplot/data/boe/`` (batch 19.2).

    As every live source is baked (``_bake_live_series``: ``folder``,
    ``accept_withdrawn``, what is printed and returned). The terms of its
    curves (batch 13.3, 50.4) come from the Bank's Excel files, each curve's read once
    for all of them (``_curve_for_the_bake``), the others from its
    database. A failure of a curve's files keeps its terms' files as they were.
    """
    print("Baking the Bank of England's series …")
    of_a_curve = {curve_code(column): (curve, column) for curve in uk_curves.CURVES for column in curve.terms}
    read: dict[str, pd.DataFrame | Exception] = {}
    for curve in uk_curves.CURVES:
        try:
            read[curve.code] = _curve_for_the_bake(curve)
        except Exception as exc:
            read[curve.code] = exc

    def download(code: str) -> pd.Series:
        if code not in of_a_curve:
            return iadb_download(code)
        curve, column = of_a_curve[code]
        if isinstance(found := read[curve.code], Exception):
            raise found
        return found[column].dropna().rename(code)

    def comment(code: str, title: str) -> str:
        if code in of_a_curve:
            curve, _column = of_a_curve[code]
            how = {
                uk_curves.NOMINAL.code: "Worked out, not published: 200 (1 - D_n) / (D_0.5 + D_1 + ... + D_n), D_t = exp(-t z_t / 100), z_t the curve's spot yield at t years.\n",
                uk_curves.SWAPS.code: "Worked out, not published: 100 (exp(t z_t / 100) - 1) / t, z_t the curve's spot rate at t years.\n",
            }.get(curve.code, "")
            return (
                f"Bank of England yield curves, {code}: {title}.\n"
                f"{how}Every day the files of the Bank's {curve.called} give a value for that term, as they date it.\n"
                "Written by tools/bake_archives.py --only boe (ratesplot.bake), read by ratesplot.baked;\n"
                "not edited by hand."
            )
        return (
            f"Bank of England database (IADB), series {code}: {title}.\n"
            f"Every value the database gives from {BOE_IADB_FROM} on, dated as the database dates it.\n"
            "Written by tools/bake_archives.py --only boe (ratesplot.bake), read by ratesplot.baked;\n"
            "not edited by hand."
        )

    titles = {code: _BOE_SERIES_TITLES[code] for code in boe_baked_codes()}
    return _bake_live_series(BOE_BAKED_SOURCE, titles, download, comment, folder, accept_withdrawn)


# Each Bank of Canada Valet series the program reads, for its file's first
# line (Valet's own labels, read 2026-10-22). The benchmark yields are one
# group, asked for in one request. A series read but not named here stops the
# bake (KeyError).
_BOC_SERIES_TITLES = {
    "BD.CDN.2YR.DQ.YLD": "Government of Canada benchmark bond yield, 2-year; daily (group bond_yields_benchmark)",
    "BD.CDN.3YR.DQ.YLD": "Government of Canada benchmark bond yield, 3-year; daily (group bond_yields_benchmark)",
    "BD.CDN.5YR.DQ.YLD": "Government of Canada benchmark bond yield, 5-year; daily (group bond_yields_benchmark)",
    "BD.CDN.7YR.DQ.YLD": "Government of Canada benchmark bond yield, 7-year; daily (group bond_yields_benchmark)",
    "BD.CDN.10YR.DQ.YLD": "Government of Canada benchmark bond yield, 10-year; daily (group bond_yields_benchmark)",
    "BD.CDN.LONG.DQ.YLD": "Government of Canada benchmark bond yield, long-term; daily (group bond_yields_benchmark)",
    "BD.CDN.RRB.DQ.YLD": "Real Return Bonds yield, long-term; daily (group bond_yields_benchmark)",
    "TB.CDN.30D.MID": "Government of Canada treasury bills, 1-month, mid-market yield; daily",
    "TB.CDN.90D.MID": "Government of Canada treasury bills, 3-month, mid-market yield; daily",
    "TB.CDN.180D.MID": "Government of Canada treasury bills, 6-month, mid-market yield; daily",
    "TB.CDN.1Y.MID": "Government of Canada treasury bills, 1-year, mid-market yield; daily",
    "V80691303": "treasury bill auction, 3-month, average yield; every second week",
    "V122530": "Bank Rate; monthly",
    "V80691310": "Bank Rate; weekly",
    "CBC20210": "target for the overnight rate; daily",
    "AVG.INTWO": "CORRA, the Canadian Overnight Repo Rate Average; daily",
    "V80691335": "conventional mortgage, 5-year, chartered banks' posted rate; weekly",
    "V80691334": "conventional mortgage, 3-year, chartered banks' posted rate; weekly",
    "V80691333": "conventional mortgage, 1-year, chartered banks' posted rate; weekly",
    "BROKER_AVERAGE_5YR_VRM": "estimated 5-year variable mortgage rate, the brokers' average; weekly",
    "V80691311": "prime rate, chartered banks; weekly",
}


def boc_baked_codes() -> list[str]:
    """Every Bank of Canada Valet series the program reads: the benchmark yields and the bills (``cdn_data``), Bank Rate, the target, CORRA and the mortgage rates (``rates``)."""
    return sorted({
        *BOC_BENCHMARK_COLUMNS, BOC_3M_TBILL_SERIES, BOC_3M_AUCTION_SERIES, *BOC_BILL_SERIES.values(),
        CDN_BANK_RATE_SERIES, CDN_WEEKLY_BANK_RATE_SERIES, CDN_TARGET_SERIES, CDN_CORRA_SERIES, *CDN_MORTGAGE_SERIES.values(),
    })


def bake_boc_history(folder: Path | None = None, *, accept_withdrawn: bool = False) -> list[SeriesBake]:
    """Bake every Bank of Canada Valet series the program reads, whole, into ``ratesplot/data/boc/`` (batch 19.2).

    As every live source is baked (``_bake_live_series``: ``folder``,
    ``accept_withdrawn``, what is printed and returned). The benchmark
    yields come in one request for their group, made once; each of its
    series is then a file of its own.
    """
    print("Baking the Bank of Canada's Valet series …")
    try:
        group: pd.DataFrame | Exception = valet_group_download(BOC_BENCHMARK_GROUP)
    except Exception as exc:
        group = exc

    def download(code: str) -> pd.Series:
        if code not in BOC_BENCHMARK_COLUMNS:
            return valet_download(code).dropna()
        if isinstance(group, Exception):
            raise group
        if code not in group.columns:
            raise ValueError(f"Valet's group {BOC_BENCHMARK_GROUP} has no {code} column ({list(group.columns)})")
        return group[code].dropna()

    def comment(code: str, title: str) -> str:
        return (
            f"Bank of Canada Valet, series {code}: {title}.\n"
            f"Every value Valet gives from {BOC_VALET_FROM} on, dated as Valet dates it.\n"
            "Written by tools/bake_archives.py --only boc (ratesplot.bake), read by ratesplot.baked;\n"
            "not edited by hand."
        )

    titles = {code: _BOC_SERIES_TITLES[code] for code in boc_baked_codes()}
    return _bake_live_series(BOC_BAKED_SOURCE, titles, download, comment, folder, accept_withdrawn)


# Each FRED series the program reads, for its file's first line: FRED's own
# title and frequency, read from each series' page 2026-10-22. A series read
# but not named here stops the bake (KeyError).
_FRED_SERIES_TITLES = {
    **{code: f"{whose} consumption expenditures and gross investment, chain-type price index, 2017 = 100; {often}"
       for whose, codes in (("Government", LEVEL_PRICE_SERIES[GENERAL_LEVEL]), ("Federal government", LEVEL_PRICE_SERIES["f"]), ("State and local government", LEVEL_PRICE_SERIES["n"]))
       for code, often in zip(codes, ("quarterly, seasonally adjusted", "yearly"))},  # what each level of government pays (58.2)
    "DGS1MO": "Market Yield on U.S. Treasury Securities at 1-Month Constant Maturity, Quoted on an Investment Basis; daily",
    "DGS3MO": "Market Yield on U.S. Treasury Securities at 3-Month Constant Maturity, Quoted on an Investment Basis; daily",
    "DGS6MO": "Market Yield on U.S. Treasury Securities at 6-Month Constant Maturity, Quoted on an Investment Basis; daily",
    "DGS1": "Market Yield on U.S. Treasury Securities at 1-Year Constant Maturity, Quoted on an Investment Basis; daily",
    "DGS2": "Market Yield on U.S. Treasury Securities at 2-Year Constant Maturity, Quoted on an Investment Basis; daily",
    "DGS3": "Market Yield on U.S. Treasury Securities at 3-Year Constant Maturity, Quoted on an Investment Basis; daily",
    "DGS5": "Market Yield on U.S. Treasury Securities at 5-Year Constant Maturity, Quoted on an Investment Basis; daily",
    "DGS7": "Market Yield on U.S. Treasury Securities at 7-Year Constant Maturity, Quoted on an Investment Basis; daily",
    "DGS10": "Market Yield on U.S. Treasury Securities at 10-Year Constant Maturity, Quoted on an Investment Basis; daily",
    "DGS20": "Market Yield on U.S. Treasury Securities at 20-Year Constant Maturity, Quoted on an Investment Basis; daily",
    "DGS30": "Market Yield on U.S. Treasury Securities at 30-Year Constant Maturity, Quoted on an Investment Basis; daily",
    "DFII5": "Market Yield on U.S. Treasury Securities at 5-Year Constant Maturity, Quoted on an Investment Basis, Inflation-Indexed; daily",
    "DFII7": "Market Yield on U.S. Treasury Securities at 7-Year Constant Maturity, Quoted on an Investment Basis, Inflation-Indexed; daily",
    "DFII10": "Market Yield on U.S. Treasury Securities at 10-Year Constant Maturity, Quoted on an Investment Basis, Inflation-Indexed; daily",
    "DFII20": "Market Yield on U.S. Treasury Securities at 20-Year Constant Maturity, Quoted on an Investment Basis, Inflation-Indexed; daily",
    "DFII30": "Market Yield on U.S. Treasury Securities at 30-Year Constant Maturity, Quoted on an Investment Basis, Inflation-Indexed; daily",
    "GFDEBTN": "Federal Debt: Total Public Debt; quarterly, end of period",
    "SLGSDODNS": "State and Local Governments; Debt Securities and Loans; Liability, Level; quarterly, end of period",
    "A180RC1Q027SBEA": "Government current expenditures: Interest payments; quarterly",
    "A091RC1Q027SBEA": "Federal government current expenditures: Interest payments; quarterly",
    "B111RC1Q027SBEA": "State and local government current receipts: Interest payments; quarterly",
    "W756RC1A027NBEA": "State government current expenditures: Interest payments; annual",
    "W856RC1A027NBEA": "Local government current expenditures: Interest payments; annual",
    "GDP": "Gross Domestic Product; quarterly",
    "B230RC0Q173SBEA": "Population; quarterly",
    "CPIAUCNS": "Consumer Price Index for All Urban Consumers: All Items in U.S. City Average; monthly, not seasonally adjusted",
    "CPIAUCSL": "Consumer Price Index for All Urban Consumers: All Items in U.S. City Average; monthly, seasonally adjusted",
    "FEDFUNDS": "Federal Funds Effective Rate; monthly",
    "DFEDTAR": "Federal Funds Target Rate (DISCONTINUED); daily, 7-day",
    "DFEDTARL": "Federal Funds Target Range - Lower Limit; daily, 7-day",
    "DFEDTARU": "Federal Funds Target Range - Upper Limit; daily, 7-day",
    "DFF": "Federal Funds Effective Rate; daily, 7-day",
    "MORTGAGE30US": "30-Year Fixed Rate Mortgage Average in the United States; weekly, ending Thursday",
    "MORTGAGE15US": "15-Year Fixed Rate Mortgage Average in the United States; weekly, ending Thursday",
    "DPRIME": "Bank Prime Loan Rate; daily",
    "NGDPSAXDCCAQ": "Nominal Gross Domestic Product (GDP) for Canada; quarterly",
    # The exchange rates (batch 18.3, ``fx``), read from each series' page 2026-10-23.
    "DEXCAUS": "Canadian Dollars to U.S. Dollar Spot Exchange Rate; daily",
    "DEXUSUK": "U.S. Dollars to U.K. Pound Sterling Spot Exchange Rate; daily",
    "DEXUSEU": "U.S. Dollars to Euro Spot Exchange Rate; daily",
    "EXGEUS": "German Deutsche Marks to U.S. Dollar Spot Exchange Rate (DISCONTINUED); monthly",
    # Japan (batch 14.3, decision 188): the yen, GDP and the population, read from each series' page 2026-11-26.
    "DEXJPUS": "Japanese Yen to U.S. Dollar Spot Exchange Rate; daily",
    "JPNNGDP": "Gross Domestic Product for Japan (billions of yen, seasonally adjusted annual rate); quarterly",
    "POPTOTJPA647NWDB": "Population, Total for Japan; annual",
    # The BIS's (batch 54.37, decision 253), each read from its notes 2026-12-23.
    "QJPGANXDCA": "Nominal Total Credit to General Government, Adjusted for Breaks, for Japan (billions of yen; the BIS's); quarterly, end of quarter",
    "QAUGANXDCA": "Nominal Total Credit to General Government, Adjusted for Breaks, for Australia (billions of Australian dollars; the BIS's); quarterly, end of quarter",
    # Debt at market value (batch 54.55), and at face value for the comparison of the two, read from FRED's own words of each
    # series 2026-12-26; the federal debt's market value the Dallas Fed's.
    "QAUGAMXDCA": "Total Credit to General Government, Adjusted for Breaks, for Australia (billions of Australian dollars; the BIS's); quarterly, end of quarter",
    "QCAGAMXDCA": "Total Credit to General Government, Adjusted for Breaks, for Canada (billions of Canadian dollars; the BIS's); quarterly, end of quarter",
    "QCAGANXDCA": "Nominal Total Credit to General Government, Adjusted for Breaks, for Canada (billions of Canadian dollars; the BIS's); quarterly, end of quarter",
    "QCHGAMXDCA": "Total Credit to General Government, Adjusted for Breaks, for Switzerland (billions of francs; the BIS's); quarterly, end of quarter",
    "QDEGAMXDCA": "Total Credit to General Government, Adjusted for Breaks, for Germany (billions of euros; the BIS's); quarterly, end of quarter",
    "QDEGANXDCA": "Nominal Total Credit to General Government, Adjusted for Breaks, for Germany (billions of euros; the BIS's); quarterly, end of quarter",
    "QDKGAMXDCA": "Total Credit to General Government, Adjusted for Breaks, for Denmark (billions of Danish kroner; the BIS's); quarterly, end of quarter",
    "QDKGANXDCA": "Nominal Total Credit to General Government, Adjusted for Breaks, for Denmark (billions of Danish kroner; the BIS's); quarterly, end of quarter",
    "QESGAMXDCA": "Total Credit to General Government, Adjusted for Breaks, for Spain (billions of euros; the BIS's); quarterly, end of quarter",
    "QESGANXDCA": "Nominal Total Credit to General Government, Adjusted for Breaks, for Spain (billions of euros; the BIS's); quarterly, end of quarter",
    "QFIGAMXDCA": "Total Credit to General Government, Adjusted for Breaks, for Finland (billions of euros; the BIS's); quarterly, end of quarter",
    "QFIGANXDCA": "Nominal Total Credit to General Government, Adjusted for Breaks, for Finland (billions of euros; the BIS's); quarterly, end of quarter",
    "QFRGAMXDCA": "Total Credit to General Government, Adjusted for Breaks, for France (billions of euros; the BIS's); quarterly, end of quarter",
    "QFRGANXDCA": "Nominal Total Credit to General Government, Adjusted for Breaks, for France (billions of euros; the BIS's); quarterly, end of quarter",
    "QGBGAMXDCA": "Total Credit to General Government, Adjusted for Breaks, for United Kingdom (billions of pounds; the BIS's); quarterly, end of quarter",
    "QGBGANXDCA": "Nominal Total Credit to General Government, Adjusted for Breaks, for United Kingdom (billions of pounds; the BIS's); quarterly, end of quarter",
    "QIEGAMXDCA": "Total Credit to General Government, Adjusted for Breaks, for Ireland (billions of euros; the BIS's); quarterly, end of quarter",
    "QIEGANXDCA": "Nominal Total Credit to General Government, Adjusted for Breaks, for Ireland (billions of euros; the BIS's); quarterly, end of quarter",
    "QITGAMXDCA": "Total Credit to General Government, Adjusted for Breaks, for Italy (billions of euros; the BIS's); quarterly, end of quarter",
    "QITGANXDCA": "Nominal Total Credit to General Government, Adjusted for Breaks, for Italy (billions of euros; the BIS's); quarterly, end of quarter",
    "QJPGAMXDCA": "Total Credit to General Government, Adjusted for Breaks, for Japan (billions of yen; the BIS's); quarterly, end of quarter",
    "QNLGAMXDCA": "Total Credit to General Government, Adjusted for Breaks, for Netherlands (billions of euros; the BIS's); quarterly, end of quarter",
    "QNLGANXDCA": "Nominal Total Credit to General Government, Adjusted for Breaks, for Netherlands (billions of euros; the BIS's); quarterly, end of quarter",
    "QNOGAMXDCA": "Total Credit to General Government, Adjusted for Breaks, for Norway (billions of Norwegian kroner; the BIS's); quarterly, end of quarter",
    "QNOGANXDCA": "Nominal Total Credit to General Government, Adjusted for Breaks, for Norway (billions of Norwegian kroner; the BIS's); quarterly, end of quarter",
    "QPTGAMXDCA": "Total Credit to General Government, Adjusted for Breaks, for Portugal (billions of euros; the BIS's); quarterly, end of quarter",
    "QPTGANXDCA": "Nominal Total Credit to General Government, Adjusted for Breaks, for Portugal (billions of euros; the BIS's); quarterly, end of quarter",
    "QSEGAMXDCA": "Total Credit to General Government, Adjusted for Breaks, for Sweden (billions of Swedish kronor; the BIS's); quarterly, end of quarter",
    "QSEGANXDCA": "Nominal Total Credit to General Government, Adjusted for Breaks, for Sweden (billions of Swedish kronor; the BIS's); quarterly, end of quarter",
    "QCZGAMXDCA": "Total Credit to General Government, Adjusted for Breaks, for Czechia (billions of Czech koruny; the BIS's); quarterly, end of quarter",
    "QCZGANXDCA": "Nominal Total Credit to General Government, Adjusted for Breaks, for Czechia (billions of Czech koruny; the BIS's); quarterly, end of quarter",
    "QHUGAMXDCA": "Total Credit to General Government, Adjusted for Breaks, for Hungary (billions of Hungarian forints; the BIS's); quarterly, end of quarter",
    "QPLGAMXDCA": "Total Credit to General Government, Adjusted for Breaks, for Poland (billions of Polish zlotys; the BIS's); quarterly, end of quarter",
    "QPLGANXDCA": "Nominal Total Credit to General Government, Adjusted for Breaks, for Poland (billions of Polish zlotys; the BIS's); quarterly, end of quarter",
    "QUSGAMXDCA": "Total Credit to General Government, Adjusted for Breaks, for United States (billions of dollars; the BIS's); quarterly, end of quarter",
    "QUSGANXDCA": "Nominal Total Credit to General Government, Adjusted for Breaks, for United States (billions of dollars; the BIS's); quarterly, end of quarter",
    US_FEDERAL_MARKET_VALUE_SERIES_ID: "Market Value of Gross Federal Debt (billions of dollars; the Dallas Fed's, each month's last business day); monthly",
    "DEXUSAL": "U.S. Dollars to Australian Dollar Spot Exchange Rate; daily",
    "DEXDNUS": "Danish Kroner to U.S. Dollar Spot Exchange Rate; daily",
    "DEXNOUS": "Norwegian Kroner to U.S. Dollar Spot Exchange Rate; daily",
    "POPTOTAUA647NWDB": "Population, Total for Australia; annual",
    # South Korea (batch 14.3, decision 260), read from FRED's own words of each series 2026-12-24.
    "DEXKOUS": "South Korean Won to U.S. Dollar Spot Exchange Rate; daily",
    "CCUSMA02KRM618N": "Currency Conversions: US Dollar Exchange Rate: Average of Daily Rates: National Currency: USD for Korea; monthly",
    "IRLTLT01KRM156N": "Interest Rates: Long-Term Government Bond Yields: 10-Year: Main (Including Benchmark) for Korea; monthly",
    "IRSTCI01KRM156N": "Interest Rates: Immediate Rates (< 24 Hours): Call Money/Interbank Rate: Total for Korea; monthly",
    KR_DEBT_SERIES: "Total Credit to General Government, Adjusted for Breaks, for Korea (billions of won, at market value; the BIS's); quarterly, end of quarter",
    "NGDPNSAXDCKRQ": "Nominal Gross Domestic Product (GDP) for Republic of Korea (millions of won, not seasonally adjusted); quarterly",
    KR_POPULATION_SERIES: "Population, Total for Republic of Korea; annual",
    # India (batch 14.3, decision 264), read from FRED's own words of each series 2026-12-24.
    "DEXINUS": "Indian Rupees to U.S. Dollar Spot Exchange Rate; daily",
    "INDIRLTLT01STM": "Interest Rates: Long-Term Government Bond Yields: 10-Year: Main (Including Benchmark) for India; monthly",
    "INTGSBINM193N": "Interest Rates, Government Securities, Government Bonds for India (the IMF's, stopped 2017-05); monthly",
    IN_DEBT_SERIES: "Nominal Total Credit to General Government, Adjusted for Breaks, for India (billions of rupees; the BIS's); quarterly, end of quarter",
    "NGDPNSAXDCINQ": "Nominal Gross Domestic Product (GDP) for India (millions of rupees, not seasonally adjusted); quarterly",
    IN_OLDER_GDP_SERIES: "National Accounts: GDP by Expenditure: Current Prices: Gross Domestic Product: Total for India (rupees, seasonally adjusted, stopped 2023-Q3); quarterly",
    IN_POPULATION_SERIES: "Population, Total for India; annual",
    # China (batch 14.3, decision 271), read from FRED's own words of each series 2026-12-24.
    "DEXCHUS": "Chinese Yuan Renminbi to U.S. Dollar Spot Exchange Rate; daily",
    CN_IMF_DEBT_SERIES: "Nominal Total Credit to General Government, Adjusted for Breaks, for China (billions of yuan; the BIS's, from the IMF staff's yearly estimates and forecast, straight lines between); quarterly, end of quarter",
    CN_POPULATION_SERIES: "Population, Total for China; annual",
    # Mexico (batch 14.3).
    "DEXMXUS": "Mexican Pesos to U.S. Dollar Spot Exchange Rate; daily",
    mx_data.MX_FEDERAL_DEBT_SERIES: "Nominal Total Credit to General Government, Adjusted for Breaks, for Mexico (billions of pesos; the BIS's, whose figure is the federal government's alone); quarterly, end of quarter",
    mx_data.MX_POPULATION_SERIES: "Population, Total for Mexico; annual",
    # South Africa (batch 14.3).
    "DEXSFUS": "South African Rand to U.S. Dollar Spot Exchange Rate (the commercial rand); daily",
    "CCUSMA02ZAM618N": "Currency Conversions: US Dollar Exchange Rate: Average of Daily Rates: National Currency: USD for South Africa; monthly",
    "IRLTLT01ZAM156N": "Interest Rates: Long-Term Government Bond Yields: 10-Year: Main (Including Benchmark) for South Africa (bonds of 10 years and over, later 10 to 15); monthly",
    za_data.ZA_DEBT_SERIES: "Nominal Total Credit to General Government, Adjusted for Breaks, for South Africa (billions of rand; the BIS's, whose figure is the national government's alone); quarterly, end of quarter",
    za_data.ZA_OLDER_GDP_SERIES: "National Accounts: GDP by Expenditure: Current Prices: Gross Domestic Product: Total for South Africa (rand, seasonally adjusted, stopped 2023-Q3); quarterly",
    za_data.ZA_POPULATION_SERIES: "Population, Total for South Africa; annual",
    # Brazil (batch 14.3).
    "DEXBZUS": "Brazilian Reais to U.S. Dollar Spot Exchange Rate; daily",
    br_data.BR_DEBT_SERIES: "Nominal Total Credit to General Government, Adjusted for Breaks, for Brazil (billions of reais; every Treasury bond its central bank holds in it); quarterly, end of quarter",
    br_data.BR_POPULATION_SERIES: "Population, Total for Brazil; annual",
    # Switzerland (batch 14.3).
    "DEXSZUS": "Swiss Francs to U.S. Dollar Spot Exchange Rate; daily",
    ch_data.OLDER_YIELD: "Interest Rates: Long-Term Government Bond Yields: 10-Year: Main (Including Benchmark) for Switzerland (ratesplot draws it to 1987-12); monthly",
    ch_data.CH_DEBT_SERIES: "Nominal Total Credit to General Government, Adjusted for Breaks, for Switzerland (billions of francs; the BIS's, to 2007 on straight lines between the year ends); quarterly, end of quarter",
    ch_data.CH_POPULATION_SERIES: "Population, Total for Switzerland; annual",
    # Sweden (batch 14.3).
    "DEXSDUS": "Swedish Kronor to U.S. Dollar Spot Exchange Rate; daily",
    # New Zealand (batch 14.3).
    "DEXUSNZ": "U.S. Dollars to New Zealand Dollar Spot Exchange Rate; daily",
    nz_data.NZ_YIELD_SERIES["10-Year"]: "Interest Rates: Long-Term Government Bond Yields: 10-Year: Main (Including Benchmark) for New Zealand; monthly",
    nz_data.NZ_DEBT_SERIES: "Nominal Total Credit to General Government, Adjusted for Breaks, for New Zealand (billions of dollars; the BIS's); quarterly, end of quarter",
    nz_data.NZ_POPULATION_SERIES: "Population, Total for New Zealand; annual",
    # Iceland (batch 14.3).
    "CCUSMA02ISM618N": "Currency Conversions: US Dollar Exchange Rate: Average of Daily Rates: National Currency: USD for Iceland; monthly",
    is_data.IS_MEDIUM_YIELD_SERIES: "Interest Rates: Medium-Term Government Bond Yields: 2 to 9-Year for Iceland (stopped 2022-08); monthly",
    is_data.IS_REAL_YIELD_OECD_SERIES: "Interest Rates: Long-Term Government Bond Yields: 10-Year: Main (Including Benchmark) for Iceland (index-linked, stopped 2022-08); monthly",
    is_data.IS_OVERNIGHT_SERIES: "Interest Rates: Immediate Rates (< 24 Hours): Call Money/Interbank Rate for Iceland; monthly",
    is_data.IS_POPULATION_SERIES: "Population, Total for Iceland; annual",
    # The balance of payments (batch 23, ``payments``), read from each series' page 2026-11-11.
    "IEAX": "Exports of goods and services and income receipts (credits); quarterly",
    "IEAM": "Imports of goods and services and income receipts (debits); quarterly",
    "IEAXGS": "Exports of goods and services; quarterly",
    "IEAMGS": "Imports of goods and services; quarterly",
    "BOPTEXP": "Exports of Goods and Services, Balance of Payments Basis; monthly",  # these two read 2026-12-22 (9.48)
    "BOPTIMP": "Imports of Goods and Services: Balance of Payments Basis; monthly",
    "BOPX": "Exports of Goods, Services and Income (DISCONTINUED); quarterly",
    "BOPM": "Imports of Goods, Services, and Income (DISCONTINUED); quarterly",
    "BOPXGS": "Exports of Goods and Services (DISCONTINUED); quarterly",
    "BOPMGS": "Imports of Goods and Services (DISCONTINUED); quarterly",
    NBER_SILVER_SERIES: "Price of Silver for London, Great Britain (dollars per fine ounce; the NBER's, ended 1933); annual",
    "BOPBCA": "Balance on Current Account (DISCONTINUED); quarterly",
    # The EIA's spot prices of energy (56.2, ``commodities``), read from FRED's own words of each series 2026-12-28.
    "DCOILWTICO": "Crude Oil Prices: West Texas Intermediate (WTI) - Cushing, Oklahoma (dollars per barrel; the U.S. Energy Information Administration's); daily",
    "DCOILBRENTEU": "Crude Oil Prices: Brent - Europe (dollars per barrel; the U.S. Energy Information Administration's); daily",
    "DGASNYH": "Conventional Gasoline Prices: New York Harbor, Regular (dollars per gallon; the U.S. Energy Information Administration's); daily",
    "DDFUELNYH": "Ultra-Low-Sulfur No. 2 Diesel Fuel Prices: New York Harbor (dollars per gallon; the U.S. Energy Information Administration's); daily",
    "DHHNGSP": "Henry Hub Natural Gas Spot Price (dollars per million BTU; the U.S. Energy Information Administration's); daily",
    # The euro area's nations after Germany (``euro_data``): the national consumer prices before 1996 (batch 14.3's
    # third stage) and the 10-year yield (its fourth; Portugal's from BPstat since 9.13, none on FRED), each read from
    # its page (France's 2026-11-21 and 2026-11-22).
    **{nation.cpi_history_series: f"Consumer Price Indices (CPIs, HICPs), COICOP 1999: Consumer Price Index: Total for {nation.name}; monthly"
       for nation in EUROSTAT_NATIONS.values() if nation.cpi_history_series is not None},
    **{code: f"Interest Rates: Long-Term Government Bond Yields: 10-Year: Main (Including Benchmark) for {nation.name}; monthly"
       for nation in EUROSTAT_NATIONS.values() for code in nation.yield_series.values()},
    # A nation's debt before Eurostat's quarters (``EuroNation.older_debt``: Hungary's, batch 14.3).
    **{nation.older_debt[0]: f"Nominal Total Credit to General Government, Adjusted for Breaks, for {nation.name} (billions, in its own money; the BIS's; the nation's debt is drawn from it to {nation.older_debt[1]:%Y-%m}); quarterly, end of quarter"
       for nation in EUROSTAT_NATIONS.values() if nation.older_debt is not None},
}


def fred_baked_codes() -> list[str]:
    """Every FRED series the program reads: the yields, debt, interest, GDP, population and consumer prices (``us_data``), the policy, mortgage and prime rates (``rates``), Canada's GDP (``cdn_data``, when Statistics Canada fails), the exchange rates (``fx``, batch 18.3), the balance of payments (``payments``, batch 23), and each euro-area nation's consumer prices before 1996 (``euro_data``, batch 14.3's third stage) and its yield (the fourth stage); South Korea's (``kr_data``, decision 260), India's (``in_data``, decision 264) China's (``cn_data``, decision 271), Mexico's (``mx_data``), South Africa's (``za_data``), Brazil's (``br_data``) and Switzerland's (``ch_data``)."""
    return sorted({
        *US_YIELD_SERIES.values(), US_DEBT_SERIES_ID, US_STATE_LOCAL_DEBT_SERIES_ID, US_INTEREST_SERIES_ID,
        US_FEDERAL_INTEREST_SERIES_ID, US_STATE_LOCAL_INTEREST_SERIES_ID, US_STATE_INTEREST_SERIES_ID,
        US_LOCAL_INTEREST_SERIES_ID, US_GDP_SERIES_ID, US_POPULATION_SERIES_ID, US_CPI_SERIES_ID, US_CPI_SA_SERIES_ID,
        *LEVEL_PRICE_CODES, US_MONTHLY_EFFECTIVE_SERIES, US_TARGET_SERIES, *US_TARGET_RANGE_SERIES, US_MARKET_SERIES, *US_MORTGAGE_SERIES.values(),
        FRED_CDN_GDP_SERIES, *FX_SERIES, *SPOT_SERIES.values(),
        *(code for pair in (*US_PAYMENTS_SERIES.values(), *US_OLD_PAYMENTS_SERIES.values()) for code in pair), US_OLD_BALANCE_SERIES,
        *US_MONTHLY_TRADE_SERIES,
        *(code for nation in EUROSTAT_NATIONS.values() for code in (*([nation.cpi_history_series] if nation.cpi_history_series is not None else []), *nation.yield_series.values(), *([nation.older_debt[0]] if nation.older_debt is not None else []))),
        *MARKET_VALUE_FRED_SERIES, US_FEDERAL_MARKET_VALUE_SERIES_ID,
        NBER_SILVER_SERIES, JP_GDP_SERIES, JP_FACE_VALUE_DEBT_SERIES, JP_POPULATION_SERIES, AU_FACE_VALUE_DEBT_SERIES, AU_POPULATION_SERIES,
        *KR_FRED_SERIES, *IN_FRED_SERIES, *CN_FRED_SERIES, *mx_data.MX_FRED_SERIES, *za_data.ZA_FRED_SERIES, *br_data.BR_FRED_SERIES, *ch_data.CH_FRED_SERIES, *nz_data.NZ_FRED_SERIES, *is_data.IS_FRED_SERIES,
    })


def bake_fred_history(folder: Path | None = None, *, accept_withdrawn: bool = False) -> list[SeriesBake]:
    """Bake every FRED series the program reads, whole, into ``ratesplot/data/fred/`` (batch 19.2).

    As every live source is baked (``_bake_live_series``: ``folder``,
    ``accept_withdrawn``, what is printed and returned). Each series is
    FRED's every row, dated as FRED dates it, the dates FRED lists without a
    value included (each market holiday in the daily yields and the prime
    rate; 1946 to 1951 in state and local debt): the U.S. yields' gap-filling
    counts them (``us_data._US_YIELD_FILL_ROWS``). Measured 2026-10-22, for
    all 28 series: FRED's answer from a date is the whole series from the
    period holding that date on, blank rows included.
    """
    print("Baking the FRED series …")

    def download(code: str) -> pd.Series:
        return fetch_fred_csv(code).set_index(DATE_COLUMN)[code].astype(float)

    def comment(code: str, title: str) -> str:
        return (
            f"FRED (Federal Reserve Bank of St. Louis), series {code}: {title}.\n"
            "Every row FRED gives, dated as FRED dates it (a month, quarter or year by its first day);\n"
            "a row without a value is a date FRED lists without one.\n"
            "Written by tools/bake_archives.py --only fred (ratesplot.bake), read by ratesplot.baked;\n"
            "not edited by hand."
        )

    titles = {code: _FRED_SERIES_TITLES[code] for code in fred_baked_codes()}
    return _bake_live_series(FRED_BAKED_SOURCE, titles, download, comment, folder, accept_withdrawn)


# Each ECB Data Portal series the program reads, by its file's name (its flow
# and key), for the file's first line: the ECB's own title (TITLE), with the
# area where the title leaves it out, and the frequency (FREQ), read from each
# series' answer 2026-10-22. A series read but not named here stops the bake (KeyError).
# The euro-area nations' mortgage bands (``rates.EURO_MORTGAGE_SERIES``) in the words of the ECB's titles, read from each
# series' answer (France's 2026-11-22, Portugal's variable rate and Italy's bands the same day, Spain's and the
# Netherlands' 2026-11-23, Finland's, Ireland's and Denmark's 2026-12-10).
_EURO_MORTGAGE_BANDS = {
    "1-5": "fixation period of over one & up to five years",
    "5-10": "fixation period of over five & up to ten years",
    "over10": "fixation period of over ten years",
    "var": "variable rate and fixation period of up to one year",
}
_EURO_RATE_NAMES = {"PLN": "Polish zloty", "CZK": "Czech koruna", "HUF": "Hungarian forint", "RON": "Romanian leu", "USD": "US dollar"}
_ECB_SERIES_TITLES = {
    f"{ECB_ANNUAL_DEBT[0]}.{ECB_ANNUAL_DEBT[1]}": "Government debt (consolidated), Germany, general government; annual",
    f"{DE_POLICY_FIXED[0]}.{DE_POLICY_FIXED[1]}":
        "Main refinancing operations - fixed rate tenders (fixed rate) (date of changes) - Level; on the days it changed",
    f"{DE_POLICY_MINIMUM_BID[0]}.{DE_POLICY_MINIMUM_BID[1]}":
        "ECB Main refinancing operations - variable rate tenders (minimun bid rate) (date of changes) - Level; "
        "on the days it changed, 2000 to 2008",
    f"{DE_EONIA[0]}.{DE_EONIA[1]}":
        "Rate for the overnight maturity calculated as the euro short-term rate plus a spread of 8.5 basis points "
        "(EONIA); daily, 1999 to 2021",
    f"{DE_ESTR[0]}.{DE_ESTR[1]}": "Euro short-term rate (€STR); business days",
    f"{DE_MORTGAGE_FLOW}.{DE_MORTGAGE_SERIES['1-5']}":
        "Bank interest rates - loans to households for house purchase with an interest rate fixation period of "
        "over one & up to five years (new business), Germany; monthly",
    f"{DE_MORTGAGE_FLOW}.{DE_MORTGAGE_SERIES['5-10']}":
        "Bank interest rates - loans to households for house purchase with an interest rate fixation period of "
        "over five & up to ten years (new business), Germany; monthly",
    f"{DE_MORTGAGE_FLOW}.{DE_MORTGAGE_SERIES['over10']}":
        "Bank interest rates - loans to households for house purchase with an interest rate fixation period of "
        "over ten years (new business), Germany; monthly",
    # 9.8 (decision 176): Germany's variable rate, in the words of its answer (2026-11-22).
    f"{DE_MORTGAGE_FLOW}.{DE_MORTGAGE_SERIES['var']}":
        f"Bank interest rates on loans to households for house purchase, {_EURO_MORTGAGE_BANDS['var']} (new business), Germany; monthly",
    # The euro area's nations after Germany (batch 14.3's fourth stage, ``euro_data``, ``rates``), read from each
    # series' answer (France's 2026-11-22).
    **{f"{nation.ecb_annual_debt[0]}.{nation.ecb_annual_debt[1]}": f"Government debt (consolidated), {nation.name}, general government; annual"
       for nation in EUROSTAT_NATIONS.values() if nation.ecb_annual_debt is not None},
    **{f"{DE_MORTGAGE_FLOW}.{code}":
       f"Bank interest rates on loans to households for house purchase, {_EURO_MORTGAGE_BANDS[term]} (new business), {nation.name}; monthly"
       for key, nation in EUROSTAT_NATIONS.items() if key in EURO_MORTGAGE_SERIES for term, code in EURO_MORTGAGE_SERIES[key].items()},
    # The euro's reference rates in the four currencies read at the ECB, and in U.S. dollars (batch 14.3, ``fx``).
    **{f"{ECB_EXCHANGE_RATES_FLOW}.{key}": f"ECB reference exchange rate, {_EURO_RATE_NAMES[currency]}/Euro, 2:15 pm (C.E.T.); daily" for currency, key in ECB_RATES_READ.items()},
}


def ecb_baked_series() -> dict[str, tuple[str, str, str]]:
    """Every ECB Data Portal series the program reads, by its file's name (``FLOW.KEY``): its flow, key and unit. The annual debt (``de_data``, ``euro_data``); the policy, market and mortgage rates (``rates``), Germany's and each euro-area nation's after it; and the exchange rates read there (``fx``)."""
    series = [ECB_ANNUAL_DEBT, DE_POLICY_FIXED, DE_POLICY_MINIMUM_BID, DE_EONIA, DE_ESTR,
              *(nation.ecb_annual_debt for nation in EUROSTAT_NATIONS.values() if nation.ecb_annual_debt is not None),
              *((DE_MORTGAGE_FLOW, key, DE_MORTGAGE_UNIT)
                for key in (*DE_MORTGAGE_SERIES.values(), *(code for bands in EURO_MORTGAGE_SERIES.values() for code in bands.values()))),
              *((ECB_EXCHANGE_RATES_FLOW, key, currency) for currency, key in ECB_RATES_READ.items())]
    return {f"{flow}.{key}": (flow, key, unit) for flow, key, unit in sorted(series)}


def ecb_baked_codes() -> list[str]:
    """The names of the ECB's baked files (``ecb_baked_series``), ``FLOW.KEY``."""
    return sorted(ecb_baked_series())


# The flows in the order the bake asks for them: the daily rates first, the stopped EONIA last.
_ECB_FLOWS_ASKED = ("EST", "FM", "EXR", "MIR", "GFS", "EON")


def _ecb_by_flow(series: dict[str, tuple[str, str, str]], seconds: float) -> dict[str, pd.Series | Exception]:
    """Every value of each of ``series`` (``ecb_baked_series``), asked of the ECB a flow at a time (54.33): six requests in place of 73; or the failure.

    A flow the ECB does not answer in ``ECB_BAKE_TIMEOUT_SECONDS`` goes to
    the end of the line and is asked for again, after a pause, until each is
    had or ``seconds`` have passed: no request is begun after that, so the
    pass ends within one wait of it. A refusal of the request itself (a 404)
    is not made again.
    """
    flows: dict[str, dict[str, str]] = {}
    for code, (flow, key, _unit) in series.items():
        flows.setdefault(flow, {})[code] = key
    units: dict[str, dict[str, str]] = {}
    for flow, key, unit in series.values():
        units.setdefault(flow, {})[key] = unit
    answers: dict[str, dict[str, pd.Series] | Exception] = {}
    line = sorted(flows, key=_ECB_FLOWS_ASKED.index)
    began = time.monotonic()
    while line and (not answers or time.monotonic() - began < seconds):
        flow = line.pop(0)
        if flow in answers:  # asked before, not answered
            time.sleep(ECB_BAKE_PAUSE_SECONDS)
        http.ask_again(ECB_HOST)  # another flow's silence is not this one's
        try:
            answers[flow] = ecb_download_together(flow, list(flows[flow].values()), units[flow], timeout=ECB_BAKE_TIMEOUT_SECONDS)
        except Exception as failure:  # noqa: BLE001 - reported with each of its series
            answers[flow] = failure
            if http.may_pass(failure):
                print(f"  ECB flow {flow}: {failure}; to be asked again")
                line.append(flow)
    found: dict[str, pd.Series | Exception] = {}
    for flow, keys in flows.items():
        answer = answers.get(flow, TimeoutError(f"not asked for: the ECB had taken {seconds:.0f} s over the others"))
        for code, key in keys.items():
            if isinstance(answer, Exception):
                found[code] = answer
            else:
                found[code] = answer.get(key, ValueError(f"the ECB gave no values of {code} among {len(answer)} series asked together"))
    return found


def bake_ecb_history(
    folder: Path | None = None, *, accept_withdrawn: bool = False, only: Collection[str] | None = None, copies: bool = False
) -> list[SeriesBake]:
    """Bake every ECB Data Portal series the program reads, whole, into ``ratesplot/data/ecb/`` (batch 19.2).

    ``only`` bakes those series alone, and ``copies`` takes a series the ECB
    does not give from its stand-in (``ecb_stand_ins``): the daily job's
    second pass (54.33, ``tools/rebake.py``), after every other source.

    As every live source is baked (``_bake_live_series``: ``folder``,
    ``accept_withdrawn``, what is printed and returned). Each series as
    ``de_data.parse_ecb_csv`` reads it: dated by each period's last day, in
    the series' unit times ten to the power of its multiplier (the debt's
    millions of euros written in euros), a period without a value left out.
    """
    print("Baking the ECB Data Portal's series …")
    series = {code: named for code, named in ecb_baked_series().items() if only is None or code in only}
    answers = _ecb_by_flow(series, ECB_BAKE_SECOND_PASS_SECONDS if copies else ECB_BAKE_PASS_SECONDS)
    taken: dict[str, str] = {}
    if copies:
        for code, copy in stand_ins(code for code, answer in answers.items() if isinstance(answer, Exception)).items():
            if isinstance(copy, Exception):
                answers[code] = RuntimeError(f"{answers[code]}; its stand-in: {copy}")
            else:
                answers[code], taken[code] = copy

    def download(code: str) -> pd.Series:
        answer = answers[code]
        if isinstance(answer, Exception):
            raise answer
        return answer

    def comment(code: str, title: str) -> str:
        flow, key, unit = series[code]
        return (
            f"ECB Data Portal, flow {flow}, series {key}: {title}.\n"
            f"Every value the ECB gives, as ratesplot.de_data reads it: dated by each period's last day, unit {unit}\n"
            "times ten to the power of the series' UNIT_MULT.\n"
            "Written by tools/bake_archives.py --only ecb (ratesplot.bake), read by ratesplot.baked;\n"
            "not edited by hand."
        )

    titles = {code: _ECB_SERIES_TITLES[code] for code in series}
    results = _bake_live_series(ECB_BAKED_SOURCE, titles, download, comment, folder, accept_withdrawn)
    for result in results:
        result.stand_in = taken.get(result.code)
    return results


def _euro_eurostat_titles(geo: str, name: str) -> list[tuple[str, str]]:
    """The titles of a euro-area nation's Eurostat series (``de_data.EURO_EUROSTAT_SERIES_READ``), by file name: Eurostat's labels, the nation's name after them."""
    return [
        *((f"gov_10q_ggdebt.{geo}.{sector}", f"Quarterly government debt: Government consolidated gross debt, {sector_name}, {name}; quarterly")
          for sector, sector_name in (("S13", "General government"), ("S1311", "Central government"), ("S1313", "Local government"))),
        (f"gov_10q_ggnfa.{geo}.S13", "Quarterly non-financial accounts for general government: Interest, expenditure, General government, "
                                     f"unadjusted, {name}; quarterly"),
        *((f"gov_10a_main.{geo}.{sector}", f"Government revenue, expenditure and main aggregates: Interest, expenditure, {sector_name}, {name}; annual")
          for sector, sector_name in (("S1311", "Central government"), ("S1313", "Local government"))),
        (f"namq_10_gdp.{geo}", "Gross domestic product (GDP) and main components (output, expenditure and income) - quarterly data: "
                               f"Gross domestic product at market prices, current prices, unadjusted, {name}; quarterly"),
        (f"namq_10_pe.{geo}", "Population and employment - national accounts - quarterly data: Total population national concept, "
                              f"unadjusted, {name}; quarterly"),
        (f"prc_hicp_minr.{geo}", "Harmonised index of consumer prices (HICP) - ECOICOP ver.2 - indices and rates of change, monthly data: "
                                 f"Index, 2025=100, Total, {name}; monthly"),
        *((f"{dataset}.{item}.{geo}.{flow}", f"Balance of payments by country - {frequency} data (BPM6): {item_name}, {flow_name}, "
                                             f"total economy with the rest of the world, {name}; {frequency}")
          for dataset, frequency in (("bop_c6_q", "quarterly"), ("bop_c6_m", "monthly"))
          for item, item_name in (("CA", "Current account"), ("GS", "Goods and services"))
          for flow, flow_name in (("CRE", "Credit"), ("DEB", "Debit"))),
    ]


# Each Eurostat series the program reads, by its file's name
# (``de_data.eurostat_code``), for the file's first line: Eurostat's own labels
# of the dataset and of the categories the query and the reader choose, and the
# frequency, read from each dataset's answer 2026-10-22. A series read but not
# named here stops the bake (KeyError).
_EUROSTAT_SERIES_TITLES = {
    "gov_10q_ggdebt.S13": "Quarterly government debt: Government consolidated gross debt, General government; quarterly",
    "gov_10q_ggdebt.S1311": "Quarterly government debt: Government consolidated gross debt, Central government; quarterly",
    "gov_10q_ggdebt.S1312": "Quarterly government debt: Government consolidated gross debt, State government; quarterly",
    "gov_10q_ggdebt.S1313": "Quarterly government debt: Government consolidated gross debt, Local government; quarterly",
    "gov_10q_ggnfa.S13": "Quarterly non-financial accounts for general government: Interest, expenditure, General government, "
                         "unadjusted; quarterly",
    "gov_10q_ggnfa.S1311": "Quarterly non-financial accounts for general government: Interest, expenditure, Central government, "
                           "unadjusted; quarterly",
    "gov_10q_ggnfa.S1312": "Quarterly non-financial accounts for general government: Interest, expenditure, State government, "
                           "unadjusted; quarterly",
    "gov_10q_ggnfa.S1313": "Quarterly non-financial accounts for general government: Interest, expenditure, Local government, "
                           "unadjusted; quarterly",
    "gov_10dd_edpt1.D41PAY.S13": "Government deficit/surplus, debt and associated data: Interest, expenditure, General government; annual",
    "namq_10_gdp": "Gross domestic product (GDP) and main components (output, expenditure and income) - quarterly data: "
                   "Gross domestic product at market prices, current prices, unadjusted; quarterly",
    "namq_10_pe": "Population and employment - national accounts - quarterly data: Total population national concept, "
                  "unadjusted; quarterly",
    "demo_pjan": "Population on 1 January by age and sex: Total, both sexes; annual, the count on 1 January of each year "
                 "(dated here by the year's last day, as every period is; de_data dates it by 1 January)",
    # The euro area's nations after Germany (batch 14.3's fourth stage, ``de_data.EURO_EUROSTAT_SERIES_READ``), read
    # from each dataset's answer (France's 2026-11-22).
    **{code: title for nation in EUROSTAT_NATIONS.values() for code, title in _euro_eurostat_titles(nation.geo, nation.name)},
    # The European Union's own (batch 14.3): its interest by the year before the quarters, as Poland's, Czechia's and Hungary's, and its payments with the world outside it.
    **{f"gov_10a_main.{nation.geo}.S13": f"Government revenue, expenditure and main aggregates: Interest, expenditure, General government, {nation.name}; annual"
       for nation in EUROSTAT_NATIONS.values() if nation.years_before_quarters},
    # The day-to-day rate before four nations' own overnight rates (batch 14.3, ``de_data.EURO_OVERNIGHT_READ``).
    **{f"irt_st_m.{nation.geo}": f"Money market interest rates - monthly data: Day-to-day rate, {nation.name}; monthly"
       for nation in EUROSTAT_NATIONS.values() if nation.geo in EURO_OVERNIGHT_GEOS},
    **{f"bop_eu6_q.{item}.{EUROPEAN_UNION_GEO}.{flow}": f"European Union and euro area balance of payments - quarterly data (BPM6): {item_name}, {flow_name}, total economy, "
       "the 27 members of the European Union from 2020 with the world outside it, unadjusted; quarterly"
       for item, item_name in (("CA", "Current account"), ("GS", "Goods and services")) for flow, flow_name in (("CRE", "Credit"), ("DEB", "Debit"))},
    # Switzerland's (batch 14.3, ``de_data.SWISS_SERIES_READ``), from its answers 2026-12-26.
    **{f"gov_10q_ggnfa.{SWISS_GEO}.{sector}": f"Quarterly non-financial accounts for general government: Interest, expenditure, {name}, unadjusted, Switzerland; quarterly"
       for sector, name in (("S13", "General government"), ("S1311", "Central government"), ("S1312", "State government"), ("S1313", "Local government"))},
    f"namq_10_gdp.{SWISS_GEO}": "Gross domestic product (GDP) and main components (output, expenditure and income) - quarterly data: "
                                "Gross domestic product at market prices, current prices, unadjusted, Switzerland; quarterly",
    # Iceland's (batch 14.3, ``de_data.ICELAND_SERIES_READ``), from its answers 2026-12-26.
    **{f"{dataset}.{ICELAND_GEO}.{sector}": f"{words}: Interest, expenditure, {name}, {rest}" for dataset, words, rest in (
           ("gov_10q_ggnfa", "Quarterly non-financial accounts for general government", "unadjusted, Iceland; quarterly"),
           ("gov_10a_main", "Government revenue, expenditure and main aggregates", "Iceland; annual"))
       for sector, name in (("S13", "General government"), ("S1311", "Central government"), ("S1313", "Local government"))},
    f"namq_10_gdp.{ICELAND_GEO}": "Gross domestic product (GDP) and main components (output, expenditure and income) - quarterly data: "
                                  "Gross domestic product at market prices, current prices, unadjusted, Iceland; quarterly",
    **{eurostat_code("bop_c6_q", **eurostat_names(ICELAND_GEO), bop_item=item, stk_flow=flow): f"Balance of payments by country - quarterly data (BPM6): {what}, {side}, Iceland, "
       "its partner the rest of the world, unadjusted, in krónur; quarterly"
       for item, what in (("CA", "Current account"), ("GS", "Goods and services")) for flow, side in (("CRE", "credit"), ("DEB", "debit"))},
    # The nations whose levels' interest is read by the quarter (``de_data.EURO_LEVELS_BY_QUARTER_GEOS``: Sweden's and Romania's, 14.3).
    **{f"gov_10q_ggnfa.{nation.geo}.{sector}": f"Quarterly non-financial accounts for general government: Interest, expenditure, {name}, unadjusted, {nation.name}; quarterly"
       for nation in EUROSTAT_NATIONS.values() if nation.levels_by_quarter for sector, name in (("S1311", "Central government"), ("S1313", "Local government"))},
    # The euro area's price index (54.54), from its answer 2026-12-25.
    f"prc_hicp_minr.{EURO_AREA_GEO}": "Harmonised index of consumer prices (HICP) - ECOICOP ver.2 - indices and rates of change, monthly data: "
                                      "Index, 2025=100, Total, Euro area (its members at each date); monthly",
    # The convergence yields read (decision 178, Italy's before the OECD's; ``de_data.EURO_CONVERGENCE_YIELD_READ``), from
    # its answer 2026-11-22; Finland's alone (decision 210), from its answer 2026-12-10.
    **{f"irt_lt_mcby_m.{nation.geo}": f"EMU convergence criterion series - monthly data: EMU convergence criterion bond yields, "
                                       f"{nation.name}; monthly"
       for nation in EUROSTAT_NATIONS.values() if nation.geo in EURO_CONVERGENCE_YIELD_GEOS},
    # Spain's regional level (decision 180, ``de_data.EURO_STATE_LEVEL_READ``): Eurostat's labels, as Germany's S1312.
    **{code: title for nation in EUROSTAT_NATIONS.values() if "p" in nation.level_sectors for code, title in (
        (f"gov_10q_ggdebt.{nation.geo}.S1312",
         f"Quarterly government debt: Government consolidated gross debt, State government, {nation.name}; quarterly"),
        (f"gov_10a_main.{nation.geo}.S1312",
         f"Government revenue, expenditure and main aggregates: Interest, expenditure, State government, {nation.name}; annual"),
    )},
}


def eurostat_baked_series() -> dict[str, tuple[str, dict[str, str], str]]:
    """Every Eurostat series the program reads (``de_data.EUROSTAT_SERIES_READ_BY_GEO``), by its file's name (``de_data.eurostat_code``, with ``eurostat_names``): its dataset, the categories chosen and the nation's code."""
    return dict(sorted(
        (eurostat_code(dataset, **eurostat_names(geo), **chosen), (dataset, chosen, geo))
        for geo, datasets in EUROSTAT_SERIES_READ_BY_GEO.items() for dataset, read in datasets.items() for chosen in read
    ))


def eurostat_baked_codes() -> list[str]:
    """The names of Eurostat's baked files (``eurostat_baked_series``)."""
    return sorted(eurostat_baked_series())


def bake_eurostat_history(folder: Path | None = None, *, accept_withdrawn: bool = False) -> list[SeriesBake]:
    """Bake every Eurostat series the program reads, whole, into ``ratesplot/data/eurostat/`` (batch 19.2).

    As every live source is baked (``_bake_live_series``: ``folder``,
    ``accept_withdrawn``, what is printed and returned). One request answers
    every series of a dataset: each dataset is asked for once, and each
    series read of it is then a file of its own (the sectors of the debt and
    the interest; the dataset's other sectors and items are not read, and not
    baked). Each series as ``de_data.parse_jsonstat`` reads it: dated by each
    period's last day (the 1 January counts too, which ``de_data`` dates by
    1 January), in the dataset's unit, a period without a value left out.
    Each euro-area nation's series (``euro_data``, batch 14.3's fourth stage)
    the same, its datasets asked for it, a request each.
    """
    print("Baking the Eurostat series …")
    series = eurostat_baked_series()
    answers: dict[tuple[str, str], dict | Exception] = {}

    def download(code: str) -> pd.Series:
        dataset, chosen, geo = series[code]
        if (dataset, geo) not in answers:
            try:
                answers[dataset, geo] = eurostat_download(dataset, geo=geo)
            except Exception as exc:
                answers[dataset, geo] = exc
        answer = answers[dataset, geo]
        if isinstance(answer, Exception):
            raise answer
        values = parse_jsonstat(answer, eurostat_query(dataset, geo)[1], EUROSTAT_UNIT_DIMENSIONS.get(dataset, "unit"), **chosen)
        if values.empty:
            raise ValueError(f"Eurostat {dataset} {chosen} ({geo}) has no values")
        return values

    def comment(code: str, title: str) -> str:
        dataset, chosen, geo = series[code]
        params, unit = eurostat_query(dataset, geo)
        query = " ".join(f"{name}={value}" for name, value in {**params, **chosen}.items())
        # A yield (decision 178) is in percent, its measure MCBY: not converted.
        converted = ("a yield in percent, its measure (euro_data dates each month by its first day)" if dataset == "irt_lt_mcby_m"
                     else "a rate in percent, its measure (ce_data dates each month by its first day)" if dataset == "irt_st_m"
                     else "the dataset's unit (de_data converts it to euros or persons)")
        return (
            f"Eurostat, dataset {dataset} ({query}): {title}.\n"
            f"Every value Eurostat gives, as ratesplot.de_data reads it: dated by each period's last day, in {unit},\n"
            f"{converted}.\n"
            "Written by tools/bake_archives.py --only eurostat (ratesplot.bake), read by ratesplot.baked;\n"
            "not edited by hand."
        )

    titles = {code: _EUROSTAT_SERIES_TITLES[code] for code in series}
    return _bake_live_series(EUROSTAT_BAKED_SOURCE, titles, download, comment, folder, accept_withdrawn)


# Each ONS time series the program reads, by its CDID, for its file's first
# line: the ONS's own title as its description gives it (BKPX's
# "condolidated" is the ONS's spelling), its dataset and the frequency read
# (``uk_data.ONS_SERIES_READ``), read 2026-10-22. A series read but not named
# here stops the bake (KeyError).
_ONS_SERIES_TITLES = {
    "BKPX": "GG: General government condolidated gross debt (Maastricht): £m CPNSA; dataset PUSF; monthly",
    "BKPW": "CG: Total central government gross debt: £m CPNSA; dataset PUSF; monthly",
    "MDYT": "LG: Local government gross debt; dataset EDP; quarterly",
    "HF6W": "PS: Net Debt (excluding public sector banks): £bn: CPNSA; dataset PUSF; monthly",
    "NMYX": "GG: Current exp: Interest & dividends paid to private sector and RoW: £m CPNSA; dataset PUSF; quarterly",
    "NMFX": "CG: Current expenditure: Net Interest payable: £m CPNSA; dataset PUSF; quarterly",
    "NUGW": "LG: Current expenditure: Interest: £m CPNSA; dataset PUSF; quarterly",
    "YBHA": "Gross Domestic Product at market prices: Current price: Seasonally adjusted £m; dataset UKEA; quarterly",
    "EBAQ": "UK resident population: mid-year estimates (Qtly data interpolated); dataset UKEA; quarterly "
            "(dated here by the quarter's last day, as every period is; uk_data dates it by the quarter's middle)",
    "D7G7": "CPI ANNUAL RATE 00: ALL ITEMS 2015=100; dataset MM23; monthly",
    "D7BT": "CPI INDEX 00: ALL ITEMS 2015=100; dataset MM23; monthly",
    # The balance of payments (batch 23), titles as the dataset's CSV lists them, read 2026-11-11.
    "HBON": "BoP Current Account Credits SA £m; dataset PNBP; quarterly",
    "HBOO": "BoP Current Account Debits SA £m; dataset PNBP; quarterly",
    "IKBH": "Total Trade (TT): WW: Exports: BOP: CP: SA; dataset PNBP; quarterly",
    "IKBI": "Total Trade (TT): WW: Imports: BOP: CP: SA; dataset PNBP; quarterly",
}
# The unit of each ONS series as its description gives it (``uk_data.ONS_SERIES``), in words.
_ONS_UNIT_WORDS = {
    "m": "millions of pounds",
    "bn": "billions of pounds",
    "": "millions of pounds (its description gives no unit)",
    ",000": "thousands of persons",
    "%": "percent",
    "Index, base year = 100": "an index, 2015 = 100",
}
_ONS_FREQUENCY_WORDS = {"months": "monthly", "quarters": "quarterly"}
# The units uk_data reads as they are: a rate in percent, the CPI's index.
_ONS_UNITS_KEPT = ("%", "Index, base year = 100")


def ons_baked_codes() -> list[str]:
    """Every ONS time series the program reads (``uk_data.ONS_SERIES_READ``), by its CDID."""
    return sorted(ONS_SERIES_READ)


def bake_ons_history(folder: Path | None = None, *, accept_withdrawn: bool = False) -> list[SeriesBake]:
    """Bake every ONS time series the program reads, whole, into ``ratesplot/data/ons/`` (batch 19.2).

    As every live source is baked (``_bake_live_series``: ``folder``,
    ``accept_withdrawn``, what is printed and returned). One request answers
    every frequency of a series; the frequency the program reads of it
    (``uk_data.ONS_SERIES_READ``) is baked, as ``uk_data.parse_ons_series``
    reads it: dated by each period's last day, in the series' own unit, a
    period without a value left out.
    """
    print("Baking the ONS's time series …")

    def download(code: str) -> pd.Series:
        return ons_download(code, ONS_SERIES_READ[code])

    def comment(code: str, title: str) -> str:
        path, unit, _multiplier = ONS_SERIES[code]
        return (
            f"Office for National Statistics, time series {code} ({ONS_TIMESERIES_URL.format(path=path)}): {title}.\n"
            f"Every {_ONS_FREQUENCY_WORDS[ONS_SERIES_READ[code]]} value the ONS gives, as ratesplot.uk_data reads it: dated by each period's last day,\n"
            f"in {_ONS_UNIT_WORDS[unit]}, the series' own unit"
            + ("." if unit in _ONS_UNITS_KEPT else " (uk_data converts it to pounds or persons).") + "\n"
            "Written by tools/bake_archives.py --only ons (ratesplot.bake), read by ratesplot.baked;\n"
            "not edited by hand."
        )

    titles = {code: _ONS_SERIES_TITLES[code] for code in ons_baked_codes()}
    return _bake_live_series(ONS_BAKED_SOURCE, titles, download, comment, folder, accept_withdrawn)


def _bbk_code(column: str, frequency: str) -> str:
    """The name of a term structure series' baked file: its flow and key (``BBSIS.D.I.ZST…R10XX…``)."""
    return f"{BUNDESBANK_TERM_STRUCTURE_FLOW}.{term_structure_key(column, frequency)}"


# Each Bundesbank series the program reads, by its file's name (its flow and
# key), for the file's first line: the Bundesbank's own title, as the CSV's
# second line gives it ("1.0 year" monthly, "1.0 years" daily, as written),
# read 2026-10-22, and what its values are. A series read but not named here
# stops the bake (KeyError).
_TERM_STRUCTURE_TITLE = "Term structure of interest rates on listed Federal securities (method by Svensson)"
# The balance of payments' items and sides, as the Bundesbank's titles name them.
_BBK_PAYMENTS_ITEM_WORDS = {"G": "Goods", "S": "Services", "IN1": "Primary income", "IN2": "Secondary income"}
_BBK_PAYMENTS_SIDE_WORDS = {"C": "Receipts", "D": "Expenditure"}
_END_OF_MONTH = "; end-of-month values"
_DAILY = "; no value on weekends and holidays"
_BBK_SERIES_TITLES = {
    _bbk_code("1-Year", "M"): f"{_TERM_STRUCTURE_TITLE} / residual maturity of 1.0 year / monthly data{_END_OF_MONTH}",
    _bbk_code("1-Year", "D"): f"{_TERM_STRUCTURE_TITLE} / residual maturity of 1.0 years / daily data{_DAILY}",
    _bbk_code("2-Year", "M"): f"{_TERM_STRUCTURE_TITLE} / residual maturity of 2.0 years / monthly data{_END_OF_MONTH}",
    _bbk_code("2-Year", "D"): f"{_TERM_STRUCTURE_TITLE} / residual maturity of 2.0 years / daily data{_DAILY}",
    # Batch 50.2 (decision 189): the 3-year, fitted by the Bundesbank all along and now a term of the program's.
    _bbk_code("3-Year", "M"): f"{_TERM_STRUCTURE_TITLE} / residual maturity of 3.0 years / monthly data{_END_OF_MONTH}",
    _bbk_code("3-Year", "D"): f"{_TERM_STRUCTURE_TITLE} / residual maturity of 3.0 years / daily data{_DAILY}",
    _bbk_code("5-Year", "M"): f"{_TERM_STRUCTURE_TITLE} / residual maturity of 5.0 years / monthly data{_END_OF_MONTH}",
    _bbk_code("5-Year", "D"): f"{_TERM_STRUCTURE_TITLE} / residual maturity of 5.0 years / daily data{_DAILY}",
    _bbk_code("7-Year", "M"): f"{_TERM_STRUCTURE_TITLE} / residual maturity of 7.0 years / monthly data{_END_OF_MONTH}",
    _bbk_code("7-Year", "D"): f"{_TERM_STRUCTURE_TITLE} / residual maturity of 7.0 years / daily data{_DAILY}",
    _bbk_code("10-Year", "M"): f"{_TERM_STRUCTURE_TITLE} / residual maturity of 10.0 years / monthly data{_END_OF_MONTH}",
    _bbk_code("10-Year", "D"): f"{_TERM_STRUCTURE_TITLE} / residual maturity of 10.0 years / daily data{_DAILY}",
    _bbk_code("20-Year", "M"): f"{_TERM_STRUCTURE_TITLE} / residual maturity of 20.0 years / monthly data{_END_OF_MONTH}",
    _bbk_code("20-Year", "D"): f"{_TERM_STRUCTURE_TITLE} / residual maturity of 20.0 years / daily data{_DAILY}",
    _bbk_code("30-Year", "M"): f"{_TERM_STRUCTURE_TITLE} / residual maturity of 30.0 years / monthly data{_END_OF_MONTH}",
    _bbk_code("30-Year", "D"): f"{_TERM_STRUCTURE_TITLE} / residual maturity of 30.0 years / daily data{_DAILY}",
    ".".join(DE_CPI_SERIES): "Consumer price index / Germany / Unadjusted figure Overall index; 2020 = 100; monthly",
    ".".join(DE_CPI_SA_SERIES): "Consumer price index / Germany / Calendar and seasonally adjusted / Overall index; 2020 = 100; monthly",
    # The inflation-linked Federal bonds' real yields (batch 13.3): as the CSV's second line gives them, read 2026-11-04.
    **{f"{DE_LINKED_BOND_FLOW}.{linked_bond_key(isin)}": f"{isin} / Yield / {coupon} / Inflationsindex. Anl.v.{issue}; the real yield; daily"
       for isin, coupon, issue in (
           ("DE0001030542", "0,100", "12(23)"), ("DE0001030559", "0,500", "14(30)"), ("DE0001030567", "0,000", "15(26)"),
           ("DE0001030575", "0,000", "15(46)"), ("DE0001030583", "0,000", "21(33)"),
       )},
    # The balance of payments (batch 23): as the CSV's second line gives them, read 2026-11-11.
    **{".".join(DE_PAYMENTS_SERIES[(side, item)]): f"Current account / {_BBK_PAYMENTS_ITEM_WORDS[item]} / {_BBK_PAYMENTS_SIDE_WORDS[side]} / Rest of the world; unadjusted; monthly"
       for side, item in DE_PAYMENTS_SERIES},
}
# The unit of each Bundesbank series baked not in percent, in words (the
# consumer price indexes, batches 13.1 and 13.4; the balance of payments, 23).
_BBK_UNIT_WORDS = {
    **{".".join(series): "index points, 2020 = 100" for series in (DE_CPI_SERIES, DE_CPI_SA_SERIES)},
    **{".".join(series): "millions of euros a month (the Deutsche Mark years at 1.95583)" for series in DE_PAYMENTS_SERIES.values()},
}


def bbk_baked_series() -> dict[str, tuple[str, str]]:
    """Every Bundesbank series the program reads, by its file's name (``FLOW.KEY``): its flow and key. Each term's end-of-month and daily term structure, each inflation-linked bond's real yield, the consumer price indexes, unadjusted and seasonally adjusted, and the balance of payments' eight items (``de_data``)."""
    return dict(sorted([
        *((_bbk_code(column, frequency), (BUNDESBANK_TERM_STRUCTURE_FLOW, term_structure_key(column, frequency)))
          for column in DE_YIELD_SERIES for frequency in TERM_STRUCTURE_FREQUENCIES),
        *((f"{DE_LINKED_BOND_FLOW}.{linked_bond_key(isin)}", (DE_LINKED_BOND_FLOW, linked_bond_key(isin))) for isin in DE_LINKED_BONDS),
        (".".join(DE_CPI_SERIES), DE_CPI_SERIES),
        (".".join(DE_CPI_SA_SERIES), DE_CPI_SA_SERIES),
        *((".".join(series), series) for series in DE_PAYMENTS_SERIES.values()),
    ]))


def bbk_baked_codes() -> list[str]:
    """The names of the Bundesbank's baked files (``bbk_baked_series``), ``FLOW.KEY``."""
    return sorted(bbk_baked_series())


def bake_bbk_history(folder: Path | None = None, *, accept_withdrawn: bool = False) -> list[SeriesBake]:
    """Bake every Bundesbank series the program reads, whole, into ``ratesplot/data/bbk/`` (batch 19.2).

    As every live source is baked (``_bake_live_series``: ``folder``,
    ``accept_withdrawn``, what is printed and returned). Each series as
    ``de_data.parse_bundesbank_csv`` reads it: in percent (the price indexes
    in index points, the balance of payments in millions of euros, each as
    written), a month dated by its last day (the term structure's monthly values are end-of-month
    values), a day by itself, a date without a value (the "." the download
    writes on weekends and holidays) left out. The whole series is the
    download the program has always read (``de_data.bundesbank_download``).
    """
    print("Baking the Bundesbank's series …")
    series = bbk_baked_series()

    def download(code: str) -> pd.Series:
        return bundesbank_download(*series[code])

    def comment(code: str, title: str) -> str:
        flow, key = series[code]
        return (
            f"Deutsche Bundesbank, flow {flow}, series {key}: {title}.\n"
            f"Every value the Bundesbank gives, as ratesplot.de_data reads it: in {_BBK_UNIT_WORDS.get(code, 'percent')}, a month dated by its last day,\n"
            "a date without a value left out.\n"
            "Written by tools/bake_archives.py --only bbk (ratesplot.bake), read by ratesplot.baked;\n"
            "not edited by hand."
        )

    titles = {code: _BBK_SERIES_TITLES[code] for code in series}
    return _bake_live_series(BUNDESBANK_BAKED_SOURCE, titles, download, comment, folder, accept_withdrawn)


# Each live Statistics Canada table the program reads, for its files' first
# line: the table's own title (its metadata's Cube Title, read 2026-10-22),
# with its frequency where the title leaves it out.
_STATCAN_TABLE_TITLES = {
    STATCAN_CDN_DEBT_TABLE: "General government gross debt, quarterly",
    STATCAN_CDN_GDP_TABLE: "Gross domestic product, expenditure-based, Canada, quarterly",
    STATCAN_CDN_INTEREST_TABLE: "Statement of government operations and balance sheet, government finance statistics, quarterly",
    STATCAN_CDN_POPULATION_TABLE: "Population estimates, quarterly",
    CDN_MORTGAGE_HISTORY_TABLE: "Canada Mortgage and Housing Corporation, conventional mortgage lending rate, 5-year term; monthly",
    STATCAN_CDN_CPI_TABLE: "Consumer Price Index, monthly, not seasonally adjusted",
    STATCAN_CDN_CPI_SA_TABLE: "Consumer Price Index, monthly, seasonally adjusted",
    BOC_FINANCIAL_MARKET_TABLE: "Financial market statistics, last Wednesday unless otherwise stated, Bank of Canada, monthly",
    # The balance of payments (batch 23), read 2026-11-11.
    STATCAN_CDN_PAYMENTS_TABLE: "Balance of international payments, current account, seasonally adjusted, quarterly",
}
# Each vector read: Statistics Canada's own series title (WDS
# getSeriesInfoFromVector, read 2026-10-22); the GFS table's are
# "Canada;SECTOR;ITEM", which are the labels cdn_data.GFS_VECTORS reads them
# by. A vector read but not named here stops the bake (KeyError).
_STATCAN_SERIES_TITLES = {
    STATCAN_CDN_DEBT_VECTOR: "Canada;Debt",
    STATCAN_CDN_SECURITIES_VECTOR: f"Canada;{CDN_SECURITIES_ESTIMATE}",
    STATCAN_CDN_SECURITIES_MARKET_VECTOR: f"Canada;{CDN_SECURITIES_MARKET_ESTIMATE}",
    STATCAN_CDN_GDP_VECTOR: "Canada;Current prices;Seasonally adjusted at annual rates;Gross domestic product at market prices",
    STATCAN_CDN_POPULATION_VECTOR: "Canada",
    CDN_MORTGAGE_HISTORY_VECTOR: "Canada",
    STATCAN_CDN_CPI_VECTOR: "Canada;All-items",
    STATCAN_CDN_CPI_SA_VECTOR: "Canada;All-items",
    CDN_REAL_RETURN_VECTOR: "Canada;Real return bonds, long-term",
    **{vector: f"Canada;{sector};{item}" for (sector, item), vector in GFS_VECTORS.items()},
    # The balance of payments' (batch 23): "Canada;SIDE;ACCOUNT", the labels cdn_data reads them by.
    **{
        vector: f"Canada;{side};{account}"
        for item, pair in STATCAN_CDN_PAYMENTS_VECTORS.items()
        for vector, side, account in zip(pair, STATCAN_PAYMENTS_SIDES, (STATCAN_PAYMENTS_ACCOUNTS[item],) * 2)
    },
}
# A table's unit and scale (cdn_data.StatcanRead), in words.
_STATCAN_UNIT_WORDS = {
    ("Dollars", 6): "millions of dollars", ("Persons", 0): "persons", ("Percent", 0): "percent",
    ("2002=100", 0): "index points, 2002 = 100",
}


def statcan_baked_series() -> dict[str, str]:
    """Every Statistics Canada vector the program reads (``cdn_data.STATCAN_SERIES_READ``), by its file's name (the vector): its table. Debt, GDP, interest, the levels, the population and the consumer price indexes (``cdn_data``); the CMHC mortgage rate (``rates``); the balance of payments (``payments``, batch 23)."""
    return dict(sorted((vector, table) for table, read in STATCAN_SERIES_READ.items() for vector in read.vectors))


def statcan_baked_codes() -> list[str]:
    """The names of Statistics Canada's baked files (``statcan_baked_series``), each a vector."""
    return sorted(statcan_baked_series())


# BPstat's title of each term's series (``euro_data.EuroNation.daily_yields``), read from its answer 2026-11-23.
_BPSTAT_TERM_WORDS = {"2-Year": "2 years", "3-Year": "3 years", "5-Year": "5 years", "7-Year": "7 years", "10-Year": "10 years"}


def bpstat_baked_series() -> dict[str, str]:
    """Every BPstat series the program reads (Portugal's daily yields, 9.13), by its file's name (the series id): its title."""
    return dict(sorted(
        (series_id, f"Yield on Treasury bonds with fixed rate and residual maturity of {_BPSTAT_TERM_WORDS[column]}, "
                    f"{nation.name}; daily")
        for nation in EUROSTAT_NATIONS.values() if nation.daily_source == BPSTAT_BAKED_SOURCE
        for column, series_id in nation.daily_yields.items()
    ))


def bpstat_baked_codes() -> list[str]:
    """The names of BPstat's baked files (``bpstat_baked_series``), the series ids."""
    return sorted(bpstat_baked_series())


def bake_bpstat_history(folder: Path | None = None, *, accept_withdrawn: bool = False) -> list[SeriesBake]:
    """Bake every BPstat series the program reads, whole, into ``ratesplot/data/bpstat/`` (9.13).

    As every live source is baked (``_bake_live_series``: ``folder``,
    ``accept_withdrawn``, what is printed and returned). Each series as
    ``euro_data.parse_bpstat`` reads it: each day dated by itself, in percent,
    a day without a value left out.
    """
    print("Baking the Banco de Portugal's BPstat series …")
    domain, dataset = BPSTAT_YIELD_DATASET

    def download(code: str) -> pd.Series:
        return bpstat_download(code)

    def comment(code: str, title: str) -> str:
        return (
            f"Banco de Portugal, BPstat, domain {domain}, dataset {dataset}, series {code}: {title}.\n"
            "Every value BPstat gives, as ratesplot.euro_data reads it: each day dated by itself, in percent.\n"
            "Written by tools/bake_archives.py --only bpstat (ratesplot.bake), read by ratesplot.baked;\n"
            "not edited by hand."
        )

    return _bake_live_series(BPSTAT_BAKED_SOURCE, bpstat_baked_series(), download, comment, folder, accept_withdrawn)


def webstat_baked_series() -> dict[str, str]:
    """Every Webstat series the program reads (France's daily yields, 9.14), by its file's name (the series key): its title, Webstat's own (``title_long_en``, read 2026-11-24)."""
    return dict(sorted(
        (key, f"Benchmark bond - French {column.split('-')[0]} year{'' if column == '1-Year' else 's'} Constant Maturity "
              f"Treasury average (TEC {column.split('-')[0]}); daily")
        for nation in EUROSTAT_NATIONS.values() if nation.daily_source == WEBSTAT_BAKED_SOURCE
        for column, key in nation.daily_yields.items()
    ))


def webstat_baked_codes() -> list[str]:
    """The names of Webstat's baked files (``webstat_baked_series``), the series keys."""
    return sorted(webstat_baked_series())


def bake_webstat_history(folder: Path | None = None, *, accept_withdrawn: bool = False) -> list[SeriesBake]:
    """Bake every Webstat series the program reads, whole, into ``ratesplot/data/webstat/`` (9.14).

    As every live source is baked (``_bake_live_series``: ``folder``,
    ``accept_withdrawn``, what is printed and returned). Each series as
    ``euro_data.parse_webstat`` reads it: each day dated by itself, in percent,
    a day without a value left out. Webstat answers only with a key
    (``http.webstat_key``): without one, each series fails and keeps its file.
    """
    print("Baking the Banque de France's Webstat series …")

    def download(code: str) -> pd.Series:
        return webstat_download(code)

    def comment(code: str, title: str) -> str:
        return (
            f"Banque de France, Webstat, series {code}: {title}.\n"
            "Every value Webstat gives, as ratesplot.euro_data reads it: each day dated by itself, in percent.\n"
            "Written by tools/bake_archives.py --only webstat (ratesplot.bake), read by ratesplot.baked;\n"
            "not edited by hand."
        )

    return _bake_live_series(WEBSTAT_BAKED_SOURCE, webstat_baked_series(), download, comment, folder, accept_withdrawn)


# The Banco de España's title of each term's series (``euro_data.EuroNation.daily_yields``), its table's description
# (``DESCRIPCIÓN DE LA SERIE``) in English, as its web service gives it (read 2026-12-02).
_BDE_TERM_WORDS = {"3-Year": "3", "5-Year": "5", "10-Year": "10"}


def bde_baked_series() -> dict[str, str]:
    """Every Banco de España series the program reads (Spain's daily yields, 9.25), by its file's name (the series code): its title."""
    return dict(sorted(
        (code, f"Interest rates. Secondary market for Spanish securities. {_BDE_TERM_WORDS[column]}-year bond yield "
               "(daily data)")
        for nation in EUROSTAT_NATIONS.values() if nation.daily_source == BDE_BAKED_SOURCE
        for column, code in nation.daily_yields.items()
    ))


def bde_baked_codes() -> list[str]:
    """The names of the Banco de España's baked files (``bde_baked_series``), the series codes."""
    return sorted(bde_baked_series())


def bake_bde_history(folder: Path | None = None, *, accept_withdrawn: bool = False) -> list[SeriesBake]:
    """Bake every Banco de España series the program reads, whole, into ``ratesplot/data/bde/`` (9.25, batch 51.3).

    As every live source is baked (``_bake_live_series``: ``folder``,
    ``accept_withdrawn``, what is printed and returned). Each series as
    ``euro_data.parse_bde`` reads it: each day dated by itself, in percent,
    a day without a figure left out. The table holds them all, so it is
    downloaded once for the bake and each series read from that answer; if
    that one download fails, every series keeps its file.
    """
    print("Baking the Banco de España's series …")
    codes = tuple(bde_baked_codes())
    table: list[pd.DataFrame | Exception] = []

    def download(code: str) -> pd.Series:
        if not table:
            try:
                table.append(bde_download(codes))
            except Exception as exc:
                table.append(exc)
        if isinstance(table[0], Exception):
            raise table[0]
        return table[0][code].dropna()

    def comment(code: str, title: str) -> str:
        return (
            f"Banco de España, Boletín Estadístico table {BDE_YIELD_TABLE}, series {code}: {title}.\n"
            "Every value the table gives, as ratesplot.euro_data reads it: each day dated by itself, in percent.\n"
            "Written by tools/bake_archives.py --only bde (ratesplot.bake), read by ratesplot.baked;\n"
            "not edited by hand."
        )

    return _bake_live_series(BDE_BAKED_SOURCE, bde_baked_series(), download, comment, folder, accept_withdrawn)


# Each of Statistics Denmark's series the program reads (``dk_data``), in the words of its table DNRENTD (read 2026-12-10).
_STATBANK_TITLES = {
    DISCOUNT_RATE: "The Nationalbanks official rates - Discount rate (Aug. 1987-)",
    CERTIFICATES_RATE: "The Nationalbanks official rates - Certificates of deposit (Jan 1992-)",
    PRE_DESTR: "Reference interest rate - preDESTR, rate (March 2017 - March 2022)",
    DESTR: "DESTR Reference interest rate published by Danmarks Nationalbank",
}


def statbank_baked_codes() -> list[str]:
    """The names of Statistics Denmark's baked files: every series read (``dk_data.STATBANK_SERIES_READ``), by code."""
    return sorted(STATBANK_SERIES_READ)


def bake_statbank_history(folder: Path | None = None, *, accept_withdrawn: bool = False) -> list[SeriesBake]:
    """Bake every Statistics Denmark series the program reads, whole, into ``ratesplot/data/statbank/`` (batch 14.3, decision 212).

    As every live source is baked (``_bake_live_series``: ``folder``,
    ``accept_withdrawn``, what is printed and returned). Each series as
    ``dk_data.parse_statbank`` reads it: each day dated by itself, in percent,
    from its first day to its last, a day without a figure left out. One request gives
    them all (about a minute), so if it fails every series keeps its file.
    """
    print("Baking Statistics Denmark's series …")
    table: list[pd.DataFrame | Exception] = []

    def download(code: str) -> pd.Series:
        if not table:
            try:
                table.append(statbank_download(STATBANK_SERIES_READ))
            except Exception as exc:
                table.append(exc)
        if isinstance(table[0], Exception):
            raise table[0]
        return table[0][code].dropna()

    def comment(code: str, title: str) -> str:
        return (
            f"Statistics Denmark, table {STATBANK_RATES_TABLE} (Danmarks Nationalbank's figures), series {code}: {title}; business days.\n"
            "Every value the table gives on the series' own days (0 outside them, which is no figure), as ratesplot.dk_data reads it:\n"
            "each day dated by itself, in percent.\n"
            "Written by tools/bake_archives.py --only statbank (ratesplot.bake), read by ratesplot.baked;\n"
            "not edited by hand."
        )

    titles = {code: _STATBANK_TITLES[code] for code in statbank_baked_codes()}
    return _bake_live_series(STATBANK_BAKED_SOURCE, titles, download, comment, folder, accept_withdrawn)


def treasury_baked_codes() -> list[str]:
    """The name of the Treasury's baked file: Debt to the Penny's total (``latest.TREASURY_DEBT_CODE``)."""
    return [TREASURY_DEBT_CODE]


def bake_treasury_history(folder: Path | None = None, *, accept_withdrawn: bool = False) -> list[SeriesBake]:
    """Bake Debt to the Penny's days from ``latest.TREASURY_DEBT_BAKED_FROM`` into ``ratesplot/data/treasury/`` (54.32, decision 234).

    As every live source is baked (``_bake_live_series``: ``folder``,
    ``accept_withdrawn``, what is printed and returned), but not whole: the
    quarters before are FRED's (GFDEBTN), and only the days since the last of
    them are drawn from it, when the Treasury does not answer
    (``latest.treasury_debt_from``).
    """
    print("Baking the U.S. Treasury's daily debt …")

    def comment(code: str, title: str) -> str:
        return (
            f"U.S. Treasury Fiscal Data, Debt to the Penny, {code}: {title}.\n"
            f"Every business day the Treasury gives from {TREASURY_DEBT_BAKED_FROM:%Y-%m-%d} on, dated by itself, in dollars;\n"
            "drawn after the last quarter only when the Treasury does not answer.\n"
            "Written by tools/bake_archives.py --only treasury (ratesplot.bake), read by ratesplot.baked;\n"
            "not edited by hand."
        )

    titles = {TREASURY_DEBT_CODE: "Total Public Debt Outstanding"}
    return _bake_live_series(TREASURY_BAKED_SOURCE, titles, lambda _code: treasury_debt_download(TREASURY_DEBT_BAKED_FROM),
                             comment, folder, accept_withdrawn)


# The BIS's daily policy rates read, by their baked files' names: each one's key, its title in the BIS's words, and its
# file's comment on whose figures they are and what the BIS joins in them (its notes, read 2026-12-15 and 2026-12-24).
_BIS_POLICY_RATES = {
    BIS_POLICY_CODE: (
        BIS_POLICY_KEY, "Central bank policy rates - Norway - Daily - End of period", "Norges Bank's figures",
        "From 1993-06-11 the deposit facility rate, from 1986-03-03 to 1993-06-10 the credit facility rate (the BIS's note).",
    ),
    bis_code(KR_POLICY_KEY): (
        KR_POLICY_KEY, "Central bank policy rates - Korea - Daily - End of period", "the Bank of Korea's figures",
        "From 2008-03-07 the Bank's base rate, from 1999-05-06 to 2008-03-06 its target for the overnight call rate (the BIS's note).",
    ),
    bis_code(IN_POLICY_KEY): (
        IN_POLICY_KEY, "Central bank policy rates - India - Daily - End of period", "the Reserve Bank of India's figures",
        "From 2001-04-03 the official repo overnight rate, from 1946-01-01 to 2001-04-02 the Bank Rate (the BIS's note).",
    ),
    bis_code(CN_POLICY_KEY): (
        CN_POLICY_KEY, "Central bank policy rates - China - Daily - End of period", "a bank lending rate, not the People's Bank of China's own",
        "From 2019-08-20 the one-year loan prime rate, from 1996-01-01 to 2019-08-19 the official one-year lending rate (the BIS's note).",
    ),
    bis_code(za_data.ZA_POLICY_KEY): (
        za_data.ZA_POLICY_KEY, "Central bank policy rates - South Africa - Daily - End of period", "the South African Reserve Bank's figures",
        "By the BIS's note the official repo rate throughout; by its figures the Bank Rate to 1998-03-08, the repo rate set at auctions to 1999-11-24, then the repo rate.\n"
        "No change stands in 1982 and 1983, when others are known, so ratesplot draws it from 1983-12-12. From 2001-09-05 ratesplot works out South Africa's\n"
        f"prime lending rate by the day from this file, the rate plus {za_data.PRIME_ABOVE_POLICY:.2f}, checked against the IMF's month ends ({za_data.ZA_PRIME_KEY}).",
    ),
    bis_code(ch_data.CH_POLICY_KEY): (
        ch_data.CH_POLICY_KEY, "Central bank policy rates - Switzerland - Daily - End of period", "the Swiss National Bank's figures",
        "From 2019-06-13 the SNB policy rate, from 2000-01-01 to 2019-06-12 the mid-point of the SNB target range, from 1946-01-01 to 1999-12-31 the\n"
        "discount rate (the BIS's note). ratesplot draws it to 2019-06-12, and the Swiss National Bank's own series from then on.",
    ),
    bis_code(nz_data.NZ_POLICY_KEY): (
        nz_data.NZ_POLICY_KEY, "Central bank policy rates - New Zealand - Daily - End of period", "the Reserve Bank of New Zealand's figures",
        "From 1999-03-17 the Official Cash Rate, from 1985-01-04 to 1999-03-16 the overnight cash rate (the BIS's note).",
    ),
    bis_code(is_data.IS_POLICY_KEY): (
        is_data.IS_POLICY_KEY, "Central bank policy rates - Iceland - Daily - End of period", "the Central Bank of Iceland's figures",
        "Its 7-day collateralised lending rate to 2009-03-31, its current account rate to 2009-09, the mean of that and of the 28-day certificates of deposit's to\n"
        "2014-05-20, its 7-day term deposit rate since (the BIS's note).",
    ),
    bis_code(ce_data.POLICY_KEYS["pl"]): (
        ce_data.POLICY_KEYS["pl"], "Central bank policy rates - Poland - Daily - End of period", "Narodowy Bank Polski's figures",
        "From 1993-01-16 to 1998-02-25 the Lombard rate, the reference rate since (the BIS's note).",
    ),
    bis_code(ce_data.POLICY_KEYS["cz"]): (
        ce_data.POLICY_KEYS["cz"], "Central bank policy rates - Czechia - Daily - End of period", "the Czech National Bank's figures",
        "Its two-week repo rate, before 1998 \"just an approximation of the policy stance\" (the BIS's note).",
    ),
    bis_code(ce_data.POLICY_KEYS["hu"]): (
        ce_data.POLICY_KEYS["hu"], "Central bank policy rates - Hungary - Daily - End of period", "the Magyar Nemzeti Bank's figures",
        "Its deposit or bill rates by turns (the BIS's note).",
    ),
    bis_code(ce_data.POLICY_KEYS["ro"]): (
        ce_data.POLICY_KEYS["ro"], "Central bank policy rates - Romania - Daily - End of period", "the National Bank of Romania's figures",
        "From 2003-01-06.",
    ),
}
# Its long series of consumer prices read (batch 14.3): each one's key and title in the BIS's words.
_BIS_PRICES = {
    za_data.ZA_CPI_CODE: (za_data.ZA_CPI_KEY, "Consumer prices, South Africa, Index, 2010 = 100, monthly"),
    is_data.IS_CPI_CODE: (is_data.IS_CPI_KEY, "Consumer prices, Iceland, Index, 2010 = 100, monthly"),
    # Czechia's and Romania's (``EuroNation.bis_cpi_history``), drawn before Eurostat's begins in 1996-01.
    **{bis_code(nation.bis_cpi_history, BIS_PRICES_FLOW): (nation.bis_cpi_history, f"Consumer prices, {nation.name}, Index, 2010 = 100, monthly")
       for nation in EUROSTAT_NATIONS.values() if nation.bis_cpi_history is not None},
}
# Whose module's words each file's comment gives: the nation's that reads the BIS's rate in parts, or its prices, else Norway's.
_BIS_READ_BY = {bis_code(IN_POLICY_KEY): "in_data", bis_code(CN_POLICY_KEY): "cn_data", bis_code(za_data.ZA_POLICY_KEY): "za_data", za_data.ZA_CPI_CODE: "za_data",
                bis_code(ch_data.CH_POLICY_KEY): "ch_data", bis_code(nz_data.NZ_POLICY_KEY): "nz_data",
                bis_code(is_data.IS_POLICY_KEY): "is_data", is_data.IS_CPI_CODE: "is_data",
                **{bis_code(key): "ce_data" for key in ce_data.POLICY_KEYS.values()},
                **{bis_code(nation.bis_cpi_history, BIS_PRICES_FLOW): "euro_data" for nation in EUROSTAT_NATIONS.values() if nation.bis_cpi_history is not None}}


def bis_baked_codes() -> list[str]:
    """The names of the BIS's baked files: Norway's, South Korea's, India's, South Africa's, Switzerland's and New Zealand's policy rates and China's lending rate (``no_data.BIS_POLICY_CODE``, ``kr_data.KR_POLICY_KEY``, ``in_data.IN_POLICY_KEY``, ``za_data.ZA_POLICY_KEY``, ``ch_data.CH_POLICY_KEY``, ``nz_data.NZ_POLICY_KEY``, ``cn_data.CN_POLICY_KEY``), Iceland's, Poland's, Czechia's, Hungary's and Romania's policy rates (``is_data.IS_POLICY_KEY``, ``ce_data.POLICY_KEYS``), and South Africa's (``za_data.ZA_CPI_CODE``), Iceland's, Czechia's and Romania's consumer prices."""
    return [*_BIS_POLICY_RATES, *_BIS_PRICES]


def bake_bis_history(folder: Path | None = None, *, accept_withdrawn: bool = False) -> list[SeriesBake]:
    """Bake the BIS series the program reads, whole, into ``ratesplot/data/bis/`` (batch 14.3, decisions 215, 260, 264 and 271): Norway's, South Korea's, India's, South Africa's, Switzerland's and New Zealand's policy rates, and China's lending rate, which the BIS lists with them, Iceland's, Poland's, Czechia's, Hungary's and Romania's policy rates; and South Africa's, Iceland's, Czechia's and Romania's consumer prices, of another flow.

    As every live source is baked (``_bake_live_series``: ``folder``,
    ``accept_withdrawn``, what is printed and returned). As
    ``bis_data.parse_bis_csv`` reads it: each day dated by itself, in percent,
    a day without a rate left out; a month of the prices by its first day.

    A series its API does not give is read from the BIS's bulk file of the
    flow (``bis_data.bis_bulk_download``), the same figures on another host, and
    a line says so; each file is asked for once. Where it ends before the bake
    does, the bake's days after its last are kept.
    """
    print("Baking the BIS's series …")
    flows = {**dict.fromkeys(_BIS_POLICY_RATES, BIS_POLICY_FLOW), **dict.fromkeys(_BIS_PRICES, BIS_PRICES_FLOW)}
    keys = {code: key for code, (key, *_words) in (_BIS_POLICY_RATES | _BIS_PRICES).items()}
    bulk: dict[str, dict[str, pd.Series]] = {}

    def download(code: str) -> pd.Series:
        key, flow = keys[code], flows[code]
        try:
            return bis_download(key, flow=flow)
        except Exception as exc:
            print(f"  {code}: the BIS's API failed ({exc}); read from its bulk file of {flow} instead.")
        if flow not in bulk:
            bulk[flow] = bis_bulk_download([keys[each] for each, of in flows.items() if of == flow], flow)
        values, held = bulk[flow][key], baked.read_series(BIS_BAKED_SOURCE, code)
        return values if held is None else pd.concat([values, held.loc[held.index > values.index[-1]]]).rename(code)

    def comment(code: str, title: str) -> str:
        if code in _BIS_PRICES:
            return (
                f"BIS, long series on consumer prices, series {code}: {title}.\n"
                f"Every value the BIS gives, as ratesplot.{_BIS_READ_BY[code]} reads it: each month dated by its first day, not seasonally adjusted.\n"
                "Written by tools/bake_archives.py --only bis (ratesplot.bake), read by ratesplot.baked;\n"
                "not edited by hand."
            )
        return (
            f"BIS, central bank policy rates, series {code}: {title}; daily, {_BIS_POLICY_RATES[code][2]}.\n"
            f"{_BIS_POLICY_RATES[code][3]}\n"
            f"Every value the BIS gives, as ratesplot.{_BIS_READ_BY.get(code, 'no_data')} reads it: each day dated by itself, in percent, a day without one left out.\n"
            "Written by tools/bake_archives.py --only bis (ratesplot.bake), read by ratesplot.baked;\n"
            "not edited by hand."
        )

    titles = {code: title for code, (_key, title, *_words) in (_BIS_POLICY_RATES | _BIS_PRICES).items()}
    return _bake_live_series(BIS_BAKED_SOURCE, titles, download, comment, folder, accept_withdrawn)


# How long the first bake waits between two of its requests to Frankfurter, which answered 429 (too many) to eleven in
# three seconds (2026-12-23). The daily job makes two in all, a drawing one a metal.
FRANKFURTER_SPACING_SECONDS = 5


# Gold and silver (54.13, ``metals``): each metal's file under Frankfurter's name and the World Bank's, which holds the other
# commodities' monthly prices too (56.2 (b), ``commodities``).
def frankfurter_baked_codes() -> list[str]:
    """The names of Frankfurter's baked files: the metals' codes."""
    return list(METAL_CODES)


def bake_frankfurter_history(folder: Path | None = None, *, accept_withdrawn: bool = False) -> list[SeriesBake]:
    """Bake Frankfurter's daily gold, silver, platinum and palladium, in U.S. dollars, into ``ratesplot/data/frankfurter/`` (54.13).

    As every live source is baked (``_bake_live_series``: ``folder``,
    ``accept_withdrawn``, what is printed and returned), but asked only for
    its last 24 months where a bake is there, the days before kept: the
    whole of silver took 22 years' requests of up to 8 s each, and a long
    span can time out (surveyed 2026-12-23). The first bake asks for it two
    years at a time. The last ``metals.UNSETTLED_DAYS`` days are left out,
    as Frankfurter still revises its newest.
    """
    print("Baking Frankfurter's metals …")
    settled = pd.Timestamp.today().normalize() - pd.Timedelta(days=UNSETTLED_DAYS)

    def download(code: str) -> pd.Series:
        held = baked.read_series(FRANKFURTER_BAKED_SOURCE, code)
        start = FRANKFURTER_FROM[code] if held is None else max(held.index[-1] - RECENT_PART_REVISED, FRANKFURTER_FROM[code])
        parts = [] if held is None else [held.loc[held.index < start]]
        while start <= settled:
            end = min(start + pd.DateOffset(years=2) - pd.Timedelta(days=1), settled)
            if len(parts) > 1:
                time.sleep(FRANKFURTER_SPACING_SECONDS)
            parts.append(frankfurter_download(code, start, end))
            start = end + pd.Timedelta(days=1)
        return pd.concat(parts).rename(code)

    def comment(code: str, title: str) -> str:
        return (
            f"Frankfurter (api.frankfurter.dev), {code} in USD: {title}.\n"
            "Every weekday it gives, dated as it dates it, a day after the price's own (ratesplot.metals moves it back);\n"
            f"its weekend days, which repeat Friday's, and its last {UNSETTLED_DAYS} days, still being revised, are left out.\n"
            "Written by tools/bake_archives.py --only frankfurter (ratesplot.bake), read by ratesplot.baked;\n"
            "not edited by hand."
        )

    titles = {code: f"{METAL_NAMES[code].lower()}, U.S. dollars per troy ounce, a blend of the daily rates of central banks" for code in METAL_CODES}
    return _bake_live_series(FRANKFURTER_BAKED_SOURCE, titles, download, comment, folder, accept_withdrawn)


def worldbank_baked_codes() -> list[str]:
    """The names of the World Bank's baked files: the codes of the commodities read from its workbook."""
    return list(WORLD_BANK_COLUMNS)


def bake_worldbank_history(folder: Path | None = None, *, accept_withdrawn: bool = False) -> list[SeriesBake]:
    """Bake the World Bank's monthly prices of commodities, whole, into ``ratesplot/data/worldbank/`` (54.13, 56.2 (b)), as every live source is baked; its workbook is downloaded once for all."""
    print("Baking the World Bank's prices of commodities …")
    try:
        months: pd.DataFrame | Exception = world_bank_download()
    except Exception as exc:
        months = exc

    def download(code: str) -> pd.Series:
        if isinstance(months, Exception):
            raise months
        return months[code].dropna().rename(code)

    def comment(code: str, title: str) -> str:
        return (
            f"World Bank Commodity Price Data (The Pink Sheet), monthly prices, {WORLD_BANK_COLUMNS[code][0]}: {title}.\n"
            "Every month it gives, dated by the month's first day.\n"
            "Written by tools/bake_archives.py --only worldbank (ratesplot.bake), read by ratesplot.baked;\n"
            "not edited by hand."
        )

    units = {"($/troy oz)": "troy ounce", "($/mt)": "tonne", "($/mmbtu)": "million Btu", "($/kg)": "kilogram", "($/dmtu)": "dry tonne"}
    titles = {code: f"nominal U.S. dollars per {units[unit]}, the month's average" for code, (_heading, unit) in WORLD_BANK_COLUMNS.items()}
    titles["IRO"] = ("from 2006 nominal U.S. dollars per dry tonne of ore, the month's average, landed in China; before it U.S. cents per 1 % of iron in a dry tonne\n"
                     "(dmtu), Brazil's contract price for the year, f.o.b. Brazil, as the workbook's Description sheet says; the program draws those for a tonne (ratesplot.commodities)")
    return _bake_live_series(WORLD_BANK_BAKED_SOURCE, titles, download, comment, folder, accept_withdrawn)


# Alberta's files (56.10; ``alberta_data``): each one's title, and the licence of its figures.
_OGL_ALBERTA = "Contains information licensed under the Open Government Licence - Alberta (https://open.alberta.ca/licence)"
_ALBERTA_TITLES = {
    WCS_SERIES: ("Western Canadian Select at Hardisty, U.S. dollars per barrel, the settlement price of each month of production: from 2009-01 the files \"BVM components\" "
                 "(https://open.alberta.ca/publications/bvm-components),\nto 2008-12 the Alberta Economic Dashboard (https://economicdashboard.alberta.ca)", _OGL_ALBERTA + "; to 2008-12, see LICENCE.txt"),
    AECO_SERIES: ("the Alberta Market Price of natural gas at AB-NIT (AECO), from NGX, Canadian dollars per gigajoule, the month's average by volume,\n"
                  "from the \"Monthly reference price calculations\" (https://open.alberta.ca/publications/monthly-reference-price-calculations-2026 and the years before)", _OGL_ALBERTA),
    ALBERTA_AVERAGE_SERIES: ("the Weighted Average Price of Alberta Gas, Canadian dollars per gigajoule, the month's average by volume before transport, marketing and fuel are taken off, to 2010-12,\n"
                             "from the \"Monthly reference price calculations\" (https://open.alberta.ca/publications/monthly-reference-price-calculations-2010 and the years before)", _OGL_ALBERTA),
    ALBERTA_WORKED_OUT_SERIES: ("WORKED OUT by ratesplot, no published figure: the Weighted Average Price of Alberta Gas, Canadian dollars per gigajoule, in the 23 months of 1994 to 2010 without a calculation.\n"
                                "Method: the month's published Natural Gas Reference Price (the Alberta Economic Dashboard's) over the pipeline's fuel factor, plus what is taken off for transport and marketing, both\n"
                                "drawn straight between the published months on either side (ratesplot.alberta_data.worked_out). In trials on known months, a year taken out at once:\n"
                                f"RMS C${WORKED_OUT_WITHIN[0]:.3f}, worst C${WORKED_OUT_WITHIN[1]:.3f} a gigajoule, made, as these are, with the dashboard's misprints of 2007-10 and 2008-06 put right first. 2002-01 is from its 3.17; the\n"
                                "province's web page has 3.71. A figure published for one of these months, once it is in AVG.csv, is drawn in its place", "See LICENCE.txt"),
    ALBERTA_MARKET_SERIES: ("the average market price of Alberta's natural gas, 1988-01 to 1993-12, Canadian dollars per gigajoule, from the Alberta Economic Dashboard\n"
                            "(https://economicdashboard.alberta.ca), whose table goes on with the Natural Gas Reference Price, not kept", "See LICENCE.txt"),
}
assert tuple(_ALBERTA_TITLES) == ALBERTA_SERIES_READ


def alberta_baked_codes() -> list[str]:
    """The names of the Government of Alberta's baked files (``commodities.ALBERTA_SERIES_READ``)."""
    return list(ALBERTA_SERIES_READ)


def bake_alberta_history(
    folder: Path | None = None, *, accept_withdrawn: bool = False, ask: alberta_data.Asker | None = None, today: pd.Timestamp | None = None
) -> list[SeriesBake]:
    """Bake the months of Alberta's oil and gas prices that are due, into ``ratesplot/data/alberta/`` (56.10): the one reader of its files (``alberta_data.Asker``).

    Terry: "We only poll for data we need". So, until a month's figure can be out
    (``commodities.ALBERTA_OUT``), nothing is asked; from then on, each run until it is there:

    * oil: the page that lists the yearly files, then the year's, whose months go over those baked;
    * gas: the year's page, then the month's calculation, read once.

    History, asked for once: the average price of Alberta's gas to 2010 and, in a file apart, its 23 months
    without a calculation, worked out (``alberta_data.worked_out``); the market price before it.

    A file missing here is read from its first month on, what the dashboard alone has in one
    request, and the run then makes as many requests as that takes (``alberta_data.HISTORY_REQUESTS``:
    by hand, once). A month overdue, a page or a file changed, and a refusal each fail the series
    asked for, whose file stays as it was. ``folder`` and ``accept_withdrawn`` as every live
    source's; ``ask`` and ``today`` for the harnesses.
    """
    print("Baking the Government of Alberta's prices of crude oil and natural gas …")
    today = today or pd.Timestamp.now(tz="UTC").tz_localize(None).normalize()
    whole = any(baked.read_series(ALBERTA_BAKED_SOURCE, code) is None for code in ALBERTA_SERIES_READ)
    ask = ask or (alberta_data.Asker(requests_a_run=alberta_data.HISTORY_REQUESTS) if whole else alberta_data.Asker())
    run = _AskedInRuns(ALBERTA_BAKED_SOURCE, ALBERTA_SERIES_READ, ask)
    month_on = pd.DateOffset(months=1)

    tables: dict[str, bytes] = {}

    def table(code: str) -> bytes:
        if code not in tables:
            tables[code] = ask(alberta_data.dashboard_address(code))
        return tables[code]

    def older(code: str) -> None:
        if run.held[code] is None:
            run.take({code: alberta_data.parse_dashboard(table(code), code)}, over=False)

    def next_month(code: str, first: pd.Timestamp) -> pd.Timestamp:
        had = run.held[code]
        return first if had is None else max(first, had.index[-1] + month_on)

    def oil() -> None:
        month, listed = next_month(WCS_SERIES, alberta_data.COMPONENTS_FROM), None
        while alberta_data.is_due(WCS_SERIES, month, today):
            listed = listed or alberta_data.files_listed(ask(alberta_data.COMPONENTS_PAGE))
            address = listed.get(alberta_data.components_title(month.year))
            if address is None:
                raise alberta_data.lacking(WCS_SERIES, month, today, "Alberta's page of the yearly files")
            values = alberta_data.parse_components(alberta_data.pdf_lines(ask(address)), month.year)
            if month not in values.index:
                raise alberta_data.lacking(WCS_SERIES, month, today, f"Alberta's file of {month.year}")
            run.take({WCS_SERIES: values}, over=True)
            month = values.index[-1] + month_on

    def averages() -> None:
        """The average price of Alberta's gas, 1994 to 2010, history read once, and its months without a calculation."""
        if run.held[ALBERTA_AVERAGE_SERIES] is not None and run.held[ALBERTA_WORKED_OUT_SERIES] is not None:
            return
        listed, found = {}, {}
        for month in pd.date_range(alberta_data.OLDER_FROM, alberta_data.OLDER_TO, freq="MS").difference(pd.DatetimeIndex(alberta_data.NO_CALCULATION)):
            if month.year not in listed:
                listed[month.year] = year_of_gas(month)
            address = listed[month.year].get(alberta_data.month_title(month))
            if address is None:
                raise ValueError(f"Alberta's page of {month.year}'s gas prices has nothing for {month:%Y-%m}")
            found[month] = alberta_data.parse_older_calculation(alberta_data.pdf_lines(ask(address)), month)
        reference = alberta_data.reference_price(table(ALBERTA_MARKET_SERIES))
        run.take({ALBERTA_AVERAGE_SERIES: pd.Series({month: each.average for month, each in found.items()}, name=ALBERTA_AVERAGE_SERIES),
                  ALBERTA_WORKED_OUT_SERIES: alberta_data.worked_out(found, reference).rename(ALBERTA_WORKED_OUT_SERIES)}, over=True)

    def year_of_gas(month: pd.Timestamp) -> dict[str, str]:
        try:
            return alberta_data.files_listed(ask(alberta_data.CALCULATIONS_PAGE.format(year=month.year)))
        except requests.HTTPError as exc:
            if exc.response is None or exc.response.status_code != 404:
                raise
            raise alberta_data.lacking(AECO_SERIES, month, today, f"Alberta's site, with no page of {month.year}'s gas prices,") from None

    def gas() -> None:
        month, listed = next_month(AECO_SERIES, AECO_FROM), {}
        while alberta_data.is_due(AECO_SERIES, month, today):
            if month.year not in listed:
                listed[month.year] = year_of_gas(month)
            address = listed[month.year].get(alberta_data.month_title(month))
            if address is None:
                raise alberta_data.lacking(AECO_SERIES, month, today, f"Alberta's page of {month.year}'s gas prices")
            found = alberta_data.parse_calculation(alberta_data.pdf_lines(ask(address)), month)
            run.take({AECO_SERIES: pd.Series([found.market], index=[month], name=AECO_SERIES)}, over=False)
            month += month_on

    for code in alberta_data.DASHBOARD_TABLES:
        run.step((code,), partial(older, code))
    run.step((WCS_SERIES,), oil)
    run.step((ALBERTA_AVERAGE_SERIES, ALBERTA_WORKED_OUT_SERIES), averages)
    run.step((AECO_SERIES,), gas)

    dated = {ALBERTA_WORKED_OUT_SERIES: "", ALBERTA_AVERAGE_SERIES: ", as published, misprints too (ratesplot.commodities mends them); 23 months have none (AVGW.csv)"}

    def comment(code: str, title: str) -> str:
        return (
            f"{'' if code == ALBERTA_WORKED_OUT_SERIES else 'Source: Government of Alberta: '}{title}.\n"
            f"{_ALBERTA_TITLES[code][1]}.\n"
            f"Each month by its first day{dated.get(code, ', as published')}.\n"
            "Written by tools/bake_archives.py --only alberta (ratesplot.bake), read by ratesplot.baked;\n"
            "not edited by hand."
        )

    return run.bake({code: title for code, (title, _licence) in _ALBERTA_TITLES.items()}, comment, folder, accept_withdrawn)


def oecd_baked_codes() -> list[str]:
    """The names of the OECD's baked share-price indexes: its areas' codes ("CAN", "EA20")."""
    return list(AREAS.values())


def bake_oecd_history(folder: Path | None = None, *, accept_withdrawn: bool = False) -> list[SeriesBake]:
    """Bake the OECD's monthly share-price indexes, whole, into ``ratesplot/data/oecd/`` (batch 57), as every live source is baked; one request for all."""
    print("Baking the OECD's share prices …")
    try:
        table: pd.DataFrame | Exception = shares_download()
    except Exception as exc:
        table = exc

    def download(code: str) -> pd.Series:
        if isinstance(table, Exception):
            raise table
        return table[code].dropna().rename(code)

    def comment(code: str, title: str) -> str:
        return (
            f"OECD, Financial market, {title} (https://data-explorer.oecd.org/, DSD_STES@DF_FINMARK, {code}.M.SHARE.IX).\n"
            "Every month it gives, dated by the month's first day.\n"
            "Written by tools/bake_archives.py --only oecd (ratesplot.bake), read by ratesplot.baked;\n"
            "not edited by hand."
        )

    places = {area: "the euro area" if key == "eu" else nation_by_key(key).name for key, area in AREAS.items()}
    titles = {area: f"Share prices, {place}, the month's average, {SHARES_BASE_YEAR} = 100, not seasonally adjusted" for area, place in places.items()}
    return _bake_live_series(OECD_BAKED_SOURCE, titles, download, comment, folder, accept_withdrawn)


def companies_baked_codes() -> list[str]:
    """The names of the baked files of the companies' figures: of their market values their codes ("NVDA"), then of a share's price, earnings and revenue ("NVDA_price", 14.1); none of the results of a company that has filed none since its listing (Anthropic). Last the price of another class of share, "SAMSUNG_preferred"."""
    of_a_share = [share_code(code, measure) for code in COMPANY_NAMES for measure in (PRICE, EARNINGS, REVENUE)]
    other_classes = [share_code(code, share) for code, each in companies_abroad.ABROAD.items() for share in each.shares if share != companies_abroad.COMMON]
    return [*COMPANY_NAMES, *(name for name in of_a_share if name.endswith(PRICE) or baked.data_file(COMPANIES_BAKED_SOURCE, name).exists()), *other_classes]


def _abroad_comment(code: str, measure: str) -> str:
    """What the comment of a file of a company not listed in New York says of its figures (``companies_abroad``)."""
    if measure in (EARNINGS, REVENUE):
        currency = {"KRW": "won", "CNY": "yuan"}.get(REPORTED_IN.get((code, measure), ""), "U.S. dollars, as it gives them itself")
        how = "Added up from" if measure == EARNINGS else "Worked out, revenue over the average diluted shares, from"
        return (f"{currency}, over the twelve months to the end of each quarter, in the shares of that day: no later split is worked in (companies.SPLITS).\n"
                f"{how} the figures of its own reports as first given{', but 2007 as in those of 2008 and 2010 as in those of 2011' if code == 'SKHY' else ''}, typed by hand into results.csv (ratesplot.companies_abroad).\n"
                + ("" if code != "SAMSUNG" else "To 2008-12 at the years' ends alone: its parts of a year before 2008 gave the parent company's sales, not the group's. 2008's by the accounting rules of 2009's figures.\n" if measure == REVENUE
                   else "Before 2009 a part of a year is the parent company's, a year the group's; the two profits are within 4 % from 1999 on.\n"))
    if measure:
        first = {"ARAMCO": " Its first figure is the price of its offering, on the day it was listed.", "SAMSUNG": " From 2019-09 to 2025-09 of one family's, the other holding none." if measure == PRICE else (
                     "\nTo 2009-09 the common share's price times the ratio of the two in the same fund's report. ESTIMATED, the mean of the ratios at the half-years on both sides, since no report gives\n"
                     "them: the prices of 1998-03, 1998-09, 1999-03, 1999-09, 2000-03, 2000-09, 2001-03, 2002-03, 2002-09, 2003-03 and 2003-09 (some 5 % off, RMS, or 0.5 % of the company's value)."),
                 "TENCENT": " Its first figure is the price of its offering, on the day it was listed."}.get(code, "")
        if code != "ARAMCO":
            first += ("\nTo 2019-06 from the older reports (forms N-Q, N-CSR, N-CSRS and N-30D), read once: the index funds' price, or, where none held the share, the one most\n"
                      "other funds give alike, which may be up to 3 % from the closing price.")
        return ("U.S. dollars, at each quarter's end, in the shares of that day: no later split is worked in (companies.SPLITS). The exchange's closing\n"
                "price, from what American index funds of two families report to the U.S. Securities and Exchange Commission (form N-PORT) where they\n"
                f"agree, at the exchange rate they give (ratesplot.companies_abroad).{first}\n")
    return ("U.S. dollars, to the million, at each quarter's end (and on the day it was listed, where that is the first).\n"
            "Worked out: the price of a share, from what American index funds report to the U.S. Securities and Exchange Commission (form N-PORT), times the\n"
            "shares there are but for those the company holds, from its own reports, typed by hand into counts.csv; each class at its own price\n"
            "(ratesplot.companies_abroad). A quarter whose number of shares isn't typed yet has the nearest one's, and is worked out again.\n")


def companies_comment(name: str, title: str) -> str:
    """The comment of the companies' baked file ``name`` (``companies_baked_codes``)."""
    code, _line, measure = name.partition("_")
    if code in companies_abroad.ABROAD:
        return f"{title}, {_abroad_comment(code, measure)}Written by tools/bake_archives.py --only companies (ratesplot.bake), read by ratesplot.companies;\nnot edited by hand."
    what = {
        "": "U.S. dollars, to the million, at each quarter's end (and on the day it was listed, where that is the first).\n"
            "Worked out: the price of a share, from what money managers report to the U.S. Securities and Exchange Commission (form 13F),\n"
            "times the shares outstanding, every class counted, from the company's own reports (ratesplot.companies_sources).\n",
        PRICE: "U.S. dollars, at each quarter's end (and on the day it was listed, where that is the first), in the shares of that day:\n"
               "no later split is worked in (companies.SPLITS). From what money managers report to the U.S. Securities and Exchange Commission\n"
               "(form 13F), its value over the number of shares, where two agree (ratesplot.companies_sources).\n",
        EARNINGS: "{currency}, diluted{older}, over the twelve months to the end of each of the company's quarters, in the shares of that day:\n"
                  "no later split is worked in (companies.SPLITS). Added up from the figures of its reports to the U.S. Securities and Exchange\n"
                  "Commission, as first filed{but} (ratesplot.companies_sources).\n",
        REVENUE: "{currency}, over the twelve months to the end of each of the company's quarters, in the shares of that day:\n"
                 "no later split is worked in (companies.SPLITS). Worked out: the revenue its reports to the U.S. Securities and Exchange\n"
                 "Commission give, as first filed{but}, over the average diluted shares{older} of the same twelve months, a fourth quarter's own estimated where\n"
                 "neither a report nor an earnings release states it (ratesplot.companies_sources).\n",
    }[measure].format(currency="Euro" if REPORTED_IN.get((code, measure)) == "EUR" else "U.S. dollars",
                      older=" (to 1996 or 1997 by the older rules: fully diluted, or primary)" if code in OLDER_EARNINGS else "",
                      but=" but for what docs/help/companies.md names" if code in OLDER_EARNINGS else "")
    return f"{title}, {what}Written by tools/bake_archives.py --only companies (ratesplot.bake), read by ratesplot.companies;\nnot edited by hand."


def bake_companies_history(folder: Path | None = None, *, accept_withdrawn: bool = False) -> list[SeriesBake]:
    """Add each quarter's market value of the largest companies, once it is out, to ``ratesplot/data/companies/`` (14.0), and a share's price, earnings and revenue (14.1), worked out from filings with the SEC (``companies_sources``; those not listed in New York, ``companies_abroad``); most days nothing is due and nothing is asked.

    The history before was worked out by hand once, by the same reader from 2013-06 and from older filings before
    (``companies``), and is not read again here.
    """
    print("Baking the largest companies' market values …")
    companies_sources.forget_answers()
    companies_abroad.forget_answers()
    today = pd.Timestamp.now().normalize()

    def history(name: str) -> pd.Series | None:
        return baked.read_series(COMPANIES_BAKED_SOURCE, name)

    def download(name: str) -> pd.Series:
        code, _line, measure = name.partition("_")
        known = history(name)
        if code in companies_abroad.ABROAD:
            return companies_abroad.carried_on_abroad(code, measure, history, today).rename(name)
        if measure in (EARNINGS, REVENUE) and (known is not None or listed_on(code) is not None):
            return companies_sources.results_carried_on(code, measure, known, today, history(code).index[0]).rename(name)
        if known is None:
            raise ValueError("it has no history to add to")
        if measure == PRICE:
            return companies_sources.prices_carried_on(code, known, companies_sources.carried_on(code, history(code), today)).rename(name)
        return companies_sources.carried_on(code, known, today).rename(name)

    titles = {code: f"{name}'s market value" for code, name in COMPANY_NAMES.items()}
    for code, name in COMPANY_NAMES.items():
        for measure, title in ((PRICE, "price of a share"), (EARNINGS, "earnings a share"), (REVENUE, "revenue a share")):
            # Of a company that has filed no results since its listing, none before it does; the file of any other gone is a fault.
            if measure == PRICE or history(share_code(code, measure)) is not None or listed_on(code) is None or companies_sources.first_results(code, measure, today, history(code).index[0]):
                titles[share_code(code, measure)] = f"{name}'s {title}"
    for code, each in companies_abroad.ABROAD.items():
        titles |= {share_code(code, share): f"{COMPANY_NAMES[code]}'s price of a {share} share" for share in each.shares if share != companies_abroad.COMMON}
    return _bake_live_series(COMPANIES_BAKED_SOURCE, titles, download, companies_comment, folder, accept_withdrawn)


def g5_baked_codes() -> list[str]:
    """The names of the baked files of the euro nations' own currencies: FRED's, and Eurostat's of the ECU."""
    return [series for series, _inverted, _factor in OWN_CURRENCY.values()]


def bake_g5_history(folder: Path | None = None, *, accept_withdrawn: bool = False) -> list[SeriesBake]:
    """Bake the euro nations' own currencies against the U.S. dollar to 1998-12 into ``ratesplot/data/g5/`` (batch 57), and the ECU, the European Union's (13.1): a history that no longer changes, not in the daily job."""
    print("Baking the euro nations' own currencies …")

    def download(code: str) -> pd.Series:
        if code == ECU_SERIES:
            dataset, currency = code.split(".")
            answer = de_get(EUROSTAT_DATASET_URL.format(dataset=dataset), {"freq": "M", "statinfo": "AVG", "unit": "NAC", "currency": currency}).json()
            months = parse_jsonstat(answer, "NAC").dropna().loc[:"1998-12-31"]  # each dated by its last day: by its first here, as FRED's are
            return months.set_axis(months.index.to_period("M").start_time).rename_axis(None).rename(code)
        frame = fetch_fred_csv(code)
        return frame.set_index(DATE_COLUMN)[code].astype(float).dropna().loc[:"1998-12-31"].rename(code)

    def comment(code: str, title: str) -> str:
        source = ("Eurostat, Euro/ECU exchange rates, monthly data" if code == ECU_SERIES
                  else "Board of Governors of the Federal Reserve System, G.5 Foreign Exchange Rates, by FRED")
        return (
            f"{source}, {code}: {title}.\n"
            "Every month to 1998-12, dated by the month's first day.\n"
            "Written by tools/bake_archives.py --only g5 (ratesplot.bake), read by ratesplot.baked;\n"
            "not edited by hand."
        )

    titles = {series: "U.S. dollars per ECU, the month's average" if series == ECU_SERIES
              else f"{nation_by_key(key).name}'s own currency before the euro, {'U.S. dollars per unit' if inverted else 'units per U.S. dollar'}, the month's average"
              for key, (series, inverted, _factor) in OWN_CURRENCY.items()}
    return _bake_live_series(G5_BAKED_SOURCE, titles, download, comment, folder, accept_withdrawn)


def revenue_baked_codes() -> list[str]:
    """The names of the baked files of government revenue: a nation's key and a level's letter, "us_f"."""
    return [revenue_code(key, letter) for key, letter in revenue_sources.REVENUE_READERS]


def bake_revenue_history(folder: Path | None = None, *, accept_withdrawn: bool = False) -> list[SeriesBake]:
    """Bake each government's revenue over twelve months, by nation and level, into ``ratesplot/data/revenue/`` (batch 58.1): worked out from the sources' figures by ``revenue_sources``, which no drawing asks."""
    print("Baking governments' revenue by nation and level …")
    revenue_sources.forget_answers()
    readers = {revenue_code(key, letter): (key, letter, *reader) for (key, letter), reader in revenue_sources.REVENUE_READERS.items()}

    def download(code: str) -> pd.Series:
        values = readers[code][2]()
        if values.empty or not (values > 0).all():
            raise ValueError("no figures, or one that is not above zero")
        # To the unit: the sources give millions at the finest.
        return values.round(0).rename(code)

    def comment(code: str, title: str) -> str:
        return (
            f"Government revenue, {title}, from {readers[code][3]}.\n"
            "The revenue of the twelve months to each date, in units of the nation's currency, worked out from the source's quarters or\n"
            "years as ratesplot.revenue_sources says; what other governments pay it is in it.\n"
            "Written by tools/bake_archives.py --only revenue (ratesplot.bake), read by ratesplot.baked;\n"
            "not edited by hand."
        )

    titles = {}
    for code, (key, letter, _reader, _words) in readers.items():
        level = "all levels together" if letter == GENERAL_LEVEL else dict(nation_by_key(key).level_boxes).get(letter, "National")
        titles[code] = f"{nation_by_key(key).name}, {level}"
    return _bake_live_series(REVENUE_BAKED_SOURCE, titles, download, comment, folder, accept_withdrawn)


def listed_baked_codes() -> list[str]:
    """The names of the baked files of the listed companies' value: a nation's key, "us"."""
    return list(listed_sources.LISTED_READERS)


def bake_listed_history(folder: Path | None = None, *, accept_withdrawn: bool = False) -> list[SeriesBake]:
    """Bake the value of each nation's listed companies into ``ratesplot/data/listed/`` (25.1): from the sources ``listed_sources`` names, some ten requests, which no drawing asks."""
    print("Baking the value of the nations' listed companies …")
    listed_sources.forget_answers()

    def download(code: str) -> pd.Series:
        values = listed_sources.LISTED_READERS[code][0]()
        if values.empty or not (values > 0).all():
            raise ValueError("no figures, or one that is not above zero")
        if doubt := listed_sources.doubted_year(code, values, baked.read_series(LISTED_BAKED_SOURCE, code)):
            raise ValueError(doubt)
        # To the unit: the sources give millions at the finest, and a figure turned from dollars has no more digits than they.
        return values.round(0).rename(code)

    def comment(code: str, title: str) -> str:
        return (
            f"The value of the listed companies of {title}, from {listed_sources.LISTED_READERS[code][1]}.\n"
            "Market value on each date, in units of the nation's currency.\n"
            "Written by tools/bake_archives.py --only listed (ratesplot.bake), read by ratesplot.baked;\n"
            "not edited by hand."
        )

    titles = {code: nation_by_key(code).name for code in listed_sources.LISTED_READERS}
    return _bake_live_series(LISTED_BAKED_SOURCE, titles, download, comment, folder, accept_withdrawn)


def usgs_baked_codes() -> list[str]:
    """The name of the U.S. Geological Survey's baked file: silver's yearly price."""
    return [USGS_SILVER_CODE]


def bake_usgs_history(folder: Path | None = None, *, accept_withdrawn: bool = False) -> list[SeriesBake]:
    """Bake the U.S. Geological Survey's yearly silver, 1900 to 1959, into ``ratesplot/data/usgs/`` (54.13): a history that no longer changes, not in the daily job."""
    print("Baking the U.S. Geological Survey's silver …")

    def download(code: str) -> pd.Series:
        return parse_usgs(metals_get(USGS_SILVER_URL).content).loc[:"1959-12-31"].rename(code)

    def comment(code: str, title: str) -> str:
        return (
            f"U.S. Geological Survey, Data Series 140, Historical statistics for mineral commodities, {code}: {title}.\n"
            "Its unit value in dollars a tonne over 32,150.7 ounces, each year to 1959, dated by its first day.\n"
            "Written by tools/bake_archives.py --only usgs (ratesplot.bake), read by ratesplot.baked;\n"
            "not edited by hand."
        )

    titles = {USGS_SILVER_CODE: "silver, U.S. dollars per troy ounce, the year's average"}
    return _bake_live_series(USGS_BAKED_SOURCE, titles, download, comment, folder, accept_withdrawn)


def oil_baked_codes() -> list[str]:
    """The names of the older oil and gas files (56.5): WTI's monthly price from FRED and the EIA's future by the day, and the EIA's yearly wellhead price of gas."""
    return [OLD_WTI_SERIES, WTI_FUTURE_SERIES, OLD_GAS_SERIES]


def bake_oil_history(folder: Path | None = None, *, accept_withdrawn: bool = False, saved_futures: Path | None = None, saved_wellhead: Path | None = None) -> list[SeriesBake]:
    """Bake WTI's prices before its daily spot price, and U.S. gas's by the year before 1960, into ``ratesplot/data/oil/`` (56.5): histories that no longer change, not in the daily job.

    ``saved_futures``: the EIA's workbook of the exchange's futures, saved in a
    browser (www.eia.gov refuses programs); without it the future's file is
    left as it is. ``saved_wellhead``: the EIA's yearly wellhead price, ``year,usd_per_mcf``
    (taken from NG_Analysis's archived copy of the EIA's bulk file of 2026-12-22); the same.
    """
    print("Baking the older oil and gas prices …")
    day = pd.Timedelta(days=1)

    def download(code: str) -> pd.Series:
        if code == OLD_WTI_SERIES:
            months = fetch_fred_csv(code).set_index(DATE_COLUMN)[code].astype(float)
            return months.loc[months.index < DAILY_FROM["WTI"].replace(day=1)]
        if code == OLD_GAS_SERIES:
            return parse_wellhead_years(saved_wellhead.read_text(encoding="utf-8")).rename(code)
        return parse_eia_future(saved_futures.read_bytes()).loc[DAILY_FROM["WTI"]:WTI_SPOT_FROM - day]

    def comment(code: str, title: str) -> str:
        return (
            f"{title}.\n"
            "Written by tools/bake_archives.py --only oil (ratesplot.bake), read by ratesplot.baked;\n"
            "not edited by hand."
        )

    titles = {OLD_WTI_SERIES: f"FRED (Federal Reserve Bank of St. Louis), series {OLD_WTI_SERIES}: Spot Crude Oil Price: West Texas Intermediate (WTI), dollars per barrel; "
                              "monthly, dated by the month's first day, to 1983-03, its later months not kept"}
    if saved_futures is None:
        print(f"  {WTI_FUTURE_SERIES}: left as it is (--eia-futures gives the EIA's workbook).")
    else:
        titles[WTI_FUTURE_SERIES] = (f"U.S. Energy Information Administration, series {WTI_FUTURE_SERIES}: Cushing, OK Crude Oil Future Contract 1 (New York Mercantile Exchange), "
                                     "dollars per barrel; each day to 1985-12-31, its later days not kept")
    if saved_wellhead is None:
        print(f"  {OLD_GAS_SERIES}: left as it is (--eia-wellhead gives the EIA's years).")
    else:
        titles[OLD_GAS_SERIES] = ("U.S. Energy Information Administration, series N9190US3, annual: U.S. Natural Gas Wellhead Price, dollars per thousand cubic feet, as published; "
                                  "each year by its first day, to 1959, its later years not kept (ratesplot.commodities divides it by 1.03)")
    return _bake_live_series(OIL_BAKED_SOURCE, titles, download, comment, folder, accept_withdrawn)


# Each band of Statistics Norway's table 10748 the program reads (``no_data.SSB_MORTGAGE_BANDS``), in the table's words
# (read 2026-12-15).
_SSB_BAND_TITLES = {
    "var": "Up to 3 months (floating interest)",
    "1-3": "1 year - 3 years",
    "3-5": "3 years - 5 years",
    "over5": "Over 5 years",
}


def ssb_baked_codes() -> list[str]:
    """The names of Statistics Norway's baked files: every series read (``no_data.SSB_SERIES_READ``), by code."""
    return sorted(SSB_SERIES_READ)


def bake_ssb_history(folder: Path | None = None, *, accept_withdrawn: bool = False) -> list[SeriesBake]:
    """Bake every Statistics Norway series the program reads, whole, into ``ratesplot/data/ssb/`` (batch 14.3, decision 215).

    As every live source is baked (``_bake_live_series``: ``folder``,
    ``accept_withdrawn``, what is printed and returned). Each band as
    ``no_data.parse_ssb_jsonstat`` reads it: each month dated by its first
    day, in percent. One request gives them all, so if it fails every band
    keeps its file.
    """
    print("Baking Statistics Norway's series …")
    table: list[pd.DataFrame | Exception] = []

    def download(code: str) -> pd.Series:
        if not table:
            try:
                table.append(ssb_download())
            except Exception as exc:
                table.append(exc)
        if isinstance(table[0], Exception):
            raise table[0]
        return table[0][code].dropna()

    def comment(code: str, title: str) -> str:
        return (
            f"Statistics Norway, table {SSB_MORTGAGE_TABLE}, interest rates on new loans secured on dwellings, households, loans in total, "
            f"series {code}: {title}; monthly, per cent.\n"
            "Every value the table gives, as ratesplot.no_data reads it: each month dated by its first day.\n"
            "Written by tools/bake_archives.py --only ssb (ratesplot.bake), read by ratesplot.baked;\n"
            "not edited by hand."
        )

    titles = {ssb_code(term): f"Fixed interest period: {_SSB_BAND_TITLES[term]}" for term in SSB_MORTGAGE_BANDS}
    return _bake_live_series(SSB_BAKED_SOURCE, titles, download, comment, folder, accept_withdrawn)


# Japan's three new sources (batch 14.3, decision 188): the Ministry of Finance's yields, the Bank of Japan's series
# and the IMF's consumer prices, each series' title as its source names it (read 2026-11-26).
_MOF_TERM_TITLES = {code: f"Interest rate of Japanese Government Bonds at a constant maturity of {code[:-1]} year"
                    f"{'' if code == '1Y' else 's'}, percent; daily" for code in JP_YIELD_COLUMNS.values()}
_BOJ_TITLES = {
    "STRDCLUCON": "Call Rate, Uncollateralized Overnight, Average (Daily); percent per annum",
    "STRACLUCON": "Call Rate, Uncollateralized Overnight/Average; monthly, percent per annum",
    "STRACLCOON": "Call Rate, Collateralized Overnight (a)/Average(b); monthly, percent per annum",
    "BPBP6JYNEX": "Balance of payments (BPM6), Goods/Exports; monthly, 100 million yen",
    "BPBP6JYNIM": "Balance of payments (BPM6), Goods/Imports; monthly, 100 million yen",
    "BPBP6JYNSC": "Balance of payments (BPM6), Services/Credit; monthly, 100 million yen",
    "BPBP6JYNSD": "Balance of payments (BPM6), Services/Debit; monthly, 100 million yen",
    "BPBP6JYNPIC": "Balance of payments (BPM6), Primary income/Credit; monthly, 100 million yen",
    "BPBP6JYNPID": "Balance of payments (BPM6), Primary income/Debit; monthly, 100 million yen",
    "BPBP6JYNSIC": "Balance of payments (BPM6), Secondary income/Credit; monthly, 100 million yen",
    "BPBP6JYNSID": "Balance of payments (BPM6), Secondary income/Debit; monthly, 100 million yen",
}
_FF_SECTOR_NAMES = {"0": "General government", "1": "Central government", "2": "Local governments"}
_FF_ITEM_NAMES = {"200": "Loans", "300": "Debt securities"}


def _boj_title(code: str) -> str:
    """The Bank's title of one series it bakes (``jp_data.BOJ_SERIES_READ``)."""
    if code.startswith("FOF_FF"):
        annual = code.startswith("FOF_FFYS")
        return (f"Flow of funds (2008 SNA), Liabilities/{_FF_ITEM_NAMES[code[-3:]]}/{_FF_SECTOR_NAMES[code[-5]]}/Stock; "
                f"{'annual, at the end of March (fiscal year)' if annual else 'quarterly'}, 100 million yen")
    return _BOJ_TITLES[code]


def mof_baked_codes() -> list[str]:
    """The names of the Ministry of Finance's baked files: the terms read (``jp_data.JP_YIELD_COLUMNS``), "10Y"."""
    return sorted(JP_YIELD_COLUMNS.values())


def boj_baked_codes() -> list[str]:
    """The names of the Bank of Japan's baked files: every series read (``jp_data.BOJ_SERIES_READ``), by code."""
    return sorted(code for _db, code in BOJ_SERIES_READ)


def imf_baked_codes() -> list[str]:
    """The names of the IMF's baked files: Japan's consumer price index (``jp_data.IMF_CPI_KEY``) and South Korea's, India's, China's, Mexico's, South Africa's, Brazil's and Switzerland's series (``kr_data.KR_CPI_KEY``, ``KR_IMF_READ``, ``in_data.IN_CPI_KEY``, ``IN_IMF_READ``, ``cn_data.CN_CPI_KEY``, ``CN_IMF_READ``, ``mx_data.MX_CPI_KEY``, ``MX_IMF_READ``, ``za_data.ZA_IMF_READ``, ``br_data.BR_CPI_KEY``, ``BR_IMF_REQUESTS``, ``ch_data.CH_CPI_KEY``, ``CH_IMF_READ``)."""
    return [IMF_CPI_KEY, KR_CPI_KEY, IN_CPI_KEY, CN_CPI_KEY, mx_data.MX_CPI_KEY, br_data.BR_CPI_KEY, ch_data.CH_CPI_KEY, *(key for _flow, keys in _IMF_REQUESTS for key in keys)]


# The nations of ``euro_data`` whose GDP before Eurostat's is the IMF's (``EuroNation.older_gdp``: Sweden's, Poland's, Hungary's and Romania's), and
# what each one's money is called.
_OLDER_GDP_NATIONS = tuple(nation for nation in EUROSTAT_NATIONS.values() if nation.older_gdp is not None)
_MONEY = {"se": "kronor", "pl": "zlotys", "hu": "forints", "ro": "lei"}
# The IMF's series of each nation read from more of its dataflows than consumer prices: each request's dataflow and the keys
# it asks together, one a dataflow but Brazil's.
_IMF_REQUESTS = (
    *(request for read in (KR_IMF_READ, IN_IMF_READ, CN_IMF_READ, mx_data.MX_IMF_READ, za_data.ZA_IMF_READ) for request in read.items()),
    *br_data.BR_IMF_REQUESTS,
    *ch_data.CH_IMF_READ.items(),
    (IMF_OUTLOOK_FLOW, tuple(nation.older_gdp[0] for nation in _OLDER_GDP_NATIONS)),
    (IMF_EXCHANGE_RATES_FLOW, tuple(IMF_RATES_READ.values())),
    *nz_data.NZ_IMF_READ.items(),
    *is_data.IS_IMF_READ.items(),
    (IMF_COMMODITY_FLOW, tuple(IMF_MONTHS.values())),
)
# The IMF's words for the codes of South Korea's, India's, China's, Mexico's, South Africa's, Brazil's and Switzerland's keys (its code lists, read 2026-12-24), for their files' titles.
_IMF_SECTOR_TITLES = {
    "S13": "general government", "S1321": "central government including social security funds", "S1313MIXED": "local governments",
    "S1311B": "budgetary central government", "S1312MIXED": "state governments", "S1311": "central government",
}
_IMF_ITEM_TITLES = {
    "GS": "goods and services", "IN1": "primary income", "IN2": "secondary income",
    "F3_L_SP": "debt securities, liabilities, stock position", "F4_L_SP": "loans, liabilities, stock position",
}
_IMF_SIDE_TITLES = {"CD_T": "credits", "DB_T": "debits"}


_IMF_NATION_TITLES = {"KOR": "South Korea", "IND": "India", "CHN": "China", "MEX": "Mexico", "ZAF": "South Africa", "BRA": "Brazil", "CHE": "Switzerland", "NZL": "New Zealand", "ISL": "Iceland"}
_IMF_CURRENCY_TITLES = {"KOR": "won", "CHN": "yuan", "MEX": "pesos", "ZAF": "rand", "BRA": "reais", "CHE": "francs", "NZL": "New Zealand dollars", "ISL": "krónur"}
# South Africa's own: its three rates and its interest by the month; and what its yearly interest is dated by.
_IMF_OWN_TITLES = {
    za_data.ZA_BILL_KEY: "Interest rates, government, short-term, Treasury bills (91 days), South Africa, percent per annum; monthly",
    za_data.ZA_MONEY_MARKET_KEY: "Interest rates, money market rate, South Africa, percent per annum (the IMF gives no definition); monthly",
    za_data.ZA_PRIME_KEY: "Interest rates, prime lending rate, South Africa, percent per annum, at the month's end; monthly. From 2001-09-05 ratesplot draws it by the day,\n"
                          f"worked out as the BIS's policy rate ({bis_code(za_data.ZA_POLICY_KEY)}) plus {za_data.PRIME_ABOVE_POLICY:.2f}, which every month end since equals",
    za_data.ZA_INTEREST_MONTHS_KEY: "Interest paid, budgetary central government, transactions, cash basis, South Africa, rand, a month's own; monthly",
    ch_data.OLDER_GDP_KEY: f"Gross domestic product, current prices, Switzerland, francs, to {ch_data.OLDER_GDP_TO:%Y} (the World Economic Outlook's, whose later years, its forecasts\n"
                           "among them, are left out); annual",
    nz_data.NZ_CPI_KEY: "Consumer price index, all items, New Zealand, index 2017-Q2 = 100 (to 1925-Q2 the IMF gives one or two quarters a year and 0 for the\n"
                        "rest, all left out); quarterly",
    nz_data.NZ_OLDER_GDP_KEY: f"Gross domestic product, current prices, New Zealand, New Zealand dollars, to {nz_data.OLDER_GDP_TO:%Y} (the World Economic Outlook's, whose later\n"
                              "years, its forecasts among them, are left out); annual",
    nz_data.NZ_BILL_KEY: "Interest rates, Treasury bills, New Zealand, percent per annum; monthly",
    nz_data.NZ_MONEY_MARKET_KEY: "Interest rates, money market rate, New Zealand, percent per annum (ratesplot draws it from 1999-03, and no 0, a blank); monthly",
    is_data.IS_REAL_YIELD_KEY: "Interest rates, government bonds, Iceland, percent per annum: index-linked bonds of about 10 years, a real yield (2022-09 to 2023-05 missing; ratesplot does not draw its misprints, 1992-05, 1995-05 to 1995-10 and 2025-10); monthly",
    is_data.IS_OLDER_DEBT_KEY: f"General government gross debt, Iceland, krónur, to {is_data.OLDER_DEBT_TO:%Y} (the World Economic Outlook's, whose later years, its forecasts\n"
                               "among them, are left out); annual",
    is_data.IS_OLDER_GDP_KEY: f"Gross domestic product, current prices, Iceland, krónur, to {is_data.OLDER_GDP_TO:%Y} (the World Economic Outlook's, whose later years, its\n"
                              "forecasts among them, are left out); annual",
    **{nation.older_gdp[0]: f"Gross domestic product, current prices, {nation.name}, {_MONEY[nation.key]}, to {nation.older_gdp[1]:%Y} (the World Economic Outlook's, whose later years, its forecasts\n"
                            "among them, are left out); annual"
       for nation in _OLDER_GDP_NATIONS},
    IMF_MONTHS["XPD"]: "Primary commodity prices, palladium, U.S. dollars per troy ounce, the month's average; monthly",
    **{key: f"Exchange rates, national currency per US dollar, period average, {currency} in the money of today, to {IMF_RATES_TO:%Y-%m} (the ECB's days follow); monthly"
       for currency, key in IMF_RATES_READ.items()},
}
# The outlook's series, each with the last year of it kept: nothing the IMF forecasts is baked. And the exchange rates, with the last month.
_IMF_KEPT_TO = {ch_data.OLDER_GDP_KEY: ch_data.OLDER_GDP_TO, **{nation.older_gdp[0]: nation.older_gdp[1] for nation in _OLDER_GDP_NATIONS}, nz_data.NZ_OLDER_GDP_KEY: nz_data.OLDER_GDP_TO,
                **dict.fromkeys(IMF_RATES_READ.values(), IMF_RATES_TO),
                is_data.IS_OLDER_DEBT_KEY: is_data.OLDER_DEBT_TO, is_data.IS_OLDER_GDP_KEY: is_data.OLDER_GDP_TO}
# And the first day kept of one whose older figures are blanks among a few.
_IMF_KEPT_FROM = {nz_data.NZ_CPI_KEY: nz_data.CPI_FROM}
# Brazil's, from the government finance statistics within the year: what each key's indicator and frequency say.
_IMF_IN_YEAR_ITEMS = {
    "G24_T_XDC": "Interest, transactions, accrued", "F3_L_SP_XDC": "Debt securities, liabilities, stock position", "F4_L_SP_XDC": "Loans, liabilities, stock position",
}
_IMF_IN_YEAR_FREQUENCIES = {"M": "a month's own; monthly", "Q": "a quarter's own; quarterly"}
_IMF_FISCAL_YEARS = "; each a fiscal year, April to March, under the year it begins in"


def _imf_series_title(key: str) -> str:
    """The title of one of South Korea's, India's, China's, Mexico's, South Africa's, Brazil's or Switzerland's IMF series but consumer prices (``_IMF_REQUESTS``), put together from its key's codes."""
    if key in _IMF_OWN_TITLES:
        return _IMF_OWN_TITLES[key]
    codes = key.split(".")
    if key in (CN_GDP_KEY, mx_data.MX_GDP_KEY, za_data.ZA_GDP_KEY, br_data.BR_GDP_KEY, nz_data.NZ_GDP_KEY):
        return f"Gross domestic product, current prices, not seasonally adjusted, {_IMF_NATION_TITLES[codes[0]]}, {_IMF_CURRENCY_TITLES[codes[0]]}, a quarter's own; quarterly"
    if key == mx_data.MX_YEARLY_GDP_KEY:
        return "Gross domestic product, current prices, Mexico, pesos (the Global Debt Database's); annual"
    if codes[3] == "USD":
        return f"Balance of payments, {_IMF_ITEM_TITLES[codes[2]]}, {_IMF_SIDE_TITLES[codes[1]]}, {_IMF_NATION_TITLES[codes[0]]}, U.S. dollars; quarterly"
    if codes[3] in _IMF_IN_YEAR_ITEMS:
        dated = "at each quarter's end; quarterly" if codes[1] == "BS" else _IMF_IN_YEAR_FREQUENCIES[codes[4]]
        return f"{_IMF_IN_YEAR_ITEMS[codes[3]]}, {_IMF_SECTOR_TITLES[codes[2]]}, {_IMF_NATION_TITLES[codes[0]]}, {_IMF_CURRENCY_TITLES[codes[0]]}, {dated}"
    what = "Interest payable" if codes[3] == "G24_T" else f"Balance sheet, {_IMF_ITEM_TITLES[codes[3]]}"
    return (f"{what}, {_IMF_SECTOR_TITLES[codes[1]]}, {_IMF_NATION_TITLES[codes[0]]}, {_IMF_CURRENCY_TITLES[codes[0]]}; annual"
            + (_IMF_FISCAL_YEARS if key in za_data.ZA_INTEREST_YEARS_KEYS else ""))


def bake_mof_history(folder: Path | None = None, *, accept_withdrawn: bool = False) -> list[SeriesBake]:
    """Bake the Ministry of Finance's yield of every term read, whole, into ``ratesplot/data/mof/`` (batch 14.3).

    As every live source is baked (``_bake_live_series``). Both of the
    Ministry's files are read once for all the terms (``jp_data.mof_download``),
    each day dated by itself, in percent; a day without a value is left out.
    """
    print("Baking the Ministry of Finance's JGB yields …")
    whole: list = []

    def download(code: str) -> pd.Series:
        if not whole:
            whole.append(mof_download(None))
        return whole[0][code].dropna().astype(float)

    def comment(code: str, title: str) -> str:
        return (
            f"Ministry of Finance, Japan, JGB interest rates (jgbcme_all.csv and jgbcme.csv), column {code}: {title}.\n"
            "Every value the two files give, as ratesplot.jp_data reads them: each day dated by itself, in percent.\n"
            "Written by tools/bake_archives.py --only mof (ratesplot.bake), read by ratesplot.baked;\n"
            "not edited by hand."
        )

    titles = {code: _MOF_TERM_TITLES[code] for code in mof_baked_codes()}
    return _bake_live_series(MOF_BAKED_SOURCE, titles, download, comment, folder, accept_withdrawn)


def bake_boj_history(folder: Path | None = None, *, accept_withdrawn: bool = False) -> list[SeriesBake]:
    """Bake every Bank of Japan series read, whole, into ``ratesplot/data/boj/`` (batch 14.3).

    As every live source is baked (``_bake_live_series``). The series of
    one database are asked together (an annual series apart from the others:
    its start is a year), so a bake is five requests (``jp_data.boj_download``).
    Each period dated as ``jp_data`` draws it: a day by itself, a month by its
    first day, a quarter and a fiscal year (to March) by their last; a
    period without a value left out.
    """
    print("Baking the Bank of Japan's series …")
    groups: dict[tuple[str, bool], list[str]] = {}
    for db, code in BOJ_SERIES_READ:
        groups.setdefault((db, code.startswith("FOF_FFYS")), []).append(code)
    answered: dict[str, pd.Series] = {}

    def download(code: str) -> pd.Series:
        if code not in answered:
            (db, annual), codes = next((key, codes) for key, codes in groups.items() if code in codes)
            answered.update(boj_download(db, codes))
        return answered[code].astype(float)

    def comment(code: str, title: str) -> str:
        db = next(db for db, read in BOJ_SERIES_READ if read == code)
        return (
            f"Bank of Japan, Time-Series Data Search API, database {db}, series {code}: {title}.\n"
            "Every value the Bank gives, as ratesplot.jp_data reads it: a day by itself, a month by its first day,\n"
            "a quarter and a fiscal year (to March) by their last day.\n"
            "Written by tools/bake_archives.py --only boj (ratesplot.bake), read by ratesplot.baked;\n"
            "not edited by hand."
        )

    titles = {code: _boj_title(code) for code in boj_baked_codes()}
    return _bake_live_series(BOJ_BAKED_SOURCE, titles, download, comment, folder, accept_withdrawn)


def bake_imf_history(folder: Path | None = None, *, accept_withdrawn: bool = False) -> list[SeriesBake]:
    """Bake the IMF's series the program reads, whole, into ``ratesplot/data/imf/`` (batch 14.3): Japan's, South Korea's, India's, China's, Mexico's, Brazil's and Switzerland's consumer prices, each month dated by its first day, 2020 = 100 (India's 2024, China's and Mexico's 2010, Brazil's December 1993, Switzerland's December 2025), South Korea's interest and debt by level, China's GDP and interest, South Korea's, India's, China's and Mexico's balance of payments, and South Africa's rates, GDP, interest and balance of payments, Brazil's GDP, interest, debt by level and balance of payments, Switzerland's debt by level and its GDP to 1994, New Zealand's consumer prices by the quarter from 1925-Q3, rates, GDP, interest, debt by level and balance of payments, each period dated by its last day.

    One nation's series of one dataflow are asked together, one request (Brazil's in five)
    (``kr_data.KR_IMF_READ``, ``in_data.IN_IMF_READ``, ``cn_data.CN_IMF_READ``,
    ``mx_data.MX_IMF_READ``, ``za_data.ZA_IMF_READ``, ``br_data.BR_IMF_REQUESTS``, ``ch_data.CH_IMF_READ``, ``nz_data.NZ_IMF_READ``), so if one fails all of them keep their files.
    """
    print("Baking the IMF's series …")
    asked = {key: (flow, keys) for flow, keys in _IMF_REQUESTS for key in keys}
    answered: dict[tuple[str, tuple[str, ...]], pd.DataFrame | Exception] = {}
    prices = {
        IMF_CPI_KEY: ("jp_data", "Consumer price index, all items, Japan, index 2020 = 100; monthly"),
        KR_CPI_KEY: ("kr_data", "Consumer price index, all items, South Korea, index 2020 = 100; monthly"),
        IN_CPI_KEY: ("in_data", "Consumer price index, all items, India, index 2024 = 100; monthly"),
        CN_CPI_KEY: ("cn_data", "Consumer price index, all items, China, index 2010 = 100; monthly"),
        mx_data.MX_CPI_KEY: ("mx_data", "Consumer price index, all items, Mexico, index 2010 = 100; monthly"),
        br_data.BR_CPI_KEY: ("br_data", "Consumer price index, all items, Brazil, index December 1993 = 100; monthly"),
        ch_data.CH_CPI_KEY: ("ch_data", "Consumer price index, all items, Switzerland, index December 2025 = 100; monthly"),
    }

    def download(code: str) -> pd.Series:
        if code in prices:
            return imf_monthly_download(code).astype(float)
        together = asked[code]
        if together not in answered:
            try:
                answered[together] = imf_download(together[0], list(together[1]))
            except Exception as exc:
                answered[together] = exc
        if isinstance(answered[together], Exception):
            raise answered[together]
        values = answered[together][code].dropna().astype(float)
        return values.loc[_IMF_KEPT_FROM.get(code) : _IMF_KEPT_TO.get(code)]

    def comment(code: str, title: str) -> str:
        whose, dated = (prices[code][0], "month dated by its first day") if code in prices else (
            {"IND": "in_data", "CHN": "cn_data", "MEX": "mx_data", "ZAF": "za_data", "BRA": "br_data", "CHE": "ch_data", "SWE": "euro_data", "NZL": "nz_data", "ISL": "is_data", "G001": "metals",
             **dict.fromkeys(("POL", "CZE", "HUN", "ROU"), "fx" if code in IMF_RATES_READ.values() else "euro_data")}.get(code.split(".")[0], "kr_data"), "period dated by its last day")
        return (
            f"IMF, SDMX data service, dataflow {asked[code][0] if code in asked else IMF_CPI_FLOW}, series {code}: {title}.\n"
            f"Every value the IMF gives, as ratesplot.{whose} reads it: each {dated}.\n"
            "Written by tools/bake_archives.py --only imf (ratesplot.bake), read by ratesplot.baked;\n"
            "not edited by hand."
        )

    titles = {**{code: title for code, (_whose, title) in prices.items()}, **{key: _imf_series_title(key) for key in asked}}
    return _bake_live_series(IMF_BAKED_SOURCE, titles, download, comment, folder, accept_withdrawn)


# The Reserve Bank of India's figures (batch 14.3, decision 264, India's second stage; ``rbi_data``): each baked file's
# publication and title, and how its figures are dated and counted.
_RBI_HANDBOOK = "Handbook of Statistics on the Indian Economy"
_RBI_MONTHS = "each month dated by its first day, in percent"
_RBI_YEARS = "each fiscal year (April to March) dated by its last day, in rupees (the Bank's crore, ten million); the budget's estimate, the table's last year, left out"
_RBI_TITLES = {
    **{code: (_RBI_HANDBOOK, f"{rbi_data.YIELDS_TITLE}, {column.split('-')[0]} year{'' if column == '1-Year' else 's'}", _RBI_MONTHS)
       for column, code in RBI_YIELD_SERIES.items()},
    RBI_CALL_RATE: (_RBI_HANDBOOK, f"{rbi_data.CALL_TITLE}, average of the month", _RBI_MONTHS),
    RBI_INTEREST_SERIES["total"]: (_RBI_HANDBOOK, f"{rbi_data.GENERAL_TITLE}, interest payments", _RBI_YEARS),
    RBI_INTEREST_SERIES["f"]: (_RBI_HANDBOOK, f"{rbi_data.CENTRE_TITLE}, interest payments", _RBI_YEARS),
    RBI_INTEREST_SERIES["p"]: (_RBI_HANDBOOK, f"{rbi_data.STATES_TITLE}, interest payments", _RBI_YEARS),
    RBI_DEBT_SERIES["f"]: (_RBI_HANDBOOK, f"{rbi_data.LIABILITIES_TITLE}, total liabilities of the Centre", _RBI_YEARS),
    RBI_DEBT_SERIES["p"]: (_RBI_HANDBOOK, f"{rbi_data.LIABILITIES_TITLE}, total liabilities of the States", _RBI_YEARS),
    RBI_REPO_RATE: ("Weekly Statistical Supplement", f"{rbi_data.SUPPLEMENT_TITLE}, policy repo rate at the week's end", "each week dated by its last day, a Friday, in percent"),
    RBI_HOUSING_LOANS: (rbi_data.LENDING_TITLE, "sector-wise weighted average lending rate, fresh rupee loans sanctioned, housing", _RBI_MONTHS),
}
assert tuple(sorted(_RBI_TITLES)) == tuple(sorted(RBI_SERIES_READ))
# The Handbook's tables, each with the files read from it, in the order they are asked for.
_RBI_TABLES = {
    rbi_data.YIELDS_TITLE: tuple(RBI_YIELD_SERIES.values()), rbi_data.CALL_TITLE: (RBI_CALL_RATE,),
    rbi_data.GENERAL_TITLE: (RBI_INTEREST_SERIES["total"],), rbi_data.LIABILITIES_TITLE: tuple(RBI_DEBT_SERIES.values()),
    rbi_data.CENTRE_TITLE: (RBI_INTEREST_SERIES["f"],), rbi_data.STATES_TITLE: (RBI_INTEREST_SERIES["p"],),
}


class _AskedInRuns:
    """A run's reading of a source the bake alone may ask (``bake_asker``), whose pages are read a few a run: each file's series as it stands, what the run read of it, and what is left for the next.

    ``name`` is the source's key in the daily job (``tools/rebake.py``), whose
    ``LIVE_BAKES`` a refusal says to take it out of.
    """

    def __init__(self, source: str, codes: Collection[str], ask: bake_asker.Asker) -> None:
        self.name, self.ask = source, ask
        self.held = {code: baked.read_series(source, code) for code in codes}
        self.made = dict(self.held)
        self.read: dict[str, str | None] = {}  # each file read in this run -> its error, None if none
        self.left: dict[str, None] = {}  # the files a page was left for the next run of, each once

    def take(self, series: dict[str, pd.Series], *, over: bool) -> None:
        """Put what a page gave into the files' series: in place of what they had (``over``), or where they had nothing."""
        for code, values in series.items():
            had = self.made[code]
            if had is not None:
                first, second = (values, had) if over else (had, values)
                values = pd.concat([first, second.loc[~second.index.isin(first.index)]]).sort_index().rename(code)
            self.made[code] = values
            self.read.setdefault(code, None)

    def step(self, codes: Collection[str], run: Callable[[], None], *, can_wait: bool = False) -> None:
        """Do ``run``, which reads the files ``codes``, unless the source has refused; a page over the run's requests is left for the next, one that fails fails them.

        ``can_wait``: an old figure still lacking, whose page may not answer
        without failing the run: a line says so, and the next run asks again.
        """
        if self.ask.refused:
            return
        try:
            run()
        except bake_asker.Budget:
            self.left.update(dict.fromkeys(codes))
        except bake_asker.NotYet as exc:
            print(f"  {', '.join(codes)}: {exc}.")
        except SourceRefused as exc:
            print(f"  {exc}. Nothing more is asked of it in this run.")
            self.read.update(dict.fromkeys(codes, f"{exc}: taken as no; take '{self.name}' out of tools/rebake.py's LIVE_BAKES"))
        except Exception as exc:
            if can_wait and isinstance(exc, (requests.RequestException, RuntimeError)):  # it did not answer (``http``'s own errors among them)
                print(f"  {', '.join(codes)}: an older page did not answer ({exc}); the next run asks for it again.")
                return
            self.read.update(dict.fromkeys(codes, str(exc) or type(exc).__name__))

    def bake(self, titles: dict[str, str], comment: Callable[[str, str], str], folder: Path | None, accept_withdrawn: bool) -> list[SeriesBake]:
        """Write the files read, of ``titles`` (``_bake_live_series``), saying first what is left for the next run, or that nothing was due."""
        if self.left:
            print(f"  {len(self.ask.asked)} requests made: the rest of {', '.join(self.left)} is left for the next run.")
        elif not self.read:
            print("  nothing due.")

        def download(code: str) -> pd.Series:
            if self.read[code] is not None:
                raise ValueError(self.read[code])
            return self.made[code].astype(float)

        return _bake_live_series(self.name, {code: title for code, title in titles.items() if code in self.read}, download, comment, folder, accept_withdrawn)


def rbi_baked_codes() -> list[str]:
    """The names of the Reserve Bank of India's baked files (``in_data.RBI_SERIES_READ``)."""
    return list(RBI_SERIES_READ)


def _rbi_edition(code: str) -> str | None:
    """The Handbook's edition a baked file was last read from ("2025-26"), as its comment says; None: none, or no file."""
    path = baked.data_file(RBI_BAKED_SOURCE, code)
    found = re.search(r"(?m)^# Edition: (\d{4}-\d\d)\b", path.read_text(encoding="utf-8")) if path.exists() else None
    return None if found is None else found[1]


def _rbi_table(title: str, page: bytes) -> dict[str, pd.Series]:
    """A Handbook table's series by their files' names, from its page (or an old edition's PDF)."""
    if title == rbi_data.YIELDS_TITLE:
        return rbi_data.parse_yields_text(rbi_data.pdf_text(page)) if page.startswith(b"%PDF") else rbi_data.parse_yields(page)
    if title == rbi_data.CALL_TITLE:
        return {RBI_CALL_RATE: rbi_data.parse_call_rate(page)}
    return rbi_data.parse_yearly(page, title)


def bake_rbi_history(
    folder: Path | None = None, *, accept_withdrawn: bool = False, ask: rbi_data.Asker | None = None, today: pd.Timestamp | None = None
) -> list[SeriesBake]:
    """Bake the Reserve Bank of India's figures that are due, into ``ratesplot/data/rbi/`` (batch 14.3, decision 264): the one reader of its pages, a few a run (``rbi_data.Asker``).

    Terry, 2026-12-24: the daily job alone reads the Bank, never a chart being
    drawn. What is due, in the order it is asked for, until the run's
    requests are made (the rest is left for the next run):

    * the week's repo rate, once the supplement of last Friday is out (two
      pages); where the BIS has the same days, the two are compared, and a line
      says if they differ: the BIS's are drawn;
    * the housing loans' rate, once the month before last is lacking (the
      year's list, a release, its workbook);
    * the Handbook's old editions, each while its months are lacking: read
      once, 2026-12-24;
    * the Handbook's tables, while a file is from an older edition than the
      others or from none, and from 1 July of the year a new edition is due,
      on Mondays: the page that lists them, then each table whose file is
      older than the edition it names.

    Each file keeps what it had, the newest edition's figures in their
    place where it gives them. Only the series asked for are returned. A
    refusal is taken as no: nothing more is asked in the run, their files stay
    as they were, and the series being asked for fail, saying what to do, so
    that the daily job's run is marked failed and GitHub's e-mail goes out: the
    figures would otherwise stop with nobody told, and the Bank be asked again
    every day. A page that cannot be read fails its series too. ``folder``
    and ``accept_withdrawn`` as every live source's; ``ask`` and ``today`` for
    the harnesses.
    """
    print("Baking the Reserve Bank of India's series …")
    ask = ask or rbi_data.Asker()
    today = today or pd.Timestamp.now(tz="UTC").tz_localize(None).normalize()
    run = _AskedInRuns(RBI_BAKED_SOURCE, RBI_SERIES_READ, ask)
    held = run.held
    editions = {code: _rbi_edition(code) for codes in _RBI_TABLES.values() for code in codes}

    def weeks() -> None:
        edition = today - pd.Timedelta(days=(today.dayofweek - 4) % 7 or 7)  # the last Friday before today
        had = held[RBI_REPO_RATE]
        if had is not None and had.index[-1] >= edition - pd.Timedelta(days=7):
            return
        table = rbi_data.supplement_table(ask(rbi_data.SUPPLEMENT_PAGE.format(day=edition)))
        rates = rbi_data.parse_repo_rate(ask(rbi_data.SUPPLEMENT_TABLE_PAGE.format(id=table)), edition)
        bis = baked.read_series(BIS_BAKED_SOURCE, bis_code(IN_POLICY_KEY))
        both = pd.concat([rates, bis], axis=1, join="inner").dropna() if bis is not None else pd.DataFrame()
        for day, (here, there) in both.iterrows():
            if here != there:
                print(f"  {RBI_REPO_RATE}: {here:g} % on {day:%Y-%m-%d}, where the BIS has {there:g} %: the BIS's is drawn.")
        # The same week a year before, the first, is for that comparison alone: within the file it would be a date added late.
        run.take({RBI_REPO_RATE: rates.iloc[-5:]}, over=True)

    def loans() -> None:
        had, wanted = held[RBI_HOUSING_LOANS], today.to_period("M") - 2
        if had is not None and had.index[-1].to_period("M") >= wanted:
            return
        month, release = rbi_data.newest_release(ask(rbi_data.LENDING_LIST))
        if had is not None and had.index[-1].to_period("M") >= month.to_period("M") - 1:
            raise bake_asker.NotYet(f"the newest release is {month:%B %Y}'s, read already")
        workbook = rbi_data.release_workbook(ask(rbi_data.RELEASE_PAGE.format(id=release)))
        run.take({RBI_HOUSING_LOANS: rbi_data.parse_housing_loans(ask(workbook))}, over=True)

    def older(page: rbi_data.OlderPage) -> None:
        if not any(held[code] is not None and page.first in held[code].index for code in _RBI_TABLES[page.title]):
            run.take(_rbi_table(page.title, ask(page.address)), over=False)

    newest: dict[str, str] = {}
    found: dict[str, str] = {}

    def tables() -> None:
        baked_editions = set(editions.values())
        if len(baked_editions) == 1 and None not in baked_editions:
            (edition,) = baked_editions
            if today < pd.Timestamp(int(edition[:4]) + 2, 7, 1) or today.dayofweek != 0:
                return
        newest["edition"], listed = rbi_data.handbook_edition(ask(rbi_data.HANDBOOK_LIST))
        found.update(listed)

    def table(title: str) -> None:
        codes = _RBI_TABLES[title]
        if not newest or all(editions[code] == newest["edition"] for code in codes):
            return
        if title not in found:
            raise ValueError(f"the Handbook of {newest['edition']} lists no table {title!r}")
        run.take(_rbi_table(title, ask(rbi_data.TABLE_PAGE.format(id=found[title]))), over=True)
        editions.update(dict.fromkeys(codes, newest["edition"]))

    run.step((RBI_REPO_RATE,), weeks)
    run.step((RBI_HOUSING_LOANS,), loans)
    for page in rbi_data.OLDER_PAGES:
        run.step(_RBI_TABLES[page.title], partial(older, page))
    run.step(tuple(editions), tables)
    for title, codes in _RBI_TABLES.items():
        run.step(codes, partial(table, title))

    def comment(code: str, title: str) -> str:
        publication, _title, dated = _RBI_TITLES[code]
        edition = f"Edition: {editions[code]}\n" if editions.get(code) else ""
        return (
            f"Source: Reserve Bank of India, {publication}: {title}.\n"
            f"Every figure as the Bank gives it, as ratesplot.rbi_data reads it: {dated}.\n"
            f"{edition}"
            "Written by tools/bake_archives.py --only rbi (ratesplot.bake), read by ratesplot.baked;\n"
            "not edited by hand."
        )

    return run.bake({code: title for code, (_publication, title, _dated) in _RBI_TITLES.items()}, comment, folder, accept_withdrawn)


# The files of China's Ministry of Finance (batch 14.3, decisions 271 and 272; ``mofcn_data``): each one's title, and how its
# figures are dated and counted.
_MOFCN_TITLES = {
    **{code: (f"MOF-China Government Bond Yield Curve, {column.lower()} term; daily", "each working day dated by itself, in percent")
       for column, code in MOFCN_YIELD_SERIES.items()},
    MOFCN_LOCAL_DEBT: (
        "local governments' debt outstanding, general and special together, from its monthly releases (地方政府债券发行和债务余额情况); "
        "the end of 2016 from the final accounts of 2017",
        "each quarter's end dated by itself, in yuan (the ministry's 亿, 10^8)"),
    MOFCN_SPECIAL_INTEREST: (
        "interest paid on local governments' special debt, from its yearly notes (关于地方政府专项债务余额决算的说明)",
        "each year dated by its last day, in yuan (the ministry's 亿, 10^8)"),
}
assert tuple(_MOFCN_TITLES) == MOFCN_SERIES_READ


def mofcn_baked_codes() -> list[str]:
    """The names of the baked files of China's Ministry of Finance (``cn_data.MOFCN_SERIES_READ``)."""
    return list(MOFCN_SERIES_READ)


def bake_mofcn_history(
    folder: Path | None = None, *, accept_withdrawn: bool = False, ask: mofcn_data.Asker | None = None, now: pd.Timestamp | None = None
) -> list[SeriesBake]:
    """Bake the figures of China's Ministry of Finance that are due, into ``ratesplot/data/mofcn/`` (batch 14.3, decisions 271 and 272): the one reader of its pages (``mofcn_data.Asker``).

    Terry, 2026-12-24: the daily job alone reads the ministry, a few pages at a
    time, never a chart being drawn. What is due, in the order it is asked
    for, until the run's requests are made (the rest is left for the next run):

    * its government bond yield curve: with a bake, in one request, from
      ``CURVE_OVERLAP_DAYS`` before its last day, and not at all where that day is the
      last whose curve can be out; with none, whole, in as many as it takes
      (``mofcn_data.HISTORY_REQUESTS`` at most: by hand, once);
    * local governments' debt at the end of the last quarter, once its release
      may be out, on Mondays: the list of the releases, then the release;
    * the interest on their special debt, once the final accounts of last year
      may be out, on Mondays from July: the budget department's front page, the
      list of the accounts, the note;
    * the older releases and notes, each while its figure is lacking: read once,
      2026-12-24, but for the ends of 2024-Q1 and 2026-Q1, whose pages answered 502
      that day. One that doesn't answer is no failure of the run.

    Each file keeps what it had, but for the days of the curve asked again.
    Only the series asked for are returned. A refusal is taken as no: nothing
    more is asked in the run, the files stay as they were, and the series being
    asked for fail, saying what to do, so that the daily job's run is marked
    failed. A page that cannot be read fails its series too. ``folder`` and
    ``accept_withdrawn`` as every live source's; ``ask`` and ``now`` (UTC) for the
    harnesses.
    """
    print("Baking China's Ministry of Finance's series …")
    now = now or pd.Timestamp.now(tz="UTC")
    today = now.tz_localize(None).normalize()
    curve = tuple(MOFCN_YIELD_SERIES.values())
    whole = any(baked.read_series(MOFCN_BAKED_SOURCE, code) is None for code in curve)
    ask = ask or (mofcn_data.Asker(requests_a_run=mofcn_data.HISTORY_REQUESTS) if whole else mofcn_data.Asker())
    run = _AskedInRuns(MOFCN_BAKED_SOURCE, MOFCN_SERIES_READ, ask)

    def lacks(code: str, day: pd.Timestamp) -> bool:
        return run.held[code] is None or day not in run.held[code].index

    def yields() -> None:
        newest, first = mofcn_data.newest_curve_day(now), mofcn_data.CURVE_FROM
        if not whole:
            last = min(run.held[code].index[-1] for code in curve)
            if last >= newest:
                return
            first = last - pd.Timedelta(days=mofcn_data.CURVE_OVERLAP_DAYS)
        spans = list(mofcn_data.curve_spans(first, newest))[: None if whole else 1]
        answer = pd.concat([mofcn_data.parse_curve(ask(mofcn_data.curve_url(*span)), *span) for span in spans])
        for code in curve:
            if run.made[code] is not None:  # a day the ministry no longer gives is seen as withdrawn
                run.made[code] = run.made[code].loc[run.made[code].index < first]
        run.take({code: answer[code] for code in curve}, over=True)

    def debt_of(quarter: pd.Timestamp, address: str) -> None:
        run.take(mofcn_data.dated(MOFCN_LOCAL_DEBT, quarter, mofcn_data.parse_local_debt(ask(address), quarter)), over=True)

    def newest_debt() -> None:
        quarters = pd.date_range(max(mofcn_data.OLDER_RELEASES), mofcn_data.newest_release(today), freq="QE")[1:]
        lacking = [quarter for quarter in quarters if lacks(MOFCN_LOCAL_DEBT, quarter)]
        if lacking and today.dayofweek == 0:
            debt_of(lacking[0], mofcn_data.release_address(ask(MOFCN_RELEASES_URL), MOFCN_RELEASES_URL, lacking[0]))

    def debt_of_2016() -> None:
        total = sum(mofcn_data.parse_opening_balance(ask(address), kind, 2017) for kind, address in mofcn_data.YEAR_END_2016_TABLES.items())
        run.take(mofcn_data.dated(MOFCN_LOCAL_DEBT, mofcn_data.YEAR_END_2016, total), over=True)

    def interest_of(year: int, address: str) -> None:
        run.take(mofcn_data.dated(MOFCN_SPECIAL_INTEREST, pd.Timestamp(year, 12, 31), mofcn_data.parse_special_interest(ask(address), year)), over=True)

    def newest_interest() -> None:
        last = today.year - (1 if today.month >= mofcn_data.ACCOUNTS_DUE_MONTH else 2)
        lacking = [year for year in range(max(mofcn_data.OLDER_NOTES) + 1, last + 1) if lacks(MOFCN_SPECIAL_INTEREST, pd.Timestamp(year, 12, 31))]
        if lacking and today.dayofweek == 0:
            accounts = mofcn_data.accounts_address(ask(MOFCN_BUDGET_URL), lacking[0])
            interest_of(lacking[0], mofcn_data.note_address(ask(accounts), accounts, lacking[0]))

    run.step(curve, yields)
    if not whole:  # the curve's history is a run of its own
        run.step((MOFCN_LOCAL_DEBT,), newest_debt)
        run.step((MOFCN_SPECIAL_INTEREST,), newest_interest)
        for year, address in mofcn_data.OLDER_NOTES.items():
            if lacks(MOFCN_SPECIAL_INTEREST, pd.Timestamp(year, 12, 31)):
                run.step((MOFCN_SPECIAL_INTEREST,), partial(interest_of, year, address), can_wait=True)
        if lacks(MOFCN_LOCAL_DEBT, mofcn_data.YEAR_END_2016):
            run.step((MOFCN_LOCAL_DEBT,), debt_of_2016, can_wait=True)
        for quarter, address in mofcn_data.OLDER_RELEASES.items():
            if lacks(MOFCN_LOCAL_DEBT, quarter):
                run.step((MOFCN_LOCAL_DEBT,), partial(debt_of, quarter, address), can_wait=True)

    def comment(code: str, title: str) -> str:
        return (
            f"Source: Ministry of Finance of the People's Republic of China (中华人民共和国财政部), {title}.\n"
            f"Every figure as the ministry gives it, as ratesplot.mofcn_data reads it: {_MOFCN_TITLES[code][1]}.\n"
            "Written by tools/bake_archives.py --only mofcn (ratesplot.bake), read by ratesplot.baked;\n"
            "not edited by hand."
        )

    return run.bake({code: title for code, (title, _dated) in _MOFCN_TITLES.items()}, comment, folder, accept_withdrawn)


# Banco de México's series (batch 14.3; ``mx_data``), each one's title, put in English from the service's own (read 2026-12-24).
_BANXICO_TITLES = {
    "SF45470": "Cetes, 28 days, yield; daily, percent", "SF45471": "Cetes, 91 days, yield; daily, percent",
    "SF45472": "Cetes, 182 days, yield; daily, percent", "SF45473": "Cetes, 364 days, yield; daily, percent (a zero is no figure)",
    "SF349889": "Cetes, 2 years, yield; daily, percent",
    "SF282": "Cetes, 28 days, monthly mean of the auctions' yields; percent", "SF3338": "Cetes, 91 days, monthly mean of the auctions' yields; percent",
    "SF3270": "Cetes, 182 days, monthly mean of the auctions' yields; percent", "SF3367": "Cetes, 364 days, monthly mean of the auctions' yields; percent",
    "SF17990": "Fixed-rate bonds of 3 years, monthly mean of the auctions' yields; percent",
    "SF18608": "Fixed-rate bonds of 5 years, monthly mean of the auctions' yields; percent",
    "SF30057": "Fixed-rate bonds of 10 years, monthly mean of the auctions' yields; percent",
    "SF61745": "Target rate; daily, percent",
    "SF331451": "Overnight TIIE funding rate, median weighted by volume; daily, percent",
    "SF43773": "Bank funding rate, median weighted by volume; daily, percent",
    "SF43426": "Mortgages, mean of the interest rates offered; monthly, percent",
    "SP1": "Consumer price index, all items (INEGI's), the second half of July 2018 = 100; monthly",
    "SG72": "Federal government's financing cost, the sum since January; monthly, millions of pesos",
    "SF63528": "Exchange rate of the peso since 1954, present pesos per U.S. dollar; daily",
}


def banxico_baked_series() -> dict[str, str]:
    """Every file of Banco de México's baked (``mx_data.MX_SIE_READ``), by its code: its title."""
    worked_out = {
        mx_data.yield_code(column): f"Yield to maturity of the newest {'real bond (Udibono)' if column in mx_data.REAL_BONDS else 'fixed-rate bond (Mbono)'} "
                                    f"of the {column.split('-')[0]}-year term, worked out from its price; daily, percent"
        for column in (*mx_data.BONDS, *mx_data.REAL_BONDS)
    }
    return {code: worked_out.get(code) or _BANXICO_TITLES[code] for code in mx_data.MX_SIE_READ}


def banxico_baked_codes() -> list[str]:
    """The names of Banco de México's baked files (``banxico_baked_series``)."""
    return sorted(banxico_baked_series())


def bake_banxico_history(folder: Path | None = None, *, accept_withdrawn: bool = False) -> list[SeriesBake]:
    """Bake every series of Banco de México's the program reads, whole, into ``ratesplot/data/banxico/`` (batch 14.3): some 45 of them, 20 a request.

    As every live source is baked (``_bake_live_series``: ``folder``,
    ``accept_withdrawn``, what is printed and returned). Each series is baked
    as published; the bonds', of which Banco de México publishes the price,
    as the yield worked out from it (``mx_data.bond_yield``), less the days
    whose price is taken as wrong (``mx_data.wrong_price_days``), each
    printed and named in its file's comment. A price of a file's last day,
    which can't be judged until the next, may so be withdrawn by a later
    bake: the daily job then sends the file to a pull request, as any
    history that changed. Without a token (``http.banxico_token``) each series
    fails and keeps its file.
    """
    print("Baking Banco de México's series …")
    requests_made = banxico_data.in_requests(sorted({code for ids in mx_data.MX_SIE_READ.values() for code in ids}))
    answers: dict[str, pd.Series] = {}
    failures: dict[str, Exception] = {}
    for ids in requests_made:
        try:
            answers |= banxico_data.sie_download(ids)
        except Exception as exc:
            failures |= dict.fromkeys(ids, exc)
    columns = {mx_data.yield_code(column): column for column in (*mx_data.BONDS, *mx_data.REAL_BONDS)}

    def answered(code: str) -> bool:
        return not any(each in failures for each in mx_data.MX_SIE_READ[code])

    yields = {column: mx_data.bond_yield(column, answers) for code, column in columns.items() if answered(code)}
    wrong = mx_data.wrong_price_days({column: values for column, values in yields.items() if column in mx_data.BONDS})
    for column, days in wrong.items():
        if days:
            print(f"  {mx_data.yield_code(column)}: {len(days)} days left out, their price taken as wrong: {_listed_days(days)}.")

    def download(code: str) -> pd.Series:
        if not answered(code):
            raise next(failures[each] for each in mx_data.MX_SIE_READ[code] if each in failures)
        if code not in columns:
            return answers[code].astype(float)
        return yields[columns[code]].drop(wrong.get(columns[code], [])).rename(code)

    def comment(code: str, title: str) -> str:
        if code in columns:
            column = columns[code]
            left_out = wrong.get(column, [])
            what = (
                f"Worked out by ratesplot.mx_data (worked_out_yield) from series {', '.join(mx_data.MX_SIE_READ[code])}: the bond's days left, its clean\n"
                f"price and its coupon{', the price over the UDI of the day' if column in mx_data.REAL_BONDS else ''}; to {mx_data.YIELD_DECIMALS} decimals, each day dated by itself.\n"
                + (f"Days left out, their price taken as wrong (wrong_price_days): {_listed_days(left_out)}.\n" if left_out else "")
            )
        else:
            what = "Every value the service gives, as ratesplot.banxico_data reads it: a day dated by itself, a month by its first day.\n"
        return (
            f"{BANXICO_NAMED}, Sistema de Información Económica, {code}: {title}.\n{what}"
            "Written by tools/bake_archives.py --only banxico (ratesplot.bake), read by ratesplot.baked;\n"
            "not edited by hand."
        )

    return _bake_live_series(banxico_data.SIE_BAKED_SOURCE, banxico_baked_series(), download, comment, folder, accept_withdrawn)


def _listed_days(days: Collection[pd.Timestamp]) -> str:
    """Days as a comment or a line names them: "2008-12-24, 2015-02-16"."""
    return ", ".join(f"{day:%Y-%m-%d}" for day in days)


# The World Bank's Quarterly Public Sector Debt database (batch 14.3, decision 272; ``qpsd_data``), each series' own title.
_QPSD_TITLES = {
    CENTRAL_DEBT_CODE: "Gross PSD, Central Gov., All maturities, All instruments, Nominal Value, National Currency; China, yuan",
    mx_data.MX_GENERAL_DEBT: "Gross PSD, General Gov., All maturities, All instruments, Nominal Value, National Currency; Mexico, pesos",
    mx_data.MX_PUBLIC_DEBT: "Gross PSD, Public Sector, All maturities, All instruments, Nominal Value, National Currency; Mexico, pesos",
    mx_data.MX_STATES_DEBT: "Gross PSD, Budgetary Central Gov., All maturities, All instruments, Nominal Value, National Currency; Mexico, pesos: "
                            "whatever its title, the states' and municipalities' debt, general government's less central government's",
    za_data.ZA_GENERAL_DEBT: "Gross PSD, General Gov., All maturities, All instruments, Nominal Value, National Currency; South Africa, rand; "
                             "a break at 2016-Q1, from which ratesplot draws it",
}


def qpsd_baked_codes() -> list[str]:
    """The names of the baked files of the World Bank's debt database (``cn_data.CENTRAL_DEBT_CODE``, ``mx_data.MX_GENERAL_DEBT``, ``MX_PUBLIC_DEBT`` and ``MX_STATES_DEBT``, ``za_data.ZA_GENERAL_DEBT``)."""
    return list(_QPSD_TITLES)


def bake_qpsd_history(folder: Path | None = None, *, accept_withdrawn: bool = False, today: pd.Timestamp | None = None) -> list[SeriesBake]:
    """Bake the series read of the World Bank's debt database, whole, into ``ratesplot/data/qpsd/`` (batch 14.3, decision 272): China's central government debt, Mexico's general government's, public sector's and states', and South Africa's general government's, for the bake alone to ask, only when a new quarter may be out (``qpsd_data.qpsd_due``).

    As every live source is baked (``_bake_live_series``): each series a
    request, China's one of half a minute to a minute. ``today`` for the harnesses.
    """
    print("Baking the World Bank's debt statistics …")
    today = today or pd.Timestamp.now(tz="UTC").tz_localize(None).normalize()
    titles = {code: title for code, title in _QPSD_TITLES.items() if qpsd_data.qpsd_due(baked.read_series(QPSD_BAKED_SOURCE, code), today)}
    if not titles:
        print("  nothing due.")

    def comment(code: str, title: str) -> str:
        return (
            f"World Bank, Quarterly Public Sector Debt, series {code}: {title} (CC BY 4.0).\n"
            "Every value the database gives, as ratesplot.qpsd_data reads it: each quarter dated by its last day.\n"
            "Written by tools/bake_archives.py --only qpsd (ratesplot.bake), read by ratesplot.baked;\n"
            "not edited by hand."
        )

    return _bake_live_series(QPSD_BAKED_SOURCE, titles, qpsd_data.qpsd_download, comment, folder, accept_withdrawn)


# Brazil's two (batch 14.3). Its Treasury's file of bond rates (``tesouro_data``): each term's yield, and the bond it is of.
_TESOURO_TITLES = {
    term.code: f"{column} yield, of the bond \"{term.kind}\" with nearest {term.years:g} years left, {term.least:g} to {term.most:g}; daily, percent per annum"
    for column, term in tesouro_data.TERMS.items()
}
# Its central bank's series (``bcb_data``): what each is, and by which leave its figures are kept here.
_ODBL = "the Open Database License (ODbL)"
_BCB_TITLES = {
    "432": ("Target for the Selic rate set by the Monetary Policy Committee; daily, percent per annum", _ODBL),
    "1178": ("Selic rate, by the year of 252 business days; daily, percent per annum", _ODBL),
    "20774": ("Average rate of new loans to persons for housing, all of them; monthly, percent per annum", _ODBL),
    "13761": ("Gross general government debt, by the method in use since 2008; at each month's end, millions of reais", "the bank's leave to reproduce its site"),
    "4380": ("Gross domestic product by the month, current prices; millions of reais", "the bank's leave to reproduce its site"),
}


def tesouro_baked_codes() -> list[str]:
    """The names of the baked files of Brazil's Treasury's rates (``tesouro_data.TERMS``)."""
    return list(_TESOURO_TITLES)


def bcb_baked_codes() -> list[str]:
    """The names of the Central Bank of Brazil's baked files, its series' numbers."""
    return list(_BCB_TITLES)


def bake_tesouro_history(folder: Path | None = None, *, accept_withdrawn: bool = False) -> list[SeriesBake]:
    """Bake a yield of each term from Brazil's Treasury's file of bond rates into ``ratesplot/data/tesouro/`` (batch 14.3).

    As every live source is baked (``_bake_live_series``), but not whole: with
    every file there, only the file's first bytes are asked for, once
    (``tesouro_data.rates_download``), and each file's days before the
    answer's first are kept; so a revision shows if it is some two weeks old
    at most. Without them, the whole file, 14.8 MB. No drawing asks the
    Treasury, so a day's yields come with this bake alone.
    """
    print("Baking Brazil's Treasury's bond rates …")
    held = {term.code: baked.read_series(tesouro_data.TESOURO_BAKED_SOURCE, term.code) for term in tesouro_data.TERMS.values()}
    columns = {term.code: column for column, term in tesouro_data.TERMS.items()}
    answer: list[pd.DataFrame] = []

    def download(code: str) -> pd.Series:
        whole = any(values is None for values in held.values())
        if not answer:
            answer.append(tesouro_data.rates_download(None if whole else min(values.index[-1] for values in held.values()) - tesouro_data.TESOURO_RECENT))
        values = tesouro_data.term_yield(columns[code], answer[0])
        return values if whole else pd.concat([held[code].loc[held[code].index < answer[0]["day"].min()], values]).rename(code)

    def comment(code: str, title: str) -> str:
        return (
            f"Brazil, Tesouro Nacional (Tesouro Transparente), rates of the bonds offered by Tesouro Direto, {code}: {title}.\n"
            "The middle of the bond's two rates of the morning, as ratesplot.tesouro_data reads them; a day without such a bond left out.\n"
            f"The source's data and this table made from it are under {_ODBL}.\n"
            "Written by tools/bake_archives.py --only tesouro (ratesplot.bake), read by ratesplot.baked;\n"
            "not edited by hand."
        )

    return _bake_live_series(tesouro_data.TESOURO_BAKED_SOURCE, _TESOURO_TITLES, download, comment, folder, accept_withdrawn)


def bake_bcb_history(folder: Path | None = None, *, accept_withdrawn: bool = False) -> list[SeriesBake]:
    """Bake the series read of the Central Bank of Brazil's into ``ratesplot/data/bcb/`` (batch 14.3), a request each.

    As every live source is baked (``_bake_live_series``), the monthly ones
    whole; of a daily one already baked, which comes ten years a request, the
    last two years, the days before them kept.
    """
    print("Baking the Central Bank of Brazil's series …")

    def download(code: str) -> pd.Series:
        held = baked.read_series(bcb_data.BCB_BAKED_SOURCE, code) if code in bcb_data.SGS_DAILY_FROM else None
        if held is None:
            return bcb_data.sgs_download(code)
        start = held.index[-1] - RECENT_PART_REVISED
        return pd.concat([held.loc[held.index < start], bcb_data.sgs_download(code, start)]).rename(code)

    def comment(code: str, title: str) -> str:
        return (
            f"Banco Central do Brasil, time series service (SGS), series {code}: {title}.\n"
            "Every value the bank gives up to the day of the bake, as ratesplot.bcb_data reads it, a month dated by its first day.\n"
            f"Kept under {_BCB_TITLES[code][1]}, the source named.\n"
            "Written by tools/bake_archives.py --only bcb (ratesplot.bake), read by ratesplot.baked;\n"
            "not edited by hand."
        )

    return _bake_live_series(bcb_data.BCB_BAKED_SOURCE, {code: title for code, (title, _leave) in _BCB_TITLES.items()}, download, comment, folder, accept_withdrawn)


# The Swiss National Bank's (batch 14.3, ``snb_data``): what each series of its cubes and its feed is, in the bank's words.
_SNB_PAYMENTS_PARTS = {"T0": "goods", "T4": "services", "T7": "primary income", "T9": "secondary income"}
_SNB_TITLES = {
    **{snb_data.YIELDS.code(("CHF", f"{years}J")): f"Spot interest rates on Swiss Confederation bonds, {years} year{'s' if years > 1 else ''}; daily, percent per annum"
       for years in (1, 2, 3, 5, 7, 10, 20, 30)},
    snb_data.POLICY_RATE.code(("LZ",)): "SNB policy rate; daily, percent per annum",
    **{snb_data.MORTGAGES.code(("M", code)): f"Published interest rates for new business, mortgages, {name}, mean value; at each month's end, percent per annum"
       for code, name in (("MV", "variable"), ("20", "fixed for 2 years"), ("30", "fixed for 3 years"), ("50", "fixed for 5 years"), ("10", "fixed for 10 years"))},
    **{snb_data.PAYMENTS.code((part, side)): f"Balance of payments, current account, {name}, {side_name}; a quarter's own, quarterly, millions of francs"
       for part, name in _SNB_PAYMENTS_PARTS.items() for side, side_name in (("E", "receipts"), ("A", "expenses"))},
    snb_data.FEED_CODE: "Yield on Swiss Confederation bonds, 10 years; daily, percent per annum, each day the feed has given",
}
assert _SNB_TITLES.keys() == set(snb_data.SNB_CODES)


def snb_baked_codes() -> list[str]:
    """The names of the Swiss National Bank's baked files (``snb_data.SNB_CODES``)."""
    return list(_SNB_TITLES)


def bake_snb_history(folder: Path | None = None, *, accept_withdrawn: bool = False) -> list[SeriesBake]:
    """Bake the Swiss National Bank's figures into ``ratesplot/data/snb/`` (batch 14.3), the one reader of its data portal and its feed (``snb_data``).

    Of each cube its edition is asked first, by the address the bank gives for
    it, and its figures only where that is not the edition the files are of: so
    a day with nothing new is five small requests. A cube by the day is then
    asked for its last two years, the days before them kept; a smaller one,
    whose older figures are revised too, whole. The feed gives the last four or
    five days of the 10-year yield, put over the days its file has. As every
    live source's, a series whose download fails keeps its file, and so do the
    others of its cube.

    A cube's new edition that changes no figure leaves the files on ``main`` as
    they were (``tools/rebake.py``), so its figures are asked for again the next
    day, until one does.
    """
    print("Baking the Swiss National Bank's series …")
    answers: dict[str, tuple[str, dict[str, pd.Series]] | Exception] = {}

    def of_cube(cube: snb_data.Cube) -> tuple[str, dict[str, pd.Series]]:
        held = {code: snb_data.held_series(code) for code in cube.codes}
        edition = snb_data.edition_held(cube)
        if edition is not None and snb_data.edition_out(cube) == edition:
            print(f"  {cube.name}: its edition of {edition} is the one baked.")
            return edition, held
        whole = cube.again is None or any(values is None for values in held.values())
        start = None if whole else min(values.index[-1] for values in held.values()) - cube.again
        edition, series = snb_data.cube_download(cube, start)
        if start is not None:
            series = {code: pd.concat([held[code].loc[held[code].index < start], values]).rename(code) for code, values in series.items()}
        return edition, series

    def download(code: str) -> pd.Series:
        if code == snb_data.FEED_CODE:
            values, held = snb_data.feed_download(), snb_data.held_series(code)
            return values if held is None else pd.concat([held.loc[~held.index.isin(values.index)], values]).sort_index().rename(code)
        cube = snb_data.CUBE_OF[code]
        if cube.name not in answers:
            try:
                answers[cube.name] = of_cube(cube)
            except Exception as exc:
                answers[cube.name] = exc
        answer = answers[cube.name]
        if isinstance(answer, Exception):
            raise answer
        return answer[1][code]

    def comment(code: str, title: str) -> str:
        if code == snb_data.FEED_CODE:
            whose, dated = f"its feed of current interest rates, {snb_data.FEED_YIELD}", "Every day the daily job has read there, as ratesplot.snb_data reads it: a day's yield is out the next working day."
        else:
            cube = snb_data.CUBE_OF[code]
            whose = f"its data portal's cube {cube.name}, series {code.removeprefix(cube.name + '.')}"
            dated = (f"{snb_data.edition_line(answers[cube.name][0])}. Every value the bank gives, as ratesplot.snb_data reads it: a day dated by itself,\n"
                     "a month by its first day, a quarter by its last.")
        return (
            f"Swiss National Bank, {whose}: {title}.\n"
            f"{dated}\n"
            "Used for non-commercial purposes, the source named, as its terms allow (LICENCE.txt).\n"
            "Written by tools/bake_archives.py --only snb (ratesplot.bake), read by ratesplot.baked;\n"
            "not edited by hand."
        )

    return _bake_live_series(snb_data.SNB_BAKED_SOURCE, _SNB_TITLES, download, comment, folder, accept_withdrawn)


# The Riksbank's (batch 14.3, ``se_data``): what each series is, in its catalogue's words.
_RIKSBANK_TITLES = {
    **{se_data.YIELD_SERIES[column]: f"Swedish Treasury bill, maturity {months} month{'s' if months > 1 else ''}; daily, percent per annum (the Riksbank names Refinitiv as its source)"
       for column, months in (("1-Month", 1), ("3-Month", 3), ("6-Month", 6))},
    **{se_data.YIELD_SERIES[f"{years}-Year"]: f"Swedish government bond, maturity {years} years; daily, percent per annum (the Riksbank names Refinitiv as its source)" for years in (2, 5, 7, 10)},
    se_data.DISCOUNT_RATE: "Discount rate, its main rate to 1987-01-29 (ratesplot draws it to then); daily, percent per annum",
    se_data.MARGINAL_RATE: "Marginal rate, its key rate to the end of 1994-05; daily, percent per annum",
    se_data.POLICY_RATE: "Policy rate (the repo rate until 2022-06-08); daily, percent per annum",
    se_data.OVERNIGHT_RATE: "SWESTR, the Swedish krona short term rate; daily, percent per annum",
}
assert _RIKSBANK_TITLES.keys() == set(se_data.RIKSBANK_CODES)


def riksbank_baked_codes() -> list[str]:
    """The names of the Riksbank's baked files (``se_data.RIKSBANK_CODES``)."""
    return list(_RIKSBANK_TITLES)


def bake_riksbank_history(folder: Path | None = None, *, accept_withdrawn: bool = False) -> list[SeriesBake]:
    """Bake the Riksbank's figures into ``ratesplot/data/riksbank/`` (batch 14.3), the one reader of its two services (``se_data``).

    Each series' last two weeks are asked for and put over the days its file
    has, thirteen seconds apart, nine requests in some two minutes; the two
    rates that have ended are asked for only where they are not baked. As every
    live source's, a series whose download fails keeps its file.
    """
    print("Baking the Riksbank's series …")

    def comment(code: str, title: str) -> str:
        service = "SWESTR" if code == se_data.OVERNIGHT_RATE else "interest rates and exchange rates"
        return (
            f"Source: {RIKSBANK_NAMED}, its API for {service}, series {code}: {title}.\n"
            f"Every value the Riksbank gives{' but 0.0, its blank for the days before a new bill takes over' if code in se_data.BILLS else ''}, as ratesplot.se_data reads it: each day dated by itself.\n"
            "Used as its terms allow, the source named (LICENCE.txt).\n"
            "Written by tools/bake_archives.py --only riksbank (ratesplot.bake), read by ratesplot.baked;\n"
            "not edited by hand."
        )

    return _bake_live_series(se_data.RIKSBANK_BAKED_SOURCE, _RIKSBANK_TITLES, se_data.newest_whole, comment, folder, accept_withdrawn)


# Poland's, Czechia's, Hungary's and Romania's own offices' (batch 14.3, ``ce_data``): what each series is, by its folder and its file.
_CE_TERMS = {"3M": "3 months", "6M": "6 months", "12M": "12 months", "3Y": "3 years", "5Y": "5 years", "10Y": "10 years", "20Y": "20 years"}
_NBP_TITLES = {ce_data.POLONIA: "POLONIA, the average rate of the overnight loans between Poland's banks; working days, percent per annum"}
_CNB_TITLES = {ce_data.CZEONIA: "CZEONIA, the average rate of the overnight deposits between Czechia's banks; working days, percent per annum"}
_AKK_TITLES = {code: f"Hungary's government securities, benchmark yield at {_CE_TERMS[ce_data.AKK_TENORS[column]]}, the column Yield; working days, percent per annum"
               for column, code in ce_data.AKK_YIELD_SERIES.items()}
_MNB_TITLES = {
    ce_data.HUFONIA: "HUFONIA, the average rate of the overnight loans between Hungary's banks; working days, percent per annum",
    **{code: f"Hungary's government securities, benchmark yield at {_CE_TERMS[ce_data.AKK_TENORS[column]]}, at each month's end to {ce_data.MONTH_ENDS_TO:%Y-%m} (its table en0904_benchmark,\n"
             "which names the Government Debt Management Agency as its source); monthly, percent per annum" for column, code in ce_data.MONTH_END_SERIES.items()},
}
_BNR_TITLES = {
    ce_data.INTERBANK: "Average interest rate of the day's deals between Romania's banks (Operaţiuni interbancare, tranzacţii; rata dobânzii); working days, percent per annum",
    **{code: f"Romania's government securities at {_CE_TERMS[code.removeprefix('TSFZ_')]}: a yield worked out by ratesplot, the midpoint of the fixing's two columns {code}BID and {code}ASK;\n"
             "working days, percent per annum" for code in ce_data.BNR_YIELD_SERIES.values()},
}


# What is read of a file where it is not every value as given.
_CE_READ = {
    ce_data.POLONIA: "Every value it gives, a fraction of one there, in percent here",
    ce_data.CZEONIA: "Every value it gives, a day without a loan left out",
    ce_data.INTERBANK: "Every value it gives, a day without a deal left out",
    **{code: "Worked out for every day that has both" for code in ce_data.BNR_YIELD_SERIES.values()},
}


def nbp_baked_codes() -> list[str]:
    """The name of Narodowy Bank Polski's baked file (``ce_data.POLONIA``)."""
    return list(_NBP_TITLES)


def cnb_baked_codes() -> list[str]:
    """The name of the Czech National Bank's baked file (``ce_data.CZEONIA``)."""
    return list(_CNB_TITLES)


def akk_baked_codes() -> list[str]:
    """The names of the ÁKK's baked files (``ce_data.AKK_YIELD_SERIES``)."""
    return list(_AKK_TITLES)


def mnb_baked_codes() -> list[str]:
    """The names of the Magyar Nemzeti Bank's baked files (``ce_data.HUFONIA``, ``ce_data.MONTH_END_SERIES``)."""
    return list(_MNB_TITLES)


def bnr_baked_codes() -> list[str]:
    """The names of the National Bank of Romania's baked files (``ce_data.INTERBANK``, ``ce_data.BNR_YIELD_SERIES``)."""
    return list(_BNR_TITLES)


def _bake_office(source: str, named: str, titles: dict[str, str], answers: Callable[[str], dict[str, pd.Series]], only: str, folder: Path | None, accept_withdrawn: bool) -> list[SeriesBake]:
    """Bake one of the four nations' own offices' series into ``ratesplot/data/SOURCE/`` (batch 14.3), as every live source's: ``answers(code)`` gives the series one file answers, that of ``code`` among them, asked for once; if it fails, each keeps its file."""
    known: dict[str, pd.Series | Exception] = {}

    def download(code: str) -> pd.Series:
        if code not in known:
            try:
                known.update(answers(code))
            except Exception as exc:
                known[code] = exc
        if isinstance(known[code], Exception):
            raise known[code]
        return known[code]

    def comment(code: str, title: str) -> str:
        whose = BNR_YIELDS_NAMED if code in ce_data.BNR_YIELD_SERIES.values() else named
        return (
            f"Source: {whose}: {title}.\n"
            f"{_CE_READ.get(code, 'Every value it gives')}, as ratesplot.ce_data reads it: each {'month dated by its last day' if code in ce_data.MONTH_END_SERIES.values() else 'day dated by itself'}.\n"
            "Used as its terms allow, the source named (LICENCE.txt).\n"
            f"Written by tools/bake_archives.py --only {only} (ratesplot.bake), read by ratesplot.baked;\n"
            "not edited by hand."
        )

    return _bake_live_series(source, titles, download, comment, folder, accept_withdrawn)


def bake_nbp_history(folder: Path | None = None, *, accept_withdrawn: bool = False) -> list[SeriesBake]:
    """Bake POLONIA into ``ratesplot/data/nbp/`` (batch 14.3): Narodowy Bank Polski's workbook, whole, one request (``ce_data.polonia_download``)."""
    print("Baking Narodowy Bank Polski's series …")
    return _bake_office(ce_data.NBP_BAKED_SOURCE, NBP_NAMED, _NBP_TITLES, lambda code: {code: ce_data.polonia_download()}, "nbp", folder, accept_withdrawn)


def bake_cnb_history(folder: Path | None = None, *, accept_withdrawn: bool = False) -> list[SeriesBake]:
    """Bake CZEONIA into ``ratesplot/data/cnb/`` (batch 14.3): the Czech National Bank's file of this year, and in January of the last, over the days the bake has (``ce_data.newest_czeonia``)."""
    print("Baking the Czech National Bank's series …")
    return _bake_office(ce_data.CNB_BAKED_SOURCE, CNB_NAMED, _CNB_TITLES, lambda code: {code: ce_data.newest_czeonia()}, "cnb", folder, accept_withdrawn)


def bake_akk_history(folder: Path | None = None, *, accept_withdrawn: bool = False) -> list[SeriesBake]:
    """Bake Hungary's yields into ``ratesplot/data/akk/`` (batch 14.3): the ÁKK's workbook of 2022 on, one request, over the days before it, whose own workbook is asked for only where they are not baked (``ce_data.newest_benchmark``)."""
    print("Baking the ÁKK's series …")
    return _bake_office(ce_data.AKK_BAKED_SOURCE, AKK_NAMED, _AKK_TITLES, lambda _code: ce_data.newest_benchmark(), "akk", folder, accept_withdrawn)


def bake_mnb_history(folder: Path | None = None, *, accept_withdrawn: bool = False) -> list[SeriesBake]:
    """Bake HUFONIA and Hungary's yields at the month ends to 2001 into ``ratesplot/data/mnb/`` (batch 14.3): the Magyar Nemzeti Bank's workbook of the one, whole, one request; its table of the others asked for only where they are not baked, no more of them to come (``ce_data``)."""
    print("Baking the Magyar Nemzeti Bank's series …")

    def answers(code: str) -> dict[str, pd.Series]:
        if code == ce_data.HUFONIA:
            return {code: ce_data.hufonia_download()}
        held = baked.read_series(ce_data.MNB_BAKED_SOURCE, code)
        return ce_data.month_ends_download() if held is None else {code: held}

    return _bake_office(ce_data.MNB_BAKED_SOURCE, MNB_NAMED, _MNB_TITLES, answers, "mnb", folder, accept_withdrawn)


def bake_bnr_history(folder: Path | None = None, *, accept_withdrawn: bool = False) -> list[SeriesBake]:
    """Bake Romania's rate of deals between banks and its bond yields into ``ratesplot/data/bnr/`` (batch 14.3): the last two weeks of the National Bank of Romania's two tables, a request each, over the days the bake has (``ce_data.newest_bnr``); a yield is the midpoint of the fixing's bid and ask, worked out here."""
    print("Baking the National Bank of Romania's series …")
    yields = tuple(ce_data.BNR_YIELD_SERIES.values())

    def answers(code: str) -> dict[str, pd.Series]:
        return ce_data.newest_bnr(ce_data.FIXING_TABLE, yields) if code in yields else ce_data.newest_bnr(ce_data.INTERBANK_TABLE, (ce_data.INTERBANK,))

    return _bake_office(ce_data.BNR_BAKED_SOURCE, BNR_NAMED, _BNR_TITLES, answers, "bnr", folder, accept_withdrawn)


def statice_baked_codes() -> list[str]:
    """The names of Statistics Iceland's baked files (``is_data.STATICE_SERIES``)."""
    return list(is_data.STATICE_SERIES)


def bake_statice_history(folder: Path | None = None, *, accept_withdrawn: bool = False) -> list[SeriesBake]:
    """Bake Statistics Iceland's debts into ``ratesplot/data/statice/`` (batch 14.3), the one reader of its three tables (``is_data``): each whole, one small table, eight seconds apart; a table that fails keeps its file."""
    print("Baking Statistics Iceland's series …")

    def comment(code: str, title: str) -> str:
        return (
            f"{title}'s debt, Iceland, krónur, worked out by ratesplot (ratesplot.is_data) as the sum of its debt securities and loans at each year's end, dated by its last day,\n"
            f"from {STATICE_NAMED}'s table {code.split('.')[0]}, financial assets and liabilities, in millions of krónur; annual.\n"
            f"Source of the figures added up: {STATICE_NAMED}, CC BY 4.0 (LICENCE.txt).\n"
            "Written by tools/bake_archives.py --only statice (ratesplot.bake), read by ratesplot.baked;\n"
            "not edited by hand."
        )

    return _bake_live_series(is_data.STATICE_BAKED_SOURCE, is_data.STATICE_SERIES, is_data.statice_download, comment, folder, accept_withdrawn)


# Australia's sources (batch 14.3, decision 195): the Reserve Bank's tables, the ABS's data API and its spreadsheets.
_RBA_TITLES = {
    "FCMYGBAG2D": "Australian Government 2 year bond, interpolated; daily, per cent per annum",
    "FCMYGBAG3D": "Australian Government 3 year bond, interpolated; daily, per cent per annum",
    "FCMYGBAG5D": "Australian Government 5 year bond, interpolated; daily, per cent per annum",
    "FCMYGBAG10D": "Australian Government 10 year bond, interpolated; daily, per cent per annum",
    "FCMYGBAG2": "Australian Government 2 year bond, interpolated; monthly, per cent per annum",
    "FCMYGBAG3": "Australian Government 3 year bond, interpolated; monthly, per cent per annum",
    "FCMYGBAG5": "Australian Government 5 year bond, interpolated; monthly, per cent per annum",
    "FCMYGBAG10": "Australian Government 10 year bond, interpolated; monthly, per cent per annum",
    "FIRMMCRTD": "Cash Rate Target; daily, per cent",
    "FIRMMCRID": "Interbank Overnight Cash Rate; daily, per cent",
}
# The old .xls history (``config.RBA_HISTORY_URLS``): each file and the series read of it.
RBA_HISTORY_READ = {
    "f1": ("FIRMMCRTD", "FIRMMCRID"),
    "f2": ("FCMYGBAG2D", "FCMYGBAG3D", "FCMYGBAG5D", "FCMYGBAG10D"),
    "f2m": ("FCMYGBAG2", "FCMYGBAG3", "FCMYGBAG5", "FCMYGBAG10"),
}
_ABS_TITLES = {
    "ANA_AGG.M3.GPM.10.AUS.Q": "Gross domestic product, current prices, original; quarterly, $",
    "ERP_Q.1.3.TOT.AUS.Q": "Estimated resident population, persons, Australia; at each quarter's end",
    "CPI.1.10001.10.50.Q": "Consumer price index, all groups, weighted average of eight capital cities, 2011-12 = 100; quarterly",
    "CPI.1.10001.10.50.M": "Monthly consumer price index, all groups, Australia, Sep 2025 = 100; monthly",
    "BOP.1.110.10.Q": "Balance of payments, goods and services credits, current prices, original; quarterly, $",
    "BOP.1.120.10.Q": "Balance of payments, goods and services debits (negative), current prices, original; quarterly, $",
    "BOP.1.8710.10.Q": "Balance of payments, primary income credits, current prices, original; quarterly, $",
    "BOP.1.8720.10.Q": "Balance of payments, primary income debits (negative), current prices, original; quarterly, $",
    "BOP.1.8110.10.Q": "Balance of payments, secondary income credits, current prices, original; quarterly, $",
    "BOP.1.8210.10.Q": "Balance of payments, secondary income debits (negative), current prices, original; quarterly, $",
}


def rba_baked_codes() -> list[str]:
    """The names of the Reserve Bank's baked files from its table CSVs (``au_data.RBA_TABLES``), by Series ID."""
    return sorted(code for codes in RBA_TABLES.values() for code in codes)


def rbahist_baked_codes() -> list[str]:
    """The names of the Reserve Bank's old .xls history's baked files (``RBA_HISTORY_READ``), by Series ID."""
    return sorted(code for codes in RBA_HISTORY_READ.values() for code in codes)


def abs_baked_codes() -> list[str]:
    """The names of the ABS data API's baked files (``au_data.ABS_SERIES_READ``): the flow and the key."""
    return sorted(abs_code(flow, key) for flow, key in ABS_SERIES_READ)


def absxl_baked_codes() -> list[str]:
    """The names of the ABS spreadsheets' baked files (``au_data.ABS_SHEET_SERIES_READ``), by Series ID."""
    return sorted(code for _what, code in ABS_SHEET_SERIES_READ)


def bake_rba_history(folder: Path | None = None, *, accept_withdrawn: bool = False) -> list[SeriesBake]:
    """Bake the Reserve Bank's series read of its tables F1 and F2, whole, into ``ratesplot/data/rba/`` (batch 14.3).

    As every live source is baked (``_bake_live_series``). Each table's CSV is
    read once (``au_data.rba_download``), each day dated by itself; a day
    without a value left out. The tables' old .xls history is ``rbahist``'s.
    """
    print("Baking the Reserve Bank of Australia's tables …")
    tables: dict[str, pd.DataFrame] = {}

    def download(code: str) -> pd.Series:
        table = next(table for table, codes in RBA_TABLES.items() if code in codes)
        if table not in tables:
            tables[table] = rba_download(table)
        return tables[table][code].dropna().astype(float)

    def comment(code: str, title: str) -> str:
        table = next(table for table, codes in RBA_TABLES.items() if code in codes)
        return (
            f"Reserve Bank of Australia, statistical table {table.upper()} ({table}-data.csv), series {code}: {title}.\n"
            "Every value the table gives, as ratesplot.au_data reads it: each day dated by itself.\n"
            "Written by tools/bake_archives.py --only rba (ratesplot.bake), read by ratesplot.baked;\n"
            "not edited by hand."
        )

    titles = {code: _RBA_TITLES[code] for code in rba_baked_codes()}
    return _bake_live_series(RBA_BAKED_SOURCE, titles, download, comment, folder, accept_withdrawn)


def parse_rba_xls(content: bytes) -> pd.DataFrame:
    """Return one of the Reserve Bank's old .xls history tables as a frame: a column per Series ID, each row dated by its own day (needs xlrd).

    Its Data sheet: rows named in column A (Title, …, then "Series ID", or
    "Mnemonic" in F2's), then a row per day or month-end, its date an Excel
    date in column A. A range ("17.00 to 17.50": the cash rate target's first
    months of 1990, its target then a range) is read as its midpoint.
    """
    import xlrd  # the bake alone reads these: not in requirements.txt (the daily job installs it)

    book = xlrd.open_workbook(file_contents=content)
    sheet = book.sheet_by_name("Data")
    ids = next((sheet.row_values(r) for r in range(min(sheet.nrows, 30))
                if str(sheet.cell_value(r, 0)).strip() in ("Series ID", "Mnemonic")), None)
    if ids is None:
        raise ValueError("expected the Reserve Bank's row starting 'Series ID' or 'Mnemonic'")
    rows = [r for r in range(sheet.nrows) if sheet.cell_type(r, 0) == xlrd.XL_CELL_DATE]
    days = pd.DatetimeIndex([xlrd.xldate_as_datetime(sheet.cell_value(r, 0), book.datemode) for r in rows], name=DATE_COLUMN)

    def value(cell: object) -> float:
        if isinstance(cell, str):
            found = re.fullmatch(r"\s*(-?[\d.]+)\s+to\s+(-?[\d.]+)\s*", cell)
            if found:
                return (float(found.group(1)) + float(found.group(2))) / 2
            try:
                return float(cell)
            except ValueError:  # a note, or nothing: no value
                return float("nan")
        return float(cell)

    columns = {}
    for c, code in enumerate(ids):
        if c == 0 or not str(code).strip():
            continue
        values = [value(sheet.cell_value(r, c)) if c < sheet.row_len(r) else float("nan") for r in rows]
        columns[str(code).strip()] = pd.Series(values, index=days, dtype=float)
    return pd.DataFrame(columns).sort_index()


def bake_rbahist_history(folder: Path | None = None, *, accept_withdrawn: bool = False) -> list[SeriesBake]:
    """Bake the Reserve Bank's old .xls history of the series read, whole, into ``ratesplot/data/rbahist/`` (batch 14.3).

    Its three files (``config.RBA_HISTORY_URLS``: F1 daily to 2010, F2
    daily 1995 to 2013, F2 monthly before) no longer change: baked once, by
    this alone, never by the daily job; a drawing reads the bake. Each row
    dated by its own day (a month's last business day before 1995).
    """
    print("Baking the Reserve Bank of Australia's old history …")
    files: dict[str, pd.DataFrame] = {}

    def download(code: str) -> pd.Series:
        name = next(name for name, codes in RBA_HISTORY_READ.items() if code in codes)
        if name not in files:
            files[name] = parse_rba_xls(au_get(RBA_HISTORY_URLS[name]).content)
        return files[name][code].dropna().astype(float)

    def comment(code: str, title: str) -> str:
        name = next(name for name, codes in RBA_HISTORY_READ.items() if code in codes)
        return (
            f"Reserve Bank of Australia, historical data, {RBA_HISTORY_URLS[name].rsplit('/', 1)[1]}, series {code}: {title}.\n"
            "Every value the file gives, as ratesplot.bake reads it: each row dated by its own day (a range, the\n"
            "cash rate target's in 1990 to August 1, as its midpoint).\n"
            "Written by tools/bake_archives.py --only rbahist (ratesplot.bake), read by ratesplot.baked;\n"
            "not edited by hand; the file no longer changes, and the daily job does not bake it."
        )

    titles = {code: _RBA_TITLES[code] for code in rbahist_baked_codes()}
    return _bake_live_series(RBA_HISTORY_SOURCE, titles, download, comment, folder, accept_withdrawn)


def bake_abs_history(folder: Path | None = None, *, accept_withdrawn: bool = False) -> list[SeriesBake]:
    """Bake the ABS data API's series read, whole, into ``ratesplot/data/abs/`` (batch 14.3).

    As every live source is baked (``_bake_live_series``). The balance of
    payments' items are asked together (one request), each other series
    alone: five requests. A quarter dated by its last day, a month by its
    first; in units (the ABS's $ million times a million).
    """
    print("Baking the ABS's data API series …")
    answered: dict[str, pd.Series] = {}

    def download(code: str) -> pd.Series:
        if code not in answered:
            flow, key = next((flow, key) for flow, key in ABS_SERIES_READ if abs_code(flow, key) == code)
            if flow == ABS_PAYMENTS_FLOW:
                key = abs_payments_key("+".join(ABS_PAYMENT_ITEMS))
            answered.update(abs_download(flow, key))
        if code not in answered:
            raise ValueError(f"the ABS gave no value of {code}")
        return answered[code].astype(float)

    def comment(code: str, title: str) -> str:
        return (
            f"ABS, data API, series {code}: {title}.\n"
            "Every value the ABS gives, as ratesplot.au_data reads it: a quarter dated by its last day, a month by its\n"
            "first; in units.\n"
            "Written by tools/bake_archives.py --only abs (ratesplot.bake), read by ratesplot.baked;\n"
            "not edited by hand."
        )

    titles = {code: _ABS_TITLES[code] for code in abs_baked_codes()}
    return _bake_live_series(ABS_BAKED_SOURCE, titles, download, comment, folder, accept_withdrawn)


def bake_absxl_history(folder: Path | None = None, *, accept_withdrawn: bool = False) -> list[SeriesBake]:
    """Bake the ABS spreadsheets' series read (debt and interest), whole, into ``ratesplot/data/absxl/`` (batch 14.3).

    As every live source is baked (``_bake_live_series``). Each release
    page is read once to find its folder (``au_data.release_folder``), each
    workbook once: two pages and six workbooks. A quarter dated by its last
    day, in $ million as the workbook gives it. A drawing reads this bake
    alone; the daily job keeps it current.
    """
    print("Baking the ABS's spreadsheets …")
    pages: dict[str, str] = {}
    workbooks: dict[str, dict[str, pd.Series]] = {}

    def download(code: str) -> pd.Series:
        what = next(what for what, read in ABS_SHEET_SERIES_READ if read == code)
        name = ABS_SHEETS[what][1]
        if name not in workbooks:
            workbooks[name] = sheets_download(what, pages)
        if code not in workbooks[name]:
            raise ValueError(f"the ABS's {name} holds no series {code}")
        return workbooks[name][code].astype(float)

    def comment(code: str, title: str) -> str:
        what = next(what for what, read in ABS_SHEET_SERIES_READ if read == code)
        return (
            f"ABS, {ABS_SHEETS[what][1]} (its latest release), Series ID {code}: {title}.\n"
            "Every value the workbook gives, as ratesplot.au_data reads it: a quarter dated by its last day, $ million.\n"
            "Written by tools/bake_archives.py --only absxl (ratesplot.bake), read by ratesplot.baked;\n"
            "not edited by hand."
        )

    titles = {code: _ABSXL_TITLES[code] for code in absxl_baked_codes()}
    return _bake_live_series(ABS_SHEETS_SOURCE, titles, download, comment, folder, accept_withdrawn)


_ABSXL_TITLES = {
    "A3416708F": "General government; liabilities, amounts outstanding at end of period; one name paper issued in Australia, all counterparty sectors; $ million",
    "A3403130F": "General government; liabilities, amounts outstanding at end of period; bonds, etc. issued in Australia, all counterparty sectors; $ million",
    "A3399971L": "General government; liabilities, amounts outstanding at end of period; bonds, etc. issued offshore, all counterparty sectors; $ million",
    "A3422282W": "General government; liabilities, amounts outstanding at end of period; short term loans and placements, all counterparty sectors; $ million",
    "A3402380C": "General government; liabilities, amounts outstanding at end of period; long term loans and placements, all counterparty sectors; $ million",
    "A3426527F": "National general government; liabilities, amounts outstanding at end of period; one name paper issued in Australia, all counterparty sectors; $ million",
    "A3429809J": "National general government; liabilities, amounts outstanding at end of period; bonds, etc. issued in Australia, all counterparty sectors; $ million",
    "A3431234W": "National general government; liabilities, amounts outstanding at end of period; bonds, etc. issued offshore, all counterparty sectors; $ million",
    "A3429833J": "National general government; liabilities, amounts outstanding at end of period; short term loans and placements, all counterparty sectors; $ million",
    "A3427856L": "National general government; liabilities, amounts outstanding at end of period; long term loans and placements, all counterparty sectors; $ million",
    "A3424715C": "State and local general government; liabilities, amounts outstanding at end of period; one name paper issued in Australia, all counterparty sectors; $ million",
    "A3426545K": "State and local general government; liabilities, amounts outstanding at end of period; bonds, etc. issued in Australia, all counterparty sectors; $ million",
    "A3430703J": "State and local general government; liabilities, amounts outstanding at end of period; short term loans and placements, all counterparty sectors; $ million",
    "A3428981T": "State and local general government; liabilities, amounts outstanding at end of period; long term loans and placements, all counterparty sectors; $ million",
    "A2302108X": "General government income account; property income payable, interest, other interest; original, $ million a quarter",
    "A2302143F": "National general government income account; property income payable, interest, other interest; original, $ million a quarter",
    "A2302175X": "State and local general government income account; property income payable, other interest, other sectors; original, $ million a quarter",
    "A2302174W": "State and local general government income account; property income payable, other interest, Commonwealth general government; original, $ million a quarter",
}


def bake_statcan_history(folder: Path | None = None, *, accept_withdrawn: bool = False) -> list[SeriesBake]:
    """Bake every Statistics Canada vector the program reads, whole, into ``ratesplot/data/statcan/`` (batch 19.2).

    As every live source is baked (``_bake_live_series``: ``folder``,
    ``accept_withdrawn``, what is printed and returned). Each table's ZIP,
    the download the program has always read, is asked for once, and each
    vector read of it is then a file of its own, as
    ``cdn_data.statcan_download`` reads it (its rows found by the table's
    labels, and checked): dated by each period's first day, as Statistics
    Canada dates it, in the table's unit, a period without a value left out.
    A table whose ZIP meets a bot check is read whole from the WDS instead,
    the same values (9.15, ``cdn_data.statcan_whole``).
    """
    print("Baking Statistics Canada's live tables …")
    series = statcan_baked_series()
    answers: dict[str, pd.DataFrame | Exception] = {}

    def download(code: str) -> pd.Series:
        table = series[code]
        if table not in answers:
            try:
                answers[table] = statcan_whole(table)
            except Exception as exc:
                answers[table] = exc
        answer = answers[table]
        if isinstance(answer, Exception):
            raise answer
        return answer[code].dropna()

    def comment(code: str, title: str) -> str:
        table = series[code]
        read = STATCAN_SERIES_READ[table]
        return (
            f"Statistics Canada, table {table} ({STATCAN_TABLE_URL.format(table_id=table)}), vector {code}: {title}.\n"
            "Every value the table gives, as ratesplot.cdn_data reads it: dated by each period's first day, as Statistics Canada\n"
            f"dates it, in {_STATCAN_UNIT_WORDS[(read.unit, read.scale)]}, the table's unit"
            + (" (cdn_data converts millions to dollars).\n" if read.scale == 6 else ".\n")
            + "Written by tools/bake_archives.py --only statcan (ratesplot.bake), read by ratesplot.baked;\n"
            "not edited by hand."
        )

    titles = {code: f"{_STATCAN_TABLE_TITLES[table]}: {_STATCAN_SERIES_TITLES[code]}" for code, table in series.items()}
    return _bake_live_series(STATCAN_BAKED_SOURCE, titles, download, comment, folder, accept_withdrawn)
