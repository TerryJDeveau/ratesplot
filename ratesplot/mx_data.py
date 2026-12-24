"""Mexico (batch 14.3): its readers. Banco de México's data service (``banxico_data``), FRED's, the IMF's and the World Bank's series, amounts in present pesos.

The sources, surveyed 2026-12-24 (``G:\\Research\\Claude\\ratesplot_s143_mexico``:
``survey.md``). Everything of Banco de México's comes by its token, or from
the daily bake without one (``banxico_data.sie_series``).

* Yields (``fetch_yields``), daily from 2003-05-16 (the 20-year from
  2003-10-30, the 30-year 2006-10-26, the 2-year 2022-10-13). The Treasury
  bills' (Cetes, 28, 91, 182 and 364 days, and 2 years) as Banco de México
  publishes them, simple yields on a year of 360 days. ⚑ **Of the fixed-rate
  bonds (Mbonos) and the real ones (Udibonos) it publishes a price, not a
  yield**: days left, clean price and coupon of the newest bond of each
  term, from which the yield is worked out here (``worked_out_yield``). At
  the auctions, whose yields are published, it is within 0.02 point on
  average for the 10-, 20- and 30-year (0.05 for the 3-year, whose auctions
  were often of another bond). The bond behind a term changes (17 times in
  the 10-year, by 0.10 point on average), and has 7.6 to 10.9 years left in
  the "10-year". A day's price that is plainly wrong is left out by the bake
  (``wrong_price_days``).
* Before 2003-05-16 the auctions' monthly means, as published, drawn as
  steps that break where a month had no auction: the bills' from 1978 to
  1990, the 3-year's from 2000-01, 5-year's 2000-05 and 10-year's 2001-07.
* The target rate (``policy_rates``): Banco de México's, daily from
  2008-01-21. ⚠ What the BIS publishes as Mexico's policy rate before that
  day is a market rate, the bank funding rate; Banco de México had none
  then, steering by an amount of reserves held short. So it is drawn as the
  overnight rate it is.
* The overnight rate (``overnight_rates``): the funding rate between banks
  from 1998-11-03, then the overnight TIIE, on loans against government
  paper, from 2006-01-02. ⚠ FRED's "Call Money/Interbank Rate" of Mexico
  (``IRSTCI01MXM156N``) is the banks' average cost of deposits, not read.
* The mortgage rate (``mortgage_rates``): monthly from 2004-12, the simple
  mean of the rates lenders **offer** on a loan of 15 years at a fixed rate,
  not of loans made.
* Consumer prices (``fetch_consumer_prices``): the statistics institute's
  (INEGI) index as Banco de México republishes it, the second half of July
  2018 = 100, monthly from 1969-01, not seasonally adjusted; before it the
  IMF's from 1957-01, the same index on another base, scaled to it.
* The debt (``fetch_debt``): general government's gross debt at nominal
  value, federal, states' and municipalities', the World Bank's (Quarterly
  Public Sector Debt), from 2008-Q1, from its bake alone; before it the
  federal government's alone from 1990-Q4, the BIS's on FRED, a curve of its
  own name. ⚠ The BIS and FRED call that one "general government": it is the
  federal government's, equal to the World Bank's central government in all
  74 quarters both have. ⚠ What the IMF calls Mexico's general government
  takes in Pemex, the electricity company and the development banks and
  leaves the states out: not read.
* The public sector's debt beside it, when chosen (``--aggregate:public``;
  Terry, 2026-12-24, decision 274: "General + public sector"): the World
  Bank's too, from 2008-Q1, gross. It is general government's and that of the
  nonfinancial public corporations, Pemex and the electricity company, and
  some 0.6 trillion pesos more in 2026, by its size the development banks'
  (the World Bank names no part of it). 1.10 to 1.32 times general
  government's, so the two are never joined.
* Interest (``fetch_interest``): the federal government's financing cost,
  interest, fees and the support of savers and debtors, twelve months summed
  at each month's end, from 1977-12. ⚠ Banco de México gives each month the
  sum since January (``of_the_month``). The states' and municipalities' add 5
  to 11 % (6.9 % in 2024) and are published once a year, so it is named federal.
* Levels of government (``fetch_components``): federal, the two above; states
  and municipalities together, their debt the World Bank's from 2008-Q1 and
  their interest the IMF's, yearly from 2008. ⚠ The World Bank labels that
  debt "Budgetary Central Gov.": it is general government's less central
  government's to the peso in all 74 quarters (``tools/check_sources.py``
  asserts it).
* GDP (``fetch_gdp``): four quarters' sums of the IMF's, not seasonally
  adjusted, from 1993-Q4, its yearly figures from 1950 before them. ⚠ Banco
  de México's copy of the quarters (``SR17645``) is at yearly rates.
* The balance of payments (``payments_quarters``): the IMF's (BPM6),
  quarterly from 1979-Q1, in U.S. dollars; into pesos at each quarter's mean
  of the daily rate (``fx``), Banco de México's before 1993-11. ⚠ From 1982-08
  to 1991-11 Mexico had several rates at once; this is the free one.
* Population (``fetch_population``): the World Bank's midyear estimates on
  FRED, yearly from 1960, each year dated by its middle.

No quote during the day.
"""
from __future__ import annotations

