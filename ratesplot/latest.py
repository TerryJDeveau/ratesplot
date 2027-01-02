"""The latest values (--cur, on unless --no-cur), and the projections to today (--projections, on unless --no-projections).

The regular sources publish with a lag: FRED's Treasury yields follow the
Treasury by a business day or more, the Bank of Canada posts each day's
benchmark yields after the day, and FRED's federal debt is quarterly and a
quarter or more behind. With --cur each is carried forward from a faster
source, and to the minute by intraday quotes:

* U.S. yields: the Treasury's own daily par yield curve
  (``TREASURY_YIELD_CURVE_URL``), the figures FRED's DGS series carry a day
  or more later, for the days FRED does not have yet.
* U.S. federal debt: the Treasury's Debt to the Penny, daily and one day
  behind, from the day after the quarter FRED's last GFDEBTN value closes.
* Both countries' yields: CNBC's intraday quotes, for a day after the last
  official one. They are market quotes of the moment, not closing figures,
  so they are provisional; the subtitle gives their time.

  The feed quotes the traded (on-the-run) issues, not the official fitted
  curves, and on 2026-09-25 its closes differed from the official ones by
  up to 6 basis points (U.S. 3-month -6, 2-year +5, 10- and 30-year +1;
  Canada about -1.5). Appended as they are, the quotes would put a false
  step of that size on each line. So when the official series ends on the
  business day before the quote, the day's move in the feed (its "change"
  field, which survives the close) is added to the official close; only
  otherwise is the quote used as it is. Quotes from 17:00 on are the next
  day's session and are not used.

Only what the regular series lack, up to ``config.end``, is added, and it
is fetched only then: a window ending in the past is drawn exactly as before.
A source that fails prints a warning and adds nothing. GDP, interest,
population and Canadian debt have no faster free source than the
quarterly statistics already used.

For those, a chart reaching today gets the effect of a debt clock
(usdebtclock.org, whose figures are each "base + rate x time elapsed";
Terry, 2026-09-28: emulate it, without scraping it), with --projections,
which has had no connection with --cur since batch 11 (Terry, 2026-10-27,
decision 72; --cur turned both on and off before). Each right-axis curve
is carried from its last observation to the chart's last date along the
straight line of its own change over the year before
(``project_to_now``). The projected stretch is drawn fainter, and its end
label reads "≈" (plotting). Quarterly figures are dated by the quarter's
last day, the day they describe (``frames.at_quarter_end``), so a
projection starts where the data really end (``observed_through``).
The population and the consumer price index, which each nation's
preparation fetches apart from that frame, are carried on by the same
rule (``project_series``, batch 43.1), and the inflation curve's projected
stretch is the twelve-month rise of the projected index
(``rates.projected_inflation``). Batch 43.2 tested formulas against each
series' history (tools/projection_test.py): the index not seasonally
adjusted goes on with its seasonal swing (``seasonal``, ``_formula_for``),
which beat the straight line for each nation; a sum over a trailing year
(GDP, interest, the balance of payments' pair) at its pace over the half
year before (``_pace_span``), which beat the year's for each nation, a
year's pace lagging such a sum's turns. A debt whose quarters typically
move by more than 4 % is held level at its last figure (batch 54.25;
Terry, 2026-12-23, decision 252: "Hold it flat"; ``_typical_move``): of the
nations' debts, Norway's total and its central government's alone, whose
jumps up and back no pace foresees.

Canadian debt (the aggregate and the federal level) is not projected blind:
the Bank of Canada counts the Government of Canada's market debt (bills and
bonds outstanding) each business day, a few days behind
(``cdn_market_debt``). Its change is observed, the rest of the curve is
projected at its own pace (``_market_steered``). Tested on the quarters
since 2010, standing at each quarter's start, this predicts the next
quarter's debt with a root-mean-square error of 33 billion dollars for the
federal level and 37 for the aggregate, against 45 and 48 for the pace
alone. It is a better projection, not data: it is drawn as one.

The current account's credits and debits (the balance of payments, batch 23)
follow trade likewise where trade's figures run later (batch 43.3,
``_trade_steered``): the U.S.', Canada's (batch 43.3c) and the UK's trade comes a
quarter sooner from their monthly trade releases (``payments``,
``uk_data.ONS_SOONER``), and is about two thirds of each (Canada's four fifths). Trade's twelve-month sum is observed to its last
quarter, the rest (income) goes on at its own pace. Tested from 2000,
standing at each quarter's end with the next quarter's trade known, the next
quarter's sums came within 0.22 to 0.53 of the half year's pace's
root-mean-square error (the U.S.' credits 0.60 % against 1.85 %; Canada's
receipts and payments within 0.16 and 0.24, tested 2026-11-24); with one
month of the three known, within 0.69 to 0.83.
"""

from __future__ import annotations

import io
import time
from typing import Callable, Iterable

import numpy as np
import pandas as pd

from .config import (
    BOC_CDN_MARKET_DEBT_SERIES,
    BOC_SERIES_URL,
    CDN_DEBT_COLUMN,
    CNBC_QUOTE_URL,
    DATE_COLUMN,
    LATEST_QUOTE_TIMEOUT_SECONDS,
    MARKET_TIMEZONE,
    NATIONS,
    QUOTE_SYMBOLS,
    TREASURY_DEBT_TO_PENNY_URL,
    TREASURY_YIELD_CURVE_URL,

    YIELD_COLUMNS,
    SERIES_KINDS,
    PlotConfig,
    SeriesKind,
    component_column,
    macro_column_kind,
    nation_by_key,
)
from .baked import newer_published, read_series
from .frames import at_middle_of_month
from .http import PUBLISHED_BAKE_OF, baked_alone, downloads_of, latest_get, note_quote_seconds, parse_boc_csv
from .metal_quotes import quotes_of_the_moment

# Where ``plotting.prepare_us`` / ``prepare_cdn`` record, in the yields frame's
# ``attrs``, the time of the newest quote added (for the subtitle).
QUOTE_TIME_ATTR = "latest_quote_time"
# Where ``extend_us_yields`` and ``extend_cdn_yields`` record, in the same, the last day published before the quotes: every row after it
# is one of them, so a long gap there is a source that is late, not days without a yield (``plotting._broken_at_gaps``).
QUOTED_AFTER_ATTR = "quoted_after"

# Chart column -> CNBC symbol, per country: ``config.QUOTE_SYMBOLS`` (here
# until batch 11.3).
# Chart column -> column of the Treasury's yield-curve file (the file has all
# eleven, and the 1.5-, 2- and 4-month, which the program does not draw;
# its 2026 columns read 2026-11-03).
_TREASURY_COLUMNS = {
    "1-Month": "1 Mo", "3-Month": "3 Mo", "6-Month": "6 Mo", "1-Year": "1 Yr", "2-Year": "2 Yr",
    "3-Year": "3 Yr", "5-Year": "5 Yr", "7-Year": "7 Yr", "10-Year": "10 Yr", "20-Year": "20 Yr", "30-Year": "30 Yr",
}
# The same of its real yield curve (batch 13.3; its 2026 file read 2026-11-04,
# its columns in capitals), the source of FRED's DFII series. The feed quotes
# no real yield, so a real yield's line goes no further than this.
_TREASURY_REAL_COLUMNS = {
    "5-Year Real": "5 YR", "7-Year Real": "7 YR", "10-Year Real": "10 YR", "20-Year Real": "20 YR", "30-Year Real": "30 YR",
}
# Each of the Treasury's curves, as its files' ``type`` names it, with its columns.
_TREASURY_CURVES = (("daily_treasury_yield_curve", _TREASURY_COLUMNS), ("daily_treasury_real_yield_curve", _TREASURY_REAL_COLUMNS))
# A quoted yield outside this range (percent) is a bad print and is left out.
_PLAUSIBLE_YIELD = (-5.0, 50.0)
# From this hour (market time) the feed's U.S. quotes are the next day's session:
# at 17:05 on 2026-09-28 its previous close was that day's close. The day's
# official figures are due by then, so such quotes are not used.
_NEXT_SESSION_HOUR = 17
# Debt to the Penny must agree this closely (fraction) with FRED's value for
# the same quarter end, or the two are not the same measure and are not joined.
_DEBT_JOIN_TOLERANCE = 0.001


