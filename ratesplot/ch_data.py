"""Switzerland (batch 14.3): its readers. The Swiss National Bank's figures as the daily job bakes them (``snb_data``), FRED's, Eurostat's, the IMF's and the BIS's, amounts in Swiss francs.

The sources, surveyed 2026-12-26 (``G:\\Research\\Claude\\ratesplot_s143_swiss``:
``survey.md``, every answer in its ``data``).

* Yields (``fetch_yields``) of the Confederation's bonds at eight terms, 1 to 30
  years, from 1988-01-04 (the 30-year from 1997-12-29): the Swiss National Bank's
  spot rates, which it works out from the bonds' prices of 11:00 by a curve
  (Nelson, Siegel and Svensson's), so a yield of just that term with no coupon,
  not a bond's own. Mondays and month ends alone to 1997, daily from 1998. The
  bank publishes them once a month. ⚠ So only the 10-year is carried on past the
  last month's end, from the bank's feed (``snb_data.FEED_CODE``), until the cube
  takes its days' place.
* The 10-year before 1988 (``OLDER_YIELD``): the OECD's monthly one on FRED, from
  1955-01, drawn across each month; since 1988 it is the bank's at each month's
  end, to 0.005. Every term has been below zero: the short ones first in 2011, the
  10-year from 2015 to 2022.
* The policy rate (``policy_rates``), in three parts: the discount rate to 1999
  and the middle of the bank's target range for the three-month Libor from
  2000-01-03, as the BIS joins them; the SNB policy rate, the bank's own series,
  from 2019-06-13. The BIS's and the bank's are equal on every day since.
* ⚠ No overnight rate: SARON is SIX's, and the bank's terms let nobody take it from
  the bank's pages; the call money rate on FRED (``IRSTCI01CHM156N``) stands a
  quarter of a point under the policy rate, and up to 2.9 away, so it would
  mislead.
* Mortgage rates (``mortgage_rates``): the mean of the rates the banks publish for
  new loans, variable from 1980-01 and fixed for 2, 3, 5 and 10 years from
  2007-12, at each month's end, drawn across the month. ⚠ Asked, not paid.
* Consumer prices (``fetch_consumer_prices``): the IMF's index (``CH_CPI_KEY``),
  December 2025 = 100, monthly from 1955-01, not seasonally adjusted.
* GDP (``fetch_gdp``): Eurostat's quarters, a quarter's own, not adjusted, four
  summed from 1995-Q4; before them the IMF's World Economic Outlook, by the year
  from 1980 (``OLDER_GDP_KEY``), from its bake alone. ⚠ That holds forecasts too:
  nothing after 1994 is baked or read.
* Debt (``fetch_debt``): general government's as the BIS gives it on FRED
  (``CH_DEBT_SERIES``), nominal, from the end of 1990. ⚠ To 2007 its quarters lie on
  a straight line between the year ends, so only the year ends are drawn; from
  2008-Q1 every quarter.
* Interest (``fetch_interest``): general government's, accrued, Eurostat's
  quarters, four summed from 1995-Q4.
* The levels (``fetch_components``), the Confederation, the cantons and the
  municipalities: the debt securities and loans they owe, the IMF's yearly balance
  sheets, at each year's end from 1990; their interest over four quarters,
  Eurostat's, from 1995-Q4. ⚠ The debts add up to 4 % less to 9 % more than general
  government's by the BIS, 1 % less at the end of 2025, what the levels owe each
  other being in them and the social security funds' not; the interest comes to 97
  to 100 % of general government's, the rest the social security funds'.
* The balance of payments (``payments_quarters``): the bank's, in francs, by the
  quarter from 1983-Q1.
* Population (``fetch_population``): the World Bank's midyear estimates on FRED.
* No inflation target: the bank calls a rise of consumer prices of less than 2 % a
  year price stability, and aims at no figure in it.

⚑ No drawing asks the Swiss National Bank (``snb_data`` says why). It is named in the
message log (``_name_the_bank``), the help, a data file and a picture's properties
(``export``), and beside the baked files.
"""
from __future__ import annotations

from collections.abc import Callable

import pandas as pd

