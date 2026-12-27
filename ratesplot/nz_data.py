"""New Zealand (batch 14.3): its readers, FRED's series, the IMF's and the BIS's, on hosts the program already asks.

Surveyed 2026-12-26 (``G:\\Research\\Claude\\ratesplot_s143_nz``: ``survey.md``,
every answer in its ``data``); amounts in New Zealand dollars. Each series is the
only one a program may read, or the best of those it may:

* The 10-year yield (``fetch_yields``): the OECD's long-term rate on FRED
  (``IRLTLT01NZM156N``), a monthly figure dated by each month's first day, from
  1970-01; 1979-09 missing, which breaks the line. To 1984 interest rates were
  regulated, so it moves little and by jumps.
* The 3-month yield: the IMF's, the Treasury bill's (``NZ_BILL_KEY``), monthly
  from 1978-01. ⚠ 18 months are missing, fourteen of them between 1985-02 and
  1986-04, the others 2014-01, 2015-01, 2020-01 and 2025-01: breaks. FRED's
  "3-Month Interbank Rate" (``IR3TIB01NZM156N``) is that of bank bills, not read.
* The policy rate (``policy_rates``): the BIS's daily series
  (``bis_data.bis_policy_series``), two rates by its own note, drawn as two parts:
  the overnight cash rate from 1985-01-04, a market's rate that the Reserve Bank
  steered without setting it, which moves most days, and from 1999-03-17 the
  Official Cash Rate, which it sets. ⚠ The first stood at 265 % on 1985-03-08,
  in the week the dollar was floated (1985-03-04), and over 30 % on 32 days, the
  last 1987-04-27. Each step of the second stands on the day after the decision.
* The overnight rate (``money_market_rate``): the IMF's money market rate,
  monthly, drawn from 1999-03. ⚠ It has figures from 1985, but to 1999-02 they
  are the BIS's daily ones averaged, so the line above drawn twice. ⚠ Its 0 for
  2025-01 is a blank.
* Consumer prices (``fetch_consumer_prices``): the IMF's index (``NZ_CPI_KEY``),
  the national one, 2017-Q2 = 100. ⚠ Published by the quarter alone, each
  figure held for its quarter's three months, as Australia's older index is
  (``au_data.with_quarterly_index``). ⚠ It begins in 1914 with one or two
  quarters a year and a 0 for the rest, blanks: read from 1925-Q3
  (``CPI_FROM``), where every quarter has a figure.
* GDP (``fetch_gdp``): the IMF's quarters (``NZ_GDP_KEY``), not seasonally
  adjusted, each a quarter's own, four summed, from 1988-Q1; before it the IMF's
  years from 1980 (``NZ_OLDER_GDP_KEY``), its World Economic Outlook's, calendar
  years, equal to the quarters' sums from 1988 to 2020. ⚠ That database ends in
  forecasts, so nothing after 1987 is baked.
* Debt (``fetch_debt``): general government's, the BIS's total credit to it on
  FRED (``NZ_DEBT_SERIES``), billions, nominal, at each quarter's end from
  1989-Q4.
* Interest (``fetch_interest``): general government's, the IMF's government
  finance statistics, yearly: from 2009 its own figure, and for 2001 to 2007 the
  two levels', central and local, added up, which its own figure equals in all
  17 years since; 2008 has no local figure, so the line runs straight from 2007
  to 2009.
* The two levels (``fetch_components``), yearly, the same source's: debt
  securities and loans of central government (with its social security funds)
  from 2002, and of local government from 2003, 2008 missing. Interest of central
  government from 1972: from 1990 to 2000 its budgetary part alone
  (``S1311B``), which stood 0.34 billion above to 0.10 below the whole in the five
  years the IMF has both of (2001 to 2005); 1989 missing. Interest of local
  government from 1992, 2008 missing (four years before it, 1978 to 1981, are
  left out, or a line would run through ten without a figure).
  ⚠ **A year is a fiscal year, by the year it ends in**: to 30 June since 1990,
  to 31 March until 1989 (the Treasury's Working Paper 01/25; Statistics New
  Zealand's long-term table D4.1), so "2020" is drawn at 2020-06-30, where its
  debt, 122.3 billion, stands by the BIS's second quarter (118.1), not its fourth
  (145.2).
* The balance of payments (``payments_quarters``): the IMF's (BPM6), quarterly from
  2000-Q1, not seasonally adjusted, in U.S. dollars, into New Zealand's at each
  quarter's mean of the daily rate (FRED ``DEXUSNZ``).
* Population (``fetch_population``): the World Bank's midyear estimates on FRED
  (``NZ_POPULATION_SERIES``), yearly from 1960, each year dated by its middle.

No mortgage rate, no other yield and no daily one: they are on the Reserve
Bank's own site alone, which asks that programs such as this one's maker not
read it (its robots.txt), and is never asked; nor is the Treasury's (a check for
bots). ⚠ The IMF's "lending rate" (``MFS162``) ends in zeros and is no mortgage rate.

Every series is baked (``ratesplot/data/fred``, ``imf``, ``bis``), so a drawing
asks for its recent part alone.
"""
from __future__ import annotations