# Where ``project_to_now`` records, in the macro frame's ``attrs``, the date each
# projected column's observations end: {column: date}; and the columns among
# them that follow market debt (``_market_steered``): [column, ...].
PROJECTION_ATTR = "projected_from"
STEERED_ATTR = "steered_by_market_debt"  # and since batch 43.3 the columns trade steers (``_trade_steered``)
LEVEL_ATTR = "projected_level"  # the columns held level (``_LEVEL_TYPICAL_MOVE``): [column, ...]
# A curve whose last observation is older than this is not projected: that is
# a series that ended (federal debt alone, pre-1933) or a live source that
# failed, leaving only the baked history.
_PROJECTION_MAX_AGE_DAYS = 400
# A yearly series' own limit, two years and a half (batch 54.36; Terry, 2026-12-23: "I approve. Build it in"): Japan's
# population, the only one now, is an estimate for the middle of a year published the year after, so each has to last until
# the next comes: about 730 days, 812 at the longest seen (FRED's vintages, 2015 to 2026). At 400 it had no line for eleven
# months of every year, and none at all under the default Start. Yearly: its last figures further apart than this.
_YEARLY_PROJECTION_MAX_AGE_DAYS = 913
_YEARLY_GAP_DAYS = 300
# The rate of a projection is the curve's change over this many days before its last observation.
_PROJECTION_RATE_DAYS = 365
# A sum over a trailing year (GDP, interest, the balance of payments' pair)
# goes on at its change over half a year instead (batch 43.2, ``_pace_span``):
# the figure on or before this many days back is the one two quarters (six
# months) before, whose spans run 181 to 184 days.
_HALF_YEAR_DAYS = 181
# A debt whose typical quarter since 2000 moves it by more than this fraction, up or down, is projected level at its last
# figure (batch 54.25, decision 252; ``_typical_move``). Measured 2026-12-23 on every nation's debts, each level's too:
# Norway's central government 6.3 %, its total 4.5; then Denmark's and Australia's central governments 3.2, every other
# under 2.8. Tested on Norway's quarters since 2000, one and two ahead, the average error of its central government's
# debt was 10.5 % held level, 12.3 at the year's pace, 11.3 at two years'; the other nations' did worse held level, on average.
# But a debt that grows that fast steadily (decision 272; ``_grows_steadily``) goes on at its pace: half of China's official
# debt's quarters are up by 2.9 to 5.0 %, where half of Norway's total's change it by -2.0 to +6.3 %.
# Measured 2026-12-24 on every nation's debts, each level's too: China's total and its local governments' alone are released.
_LEVEL_TYPICAL_MOVE = 0.04
_TYPICAL_MOVE_SINCE = pd.Timestamp("2000-01-01")
# Fewer changes from quarter to quarter than this (two years') say nothing typical.
_TYPICAL_MOVE_MIN_QUARTERS = 8
# The Canadian debt curves steered by market debt (``_market_steered``).
_MARKET_STEERED_COLUMNS = (CDN_DEBT_COLUMN, component_column("debt", "f"))
# Market debt is read as the median of each day and the two before. Once a
# month new treasury bills settle a day before the old ones mature, lifting
# the total by about 2 % for that day (2025: every month); 2026-07-03 read
# 9.6 % high for one day. The median drops such a day and follows a real
# change (a new bond, a maturity) one business day late.
_MARKET_DEBT_MEDIAN_DAYS = 3
# Market debt must be known this close (days) before the dates it is read at:
# the curve's last observation, and the year before it.
_MARKET_DEBT_MAX_GAP_DAYS = 7


def _quotes_can_reach(config: PlotConfig) -> bool:
    """True when the window ends late enough for the day's quotes to fall in it (``config.QUOTE_MAX_AGE_DAYS``)."""
    return config.quotes_can_reach


def observed_through(dates: pd.Index | pd.Series) -> pd.Timestamp | None:
    """Return the date a series' last observation describes, given its observation dates (None if none).

    Every series is dated by the day its values describe (a quarterly
    figure by the quarter's last day, see ``frames.at_quarter_end``), so
    that is simply its last date.
    """
    stamps = pd.to_datetime(pd.Series(dates).dropna())
    return pd.Timestamp(stamps.max()) if len(stamps) else None


def _yearly(known: pd.Series | None, start: pd.Timestamp) -> bool:
    """Whether a series is published by the year (batch 54.36): its last three figures to ``start`` each about a year apart. ``known``: its figures by their dates, in order (None: not known)."""

    dates = known.loc[:start].dropna().index[-3:] if known is not None else ()
    return len(dates) == 3 and all((later - earlier).days >= _YEARLY_GAP_DAYS for earlier, later in zip(dates, dates[1:]))


def _recent_enough(known: pd.Series | None, start: pd.Timestamp, end: pd.Timestamp, config: PlotConfig) -> bool:
    """Whether a series whose last figure is ``start``'s is carried on to ``end``: no older than ``_PROJECTION_MAX_AGE_DAYS``, or, one published by the year (``_yearly``), ``_YEARLY_PROJECTION_MAX_AGE_DAYS`` (batch 54.36)."""
    return (end - start).days <= config.setting("projection-days-yearly" if _yearly(known, start) else "projection-days")


