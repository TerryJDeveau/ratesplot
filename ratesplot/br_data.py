"""Brazil (batch 14.3): its readers. Its Treasury's file of bond rates (``tesouro_data``), its central bank's series (``bcb_data``), FRED's and the IMF's, amounts in reais.

The sources, surveyed 2026-12-25 (``G:\\Research\\Claude\\ratesplot_s143_brazil``:
``survey.md``, every answer in its ``data``).

⚑ **Everything is drawn from 1995** (``BRAZIL_FROM``), the first whole year of
the real, which began on 1994-07-01. Before it prices rose by up to 82 % in a
month and the overnight rate reached 790,799 % a year, so nothing of those years
can be read on an axis, and a quarter's amount in reais adds up money of very
different worth. The bakes hold each series whole, as published.

* Yields (``fetch_yields``), daily from 2004-12-31 (the 2-year from 2005-02-16,
  the 10-year from 2007-01-17): the Treasury's own for the bonds it offers to
  small investors, the middle of the rates at which one buys and sells that
  morning, each term's of the bond nearest it (``tesouro_data.TERMS``), as the
  daily job reads them: no drawing asks the Treasury. Compounded once a year
  over 252 business days. ⚠ There is no 3-month bill: what FRED
  and the IMF call the Treasury bill rate is one auction a month, of a bill of 3
  to 21 months.
* The policy rate (``policy_rates``): the central bank's target for the Selic
  rate, from 1999-03-05, when it began to set one, each step on the day it takes
  effect. ⚠ FRED's "call money rate" (``IRSTCI01BRM156N``) is this target, and its
  "discount rate" stands 6 points over it.
* The overnight rate (``overnight_rates``): the Selic itself, the rate of loans
  overnight between banks against government bonds, daily.
* Home loans (``home_loan_rates``): the mean rate of every new loan to persons for
  housing, monthly from 2011-03. ⚠ Mostly lent at regulated rates, so it is
  under the policy rate when that is high.
* Consumer prices (``fetch_consumer_prices``): the IPCA by the IMF
  (``BR_CPI_KEY``), December 1993 = 100, monthly, not seasonally adjusted, from
  1994-12, so that the 12-month rise begins with 1995-12 (22.4 %).
* GDP (``fetch_gdp``): the IMF's quarters, a quarter's own, not adjusted, four
  summed from 1996-Q4; before them the central bank's months (``GDP_MONTHS``),
  twelve summed, from 1995-12 to 1996-11, from their bake alone. The two are
  equal at 1996-Q4.
* Debt (``fetch_debt``): **general government's as the BIS gives it** on FRED
  (``BR_DEBT_SERIES``), gross, nominal, at each quarter's end from 1998-Q1. It
  counts every Treasury bond the central bank holds, as other nations' figures
  do; the central bank keeps the same series up as its "method in use to 2007".
* The second debt, when chosen (``--aggregate:bcb``): the same by the central
  bank's method since 2008 (``BANKS_DEBT``), at each month's end from 2006-12: of
  the bonds it holds only those lent out against deposits. The one Brazil
  quotes, 1.8 trillion reais less at 2026-Q2.
* Interest (``fetch_interest``): general government's, gross, accrued, the IMF's
  quarters, four summed from 2010-Q4. ⚠ Not the headline in Brazil, which is
  net and holds the central bank's currency swaps. ⚠ By the IMF's note its
  figures of 2010 to 2019 hold the central bank's results on foreign reserves and
  swaps, those from 2020 don't.
* The levels (``fetch_components``): the federal government's debt (the IMF's,
  social security in it) at each quarter's end from 2006-Q1 and its interest over
  twelve months from 2006-12; the states' and municipalities' together, general
  government's less the federal government's, from 2010-Q1 and 2010-Q4: so what
  they owe and pay others, not the trillion or so they owe the federal government
  (2025's end, by the IMF's yearly balance sheets).
* The balance of payments (``payments_quarters``): the IMF's (BPM6), in U.S.
  dollars, into reais at each quarter's mean of the daily rate, from 1995-Q1. ⚠
  Primary income counts profits kept in companies from 2010 only.
* Population (``fetch_population``): the World Bank's midyear estimates on FRED.

⚠ Both Brazilian sources are under the Open Database License: they and the
licence are named in the message log (``_name_the_treasury``, ``_name_the_bank``),
the help, a data file and a picture's properties (``export``), and beside the
baked files. IBGE's API, Ipeadata and sisweb.tesouro.gov.br are never asked.

Every series is baked (``ratesplot/data/tesouro``, ``bcb``, ``fred``, ``imf``), so
a drawing asks for its recent part alone, and the Treasury for nothing.
"""
from __future__ import annotations