from collections.abc import Callable

import pandas as pd

from .baked import read_series
from .bis_data import bis_policy_series
from .config import DATE_COLUMN, GDP_COLUMN, NZ_DEBT_COLUMN, NZ_INTEREST_COLUMN, PlotConfig, component_column
from .de_data import MONTHS_BROKEN_ATTR, YIELD_HISTORY_ATTR
from .fx import FX_USD_PER_NZD
from .http import downloads_of
from .imf_data import (
    IMF_BAKED_SOURCE,
    IMF_BALANCE_SHEET_FLOW,
    IMF_BOP_FLOW,
    IMF_CPI_FLOW,
    IMF_INTEREST_RATES_FLOW,
    IMF_OPERATIONS_FLOW,
    IMF_OUTLOOK_FLOW,
    IMF_QUARTERLY_ACCOUNTS_FLOW,
    imf_frame,
    imf_payments_keys,
    imf_payments_quarters,
)
from .us_data import fred_midyear_population, fred_quarter_ends, fred_rates

# FRED: the 10-year yield (percent, monthly); general government's debt (the BIS's, billions); the population (persons, yearly).
NZ_YIELD_SERIES = {"10-Year": "IRLTLT01NZM156N"}
NZ_DEBT_SERIES = "QNZGANXDCA"
NZ_POPULATION_SERIES = "POPTOTNZA647NWDB"
NZ_FRED_SERIES = (*NZ_YIELD_SERIES.values(), NZ_DEBT_SERIES, NZ_POPULATION_SERIES)
_BILLION = 1e9

# The IMF's rates, percent, monthly, asked together: the Treasury bill and the money market rate; and the term the bill is.
NZ_BILL_KEY = "NZL.GSTBILY_RT_PT_A_PT.M"
NZ_MONEY_MARKET_KEY = "NZL.MMRT_RT_PT_A_PT.M"
NZ_BILL_YIELDS = {"3-Month": NZ_BILL_KEY}
# Each term's first month, for the coverage warning; the month the money market rate is drawn from.
NZ_YIELD_EARLIEST = {"3-Month": pd.Timestamp("1978-01-01"), "10-Year": pd.Timestamp("1970-01-01")}
MONEY_MARKET_FROM = pd.Timestamp("1999-03-01")
# Consumer prices by the quarter, and the last day of the first quarter read.
NZ_CPI_KEY = "NZL.CPI._T.IX.Q"
CPI_FROM = pd.Timestamp("1925-09-30")
# GDP by the quarter, a quarter's own; and by the calendar year before it, with the last year read.
NZ_GDP_KEY = "NZL.B1GQ.V.NSA.XDC.Q"
NZ_OLDER_GDP_KEY = "NZL.NGDP.A"
OLDER_GDP_TO = pd.Timestamp("1987-12-31")
# Interest by the fiscal year: general government's, and by level, central's (with its social security funds), its budgetary
# part's and local government's; and the debts of the two levels, their debt securities and loans.
_INTEREST_KEY = "NZL.{sector}.G2M.G24_T.XDC.A"
_DEBT_KEY = "NZL.{sector}.BS.{item}_L_SP.XDC.A"
_GENERAL, _CENTRAL, _BUDGETARY, _LOCAL = "S13", "S1321", "S1311B", "S1313MIXED"
NZ_INTEREST_KEYS = tuple(_INTEREST_KEY.format(sector=sector) for sector in (_GENERAL, _CENTRAL, _BUDGETARY, _LOCAL))
NZ_DEBT_KEYS = tuple(_DEBT_KEY.format(sector=sector, item=item) for sector in (_CENTRAL, _LOCAL) for item in ("F3", "F4"))
NZ_LEVEL_SECTORS = {"f": _CENTRAL, "m": _LOCAL}
# The first fiscal year that ended on 30 June, the ones before it on 31 March; and the first of local government's interest drawn.
JUNE_YEARS_FROM = 1990
LOCAL_INTEREST_FROM = pd.Timestamp("1992-06-30")
# The balance of payments: the nation's code in its keys, and its first quarter's first day.
NZ_PAYMENTS_COUNTRY = "NZL"
NZ_PAYMENTS_EARLIEST = pd.Timestamp("2000-01-01")
# Every series of the IMF's read, by dataflow, the keys one request asks (for the bake).
NZ_IMF_READ: dict[str, tuple[str, ...]] = {
    IMF_CPI_FLOW: (NZ_CPI_KEY,),
    IMF_INTEREST_RATES_FLOW: (NZ_BILL_KEY, NZ_MONEY_MARKET_KEY),
    IMF_QUARTERLY_ACCOUNTS_FLOW: (NZ_GDP_KEY,),
    IMF_OUTLOOK_FLOW: (NZ_OLDER_GDP_KEY,),
    IMF_BOP_FLOW: imf_payments_keys(NZ_PAYMENTS_COUNTRY),
    IMF_OPERATIONS_FLOW: NZ_INTEREST_KEYS,
    IMF_BALANCE_SHEET_FLOW: NZ_DEBT_KEYS,
}

