"""China (batch 14.3, decisions 271 and 272): its readers, FRED's series, the BIS's and the IMF's, on hosts the program already asks, and from their bake alone the Ministry of Finance's and the World Bank's.

The sources, surveyed 2026-12-24 (``G:\\Research\\Claude\\ratesplot_s143_china``:
``survey.md``); amounts in yuan. ⚠ No drawing asks the ministry anything
(Terry, 2026-12-24): its figures (``mofcn_series``) are what the bake holds
(``ratesplot/data/mofcn/``, read by ``mofcn_data``), and one not there is left
out, with a warning; the World Bank's debt database, slow to answer, is read the
same way (``qpsd_data``). The People's Bank of China's site, closed to programs by
its robots.txt, the interbank market's (CFETS) and ChinaBond's own curves,
whose terms forbid copying, are not read at all.

* Yields (``fetch_yields``): the ministry's government bond yield curve, daily
  from 2006-03-01, at 3 and 6 months, 1, 2, 3, 5, 7, 10 and 30 years, none
  missing on any of its 5,207 days to 2026-12-24. A day worked at a weekend is
  a day of it (142 of them); a holiday is drawn across, as every nation's, up to
  ten days between two values (``config.DAILY_YIELD_GAP``), so the one longer, 11
  days from 2020-01-23, is a break.
* The lending rate (``lending_rates``): what the BIS publishes as China's policy
  rate (``bis_data``, ``WS_CBPOL``), daily from 1996-01-01, two one-year
  lending rates, in the BIS's words "From 20 Aug 2019 onwards: Loan Prime Rate
  (1 year): from 1 Jan 1996 till 19 Aug 2019: Official lending rate (1 year)".
  ⚠ Neither is the central bank's own rate, which was some 1.75 points below
  the loan prime rate at the end of 2026 (by press accounts), so the curve is never called a policy
  rate, nor compared with other nations' (``compare``). The BIS gives no day
  from 2025-03-20 to 2025-04-19: the rate, 3.1 % before and after, is drawn
  across. The line ends with the BIS's last day.
* The overnight rate: none on a source a program may read. ⚠ FRED's "Call
  Money/Interbank Rate" of China (``IRSTCI01CNM156N``) is the People's Bank's
  lending rate to banks under another name (equal to FRED's discount rate,
  ``INTDSRCNM193N``, in all 423 months both have), not read.
* The official debt, the default (``_official_debt``; Terry, 2026-12-24,
  decision 272: "Yes, official debt"): what the central government owes, bonds
  and loans, and what local governments owe by law, general and special debt,
  added up at each quarter's end both have, the end of 2016, of 2017 and each
  June and December to 2019-06, then each quarter. They owe each other nothing in
  it (the IMF's staff report of 2026 adds them up the same way). The central
  part (``central_debt``) is the World Bank's Quarterly Public Sector Debt, from
  2009-Q4 (each June and December to 2019-Q2), and where it lacks a quarter
  ``CENTRAL_DEBT_TYPED``; the local part (``MOFCN_LOCAL_DEBT``) the ministry's
  monthly releases', from 2017-12, and the end of 2016 its final accounts'. What
  the local governments' financing vehicles owe is in neither.
* The IMF's estimate of the debt beside it, when chosen (``--aggregate:imf``;
  ``_imf_debt``): the BIS's total credit to
  general government at nominal value on FRED (``QCNGANXDCA``), billions of
  yuan, at each quarter's end from 1995-Q4. ⚠ It is the IMF staff's
  yearly figure (the World Economic Outlook's), the quarters between on a
  straight line and those after the last year end on the way to the IMF's
  forecast; it takes in, beside the governments' own debt, about 60 % of what
  the local governments' financing vehicles owe, by the staff's judgement, and
  what it counts changed in 2016 (up 9.3 trillion yuan in that year). It stood
  10.7 trillion above the official debt at the end of 2016, where that begins, and
  42.2 at the end of 2025 (1.44 times it), so the two are never joined.
* Interest (``fetch_interest``), yearly, each year's sum at its last day: the
  central and local general budgets' interest and the cost of issuing their
  debt (``budget_interest``), and the interest on local governments' special debt,
  which their funds' budgets pay (``MOFCN_SPECIAL_INTEREST``, the ministry's), from
  2018, the first year it is given: general government's. From 2005 to 2017 the
  general budgets' alone, a curve of its own. The budgets' are the IMF's
  (``GFS_SOO``, "interest payable") to 2021, and after it ``BUDGET_INTEREST_TYPED``,
  the same two lines of the same accounts from the statistical yearbook: in
  2021, which both have, the same to the yearbook's last figure, a million yuan. ⚠ Left out: the interest
  three funds pay on the special treasury bonds of 2007, 2020 and 2024 (78 billion
  in 2024, reading their names so), 3.5 % of the whole.
* Levels of government (``fetch_components``): central and local. Their debt is the
  official debt's two parts; the central budget's interest from 2002, and local
  governments' from 2018, their special debt's in it (before it the general budgets'
  alone is known, which is no measure of what they paid).
* GDP (``fetch_gdp``): four quarters' sums of the IMF's (``QNEA``), yuan, not
  seasonally adjusted, each a quarter's own, from 1992-Q1, so a trailing year
  from 1992-Q4. FRED has no such series.
* The balance of payments (``payments_quarters``): the IMF's (BPM6), quarterly
  from 2005-Q1, not seasonally adjusted, in U.S. dollars; credits less debits
  equal the current account in all 86 quarters. Into yuan at each quarter's
  mean of the daily rate (FRED ``DEXCHUS``, from 1981-01-02).
* Consumer prices (``fetch_consumer_prices``): the IMF's index, all items,
  2010 = 100, monthly from 1986-01, not seasonally adjusted. ⚠ July 2020 is
  wrong in it: its fall of 0.36 % on the month where the National Bureau of
  Statistics published a rise of 0.6 (12 months: 1.76 against 2.7). June's
  figure times 1.006 is drawn in its place, as long as the IMF's stands more
  than ``CPI_WRONG_BY`` from that; the bake keeps the IMF's.
* Population (``fetch_population``): the World Bank's midyear estimates on FRED
  (``POPTOTCNA647NWDB``), yearly from 1960, each year dated by its middle.

No mortgage rate, no market real yield, no quote during the day; no inflation
target of a central bank's, so no yield less target, and a yield less later
inflation ends where its term's years do (``targets``).

Every series is baked, so a drawing asks for its recent part alone.
"""
from __future__ import annotations