from .baked import read_series
from .bis_data import BIS_BAKED_SOURCE, bis_code, bis_policy_series
from .config import CH_DEBT_COLUMN, CH_INTEREST_COLUMN, CH_MARKET_DEBT_COLUMN, COMPONENT_LETTERS, DATE_COLUMN, GDP_COLUMN, SNB_NAMED, PlotConfig, component_column
from .de_data import GENERAL_GOVERNMENT, SWISS_GEO, YIELD_HISTORY_ATTR, eurostat_series
from .http import downloads_of, warn_once
from .imf_data import IMF_BAKED_SOURCE, IMF_BALANCE_SHEET_FLOW, IMF_OUTLOOK_FLOW, imf_consumer_prices, imf_frame
from .joins import ttm_sum
from .market_value import with_market_value
from .snb_data import FEED_CODE, MORTGAGES, PAYMENTS, POLICY_RATE, YIELDS, snb_series
from .us_data import FRED_BAKED_SOURCE, fred_midyear_population, fred_quarter_ends, fred_rates

# The bank's yield of each term, by its column; and the first day of each, for the coverage warning.
CH_YIELD_SERIES = {
    f"{years}-Year": YIELDS.code(("CHF", f"{years}J")) for years in (1, 2, 3, 5, 7, 10, 20, 30)
}
TEN_YEAR = "10-Year"
_YIELDS_FROM = pd.Timestamp("1988-01-04")
CH_YIELD_EARLIEST = {column: _YIELDS_FROM for column in CH_YIELD_SERIES} | {"30-Year": pd.Timestamp("1997-12-29"), TEN_YEAR: pd.Timestamp("1955-01-01")}

# FRED's: the 10-year before the bank's (the OECD's, percent, monthly); general government's debt (the BIS's, billions of
# francs); the population (persons, yearly). The franc's is ``fx``'s.
OLDER_YIELD = "IRLTLT01CHM156N"
CH_DEBT_SERIES = "QCHGANXDCA"
CH_POPULATION_SERIES = "POPTOTCHA647NWDB"
CH_FRED_SERIES = (OLDER_YIELD, CH_DEBT_SERIES, CH_POPULATION_SERIES)
_BILLION = 1e9
_MILLION = 1e6
# The first quarter of the debt the BIS has for itself: the ones before lie on straight lines between the year ends.
DEBT_QUARTERS_FROM = pd.Timestamp("2008-03-31")

# The BIS's daily policy rate of Switzerland (``bis_data``), its key of ``WS_CBPOL``; the first day of the bank's target range in
# it, and of the policy rate, from which the bank's own series is read.
CH_POLICY_KEY = "D.CH"
TARGET_RANGE_FROM = pd.Timestamp("2000-01-01")
POLICY_RATE_FROM = pd.Timestamp("2019-06-13")

# The bank's mortgage rates by their terms.
CH_MORTGAGE_SERIES = {term: MORTGAGES.code(("M", code)) for term, code in (("var", "MV"), ("2f", "20"), ("3f", "30"), ("5f", "50"), ("10f", "10"))}

# The IMF's (``imf_data``): consumer prices; GDP by the year, francs, and the last year of it read, Eurostat's four quarters
# beginning with 1995's; the debt securities and loans owed at each year's end by each level of government.
CH_CPI_KEY = "CHE.CPI._T.IX.M"
OLDER_GDP_KEY = "CHE.NGDP.A"
OLDER_GDP_TO = pd.Timestamp("1994-12-31")
_DEBT_KEY = "CHE.{sector}.BS.{item}.XDC.A"
_DEBT_ITEMS = ("F3_L_SP", "F4_L_SP")
CH_DEBT_SECTORS = {"f": ("S1311",), "p": ("S1312MIXED",), "m": ("S1313MIXED",), "n": ("S1312MIXED", "S1313MIXED")}
CH_DEBT_KEYS = tuple(_DEBT_KEY.format(sector=sector, item=item) for sector in ("S1311", "S1312MIXED", "S1313MIXED") for item in _DEBT_ITEMS)
# Every series of the IMF's read but consumer prices, by dataflow, the keys one request asks (for the bake).
CH_IMF_READ: dict[str, tuple[str, ...]] = {IMF_OUTLOOK_FLOW: (OLDER_GDP_KEY,), IMF_BALANCE_SHEET_FLOW: CH_DEBT_KEYS}

