"""India (batch 14.3, decision 264): its readers, FRED's series, the BIS's and the IMF's, on hosts the program already asks, and the Reserve Bank of India's figures from their bake alone.

The sources, surveyed 2026-12-24 (``G:\\Research\\Claude\\ratesplot_s143_india``:
``survey.md``); amounts in rupees. ⚠ No drawing asks the Reserve Bank of India
anything (Terry, 2026-12-24): its figures (``rbi_series``) are what the bake
holds (``ratesplot/data/rbi/``, read by ``rbi_data``, a few pages a run), and one
not there is left out, with a warning. The Controller General of Accounts' and
the clearing corporation's are not read at all.

* The 10-year yield (``fetch_yields``): the OECD's long-term rate on FRED
  (``INDIRLTLT01STM``), a monthly average dated by each month's first day, from
  2011-12; before it the IMF's rate of a government bond on FRED
  (``INTGSBINM193N``) from 2005-01, joined as it is: over the 66 months both
  have it is 0.09 point from the OECD's on average, 0.45 at most, and +0.04 above
  it over the first twelve. Before 2005 the Reserve Bank's month-end yield at
  ten years, from 1996-05, joined as it is (0.02 point from the IMF's rate on
  average over 2005-01 to 03), 1996-06, 07 and 09 missing. The IMF's own
  older figures, to 1985, are of a bond it doesn't name.
* The other terms, 1, 2, 3, 5, 7, 20 and 30 years: the Reserve Bank's month-end
  yields of government securities by years left (its Handbook of Statistics,
  "Month-end Yield of SGL Transactions ..."), from 1996-04 (20 years 2001-05,
  30 years 2002-08), with none published in 2005-04 to 2008-03 and 2011-07 to
  2013-03, breaks in their lines, and none after the last Handbook's month
  (2026-06) until the next. Each dated by its month's first day and drawn
  across it, as the other nations' monthly figures. From 2005 the 10-year is
  another measure, a month's average: 0.10 point from the Reserve Bank's month-end
  one on average over 2013-04 to 2026-06, 0.64 at most (2016-12).
* The policy rate (``policy_rates``): the BIS's daily series
  (``bis_data.bis_policy_series``) from 1946-01-01, two rates of the Reserve Bank
  of India's joined, in the BIS's words: "From 3 Apr 2001 onwards: official repo
  overnight rate; from 1 Jan 1946 to 2 Apr 2001" the Bank Rate, India having no
  single policy rate before 2001. Drawn as those two parts, the step from 7 %
  to 8.5 % where one gives way to the other. ⚠ India's days reach the BIS weeks
  late (on 2026-12-22 they ended with 2026-10-19). After the last of them the
  Reserve Bank's own repo rate at the end of each week (its Weekly Statistical
  Supplement), dated by the week's last day, a Friday, so a change made within
  a week is drawn from its end until the BIS gives the day. The line ends with
  the last of them, never carried on.
* The overnight rate (``call_rate``): the call money rate's weighted average over
  the month, notice money in it (the Handbook), from 2010-04; 0.05 below the
  repo rate's monthly mean on average over 195 months, +2.65 at most (2013-08, the
  rupee's defence). None after the last Handbook's month until the next.
  ⚠ FRED's "Call Money/Interbank Rate" of India (``IRSTCI01INM156N``) is the
  Bank Rate under another name (equal to FRED's discount rate, ``INTDSRINM193N``, in
  640 of 655 months), not read.
* Debt (``fetch_debt``): the BIS's total credit to general government at
  nominal value on FRED (``QINGANXDCA``), billions of rupees, at each quarter's
  end from 1981-Q1. It is measured once a year, at 31 March, the quarters
  between on a straight line (each fiscal year's four changes equal in all 45),
  and the quarters after the last 31 March are an estimate. Drawn as published.
* GDP (``fetch_gdp``): four quarters' sums. The IMF's quarters on FRED
  (``NGDPNSAXDCINQ``), millions of rupees, not seasonally adjusted, each a
  quarter's own, on the base year 2022-23, from 2004-Q2, so a trailing year
  from 2005-Q1. Before it the OECD's on FRED (``INDGDPNQDSMEI``), rupees,
  seasonally adjusted, each a quarter's own, on the base year 2011-12, from
  1996-Q2, divided by ``OLDER_GDP_OVER``: over a whole fiscal year its sum is
  1.0391 times the newer one's in each from 2004-05 to 2019-20 (within 0.01 %),
  so the two meet at 2005-Q1; over the trailing years between, within 0.8 %.
* The balance of payments (``payments_quarters``): the IMF's (BPM6), quarterly
  from 1975-Q1, not seasonally adjusted, in U.S. dollars; credits less debits
  equal the current account in all 206 quarters. Into rupees at each quarter's
  mean of the daily rate (FRED ``DEXINUS``, from 1973-01-02).
* Interest (``fetch_interest``): what the central and state governments pay
  together, less what the states pay the Centre, each fiscal year's sum at its last
  day, 31 March, from 1996-97 (the Handbook, "Receipts and Disbursements of
  Central and State Governments"), crore of rupees. The newest year drawn is
  the revised estimate; the budget's estimate of the year after is left out.
* Levels of government (``fetch_components``): the Centre and the states, yearly
  at 31 March, without the budget's estimates too: their debt from 1998-99
  ("Combined Liabilities of the Central and State Governments"), the Centre's
  external debt at the day's exchange rates in it; their interest from 1996-97, where
  the total's begins (each is baked from 1987-88). The BIS's total debt, which nets
  out what they owe each other, is 0.85 of the two's in 2002, 0.96 in 2025.
* The mortgage rate (``mortgage_rates``): the scheduled commercial banks'
  weighted average rate on fresh rupee loans sanctioned for housing, monthly
  from 2020-04 (the monthly "Lending and Deposit Rates", its workbook's table 9).
* Consumer prices (``fetch_consumer_prices``): the IMF's index, all items,
  2024 = 100, monthly from 1957-01, not seasonally adjusted: the industrial
  workers' index to 2011-11, the combined index of all India from 2011-12, so
  the 12-month rises of 2011-12 to 2012-11 compare the two.
* Population (``fetch_population``): the World Bank's midyear estimates on FRED
  (``POPTOTINA647NWDB``), yearly from 1960, each year dated by its middle.

No quote during the day extends the yields, as none extends the other nations'
monthly averages.

Every series is baked, so a drawing asks for its recent part alone; the two
that have stopped (``STOPPED``) are read from their bake alone.
"""
from __future__ import annotations