def project_to_now(
    data: pd.DataFrame,
    observed: dict[str, pd.Timestamp],
    config: PlotConfig,
    history: pd.DataFrame,
    market: pd.Series | None = None,
    trade: pd.DataFrame | None = None,
    share_prices: pd.Series | None = None,
) -> pd.DataFrame:
    """Carry each column of ``observed`` from the date its data end to the frame's last date (see the module docstring).

    ``data`` is a macro frame (a ``DATE`` column plus one column per curve,
    each held forward to the chart's last date); ``observed`` gives each
    curve's last observation date (``observed_through``); ``history`` holds
    the same curves over their whole span, date-indexed, since ``data`` may
    start after the year the pace is measured over. Along the way the value
    grows at the curve's own rate over that year, in a straight line as a
    debt clock does; a sum over a trailing year at its rate over the half
    year (``_pace_span``, batch 43.2), and a debt that jumps about from quarter
    to quarter stays level (``_LEVEL_TYPICAL_MOVE``, batch 54.25; recorded in
    ``attrs[LEVEL_ATTR]``). With ``market`` (Canadian market debt, from
    ``market_debt_for_projection``) the Canadian debt curves follow it
    instead (``_market_steered``); with ``trade`` (the trade pair's
    twelve-month sums, date-indexed, from ``payments.trade_for_projection``)
    the current account's credits and debits follow trade's where it runs
    later (``_trade_steered``, batch 43.3). The listed companies' value follows
    ``share_prices``, the nation's index (``_share_price_steered``, 25.1), and
    has no pace of its own. Rows are added at each starting date so a
    projection begins exactly where its data end. Only with --projections,
    whatever --cur is, on a chart reaching today; the columns projected, with
    their starting dates, are recorded in ``attrs[PROJECTION_ATTR]``.
    """
    if not config.projections or data.empty or not observed or not _quotes_can_reach(config):
        return data
    end = data[DATE_COLUMN].max()
    # Only a smooth series is projected (batch 42.1, ``config.SERIES_KINDS``).
    starts = {
        column: start
        for column, start in observed.items()
        if column in data.columns and macro_column_kind(column).projected and start is not None and start < end
        and _recent_enough(history[column].sort_index() if column in history.columns else None, start, end, config)
    }
    if not starts:
        return data

    data = data.sort_values(DATE_COLUMN).reset_index(drop=True)
    new_dates = sorted(set(starts.values()) - set(data[DATE_COLUMN]))
    if new_dates:
        attrs = dict(data.attrs)  # concat drops them: the repeated observations (``joins.REPEATS_ATTR``)
        data = pd.concat([data, pd.DataFrame({DATE_COLUMN: new_dates})], ignore_index=True)
        data.attrs.update(attrs)
        data = data.sort_values(DATE_COLUMN).reset_index(drop=True)
        added = data[DATE_COLUMN].isin(new_dates)
        for column in data.columns.drop(DATE_COLUMN):
            # The held value, but not past a curve's own last value.
            held = data[column].ffill().where(data[column].bfill().notna())
            data.loc[added, column] = held[added]

    print(f"Projecting to {end:%Y-%m-%d} at each curve's pace before its last data (--projections):")
    projected: dict[str, pd.Timestamp] = {}
    steered_columns: list[str] = []
    level_columns: list[str] = []
    for column, start in starts.items():
        if column not in history.columns:
            continue
        found = _year_before(history[column], start)
        if found is None:
            continue
        (_base_date, value), earlier = found
        kind = macro_column_kind(column)
        days, words = _pace_span(kind)
        paced = found if days == _PROJECTION_RATE_DAYS else _year_before(history[column], start, days)
        per_day = _per_day(*paced)
        later = data[DATE_COLUMN] > start
        if kind.priced:
            data.loc[data[DATE_COLUMN] == start, column] = value  # blank where it ended before the window or between two rows (``joins.align_macro``)
        elif not _yearly(history[column].sort_index(), start):
            # Not past the year ``joins.align_macro`` holds a value for; a yearly figure's next takes longer (54.36;
            # South Korea's interest for 2024 was its last at the end of 2026, decision 260).
            later &= data[column].notna()
        elapsed = (data.loc[later, DATE_COLUMN] - start).dt.days
        steered = None
        if market is not None and column in _MARKET_STEERED_COLUMNS:
            steered = _market_steered(data.loc[later, DATE_COLUMN], start, value, earlier, market)
            if steered is None:
                print(f"  Warning: Government of Canada market debt does not cover the year to {start:%Y-%m-%d}; {column} goes on at its own pace alone.")
        elif trade is not None and column in trade.columns:
            # None where trade ends no later than the curve: then trade at its pace and the rest at its are the curve's own pace.
            steered = _trade_steered(data.loc[later, DATE_COLUMN], start, value, paced[1], trade[column])
        elif kind.priced:
            steered = _share_price_steered(data.loc[later, DATE_COLUMN], start, value, share_prices)
            if steered is None:
                print(f"  {column}: ends at {start:%Y-%m-%d}: no share prices are known after it to carry it on by")
                continue
        projected[column] = start
        if steered is not None:
            values, note = steered
            data.loc[later, column] = values
            steered_columns.append(column)
            print(f"  {column}: from {start:%Y-%m-%d}, {note}")
            continue
        move = _typical_move(history[column]) if kind.is_debt else None
        if move is not None and move > config.setting("projection-level") and not _grows_steadily(history[column], move):
            data.loc[later, column] = value
            level_columns.append(column)
            print(f"  {column}: from {start:%Y-%m-%d}, level at that figure: a typical quarter moves it by {move:.1%}, too much for a pace")
            continue
        data.loc[later, column] = value + per_day * elapsed
        pace = per_day * 365 / value if value else float("nan")
        print(f"  {column}: from {start:%Y-%m-%d}, {pace:+.1%} a year, {words}")
    data.attrs[PROJECTION_ATTR] = projected
    data.attrs[STEERED_ATTR] = steered_columns
    data.attrs[LEVEL_ATTR] = level_columns
    return data


def projections_drawn(macro: pd.DataFrame) -> dict[str, pd.Timestamp]:
    """The projected columns of ``macro``, each with the date its data end (``PROJECTION_ATTR``), but those with nothing past it: under --own-revenue a curve can end earlier, with its government's revenue, and is then no projection."""
    return {
        column: start for column, start in macro.attrs.get(PROJECTION_ATTR, {}).items()
        if column not in macro.columns or macro.loc[macro[DATE_COLUMN] > start, column].notna().any()
    }


def project_series(
    values: pd.Series, config: PlotConfig, kind_key: str, name: str, *, adjusted: bool = False
) -> tuple[pd.Series, pd.Timestamp | None]:
    """``values``, a lone smooth series (date-indexed), carried past its last figure as ``project_to_now`` carries a curve; with that figure's date, or None where it is not carried (batch 43.1).

    The population and the consumer price index, which each nation's
    preparation fetches apart from the macro frame (for -p, --population,
    --cpi and --constant), and through the index the inflation curve
    (``rates.projected_inflation``). The same rule: only with --projections,
    on a chart reaching today, a series whose last figure is recent enough
    for how often it is published (``_recent_enough``), with a figure a year
    before it (``_year_before``); from that figure by the formula batch 43.2's test
    chose for it (``_formula_for``). ``kind_key`` its kind
    (``config.SERIES_KINDS``): a series observed a month at a time (the price
    index) gets a figure for each month after its last, dated by the month's
    first day as its own figures are, through the month after the End's, so
    that the line through the months' points (their middles with Daily
    values) reaches the End; a series of moments (the population), one
    figure, on the End. ``adjusted``: the series is seasonally adjusted (the
    index --cpi:sa draws). ``name`` says which in the message log, with its
    pace.
    """
    known = values.dropna().sort_index()
    end = config.end
    if not config.projections or known.empty or not SERIES_KINDS[kind_key].projected or not _quotes_can_reach(config):
        return values, None
    start = pd.Timestamp(known.index[-1])
    if start >= end or not _recent_enough(known, start, end, config):
        return values, None
    found = _year_before(known, start)
    if found is None:
        return values, None
    if SERIES_KINDS[kind_key].period == "month":
        dates = pd.date_range(start + pd.DateOffset(months=1), end.to_period("M").to_timestamp() + pd.DateOffset(months=1), freq="MS")
    else:
        dates = pd.DatetimeIndex([end])
    formula, words = _formula_for(kind_key, adjusted)
    projected = formula(known, dates)
    if projected is None:
        formula, words = straight, ""
        projected = straight(known, dates)
    ahead = pd.Series(projected, index=dates, name=values.name)
    if formula is straight:
        base, earlier = found
        pace = _per_day(base, earlier) * 365 / base[1] if base[1] else float("nan")
    else:
        logs, period = _period_logs(known)
        pace = float(np.exp(logs.iloc[-1] - logs.iloc[-1 - _STEPS_A_YEAR[period]])) - 1
    print(f"Projecting {name} to {end:%Y-%m-%d} from {start:%Y-%m-%d}, {pace:+.1%} a year{words} (--projections).")
    return pd.concat([values.loc[values.index <= start], ahead]), start


# The years whose seasonal swing carries on a monthly index not seasonally
# adjusted (``seasonal``): batch 43.2's test (tools/projection_test.py), which
# tried 1, 2, 3, 5, 8 and 10.
SEASONAL_SWING_YEARS = 8


