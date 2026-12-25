"""South Africa (batch 14.3, decision 66): its readers, FRED's series, the IMF's and the BIS's, on hosts the program already asks, and the World Bank's debt and the National Treasury's months of interest from their data files alone.

The sources, surveyed 2026-12-24 (``G:\\Research\\Claude\\ratesplot_s143_southafrica``:
``survey.md``, every answer in its ``data``); amounts in rand. ⚠ Their names
mislead more than any other nation's: what each is was found by comparing them.

* The 10-year yield (``fetch_yields``): the OECD's long-term rate on FRED
  (``IRLTLT01ZAM156N``), a monthly figure dated by each month's first day, from
  1957-01, none missing. It is the yield on government bonds of 10 years and
  over, later narrowed to 10 to 15 (when is not known, and no step shows it).
  No daily yield, no other bond term and no real yield is on a source a
  program may read.
* The 3-month yield: the IMF's, the 91-day Treasury bill (``ZA_BILL_KEY``),
  monthly from 1957-01, 1987-09 missing, which breaks the line. ⚠ FRED's
  "3-Month Interbank Rate" (``IR3TIB01ZAM156N``) is the same bill, its
  2022-02 wrong (2.98 % between 3.87 and 4.22), so it is not read.
* The policy rate (``policy_rates``): the BIS's daily series
  (``bis_data.bis_policy_series``), which it calls the official repo rate
  throughout; by its figures three rates, drawn as three parts: the Bank Rate,
  the repo rate set at auctions from 1998-03-09, which moved by hundredths
  most days and stood at 23.99 % on 1998-06-22, and the repo rate as the Bank
  sets it from 1999-11-25. Each step stands on the day it took effect, the
  day after the decision. ⚠ It is drawn from 1983-12-12 (``POLICY_FROM``): the
  BIS has no move in 1982 and 1983, when FRED's discount rate went from 16.76
  to 10.06 and 17.24 %. The bake holds the whole of it as published.
* The overnight rate (``money_market_rate``): the IMF's money market rate,
  monthly from 1976-04, none missing. The IMF gives no definition, and none was
  found; since 2010 it is within 0.26 point of the policy rate, 0.08 on
  average. ⚠ FRED's "Call Money/Interbank Rate" (``IRSTCI01ZAM156N``) is the
  policy rate under another name.
* The prime lending rate (``prime_rates``): the IMF's, at each month's end from
  1957-01. From 2001-09-05 it is worked out by the day, the policy rate plus
  ``PRIME_ABOVE_POLICY``, which the IMF's month end equals in all 302 months to
  2026-10. Compared at every drawing: from the first month that isn't, the
  IMF's own months are drawn, and a note says so. It is no mortgage rate, though home
  loans are priced from it, so the comparison of mortgage rates leaves South
  Africa out.
* Consumer prices (``fetch_consumer_prices``): the BIS's long series
  (``bis_data.bis_prices_series``), 2010 = 100, monthly from 1922-01, not
  seasonally adjusted. ⚠ Not the IMF's index, nor FRED's, which is the IMF's:
  from 2002 to 2009 they are not the national headline. Over the fiscal year
  2004/05 the National Treasury's own index rose 1.99 % and the BIS's 1.99,
  the IMF's 0.23.
* GDP (``fetch_gdp``): the IMF's quarters (``ZA_GDP_KEY``), rand, not seasonally
  adjusted, each a quarter's own, four summed, from 1993-Q4; before it the
  OECD's on FRED (``ZA_OLDER_GDP_SERIES``), from 1960-Q1, seasonally adjusted,
  times the ratio of the two over 1993 (1.00847, worked out from the baked
  figures at each drawing), so the two meet at 1993-Q4. GDP was rebased on
  2026-10-29, about 5 % larger, back to 1993: a percentage of GDP printed
  before that day is on the older, smaller GDP.
* Debt (``fetch_debt``): **the national government's**, the BIS's total credit to
  general government on FRED (``ZA_DEBT_SERIES``), billions of rand, nominal,
  at each quarter's end from 1946-Q4. ⚠ The BIS, FRED and the IMF call it general
  government's and it is not: it is 1.005 times the National Treasury's gross
  loan debt at 2026-03-31, the municipalities' debt not in it. Straight lines
  between Decembers before 1959, and before 1991 scaled up by about 13 %.
* The second debt, when chosen (``--aggregate:general``): general government's,
  the World Bank's (``ZA_GENERAL_DEBT``), at face value, of every kind of
  liability: bonds, loans, payables, pension schemes. From its bake alone, as
  China's and Mexico's are: no drawing asks the World Bank. ⚠ Drawn from
  2016-Q1 (``GENERAL_DEBT_FROM``), where it falls 5.7 % in a quarter in which
  the debt rose, and no reason is given; the bake holds it from 2010.
* Interest (``fetch_interest``): the national government's, twelve months summed
  at each month's end from 2005-03: the IMF's months from 2004-04 to 2024-06
  (``ZA_INTEREST_MONTHS_KEY``), where it stopped them, and after them the
  National Treasury's (``ZA_TREASURY_INTEREST``), the "Debt-service costs" of its
  monthly statement of the National Revenue Fund; in the three months both have,
  2024-04 to 06, they are 0.012 billion rand apart at most. ⚠ **The Treasury is
  asked for nothing**, at a drawing or by the daily job: its months are a data
  file of the program (``ratesplot/data/zatreasury``), read from the statements'
  workbooks by ``tools/add_south_african_interest.py``, which adds a later
  statement's months when one is in hand (the last is 2026-08's). Its terms let
  its figures be used for no profit, the Treasury named, so the message log, the
  help, a data file and a picture's properties name it (Terry, 2026-12-25). Before
  the months the IMF's yearly figures, budgetary central government's from 1990 and
  central government's, the social security funds in it, from 1972. ⚠ These are
  fiscal years, April to March, named by the year they begin in: "2003" is
  drawn at 2004-03-31. They equal the twelve months within 0.01 % in all 20
  years the IMF has both of.
* The balance of payments (``payments_quarters``): the IMF's (BPM6), quarterly
  from 1960-Q1, not seasonally adjusted, in U.S. dollars; credits less debits equal
  the current account in all 267 quarters. Into rand at each quarter's mean of the
  daily rate (FRED ``DEXSFUS``, the commercial rand), before 1980 of the OECD's monthly
  averages (``fx``).
* Population (``fetch_population``): the World Bank's midyear estimates on FRED
  (``ZA_POPULATION_SERIES``), yearly from 1960, each year dated by its middle;
  the whole territory's throughout, the homelands of 1976 to 1994 in it.

No levels of government: the provinces and municipalities owe 1.1 % of the
national debt together. No quote during the day extends the yields, as none
extends the other nations' monthly averages. ⚠ The Reserve Bank's own site
(its disclaimer) and Statistics South Africa's (a bot check) are never asked.

Every series is baked (``ratesplot/data/fred``, ``imf``, ``bis``, ``qpsd``), so a
drawing asks for its recent part alone; the one that has stopped (``STOPPED``)
is read from its bake alone.
"""
from __future__ import annotations