import contextlib
from collections.abc import Iterator, Mapping
from functools import partial

import numpy as np
import pandas as pd

from .banxico_data import SIE_BAKED_SOURCE, asked_together, sie_series
from .baked import read_series
from .config import (
    COMPONENT_LETTERS,
    DATE_COLUMN,
    GDP_COLUMN,
    LESS_LATER_TERMS,
    MX_DEBT_COLUMN,
    MX_FEDERAL_DEBT_COLUMN,
    MX_INTEREST_COLUMN,
    MX_PUBLIC_DEBT_COLUMN,
    PlotConfig,
    component_column,
    nation_by_key,
)
from .de_data import MONTHS_BROKEN_ATTR, YIELD_HISTORY_ATTR
from .fx import units_per_usd_history
from .http import downloads_of
from .imf_data import (
    IMF_BAKED_SOURCE,
    IMF_BOP_FLOW,
    IMF_DEBT_DATABASE_FLOW,
    IMF_OPERATIONS_FLOW,
    IMF_QUARTERLY_ACCOUNTS_FLOW,
    imf_frame,
    imf_payments_keys,
    imf_payments_quarters,
)
from .us_data import FRED_BAKED_SOURCE, fred_midyear_population, fred_quarter_ends

# ---------------------------------------------------------------------------
# The series read, by source
# ---------------------------------------------------------------------------

# Banco de México's, by their ids. The bills' yields, daily, by chart column (28, 91, 182 and 364 days, and 2 years).
BILL_YIELDS = {"1-Month": "SF45470", "3-Month": "SF45471", "6-Month": "SF45472", "1-Year": "SF45473", "2-Year": "SF349889"}
# The bonds behind each term, daily: the newest one's days left, clean price and coupon. The 7-year, ended 2007-01, is left out.
BONDS = {
    "3-Year": ("SF45427", "SF45448", "SF45475"),
    "5-Year": ("SF45428", "SF45450", "SF45476"),
    "10-Year": ("SF45430", "SF45454", "SF45478"),
    "20-Year": ("SF45431", "SF45456", "SF45479"),
    "30-Year": ("SF60720", "SF60721", "SF60723"),
}
# The real bonds the same way, their prices in pesos, and the peso value of the unit they are paid in (the UDI), daily.
REAL_BONDS = {
    "10-Year Real": ("SF45432", "SF45458", "SF45480"),
    "20-Year Real": ("SF50761", "SF50765", "SF50763"),
    "30-Year Real": ("SF50762", "SF50767", "SF50764"),
}
UDI = "SP68257"
# The auctions' monthly means, for the months before the daily values, from their bake alone.
MONTHLY_YIELDS = {
    "1-Month": "SF282", "3-Month": "SF3338", "6-Month": "SF3270", "1-Year": "SF3367",
    "3-Year": "SF17990", "5-Year": "SF18608", "10-Year": "SF30057",
}
TARGET_RATE = "SF61745"
FUNDING_RATE = "SF331451"  # the overnight TIIE funding rate
OLDER_FUNDING_RATE = "SF43773"  # the bank funding rate, before it, from its bake alone
MORTGAGE_RATE = "SF43426"
CONSUMER_PRICES = "SP1"
FEDERAL_INTEREST = "SG72"  # millions of pesos, the sum since January
OLDER_PESOS_PER_DOLLAR = "SF63528"  # read by ``fx``, before FRED's


def yield_code(column: str) -> str:
    """The baked file of a yield worked out: "10-Year" -> "YIELD.10Y", "10-Year Real" -> "YIELD.R10"."""
    years = column.split("-")[0]
    return f"YIELD.R{years}" if column in REAL_BONDS else f"YIELD.{years}Y"