# The BIS's daily policy rate of New Zealand (``bis_data``), its key of ``WS_CBPOL``; and the Official Cash Rate's first day.
NZ_POLICY_KEY = "D.NZ"
OFFICIAL_CASH_RATE_FROM = pd.Timestamp("1999-03-17")

# The first observation of each input but the yields, for the coverage warning.
NZ_SERIES_EARLIEST = {
    "General government debt (BIS, quarterly)": pd.Timestamp("1989-12-31"),
    "TTM Nominal GDP (IMF, calendar years to 1987)": pd.Timestamp("1980-12-31"),
    "Interest outlays (IMF, fiscal years)": pd.Timestamp("2001-06-30"),
}


def series_earliest(config: PlotConfig) -> dict[str, pd.Timestamp]:
    """Return the first observation of New Zealand's inputs, by name, for the coverage warning: the chosen yields it has, then the rest."""
    earliest = {
        f"{column} Yield ({'OECD' if column in NZ_YIELD_SERIES else 'IMF, Treasury bills'}, monthly)": NZ_YIELD_EARLIEST[column]
        for column in config.fetched_yield_columns if column in NZ_YIELD_EARLIEST
    }
    return {**earliest, **NZ_SERIES_EARLIEST}


# ---------------------------------------------------------------------------
# The yields and the rates
# ---------------------------------------------------------------------------


def _imf_rate(key: str) -> pd.Series:
    """One of the IMF's two monthly rates, in percent, each month dated by its first day, a 0 of the money market's left out (a blank): the two are asked together, so a chart of both makes one request."""
    months = imf_frame(IMF_INTEREST_RATES_FLOW, list(NZ_IMF_READ[IMF_INTEREST_RATES_FLOW]))[key].dropna()
    if key == NZ_MONEY_MARKET_KEY:
        months = months.loc[months != 0]
    return months.set_axis(pd.DatetimeIndex(pd.DatetimeIndex(months.index).to_period("M").start_time, name=DATE_COLUMN))


@downloads_of("New Zealand yields")
def fetch_yields(config: PlotConfig) -> pd.DataFrame:
    """Return New Zealand's chosen yields, date-indexed and trimmed to the window: the 10-year (FRED, the OECD's) and the 3-month (the IMF's, the Treasury bill's), each month dated by its first day.

    ``attrs[YIELD_HISTORY_ATTR]`` gives each one's last month, so that all of
    it is drawn as steps, as South Africa's is, and ``attrs[MONTHS_BROKEN_ATTR]``
    has a month missing break them. A term with nothing to be had is left out,
    with a warning.
    """
    absent = [column for column in config.yield_columns if column not in NZ_YIELD_EARLIEST]
    if absent and len(absent) < len(config.yield_columns):  # none left: plotting._warn_no_yields
        print(f"  Note: no New Zealand {', '.join(absent)} yield; New Zealand's chart is drawn without it.")
    columns: dict[str, pd.Series] = {}
    for column in config.fetched_yield_columns:
        if column not in NZ_YIELD_EARLIEST:
            continue
        try:
            columns[column] = fred_rates(NZ_YIELD_SERIES[column]) if column in NZ_YIELD_SERIES else _imf_rate(NZ_BILL_YIELDS[column])
        except Exception as exc:
            print(f"  Warning: New Zealand's {column} yield unavailable ({exc}); not drawn.")
    if not columns:
        return pd.DataFrame()
    frame = pd.concat(columns, axis=1).sort_index().rename_axis(DATE_COLUMN).loc[config.start : config.end]
    frame.attrs[YIELD_HISTORY_ATTR] = {column: values.index[-1] for column, values in columns.items()}
    frame.attrs[MONTHS_BROKEN_ATTR] = True
    return frame