import pandas as pd

from .baked import read_series
from .bcb_data import BCB_BAKED_SOURCE, sgs_series
from .config import (
    BR_BANK_DEBT_COLUMN,
    BR_BANK_NAMED,
    BR_BANK_NAMED_ALONE,
    BR_DEBT_COLUMN,
    BR_INTEREST_COLUMN,
    BR_TREASURY_NAMED,
    COMPONENT_LETTERS,
    DATE_COLUMN,
    GDP_COLUMN,
    RECENT_PART_REVISED,
    RECENT_PART_UNREVISED,
    PlotConfig,
    component_column,
    nation_by_key,
)
from .de_data import MONTHS_BROKEN_ATTR, YIELD_HISTORY_ATTR
from .fx import units_per_usd_history
from .http import downloads_of, warn_once
from .imf_data import (
    IMF_BOP_FLOW,
    IMF_FINANCE_IN_YEAR_FLOW,
    IMF_QUARTERLY_ACCOUNTS_FLOW,
    imf_consumer_prices,
    imf_frame,
    imf_payments_keys,
    imf_payments_quarters,
)
from .tesouro_data import TERMS, treasury_yield
from .us_data import fred_midyear_population, fred_quarter_ends

# The first day drawn of anything but prices, whose index begins a month earlier for the 12-month rise.
BRAZIL_FROM = pd.Timestamp("1995-01-01")
PRICES_FROM = pd.Timestamp("1994-12-01")

# The central bank's series, by number (``bcb_data``): the target for the Selic rate and the Selic, percent, daily; new home
# loans' rate, percent, monthly; general government's debt by its method since 2008 and GDP, millions of reais, monthly.
TARGET_RATE = "432"
SELIC_RATE = "1178"
HOME_LOAN_RATE = "20774"
BANKS_DEBT = "13761"
GDP_MONTHS = "4380"

# FRED's: general government's debt (the BIS's, billions of reais); the population (persons, yearly). The real's is ``fx``'s.
BR_DEBT_SERIES = "QBRGANXDCA"
BR_POPULATION_SERIES = "POPTOTBRA647NWDB"
BR_FRED_SERIES = (BR_DEBT_SERIES, BR_POPULATION_SERIES)
_BILLION = 1e9
_MILLION = 1e6