def _formula_for(kind_key: str, adjusted: bool) -> tuple[Formula, str]:
    """The formula a lone series is carried on by, and the words the message log adds after its pace (batch 43.2).

    Chosen by ``tools/projection_test.py``, which stood at each month from
    2000 and again from 2015, projected the three months after with each
    formula, and compared each with the figure published. The consumer price
    index not seasonally adjusted (the one the inflation curve and
    --constant read, and --cpi draws): the year's rate with the seasonal
    swing of the eight years before, which beat the straight line for each
    of the four nations at one, two and three months, the one-month error
    from 2000 0.343 against 0.393 per cent (Canada), 0.326 against 0.381 (the
    U.S.), 0.279 against 0.384 (the UK), 0.316 against 0.373 (Germany). The
    index seasonally adjusted: the straight line, which nothing beat by more
    than a hundredth of itself. Every other series: the straight line, until
    the test is run on it.
    """
    if kind_key == "price_index" and not adjusted:
        return seasonal(SEASONAL_SWING_YEARS), f", with the seasonal swing of the {SEASONAL_SWING_YEARS} years before"
    return straight, ""


def _pace_span(kind: SeriesKind) -> tuple[int, str]:
    """The days a right-axis curve's projection measures its pace over (``project_to_now``), and the words the message log says it in (batch 43.2).

    Chosen by ``tools/projection_test.py``, standing at each figure from 2000
    and again from 2015 and projecting the next two. A sum over a trailing
    year (GDP, interest at every level, the balance of payments' credits
    and debits: ``kind.period`` "12 months"): its change over the half year
    before, ``_HALF_YEAR_DAYS``, which beat the year's for every such series
    of the four nations at one and two figures ahead, by 19 to 21 per cent
    of the error on average and by at least a tenth for each nation's
    aggregate; a year's change lags such a sum's turns, its figure a year
    back being the sum of the year before that. Debt (a stock, Canada's
    steered by market debt) and the rest: the year's, which nothing beat by
    a tenth. A debt that jumps about has no pace: ``_typical_move``.
    """
    if kind.period == "12 months":
        return _HALF_YEAR_DAYS, "its pace over the half year before"
    return _PROJECTION_RATE_DAYS, "its pace over the year before"


def _typical_move(series: pd.Series) -> float | None:
    """The median change of ``series`` (date-indexed) from one quarter's last figure to the next's since 2000, up or down, as a fraction of the first; None with too few (``_TYPICAL_MOVE_MIN_QUARTERS``).

    A debt's at more than ``_LEVEL_TYPICAL_MOVE`` is held level by
    ``project_to_now`` (batch 54.25), unless it grows as fast as that
    (``_grows_steadily``). By quarters whatever the series is
    figured by, so a daily or monthly one is measured as a quarterly one;
    only quarters next to each other count.
    """
    moves = _quarters_changes(series).abs()
    return float(moves.median()) if len(moves) >= _TYPICAL_MOVE_MIN_QUARTERS else None


def _quarters_changes(series: pd.Series) -> pd.Series:
    """Each change of ``series`` (date-indexed) from one quarter's last figure to the next's since 2000, as a fraction of the first; none across a quarter without a figure."""
    figures = series.dropna().sort_index().loc[_TYPICAL_MOVE_SINCE:]
    figures = figures[figures > 0]
    if figures.empty:
        return pd.Series(dtype=float)
    return figures.resample("QE").last().pct_change(fill_method=None).dropna()


def _grows_steadily(series: pd.Series, move: float) -> bool:
    """Whether a debt whose typical quarter moves it by ``move`` (``_typical_move``) does so by growing, or falling, at much the same rate, not by jumping about: the middle half of its changes spans less than ``move`` (decision 272)."""
    changes = _quarters_changes(series)
    return float(changes.quantile(0.75) - changes.quantile(0.25)) < move


def _year_before(
    series: pd.Series, start: pd.Timestamp, days: int = _PROJECTION_RATE_DAYS
) -> tuple[tuple[pd.Timestamp, float], tuple[pd.Timestamp, float]] | None:
    """A curve's figure on or before ``start`` and its figure on or before a year (``_PROJECTION_RATE_DAYS``, or ``days``) before that, each ``(date, value)``; None without both.

    A projection runs from the first at the pace between the two (``_per_day``).
    """
    series = series.sort_index()
    base = series.loc[:start].dropna()
    earlier = series.loc[: start - pd.Timedelta(days=days)].dropna()
    if base.empty or earlier.empty:
        return None
    return (pd.Timestamp(base.index[-1]), float(base.iloc[-1])), (pd.Timestamp(earlier.index[-1]), float(earlier.iloc[-1]))


def _per_day(base: tuple[pd.Timestamp, float], earlier: tuple[pd.Timestamp, float]) -> float:
    """The pace a projection goes on at: the change between two figures (``_year_before``), a day.

    By the days between them, not a year's 365 (batch 43.1): a figure missing a
    year before the last moves the earlier one back, and the change counts the
    longer span (the U.S. price index has no 2025-10, so its 2026-10 is measured
    from 2025-09, 395 days before). A quarter-end figure's year is 365 or 366
    days, a daily one's up to three days more over a weekend.
    """
    return (base[1] - earlier[1]) / (base[0] - earlier[0]).days


# ---------------------------------------------------------------------------
# The formulas a lone series may be carried on by (batch 43.2)
# ---------------------------------------------------------------------------
#
# Each takes a series' known figures (date-indexed, sorted, the last the
# projection's base) and the dates after it to project to, and returns the
# projected values, or None where the series has too little history.
# ``tools/projection_test.py`` stands at each past figure of each nation's
# history, projects the figures that followed with each, and reports the
# errors; ``_formula_for`` names the one a lone series is carried on by, and
# ``_pace_span`` the span a right-axis curve's pace is measured over. Those
# counting periods take a series figured monthly or quarterly
# (``_period_logs``); a monthly one is dated by each month's first day
# (``prices._by_month``).

Formula = Callable[[pd.Series, pd.DatetimeIndex], "np.ndarray | None"]


def straight(known: pd.Series, dates: pd.DatetimeIndex) -> np.ndarray | None:
    """A straight line from the last figure at its pace over the year before (``_year_before``, ``_per_day``): the debt clock's rule, and every lone series' before batch 43.2."""
    found = _year_before(known, known.index[-1])
    if found is None:
        return None
    base, earlier = found
    return base[1] + _per_day(base, earlier) * (dates - base[0]).days.to_numpy()


def half_year(known: pd.Series, dates: pd.DatetimeIndex) -> np.ndarray | None:
    """A straight line from the last figure at its pace over the half year before (``_HALF_YEAR_DAYS``): a sum over a trailing year's (``_pace_span``)."""
    found = _year_before(known, known.index[-1], _HALF_YEAR_DAYS)
    if found is None:
        return None
    base, earlier = found
    return base[1] + _per_day(base, earlier) * (dates - base[0]).days.to_numpy()


def growth(known: pd.Series, dates: pd.DatetimeIndex) -> np.ndarray | None:
    """Steady percentage growth from the last figure at its rate over the year before, by the days between (``_year_before``)."""
    found = _year_before(known, known.index[-1])
    if found is None or found[0][1] <= 0 or found[1][1] <= 0:
        return None
    (base_date, base), (earlier_date, earlier) = found
    per_day = np.log(base / earlier) / (base_date - earlier_date).days
    return base * np.exp(per_day * (dates - base_date).days.to_numpy())


# A period's code for ``pd.Period`` and how many make a year: the periods a
# formula counting them reads a series by (``_period_logs``).
_STEPS_A_YEAR = {"M": 12, "Q": 4}


def _figure_period(known: pd.Series) -> str | None:
    """How often a series is figured, by the median spacing of its last nine figures: "M" (monthly), "Q" (quarterly), or None (yearly or less, or too few)."""
    gaps = pd.Series(pd.DatetimeIndex(known.index[-9:])).diff().dt.days.dropna()
    if gaps.empty:
        return None
    gap = float(gaps.median())
    return "M" if gap <= 45 else "Q" if gap <= 135 else None