# Every file of ``ratesplot/data/banxico/``: its code, and the ids it is made from (itself, or a yield's three and the UDI).
MX_SIE_READ: dict[str, tuple[str, ...]] = {
    **{yield_code(column): ids for column, ids in BONDS.items()},
    **{yield_code(column): (*ids, UDI) for column, ids in REAL_BONDS.items()},
    **{code: (code,) for code in (
        *BILL_YIELDS.values(), *MONTHLY_YIELDS.values(), TARGET_RATE, FUNDING_RATE, OLDER_FUNDING_RATE, MORTGAGE_RATE, CONSUMER_PRICES,
        FEDERAL_INTEREST, OLDER_PESOS_PER_DOLLAR)},
}

# How long after a series' last date the daily job can have baked another, for a copy without a token
# (``banxico_data.sie_series``): a daily one's; prices, dated by the month's first day and out about the 9th of the next
# month; the mortgage rate and the interest, some two months after the month begins.
_DAILY_AFTER = pd.DateOffset(days=2)
_PRICES_AFTER = pd.DateOffset(months=2, days=8)
_MONTHLY_AFTER = pd.DateOffset(months=3)

# FRED's: the federal government's debt (the BIS's, billions of pesos); the population (persons, yearly).
MX_FEDERAL_DEBT_SERIES = "QMXGANXDCA"
MX_POPULATION_SERIES = "POPTOTMXA647NWDB"
MX_FRED_SERIES = (MX_FEDERAL_DEBT_SERIES, MX_POPULATION_SERIES)
_BILLION = 1e9
_MILLION = 1e6

# The World Bank's (``ratesplot/data/qpsd/``; ``qpsd_data`` reads them for the bake alone), gross, nominal, pesos: general
# government's, the public sector's, and the states' and municipalities', whose code is of "budgetary central government" (the module's words above).
MX_QPSD_SOURCE = "qpsd"
MX_GENERAL_DEBT = "MEX.DP.DOD.DECT.CR.GG"
MX_STATES_DEBT = "MEX.DP.DOD.DECT.CR.BC"
MX_PUBLIC_DEBT = "MEX.DP.DOD.DECT.CR.PS"  # the public sector's
MX_CENTRAL_DEBT = "MEX.DP.DOD.DECT.CR.CG"  # for ``tools/check_sources.py`` alone, not baked

# The IMF's (``imf_data``): consumer prices before Banco de México's, from their bake alone; GDP by the quarter and by the
# year; the states' and the municipalities' interest, yearly; the balance of payments.
MX_CPI_KEY = "MEX.CPI._T.SRP_IX.M"
MX_GDP_KEY = "MEX.B1GQ.V.NSA.XDC.Q"
MX_YEARLY_GDP_KEY = "MEX.B1GQ_V_XDC.A"
MX_STATES_INTEREST_KEYS = ("MEX.S1312MIXED.G2M.G24_T.XDC.A", "MEX.S1313MIXED.G2M.G24_T.XDC.A")
MX_PAYMENTS_COUNTRY = "MEX"
MX_PAYMENTS_EARLIEST = pd.Timestamp("1979-01-01")
# Every series of the IMF's read but consumer prices, by dataflow, the keys one request asks (for the bake).
MX_IMF_READ: dict[str, tuple[str, ...]] = {
    IMF_QUARTERLY_ACCOUNTS_FLOW: (MX_GDP_KEY,), IMF_DEBT_DATABASE_FLOW: (MX_YEARLY_GDP_KEY,),
    IMF_BOP_FLOW: imf_payments_keys(MX_PAYMENTS_COUNTRY), IMF_OPERATIONS_FLOW: MX_STATES_INTEREST_KEYS,
}
# The states' and municipalities' interest is drawn from here, the first year the two are given together with the debt's.
MX_STATES_INTEREST_FROM = pd.Timestamp("2008-12-31")