# Eurostat's sectors by level (``de_data.SWISS_SERIES_READ``).
CH_INTEREST_SECTORS = {"f": ("S1311",), "p": ("S1312",), "m": ("S1313",), "n": ("S1312", "S1313")}

# The balance of payments: each pair's parts (goods, services, primary and secondary income), and its first quarter's first day.
_PAYMENTS_PARTS = {"current": ("T0", "T4", "T7", "T9"), "trade": ("T0", "T4")}
_PAYMENTS_SIDES = ("E", "A")
CH_PAYMENTS_EARLIEST = pd.Timestamp("1983-01-01")

# The first observation of each input but the yields, for the coverage warning.
CH_SERIES_EARLIEST = {
    "General government debt (BIS, year ends to 2007)": pd.Timestamp("1990-12-31"),
    "TTM Nominal GDP (Eurostat, the IMF's years to 1994)": pd.Timestamp("1980-12-31"),
    "Interest payable (Eurostat, quarterly)": pd.Timestamp("1995-12-31"),
}


def series_earliest(config: PlotConfig) -> dict[str, pd.Timestamp]:
    """Return the first observation of Switzerland's inputs, by name, for the coverage warning: the chosen yields it has, then the rest."""
    yields = {
        f"{column} Yield ({'the OECD, then ' if column == TEN_YEAR else ''}Swiss National Bank)": CH_YIELD_EARLIEST[column]
        for column in config.fetched_yield_columns if column in CH_YIELD_EARLIEST
    }
    return {**yields, **CH_SERIES_EARLIEST}


def _name_the_bank() -> None:
    """Name the Swiss National Bank in the message log, once a drawing."""
    warn_once(f"  Note: Switzerland's bond yields, policy and mortgage rates and balance of payments are from the {SNB_NAMED}.")


# ---------------------------------------------------------------------------
# The yields and the rates
# ---------------------------------------------------------------------------


def _before(source: str, code: str, ask: Callable[[], pd.Series]) -> pd.Series:
    """A series drawn before another of its kind alone, from its bake, so with no request; asked by ``ask()`` where it is not baked."""
    held = read_series(source, code)
    return (ask() if held is None or held.empty else held).dropna()


def _ten_year() -> tuple[pd.Series, pd.Timestamp | None]:
    """The 10-year yield, and the last month of it that is the OECD's: the months to 1987, the bank's days, and since the cube's last those of its feed; without the older months or the feed, with a warning, what there is."""
    days = snb_series(CH_YIELD_SERIES[TEN_YEAR])
    parts = [days]
    try:
        since = snb_series(FEED_CODE)
        parts.append(since.loc[since.index > days.index[-1]])
    except Exception as exc:
        print(f"  Warning: the Swiss {TEN_YEAR} yield after {days.index[-1]:%Y-%m-%d} unavailable ({exc}); drawn to then.")
    months_to = None
    try:
        months = _before(FRED_BAKED_SOURCE, OLDER_YIELD, lambda: fred_rates(OLDER_YIELD))
        months = months.loc[months.index < _YIELDS_FROM.replace(day=1)]
        parts.insert(0, months)
        months_to = months.index[-1]
    except Exception as exc:
        print(f"  Warning: FRED {OLDER_YIELD} (the Swiss {TEN_YEAR} yield before {_YIELDS_FROM:%Y}) unavailable ({exc}); not drawn.")
    return pd.concat(parts).rename_axis(DATE_COLUMN), months_to


@downloads_of("Swiss National Bank bond yields, baked")
def fetch_yields(config: PlotConfig) -> pd.DataFrame:
    """Return Switzerland's chosen yields, date-indexed and trimmed to the window: the bank's by the day, and the 10-year's months before 1988 (``_ten_year``).

    ``attrs[YIELD_HISTORY_ATTR]`` gives the 10-year's last month, so that they
    are drawn as steps. No day is carried over another: the bank's Mondays and
    month ends of 1988 to 1997 are a week apart at most, and a longer gap than
    ``config.DAILY_YIELD_GAP`` is a break. A term with nothing to be had is left
    out, with a warning.
    """
    absent = [column for column in config.yield_columns if column not in CH_YIELD_SERIES]
    if absent and len(absent) < len(config.yield_columns):  # none left: plotting._warn_no_yields
        print(f"  Note: no Swiss {', '.join(absent)} yield; the Swiss chart is drawn without it.")
    columns: dict[str, pd.Series] = {}
    history: dict[str, pd.Timestamp] = {}
    for column in config.fetched_yield_columns:
        if column not in CH_YIELD_SERIES:
            continue
        try:
            if column == TEN_YEAR:
                columns[column], months_to = _ten_year()
                if months_to is not None:
                    history[column] = months_to
            else:
                columns[column] = snb_series(CH_YIELD_SERIES[column])
        except Exception as exc:
            print(f"  Warning: the Swiss {column} yield unavailable ({exc}); not drawn.")
    if not columns:
        return pd.DataFrame()
    _name_the_bank()
    frame = pd.concat(columns, axis=1).sort_index().rename_axis(DATE_COLUMN).loc[config.start : config.end]
    frame.attrs[YIELD_HISTORY_ATTR] = history
    return frame