import pandas as pd

from .baked import read_series
from .bis_data import BIS_PRICES_FLOW, bis_code, bis_policy_series, bis_prices_series
from .config import DATE_COLUMN, GDP_COLUMN, ZA_DEBT_COLUMN, ZA_GENERAL_DEBT_COLUMN, ZA_INTEREST_COLUMN, ZA_TREASURY_NAMED, PlotConfig, nation_by_key
from .de_data import MONTHS_BROKEN_ATTR, YIELD_HISTORY_ATTR
from .fx import FX_OLDER_ZAR_PER_USD, FX_ZAR_PER_USD
from .http import downloads_of
from .imf_data import (
    IMF_BOP_FLOW,
    IMF_FINANCE_IN_YEAR_FLOW,
    IMF_INTEREST_RATES_FLOW,
    IMF_OPERATIONS_FLOW,
    IMF_QUARTERLY_ACCOUNTS_FLOW,
    imf_frame,
    imf_payments_keys,
    imf_payments_quarters,
)
from .us_data import FRED_BAKED_SOURCE, fred_midyear_population, fred_quarter_ends, fred_rates

# FRED: the 10-year yield (percent, monthly); the national government's debt (the BIS's, billions of rand); GDP before the
# IMF's quarters (rand, a quarter's own); the population (persons, yearly). The rand's two are ``fx``'s.
ZA_YIELD_SERIES = {"10-Year": "IRLTLT01ZAM156N"}
ZA_DEBT_SERIES = "QZAGANXDCA"
ZA_OLDER_GDP_SERIES = "ZAFGDPNQDSMEI"
ZA_POPULATION_SERIES = "POPTOTZAA647NWDB"
ZA_FRED_SERIES = (*ZA_YIELD_SERIES.values(), ZA_DEBT_SERIES, ZA_OLDER_GDP_SERIES, ZA_POPULATION_SERIES)
# The one that has stopped, with 2023-Q3, its last value's date as FRED dates it.
STOPPED = {ZA_OLDER_GDP_SERIES: pd.Timestamp("2023-07-01")}
_BILLION = 1e9

