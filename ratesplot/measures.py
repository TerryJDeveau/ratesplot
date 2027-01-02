"""How the right-axis (macro) curves are measured: in dollars, as a percentage of GDP (-r) or of each government's own revenue (--own-revenue), or per person (-p); at constant prices (--constant); and in which currency (--master).

The data layers always produce dollar amounts, with each series forward-filled
onto the chart's dates. ``express`` converts that prepared frame (a ``DATE``
column plus one column per series) into the measure the configuration asks
for, just before drawing. The fetchers, the archive joins and the TTM
conventions therefore never depend on the measure, and the column names stay
the same, so drawing code finds the curves where it always does.
"""

from __future__ import annotations

from typing import Mapping

import numpy as np
import pandas as pd

from .config import (
    COMPONENT_LETTERS,
    DATE_COLUMN,
    LISTED_COLUMN,
    PAYMENTS_COLUMNS,
    CountryMetadata,
    PlotConfig,
    component_column,
    macro_column_kind,
    nation_by_key,
    revenue_column,
)
from .frames import at_middle_of_month
from .joins import REPEATS_ATTR
from .latest import LEVEL_ATTR, PROJECTION_ATTR
from .level_prices import OwnPrices
from .revenue import levels_of


def microseconds(dates) -> np.ndarray:
    """Return ``dates`` (a Series, an index or a list of dates) as integers in one unit, microseconds, whatever unit each is stored in.

    ``asi8`` counts in the dates' own unit, and pandas stores dates parsed
    from text in microseconds but keeps a unit given to it: two series
    compared or interpolated by ``asi8`` must first be in the same unit, and a
    ``Timestamp.value`` is always in nanoseconds. Microseconds, not
    nanoseconds, since a chart may start in 1600, before nanoseconds reach
    (1677). Found 2026-11-21 (9.5): with Daily values, ``index_on`` compared
    the dates in microseconds with the index's first month in nanoseconds, so
    France's constant prices (its index from 1996) drew nothing in 9.3 and
    9.4, and an amount before its nation's index began (Canada's before 1914,
    the UK's before 1914-07, Germany's before 1948-06) was divided by the
    index's first month instead of left out.
    """
    return pd.DatetimeIndex(pd.to_datetime(dates)).as_unit("us").asi8


# The month whose consumer prices a chart's amounts are in (--constant),
# recorded on the frame ``express`` returns; None where they are in current
# prices (no index on or before the End). ``plotting.draw_country`` reads it.
PRICE_BASE_ATTR = "price_base"
# Whether its debt and interest are at the prices each level of government pays (--constant:own, 58.2), recorded beside it.
OWN_PRICES_ATTR = "own_prices"


def express(
    macro: pd.DataFrame,
    config: PlotConfig,
    metadata: CountryMetadata,
    population: pd.Series | None = None,
    prices: pd.Series | None = None,
    own_populations: Mapping[str, pd.Series] | None = None,
    *,
    prices_through: pd.Timestamp | None = None,
    own_prices: OwnPrices | None = None,
) -> pd.DataFrame:
    """Return ``macro`` in the measure ``config`` asks for (unchanged for plain dollars), in the master currency if its chart is converted.

    ``population`` (date-indexed, persons) and ``own_populations`` are needed only for -p, ``prices``
    (the nation's consumer price index by month, ``prices.consumer_prices``)
    only for --constant, ``prices_through`` the month its figures end where it
    is carried on past them (batch 43.1), ``own_prices`` for --constant:own
    (58.2, the United States'). Per person, then at constant prices (the order is
    immaterial: each divides each amount on its date), then in the master
    currency: the conversion comes after the measure (plan 30.1), so per
    capita it divides amounts already in the master currency by people, and
    at constant prices the nation's own prices are taken out before its
    amounts are converted at the End's rate (plan 13.2's note), or at each
    date's (54.18).
    """
    if config.relative:
        return as_percent_of_gdp(macro, metadata)
    if config.own_revenue:
        return as_percent_of_own_revenue(macro, metadata)
    measured = per_person(macro, metadata, population, own_populations) if config.per_capita else macro
    if config.constant_prices and not config.adjusts_shares_alone:
        measured = in_constant_prices(measured, metadata, prices, config.end, filled=config.daily, published=prices_through, own=own_prices)
    return in_master_currency(measured, config, metadata)