# The first observation of each input, for the coverage warning: the yields by column, then the rest.
MX_YIELD_EARLIEST = {
    "1-Month": pd.Timestamp("1982-09-01"), "3-Month": pd.Timestamp("1978-01-01"), "6-Month": pd.Timestamp("1984-09-01"),
    "1-Year": pd.Timestamp("1990-11-01"), "2-Year": pd.Timestamp("2022-10-13"), "3-Year": pd.Timestamp("2000-01-01"),
    "5-Year": pd.Timestamp("2000-05-01"), "10-Year": pd.Timestamp("2001-07-01"), "20-Year": pd.Timestamp("2003-10-30"),
    "30-Year": pd.Timestamp("2006-10-26"), "10-Year Real": pd.Timestamp("2003-05-16"), "20-Year Real": pd.Timestamp("2005-12-29"),
    "30-Year Real": pd.Timestamp("2005-12-29"),
}
MX_SERIES_EARLIEST = {
    "Federal debt (BIS, before general government's of 2008)": pd.Timestamp("1990-12-31"),
    "TTM Nominal GDP (IMF, annual before 1993)": pd.Timestamp("1950-12-31"),
    "Federal interest (Banco de México)": pd.Timestamp("1977-12-31"),
}
MX_PUBLIC_DEBT_EARLIEST = {"Public sector debt (World Bank)": pd.Timestamp("2008-03-31")}


def series_earliest(config: PlotConfig) -> dict[str, pd.Timestamp]:
    """Return the first observation of Mexico's inputs, by name, for the coverage warning: the chosen yields it has, then the rest."""
    yields = {
        f"{column} Yield (Banco de México)": MX_YIELD_EARLIEST[column]
        for column in config.fetched_yield_columns if column in MX_YIELD_EARLIEST
    }
    chosen = nation_by_key("mx").view("debt_aggregates", config.debt_aggregates)
    rest = {name: day for name, day in MX_SERIES_EARLIEST.items() if "gross" in chosen or not name.startswith("Federal debt")}
    return {**yields, **rest, **(MX_PUBLIC_DEBT_EARLIEST if "public" in chosen else {})}


# ---------------------------------------------------------------------------
# The yields: worked out, and a wrong price
# ---------------------------------------------------------------------------

# A Mexican government bond's coupon is paid every 182 days, 182/360 of its yearly rate, and its yield compounded as often.
_COUPON_DAYS = 182
_YEAR_DAYS = 360
# The yields looked between, in percent, and the halvings of that span: to within 1e-16 of it.
_LEAST_YIELD, _MOST_YIELD, _HALVINGS = -5.0, 60.0, 60
YIELD_DECIMALS = 4


def clean_price(rate: np.ndarray, days: np.ndarray, coupon: np.ndarray) -> np.ndarray:
    """The price of a bond without its accrued interest, per 100 of face value, at yield ``rate`` (%) with ``days`` left and ``coupon`` (%): each coupon still to come and the face value at the end, discounted by the yield of a 182-day period, less the interest accrued of the coupon now running."""
    coupons = np.ceil(days / _COUPON_DAYS)
    elapsed = (_COUPON_DAYS * coupons - days) / _COUPON_DAYS  # of the period now running, a share
    paid = coupon * _COUPON_DAYS / _YEAR_DAYS
    period = rate / 100 * _COUPON_DAYS / _YEAR_DAYS
    last = (1 + period) ** -(coupons - 1)
    flat = np.abs(period) < 1e-12
    later = np.where(flat, coupons - 1, (1 - last) / np.where(flat, 1.0, period))  # the coupons after the next, at the next
    return (paid + paid * later + 100 * last) / (1 + period) ** (1 - elapsed) - paid * elapsed


def worked_out_yield(days: pd.Series, clean: pd.Series, coupon: pd.Series, unit: pd.Series | None = None) -> pd.Series:
    """The yield to maturity, in percent, on each day all three have a figure: the one at which ``clean_price`` is the price published, by halving, to ``YIELD_DECIMALS``. A real bond's price is taken over ``unit``, the UDI of the day."""
    frame = pd.concat({"days": days, "clean": clean, "coupon": coupon} | ({} if unit is None else {"unit": unit}), axis=1).dropna()
    price = (frame["clean"] / frame["unit"] if unit is not None else frame["clean"]).to_numpy()
    left, rate = frame["days"].to_numpy(), frame["coupon"].to_numpy()
    low, high = np.full(len(frame), _LEAST_YIELD), np.full(len(frame), _MOST_YIELD)
    for _ in range(_HALVINGS):
        middle = (low + high) / 2
        dear = clean_price(middle, left, rate) > price  # dearer than published: the yield is higher
        low, high = np.where(dear, middle, low), np.where(dear, high, middle)
    return pd.Series(((low + high) / 2).round(YIELD_DECIMALS), index=frame.index.rename(DATE_COLUMN), dtype=float)


def bond_yield(column: str, answers: Mapping[str, pd.Series]) -> pd.Series:
    """Term ``column``'s yield worked out from the series of the service that hold its bond (``BONDS``, ``REAL_BONDS``)."""
    if column in REAL_BONDS:
        return worked_out_yield(*(answers[code] for code in REAL_BONDS[column]), unit=answers[UDI])
    return worked_out_yield(*(answers[code] for code in BONDS[column]))