# The IMF's rates (``imf_data``), percent, monthly: the 91-day Treasury bill, the money market rate and the prime lending
# rate at the month's end, asked together in one request; and the yield term each bill is.
ZA_BILL_KEY = "ZAF.GSTBILY_RT_PT_A_PT.M"
ZA_MONEY_MARKET_KEY = "ZAF.MMRT_RT_PT_A_PT.M"
ZA_PRIME_KEY = "ZAF.MFS162_RT_PT_A_PT.M"
ZA_BILL_YIELDS = {"3-Month": ZA_BILL_KEY}
# Each term's first month, for the coverage warning.
ZA_YIELD_EARLIEST = {"3-Month": pd.Timestamp("1957-01-01"), "10-Year": pd.Timestamp("1957-01-01")}
# GDP by the quarter, rand, a quarter's own; and the year both it and the OECD's have whole that the two are matched over.
ZA_GDP_KEY = "ZAF.B1GQ.V.NSA.XDC.Q"
GDP_MATCHED_OVER = "1993"
# The national government's interest by the month, cash; and by the fiscal year, budgetary central government's from the one
# that began in 1990, before it central government's with its social security funds.
ZA_INTEREST_MONTHS_KEY = "ZAF.SSUC.S1311B.G24_TCB_XDC.M"
ZA_INTEREST_YEARS_KEYS = ("ZAF.S1311B.G2M.G24_T.XDC.A", "ZAF.S1321.G2M.G24_T.XDC.A")
# The National Treasury's months of the same, rand, a month's own, read after the IMF's last (``ratesplot/data/zatreasury``: never
# fetched, ``tools/add_south_african_interest.py``); and the first of them drawn, the month after the IMF's last.
ZA_TREASURY_SOURCE = "zatreasury"
ZA_TREASURY_INTEREST = "ZAF.DEBT_SERVICE_COSTS"
ZA_TREASURY_FROM = pd.Timestamp("2024-07-31")
# From the last day of the year the IMF names a fiscal year by, the year it begins in, to its own last day, 31 March.
_FISCAL_YEAR_ENDS_AFTER = pd.DateOffset(months=3)
# The balance of payments: the nation's code in its keys, and its first quarter's first day.
ZA_PAYMENTS_COUNTRY = "ZAF"
ZA_PAYMENTS_EARLIEST = pd.Timestamp("1960-01-01")
# Every series of the IMF's read, by dataflow, the keys one request asks (for the bake).
ZA_IMF_READ: dict[str, tuple[str, ...]] = {
    IMF_INTEREST_RATES_FLOW: (ZA_BILL_KEY, ZA_MONEY_MARKET_KEY, ZA_PRIME_KEY),
    IMF_QUARTERLY_ACCOUNTS_FLOW: (ZA_GDP_KEY,),
    IMF_BOP_FLOW: imf_payments_keys(ZA_PAYMENTS_COUNTRY),
    IMF_FINANCE_IN_YEAR_FLOW: (ZA_INTEREST_MONTHS_KEY,),
    IMF_OPERATIONS_FLOW: ZA_INTEREST_YEARS_KEYS,
}

# The BIS's daily policy rate of South Africa (``bis_data``), its key of ``WS_CBPOL``; the day it is drawn from; the first day
# of the repo rate set at auctions, and of the repo rate the Reserve Bank sets.
ZA_POLICY_KEY = "D.ZA"
POLICY_FROM = pd.Timestamp("1983-12-12")
AUCTION_RATE_FROM = pd.Timestamp("1998-03-09")
REPO_RATE_FROM = pd.Timestamp("1999-11-25")
# The prime lending rate over the policy rate, in points, and the day it is worked out from: the policy rate's cut of a point
# that day was technical, which the prime rate did not follow, and has left the two this far apart since.
PRIME_ABOVE_POLICY = 3.50
PRIME_WORKED_OUT_FROM = pd.Timestamp("2001-09-05")
# The BIS's long series of consumer prices, its key of ``WS_LONG_CPI``: monthly, the index (its unit 771 is the yearly change).
ZA_CPI_KEY = "M.ZA.628"
ZA_CPI_CODE = bis_code(ZA_CPI_KEY, BIS_PRICES_FLOW)