def policy_rates() -> tuple[pd.Series, pd.Series]:
    """Return New Zealand's overnight cash rate, daily from 1985-01-04, and the Official Cash Rate from 1999-03-17, as the BIS joins them (``bis_data.bis_policy_series``: the bake, then the last two months asked)."""
    values = bis_policy_series(NZ_POLICY_KEY).dropna()
    return values.loc[values.index < OFFICIAL_CASH_RATE_FROM], values.loc[values.index >= OFFICIAL_CASH_RATE_FROM]


def money_market_rate() -> pd.Series:
    """Return the IMF's money market rate, monthly from 1999-03 (``MONEY_MARKET_FROM``), each month dated by its first day."""
    return _imf_rate(NZ_MONEY_MARKET_KEY).loc[MONEY_MARKET_FROM:]


# ---------------------------------------------------------------------------
# Debt, GDP, interest, the levels, the balance of payments, the population and consumer prices
# ---------------------------------------------------------------------------


@downloads_of("FRED debt")
def fetch_debt(config: PlotConfig) -> pd.DataFrame | None:
    """Return general government's debt at each quarter's end, in dollars, from 1989-Q4 (the BIS's, on FRED); None, with a warning, if it is not to be had."""
    if not config.include_debt:
        return None
    try:
        return fred_quarter_ends(NZ_DEBT_SERIES, _BILLION).rename(NZ_DEBT_COLUMN).to_frame()
    except Exception as exc:
        print(f"  Warning: FRED {NZ_DEBT_SERIES} (New Zealand's general government debt) unavailable ({exc}); not drawn.")
        return None


def _older_gdp() -> pd.Series:
    """GDP by the calendar year to 1987, each at its last day: the IMF's outlook's, from its bake alone; raises if it is not baked."""
    held = read_series(IMF_BAKED_SOURCE, NZ_OLDER_GDP_KEY)
    if held is None or held.dropna().empty:
        raise ValueError("not in the program's history")
    return held.dropna().loc[:OLDER_GDP_TO]


@downloads_of("IMF GDP")
def fetch_gdp(config: PlotConfig) -> pd.DataFrame | None:
    """Return trailing-twelve-month nominal GDP, in dollars: four quarters' sums of the IMF's from 1988-Q1, at the last one's end, and its calendar years from 1980 before them (``_older_gdp``); None, with a warning, without the quarters."""
    if not config.needs_gdp:
        return None
    try:
        quarters = imf_frame(IMF_QUARTERLY_ACCOUNTS_FLOW, [NZ_GDP_KEY])[NZ_GDP_KEY].dropna()
    except Exception as exc:
        print(f"  Warning: IMF {NZ_GDP_KEY} (New Zealand's GDP) unavailable ({exc}); not drawn.")
        return None
    sums = quarters.rolling(4, min_periods=4).sum().dropna()
    try:
        sums = pd.concat([_older_gdp(), sums])
    except Exception as exc:
        print(f"  Warning: IMF {NZ_OLDER_GDP_KEY} (New Zealand's GDP before 1988) unavailable ({exc}); drawn from {sums.index[0]:%Y-%m}.")
    return sums.rename(GDP_COLUMN).rename_axis(DATE_COLUMN).to_frame()


def _at_fiscal_years_end(years: pd.Series) -> pd.Series:
    """``years``, dated by the last day of the year each is named by, dated by its fiscal year's own: 30 June from 1990, 31 March before."""
    ends = [pd.Timestamp(day.year, 6, 30) if day.year >= JUNE_YEARS_FROM else pd.Timestamp(day.year, 3, 31) for day in years.index]
    return years.set_axis(pd.DatetimeIndex(ends, name=DATE_COLUMN))


def _interest_by_sector() -> dict[str, pd.Series]:
    """The IMF's yearly interest of each of ``NZ_INTEREST_KEYS``' sectors, in dollars, at each fiscal year's end: all of them one request."""
    frame = imf_frame(IMF_OPERATIONS_FLOW, list(NZ_INTEREST_KEYS))
    return {key.split(".")[1]: _at_fiscal_years_end(frame[key].dropna()) for key in NZ_INTEREST_KEYS}


