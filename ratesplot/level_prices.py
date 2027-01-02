"""The prices each level of U.S. government pays, what its debt and interest are adjusted for inflation by under "Each level's own prices" (--constant:own, 58.2).

Terry, 2027-01-01: "U.S. federal, state and local debt adjusted by each level's
own prices". Under Inflation adjusted every amount is divided by consumer
prices; here a government's debt and interest by the price index of what that
government buys: federal debt by the federal government's, state and local debt
by state and local governments', the aggregates by all government's together.
Prices to 2026 Q3 rose 14.2 times since 1947 for the federal government, 26.8
times for state and local governments, 19.6 for all government and 15.0 for
consumers (measured 2027-01-02).

**The indexes** are the Bureau of Economic Analysis', of government consumption
expenditures and gross investment (its table 1.1.4), through FRED: by the
quarter from 1947, seasonally adjusted, and by the year from 1929 before them,
scaled to meet them in 1947. Both are 2017 = 100, a year's four quarters
averaging to its yearly figure within 0.01 %, so the scale is 1 until the one is
baked on another base than the other. None is published of the states apart from local governments, so either
alone takes that of the two. No other nation's statistics office publishes such
indexes by level (looked for 2026-12-28), so the United States' chart alone has
this; the comparison stays at consumer prices, so that nations are measured alike.

GDP, the listed companies' value, the balance of payments and the share prices
are no government's: they stay at consumer prices, per capita by the nation's
people. The whole chart is at one month's prices, the middle month of the last
quarter published on or before the End (``OwnPrices.middles``), a quarter's index
being its average: so what stays at consumer prices is put at that month's too
(``measures.in_constant_prices``).

Drawn from what the daily job bakes (``baked.newest_bake``): no drawing asks FRED
for them. The Bureau revises them each September, and moves their base year
every few years: a recent part on another base joined to a baked history would be
a step that is in no data.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .baked import newest_bake, read_series
from .config import DATE_COLUMN, GENERAL_LEVEL, US, PlotConfig, nation_by_key
from .http import PUBLISHED_BAKE_OF
from .latest import project_series
from .revenue import levels_of
from .us_data import FRED_BAKED_SOURCE

# Whose prices -> FRED's series of them by the quarter, and by the year.
LEVEL_PRICE_SERIES = {
    GENERAL_LEVEL: ("B822RG3Q086SBEA", "B822RG3A086NBEA"),
    "f": ("B823RG3Q086SBEA", "B823RG3A086NBEA"),
    "n": ("B829RG3Q086SBEA", "B829RG3A086NBEA"),
}
LEVEL_PRICE_CODES = tuple(code for pair in LEVEL_PRICE_SERIES.values() for code in pair)
LEVEL_PRICES_FROM = pd.Timestamp("1929-01-01")
# The states' and local governments' own, each taken from the two together.
_SAME_PRICES = {"p": "n", "m": "n"}
_WHOSE = {GENERAL_LEVEL: "all levels of government buy", "f": "the federal government buys", "n": "state and local governments buy"}
# A quarter's first figure comes out in the last days of the month after it, dated by the quarter's first day.
_NEXT_AFTER = pd.DateOffset(months=6, days=20)
# A month's place in its year or quarter: the middle of a year is between June and July, of a quarter in its second month.
_MIDDLE_OF_YEAR, _MIDDLE_OF_QUARTER = 5.5, 1.0


@dataclass(frozen=True)
class OwnPrices:
    """The price indexes one chart's debt and interest are divided by: each column's, by the month, carried on past its last figure where the chart is (``latest.project_series``)."""

    by_column: dict[str, pd.Series]  # each month dated by its first day, as the consumer prices are
    middles: pd.DatetimeIndex  # the middle month of each year and quarter published: those an amount may be put at the prices of


def _joined(years: pd.Series, quarters: pd.Series) -> tuple[pd.Series, pd.Series]:
    """The yearly figures before the first quarter, scaled by what the first year of quarters averages over its own yearly figure, and the quarterly ones; neither with a blank."""
    years, quarters = years.dropna().sort_index(), quarters.dropna().sort_index()
    first = quarters.index[0]
    scale = quarters.loc[quarters.index.year == first.year].mean() / years.loc[years.index.year == first.year].iloc[0]
    return years.loc[years.index < first] * scale, quarters


def by_month(years: pd.Series, quarters: pd.Series, *, filled: bool) -> pd.Series:
    """One index by the month, each dated by its first day: the yearly figures before the first quarter, then the quarterly ones (``_joined``), both dated by their first day.

    Each held for the months of its year or quarter, as the consumer prices of
    nations that publish them by the quarter are. ``filled`` (Daily values):
    each at the middle of its year or quarter and the straight line between, to
    the last one's middle month, so that an amount filled in from day to day isn't
    divided by a price that stands still and jumps.
    """
    years, quarters = _joined(years, quarters)
    known = pd.concat([years, quarters])
    last = quarters.index[-1] + pd.DateOffset(months=1 if filled else 2)
    months = pd.date_range(known.index[0], last, freq="MS", name=DATE_COLUMN)
    if not filled:
        return known.reindex(months, method="ffill")
    count = lambda days: days.year * 12 + days.month  # noqa: E731 - months since the year 0
    at = count(known.index) + np.where(known.index < quarters.index[0], _MIDDLE_OF_YEAR, _MIDDLE_OF_QUARTER)
    return pd.Series(np.interp(count(months), at, known.to_numpy(dtype=float)), index=months)


def _middles(years: pd.Series, quarters: pd.Series) -> pd.DatetimeIndex:
    """The middle month of each figure, by its first day: June of a year, the second month of a quarter."""
    years, quarters = _joined(years, quarters)
    return pd.DatetimeIndex([*(years.index + pd.DateOffset(months=5)), *(quarters.index + pd.DateOffset(months=1))])


def own_prices(config: PlotConfig, key: str) -> OwnPrices | None:
    """What nation ``key``'s debt and interest are divided by under --constant:own, or None where they go by consumer prices: every nation's but the United States', and without the option.

    Each of the curves drawn: the levels chosen, else the aggregates. Raises
    nothing: one of their indexes not baked leaves them all at consumer prices,
    with a warning, since the chart's names say of all its debt and interest
    alike by which prices they go (``config.OWN_PRICES_SUFFIX``).
    """
    if key != US.key or not config.own_prices or not (config.include_debt or config.include_interest):
        return None
    chosen = nation_by_key(key).view("components", config.components)
    wanted = dict.fromkeys(_SAME_PRICES.get(letter, letter) for letter in (chosen or (GENERAL_LEVEL,)))
    indexes: dict[str, pd.Series] = {}
    middles = pd.DatetimeIndex([])
    for level in wanted:
        by_quarter, by_year = LEVEL_PRICE_SERIES[level]
        quarters = newest_bake(FRED_BAKED_SOURCE, by_quarter, f"FRED {by_quarter}", PUBLISHED_BAKE_OF.format(what="the prices governments pay"), newer_after=_NEXT_AFTER)
        years = read_series(FRED_BAKED_SOURCE, by_year)  # read to 1947 alone, so never newer
        if quarters is None or years is None:
            print(f"  Warning: the price index of what {_WHOSE[level]} is not in the program's history; the chart's debt and interest are at consumer prices.")
            return None
        index = by_month(years, quarters, filled=config.daily)
        own_middles = _middles(years, quarters)
        middles = own_middles if middles.empty else middles.intersection(own_middles)
        indexes[level] = project_series(index, config, "price_index", f"the price index of what {_WHOSE[level]} (for --constant:own)", adjusted=True)[0]
    return OwnPrices({column: indexes[own] for column, level in levels_of(US).items() if (own := _SAME_PRICES.get(level, level)) in indexes}, middles)