# The World Bank's Quarterly Public Sector Debt (``ratesplot/data/qpsd/``; ``qpsd_data`` reads it for the bake alone): general
# government's gross debt at nominal value, all its instruments, in rand; and the quarter it is drawn from.
ZA_QPSD_SOURCE = "qpsd"
ZA_GENERAL_DEBT = "ZAF.DP.DOD.DECT.CR.GG"
GENERAL_DEBT_FROM = pd.Timestamp("2016-03-31")

# The first observation of each input but the yields, for the coverage warning.
ZA_SERIES_EARLIEST = {
    "National debt (BIS, quarterly)": pd.Timestamp("1946-12-31"),
    "TTM Nominal GDP (IMF, the OECD's to 1993)": pd.Timestamp("1960-12-31"),
    "National interest (IMF, fiscal years to 2004; National Treasury from 2024-07)": pd.Timestamp("1973-03-31"),
}
ZA_GENERAL_DEBT_EARLIEST = {"General government debt (World Bank, quarterly)": GENERAL_DEBT_FROM}


def series_earliest(config: PlotConfig) -> dict[str, pd.Timestamp]:
    """Return the first observation of South Africa's inputs, by name, for the coverage warning: the chosen yields it has, then the rest."""
    earliest = {
        f"{column} Yield ({'OECD' if column in ZA_YIELD_SERIES else 'IMF, 91-day bills'}, monthly)": ZA_YIELD_EARLIEST[column]
        for column in config.fetched_yield_columns if column in ZA_YIELD_EARLIEST
    }
    chosen = nation_by_key("za").view("debt_aggregates", config.debt_aggregates)
    national = {name: day for name, day in ZA_SERIES_EARLIEST.items() if "gross" in chosen or not name.startswith("National debt")}
    return {**earliest, **national, **(ZA_GENERAL_DEBT_EARLIEST if "general" in chosen else {})}


# ---------------------------------------------------------------------------
# The yields and the rates
# ---------------------------------------------------------------------------


def _imf_rate(key: str) -> pd.Series:
    """One of the IMF's three monthly rates, in percent, each month dated by its last day, as baked: the three are asked together, so a chart of all makes one request."""
    return imf_frame(IMF_INTEREST_RATES_FLOW, list(ZA_IMF_READ[IMF_INTEREST_RATES_FLOW]))[key].dropna()


def _by_first_day(months: pd.Series) -> pd.Series:
    """``months``, each dated by its last day, dated by its first, as a monthly rate drawn across its month is."""
    return months.set_axis(pd.DatetimeIndex(pd.DatetimeIndex(months.index).to_period("M").start_time, name=DATE_COLUMN))


@downloads_of("South African yields")
def fetch_yields(config: PlotConfig) -> pd.DataFrame:
    """Return South Africa's chosen yields, date-indexed and trimmed to the window: the 10-year (FRED, the OECD's) and the 3-month (the IMF's, the 91-day bill's), each month dated by its first day.

    ``attrs[YIELD_HISTORY_ATTR]`` gives each one's last month, so that all of
    it is drawn as steps, as Norway's is (``plotting.add_stepped_yield_lines``),
    and ``attrs[MONTHS_BROKEN_ATTR]`` has a month missing (the bill's 1987-09)
    break them. A term with nothing to be had is left out, with a warning.
    """
    absent = [column for column in config.yield_columns if column not in ZA_YIELD_EARLIEST]
    if absent and len(absent) < len(config.yield_columns):  # none left: plotting._warn_no_yields
        print(f"  Note: no South African {', '.join(absent)} yield; the South African chart is drawn without it.")
    columns: dict[str, pd.Series] = {}
    for column in config.fetched_yield_columns:
        if column not in ZA_YIELD_EARLIEST:
            continue
        try:
            columns[column] = fred_rates(ZA_YIELD_SERIES[column]) if column in ZA_YIELD_SERIES else _by_first_day(_imf_rate(ZA_BILL_YIELDS[column]))
        except Exception as exc:
            print(f"  Warning: the South African {column} yield unavailable ({exc}); not drawn.")
    if not columns:
        return pd.DataFrame()
    frame = pd.concat(columns, axis=1).sort_index().rename_axis(DATE_COLUMN).loc[config.start : config.end]
    frame.attrs[YIELD_HISTORY_ATTR] = {column: values.index[-1] for column, values in columns.items()}
    frame.attrs[MONTHS_BROKEN_ATTR] = True
    return frame


