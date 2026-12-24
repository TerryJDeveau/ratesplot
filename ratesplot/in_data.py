"""India (batch 14.3, decision 264), its first stage: its readers, FRED's series, the BIS's and the IMF's, on hosts the program already asks.

Its 10-year yield is a monthly average, as Norway's and South Korea's. The
sources, surveyed 2026-12-24 (``G:\\Research\\Claude\\ratesplot_s143_india``:
``survey.md``); amounts in rupees. The Reserve Bank of India's own pages, the
Controller General of Accounts' and the clearing corporation's are not asked,
and nothing of theirs is baked: whether they may be is Terry's to decide.

* The 10-year yield (``fetch_yields``): the OECD's long-term rate on FRED
  (``INDIRLTLT01STM``), a monthly average dated by each month's first day, from
  2011-12; before it the IMF's rate of a government bond on FRED
  (``INTGSBINM193N``) from 2005-01, joined as it is: over the 66 months both
  have it is 0.09 point from the OECD's on average, 0.45 at most, and +0.04 above
  it over the first twelve. Nothing before 2005: the IMF gives no figure from
  1986 to 2004, and those before that are of a bond it doesn't name.
* The policy rate (``policy_rates``): the BIS's daily series
  (``bis_data.bis_policy_series``) from 1946-01-01, two rates of the Reserve Bank
  of India's joined, in the BIS's words: "From 3 Apr 2001 onwards: official repo
  overnight rate; from 1 Jan 1946 to 2 Apr 2001" the Bank Rate, India having no
  single policy rate before 2001. Drawn as those two parts, the step from 7 %
  to 8.5 % where one gives way to the other. ⚠ India's days reach the BIS weeks
  late (on 2026-12-22 they ended with 2026-10-19), so its newest change may not
  be drawn yet: the line ends with its days, never carried on.
* No overnight rate: the call rate is published by the Reserve Bank alone.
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
* Consumer prices (``fetch_consumer_prices``): the IMF's index, all items,
  2024 = 100, monthly from 1957-01, not seasonally adjusted: the industrial
  workers' index to 2011-11, the combined index of all India from 2011-12, so
  the 12-month rises of 2011-12 to 2012-11 compare the two.
* Population (``fetch_population``): the World Bank's midyear estimates on FRED
  (``POPTOTINA647NWDB``), yearly from 1960, each year dated by its middle.

No interest paid and no level of government: general government's and the
states' are published by the Reserve Bank alone (the IMF lists general
government without a figure). No mortgage rate, the same. No quote during the
day extends the yield, as none extends the other nations' monthly averages.

Every series is baked, so a drawing asks for its recent part alone; the two
that have stopped (``STOPPED``) are read from their bake alone.
"""
from __future__ import annotations

import pandas as pd

from .bis_data import bis_policy_series
from .config import DATE_COLUMN, GDP_COLUMN, IN_DEBT_COLUMN, PlotConfig
from .de_data import YIELD_HISTORY_ATTR
from .fx import FX_INR_PER_USD
from .http import downloads_of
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
# The older yield is drawn from here, a 10-year bond's (it is nearest that of the maturities it was measured against), to
# the month before the OECD's first.
IN_YIELD_EARLIEST = {"10-Year": pd.Timestamp("2005-01-01")}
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

# The first observation of each input but the yield, for the coverage warning.
IN_SERIES_EARLIEST = {
    "Debt at face value (BIS, measured each 31 March)": pd.Timestamp("1981-03-31"),
    "TTM Nominal GDP (FRED NGDPNSAXDCINQ, the OECD's to 2004)": pd.Timestamp("1997-03-31"),
}


def series_earliest(config: PlotConfig) -> dict[str, pd.Timestamp]:
    """Return the first observation of India's inputs, by name, for the coverage warning: the chosen yields it has, then the rest."""
    earliest = {
        f"{column} Yield (OECD, monthly average)": IN_YIELD_EARLIEST[column]
        for column in config.fetched_yield_columns if column in IN_YIELD_SERIES
    }
    return {**earliest, **IN_SERIES_EARLIEST}