def _period_logs(known: pd.Series) -> tuple[pd.Series, str] | tuple[None, None]:
    """A series' logarithms by period (``pd.Period``: its months or its quarters, ``_figure_period``), a period missing within it filled in a straight line between its neighbours', with the period's code; ``(None, None)`` for a figure not above 0 or a series figured less often than quarterly.

    The U.S. index has no 2025-10 (``prices.MONTH_WITHOUT_INDEX``): a
    formula reading it reads the middle of 2025-09's and 2025-11's. Older
    figures a year apart (a population's before its quarters) are filled in
    between the same way.
    """
    period = _figure_period(known)
    values = known.to_numpy(dtype=float)
    if period is None or (values <= 0).any():
        return None, None
    periods = pd.DatetimeIndex(known.index).to_period(period)
    logs = pd.Series(np.log(values), index=periods)
    logs = logs[~logs.index.duplicated(keep="last")]
    return logs.reindex(pd.period_range(periods[0], periods[-1], freq=period)).interpolate(), period


def _steps_after(last: pd.Timestamp, period: str, dates: pd.DatetimeIndex) -> np.ndarray:
    """How many periods (``period``: months or quarters) each of ``dates`` falls after the figure dated ``last``.

    The whole periods between theirs, plus the difference of their days into
    them over a period's average length: a whole number, kept as an integer,
    for every date as far into its period as ``last`` (each month's first
    day after a monthly index's, a quarter's middle after a population's).
    """
    last = pd.Timestamp(last)
    length = 365.25 / _STEPS_A_YEAR[period]

    def into(day: pd.Timestamp) -> int:
        return (day - day.to_period(period).start_time).days

    steps = np.array([(day.to_period(period) - last.to_period(period)).n + (into(day) - into(last)) / length for day in dates])
    return steps.astype(int) if np.array_equal(steps, np.round(steps)) else steps


def _carried(values: list[float], last: int, steps: np.ndarray) -> np.ndarray:
    """The figures ``steps`` periods after position ``last`` of the logarithms ``values`` (the projected ones appended), between two periods' in a straight line."""
    if steps.dtype.kind == "i":
        return np.exp(np.array([values[last + n] for n in steps]))
    return np.exp(np.interp(steps, np.arange(len(values) - last), values[last:]))


def quarter(known: pd.Series, dates: pd.DatetimeIndex) -> np.ndarray | None:
    """Steady growth from the last figure at its rate over the three months before (a series figured monthly or quarterly)."""
    logs, period = _period_logs(known)
    if logs is None:
        return None
    back = _STEPS_A_YEAR[period] // 4
    if len(logs) < back + 1:
        return None
    pace = (logs.iloc[-1] - logs.iloc[-1 - back]) / back
    return np.exp(logs.iloc[-1] + pace * _steps_after(known.index[-1], period, dates))


def damped(phi: float) -> Formula:
    """Growth at the year's rate, a period (month or quarter) at a time, each period's rate ``phi`` times the period's before."""

    def formula(known: pd.Series, dates: pd.DatetimeIndex) -> np.ndarray | None:
        logs, period = _period_logs(known)
        if logs is None:
            return None
        steps_a_year = _STEPS_A_YEAR[period]
        if len(logs) < steps_a_year + 1:
            return None
        pace = (logs.iloc[-1] - logs.iloc[-1 - steps_a_year]) / steps_a_year
        steps = _steps_after(known.index[-1], period, dates)
        return np.exp(logs.iloc[-1] + pace * phi * (1 - phi ** steps) / (1 - phi))

    return formula


def seasonal(years: int) -> Formula:
    """Growth at the year's rate with the seasonal swing of the ``years`` before: a series figured monthly or quarterly, not seasonally adjusted.

    Period by period from the last figure, each period's change in
    logarithms is the year's rise over the periods in a year (twelve or
    four), plus the average over the ``years`` before of the same period's
    change less that year's rise over them: the swing around each year's
    own trend. With one year this is each period's change a year before,
    which holds the twelve-month rise of the last month (the inflation
    curve flat at its last figure). A period after the year's last reads the
    projected periods as it goes; a date within a period, between the two
    periods' figures.
    """

    def formula(known: pd.Series, dates: pd.DatetimeIndex) -> np.ndarray | None:
        logs, period = _period_logs(known)
        if logs is None:
            return None
        n = _STEPS_A_YEAR[period]
        if len(logs) < n * years + 1:
            return None
        values = list(logs.to_numpy())
        last = len(values) - 1
        rises = [values[last - n * (j - 1)] - values[last - n * j] for j in range(1, years + 1)]
        steps = _steps_after(known.index[-1], period, dates)
        for step in range(1, int(np.ceil(steps.max())) + 1 if len(steps) else 1):
            month = last + step
            swing = np.mean([values[month - n * j] - values[month - 1 - n * j] - rises[j - 1] / n for j in range(1, years + 1)])
            values.append(values[month - 1] + rises[0] / n + swing)
        return _carried(values, last, steps)

    return formula


# The formulas tools/projection_test.py tries by name, besides ``seasonal`` and
# ``damped`` at several settings.
PROJECTION_FORMULAS: dict[str, Formula] = {
    "straight": straight,
    "half_year": half_year,
    "growth": growth,
    "quarter": quarter,
}


def _market_steered(
    dates: pd.Series, start: pd.Timestamp, value: float, earlier: tuple[pd.Timestamp, float], market: pd.Series
) -> tuple[pd.Series, str] | None:
    """Return a Canadian debt curve's values on ``dates`` (all after ``start``) steered by market debt, and a note; None if it cannot be.

    The curve is market debt plus the rest. Market debt (``market``,
    dollars, date-indexed) is read as observed up to its last day and goes
    on after it at its own pace over the year before that day. The rest goes
    on from ``start``, where the curve's data end at ``value``, at its own
    pace over the year to it, from ``earlier`` (the curve's date and value a
    year before), by the days between the two (``_per_day``); market debt's
    over ``_PROJECTION_RATE_DAYS``, read on those days. None when market debt is not known close to
    ``start``, to that earlier date, or to a year before its own last day.
    """
    known = market.dropna().sort_index()
    if known.empty:
        return None

    def on(day: pd.Timestamp) -> float | None:
        upto = known.loc[:day]
        if upto.empty or (day - upto.index[-1]).days > _MARKET_DEBT_MAX_GAP_DAYS:
            return None
        return float(upto.iloc[-1])

    earlier_date, earlier_value = earlier
    last_day, last_value = known.index[-1], float(known.iloc[-1])
    at_start, at_earlier = on(start), on(earlier_date)
    year_before_last = on(last_day - pd.Timedelta(days=_PROJECTION_RATE_DAYS))
    if at_start is None or at_earlier is None or year_before_last is None:
        return None
    rest_per_day = _per_day((start, value - at_start), (earlier_date, earlier_value - at_earlier))
    market_per_day = (last_value - year_before_last) / _PROJECTION_RATE_DAYS

    when = pd.DatetimeIndex(dates)
    market_then = known.reindex(known.index.union(when)).ffill().reindex(when).to_numpy(dtype=float, copy=True)
    beyond = when > last_day
    market_then[beyond] = last_value + market_per_day * (when[beyond] - last_day).days.to_numpy()
    values = value + (market_then - at_start) + rest_per_day * (when - start).days.to_numpy()
    note = (
        f"market debt as observed to {last_day:%Y-%m-%d} ({(last_value - at_start) / 1e9:+,.1f} billion since), "
        f"the rest {rest_per_day * 365 / value:+.1%} of the curve a year"
    )
    return pd.Series(values, index=dates.index), note


# Trade's twelve-month sum must be known this close (days) before the dates the
# current account's is read at (``_trade_steered``): both are dated by their
# quarters' last days, so they meet exactly.
_TRADE_MAX_GAP_DAYS = 7