# A price is taken as wrong where its yield stands this far, in points, from both the day before's and the day after's, on
# the same side, on a day another of the fixed-rate bonds' yields stood off its own neighbours by less than the second.
WRONG_BY = 0.25
OTHERS_STILL = 0.05


def _off_both_neighbours(values: pd.Series) -> pd.Series:
    """How far each value stands from both its neighbours on the same side, the nearer's, with its sign; 0 between them, and at either end, which has one neighbour."""
    before, after = values - values.shift(1), values - values.shift(-1)
    same_side = np.sign(before) == np.sign(after)
    return pd.Series(np.where(same_side, np.sign(before) * np.minimum(before.abs(), after.abs()), 0.0), index=values.index)


def wrong_price_days(yields: Mapping[str, pd.Series]) -> dict[str, list[pd.Timestamp]]:
    """The days of each fixed-rate bond's yield (by chart column) whose price is taken as wrong, for the bake to leave out (``WRONG_BY``, ``OTHERS_STILL``).

    Banco de México's prices are means of its price vendors', and a few are
    plainly wrong: the 3-year yields 9.13 % on 2008-12-24 between 7.57 and
    7.57 %, while the 30-year hardly moved. A day the whole market moved and
    came back (2006-07-05, 2008-10-24, 2020-03-20: every term) is kept.
    Neither of a series' two ends can be judged. The bills and the real bonds
    are not judged: a bill's is a published yield, and the real bonds are too few.
    """
    off = {column: _off_both_neighbours(values.dropna()) for column, values in yields.items()}
    found: dict[str, list[pd.Timestamp]] = {}
    for column, own in off.items():
        others = pd.concat([values for other, values in off.items() if other != column], axis=1).reindex(own.index)
        still = others.mul(np.sign(own), axis=0).lt(OTHERS_STILL).any(axis=1)
        found[column] = list(own.index[(own.abs() >= WRONG_BY) & still])
    return found


def _since_the_bake(code: str, column: str, answers: Mapping[str, pd.Series]) -> pd.Series:
    """A yield worked out from an answer, without the days up to the bake's last that the bake has not: those it left out (``wrong_price_days``)."""
    values, baked = bond_yield(column, answers), read_series(SIE_BAKED_SOURCE, code)
    if baked is None or baked.empty:
        return values
    return values.loc[(values.index > baked.index[-1]) | values.index.isin(baked.index)]


def _daily_yield(column: str) -> pd.Series:
    """One term's daily yields: a bill's as published, a figure of zero left out (four in the 364-day's, 2014-12), or a bond's worked out."""
    if column in BILL_YIELDS:
        values = sie_series(BILL_YIELDS[column], (BILL_YIELDS[column],), newer_after=_DAILY_AFTER)
        return values.loc[values != 0]
    code = yield_code(column)
    return sie_series(code, MX_SIE_READ[code], partial(_since_the_bake, code, column), newer_after=_DAILY_AFTER)


@downloads_of("Banco de México government bond yields")
def fetch_yields(config: PlotConfig) -> pd.DataFrame:
    """Return Mexico's chosen yields, date-indexed and trimmed to the window: each term's daily values, and before them the auctions' monthly means, a month dated by its first day.

    ``attrs[YIELD_HISTORY_ATTR]`` gives each column's last month, so that all
    to there is drawn as steps, and ``attrs[MONTHS_BROKEN_ATTR]`` has a month
    without an auction break them (``plotting.add_stepped_yield_lines``). A
    day a term lacks is not carried over: the line runs across a few days,
    and breaks over more (``config.DAILY_YIELD_GAP``). A term with nothing to
    be had is left out, with a warning.
    """
    known = {*BILL_YIELDS, *BONDS, *REAL_BONDS}
    absent = [column for column in config.yield_columns if column not in known]
    if absent and len(absent) < len(config.yield_columns):  # none left: plotting._warn_no_yields
        print(f"  Note: no Mexican {', '.join(absent)} yield; the Mexican chart is drawn without it.")
    columns: dict[str, pd.Series] = {}
    history_through: dict[str, pd.Timestamp] = {}
    for column in config.fetched_yield_columns:
        if column not in known:
            continue
        monthly = read_series(SIE_BAKED_SOURCE, MONTHLY_YIELDS[column]) if column in MONTHLY_YIELDS else None
        try:
            daily = _daily_yield(column)
        except Exception as exc:
            print(f"  Warning: Banco de México's prices of the Mexican {column} yield unavailable ({exc}); "
                  + ("not drawn." if monthly is None else "drawn from the auctions' monthly means alone."))
            daily = None
        if monthly is not None:
            monthly = monthly.dropna()
            if daily is not None:
                monthly = monthly.loc[monthly.index < daily.index[0]]
        parts = [part for part in (monthly, daily) if part is not None and not part.empty]
        if not parts:
            continue
        columns[column] = pd.concat(parts)
        if monthly is not None and not monthly.empty:
            history_through[column] = monthly.index[-1]
    if not columns:
        return pd.DataFrame()
    frame = pd.concat(columns, axis=1).sort_index().rename_axis(DATE_COLUMN).loc[config.start : config.end]
    frame.attrs[YIELD_HISTORY_ATTR] = history_through
    frame.attrs[MONTHS_BROKEN_ATTR] = True
    return frame