def policy_rates() -> tuple[pd.Series, pd.Series, pd.Series]:
    """Return the bank's discount rate, daily from 1946-01-01 to 1999, the middle of its target range from 2000-01-03, both as the BIS joins them (from its bake alone), and its policy rate from 2019-06-13, its own series."""
    joined = _before(BIS_BAKED_SOURCE, bis_code(CH_POLICY_KEY), lambda: bis_policy_series(CH_POLICY_KEY))
    own = snb_series(POLICY_RATE.codes[0])
    _name_the_bank()
    middle = (joined.index >= TARGET_RANGE_FROM) & (joined.index < POLICY_RATE_FROM)
    return joined.loc[joined.index < TARGET_RANGE_FROM], joined.loc[middle], own.loc[own.index >= POLICY_RATE_FROM]


def mortgage_rates(term: str) -> pd.Series:
    """Return the mean of the rates the banks publish for a new mortgage of ``term`` at each month's end, each month dated by its first day."""
    values = snb_series(CH_MORTGAGE_SERIES[term])
    _name_the_bank()
    return values


@downloads_of("IMF consumer prices")
def fetch_consumer_prices() -> pd.Series:
    """Return Switzerland's consumer price index (December 2025 = 100), monthly from 1955-01, not seasonally adjusted: the IMF's bake and recent part (revised: 24 months)."""
    return imf_consumer_prices(CH_CPI_KEY)


# ---------------------------------------------------------------------------
# Debt, GDP, interest, the levels, the balance of payments and the population
# ---------------------------------------------------------------------------


@downloads_of("FRED debt")
def fetch_debt(config: PlotConfig) -> pd.DataFrame | None:
    """Return general government's debts chosen (``--aggregate:LIST``): at face value (``_face_value_debt``) and at market value (``market_value``, batch 54.55), both the BIS's."""
    return with_market_value("ch", CH_MARKET_DEBT_COLUMN, config, _face_value_debt) if config.include_debt else None


def _face_value_debt() -> pd.DataFrame | None:
    """General government's debt, in francs: at each year's end from 1990 to 2007, then at each quarter's (``DEBT_QUARTERS_FROM``), the BIS's on FRED; None, with a warning, if FRED fails with nothing baked."""
    try:
        values = fred_quarter_ends(CH_DEBT_SERIES, _BILLION)
    except Exception as exc:
        print(f"  Warning: FRED {CH_DEBT_SERIES} (Swiss general government debt) unavailable ({exc}); not drawn.")
        return None
    return values.loc[(values.index >= DEBT_QUARTERS_FROM) | (values.index.month == 12)].rename(CH_DEBT_COLUMN).to_frame()


def _gdp_before() -> pd.Series:
    """GDP by the year from 1980 to 1994, in francs, each at its last day: the IMF's outlook, from its bake alone; raises if it is not baked."""
    held = read_series(IMF_BAKED_SOURCE, OLDER_GDP_KEY)
    if held is None or held.dropna().empty:
        raise ValueError("not in the program's history")
    return held.dropna().loc[:OLDER_GDP_TO]