def in_constant_prices(
    macro: pd.DataFrame,
    metadata: CountryMetadata,
    prices: pd.Series | None,
    end: pd.Timestamp,
    *,
    filled: bool = False,
    published: pd.Timestamp | None = None,
    own: OwnPrices | None = None,
) -> pd.DataFrame:
    """Return ``macro``'s amounts at the consumer prices of one month (--constant, batch 13.2), that month in ``attrs[PRICE_BASE_ATTR]``.

    The month is the last the index has on or before the chart's End (the
    latest published, on a chart ending today). Each amount is divided by
    the index of the month its date falls in, the latest month published
    if its own is not (a debt clock's days after it), taken when the amount
    is observed and held until the next (``ratio_at_observations``, as per
    capita), then multiplied by the index of that one month: so the curves
    end where they do in current prices, and only their history moves,
    raised by the rise in prices since. A flow over twelve months (TTM GDP,
    interest) is divided by the index of its last month, as a stock is,
    which keeps debt's distance from GDP on the log axis what it is in
    current prices (the alternative, the twelve months' average index,
    would raise the flows by about half a year's inflation). Before the
    index begins there is no price to divide by, and nothing is drawn
    there. With no index on or before the End, ``macro`` as it is, in
    current prices, with a warning, and None in the attribute.

    With ``filled`` (Daily values, batch 42.2) the index is filled in as the
    amounts are, each month's pinned at its middle (``index_on``), so an
    amount filled in between its observations is divided by prices filled
    in alike, not by a month's index held across it.

    ``published`` (batch 43.1): the index carried on to today past its last
    month published, this one (``latest.project_series``). The month the
    amounts are in is still the last published on or before the End: a
    projected month's prices are no base. An amount after it, a projection
    itself, is divided by its own month's projected index rather than that
    month's held, so its stretch ends a little lower than in current prices.
    The projected months run past the End (``project_series``): with Daily
    values they place the index on its line up to the End.

    ``own`` (--constant:own, 58.2): the columns it names, debt and interest, are
    divided by its indexes, what each level of government pays, and the rest
    by consumer prices, all of them at the prices of one month: the middle
    month of the last quarter its indexes are published for on or before the
    End, so that one month's name is true of every curve. Recorded in
    ``attrs[OWN_PRICES_ATTR]``. On a chart that ends before the first of them,
    every amount is at consumer prices, with a warning.
    """
    columns = _debt_and_interest_columns(macro, metadata)
    if metadata.gdp_column in macro.columns:
        columns.append(metadata.gdp_column)
    known = pd.Series(dtype=float) if prices is None else prices.dropna().sort_index()
    if published is None:
        known = known.loc[known.index <= end]
    last = end if published is None else min(end, published)
    if own is not None:
        middles = own.middles[own.middles <= last]
        if middles.empty:
            print(f"  Warning: no price index of what each level of government buys on or before {end:%Y-%m-%d}; its debt and interest are at consumer prices.")
            own = None
        else:
            last = middles[-1]
    base_months = known.loc[known.index <= last]
    if base_months.empty:
        nation = nation_by_key(metadata.key)
        print(
            f"  Warning: no {nation.adjective} consumer price index on or before {end:%Y-%m-%d}; "
            "the amounts are drawn in current prices."
        )
        result = macro.copy()
        result.attrs[PRICE_BASE_ATTR] = None
        return result
    base_month, base_index = base_months.index[-1], float(base_months.iloc[-1])
    result = macro.copy()
    result.attrs[PRICE_BASE_ATTR] = base_month
    result.attrs[OWN_PRICES_ATTR] = own is not None
    if macro.empty or not columns:
        return result
    index = index_on(result[DATE_COLUMN], known, filled=filled)
    for column in columns:
        divisor, base = index, base_index
        if own is not None and column in own.by_column:
            paid = own.by_column[column]
            divisor, base = index_on(result[DATE_COLUMN], paid, filled=filled), float(paid.loc[:base_month].iloc[-1])
        result[column] = ratio_at_observations(result[column], divisor, _repeated_on(result, column)) * base
    return result