# The IMF's (``imf_data``): consumer prices; GDP by the quarter; interest accrued (``G24_T``) by general government and by the
# federal government, a quarter's own, and by the federal government a month's own; the bonds (``F3``) and loans (``F4``)
# owed by both at each quarter's end, at which nothing else is owed; the balance of payments.
BR_CPI_KEY = "BRA.CPI._T.IX.M"
BR_GDP_KEY = "BRA.B1GQ.V.NSA.XDC.Q"
BR_INTEREST_KEY = "BRA.SOO.S13.G24_T_XDC.Q"
BR_FEDERAL_INTEREST_QUARTERS_KEY = "BRA.SOO.S1311B.G24_T_XDC.Q"
BR_FEDERAL_INTEREST_KEY = "BRA.SOO.S1311B.G24_T_XDC.M"
BR_GENERAL_DEBT_KEYS = ("BRA.BS.S13.F3_L_SP_XDC.Q", "BRA.BS.S13.F4_L_SP_XDC.Q")
BR_FEDERAL_DEBT_KEYS = ("BRA.BS.S1321.F3_L_SP_XDC.Q", "BRA.BS.S1321.F4_L_SP_XDC.Q")
BR_PAYMENTS_COUNTRY = "BRA"
BR_PAYMENTS_EARLIEST = BRAZIL_FROM
# Every request made of the IMF but consumer prices', its dataflow and keys (for the bake): three of one dataflow, whose keys
# are not every combination of their codes.
BR_IMF_REQUESTS: tuple[tuple[str, tuple[str, ...]], ...] = (
    (IMF_QUARTERLY_ACCOUNTS_FLOW, (BR_GDP_KEY,)),
    (IMF_BOP_FLOW, imf_payments_keys(BR_PAYMENTS_COUNTRY)),
    (IMF_FINANCE_IN_YEAR_FLOW, (BR_INTEREST_KEY, BR_FEDERAL_INTEREST_QUARTERS_KEY)),
    (IMF_FINANCE_IN_YEAR_FLOW, (BR_FEDERAL_INTEREST_KEY,)),
    (IMF_FINANCE_IN_YEAR_FLOW, (*BR_GENERAL_DEBT_KEYS, *BR_FEDERAL_DEBT_KEYS)),
)

# The first observation of each input, for the coverage warning: the yields by column, then the rest.
BR_YIELD_EARLIEST = {
    "1-Year": pd.Timestamp("2004-12-31"), "2-Year": pd.Timestamp("2005-02-16"), "5-Year": pd.Timestamp("2004-12-31"),
    "10-Year": pd.Timestamp("2007-01-17"), "5-Year Real": pd.Timestamp("2004-12-31"), "10-Year Real": pd.Timestamp("2004-12-31"),
    "20-Year Real": pd.Timestamp("2004-12-31"), "30-Year Real": pd.Timestamp("2004-12-31"),
}
_GENERAL_DEBT = "General government debt (BIS, quarterly)"
BR_SERIES_EARLIEST = {
    _GENERAL_DEBT: pd.Timestamp("1998-03-31"),
    "TTM Nominal GDP (IMF, the central bank's months to 1996)": pd.Timestamp("1995-12-31"),
    "Interest accrued (IMF, quarterly)": pd.Timestamp("2010-12-31"),
}
BR_BANKS_DEBT_EARLIEST = {"General government debt (Central Bank of Brazil, monthly)": pd.Timestamp("2006-12-31")}
# The last day of the central bank's months of GDP drawn: the IMF's four quarters begin with the next month's end.
BANKS_GDP_TO = pd.Timestamp("1996-11-30")


def series_earliest(config: PlotConfig) -> dict[str, pd.Timestamp]:
    """Return the first observation of Brazil's inputs, by name, for the coverage warning: the chosen yields it has, then the rest."""
    yields = {
        f"{column} Yield (Brazil's Treasury)": BR_YIELD_EARLIEST[column]
        for column in config.fetched_yield_columns if column in BR_YIELD_EARLIEST
    }
    chosen = nation_by_key("br").view("debt_aggregates", config.debt_aggregates)
    rest = {name: day for name, day in BR_SERIES_EARLIEST.items() if "gross" in chosen or name != _GENERAL_DEBT}
    return {**yields, **rest, **(BR_BANKS_DEBT_EARLIEST if "bcb" in chosen else {})}


# ---------------------------------------------------------------------------
# The sources named, as their licence asks
# ---------------------------------------------------------------------------


def _name_the_treasury() -> None:
    """Name Brazil's Treasury and its licence in the message log, once a drawing."""
    warn_once(f"  Note: Brazil's bond yields are from {BR_TREASURY_NAMED}.")


def _name_the_bank() -> None:
    """The same of its central bank and the licence of its rates."""
    warn_once(f"  Note: Brazil's policy, overnight and home loan rates are from {BR_BANK_NAMED}.")