def _share_price_steered(dates: pd.Series, start: pd.Timestamp, value: float, index: pd.Series | None) -> tuple[np.ndarray, str] | None:
    """The value of a nation's listed companies after ``start``, its last figure ``value``, as its share prices have gone since (25.1), and how, for the message log.

    ``index``: the nation's share-price index, a month's average by each
    month's first day (``listed.share_prices``). A value is of one day, so
    each average is pinned at the middle of its month and the index read
    between two in a straight line (as the price index is with Daily values,
    ``measures.index_on``); after the last month's middle it stands still. None
    with no index, or none at the figure's date or after it.
    """
    known = pd.Series(dtype=float) if index is None else index.dropna().sort_index()
    middles = at_middle_of_month(pd.DatetimeIndex(known.index)) if len(known) else pd.DatetimeIndex([])
    if not len(known) or start < middles[0] or start >= middles[-1]:
        return None
    days = (middles - start).days.to_numpy(dtype=float)
    then = np.interp((pd.DatetimeIndex(dates) - start).days.to_numpy(dtype=float), days, known.to_numpy(dtype=float))
    now = value * then / np.interp(0.0, days, known.to_numpy(dtype=float))
    return now, f"as the nation's share prices have gone since, to {known.index[-1]:%Y-%m}, {now[-1] / value - 1:+.1%}" if len(now) else ""


def _trade_steered(
    dates: pd.Series, start: pd.Timestamp, value: float, earlier: tuple[pd.Timestamp, float], trade: pd.Series
) -> tuple[pd.Series, str] | None:
    """Return the current account's credits or debits on ``dates`` (all after ``start``) steered by trade's, and a note; None where trade runs no later or cannot be read (batch 43.3).

    The curve is trade plus the rest (income received or paid). Trade
    (``trade``, the twelve-month sum of exports or imports in the curve's
    currency, dated by its quarters' last days) is read as observed to its
    last date, straight between its figures as Daily values draws it, and
    goes on after it at its own pace over the half year before
    (``_HALF_YEAR_DAYS``). The rest goes on from ``start``, where the curve's
    data end at ``value``, at its own pace from ``earlier`` (the curve's date
    and value at the start of its pace's span, ``_pace_span``). None where
    trade's last date is not after ``start`` (trade and the rest each at its
    own pace are then the curve's own pace, so nothing is gained), or trade
    is not known at ``start``, at ``earlier`` or half a year before its last.
    """
    known = trade.dropna().sort_index()
    if known.empty or known.index[-1] <= start:
        return None

    def on(day: pd.Timestamp) -> float | None:
        upto = known.loc[:day]
        if upto.empty or (day - upto.index[-1]).days > _TRADE_MAX_GAP_DAYS:
            return None
        return float(upto.iloc[-1])

    earlier_date, earlier_value = earlier
    last_day, last_value = known.index[-1], float(known.iloc[-1])
    at_start, at_earlier = on(start), on(earlier_date)
    own = _year_before(known, last_day, _HALF_YEAR_DAYS)
    if at_start is None or at_earlier is None or own is None:
        return None
    rest_per_day = _per_day((start, value - at_start), (earlier_date, earlier_value - at_earlier))
    trade_per_day = _per_day(*own)

    when = pd.DatetimeIndex(dates)
    after = known.loc[known.index > start]
    days = np.concatenate([[0.0], (after.index - start).days.to_numpy(dtype=float)])
    levels = np.concatenate([[at_start], after.to_numpy(dtype=float)])
    trade_then = np.interp((when - start).days.to_numpy(dtype=float), days, levels)
    beyond = when > last_day
    trade_then[beyond] = last_value + trade_per_day * (when[beyond] - last_day).days.to_numpy()
    values = value + (trade_then - at_start) + rest_per_day * (when - start).days.to_numpy()
    note = (
        f"trade as observed to {last_day:%Y-%m-%d} ({(last_value - at_start) / 1e9:+,.1f} billion since), "
        f"the rest {rest_per_day * 365 / value:+.1%} of the curve a year"
    )
    return pd.Series(values, index=dates.index), note


# ---------------------------------------------------------------------------
# The sources
# ---------------------------------------------------------------------------


@downloads_of("U.S. Treasury daily yields (--cur)")
def treasury_yields_after(
    last: pd.Timestamp, config: PlotConfig, columns: Iterable[str] = YIELD_COLUMNS
) -> pd.DataFrame:
    """Return the Treasury's daily par yields after ``last``, up to ``config.end``, as a ``DATE``-column frame.

    The Treasury publishes one CSV per calendar year, newest day first, for
    each of its curves, nominal and real; only a curve with a chart column
    wanted is asked for. ``columns`` are the chart columns wanted (the drawn
    yields). A day one curve has and the other not yet has a row, its other
    columns blank. A new year's file is there only from its first trading
    day's evening on (404 until then: 2027-01-02); the days of the year
    before are read all the same.
    """
    columns = list(columns)
    data: pd.DataFrame | None = None
    for curve, names in _TREASURY_CURVES:
        wanted = {column: names[column] for column in columns if column in names}
        if not wanted:
            continue
        frames = []
        for year in range(last.year, config.end.year + 1):
            params = {"type": curve, "field_tdr_date_value": year, "_format": "csv"}
            answer = latest_get(TREASURY_YIELD_CURVE_URL.format(year=year), params, missing_ok=year > last.year)
            if answer is None:
                continue
            table = pd.read_csv(io.StringIO(answer.text))
            missing = {"Date", *wanted.values()} - set(table.columns)
            if missing:
                raise ValueError(f"the {year} yield-curve file has no column {sorted(missing)}")
            frame = pd.DataFrame({DATE_COLUMN: pd.to_datetime(table["Date"], format="%m/%d/%Y")})
            for column, source in wanted.items():
                frame[column] = pd.to_numeric(table[source], errors="coerce")
            frames.append(frame)
        whole = pd.concat(frames)
        data = whole if data is None else data.merge(whole, on=DATE_COLUMN, how="outer")
    data = data.sort_values(DATE_COLUMN)
    return data.loc[(data[DATE_COLUMN] > last) & (data[DATE_COLUMN] <= config.end)].reset_index(drop=True)


# Debt to the Penny's days as the daily job bakes them (54.32, decision 234), ``ratesplot/data/treasury/``, drawn only
# when the Treasury does not answer: on 2026-12-20 it answered the page 503 twice in an hour, and the page, whose disk
# is new at each start, had no copy to draw, so the debt ended with its last quarter. From a fixed day on, so that each
# bake only adds to the one before: FRED's last quarter is always later.
TREASURY_BAKED_SOURCE = "treasury"
TREASURY_DEBT_CODE = "tot_pub_debt_out_amt"
TREASURY_DEBT_BAKED_FROM = pd.Timestamp("2026-06-30")
_TREASURY_DEBT_LABEL = "U.S. Treasury daily debt"


@downloads_of("U.S. Treasury daily debt, Debt to the Penny (--cur)")
def treasury_debt_from(first: pd.Timestamp, config: PlotConfig) -> pd.Series:
    """Return total public debt outstanding (dollars) each business day from ``first`` to ``config.end``.

    Asked of the Treasury; if it does not answer (nor has a last good copy),
    the days the daily job baked, the newest bake read from GitHub
    (``baked.newer_published``), with its source's warning at the drawing's
    end (``http.baked_alone``). Raises the Treasury's failure where the bake
    does not reach back to ``first`` or holds no day after it.
    """
    try:
        debt = treasury_debt_download(first)
    except Exception as failure:
        baked = read_series(TREASURY_BAKED_SOURCE, TREASURY_DEBT_CODE)
        if baked is None or baked.empty or first < baked.index[0]:
            raise
        debt = newer_published(TREASURY_BAKED_SOURCE, TREASURY_DEBT_CODE, _TREASURY_DEBT_LABEL, baked,
                               PUBLISHED_BAKE_OF.format(what="the Treasury's daily debt"))
        if debt.index[-1] <= first:
            raise
        baked_alone(_TREASURY_DEBT_LABEL, failure, debt.index[-1])
        debt = debt.loc[debt.index >= first]
    return debt.loc[debt.index <= config.end]