import pandas as pd

from .baked import newest_bake, read_series
from .bis_data import bis_policy_series
from .config import COMPONENT_LETTERS, DATE_COLUMN, GDP_COLUMN, IN_DEBT_COLUMN, IN_INTEREST_COLUMN, PlotConfig, component_column
from .de_data import MONTHS_BROKEN_ATTR, YIELD_HISTORY_ATTR
from .fx import FX_INR_PER_USD
from .http import PUBLISHED_BAKE_OF, downloads_of
from .imf_data import IMF_BOP_FLOW, imf_consumer_prices, imf_payments_keys, imf_payments_quarters
from .us_data import fred_midyear_population, fred_quarter_ends, fred_rates

# FRED: the 10-year yield and, before it, the IMF's rate of a government bond (percent, monthly averages); general
# government's debt (the BIS's, billions of rupees); GDP (millions of rupees, a quarter's own) and, before it, the OECD's
# (rupees, a quarter's own); the population (persons, yearly).
IN_YIELD_SERIES = {"10-Year": "INDIRLTLT01STM"}
IN_OLDER_YIELD_SERIES = "INTGSBINM193N"
IN_DEBT_SERIES = "QINGANXDCA"
IN_GDP_SERIES = "NGDPNSAXDCINQ"
IN_OLDER_GDP_SERIES = "INDGDPNQDSMEI"
IN_POPULATION_SERIES = "POPTOTINA647NWDB"
IN_FRED_SERIES = (*IN_YIELD_SERIES.values(), IN_OLDER_YIELD_SERIES, IN_DEBT_SERIES, IN_GDP_SERIES, IN_OLDER_GDP_SERIES, IN_POPULATION_SERIES)
# The two that have stopped (FRED last had news of them on 2019-04-29 and 2024-01-12), each its last value's date.
STOPPED = {IN_OLDER_YIELD_SERIES: pd.Timestamp("2017-05-01"), IN_OLDER_GDP_SERIES: pd.Timestamp("2023-07-01")}
_BILLION = 1e9
_MILLION = 1e6
# The older yield on FRED is drawn from here, a 10-year bond's (it is nearest that of the maturities it was measured
# against), to the month before the OECD's first.
IN_OLDER_YIELD_FROM = pd.Timestamp("2005-01-01")
# The older GDP over the newer, its base year's difference (above).
OLDER_GDP_OVER = 1.0391

