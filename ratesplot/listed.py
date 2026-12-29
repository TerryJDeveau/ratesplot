"""The value of each nation's listed companies, an amount beside debt and GDP (--listed, 25.1).

Terry, 2026-12-26: "Your suggestion of the total value of a nations companies is
good. Let's try it. Are multinationals an issue?" They are, in two ways. Whose
company one is: by where it is resident, as the national accounts count, or by
where its shares are listed, as the exchanges do; for Ireland, where
multinationals have their legal seats and their shares are listed in New York,
167 against 28 % of GDP in 2018. So the figure is by residence wherever a
nation's accounts give it, and the legend says "(by place of listing)" where
they don't.
And a company's value is that of its whole business, wherever that is: no source
splits it by place, and nothing here corrects for it.

Drawn from its data files alone (``ratesplot/data/listed/``, a file for each
nation, in its currency, dated by the last day of the quarter or year): no
drawing asks a source for it. The daily job writes them
(``tools/bake_archives.py --only listed``), from the sources ``listed_sources``
names.

**Carried on to today by share prices**, not at a pace (``share_prices``,
``latest.project_to_now``): a market value has no pace, and the nation's own
share-price index (``equities``), which the program holds by the month, says
where the shares have gone since. No source publishes the value of the moment
for these nations, so it is worked out, and drawn faint as every projection is.
Tested at each figure since 2000 (2026-12-29,
``G:\\Research\\Claude\\ratesplot_b251\\backtest.py``): the next quarter's published
figure is met within 2.6 to 6.3 % (root mean square) for eighteen of the twenty
with quarters, Ireland within 7.6 and Romania 10.3, where the last figure held
level misses by 7 to 13; a year ahead, within 3.6 to 8.2 % for seventeen.
What it can't know is new listings, and companies that leave.
"""

from __future__ import annotations

import pandas as pd

from .baked import read_series
from .config import DATE_COLUMN, LISTED_COLUMN, LISTED_NONE, PlotConfig, nation_by_key
from .equities import share_index
from .latest import _recent_enough

LISTED_BAKED_SOURCE = "listed"
# What the log says of a nation's figure where a reader of its curve should know more than the legend has room for.
_NOTES = {
    "us": "the shares of exchange-traded and closed-end funds, which themselves hold the companies, are taken out of the Federal Reserve's total",
    "ie": "companies resident in Ireland, multinationals with their legal seat there among them, whose business and listing are mostly elsewhere; to 2012 by the year",
    "mx": "by the national accounts, whose figure stands 1.3 to 1.45 times above that of the companies on its exchange, partly for listed trusts and holding companies",
    "in": "the World Bank's figures for 2018 and 2025, which add India's two exchanges, are left out",
    "nz": "the World Bank has no figures for 2010 and 2011",
    "eu": "the companies of the 27 members, by the year; carried on to today by the euro area's share prices",
}


def listed_value(key: str) -> pd.Series | None:
    """The value of nation ``key``'s listed companies, in its currency, by the last day of each quarter or year; None where no source gives it (Iceland), or its file is gone."""
    if key in LISTED_NONE:
        return None
    values = read_series(LISTED_BAKED_SOURCE, key)
    return None if values is None else values.dropna()


def listed_earliest(key: str) -> pd.Timestamp | None:
    """The first figure of nation ``key``, for the coverage warning; None where it has none."""
    values = listed_value(key)
    return None if values is None else values.index[0]


def fetch_listed(key: str, config: PlotConfig) -> pd.DataFrame | None:
    """Nation ``key``'s listed companies' value for its chart (--listed), date-indexed, a column of its own; None where the chart does not draw it, with a word in the log where that is because there is no figure."""
    if not config.draws_listed:
        return None
    nation = nation_by_key(key)
    values = listed_value(key)
    if values is None:
        why = "no source that a program may read publishes it" if key in LISTED_NONE else "it is not in the program's history, and no drawing asks a source for it"
        print(f"  Warning: the value of {nation.name}'s listed companies is not drawn: {why}.")
        return None
    last = values.index[-1]
    if config.start is not None and last < config.start:
        carried = config.projections and config.quotes_can_reach
        if not carried or not _recent_enough(values, last, config.end, config):
            why = "it is too old to be carried on to the End" if carried else "nothing carries it on (--projections, on a chart that reaches today)"
            print(f"  Warning: the value of {nation.name}'s listed companies is not drawn: its last figure is of {last:%Y-%m-%d}, before Start, and {why}.")
            return None
    if key in _NOTES:
        print(f"  Note: listed companies' value: {_NOTES[key]}.")
    return values.rename(LISTED_COLUMN).to_frame().rename_axis(DATE_COLUMN)


def share_prices(key: str, config: PlotConfig) -> pd.Series | None:
    """The share-price index nation ``key``'s value is carried on by, month averages by each month's first day; None where the chart does not draw the value, or there is no index."""
    if not config.draws_listed or key in LISTED_NONE:
        return None
    try:
        return share_index(key)
    except ValueError as exc:
        print(f"  Warning: {exc}; the value of its listed companies is held at its last figure.")
        return None
