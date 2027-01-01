"""Exchange rates adjusted for inflation (54.54): --fx:real on the nations' charts and the commodities', --compare:rfx on the Compare tab.

Terry, 2026-12-25: "an ‘Inflation adjusted’ sub-option for ‘Exchange rates’
... applied separately for the national inflation over the course of the time
window as it would pertain to both the top and bottom currencies in the
exchange rate ratio (except commodities, where it would only be applied to the
other one)". Nobody publishes such a rate for every currency here, and he
ruled the same day: "we should use our own internal algorithm for the final
product, both to avoid adding more downloads that we don't really need, and
because there won't be published sources for all currencies, and we want a
consistent treatment."

The sum. "CAD per USD" on a date is the rate quoted, times the U.S. consumer
prices on it, over Canada's: the Canadian dollars that bought what a U.S.
dollar did. Each index is taken against its own value on the date of the
line's last rate, so a line ends at the rate quoted and only its history
moves; a rise is then a currency losing more than its prices explain. Gold
and silver have no consumer prices, so a commodity's rate is adjusted by its
currency's alone, and one commodity's in the other not at all. Every figure is
one the program has already (``fx.units_per_unit``, ``prices.currency_prices``).

The index between its months. A month's index is pinned at the month's middle
and the days between two joined by a straight line (``measures.index_on``,
filled), whatever Daily values says: held across its month it would step a
daily rate on every 1st, by the whole month's inflation. A month not yet
published is taken at the last one's.

A rate that is a month's average (56.9: ``fx.averages_on``), a commodity's by the
month, a currency's before its daily rates, goes by that month's own prices, which
stand at its middle, not by those of the 1st it is dated by: half a month's rise
short, 27 % for the zloty of 1990-01.

A rate held for longer than a month (a year's average, a legal parity, gold's
official price) is held in money, not in what it buys: it is given a value at
each month's middle too, so that its line follows the prices.
"""

from __future__ import annotations

from collections.abc import Callable, Hashable, Mapping
from dataclasses import dataclass
from functools import partial
from typing import NamedTuple

import numpy as np
import pandas as pd

from .baked import chart_ending
from .config import ASSET_CODES, COMPANY_CODES, nation_by_key
from .frames import at_middle_of_month
from .fx import averages_on
from .http import in_parallel
from .measures import index_on
from .prices import consumer_prices, currency_prices

# The longest a rate stands before its line is given the months' middles between: a monthly average's month, and the days
# from the next one's 1st to its first daily rate (gold's 1979-01-02, the euro's 1999-01-04).
_LONGEST_MONTH = pd.Timedelta(days=35)


@dataclass(frozen=True)
class RealRates:
    """Exchange rates adjusted for inflation, by the currency each is of."""

    values: dict[str, pd.Series]  # a currency whose prices could not be read is left out
    adjusted: frozenset[str]  # those the adjustment touched: all but one commodity's rate in the other
    month: pd.Timestamp | None  # the last month of the prices the rates are at; None with none adjusted


def adjusted_for_inflation(rates: Mapping[str, pd.Series], reference: str, end: pd.Timestamp) -> RealRates:
    """Return ``rates``, each a currency's units per unit of ``reference`` by date, adjusted for the consumer prices of both, to the prices at ``end`` (see the module's docstring).

    The price indexes are read side by side, each once. One that cannot be
    read leaves its rates out, with a warning, never drawn as quoted under
    the name of an adjusted one; the reference's leaves out all but a commodity's.
    The log says which currencies' prices end before the month the rates are at.
    """
    wanted = [currency for currency in dict.fromkeys((reference, *rates)) if currency not in ASSET_CODES]
    indexes = _price_indexes(wanted, end)
    values: dict[str, pd.Series] = {}
    adjusted = []
    for currency, quoted in rates.items():
        needed = [each for each in (currency, reference) if each not in ASSET_CODES]
        missing = [each for each in needed if each not in indexes]
        if missing:
            print(f"  Warning: no consumer prices for {' or '.join(missing)}: {currency} against {reference} cannot be adjusted for inflation; it is not drawn.")
            continue
        quoted = quoted.loc[quoted.index <= end]
        real = real_rate(quoted, indexes.get(currency), indexes.get(reference), partial(averages_on, currency, reference))
        # A company's rate has its quarters' ends alone (14.0): none at the months' middles between, where its value isn't known.
        values[currency] = real.loc[real.index.isin(quoted.index)] if {currency, reference} & set(COMPANY_CODES) else real
        if needed:
            adjusted.append(currency)
    used = {each: indexes[each].index[-1] for each in dict.fromkeys((reference, *adjusted)) if each in indexes and adjusted}
    month = max(used.values(), default=None)
    earlier = [f"{currency} to {last:%Y-%m}" for currency, last in used.items() if last < month]
    if month is not None:
        print(f"  Exchange rates adjusted for inflation, at {month:%Y-%m} prices" + (f"; the last published held for {', '.join(earlier)}" if earlier else "") + ".")
    return RealRates(values, frozenset(adjusted), month)


