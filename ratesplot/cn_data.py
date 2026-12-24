"""China (batch 14.3, decisions 271 and 272): its readers, FRED's series, the BIS's and the IMF's, on hosts the program already asks, and the Ministry of Finance's from their bake alone.

The sources, surveyed 2026-12-24 (``G:\\Research\\Claude\\ratesplot_s143_china``:
``survey.md``); amounts in yuan. ⚠ No drawing asks the ministry anything
(Terry, 2026-12-24): its figures (``mofcn_series``) are what the bake holds
(``ratesplot/data/mofcn/``, read by ``mofcn_data``), and one not there is left
out, with a warning. The People's Bank of China's site, closed to programs by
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
  the loan prime rate at the end of 2026, so the curve is never called a policy
  rate, nor compared with other nations' (``compare``). The BIS gives no day
  from 2025-03-20 to 2025-04-19: the rate, 3.1 % before and after, is drawn
  across. The line ends with the BIS's last day.
* The overnight rate: none on a source a program may read. ⚠ FRED's "Call
  Money/Interbank Rate" of China (``IRSTCI01CNM156N``) is the People's Bank's
  lending rate to banks under another name (equal to FRED's discount rate,
  ``INTDSRCNM193N``, in all 423 months both have), not read.
* The IMF's estimate of the debt (``_imf_debt``): the BIS's total credit to
  general government at nominal value on FRED (``QCNGANXDCA``), billions of
  yuan, at each quarter's end from 1995-Q4. ⚠ It is the IMF staff's
  yearly figure (the World Economic Outlook's), the quarters between on a
  straight line and those after the last year end on the way to the IMF's
  forecast; it takes in, beside the governments' own debt, about 60 % of what
  the local governments' financing vehicles owe, by the staff's judgement, and
  what it counts changed in 2016 (up 9.3 trillion yuan in that year, the
  official debt 1.9).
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

from .baked import read_series
from .bis_data import bis_policy_series
from .config import CN_IMF_DEBT_COLUMN, DATE_COLUMN, GDP_COLUMN, PlotConfig
from .fx import FX_CNY_PER_USD
from .http import downloads_of
from .imf_data import IMF_BOP_FLOW, IMF_QUARTERLY_ACCOUNTS_FLOW, imf_consumer_prices, imf_frame, imf_payments_keys, imf_payments_quarters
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
# Every series of the IMF's read but consumer prices, by dataflow, the keys one request asks (for the bake).
CN_IMF_READ: dict[str, tuple[str, ...]] = {
    IMF_QUARTERLY_ACCOUNTS_FLOW: (CN_GDP_KEY,), IMF_BOP_FLOW: imf_payments_keys(CN_PAYMENTS_COUNTRY),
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

# The first observation of each input but the yields, for the coverage warning.
CN_SERIES_EARLIEST = {
    "Debt, IMF estimate (BIS, year ends)": pd.Timestamp("1995-12-31"),
    "TTM Nominal GDP (IMF)": pd.Timestamp("1992-12-31"),
}


def series_earliest(config: PlotConfig) -> dict[str, pd.Timestamp]:
    """Return the first observation of China's inputs, by name, for the coverage warning: the chosen yields it has, then the rest."""
    earliest = {
        f"{column} Yield (Ministry of Finance of China)": CN_YIELDS_EARLIEST
        for column in config.fetched_yield_columns if column in MOFCN_YIELD_SERIES
    }
    return {**earliest, **CN_SERIES_EARLIEST}


# ---------------------------------------------------------------------------
# The Ministry of Finance's: from their bake alone
# ---------------------------------------------------------------------------


def mofcn_series(code: str) -> pd.Series:
    """Return one of the Ministry of Finance's series as baked, its last values with it: never asked of the ministry, whatever is missing (raises where nothing is baked)."""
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
# FRED's debt and population; the IMF's GDP
# ---------------------------------------------------------------------------


@downloads_of("FRED debt")
def _imf_debt() -> pd.Series:
    """General government's debt as the IMF's staff estimate it, in yuan, dated by the quarter's end, from 1995-Q4: the BIS's, on FRED."""
    return fred_quarter_ends(CN_IMF_DEBT_SERIES, _BILLION)


def fetch_debt(config: PlotConfig) -> pd.DataFrame | None:
    """Return general government's debt as the IMF's staff estimate it (``_imf_debt``); None, with a warning, if FRED fails with nothing baked."""
    if not config.include_debt:
        return None
    try:
        return _imf_debt().rename(CN_IMF_DEBT_COLUMN).to_frame()
    except Exception as exc:
        print(f"  Warning: FRED {CN_IMF_DEBT_SERIES} (Chinese debt, the IMF's estimate) unavailable ({exc}); not drawn.")
        return None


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


def fetch_interest(config: PlotConfig) -> pd.DataFrame | None:
    """China's interest paid: none drawn; a note where it is chosen, and None."""
    if config.include_interest:
        print("  Note: China's interest paid is not read; the Chinese chart is drawn without it.")
    return None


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