def index_on(dates: pd.Series, index: pd.Series, *, filled: bool = False) -> pd.Series:
    """Return a monthly price index (dated by each month's first day) on each of ``dates``: its month's value, or the latest before it; missing before its first month.

    ``filled`` (batch 42.2): each month's value pinned at its middle
    (``frames.at_middle_of_month``), the straight line between two by days,
    the first month's value held before its middle and the last's after
    it; missing before the first month still.
    """
    known = index.dropna().sort_index()
    if not filled or known.empty:
        return held_on(dates, known)
    when = microseconds(dates)
    values = np.interp(when, microseconds(at_middle_of_month(known.index)), known.to_numpy(dtype=float))
    values[when < microseconds(known.index[:1])[0]] = np.nan
    return pd.Series(values, index=dates.index)


def held_on(dates: pd.Series, values: pd.Series) -> pd.Series:
    """Return ``values`` on each of ``dates``: the latest on or before it, which may itself be missing; missing before the first."""
    when = pd.DatetimeIndex(pd.to_datetime(dates))
    known = values.sort_index()
    at = known.index.searchsorted(when, side="right") - 1
    held = np.where(at >= 0, known.to_numpy(dtype=float)[np.clip(at, 0, None)], np.nan)
    return pd.Series(held, index=dates.index)


def in_master_currency(macro: pd.DataFrame, config: PlotConfig, metadata: CountryMetadata) -> pd.DataFrame:
    """Return ``macro``'s amounts in the master currency at its chart's rate (--master, batch 30), or ``macro`` as it is.

    ``config.master_conversion`` is set on a chart converted
    (``plotting.chart_config``), never under -r. One rate for the whole
    chart, as Terry asked ("converted at the rate applicable for the
    “End” date"), multiplies every amount by the same number: on the log
    axis each curve moves by the same distance, so its shape and its --reg
    slopes stay as they were, and the curves of several nations read in one
    unit while each keeps its own growth.

    At each date's rate (--no-end-rates, batch 54.18; Terry, 2026-12-18:
    "daily exchange rates would apply wherever they are need over the whole
    time window being displayed") where the conversion has them
    (``MasterConversion.by_date``): each row by the rate in force on its
    date (``rates_on``), with a row on every date the rate changes
    (``_rows_on``), so a curve moves with its currency between two figures.
    """
    master = config.master_conversion
    columns = _debt_and_interest_columns(macro, metadata)
    if metadata.gdp_column in macro.columns:
        columns.append(metadata.gdp_column)
    if master is None or config.relative or macro.empty or not columns:
        return macro
    if master.by_date is None:
        result = macro.copy()
        result[columns] = result[columns] * master.rate
        return result
    result = _rows_on(macro, columns, master.by_date.index, config)
    at = rates_on(result[DATE_COLUMN], master.by_date, monthly=master.monthly, filled=config.daily)
    result[columns] = result[columns].mul(at, axis=0)
    return result


def rates_on(dates: pd.Series, rates: pd.Series, *, monthly: bool = False, filled: bool = False) -> pd.Series:
    """Return the exchange rate each of ``dates`` is converted at (batch 54.18): the rate in force, the latest on or before it; before the first, the first.

    Terry, 2026-12-18: "or the most recently available rate, whether forward
    or backward in time from the required date". ``monthly``, for amounts at
    constant prices: the average of the calendar month's rates, in place of
    the day's, the price index being monthly ("we can take a monthly average
    exchange rate, which should more-or-less have the same ultimate effect
    ... as if the inflation adjustment had been made day-by-day"); a month
    with none takes the one in force. ``filled`` (Daily values): each month's
    average pinned at its middle and filled in between, as the price index
    the amounts were divided by is (``index_on``), so neither steps from one
    month to the next.
    """
    known = rates.dropna().sort_index()
    if not monthly:
        return held_on(dates, known).fillna(float(known.iloc[0]))
    averages = known.groupby(known.index.to_period("M").to_timestamp()).mean()
    return index_on(dates, averages, filled=filled).fillna(float(averages.iloc[0]))