@downloads_of("Eurostat GDP")
def fetch_gdp(config: PlotConfig) -> pd.DataFrame | None:
    """Return trailing-twelve-month nominal GDP, in francs: four quarters' sums of Eurostat's, dated by the last one's end, from 1995-Q4, and before them the IMF's years (``_gdp_before``); without either, with a warning, the other alone, None without both."""
    if not config.needs_gdp:
        return None
    parts: list[pd.Series] = []
    for words, read in (("the IMF's Swiss GDP before 1995", _gdp_before), ("Eurostat's Swiss GDP", lambda: ttm_sum(eurostat_series("namq_10_gdp", geo=SWISS_GEO)))):
        try:
            parts.append(read())
        except Exception as exc:
            print(f"  Warning: {words} unavailable ({exc}); not drawn.")
    return pd.concat(parts).rename(GDP_COLUMN).rename_axis(DATE_COLUMN).to_frame() if parts else None


def _interest_of(sectors: tuple[str, ...]) -> pd.Series:
    """The interest of Eurostat's ``sectors`` together over each four quarters, in francs, at the last one's end."""
    quarters = pd.concat([eurostat_series("gov_10q_ggnfa", geo=SWISS_GEO, sector=sector) for sector in sectors], axis=1)
    return ttm_sum(quarters.sum(axis=1, min_count=len(sectors)))


@downloads_of("Eurostat interest")
def fetch_interest(config: PlotConfig) -> pd.DataFrame | None:
    """Return general government's interest as it accrues over each four quarters, in francs, from 1995-Q4; None, with a warning, if Eurostat fails with nothing baked."""
    if not config.include_interest:
        return None
    try:
        return _interest_of((GENERAL_GOVERNMENT,)).rename(CH_INTEREST_COLUMN).to_frame()
    except Exception as exc:
        print(f"  Warning: Eurostat's Swiss interest unavailable ({exc}); not drawn.")
        return None


def _debt_of(sectors: tuple[str, ...]) -> pd.Series:
    """The debt securities and loans the IMF's ``sectors`` owe at each year's end together, in francs; every level's are asked for in one request."""
    frame = imf_frame(IMF_BALANCE_SHEET_FLOW, list(CH_DEBT_KEYS))
    owed = [_DEBT_KEY.format(sector=sector, item=item) for sector in sectors for item in _DEBT_ITEMS]
    return frame[owed].sum(axis=1, min_count=len(owed)).dropna()


@downloads_of("IMF debt and Eurostat interest by level of government")
def fetch_components(config: PlotConfig) -> pd.DataFrame | None:
    """Return debt and interest by level of government (--debt:LETTERS): the Confederation's ("f"), the cantons' ("p"), the municipalities' ("m") and the last two together ("n"); a level whose series fails is left out, with a warning."""
    columns: list[pd.Series] = []
    for letter in COMPONENT_LETTERS:
        for kind, include, read, sectors in (
            ("debt", config.include_debt, _debt_of, CH_DEBT_SECTORS), ("interest", config.include_interest, _interest_of, CH_INTEREST_SECTORS),
        ):
            if letter not in config.components or not include or letter not in sectors:
                continue
            try:
                columns.append(read(sectors[letter]).rename(component_column(kind, letter)))
            except Exception as exc:
                print(f"  Warning: {'the IMF' if kind == 'debt' else 'Eurostat'}'s figures of Switzerland's {kind} (level {letter}) unavailable ({exc}); not drawn.")
    return pd.concat(columns, axis=1).sort_index() if columns else None


def payments_quarters(item: str) -> tuple[pd.Series, pd.Series]:
    """Switzerland's credits and debits of pair ``item``, each a quarter's flow in francs, dated by its last day (the bank's parts added up); a quarter lacking any part is left out."""
    parts = _PAYMENTS_PARTS[item]
    sides = []
    for side in _PAYMENTS_SIDES:
        frame = pd.concat([snb_series(PAYMENTS.code((part, side))) for part in parts], axis=1)
        sides.append(frame.sum(axis=1, min_count=len(parts)).dropna() * _MILLION)
    _name_the_bank()
    return sides[0], sides[1]


@downloads_of("FRED population")
def fetch_population() -> pd.Series | None:
    """Return Switzerland's population for -p: the World Bank's midyear estimates (FRED), each year dated by its middle; None, with a warning, if FRED fails with nothing baked."""
    try:
        return fred_midyear_population(CH_POPULATION_SERIES)
    except Exception as exc:
        print(f"  Warning: FRED {CH_POPULATION_SERIES} (Swiss population) unavailable ({exc}); not drawn.")
        return None