@downloads_of("IMF interest paid")
def fetch_interest(config: PlotConfig) -> pd.DataFrame | None:
    """Return general government's interest in each fiscal year, in dollars, at its end: from 2009 as the IMF gives it, from 2001 to 2007 its two levels' added up; None, with a warning, if the IMF fails with nothing baked."""
    if not config.include_interest:
        return None
    try:
        by_sector = _interest_by_sector()
        general = by_sector[_GENERAL]
        # The central one's years from 2001 on, not its budgetary part's before them: the two would not be the same whole.
        both = (by_sector[_CENTRAL].loc[NZ_SERIES_EARLIEST["Interest outlays (IMF, fiscal years)"]:] + by_sector[_LOCAL]).dropna()
        return pd.concat([both.loc[both.index < general.index[0]], general]).rename(NZ_INTEREST_COLUMN).to_frame()
    except Exception as exc:
        print(f"  Warning: the IMF's figures of New Zealand's interest unavailable ({exc}); not drawn.")
        return None


def _level_interest(letter: str) -> pd.Series:
    """The interest of one level of government in each fiscal year, in dollars: local government's from 1992, central government's from 1972, its budgetary part's between the whole's two spans."""
    by_sector = _interest_by_sector()
    if letter == "m":
        return by_sector[_LOCAL].loc[LOCAL_INTEREST_FROM:]
    whole, budgetary = by_sector[_CENTRAL], by_sector[_BUDGETARY]
    since = whole.index[whole.index > budgetary.index[0]][0]
    return pd.concat([whole, budgetary.loc[budgetary.index < since]]).sort_index()


def _level_debt(letter: str) -> pd.Series:
    """The debt securities and loans one level of government owes at each fiscal year's end, in dollars; both levels' are asked for in one request."""
    frame = imf_frame(IMF_BALANCE_SHEET_FLOW, list(NZ_DEBT_KEYS))
    owed = [key for key in NZ_DEBT_KEYS if key.split(".")[1] == NZ_LEVEL_SECTORS[letter]]
    return _at_fiscal_years_end(frame[owed].sum(axis=1, min_count=len(owed)).dropna())


@downloads_of("IMF debt and interest by level of government")
def fetch_components(config: PlotConfig) -> pd.DataFrame | None:
    """Return debt and interest by level of government (--debt:LETTERS), by the fiscal year: central ("f") and local ("m"); a level whose series fails is left out, with a warning."""
    columns: list[pd.Series] = []
    readers: tuple[tuple[str, bool, Callable[[str], pd.Series]], ...] = (
        ("debt", config.include_debt, _level_debt), ("interest", config.include_interest, _level_interest))
    for letter in NZ_LEVEL_SECTORS:
        for kind, include, read in readers:
            if letter not in config.components or not include:
                continue
            try:
                columns.append(read(letter).rename(component_column(kind, letter)))
            except Exception as exc:
                print(f"  Warning: the IMF's figures of New Zealand's {kind} (level {letter}) unavailable ({exc}); not drawn.")
    return pd.concat(columns, axis=1).sort_index() if columns else None


def dollars_per_us_dollar() -> pd.Series:
    """Return the New Zealand dollars per U.S. dollar of each quarter, the mean of its days, dated by its last day."""
    return (1.0 / fred_rates(FX_USD_PER_NZD)).resample("QE").mean().dropna().rename_axis(DATE_COLUMN)


def payments_quarters(item: str) -> tuple[pd.Series, pd.Series]:
    """New Zealand's credits and debits of pair ``item``, each a quarter's flow in its dollars at the quarter's mean rate, dated by its last day (the IMF's items added up); a quarter lacking any item is left out."""
    return imf_payments_quarters(NZ_PAYMENTS_COUNTRY, item, dollars_per_us_dollar())


@downloads_of("FRED population")
def fetch_population() -> pd.Series | None:
    """Return New Zealand's population for -p: the World Bank's midyear estimates (FRED), each year dated by its middle; None, with a warning, if FRED fails with nothing baked."""
    try:
        return fred_midyear_population(NZ_POPULATION_SERIES)
    except Exception as exc:
        print(f"  Warning: FRED {NZ_POPULATION_SERIES} (New Zealand's population) unavailable ({exc}); not drawn.")
        return None


@downloads_of("IMF consumer prices")
def fetch_consumer_prices() -> pd.Series:
    """Return New Zealand's consumer price index (2017-Q2 = 100), not seasonally adjusted, by the month from 1925-07: each quarter's figure held for its three months, each dated by its first day (the IMF's bake and recent part, revised: 24 months)."""
    quarters = imf_frame(IMF_CPI_FLOW, [NZ_CPI_KEY])[NZ_CPI_KEY].dropna().loc[CPI_FROM:]
    starts = pd.DatetimeIndex(quarters.index).to_period("Q").start_time
    held = {start + pd.DateOffset(months=offset): value for start, value in zip(starts, quarters) for offset in range(3)}
    return pd.Series(held, dtype=float).sort_index().rename_axis(DATE_COLUMN).rename(NZ_CPI_KEY)