def at_newest_prices(amounts: Mapping[Hashable, tuple[str, pd.Series]], end: pd.Timestamp, what: str = "market values") -> RealRates:
    """Return amounts by date, each with its currency (a company's market value, 14.0), at the consumer prices of the last month published by ``end``, each by its own currency's, on its own dates alone; from the first date the prices are known.

    One in gold, or in another company, has no consumer prices and stays as it is; one whose prices cannot be read is
    left out, with a warning, as an exchange rate is. ``what`` they are, for the log.
    """
    indexes = _price_indexes(list(dict.fromkeys(currency for currency, _values in amounts.values() if currency not in ASSET_CODES)), end)
    values, adjusted = {}, []
    for key, (currency, each) in amounts.items():
        if currency in ASSET_CODES:
            values[key] = each
        elif currency not in indexes:
            print(f"  Warning: no consumer prices for {currency}: the {what} in {currency} cannot be adjusted for inflation; not drawn.")
        else:
            on = index_on(pd.Series(each.index), indexes[currency], filled=True).to_numpy(dtype=float)
            values[key] = (each * float(indexes[currency].iloc[-1]) / on).dropna()
            adjusted.append(key)
    used = {amounts[key][0]: indexes[amounts[key][0]].index[-1] for key in adjusted}
    month = max(used.values(), default=None)
    earlier = [f"{currency} to {last:%Y-%m}" for currency, last in used.items() if last < month]
    if month is not None:
        print(f"  {what[0].upper()}{what[1:]} adjusted for inflation, at {month:%Y-%m} prices" + (f"; the last published for {', '.join(earlier)}" if earlier else "") + ".")
    return RealRates(values, frozenset(adjusted), month)


def over_consumer_prices(prices: Mapping[str, pd.Series], currency: str, end: pd.Timestamp) -> dict[str, pd.Series]:
    """Return the prices of commodities by date, each in ``currency``, over its consumer prices, at those of the last month published by ``end`` (56.3); from the first date the consumer prices are known. None at all, with a warning, where those cannot be read.

    Each of its dates has its own index: a month's average (``fx.averages_on``), dated by
    its first day, goes by that month's, which stands at the month's middle, a day's price by the day's. So two
    commodities stand to one another as they do unadjusted: with each at its date's, one by the month beside one by the
    day was up to 1.5 % off in U.S. dollars, and 6 % in Mexican pesos in 1987 (the review of 2027-01-01). One that
    stood for longer than a month is given its months' middles too (``_with_months_middles``).
    """
    index = _price_indexes([currency], end).get(currency)
    if index is None:
        print(f"  Warning: no consumer prices for {currency}: the commodities' prices cannot be adjusted for inflation; not drawn.")
        return {}
    real = {}
    for code, quoted in prices.items():
        quoted = quoted.dropna().sort_index()
        values = _with_months_middles(quoted)
        on = _prices_on(values.index, index, averages_on(currency, code, values.index)[0])
        adjusted = (values * float(index.iloc[-1]) / on).dropna()
        if not adjusted.empty:
            real[code] = adjusted
    print(f"  The commodities' prices adjusted for inflation by the consumer prices of {currency}, at {index.index[-1]:%Y-%m} prices.")
    return real


class Priced(NamedTuple):
    """What something costs by date in ``currency``: ``nation``, whose own consumer prices it goes by ("": the currency's); ``monthly``, months' averages dated by their first day."""

    currency: str
    values: pd.Series
    nation: str = ""
    monthly: bool = False