def policy_rates() -> tuple[pd.Series, pd.Series, pd.Series]:
    """Return the Reserve Bank's Bank Rate from 1983-12-12 (``POLICY_FROM``), its repo rate as set at auctions from 1998-03-09, and as it sets it from 1999-11-25, daily, as the BIS joins them (``bis_data.bis_policy_series``: the bake, then the last two months asked)."""
    values = bis_policy_series(ZA_POLICY_KEY).dropna().loc[POLICY_FROM:]
    auctions = (values.index >= AUCTION_RATE_FROM) & (values.index < REPO_RATE_FROM)
    return values.loc[values.index < AUCTION_RATE_FROM], values.loc[auctions], values.loc[values.index >= REPO_RATE_FROM]


def money_market_rate() -> pd.Series:
    """Return the IMF's money market rate, monthly from 1976-04, each month dated by its first day."""
    return _by_first_day(_imf_rate(ZA_MONEY_MARKET_KEY))


def prime_rates() -> pd.Series:
    """Return the prime lending rate: the IMF's at each month's end, and from 2001-09-05 the policy rate plus ``PRIME_ABOVE_POLICY`` on each of its days (``prime_by_days``); the IMF's alone, with a warning, without the policy rate."""
    months = _imf_rate(ZA_PRIME_KEY)
    try:
        policy = pd.concat(policy_rates())
    except Exception as exc:
        print(f"  Warning: the BIS's policy rate of South Africa unavailable ({exc}); its prime lending rate drawn by the month.")
        return months
    return prime_by_days(months, policy)


def prime_by_days(months: pd.Series, policy: pd.Series) -> pd.Series:
    """``months``, the prime lending rate at each month's end, with the days since ``PRIME_WORKED_OUT_FROM`` worked out from ``policy``, the policy rate by the day, plus ``PRIME_ABOVE_POLICY``.

    Every month end since that day is compared with the policy rate in force
    on it plus as much: from the first that differs, by a move of one that the
    other didn't make or a day the BIS doesn't have yet, the IMF's own months
    are drawn, to its last, and a note says so. After the IMF's last month,
    the days go on.
    """
    worked_out = (policy.loc[policy.index >= PRIME_WORKED_OUT_FROM] + PRIME_ABOVE_POLICY).round(4)
    if worked_out.empty:
        return months
    since = months.loc[months.index >= PRIME_WORKED_OUT_FROM]
    in_force = worked_out.reindex(since.index, method="ffill")
    apart = since.index[(since - in_force).abs() > 1e-6]
    before = months.loc[months.index < PRIME_WORKED_OUT_FROM]
    if not len(apart):
        return pd.concat([before, worked_out]).rename_axis(DATE_COLUMN)
    first = apart[0]
    print(f"  Note: South Africa's prime lending rate at the end of {first:%Y-%m} was {since[first]:.2f}%, not the policy rate plus "
          f"{PRIME_ABOVE_POLICY:.2f} ({in_force[first]:.2f}%): from there it is drawn by the month, as the IMF gives it.")
    agreed = worked_out.loc[worked_out.index <= first - pd.offsets.MonthEnd(1)]
    return pd.concat([before, agreed, since.loc[first:]]).rename_axis(DATE_COLUMN)


# ---------------------------------------------------------------------------
# Debt, GDP, interest, the balance of payments, the population and consumer prices
# ---------------------------------------------------------------------------


def general_debt() -> pd.Series:
    """Return general government's debt at each quarter's end, in rand, from 2016-Q1 (``GENERAL_DEBT_FROM``): the World Bank's as baked; raises if it is not (no drawing asks the World Bank)."""
    values = read_series(ZA_QPSD_SOURCE, ZA_GENERAL_DEBT)
    if values is None or values.dropna().empty:
        raise ValueError("not in the program's history, and no drawing asks the World Bank for it")
    return values.dropna().loc[GENERAL_DEBT_FROM:]