# ---------------------------------------------------------------------------
# The rates and consumer prices
# ---------------------------------------------------------------------------


def policy_rates() -> pd.Series:
    """Return Banco de México's target for the overnight rate, daily from 2008-01-21, weekends among them."""
    return sie_series(TARGET_RATE, (TARGET_RATE,), newer_after=_DAILY_AFTER)


def overnight_rates() -> tuple[pd.Series, pd.Series]:
    """Return the bank funding rate, daily from 1998-11-03, before the overnight TIIE funding rate, daily from 2006-01-02, and that; the first from its bake alone, empty where it is not baked."""
    funding = sie_series(FUNDING_RATE, (FUNDING_RATE,), newer_after=_DAILY_AFTER)
    older = read_series(SIE_BAKED_SOURCE, OLDER_FUNDING_RATE)
    older = funding.iloc[:0] if older is None else older.dropna()
    return older.loc[older.index < funding.index[0]], funding


def mortgage_rates() -> pd.Series:
    """Return the mean rate offered on a 15-year fixed-rate mortgage, monthly from 2004-12, each month dated by its first day."""
    return sie_series(MORTGAGE_RATE, (MORTGAGE_RATE,), newer_after=_MONTHLY_AFTER)


@downloads_of("Banco de México consumer prices")
def fetch_consumer_prices() -> pd.Series:
    """Return Mexico's consumer price index (the second half of July 2018 = 100), monthly from 1957-01, not seasonally adjusted: Banco de México's from 1969-01, and before it the IMF's as baked, the same index on another base, scaled to it in that month."""
    values = sie_series(CONSUMER_PRICES, (CONSUMER_PRICES,), newer_after=_PRICES_AFTER)
    older = read_series(IMF_BAKED_SOURCE, MX_CPI_KEY)
    first = values.index[0]
    if older is None or first not in older.dropna().index:
        return values
    older = older.dropna()
    return pd.concat([older.loc[older.index < first] * (values[first] / older[first]), values]).rename(CONSUMER_PRICES).rename_axis(DATE_COLUMN)


# ---------------------------------------------------------------------------
# Debt, GDP, interest, the levels, the balance of payments and the population
# ---------------------------------------------------------------------------


def _world_bank(code: str) -> pd.Series:
    """One of the World Bank's debts of Mexico as baked, at each quarter's end; raises if it is not (no drawing asks the World Bank)."""
    values = read_series(MX_QPSD_SOURCE, code)
    if values is None or values.dropna().empty:
        raise ValueError("not in the program's history, and no drawing asks the World Bank for it")
    return values.dropna()


def _federal_debt_baked() -> pd.Series:
    """The federal government's debt at each quarter's end, in pesos, from its bake alone: its quarters before 2008 are all that is drawn beside general government's."""
    values = read_series(FRED_BAKED_SOURCE, MX_FEDERAL_DEBT_SERIES)
    if values is None or values.dropna().empty:
        return fred_quarter_ends(MX_FEDERAL_DEBT_SERIES, _BILLION)
    values = values.dropna() * _BILLION
    return values.set_axis(pd.DatetimeIndex(values.index + pd.offsets.QuarterEnd(0), name=DATE_COLUMN))