# The BIS's daily policy rate of India (``bis_data``), its key of ``WS_CBPOL``, and the first day of the repo rate in it.
IN_POLICY_KEY = "D.IN"
REPO_RATE_FROM = pd.Timestamp("2001-04-03")

# The IMF's (``imf_data``): the consumer price index's key, and the nation's code in the balance of payments' keys.
IN_CPI_KEY = "IND.CPI._T.IX.M"
IN_PAYMENTS_COUNTRY = "IND"
IN_PAYMENTS_EARLIEST = pd.Timestamp("1975-01-01")
# Every series of the IMF's read but consumer prices, by dataflow, the keys one request asks (for the bake).
IN_IMF_READ: dict[str, tuple[str, ...]] = {IMF_BOP_FLOW: imf_payments_keys(IN_PAYMENTS_COUNTRY)}

# The Reserve Bank of India's figures, by their baked files' names (``ratesplot/data/rbi/``; ``rbi_data`` reads them for the
# bake alone): month-end yields, the call rate and the housing loans' rate by month, the repo rate by the week's last day,
# and amounts in rupees by the fiscal year's last day, of general government ("total") and by level (--debt:LETTERS).
RBI_BAKED_SOURCE = "rbi"
RBI_YIELD_SERIES = {f"{years}-Year": f"YIELD.{years}Y" for years in (1, 2, 3, 5, 7, 10, 20, 30)}
RBI_CALL_RATE = "CALL_RATE"
RBI_REPO_RATE = "REPO_RATE"
RBI_HOUSING_LOANS = "HOUSING_LOANS"
RBI_INTEREST_SERIES = {"total": "INTEREST.GENERAL", "f": "INTEREST.CENTRE", "p": "INTEREST.STATES"}
RBI_DEBT_SERIES = {"f": "DEBT.CENTRE", "p": "DEBT.STATES"}
RBI_SERIES_READ = (*RBI_YIELD_SERIES.values(), RBI_CALL_RATE, RBI_REPO_RATE, *RBI_INTEREST_SERIES.values(), *RBI_DEBT_SERIES.values(), RBI_HOUSING_LOANS)
# The two the daily job adds to between the Handbook's editions, each with how long after its last value it can have another:
# a week's repo rate is in the supplement of the Friday after and baked the day after that, a month's loans about two months on.
RBI_BAKED_OFTEN = {RBI_REPO_RATE: pd.DateOffset(days=15), RBI_HOUSING_LOANS: pd.DateOffset(months=3)}
# General government's first fiscal year of interest: the levels' are drawn from it too.
IN_INTEREST_FROM = pd.Timestamp("1997-03-31")
# Each term's first month, for the coverage warning.
IN_YIELD_EARLIEST = {
    "1-Year": pd.Timestamp("1996-05-01"), **dict.fromkeys(("2-Year", "3-Year", "5-Year", "7-Year"), pd.Timestamp("1996-04-01")),
    "10-Year": pd.Timestamp("1996-05-01"), "20-Year": pd.Timestamp("2001-05-01"), "30-Year": pd.Timestamp("2002-08-01"),
}