# ---------------------------------------------------------------------------
# The yields and the rates
# ---------------------------------------------------------------------------


@downloads_of("Brazil's Treasury bond yields, baked")
def fetch_yields(config: PlotConfig) -> pd.DataFrame:
    """Return Brazil's chosen yields, daily, date-indexed and trimmed to the window (``tesouro_data.treasury_yield``).

    A day a term lacks, no bond being near enough to it, is not carried over:
    the line runs across a few days, and breaks over more
    (``config.DAILY_YIELD_GAP``), so ``attrs[YIELD_HISTORY_ATTR]`` names no
    month and ``attrs[MONTHS_BROKEN_ATTR]`` is set. A term with nothing to
    be had is left out, with a warning.
    """
    absent = [column for column in config.yield_columns if column not in TERMS]
    if absent and len(absent) < len(config.yield_columns):  # none left: plotting._warn_no_yields
        print(f"  Note: no Brazilian {', '.join(absent)} yield; the Brazilian chart is drawn without it.")
    columns: dict[str, pd.Series] = {}
    for column in config.fetched_yield_columns:
        if column not in TERMS:
            continue
        try:
            columns[column] = treasury_yield(column)
        except Exception as exc:
            print(f"  Warning: Brazil's Treasury's rates of the Brazilian {column} yield unavailable ({exc}); not drawn.")
    if not columns:
        return pd.DataFrame()
    _name_the_treasury()
    frame = pd.concat(columns, axis=1).sort_index().rename_axis(DATE_COLUMN).loc[config.start : config.end]
    frame.attrs[YIELD_HISTORY_ATTR] = {}
    frame.attrs[MONTHS_BROKEN_ATTR] = True
    return frame


def _bank_rate(code: str, recent: pd.DateOffset) -> pd.Series:
    """One of the central bank's rates, in percent, from 1995, the bank named."""
    values = sgs_series(code, recent).loc[BRAZIL_FROM:]
    _name_the_bank()
    return values


def policy_rates() -> pd.Series:
    """Return the central bank's target for the Selic rate, daily from 1999-03-05, weekends among them, to today."""
    return _bank_rate(TARGET_RATE, RECENT_PART_UNREVISED)


def overnight_rates() -> pd.Series:
    """Return the Selic rate, daily from 1995-01-02."""
    return _bank_rate(SELIC_RATE, RECENT_PART_UNREVISED)


def home_loan_rates() -> pd.Series:
    """Return the mean rate of new loans to persons for housing, monthly from 2011-03, each month dated by its first day."""
    return _bank_rate(HOME_LOAN_RATE, RECENT_PART_REVISED)


@downloads_of("IMF consumer prices")
def fetch_consumer_prices() -> pd.Series:
    """Return Brazil's consumer price index (December 1993 = 100), monthly from 1994-12, not seasonally adjusted: the IMF's bake and recent part (revised: 24 months)."""
    return imf_consumer_prices(BR_CPI_KEY).loc[PRICES_FROM:]


# ---------------------------------------------------------------------------
# Debt, GDP, interest, the levels, the balance of payments and the population
# ---------------------------------------------------------------------------


def _at_month_ends(months: pd.Series) -> pd.Series:
    """``months``, each dated by its first day, dated by its last."""
    return months.set_axis(pd.DatetimeIndex(months.index + pd.offsets.MonthEnd(0), name=DATE_COLUMN))


def banks_debt() -> pd.Series:
    """Return general government's debt by the central bank's method, in reais, at each month's end from 2006-12."""
    values = _at_month_ends(sgs_series(BANKS_DEBT, RECENT_PART_REVISED) * _MILLION)
    warn_once(f"  Note: Brazil's debt by its central bank's measure is from {BR_BANK_NAMED_ALONE}.")
    return values