def months_read(dates: pd.DatetimeIndex, rates: pd.Series, *, monthly: bool, filled: bool) -> pd.DatetimeIndex:
    """The months, by their first days, whose rates an amount on each of ``dates`` is converted at (``rates_on``, the rates a month each): the date's own, and where the months' averages are pinned at their middles and filled in between, the month whose middle is on its other side too."""
    own = dates.to_period("M")
    if not (monthly and filled):
        return own.to_timestamp()
    middles = at_middle_of_month(own.to_timestamp())
    beside = own.where(dates >= middles, own - 1).where(dates <= middles, own + 1)
    return own.append(beside[beside <= rates.index[-1].to_period("M")]).to_timestamp()


def _rows_on(macro: pd.DataFrame, columns: list[str], dates: pd.DatetimeIndex, config: PlotConfig) -> pd.DataFrame:
    """Return ``macro`` with a row on each of ``dates`` within its span, each of ``columns`` carried onto it as it is drawn (batch 54.18).

    A series filled in between its figures (Daily values) on the straight
    line between the rows either side, where both have a value; one in steps,
    the value of the row before. So converting each row by its date's rate
    changes nothing else of a curve: a frame of quarterly rows (the U.S.')
    would otherwise be drawn straight from one quarter's rate to the next's.
    """
    own = pd.DatetimeIndex(pd.to_datetime(macro[DATE_COLUMN]))
    added = dates[(dates > own.min()) & (dates < own.max())].difference(own)
    result = macro.copy()
    if added.empty:
        return result
    known_when, when = microseconds(own), microseconds(added)
    order = np.argsort(known_when, kind="stable")
    known_when = known_when[order]
    after = np.searchsorted(known_when, when, side="right")  # the row after each; there is one, and one before
    share = (when - known_when[after - 1]) / (known_when[after] - known_when[after - 1])
    rows = {DATE_COLUMN: added}
    for column in columns:
        values = macro[column].to_numpy(dtype=float)[order]
        before = values[after - 1]
        filled = config.daily and macro_column_kind(column).filled_in
        rows[column] = before + share * (values[after] - before) if filled else before
    attrs = dict(macro.attrs)
    result = pd.concat([result, pd.DataFrame(rows)], ignore_index=True).sort_values(DATE_COLUMN, kind="stable", ignore_index=True)
    result.attrs.update(attrs)
    return result


def _debt_and_interest_columns(macro: pd.DataFrame, metadata: CountryMetadata) -> list[str]:
    """The amounts other than GDP present in ``macro``: the aggregates, federal debt alone, net debt, debt at market value, a nation's second debt, central government's interest alone, each level, the listed companies' value (25.1), and the balance of payments' pair (batch 23)."""
    candidates = [metadata.debt_column, metadata.federal_debt_column, metadata.net_debt_column, metadata.market_debt_column,
                  metadata.second_debt_column, metadata.interest_column, metadata.central_interest_column] + [
        component_column(kind, letter) for kind in ("debt", "interest") for letter in COMPONENT_LETTERS
    ] + [LISTED_COLUMN, *PAYMENTS_COLUMNS]
    return [column for column in candidates if column is not None and column in macro.columns]