# The first observation of each input but the yield, for the coverage warning.
IN_SERIES_EARLIEST = {
    "Debt at face value (BIS, measured each 31 March)": pd.Timestamp("1981-03-31"),
    "TTM Nominal GDP (FRED NGDPNSAXDCINQ, the OECD's to 2004)": pd.Timestamp("1997-03-31"),
    "Interest (Reserve Bank of India, fiscal years)": IN_INTEREST_FROM,
}


def series_earliest(config: PlotConfig) -> dict[str, pd.Timestamp]:
    """Return the first observation of India's inputs, by name, for the coverage warning: the chosen yields it has, then the rest."""
    earliest = {
        f"{column} Yield (Reserve Bank of India, month-end)": IN_YIELD_EARLIEST[column]
        for column in config.fetched_yield_columns if column in IN_YIELD_EARLIEST
    }
    return {**earliest, **IN_SERIES_EARLIEST}


# ---------------------------------------------------------------------------
# The Reserve Bank of India's: from their bake alone
# ---------------------------------------------------------------------------


def rbi_series(code: str) -> pd.Series:
    """Return one of the Reserve Bank of India's series as baked, its last values with it: never asked of the Bank, whatever is missing (raises where nothing is baked).

    What the daily job has baked since of the two it adds to (``RBI_BAKED_OFTEN``)
    is read from GitHub (``baked.newest_bake``).
    """
    if code in RBI_BAKED_OFTEN:
        values = newest_bake(RBI_BAKED_SOURCE, code, f"Reserve Bank of India {code}", PUBLISHED_BAKE_OF.format(what="the Reserve Bank of India's rates"),
                             newer_after=RBI_BAKED_OFTEN[code])
    else:
        values = read_series(RBI_BAKED_SOURCE, code)
    if values is None or values.dropna().empty:
        raise ValueError("not in the program's history, and the Reserve Bank of India is not asked")
    return values.dropna()


def call_rate() -> pd.Series:
    """Return the call money rate, what banks pay each other overnight, notice money in it: its weighted average over each month, from 2010-04, dated by its first day."""
    return rbi_series(RBI_CALL_RATE)


def mortgage_rates() -> pd.Series:
    """Return the banks' weighted average rate on fresh rupee loans sanctioned for housing, monthly from 2020-04, dated by its first day."""
    return rbi_series(RBI_HOUSING_LOANS)


# ---------------------------------------------------------------------------
# The yields; FRED's debt, GDP, population and rupee
# ---------------------------------------------------------------------------


def _ten_year() -> pd.Series:
    """The 10-year yield, monthly: the OECD's average, before its first month the IMF's from 2005-01, before it the Reserve Bank's month-end one, none shifted; a part that fails is left out, with a warning, and all of them failing raises."""
    code = IN_YIELD_SERIES["10-Year"]
    parts: list[pd.Series] = []
    first: pd.Timestamp | None = None  # the first day of what is drawn already
    for name, read, begins in (
        (f"FRED {code}", lambda: fred_rates(code), None),
        (f"FRED {IN_OLDER_YIELD_SERIES}", lambda: fred_rates(IN_OLDER_YIELD_SERIES, stopped=STOPPED[IN_OLDER_YIELD_SERIES]), IN_OLDER_YIELD_FROM),
        ("Reserve Bank of India's month-end", lambda: rbi_series(RBI_YIELD_SERIES["10-Year"]), None),
    ):
        try:
            values = read()
        except Exception as exc:
            print(f"  Warning: {name} (Indian 10-Year yield{f' before {first:%Y-%m}' if first is not None else ''}) unavailable ({exc}); not drawn.")
            continue
        values = values.loc[(values.index >= (begins or values.index[0])) & (values.index < (first or pd.Timestamp.max))]
        parts.insert(0, values)
        first = values.index[0] if len(values) else first
    if not parts:
        raise ValueError("no part of it to be had")
    return pd.concat(parts).rename_axis(DATE_COLUMN)