@downloads_of("FRED and Central Bank of Brazil debt")
def fetch_debt(config: PlotConfig) -> pd.DataFrame | None:
    """Return the chosen debts (``--aggregate:LIST``), in reais: "gross", the default, general government's as the BIS gives it (on FRED), at each quarter's end from 1998-Q1, and "bcb" the same by the central bank's method (``banks_debt``); one whose series is not to be had is left out, with a warning."""
    if not config.include_debt:
        return None
    chosen = nation_by_key("br").view("debt_aggregates", config.debt_aggregates)
    parts: list[pd.Series] = []
    for item, column, read, source in (
        ("gross", BR_DEBT_COLUMN, lambda: fred_quarter_ends(BR_DEBT_SERIES, _BILLION), f"FRED {BR_DEBT_SERIES} (Brazilian general government debt)"),
        ("bcb", BR_BANK_DEBT_COLUMN, banks_debt, f"Central Bank of Brazil {BANKS_DEBT} (Brazilian general government debt)"),
    ):
        if item not in chosen:
            continue
        try:
            parts.append(read().rename(column))
        except Exception as exc:
            print(f"  Warning: {source} unavailable ({exc}); not drawn.")
    return pd.concat(parts, axis=1).sort_index() if parts else None


def _gdp_before(first: pd.Timestamp) -> pd.Series | None:
    """Twelve months' sums of the central bank's GDP from 1995-12, in reais, at each month's end before ``first``, from their bake alone; None if they are not baked."""
    months = read_series(BCB_BAKED_SOURCE, GDP_MONTHS)
    if months is None:
        return None
    sums = (months.dropna().loc[BRAZIL_FROM:] * _MILLION).asfreq("MS").rolling(12, min_periods=12).sum().dropna()
    sums = _at_month_ends(sums)
    return sums.loc[sums.index < first]


@downloads_of("IMF GDP")
def fetch_gdp(config: PlotConfig) -> pd.DataFrame | None:
    """Return trailing-twelve-month nominal GDP, in reais: four quarters' sums of the IMF's, dated by the last one's end, from 1996-Q4, and before them the central bank's months (``_gdp_before``); None, with a warning, without the IMF's."""
    if not config.needs_gdp:
        return None
    try:
        quarters = imf_frame(IMF_QUARTERLY_ACCOUNTS_FLOW, [BR_GDP_KEY])[BR_GDP_KEY].dropna()
    except Exception as exc:
        print(f"  Warning: IMF {BR_GDP_KEY} (Brazilian GDP) unavailable ({exc}); not drawn.")
        return None
    sums = quarters.rolling(4, min_periods=4).sum().dropna()
    older = _gdp_before(sums.index[0])
    if older is not None:
        sums = pd.concat([older, sums])
        if config.start <= BANKS_GDP_TO:
            warn_once(f"  Note: Brazil's GDP to {BANKS_GDP_TO:%Y-%m} is from {BR_BANK_NAMED_ALONE}.")
    return sums.rename(GDP_COLUMN).rename_axis(DATE_COLUMN).to_frame()


def _over_four_quarters(quarters: pd.Series) -> pd.Series:
    """The sum of each four quarters, at the last one's end."""
    return quarters.rolling(4, min_periods=4).sum().dropna()


@downloads_of("IMF interest")
def fetch_interest(config: PlotConfig) -> pd.DataFrame | None:
    """Return general government's interest, gross and as it accrues, over each four quarters, in reais, from 2010-Q4; None, with a warning, if the IMF fails with nothing baked."""
    if not config.include_interest:
        return None
    try:
        quarters = imf_frame(IMF_FINANCE_IN_YEAR_FLOW, [BR_INTEREST_KEY])[BR_INTEREST_KEY].dropna()
    except Exception as exc:
        print(f"  Warning: IMF {BR_INTEREST_KEY} (Brazilian interest) unavailable ({exc}); not drawn.")
        return None
    return _over_four_quarters(quarters).rename(BR_INTEREST_COLUMN).to_frame()