def treasury_debt_download(first: pd.Timestamp) -> pd.Series:
    """Ask the Treasury for total public debt outstanding (dollars) each business day from ``first`` on (``treasury_debt_from``; the bake)."""
    params = {
        "filter": f"record_date:gte:{first:%Y-%m-%d}",
        "fields": f"record_date,{TREASURY_DEBT_CODE}",
        "sort": "record_date",
        "page[size]": 10000,
    }
    rows = latest_get(TREASURY_DEBT_TO_PENNY_URL, params).json()["data"]
    return pd.Series(
        [float(row[TREASURY_DEBT_CODE]) for row in rows],
        index=pd.DatetimeIndex([row["record_date"] for row in rows], name=DATE_COLUMN),
        dtype=float,
        name=TREASURY_DEBT_CODE,
    )


# Government of Canada market debt is between these (dollars): C$1.4-1.6
# trillion in 2025-2026. Outside them the Bank has changed the units or the
# series, and it is not used.
_PLAUSIBLE_CDN_MARKET_DEBT = (2e11, 2e13)


@downloads_of("Government of Canada market debt (--projections)")
def cdn_market_debt(first: pd.Timestamp) -> pd.Series:
    """Return Government of Canada market debt outstanding (dollars, date-indexed) from ``first``'s year to the latest day.

    One Bank of Canada series per year (``BOC_CDN_MARKET_DEBT_SERIES``); a
    year it does not have, before 2025 or not yet archived under its own
    name, is skipped. Each day is the median of that day and the two before
    (``_MARKET_DEBT_MEDIAN_DAYS``).
    """
    this_year = pd.Timestamp.now(tz=MARKET_TIMEZONE).year
    names = [f"{BOC_CDN_MARKET_DEBT_SERIES}_{year}" for year in range(first.year, this_year + 1)]
    parts = []
    for name in [*names, BOC_CDN_MARKET_DEBT_SERIES]:  # the current year's last, so it wins any overlap
        response = latest_get(BOC_SERIES_URL.format(series_code=name), missing_ok=True)
        if response is not None:
            table = parse_boc_csv(response.text, key="dom_dbt_id")
            parts.append(pd.to_numeric(table.iloc[:, 0], errors="coerce"))
    if not parts:
        raise ValueError(f"the Bank of Canada has no {BOC_CDN_MARKET_DEBT_SERIES} series")
    daily = pd.concat(parts).dropna().sort_index()
    daily = daily[~daily.index.duplicated(keep="last")]
    low, high = _PLAUSIBLE_CDN_MARKET_DEBT
    if daily.empty or not low <= daily.iloc[-1] <= high:
        raise ValueError(f"its latest value ({daily.iloc[-1] if len(daily) else None}) is not a plausible total in dollars")
    return daily.rolling(_MARKET_DEBT_MEDIAN_DAYS, min_periods=1).median().rename(BOC_CDN_MARKET_DEBT_SERIES)


def market_debt_for_projection(observed: dict[str, pd.Timestamp | None], config: PlotConfig) -> pd.Series | None:
    """Return Canadian market debt for ``project_to_now`` when a Canadian debt curve will be projected; else None.

    Fetched only for a chart reaching today with --projections, as the
    projection is: it serves the projection alone, so it goes with that
    switch, not with --cur (decision 72). A failure prints a warning; the
    debt curves then go on at their own pace.
    """
    starts = [observed[column] for column in _MARKET_STEERED_COLUMNS if observed.get(column) is not None]
    if not config.projections or not starts or not _quotes_can_reach(config):
        return None
    try:
        return cdn_market_debt(min(starts) - pd.Timedelta(days=_PROJECTION_RATE_DAYS))
    except Exception as exc:
        print(f"  Warning: Government of Canada market debt unavailable ({exc}); Canadian debt goes on at its own pace alone.")
        return None


def _percent(text: object) -> float:
    """Parse a quoted yield such as ``"4.912%"``; raises ValueError (or TypeError) if it is not one."""
    return float(str(text).strip().rstrip("%"))


def _day_change(quote: dict) -> float:
    """Return the feed's change on the day, in points; raises KeyError / ValueError / TypeError if it has none.

    Its ``change`` field ("+0.042", "-0.006", "UNCH") keeps the day's move
    after the close, when ``previous_day_closing`` has already been rolled
    over to the day's own close (seen for Canada at 16:35 on 2026-09-28:
    last = previous close, change +0.042). Only without it is the move
    taken as last less previous close.
    """
    text = str(quote.get("change", "")).strip()
    if text.upper() == "UNCH":
        return 0.0
    try:
        return _percent(text)
    except ValueError:
        return _percent(quote["last"]) - _percent(quote["previous_day_closing"])


def _quote_symbols(country: str, columns: Iterable[str] | None) -> dict[str, str]:
    """Return {chart column: symbol} for ``columns`` (None: the default five) that the feed has for ``country``."""
    every = QUOTE_SYMBOLS[country]
    return {column: every[column] for column in (YIELD_COLUMNS if columns is None else columns) if column in every}


def fetch_quotes(country: str, columns: Iterable[str] | None = None) -> dict[str, dict | None]:
    """Return the feed's quote of the moment for each of one country's yield ``columns`` (None where it has none).

    ``columns`` defaults to the five default terms. Not cached: each drawing
    gets fresh quotes. ``tools/check_sources.py`` uses it to check the feed
    still answers in the expected form.
    """
    symbols = _quote_symbols(country, columns)
    params = {
        "symbols": "|".join(symbols.values()),
        "requestMethod": "itv",
        "noform": "1",
        "partnerId": "2",
        "fund": "1",
        "exthrs": "1",
        "output": "json",
        "events": "1",
    }
    began = time.monotonic()
    with downloads_of(f"{nation_by_key(country).adjective} yield quotes of the moment, CNBC (--cur)"):
        response = latest_get(CNBC_QUOTE_URL, params, cached=False, timeout=LATEST_QUOTE_TIMEOUT_SECONDS)
    note_quote_seconds(time.monotonic() - began)  # for the wait line (batch 35.1)
    quotes = response.json()["FormattedQuoteResult"]["FormattedQuote"]
    if isinstance(quotes, dict):  # a single symbol comes back unlisted
        quotes = [quotes]
    by_symbol = {quote.get("symbol"): quote for quote in quotes}
    return {column: by_symbol.get(symbol) for column, symbol in symbols.items()}