import pandas as pd

from .baked import newest_bake, read_series
from .bis_data import bis_policy_series
from .config import (
    CN_BUDGET_INTEREST_COLUMN,
    CN_DEBT_COLUMN,
    CN_IMF_DEBT_COLUMN,
    CN_INTEREST_COLUMN,
    COMPONENT_LETTERS,
    DATE_COLUMN,
    GDP_COLUMN,
    PlotConfig,
    component_column,
    nation_by_key,
)
from .fx import FX_CNY_PER_USD
from .http import PUBLISHED_BAKE_OF, downloads_of
from .imf_data import (
    IMF_BAKED_SOURCE,
    IMF_BOP_FLOW,
    IMF_OPERATIONS_FLOW,
    IMF_QUARTERLY_ACCOUNTS_FLOW,
    imf_consumer_prices,
    imf_frame,
    imf_payments_keys,
    imf_payments_quarters,
)
from .us_data import fred_midyear_population, fred_quarter_ends, fred_rates

# FRED: general government's debt as the IMF estimates it (the BIS's, billions of yuan); the population (persons, yearly).
CN_IMF_DEBT_SERIES = "QCNGANXDCA"
CN_POPULATION_SERIES = "POPTOTCNA647NWDB"
CN_FRED_SERIES = (CN_IMF_DEBT_SERIES, CN_POPULATION_SERIES)
_BILLION = 1e9

# The BIS's daily "policy rate" of China (``bis_data``), its key of ``WS_CBPOL``, and the loan prime rate's first day in it.
CN_POLICY_KEY = "D.CN"
LOAN_PRIME_RATE_FROM = pd.Timestamp("2019-08-20")