def _debt_of(keys: tuple[str, ...]) -> pd.Series:
    """The bonds and loans owed at each quarter's end together; the federal government's and general government's are asked for in one request, so a chart of both levels makes one."""
    frame = imf_frame(IMF_FINANCE_IN_YEAR_FLOW, [*BR_GENERAL_DEBT_KEYS, *BR_FEDERAL_DEBT_KEYS])
    return frame[list(keys)].dropna().sum(axis=1)


def _federal_debt() -> pd.Series:
    """The federal government's debt at each quarter's end, in reais, from 2006-Q1."""
    return _debt_of(BR_FEDERAL_DEBT_KEYS)


def _states_debt() -> pd.Series:
    """The states' and municipalities' debt to others than the federal government, in reais, from 2010-Q1: general government's less the federal government's."""
    return (_debt_of(BR_GENERAL_DEBT_KEYS) - _debt_of(BR_FEDERAL_DEBT_KEYS)).dropna()


def _federal_interest() -> pd.Series:
    """The federal government's interest over each twelve months, in reais, at the last one's end, from 2006-12."""
    months = imf_frame(IMF_FINANCE_IN_YEAR_FLOW, [BR_FEDERAL_INTEREST_KEY])[BR_FEDERAL_INTEREST_KEY].dropna()
    return months.asfreq("ME").rolling(12, min_periods=12).sum().dropna()


def _states_interest() -> pd.Series:
    """The states' and municipalities' interest to others over each four quarters, in reais, from 2010-Q4: general government's less the federal government's."""
    frame = imf_frame(IMF_FINANCE_IN_YEAR_FLOW, [BR_INTEREST_KEY, BR_FEDERAL_INTEREST_QUARTERS_KEY]).dropna()
    return _over_four_quarters(frame[BR_INTEREST_KEY] - frame[BR_FEDERAL_INTEREST_QUARTERS_KEY])


@downloads_of("IMF debt and interest by level of government")
def fetch_components(config: PlotConfig) -> pd.DataFrame | None:
    """Return debt and interest by level of government (--debt:LETTERS): the federal government's ("f"), and the states' and municipalities' together ("p"); a level whose series is not to be had is left out, with a warning."""
    readers = {
        ("debt", "f"): _federal_debt, ("debt", "p"): _states_debt,
        ("interest", "f"): _federal_interest, ("interest", "p"): _states_interest,
    }
    levels = nation_by_key("br").view("components", config.components)
    columns: list[pd.Series] = []
    for letter in COMPONENT_LETTERS:
        for kind, include in (("debt", config.include_debt), ("interest", config.include_interest)):
            if letter not in levels or not include or (kind, letter) not in readers:
                continue
            try:
                columns.append(readers[kind, letter]().rename(component_column(kind, letter)))
            except Exception as exc:
                print(f"  Warning: the IMF's figures of Brazil's {kind} (level {letter}) unavailable ({exc}); not drawn.")
    return pd.concat(columns, axis=1).sort_index() if columns else None


def reais_per_dollar() -> pd.Series:
    """Return the mean of each quarter's daily rates of the real, reais per U.S. dollar, dated by its last day (``fx``), from 1995-Q1."""
    return units_per_usd_history("BRL").resample("QE").mean().dropna()


def payments_quarters(item: str) -> tuple[pd.Series, pd.Series]:
    """Brazil's credits and debits of pair ``item``, each a quarter's flow in reais at the quarter's mean of the daily rate, dated by its last day (the IMF's items added up); a quarter lacking any item, or a rate, is left out."""
    return imf_payments_quarters(BR_PAYMENTS_COUNTRY, item, reais_per_dollar())


@downloads_of("FRED population")
def fetch_population() -> pd.Series | None:
    """Return Brazil's population for -p: the World Bank's midyear estimates (FRED), each year dated by its middle; None, with a warning, if FRED fails with nothing baked."""
    try:
        return fred_midyear_population(BR_POPULATION_SERIES)
    except Exception as exc:
        print(f"  Warning: FRED {BR_POPULATION_SERIES} (Brazilian population) unavailable ({exc}); not drawn.")
        return None