@downloads_of("Indian yields")
def fetch_yields(config: PlotConfig) -> pd.DataFrame:
    """Return India's chosen yields, date-indexed and trimmed to the window: the 10-year (``_ten_year``), and the Reserve Bank's month-end yields at the other terms, each month dated by its first day.

    ``attrs[YIELD_HISTORY_ATTR]`` gives each one's last month, so that all of
    it is drawn as steps, as Norway's is (``plotting.add_stepped_yield_lines``),
    and ``attrs[MONTHS_BROKEN_ATTR]`` has a month missing break the steps. A
    term with nothing to be had is left out, with a warning.
    """
    absent = [column for column in config.yield_columns if column not in RBI_YIELD_SERIES]
    if absent and len(absent) < len(config.yield_columns):  # none left: plotting._warn_no_yields
        print(f"  Note: no Indian {', '.join(absent)} yield; the Indian chart is drawn without it.")
    columns: dict[str, pd.Series] = {}
    for column in config.fetched_yield_columns:
        if column not in RBI_YIELD_SERIES:
            continue
        try:
            columns[column] = _ten_year() if column in IN_YIELD_SERIES else rbi_series(RBI_YIELD_SERIES[column])
        except Exception as exc:
            print(f"  Warning: the Indian {column} yield unavailable ({exc}); not drawn.")
    if not columns:
        return pd.DataFrame()
    frame = pd.concat(columns, axis=1).sort_index().rename_axis(DATE_COLUMN).loc[config.start : config.end]
    frame.attrs[YIELD_HISTORY_ATTR] = {column: values.index[-1] for column, values in columns.items()}
    frame.attrs[MONTHS_BROKEN_ATTR] = True
    return frame


@downloads_of("FRED debt")
def fetch_debt(config: PlotConfig) -> pd.DataFrame | None:
    """Return general government's debt at face value, in rupees, dated by the quarter's end, from 1981-Q1: the BIS's, on FRED; None, with a warning, if FRED fails with nothing baked."""
    if not config.include_debt:
        return None
    try:
        values = fred_quarter_ends(IN_DEBT_SERIES, _BILLION)
    except Exception as exc:
        print(f"  Warning: FRED {IN_DEBT_SERIES} (Indian debt) unavailable ({exc}); not drawn.")
        return None
    return values.rename(IN_DEBT_COLUMN).to_frame()


@downloads_of("FRED GDP")
def fetch_gdp(config: PlotConfig) -> pd.DataFrame | None:
    """Return trailing-twelve-month nominal GDP, in rupees, dated by the last quarter's end: four quarters' sums, the OECD's over ``OLDER_GDP_OVER`` before the IMF's first (2005-Q1); a part whose series fails is left out, with a warning, None if both do."""
    if not config.needs_gdp:
        return None
    parts: list[pd.Series] = []
    for code, unit, words in ((IN_GDP_SERIES, _MILLION, "Indian GDP"), (IN_OLDER_GDP_SERIES, 1 / OLDER_GDP_OVER, "Indian GDP before 2005")):
        try:
            quarters = fred_quarter_ends(code, unit, stopped=STOPPED.get(code))
        except Exception as exc:
            print(f"  Warning: FRED {code} ({words}) unavailable ({exc}); not drawn.")
            continue
        sums = quarters.rolling(4, min_periods=4).sum().dropna()
        parts.append(sums.loc[sums.index < parts[0].index[0]] if parts else sums)
    return pd.concat(parts).sort_index().rename(GDP_COLUMN).to_frame() if parts else None