# The IMF's (``imf_data``): the consumer price index's key; GDP's; and the nation's code in the balance of payments' keys.
CN_CPI_KEY = "CHN.CPI._T.SRP_IX.M"
CN_GDP_KEY = "CHN.B1GQ.V.NSA.XDC.Q"
CN_PAYMENTS_COUNTRY = "CHN"
CN_PAYMENTS_EARLIEST = pd.Timestamp("2005-01-01")
# The interest the central ("f") and the local ("m") general budget pay, yearly, the cost of issuing the debt in it.
CN_INTEREST_KEYS = {"f": "CHN.S1311B.G2M.G24_T.XDC.A", "m": "CHN.S1313MIXED.G2M.G24_T.XDC.A"}
# Every series of the IMF's read but consumer prices, by dataflow, the keys one request asks (for the bake).
CN_IMF_READ: dict[str, tuple[str, ...]] = {
    IMF_QUARTERLY_ACCOUNTS_FLOW: (CN_GDP_KEY,), IMF_BOP_FLOW: imf_payments_keys(CN_PAYMENTS_COUNTRY),
    IMF_OPERATIONS_FLOW: tuple(CN_INTEREST_KEYS.values()),
}
# The month whose figure is wrong in the IMF's index, the published rise on the month before it (the National Bureau of
# Statistics', 0.6 %), and how far from it (a share) the IMF's must stand to be replaced: it stands 0.95 % under it.
CPI_WRONG_MONTH = pd.Timestamp("2020-07-01")
CPI_WRONG_MONTH_ROSE = 1.006
CPI_WRONG_BY = 0.005

# The Ministry of Finance's figures, by their baked files' names (``ratesplot/data/mofcn/``; ``mofcn_data`` reads them for
# the bake alone): the yield curve's terms, daily.
MOFCN_BAKED_SOURCE = "mofcn"
MOFCN_YIELD_SERIES = {
    "3-Month": "YIELD.3M", "6-Month": "YIELD.6M",
    **{f"{years}-Year": f"YIELD.{years}Y" for years in (1, 2, 3, 5, 7, 10, 30)},
}
CN_YIELDS_EARLIEST = pd.Timestamp("2006-03-01")
# What local governments owe at the quarters' ends, and the interest they paid on their special debt by the year's last day, in yuan.
MOFCN_LOCAL_DEBT = "DEBT.LOCAL"
MOFCN_SPECIAL_INTEREST = "INTEREST.LOCAL.SPECIAL"
MOFCN_SERIES_READ = (*MOFCN_YIELD_SERIES.values(), MOFCN_LOCAL_DEBT, MOFCN_SPECIAL_INTEREST)

# The World Bank's Quarterly Public Sector Debt (``ratesplot/data/qpsd/``; ``qpsd_data`` reads it for the bake alone): the
# central government's gross debt at nominal value, all its instruments, in yuan.
QPSD_BAKED_SOURCE = "qpsd"
CENTRAL_DEBT_CODE = "CHN.DP.DOD.DECT.CR.CG"
# The quarters it lacks, typed from the ministry's own figures, which its others equal to the billion (11 compared), and
# drawn only where it has none: the end of 2022 from the China Statistical Yearbook 2025, table 7-7 (258,692.76 of 10^8 yuan;
# https://www.stats.gov.cn/sj/ndsj/2025/html/C07-07.jpg: 255,591.55 at home and 3,101.21 abroad), and the end of 2026-Q2 from
# the ministry's "Central Government Operations and Debt" of 2026-10 (43,926.2 billion yuan;
# https://gks.mof.gov.cn/tongjishuju/202611/P020261125523880642855.pdf: 43,424.5 at home and 501.7 abroad). Read 2026-12-24.
CENTRAL_DEBT_TYPED = {"2022-12-31": 25_869_276_000_000.0, "2026-06-30": 43_926_200_000_000.0}

# The general budgets' interest after the IMF's last year, in 10^8 yuan, as (interest, the cost of issuing the debt), the
# central ("f") and the local ("m") budget's: the China Statistical Yearbook's table 7-3, "债务付息支出" and "债务发行费用支出",
# of the year after (https://www.stats.gov.cn/sj/ndsj/2026/html/C07-03.jpg for 2025), read 2026-12-24; each pair adds up to the
# table's national figure. 2021's equal the IMF's to the last figure given, and stand here for ``tools/check_sources.py`` to
# compare. ⚠ Typed by hand: the tables are pictures, so each autumn's new one is to be added.
BUDGET_INTEREST_TYPED = {
    2021: {"f": (5867.69, 40.79), "m": (4579.56, 24.38)},
    2022: {"f": (6523.99, 43.61), "m": (4828.66, 21.11)},
    2023: {"f": (6945.96, 54.10), "m": (4886.88, 29.80)},
    2024: {"f": (7573.15, 50.04), "m": (5297.01, 19.10)},
    2025: {"f": (8193.61, 61.85), "m": (5292.87, 23.08)},
}