def as_percent_of_gdp(macro: pd.DataFrame, metadata: CountryMetadata) -> pd.DataFrame:
    """Divide debt, interest, the listed companies' value and the balance of payments by TTM GDP, in percent (see ``ratio_at_observations``).

    Where GDP is missing (in Canada, before 1926, so the federal-only debt
    from 1867 shows only from 1926) the ratio is missing too. The GDP column
    itself is left as it was; it is not drawn.
    """
    columns = _debt_and_interest_columns(macro, metadata)
    if macro.empty or not columns:
        return macro
    result = macro.copy()
    if metadata.gdp_column not in result.columns or not result[metadata.gdp_column].notna().any():
        print("  Warning: GDP is unavailable, so the amounts cannot be shown as a percentage of it.")
        for column in columns:
            result[column] = np.nan
        return result

    gdp = result[metadata.gdp_column]
    for column in columns:
        result[column] = ratio_at_observations(result[column], gdp.where(gdp > 0), _repeated_on(result, column)) * 100.0
    return result


def as_percent_of_own_revenue(macro: pd.DataFrame, metadata: CountryMetadata) -> pd.DataFrame:
    """Divide debt and interest by the revenue, over the twelve months to each date, of the government that owes it, in percent (--own-revenue, batch 58.1; see ``ratio_at_observations``).

    A level's by its own, an aggregate's by general government's, one level's
    alone (Canada's federal debt before 1933) by that level's
    (``revenue.levels_of``). The revenue is in the frame as columns of its own,
    so it is filled in between its figures and carried on to today as GDP is
    under -r. Where there is none, before its first year, after it has ended or
    for a level with no source, the curve is blank, and the log says so of one
    that ends before its debt does or is not drawn at all.
    """
    columns = _debt_and_interest_columns(macro, metadata)
    if macro.empty or not columns:
        return macro
    levels = levels_of(metadata)
    result = macro.copy()
    for column in columns:
        revenue = revenue_column(levels[column]) if column in levels else None
        name = _amount_named(metadata, column)
        if revenue is None or revenue not in macro.columns:
            print(f"  Warning: no revenue of the government that owes it is published for {name}, so it is not drawn as a percentage of it.")
            result[column] = np.nan
            continue
        divisor, owed = macro[revenue], result[column]
        result[column] = share = ratio_at_observations(owed, divisor.where(divisor > 0), _repeated_on(result, column), held_without=False) * 100.0
        if share.notna().any():
            last = share.last_valid_index()
            if owed.last_valid_index() > last:
                print(f"  Note: {name} ends at {macro.loc[last, DATE_COLUMN]:%Y-%m-%d}, before the amount does: the revenue of the government that owes it is not known later.")
        elif owed.notna().any():
            print(f"  Warning: the revenue of the government that owes it is not known in the window for {name}, so it is not drawn as a percentage of it.")
    return result


def _amount_named(metadata: CountryMetadata, column: str) -> str:
    """A curve of debt or interest as the log names it: a level's as the legend does ("Central Public Debt"), an aggregate's by its column's own words."""
    names = dict(metadata.level_names)
    for kind, label in (("debt", metadata.component_debt_label), ("interest", metadata.component_interest_label)):
        for letter, name in names.items():
            if column == component_column(kind, letter):
                return label.format(name)
    return column.split(" (")[0]


def _repeated_on(macro: pd.DataFrame, column: str) -> pd.Series:
    """Whether each row of ``macro`` shows an observation of ``column`` equal to the one before it (``joins.repeats``; none where the frame records none), or is past the last of a column carried on to today that can stand still there."""
    when = microseconds(macro[DATE_COLUMN])
    shown = np.zeros(len(when), dtype=bool)
    for after, through in macro.attrs.get(REPEATS_ATTR, {}).get(column, ()):
        first, last = microseconds([after, through])
        shown |= (when > first) & (when <= last)
        shown[np.searchsorted(when, last) :][:1] = True  # the first row on or after its date, if there is one
    carried_from = macro.attrs.get(PROJECTION_ATTR, {}).get(column)
    if carried_from is not None and (macro_column_kind(column).priced or column in macro.attrs.get(LEVEL_ATTR, ())):
        # A market value carried on by share prices (25.1) stands still after their last month, and a debt that jumps about is held
        # level (54.25, Norway's), while GDP, people and prices go on: each day's own, as every other curve carried on is divided. Until
        # 13.0 the debt kept its last figure's ratio, 2.2 % above the debt drawn over the GDP drawn on 2026-12-29.
        shown |= when > microseconds([carried_from])[0]
    return pd.Series(shown, index=macro.index)