@downloads_of("Reserve Bank of India interest paid, baked")
def fetch_interest(config: PlotConfig) -> pd.DataFrame | None:
    """Return each fiscal year's interest payments of the central and state governments together, in rupees, at its last day, from 1996-97; None, with a warning, if they are not baked."""
    if not config.include_interest:
        return None
    try:
        return rbi_series(RBI_INTEREST_SERIES["total"]).rename(IN_INTEREST_COLUMN).to_frame()
    except Exception as exc:
        print(f"  Warning: Reserve Bank of India interest paid (India's governments) unavailable ({exc}); not drawn.")
        return None


@downloads_of("Reserve Bank of India debt and interest by level of government, baked")
def fetch_components(config: PlotConfig) -> pd.DataFrame | None:
    """Return debt and interest by level of government (--debt:LETTERS), yearly, at 31 March: the Centre's and the states'; a level whose series is not baked is left out, with a warning."""
    columns: list[pd.Series] = []
    for letter in COMPONENT_LETTERS:
        if letter not in config.components or letter not in RBI_DEBT_SERIES:
            continue
        for kind, include, codes in (("debt", config.include_debt, RBI_DEBT_SERIES), ("interest", config.include_interest, RBI_INTEREST_SERIES)):
            if not include:
                continue
            try:
                values = rbi_series(codes[letter])
            except Exception as exc:
                print(f"  Warning: Reserve Bank of India {kind} (India's level {letter}) unavailable ({exc}); not drawn.")
                continue
            columns.append((values.loc[IN_INTEREST_FROM:] if kind == "interest" else values).rename(component_column(kind, letter)))
    return pd.concat(columns, axis=1).sort_index() if columns else None


@downloads_of("FRED population")
def fetch_population() -> pd.Series | None:
    """Return India's population for -p: the World Bank's midyear estimates (FRED), each year dated by its middle, as Japan's; None, with a warning, if FRED fails with nothing baked."""
    try:
        return fred_midyear_population(IN_POPULATION_SERIES)
    except Exception as exc:
        print(f"  Warning: FRED {IN_POPULATION_SERIES} (Indian population) unavailable ({exc}); not drawn.")
        return None


# ---------------------------------------------------------------------------
# The BIS's policy rate; the IMF's balance of payments and consumer prices
# ---------------------------------------------------------------------------


def policy_rates() -> tuple[pd.Series, pd.Series]:
    """Return the Reserve Bank of India's Bank Rate, 1946-01-01 to 2001-04-02, and its repo rate from 2001-04-03, as the BIS joins them, then the Bank's own repo rate at the end of each week after the BIS's last day.

    The BIS's bake, then its last two months asked (``bis_data.bis_policy_series``);
    the Bank's weeks from their bake alone, none (with a warning) if they are
    not baked.
    """
    values = bis_policy_series(IN_POLICY_KEY).dropna()
    try:
        weeks = rbi_series(RBI_REPO_RATE)
    except Exception as exc:
        print(f"  Warning: Reserve Bank of India repo rate after {values.index[-1]:%Y-%m-%d} unavailable ({exc}); drawn to then.")
    else:
        values = pd.concat([values, weeks.loc[weeks.index > values.index[-1]]])
    return values.loc[values.index < REPO_RATE_FROM], values.loc[values.index >= REPO_RATE_FROM]


def payments_quarters(item: str) -> tuple[pd.Series, pd.Series]:
    """India's credits and debits of pair ``item``, each a quarter's flow in rupees at the quarter's mean of the daily rate, dated by its last day (the IMF's items added up); a quarter lacking any item is left out."""
    return imf_payments_quarters(IN_PAYMENTS_COUNTRY, item, fred_rates(FX_INR_PER_USD).resample("QE").mean().dropna())


@downloads_of("IMF consumer prices")
def fetch_consumer_prices() -> pd.Series:
    """Return India's consumer price index (2024 = 100), monthly from 1957-01, not seasonally adjusted: the IMF's bake and recent part (revised: 24 months)."""
    return imf_consumer_prices(IN_CPI_KEY)