# The first observation of each input but the yields, for the coverage warning.
CN_SERIES_EARLIEST = {
    "Official debt (Ministry of Finance of China, World Bank)": pd.Timestamp("2016-12-31"),
    "TTM Nominal GDP (IMF)": pd.Timestamp("1992-12-31"),
    "Interest (IMF, the general budgets' alone to 2017)": pd.Timestamp("2005-12-31"),
}
CN_IMF_DEBT_EARLIEST = {"Debt, IMF estimate (BIS, year ends)": pd.Timestamp("1995-12-31")}


def series_earliest(config: PlotConfig) -> dict[str, pd.Timestamp]:
    """Return the first observation of China's inputs, by name, for the coverage warning: the chosen yields it has, then the rest."""
    earliest = {
        f"{column} Yield (Ministry of Finance of China)": CN_YIELDS_EARLIEST
        for column in config.fetched_yield_columns if column in MOFCN_YIELD_SERIES
    }
    chosen = nation_by_key("cn").view("debt_aggregates", config.debt_aggregates)
    official = {name: day for name, day in CN_SERIES_EARLIEST.items() if "gross" in chosen or not name.startswith("Official debt")}
    return {**earliest, **official, **(CN_IMF_DEBT_EARLIEST if "imf" in chosen else {})}


# ---------------------------------------------------------------------------
# The Ministry of Finance's: from their bake alone
# ---------------------------------------------------------------------------


def mofcn_series(code: str) -> pd.Series:
    """Return one of the Ministry of Finance's series as baked, its last values with it: never asked of the ministry, whatever is missing (raises where nothing is baked).

    A yield's days since the bake of this copy of the program are the daily
    job's, read from GitHub (``baked.newest_bake``): a day's curve is there
    from the second morning after it, UTC.
    """
    if code in MOFCN_YIELD_SERIES.values():
        values = newest_bake(MOFCN_BAKED_SOURCE, code, f"China's Ministry of Finance {code}", PUBLISHED_BAKE_OF.format(what="China's bond yields"),
                             newer_after=pd.DateOffset(days=2))
    else:
        values = read_series(MOFCN_BAKED_SOURCE, code)
    if values is None or values.dropna().empty:
        raise ValueError("not in the program's history, and China's Ministry of Finance is not asked")
    return values.dropna()


@downloads_of("Ministry of Finance of China government bond yields, baked")
def fetch_yields(config: PlotConfig) -> pd.DataFrame:
    """Return China's chosen yields, date-indexed and trimmed to the window: the ministry's curve, a value a working day at each term.

    Every term has every day, so none is carried over another's (as
    Australia's are); a term that is not baked is left out, with a warning.
    """
    absent = [column for column in config.yield_columns if column not in MOFCN_YIELD_SERIES]
    if absent and len(absent) < len(config.yield_columns):  # none left: plotting._warn_no_yields
        print(f"  Note: no Chinese {', '.join(absent)} yield; the Chinese chart is drawn without it.")
    columns: dict[str, pd.Series] = {}
    for column in config.fetched_yield_columns:
        if column not in MOFCN_YIELD_SERIES:
            continue
        try:
            columns[column] = mofcn_series(MOFCN_YIELD_SERIES[column])
        except Exception as exc:
            print(f"  Warning: the Chinese {column} yield unavailable ({exc}); not drawn.")
    if not columns:
        return pd.DataFrame()
    return pd.concat(columns, axis=1).sort_index().rename_axis(DATE_COLUMN).loc[config.start : config.end]


# ---------------------------------------------------------------------------
# Debt, GDP, interest, the levels and the population
# ---------------------------------------------------------------------------


@downloads_of("FRED debt")
def _imf_debt() -> pd.Series:
    """General government's debt as the IMF's staff estimate it, in yuan, dated by the quarter's end, from 1995-Q4: the BIS's, on FRED."""
    return fred_quarter_ends(CN_IMF_DEBT_SERIES, _BILLION)


def central_debt() -> pd.Series:
    """Return the central government's debt, in yuan, dated by the quarter's end, from 2009-Q4: the World Bank's as baked, and ``CENTRAL_DEBT_TYPED`` where it has no figure; raises if it is not baked."""
    values = read_series(QPSD_BAKED_SOURCE, CENTRAL_DEBT_CODE)
    if values is None or values.dropna().empty:
        raise ValueError("not in the program's history, and no drawing asks the World Bank for it")
    typed = pd.Series({pd.Timestamp(day): value for day, value in CENTRAL_DEBT_TYPED.items()}, dtype=float)
    return pd.concat([values.dropna(), typed.loc[~typed.index.isin(values.dropna().index)]]).sort_index().rename_axis(DATE_COLUMN)