@downloads_of("FRED and World Bank debt, baked")
def fetch_debt(config: PlotConfig) -> pd.DataFrame | None:
    """Return the chosen aggregate debts (``--aggregate:LIST``), in pesos, at each quarter's end; one whose series is not to be had is left out, with a warning.

    "gross", the default: general government's (``MX_DEBT_COLUMN``) from
    2008-Q1, and the federal government's alone (``MX_FEDERAL_DEBT_COLUMN``)
    from 1990-Q4 to the first of those, whose own figure it keeps so that the
    line runs up to it. "public": the public sector's
    (``MX_PUBLIC_DEBT_COLUMN``), from 2008-Q1.
    """
    if not config.include_debt:
        return None
    chosen = nation_by_key("mx").view("debt_aggregates", config.debt_aggregates)
    parts: list[pd.Series] = []
    if "gross" in chosen:
        try:
            parts.append(_world_bank(MX_GENERAL_DEBT).rename(MX_DEBT_COLUMN))
        except Exception as exc:
            print(f"  Warning: World Bank {MX_GENERAL_DEBT} (Mexican general government debt) unavailable ({exc}); the federal debt alone.")
        try:
            federal = _federal_debt_baked().rename(MX_FEDERAL_DEBT_COLUMN)
            parts.append(federal.loc[: parts[0].index[0]] if parts else federal)
        except Exception as exc:
            print(f"  Warning: FRED {MX_FEDERAL_DEBT_SERIES} (Mexican federal debt before 2008) unavailable ({exc}); not drawn.")
    if "public" in chosen:
        try:
            parts.append(_world_bank(MX_PUBLIC_DEBT).rename(MX_PUBLIC_DEBT_COLUMN))
        except Exception as exc:
            print(f"  Warning: World Bank {MX_PUBLIC_DEBT} (Mexican public sector debt) unavailable ({exc}); not drawn.")
    return pd.concat(parts, axis=1).sort_index() if parts else None


@downloads_of("IMF GDP")
def fetch_gdp(config: PlotConfig) -> pd.DataFrame | None:
    """Return trailing-twelve-month nominal GDP, in pesos: four quarters' sums of the IMF's, dated by the last one's end, from 1993-Q4, and its yearly figures before them, each at its year's last day, from 1950, as baked; None, with a warning, if the IMF fails with nothing baked."""
    if not config.needs_gdp:
        return None
    yearly = read_series(IMF_BAKED_SOURCE, MX_YEARLY_GDP_KEY)
    parts: list[pd.Series] = []
    try:
        quarters = imf_frame(IMF_QUARTERLY_ACCOUNTS_FLOW, [MX_GDP_KEY])[MX_GDP_KEY].dropna()
        parts.append(quarters.rolling(4, min_periods=4).sum().dropna())
    except Exception as exc:
        print(f"  Warning: IMF {MX_GDP_KEY} (Mexican GDP) unavailable ({exc}); " + ("not drawn." if yearly is None else "its yearly figures alone."))
    if yearly is not None:
        yearly = yearly.dropna()
        parts.insert(0, yearly.loc[yearly.index < parts[0].index[0]] if parts else yearly)
    return pd.concat(parts).rename(GDP_COLUMN).to_frame() if parts else None


def of_the_month(since_january: pd.Series) -> pd.Series:
    """Each month's own amount of a series that gives the sum since January, months dated by their first day: January's as given, any other's less the month before's; a month after a missing one is left out."""
    months = pd.DatetimeIndex(since_january.index)
    before = since_january.reindex(months - pd.DateOffset(months=1)).to_numpy()
    return pd.Series(np.where(months.month == 1, since_january.to_numpy(), since_january.to_numpy() - before), index=months).dropna()


def federal_interest() -> pd.Series:
    """Return the federal government's financing cost over each twelve months, in pesos, dated by the last month's end, from 1977-12."""
    months = of_the_month(sie_series(FEDERAL_INTEREST, (FEDERAL_INTEREST,), newer_after=_MONTHLY_AFTER)) * _MILLION
    sums = months.asfreq("MS").rolling(12, min_periods=12).sum().dropna()
    return sums.set_axis(pd.DatetimeIndex(sums.index + pd.offsets.MonthEnd(0), name=DATE_COLUMN))


@downloads_of("Banco de México federal interest")
def fetch_interest(config: PlotConfig) -> pd.DataFrame | None:
    """Return the federal government's interest over each twelve months (``federal_interest``); None, with a warning, if it is not to be had."""
    if not config.include_interest:
        return None
    try:
        return federal_interest().rename(MX_INTEREST_COLUMN).to_frame()
    except Exception as exc:
        print(f"  Warning: Banco de México {FEDERAL_INTEREST} (Mexican federal interest) unavailable ({exc}); not drawn.")
        return None