@downloads_of("FRED debt")
def fetch_debt(config: PlotConfig) -> pd.DataFrame | None:
    """Return the chosen debts (``--aggregate:LIST``), in rand, at each quarter's end: "gross", the default, the national government's (the BIS's, on FRED) from 1946-Q4, and "general" general government's (``general_debt``); one whose series is not to be had is left out, with a warning."""
    if not config.include_debt:
        return None
    chosen = nation_by_key("za").view("debt_aggregates", config.debt_aggregates)
    parts: list[pd.Series] = []
    for item, column, read, source in (
        ("gross", ZA_DEBT_COLUMN, lambda: fred_quarter_ends(ZA_DEBT_SERIES, _BILLION), f"FRED {ZA_DEBT_SERIES} (South African national government debt)"),
        ("general", ZA_GENERAL_DEBT_COLUMN, general_debt, f"World Bank {ZA_GENERAL_DEBT} (South African general government debt)"),
    ):
        if item not in chosen:
            continue
        try:
            parts.append(read().rename(column))
        except Exception as exc:
            print(f"  Warning: {source} unavailable ({exc}); not drawn.")
    return pd.concat(parts, axis=1).sort_index() if parts else None


def _gdp_before(quarters: pd.Series) -> pd.Series:
    """Four quarters' sums of the OECD's GDP, times the ratio of ``quarters``, the IMF's, to it over ``GDP_MATCHED_OVER``, the first year both have whole: so the two sums are equal at its end."""
    older = fred_quarter_ends(ZA_OLDER_GDP_SERIES, 1.0, stopped=STOPPED[ZA_OLDER_GDP_SERIES])
    ratio = quarters.loc[GDP_MATCHED_OVER].sum() / older.loc[GDP_MATCHED_OVER].sum()
    return (older * ratio).rolling(4, min_periods=4).sum().dropna()


@downloads_of("IMF and FRED GDP")
def fetch_gdp(config: PlotConfig) -> pd.DataFrame | None:
    """Return trailing-twelve-month nominal GDP, in rand, dated by the last quarter's end: four quarters' sums of the IMF's from 1993-Q4, and before it of the OECD's on FRED from 1960-Q4, brought to its level (``_gdp_before``); without the OECD's, the IMF's alone, None, with a warning, without the IMF's."""
    if not config.needs_gdp:
        return None
    try:
        quarters = imf_frame(IMF_QUARTERLY_ACCOUNTS_FLOW, [ZA_GDP_KEY])[ZA_GDP_KEY].dropna()
    except Exception as exc:
        print(f"  Warning: IMF {ZA_GDP_KEY} (South African GDP) unavailable ({exc}); not drawn.")
        return None
    sums = quarters.rolling(4, min_periods=4).sum().dropna()
    try:
        older = _gdp_before(quarters)
        sums = pd.concat([older.loc[older.index < sums.index[0]], sums])
    except Exception as exc:
        print(f"  Warning: FRED {ZA_OLDER_GDP_SERIES} (South African GDP before 1993) unavailable ({exc}); drawn from {sums.index[0]:%Y-%m}.")
    return sums.rename(GDP_COLUMN).to_frame()


def _interest_by_fiscal_year() -> pd.Series:
    """The national government's interest in each fiscal year, in rand, at its last day, 31 March: budgetary central government's, before its first central government's."""
    frame = imf_frame(IMF_OPERATIONS_FLOW, list(ZA_INTEREST_YEARS_KEYS))
    budgetary, central = (frame[key].dropna() for key in ZA_INTEREST_YEARS_KEYS)
    years = pd.concat([central.loc[central.index < budgetary.index[0]], budgetary])
    return years.set_axis(pd.DatetimeIndex(years.index + _FISCAL_YEAR_ENDS_AFTER, name=DATE_COLUMN))


def interest_months() -> tuple[pd.Series, pd.Series]:
    """Return the national government's interest by the month, in rand, a month's own at its last day: the IMF's, and the National Treasury's after its last (none, with a warning, without the Treasury's file)."""
    imf = imf_frame(IMF_FINANCE_IN_YEAR_FLOW, [ZA_INTEREST_MONTHS_KEY])[ZA_INTEREST_MONTHS_KEY].dropna()
    treasury = read_series(ZA_TREASURY_SOURCE, ZA_TREASURY_INTEREST)
    if treasury is None:
        print(f"  Warning: the months of South Africa's interest from {ZA_TREASURY_NAMED} are not in the program's data; drawn to {imf.index[-1]:%Y-%m}.")
        treasury = pd.Series(dtype=float, index=pd.DatetimeIndex([]))
    return imf, treasury.dropna().loc[lambda months: months.index > imf.index[-1]]