def _official_debt() -> pd.Series:
    """The official debt, in yuan: the central government's and local governments', at each quarter's end that has both."""
    return (central_debt() + mofcn_series(MOFCN_LOCAL_DEBT)).dropna()


def fetch_debt(config: PlotConfig) -> pd.DataFrame | None:
    """Return the chosen aggregate debts of general government (``--aggregate:LIST``): the official one, the default, and the IMF staff's estimate; one whose source fails, or is not baked, is left out, with a warning."""
    if not config.include_debt:
        return None
    chosen = nation_by_key("cn").view("debt_aggregates", config.debt_aggregates)
    parts: list[pd.Series] = []
    for item, column, read, source in (
        ("gross", CN_DEBT_COLUMN, _official_debt, "Ministry of Finance of China and World Bank (Chinese official debt)"),
        ("imf", CN_IMF_DEBT_COLUMN, _imf_debt, f"FRED {CN_IMF_DEBT_SERIES} (Chinese debt, the IMF's estimate)"),
    ):
        if item not in chosen:
            continue
        try:
            parts.append(read().rename(column))
        except Exception as exc:
            print(f"  Warning: {source} unavailable ({exc}); not drawn.")
    return pd.concat(parts, axis=1).sort_index() if parts else None


@downloads_of("IMF GDP")
def fetch_gdp(config: PlotConfig) -> pd.DataFrame | None:
    """Return trailing-twelve-month nominal GDP, in yuan, dated by the last quarter's end: four quarters' sums of the IMF's, from 1992-Q4; None, with a warning, if the IMF fails with nothing baked."""
    if not config.needs_gdp:
        return None
    try:
        quarters = imf_frame(IMF_QUARTERLY_ACCOUNTS_FLOW, [CN_GDP_KEY])[CN_GDP_KEY].dropna()
    except Exception as exc:
        print(f"  Warning: IMF {CN_GDP_KEY} (Chinese GDP) unavailable ({exc}); not drawn.")
        return None
    return quarters.rolling(4, min_periods=4).sum().dropna().rename(GDP_COLUMN).to_frame()


def budget_interest(letter: str) -> pd.Series:
    """Return the interest one level's general budget pays each year, the cost of issuing its debt in it, in yuan, dated by the year's last day: the IMF's as baked (from 2002; a year of none left out), then ``BUDGET_INTEREST_TYPED``'s years after its last; ``letter`` "f" or "m". Raises if the IMF's is not baked."""
    values = read_series(IMF_BAKED_SOURCE, CN_INTEREST_KEYS[letter])
    if values is None or values.dropna().empty:
        raise ValueError("not in the program's history")
    values = values.dropna()
    later = {pd.Timestamp(year, 12, 31): round(sum(levels[letter]) * 1e8) for year, levels in BUDGET_INTEREST_TYPED.items() if year > values.index[-1].year}
    values = pd.concat([values, pd.Series(later, dtype=float)]).rename_axis(DATE_COLUMN)
    return values.loc[values > 0]


# General government's interest is drawn from here, the first year the IMF gives it as such.
CN_INTEREST_FROM = pd.Timestamp("2005-12-31")


@downloads_of("IMF, statistical yearbook and Ministry of Finance of China interest paid, baked")
def fetch_interest(config: PlotConfig) -> pd.DataFrame | None:
    """Return each year's interest paid, in yuan, at its last day: general government's (``CN_INTEREST_COLUMN``) in the years the interest on local governments' special debt is known, from 2018, and the general budgets' alone (``CN_BUDGET_INTEREST_COLUMN``) from 2005 to the first of them, whose own figure it keeps so that the line runs up to it.

    Without the special debt's the general budgets' alone, whole, with a
    warning; None, with one, without the budgets'.
    """
    if not config.include_interest:
        return None
    try:
        budgets = (budget_interest("f") + budget_interest("m")).dropna().loc[CN_INTEREST_FROM:]
    except Exception as exc:
        print(f"  Warning: IMF {', '.join(CN_INTEREST_KEYS.values())} (China's interest) unavailable ({exc}); not drawn.")
        return None
    try:
        whole = (budgets + mofcn_series(MOFCN_SPECIAL_INTEREST)).dropna()
    except Exception as exc:
        print(f"  Warning: Ministry of Finance of China interest on local governments' special debt unavailable ({exc}); the general budgets' interest alone is drawn.")
        return budgets.rename(CN_BUDGET_INTEREST_COLUMN).to_frame()
    return pd.concat([whole.rename(CN_INTEREST_COLUMN), budgets.loc[: whole.index[0]].rename(CN_BUDGET_INTEREST_COLUMN)], axis=1).sort_index()