def states_interest() -> pd.Series:
    """Return the interest the states and the municipalities paid in each year, together, in pesos, at its last day, from 2008: the IMF's."""
    return imf_frame(IMF_OPERATIONS_FLOW, list(MX_STATES_INTEREST_KEYS)).dropna().sum(axis=1).loc[MX_STATES_INTEREST_FROM:]


@downloads_of("FRED, World Bank, Banco de México and IMF debt and interest by level of government")
def fetch_components(config: PlotConfig) -> pd.DataFrame | None:
    """Return debt and interest by level of government (--debt:LETTERS): the federal government's ("f"), and the states' and municipalities' together ("p"), their interest by the year; a level whose series is not to be had is left out, with a warning."""
    readers = {
        ("debt", "f"): lambda: fred_quarter_ends(MX_FEDERAL_DEBT_SERIES, _BILLION), ("debt", "p"): lambda: _world_bank(MX_STATES_DEBT),
        ("interest", "f"): federal_interest, ("interest", "p"): states_interest,
    }
    levels = nation_by_key("mx").view("components", config.components)
    columns: list[pd.Series] = []
    for letter in COMPONENT_LETTERS:
        for kind, include in (("debt", config.include_debt), ("interest", config.include_interest)):
            if letter not in levels or not include or (kind, letter) not in readers:
                continue
            try:
                columns.append(readers[kind, letter]().rename(component_column(kind, letter)))
            except Exception as exc:
                print(f"  Warning: Mexico's {kind} (level {letter}) unavailable ({exc}); not drawn.")
    return pd.concat(columns, axis=1).sort_index() if columns else None


def pesos_per_dollar() -> pd.Series:
    """Return the mean of each quarter's daily rates of the peso, pesos per U.S. dollar, dated by its last day (``fx``: Banco de México's before FRED's)."""
    return units_per_usd_history("MXN").resample("QE").mean().dropna()


def payments_quarters(item: str) -> tuple[pd.Series, pd.Series]:
    """Mexico's credits and debits of pair ``item``, each a quarter's flow in pesos at the quarter's mean of the daily rate, dated by its last day (the IMF's items added up); a quarter lacking any item is left out."""
    return imf_payments_quarters(MX_PAYMENTS_COUNTRY, item, pesos_per_dollar())


@downloads_of("FRED population")
def fetch_population() -> pd.Series | None:
    """Return Mexico's population for -p: the World Bank's midyear estimates (FRED), each year dated by its middle; None, with a warning, if FRED fails with nothing baked."""
    try:
        return fred_midyear_population(MX_POPULATION_SERIES)
    except Exception as exc:
        print(f"  Warning: FRED {MX_POPULATION_SERIES} (Mexican population) unavailable ({exc}); not drawn.")
        return None


# ---------------------------------------------------------------------------
# A chart's series of Banco de México, asked together
# ---------------------------------------------------------------------------


def chart_files(config: PlotConfig, market: PlotConfig) -> dict[str, tuple[str, ...]]:
    """The files of ``MX_SIE_READ`` whose recent part a chart of ``config`` draws from: the yields of ``market`` (``plotting.market_config``, the nominal terms of the made-up rates), the rates, the prices and the interest it has."""
    codes = [BILL_YIELDS.get(column) or yield_code(column) for column in market.fetched_yield_columns if column in MX_YIELD_EARLIEST]
    codes += [TARGET_RATE] if config.policy_rates and "target" in config.policy_terms else []
    codes += [FUNDING_RATE] if config.policy_rates and "market" in config.policy_terms else []
    codes += [MORTGAGE_RATE] if config.mortgages and "15" in config.mortgage_terms else []
    less_later = config.include_yield and any(term in LESS_LATER_TERMS for term in config.yield_terms)
    codes += [CONSUMER_PRICES] if config.inflation or config.price_index or config.constant_prices or less_later else []
    levels = nation_by_key("mx").view("components", config.components)
    codes += [FEDERAL_INTEREST] if config.include_interest and (not levels or "f" in levels) else []
    return {code: MX_SIE_READ[code] for code in codes}


@contextlib.contextmanager
def chart_asked_together(config: PlotConfig, market: PlotConfig) -> Iterator[None]:
    """Within it, Mexico's chart of ``config`` asks Banco de México for all it draws in one request, two past 20 series (``banxico_data.asked_together``)."""
    files = chart_files(config, market)
    with asked_together(files, fresh=TARGET_RATE in files):
        yield