def adjusted_by_own_prices(values: Mapping[Hashable, Priced], end: pd.Timestamp) -> tuple[dict[Hashable, pd.Series], frozenset[Hashable]]:
    """Return prices by date, each over the consumer prices of its currency or its nation (the share prices', batch 57), and which were adjusted.

    Each against the prices of its last date, begun where the price index is. One priced in a commodity, which has
    none, stays as it is; one whose prices cannot be read is left out, with a warning, as an exchange rate is. A
    month's average goes by that month's prices, which stand at its middle: at its first day they are half a month's
    rise short, 6 % for Mexico in 1987-12.
    """
    plain = [each for each in values.values() if each.currency not in ASSET_CODES]
    by_currency = _price_indexes(list(dict.fromkeys(each.currency for each in plain if not each.nation)), end)
    by_nation = _price_indexes(list(dict.fromkeys(each.nation for each in plain if each.nation)), end, consumer_prices)
    done, adjusted = {}, []
    for key, each in values.items():
        own = by_nation.get(each.nation) if each.nation else by_currency.get(each.currency)
        if each.currency in ASSET_CODES:
            done[key] = each.values
        elif own is None:
            print(f"  Warning: no consumer prices for {nation_by_key(each.nation).name if each.nation else each.currency}: the share prices in {each.currency} cannot be adjusted for inflation; not drawn.")
        else:
            quoted = each.values.loc[each.values.index <= end]
            if each.monthly and not quoted.empty:
                middles = at_middle_of_month(quoted.index)
                real = real_rate(pd.Series(quoted.to_numpy(), index=middles), own, None).reindex(middles)
                done[key] = pd.Series(real.to_numpy(), index=quoted.index).dropna()
            else:
                done[key] = real_rate(quoted, own, None)
            adjusted.append(key)
    return done, frozenset(adjusted)


def real_rate(quoted: pd.Series, own_prices: pd.Series | None, reference_prices: pd.Series | None, averages: Callable[[pd.DatetimeIndex], tuple[np.ndarray, np.ndarray]] | None = None) -> pd.Series:
    """Return a rate by date, units of a currency per unit of the reference, times the reference's prices over the currency's own, each against its value on the rate's last date; from the first date both are known.

    None for a commodity, which has no consumer prices; with both None, ``quoted``. ``averages``: on which dates each
    side's rate is its month's average (``fx.averages_on``), and goes by that month's prices; None, on none.
    """
    quoted = quoted.dropna().sort_index()
    if quoted.empty or (own_prices is None and reference_prices is None):
        return quoted
    values = _with_months_middles(quoted)
    ratio = np.ones(len(values))
    of_own, of_reference = averages(values.index) if averages is not None else (None, None)
    for prices, averaged, power in ((reference_prices, of_reference, 1), (own_prices, of_own, -1)):
        if prices is not None:
            on = _prices_on(values.index, prices, averaged)
            ratio = ratio * (on / on[-1]) ** power
    return (values * ratio).dropna()


def _prices_on(dates: pd.DatetimeIndex, index: pd.Series, averaged: np.ndarray | None) -> np.ndarray:
    """A price index on each of ``dates``, filled in between its months' middles; on those that are ``averaged``, a month's average, their month's own, at its middle."""
    days = pd.Series(dates)
    if averaged is not None and averaged.any():
        days = days.where(~averaged, pd.Series(at_middle_of_month(dates.to_period("M").start_time.as_unit(dates.unit))))
    return index_on(days, index, filled=True).to_numpy(dtype=float)


def _with_months_middles(quoted: pd.Series) -> pd.Series:
    """``quoted`` with its value standing on each month's middle too, wherever a rate stands longer than a month."""
    dates = quoted.index
    if len(dates) < 2 or not (np.diff(dates.values) > _LONGEST_MONTH.to_timedelta64()).any():
        return quoted
    middles = at_middle_of_month(pd.date_range(dates[0].to_period("M").start_time, dates[-1], freq="MS").as_unit(dates.unit))
    middles = middles[(middles > dates[0]) & (middles < dates[-1])]
    after = dates.searchsorted(middles, side="right")
    middles = middles[dates[after] - dates[after - 1] > _LONGEST_MONTH].difference(dates)
    return quoted.reindex(dates.union(middles)).ffill()


def _price_indexes(currencies: list[str], end: pd.Timestamp, prices_of: Callable[[str], pd.Series] | None = None) -> dict[str, pd.Series]:
    """Each currency's price index (``currency_prices``; by ``prices_of``, each nation's) to the last month begun by ``end``, read side by side; one not to be had, or beginning after ``end``, is left out, a failure with a warning."""

    def read(currency: str) -> pd.Series:
        with chart_ending(end):  # the calling thread's is its own
            index = (prices_of or currency_prices)(currency).dropna()
        return index.loc[index.index <= end]

    found: dict[str, pd.Series] = {}
    for currency, index in zip(currencies, in_parallel([partial(read, currency) for currency in currencies])):
        if isinstance(index, Exception):
            print(f"  Warning: consumer prices for {currency} unavailable ({index}).")
        elif not index.empty:
            found[currency] = index
    return found