def intraday_yields_after(
    country: str, official: pd.Series, last: pd.Timestamp, config: PlotConfig
) -> tuple[pd.DataFrame, pd.Timestamp | None]:
    """Return one country's intraday yields dated after ``last`` (and not after ``config.end``).

    ``official`` holds the last official value of each yield column, on
    ``last``. Where ``last`` is the business day before a quote's day, the
    value is that official close plus the day's move in the feed; otherwise
    the quote itself (see the module docstring).

    Returns a date-indexed frame, one row per quote date (normally just
    today), and the time of the newest quote used, in ``MARKET_TIMEZONE``.
    A quote is dated by its own time there: at a weekend the feed still
    gives Friday's last quotes, which are then no newer than the official
    Friday figures and are left out. Fetched afresh every time (not cached),
    so each drawing shows the quotes of the moment.
    """
    symbols = _quote_symbols(country, official.index)
    quotes = fetch_quotes(country, symbols)

    rows: dict[pd.Timestamp, dict[str, float]] = {}
    newest: pd.Timestamp | None = None
    for column, symbol in symbols.items():
        quote = quotes[column]
        try:
            value = _percent(quote["last"])
            when = pd.Timestamp(quote["last_time"]).tz_convert(MARKET_TIMEZONE)
        except (TypeError, KeyError, ValueError):
            print(f"  Warning: no usable quote for {symbol}; its line ends at the last official value.")
            continue
        if not _PLAUSIBLE_YIELD[0] <= value <= _PLAUSIBLE_YIELD[1]:
            print(f"  Warning: quote {symbol} = {value} is not a plausible yield; left out.")
            continue
        if when.hour >= _NEXT_SESSION_HOUR:
            continue  # the next day's session: its "change" no longer runs from the official close
        day = when.tz_localize(None).normalize()
        if not last < day <= config.end:
            continue
        close = official.get(column)
        if day - pd.offsets.BDay(1) == last and close is not None and pd.notna(close):
            try:
                value = float(close) + _day_change(quote)
            except (KeyError, TypeError, ValueError):
                pass  # no change in the feed: the quote as it is
        rows.setdefault(day, {})[column] = value
        newest = when if newest is None else max(newest, when)
    frame = pd.DataFrame.from_dict(rows, orient="index").sort_index()
    return frame.reindex(columns=[column for column in symbols if column in frame.columns]), newest


def quote_state(config: PlotConfig) -> tuple[tuple[str, str, str, str], ...]:
    """Return the quotes a drawing of ``config`` would take, as the feed has them now: (symbol, last, change, time) each.

    For the automatic refresh outside market hours (batch 11.3,
    ``refresh.Ticker``): the charts are drawn again only when this has
    changed. Each shown chart's quoted columns (``PlotConfig.quoted_columns``)
    are asked for, one request per nation, as a drawing asks. A quote a
    drawing leaves out is left out here too, so that it does not draw again
    for nothing: the next day's session (from ``_NEXT_SESSION_HOUR``) and a
    day after the chart's end (``intraday_yields_after``). Raises as
    ``fetch_quotes`` does.
    """
    state: list[tuple[str, str, str, str]] = []
    for nation in NATIONS:
        if not getattr(config, nation.show_field):
            continue
        columns = config.quoted_columns(nation.key)
        if not columns or nation.priced:
            continue
        quotes = fetch_quotes(nation.key, columns)
        for column, symbol in _quote_symbols(nation.key, columns).items():
            quote = quotes.get(column)
            try:
                when = pd.Timestamp(quote["last_time"]).tz_convert(MARKET_TIMEZONE)
                last = str(quote["last"])
            except (TypeError, KeyError, ValueError):
                continue
            if when.hour >= _NEXT_SESSION_HOUR or when.tz_localize(None).normalize() > config.end:
                continue
            state.append((symbol, last, str(quote.get("change", "")), str(quote["last_time"])))
    # The metals' prices of the moment (54.14), where one of their charts is drawn.
    metals = [nation.currency for nation in NATIONS if nation.commodity and config.quoted_columns(nation.key)]
    state += [(metal, f"{quote.price}", "", f"{quote.when}") for metal, quote in quotes_of_the_moment(metals).items() if quote.day <= config.end]
    return tuple(state)


# ---------------------------------------------------------------------------
# Extending the regular series
# ---------------------------------------------------------------------------


def extend_us_yields(yields: pd.DataFrame, config: PlotConfig) -> tuple[pd.DataFrame, pd.Timestamp | None]:
    """Add to FRED's yields (a ``DATE``-column frame) the Treasury's newer days, then the day's quotes.

    Returns the yields and the time of the newest quote added (None if none).
    New rows are not forward-filled: a tenor without a newer value ends at
    its last one rather than being carried to today.
    """
    if not config.current or yields.empty:
        return yields, None
    last = yields[DATE_COLUMN].max()
    if config.end <= last:
        return yields, None

    parts = [yields]
    official = yields.set_index(DATE_COLUMN).iloc[-1]
    try:
        treasury = treasury_yields_after(last, config, yields.columns.drop(DATE_COLUMN))
    except Exception as exc:
        print(f"  Warning: U.S. Treasury daily yields unavailable ({exc}); FRED's, to {last.date()}, are the last official ones.")
    else:
        if not treasury.empty:
            parts.append(treasury)
            last = treasury[DATE_COLUMN].max()
            official = treasury.set_index(DATE_COLUMN).iloc[-1]

    quote_time = None
    if config.end > last and _quotes_can_reach(config):
        try:
            quotes, quote_time = intraday_yields_after("us", official, last, config)
        except Exception as exc:
            print(f"  Warning: intraday U.S. yield quotes unavailable ({exc}); drawn to {last.date()}.")
        else:
            if not quotes.empty:
                parts.append(quotes.rename_axis(DATE_COLUMN).reset_index())
    extended = pd.concat(parts, ignore_index=True)
    if quote_time is not None:
        extended.attrs[QUOTED_AFTER_ATTR] = last
    return extended, quote_time


def extend_cdn_yields(
    yields: pd.DataFrame, config: PlotConfig, country: str = "cdn", name: str = "Canadian"
) -> tuple[pd.DataFrame, pd.Timestamp | None]:
    """Add the day's quotes to the Bank of Canada's yields (date-indexed); see ``extend_us_yields``.

    The UK's yields, date-indexed as well, are extended the same way
    (``country`` "uk", ``name`` "UK"). The frame's ``attrs`` are kept.
    """
    if not config.current or yields.empty:
        return yields, None
    last = yields.index.max()
    if config.end <= last or not _quotes_can_reach(config):
        return yields, None

    try:
        quotes, quote_time = intraday_yields_after(country, yields.iloc[-1], last, config)
    except Exception as exc:
        print(f"  Warning: intraday {name} yield quotes unavailable ({exc}); drawn to {last.date()}.")
        return yields, None
    if quotes.empty:
        return yields, None
    extended = pd.concat([yields, quotes.rename_axis(yields.index.name)])
    extended.attrs = dict(yields.attrs) | {QUOTED_AFTER_ATTR: last}
    return extended, quote_time


def extend_us_federal_debt(federal: pd.DataFrame, column: str, config: PlotConfig) -> pd.DataFrame:
    """Continue FRED's quarterly federal debt (``[DATE, column]``, dollars) daily from Debt to the Penny.

    Each quarter's closing debt is dated by the quarter's last day (FRED's
    GFDEBTN for 2026 Q1, dated 2026-01-01 there, is the Treasury's figure
    for 2026-03-31, exactly). So the daily figures join the day after, where
    they carry on from it. The join is checked: the Treasury's figure for
    that quarter end must match FRED's, or nothing is added.
    """
    observed = federal.dropna(subset=[column])
    if not config.current or observed.empty:
        return federal
    closes = observed[DATE_COLUMN].max()
    if config.end <= closes:
        return federal

    try:
        daily = treasury_debt_from(closes, config)
    except Exception as exc:
        print(f"  Warning: U.S. Treasury daily debt unavailable ({exc}); federal debt ends with the quarter to {closes.date()}.")
        return federal
    if closes in daily.index:
        fred_value = float(observed[column].iloc[-1])
        if abs(daily[closes] / fred_value - 1.0) > _DEBT_JOIN_TOLERANCE:
            print(
                f"  Warning: Treasury daily debt on {closes.date()} ({daily[closes]:,.0f}) does not match FRED's "
                f"({fred_value:,.0f}); not joined."
            )
            return federal
    newer = daily.loc[daily.index > closes]
    if newer.empty:
        return federal
    return pd.concat([federal, pd.DataFrame({DATE_COLUMN: newer.index, column: newer.to_numpy()})], ignore_index=True)