def _interest_over_twelve_months() -> pd.Series:
    """The same over each twelve months of ``interest_months``, at the last one's end."""
    return pd.concat(interest_months()).asfreq("ME").rolling(12, min_periods=12).sum().dropna()


def _note_treasury(config: PlotConfig) -> None:
    """Name the National Treasury in the message log, with its last month, on a chart that reaches its months (its terms; Terry, 2026-12-25)."""
    months = read_series(ZA_TREASURY_SOURCE, ZA_TREASURY_INTEREST)
    if months is not None and config.end >= ZA_TREASURY_FROM:
        print(f"  Note: South Africa's interest from {ZA_TREASURY_FROM:%Y-%m} is from {ZA_TREASURY_NAMED}: the debt-service costs of its monthly statements, to {months.last_valid_index():%Y-%m}.")


@downloads_of("IMF interest paid")
def fetch_interest(config: PlotConfig) -> pd.DataFrame | None:
    """Return the national government's interest, in rand: over each twelve months at the month's end from 2005-03, and by the fiscal year at 31 March before; a part whose series fails is left out, with a warning, None if both do."""
    if not config.include_interest:
        return None
    parts: dict[str, pd.Series] = {}
    for name, key, read in (("months", ZA_INTEREST_MONTHS_KEY, _interest_over_twelve_months), ("years", ZA_INTEREST_YEARS_KEYS[0], _interest_by_fiscal_year)):
        try:
            parts[name] = read()
        except Exception as exc:
            print(f"  Warning: IMF {key} (South African national interest by {name[:-1]}) unavailable ({exc}); not drawn.")
    if len(parts) == 2:
        months = parts["months"]
        parts["years"] = parts["years"].loc[lambda years: (years.index < months.index[0]) | (years.index > months.index[-1])]
    if "months" in parts:
        _note_treasury(config)
    return pd.concat(parts.values()).sort_index().rename(ZA_INTEREST_COLUMN).to_frame() if parts else None


def rand_per_dollar() -> pd.Series:
    """Return the rand per U.S. dollar of each quarter, its mean, dated by its last day: the daily rate's from 1980-Q1, the OECD's monthly averages' before it, never the two in one quarter.

    The monthly averages are read from their bake alone (asked whole if not
    baked), being drawn on no later than 1979-Q4.
    """
    daily = fred_rates(FX_ZAR_PER_USD).resample("QE").mean().dropna()
    months = read_series(FRED_BAKED_SOURCE, FX_OLDER_ZAR_PER_USD)
    older = (fred_rates(FX_OLDER_ZAR_PER_USD) if months is None or months.empty else months.dropna()).resample("QE").mean().dropna()
    return pd.concat([older.loc[older.index < daily.index[0]], daily]).rename_axis(DATE_COLUMN)


def payments_quarters(item: str) -> tuple[pd.Series, pd.Series]:
    """South Africa's credits and debits of pair ``item``, each a quarter's flow in rand at the quarter's mean rate, dated by its last day (the IMF's items added up); a quarter lacking any item is left out."""
    return imf_payments_quarters(ZA_PAYMENTS_COUNTRY, item, rand_per_dollar())


@downloads_of("FRED population")
def fetch_population() -> pd.Series | None:
    """Return South Africa's population for -p: the World Bank's midyear estimates (FRED), each year dated by its middle; None, with a warning, if FRED fails with nothing baked."""
    try:
        return fred_midyear_population(ZA_POPULATION_SERIES)
    except Exception as exc:
        print(f"  Warning: FRED {ZA_POPULATION_SERIES} (South African population) unavailable ({exc}); not drawn.")
        return None


@downloads_of("BIS consumer prices")
def fetch_consumer_prices() -> pd.Series:
    """Return South Africa's consumer price index (2010 = 100), monthly from 1922-01, not seasonally adjusted: the BIS's bake and recent part (revised: 24 months)."""
    return bis_prices_series(ZA_CPI_KEY)