def ratio_at_observations(numerator: pd.Series, denominator: pd.Series, repeated: pd.Series | None = None, *, held_without: bool = True) -> pd.Series:
    """Return ``numerator / denominator``, taken when the numerator is observed and held until its next observation.

    Both series are already carried forward onto the chart's dates, so an
    observation shows as a change of value; one equal to the observation
    before it does not, and ``repeated`` marks the rows showing those
    (``_repeated_on``, batch 54.52: South Africa's debt was the same at the
    ends of 1960 and of March 1961, and its share of GDP stood still until
    April, then jumped). Dividing on every date instead
    would mix dates: Canadian debt before 1990 is a year-end figure (every
    few years in 1933-1943), while TTM GDP changes each quarter, so a year's
    debt would sit over each newer GDP in turn, the ratio falling through
    the year and jumping at its end: a sawtooth that is not in the data.
    Taken at the observation, a year-end debt is divided by the TTM GDP to
    that year end. The ratio ends where the numerator does (federal debt
    alone stops when the aggregate begins). ``held_without``: an observation
    with no denominator holds the ratio before it on, as under -r; False, it is
    blank (--own-revenue, whose revenue can end years before the debt: India's
    states' share stood at its 2019 value to today).
    """
    observed = numerator.notna() & numerator.ne(numerator.shift())
    if repeated is not None:
        observed |= numerator.notna() & repeated
    taken = (numerator / denominator).where(observed)
    return (taken.ffill() if held_without else taken.groupby(observed.cumsum()).ffill()).where(numerator.notna())


def per_person(
    macro: pd.DataFrame, metadata: CountryMetadata, population: pd.Series | None, own_populations: Mapping[str, pd.Series] | None = None
) -> pd.DataFrame:
    """Divide GDP, debt and interest by the population, in dollars per person.

    Each ratio is taken when its series is observed (``ratio_at_observations``),
    with the population interpolated to that date (``population_on``), so the
    curves keep their steps rather than drifting between observations as the
    population grows. A column in ``own_populations`` covers another territory than the
    population drawn for a while (West Germany's GDP and debt, batch 16): its population,
    in persons, is each held until the next date, a date with none meaning the population
    drawn from there. It is the latest on or before each date, not interpolated: each is
    the population of a figure of that column, whichever chart date the figure first shows on.
    """
    columns = _debt_and_interest_columns(macro, metadata)
    if metadata.gdp_column in macro.columns:
        columns.append(metadata.gdp_column)
    if macro.empty or not columns:
        return macro
    result = macro.copy()
    if population is None or not population.notna().any():
        print("  Warning: population is unavailable, so the curves cannot be shown per person.")
        for column in columns:
            result[column] = np.nan
        return result

    people = population_on(result[DATE_COLUMN], population)
    for column in columns:
        divisor = people
        if own_populations is not None and column in own_populations:
            divisor = held_on(result[DATE_COLUMN], own_populations[column]).combine_first(people)
        result[column] = ratio_at_observations(result[column], divisor.where(divisor > 0), _repeated_on(result, column))
    return result


def population_on(dates: pd.Series, population: pd.Series) -> pd.Series:
    """Return the population on each of ``dates`` (indexed like ``dates``).

    Log-linear between estimates (population grows roughly geometrically,
    and before 1946 the Canadian estimates are a year apart); the last
    estimate is held after it; missing before the first.
    """
    known = population.dropna().sort_index()
    when = microseconds(dates)
    known_when = microseconds(known.index)
    # np.interp holds the end values beyond the known range; before the first
    # estimate there is no population, so those dates are blanked.
    values = np.exp(np.interp(when, known_when, np.log(known.to_numpy(dtype=float))))
    values[when < known_when[0]] = np.nan
    return pd.Series(values, index=dates.index)