@downloads_of("Ministry of Finance of China, World Bank and IMF debt and interest by level of government, baked")
def fetch_components(config: PlotConfig) -> pd.DataFrame | None:
    """Return debt and interest by level of government (--debt:LETTERS): central government's debt by the quarter and its budget's interest by the year; local governments' debt, and their interest in the years their special debt's is known; a level whose series is not baked is left out, with a warning."""
    readers = {
        ("debt", "f"): central_debt, ("debt", "m"): lambda: mofcn_series(MOFCN_LOCAL_DEBT),
        ("interest", "f"): lambda: budget_interest("f"),
        ("interest", "m"): lambda: (budget_interest("m") + mofcn_series(MOFCN_SPECIAL_INTEREST)).dropna(),
    }
    columns: list[pd.Series] = []
    for letter in COMPONENT_LETTERS:
        for kind, include in (("debt", config.include_debt), ("interest", config.include_interest)):
            if letter not in config.components or not include or (kind, letter) not in readers:
                continue
            try:
                columns.append(readers[kind, letter]().rename(component_column(kind, letter)))
            except Exception as exc:
                print(f"  Warning: China's {kind} (level {letter}) unavailable ({exc}); not drawn.")
    return pd.concat(columns, axis=1).sort_index() if columns else None


@downloads_of("FRED population")
def fetch_population() -> pd.Series | None:
    """Return China's population for -p: the World Bank's midyear estimates (FRED), each year dated by its middle, as Japan's; None, with a warning, if FRED fails with nothing baked."""
    try:
        return fred_midyear_population(CN_POPULATION_SERIES)
    except Exception as exc:
        print(f"  Warning: FRED {CN_POPULATION_SERIES} (Chinese population) unavailable ({exc}); not drawn.")
        return None


# ---------------------------------------------------------------------------
# The BIS's lending rate; the IMF's balance of payments and consumer prices
# ---------------------------------------------------------------------------


def lending_rates() -> tuple[pd.Series, pd.Series]:
    """Return China's one-year benchmark lending rate, 1996-01-01 to 2019-08-19, and its one-year loan prime rate from 2019-08-20, as the BIS joins them (``bis_data.bis_policy_series``: the bake, then the last two months asked)."""
    values = bis_policy_series(CN_POLICY_KEY).dropna()
    return values.loc[values.index < LOAN_PRIME_RATE_FROM], values.loc[values.index >= LOAN_PRIME_RATE_FROM]


def payments_quarters(item: str) -> tuple[pd.Series, pd.Series]:
    """China's credits and debits of pair ``item``, each a quarter's flow in yuan at the quarter's mean of the daily rate, dated by its last day (the IMF's items added up); a quarter lacking any item is left out."""
    return imf_payments_quarters(CN_PAYMENTS_COUNTRY, item, fred_rates(FX_CNY_PER_USD).resample("QE").mean().dropna())


def with_wrong_month_mended(index: pd.Series) -> pd.Series:
    """The IMF's index with ``CPI_WRONG_MONTH``'s figure replaced by the month before's times the published rise (``CPI_WRONG_MONTH_ROSE``), only where the IMF's stands more than ``CPI_WRONG_BY`` from that: once the IMF mends it, its own."""
    before = CPI_WRONG_MONTH - pd.DateOffset(months=1)
    if CPI_WRONG_MONTH not in index.index or before not in index.index:
        return index
    published = index[before] * CPI_WRONG_MONTH_ROSE
    if abs(index[CPI_WRONG_MONTH] / published - 1) <= CPI_WRONG_BY:
        return index
    mended = index.copy()
    mended[CPI_WRONG_MONTH] = published
    return mended


@downloads_of("IMF consumer prices")
def fetch_consumer_prices() -> pd.Series:
    """Return China's consumer price index (2010 = 100), monthly from 1986-01, not seasonally adjusted: the IMF's bake and recent part (revised: 24 months), its July 2020 mended (``with_wrong_month_mended``)."""
    return with_wrong_month_mended(imf_consumer_prices(CN_CPI_KEY))
