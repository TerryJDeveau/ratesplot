"""The inflation of a bond's own years: what consumer prices rose by, a year on average, from a day to the term's end (batch 51.6).

Terry, 2026-12-09 (decision 209, "Yes, build it"), after a diagram of four made-up real rates beside Canada's market
real yield: a second made-up real rate beside the target's (``targets``), "10-Year Yield Less Later Inflation": the
nominal yield of a term less the average yearly rise in consumer prices over the years of that term, counted from the
yield's own month. It is what a bond bought that day and held to its end earned above inflation; not what a market
asked for then, which nobody knew. Against Canada's r30 the 30-year less it is 0.58 points away on average (1991-11 to
2026-10), less the target 0.45, less the past 12 months' rise 1.04.

The rise is the nation's own index's, the one --inflation and --cpi draw, not seasonally adjusted
(``prices.consumer_prices``), from the yield's month to the same month the term's years later, compounded. So:

* none before the index begins (the U.S. 1913-01, Canada 1914-01, the UK 1914-07 …), whose yields may be older;
* the index is read to its last published month whatever the chart's End: a chart ending in 2005 draws what did follow;
* a term not yet over is counted in two parts: its months so far as measured, its years still to come at the inflation
  target in force today (``targets.target_today``), and from the day its bank has set the next one, at that (Hungary's 2.5 % from
  2028, ``targets.targets_to_come``). A yield of a month not yet published has every year to come, so it
  is the yield less the target. Without a target (NaN: China's, decision 271) such a term has no rise, and the line ends
  with the last term that is over;
* over the months to come the index keeps its usual seasonal swing (``_usual_swing``). Compared with another month of
  the year, an unadjusted index carries the season: its usual swing within a year is 0.5 % of it (Japan) to 3.1 %
  (Portugal, the sales of January and July), measured 2026-12-09, which over a 5-year term would move the line by 0.1 to
  0.6 point and back each year;
* a month the index has no figure for (the U.S.' 2025-10, ``prices.MONTH_WITHOUT_INDEX``) is taken midway between its
  neighbours', as the projection of the index takes it.
"""

from __future__ import annotations

from collections.abc import Callable

import numpy as np
import pandas as pd

# The seasonal swing is the average of this many years', as the index's projection to today takes it (batch 43.2).
SWING_YEARS = 8


def _month_numbers(dates: pd.DatetimeIndex) -> np.ndarray:
    """Each date's month, counted in months: a year's December and the next year's January are one apart."""
    return dates.year.to_numpy() * 12 + dates.month.to_numpy() - 1


def _usual_swing(logs: np.ndarray) -> np.ndarray:
    """How far each of the twelve months after the last of ``logs`` (an index's logarithms, monthly) usually stands from an even rise, in logarithms, counted from the last.

    Each month's change less a twelfth of its year's rise, averaged over the
    last ``SWING_YEARS`` years, and added up from the first month to each:
    the twelfth, a whole year on, is 0. None (zeros) for an index shorter
    than that.
    """
    if len(logs) < 12 * SWING_YEARS + 1:
        return np.zeros(12)
    changes = np.diff(logs[-(12 * SWING_YEARS + 1):]).reshape(SWING_YEARS, 12)
    return np.cumsum((changes - changes.mean(axis=1, keepdims=True)).mean(axis=0))


def yearly_rise_after(index: pd.Series, dates: pd.DatetimeIndex, years: int, target: float | Callable[[pd.DatetimeIndex], np.ndarray]) -> np.ndarray:
    """Return, for each of ``dates``, the average yearly rise of the consumer price ``index`` over the ``years`` after its month, in percent.

    ``index``: monthly, each month dated by its first day. Compounded. The
    months after the index's last rise at ``target`` percent a year, or where it is to change at what it gives on each month's first day, with the
    index's usual seasonal swing. NaN before its first month, and with ``target`` NaN for a term not over at its last.
    """
    rises = np.full(len(dates), np.nan)
    if index.empty or not len(dates):
        return rises
    monthly = np.log(index).reindex(pd.date_range(index.index[0], index.index[-1], freq="MS")).interpolate()
    first, last = _month_numbers(monthly.index[[0, -1]])
    at = _month_numbers(dates)
    ahead = np.arange(1, max(int(at.max()) + 12 * years - last, 0) + 1)  # months after the last published
    known = monthly.to_numpy()
    if callable(target):
        months = pd.date_range(monthly.index[-1], periods=len(ahead) + 1, freq="MS")[1:]
        risen = np.cumsum(np.log1p(target(months) / 100.0)) / 12
    else:
        risen = ahead * np.log1p(target / 100.0) / 12
    to_come = known[-1] + risen + _usual_swing(known)[(ahead - 1) % 12]
    logs = np.concatenate([known, to_come])
    inside = at >= first
    begins = at[inside] - first
    rises[inside] = np.expm1((logs[begins + 12 * years] - logs[begins]) / years) * 100.0
    return rises


def first_to_come(index: pd.Series, years: int) -> pd.Timestamp:
    """The first day whose term of ``years`` is not over at the last month of ``index``: the month after the one that many years before it."""
    return pd.Timestamp(index.index[-1]) - pd.DateOffset(years=years) + pd.DateOffset(months=1)