# ---------------------------------------------------------------------------
# FRED's: the yield, debt, GDP, the population and the rupee
# ---------------------------------------------------------------------------


def _ten_year() -> pd.Series:
    """The 10-year yield, monthly: the OECD's, and before its first month the IMF's from 2005-01, not shifted; the OECD's alone, with a warning, if the older one fails."""
    code = IN_YIELD_SERIES["10-Year"]
    newer = fred_rates(code)
    try:
        older = fred_rates(IN_OLDER_YIELD_SERIES, stopped=STOPPED[IN_OLDER_YIELD_SERIES])
    except Exception as exc:
        print(f"  Warning: FRED {IN_OLDER_YIELD_SERIES} (Indian 10-Year yield before {newer.index[0]:%Y-%m}) unavailable ({exc}); not drawn.")
        return newer
    return pd.concat([older.loc[(older.index >= IN_YIELD_EARLIEST["10-Year"]) & (older.index < newer.index[0])], newer]).rename_axis(DATE_COLUMN)


@downloads_of("Indian yields")
def fetch_yields(config: PlotConfig) -> pd.DataFrame:
    """Return India's 10-year yield, where chosen, date-indexed and trimmed to the window: monthly averages, the OECD's and before them the IMF's (FRED).

    ``attrs[YIELD_HISTORY_ATTR]`` gives its last month, so that all of it is
    drawn as steps, as Norway's is (``plotting.add_stepped_yield_lines``). If
    FRED fails with nothing baked, no yield, with a warning.
    """
    chosen = [column for column in config.fetched_yield_columns if column in IN_YIELD_SERIES]
    absent = [column for column in config.yield_columns if column not in IN_YIELD_SERIES]
    if absent and len(absent) < len(config.yield_columns):  # none left: plotting._warn_no_yields
        print(f"  Note: no Indian {', '.join(absent)} yield; the Indian chart is drawn without it.")
    if not chosen:
        return pd.DataFrame()
    try:
        values = _ten_year()
    except Exception as exc:
        print(f"  Warning: FRED {IN_YIELD_SERIES['10-Year']} (Indian 10-Year yield) unavailable ({exc}); not drawn.")
        return pd.DataFrame()
    frame = values.rename("10-Year").to_frame().loc[config.start : config.end]
    frame.attrs[YIELD_HISTORY_ATTR] = {"10-Year": values.index[-1]}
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


def fetch_interest(config: PlotConfig) -> None:
    """India's interest paid: none in this stage (decision 264); a note where it is chosen, and None."""
    if config.include_interest:
        print("  Note: India's interest paid is published by the Reserve Bank of India alone, which is not asked; the Indian chart is drawn without it.")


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
    """Return the Reserve Bank of India's Bank Rate, 1946-01-01 to 2001-04-02, and its repo rate from 2001-04-03, as the BIS joins them.

    The bake, then the last two months asked (``bis_data.bis_policy_series``).
    """
    values = bis_policy_series(IN_POLICY_KEY).dropna()
    return values.loc[values.index < REPO_RATE_FROM], values.loc[values.index >= REPO_RATE_FROM]


def payments_quarters(item: str) -> tuple[pd.Series, pd.Series]:
    """India's credits and debits of pair ``item``, each a quarter's flow in rupees at the quarter's mean of the daily rate, dated by its last day (the IMF's items added up); a quarter lacking any item is left out."""
    return imf_payments_quarters(IN_PAYMENTS_COUNTRY, item, fred_rates(FX_INR_PER_USD).resample("QE").mean().dropna())


@downloads_of("IMF consumer prices")
def fetch_consumer_prices() -> pd.Series:
    """Return India's consumer price index (2024 = 100), monthly from 1957-01, not seasonally adjusted: the IMF's bake and recent part (revised: 24 months)."""
    return imf_consumer_prices(IN_CPI_KEY)
