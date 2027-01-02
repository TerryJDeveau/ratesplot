"""A drawn curve's change over twelve months, and how a change or a difference is written (--ttm, batch 47.3; shared by the comparison and the nations' charts since 54.17).

The curves are changed as they were drawn, line by line, so that whatever a
drawer made of a series (its steps, its daily values, its projection to today,
a band) is what its change is taken from. ``compare`` uses the same pieces for
the difference from a base nation and the shares of the nations' total.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from functools import partial

import numpy as np
import pandas as pd
from matplotlib.artist import Artist
from matplotlib.dates import get_epoch
from matplotlib.lines import Line2D

from .axes import NOTHING_LEFT, format_multiple
from .config import PROJECTION_LABEL_PREFIX, PlotConfig
from .export import YIELD_AXIS, converted, figures_alone, held_end, mark_converted, mark_series, mark_taken_from, series_of
from .hover import remark as remark_reading
from .hover import rounded


# A band's upper limits (the U.S. target range, ``plotting._add_band``), told by how they are exported.
_UPPER_LIMIT = ", upper limit"


def is_upper(line: Line2D) -> bool:
    """Whether ``line`` is a band's upper limits (the U.S. target range's)."""
    marked = series_of(line)
    return marked is not None and marked[0].endswith(_UPPER_LIMIT)


def pieces_of(lines: list[Line2D]) -> list[tuple[np.ndarray, np.ndarray, bool]]:
    """Each line's points and whether it is stepped, copied: what ``value_at`` reads, unchanged when the lines are."""
    pieces = []
    for line in lines:
        xy = np.array(line.get_xydata(), dtype=float)
        pieces.append((xy[:, 0], xy[:, 1], line.get_drawstyle().startswith("steps")))
    return pieces


def value_at(lines: list[Line2D] | list[tuple[np.ndarray, np.ndarray, bool]], x: np.ndarray) -> np.ndarray:
    """What ``lines``, the pieces of one curve (or their ``pieces_of``), draw at each date ``x`` (day numbers): NaN where none does.

    A stepped piece holds each value to the next (the value in force), any
    other runs straight between its points (its daily values, a projection);
    a later piece wins where two meet. A break (NaN) stays one.
    """
    out = np.full(len(x), np.nan)
    pieces = pieces_of(lines) if lines and isinstance(lines[0], Line2D) else lines
    for xs, ys, stepped in pieces:
        inside = (x >= xs[0]) & (x <= xs[-1])
        if not inside.any():
            continue
        if stepped:
            values = ys[np.searchsorted(xs, x[inside], side="right") - 1]
        else:
            values = np.interp(x[inside], xs, ys)  # NaN beside a break, as drawn
        out[inside] = np.where(np.isfinite(values), values, out[inside])
    return out


def points_read(pieces: list[tuple[np.ndarray, np.ndarray, bool]], x: np.ndarray) -> np.ndarray:
    """The dates of the two points of ``pieces`` (``pieces_of``) whose figures ``value_at`` reads at each date ``x``, in two rows: those on either side of it on a straight piece; on a point, and in steps, the one point twice; NaN where there is no figure."""
    read = np.full((2, len(x)), np.nan)
    for xs, ys, stepped in pieces:
        inside = np.flatnonzero((x >= xs[0]) & (x <= xs[-1]))
        at = np.searchsorted(xs, x[inside], side="right") - 1
        after = at if stepped else np.where(xs[at] == x[inside], at, np.minimum(at + 1, len(xs) - 1))
        there = np.isfinite(ys[at]) & np.isfinite(ys[after])
        read[:, inside[there]] = xs[at[there]], xs[after[there]]
    return read


def mark_rates_left(line: Line2D, x: np.ndarray, base: list[tuple[np.ndarray, np.ndarray, bool]] | None, *, filled: bool) -> None:
    """Record what is left of the rates ``line``'s amounts were converted at in their difference in per cent from ``base``'s (``pieces_of``) at the dates ``x``, ``line`` still drawing the amounts (``export.mark_taken_from``).

    Two amounts at one rate lose it. So every one does at the End's rate, and the base from itself (``base`` None); at each
    date's rate, those whose points are in one month, or at constant prices, the months' averages ``filled`` in between
    (Daily values), on one day. Not where a straight line of one runs from a month to the next on a day the other has a point.
    """
    conversion = converted(line)
    if conversion is None or conversion.by_date is None or base is None:
        mark_converted(line, None)
        return
    read = np.concatenate([points_read(pieces_of([line]), x), points_read(base, x)])
    read = read[:, np.isfinite(read).all(axis=0)]
    days = np.datetime64(get_epoch(), "D") + np.floor(read).astype(np.int64).astype("timedelta64[D]")
    rate = days if conversion.monthly and filled else days.astype("datetime64[M]")
    mark_taken_from(line, read[:, (rate != rate[0]).any(axis=0)])


def with_held_end(line: Line2D, y: np.ndarray) -> np.ndarray:
    """``y``, what ``line``'s heights become, its last level held on to the end where the line's own was (``export.held_end``): no figure of that day's."""
    return np.concatenate([y[:-1], y[-2:-1]]) if held_end(line) and len(y) > 1 else y


def signed_percent(value: float, places: int) -> str:
    """A difference as the chart writes it: "+0.85%", "−12.3%" (a true minus, decision 129), rounded half away from zero (decision 130)."""
    figure = rounded(value, places)
    sign = "+" if figure > 0 else "−" if figure < 0 else ""
    return f"{sign}{abs(figure):.{places}f}%"


def multiple_said(value: float) -> str:
    """A change or a difference in per cent as a chart of multiples writes it, both ways (54.41): "8.1x (+710%)", "1.03x (+3.4%)", "0.4x (−60.0%)"; to a tenth below 100 %, whole from there."""
    whole = abs(rounded(value, 1)) >= 100.0
    figure = rounded(value, 0 if whole else 1)
    sign = "+" if figure > 0 else "−" if figure < 0 else ""
    return f"{format_multiple(value)} ({sign}{abs(figure):,.{0 if whole else 1}f}%)"


def signed_amount(value: float, amount_format) -> str:
    """A balance's difference as the chart writes it (batch 47.4): "+US$85.2B", "-US$12.0B" (the amount's own sign)."""
    written = amount_format(value)
    return f"+{written}" if value > 0 and not written.startswith("+") else written


def says_projected(formatter) -> bool:
    """True for a line label's formatter that marks a projection to today (``_draw_amount``'s, "≈" first)."""
    try:
        return formatter(1.0).startswith(PROJECTION_LABEL_PREFIX)
    except Exception:  # noqa: BLE001 - a formatter that takes no plain number marks nothing
        return False


# How far from the day a year before the same quarter of a company's may have ended: a week for a year of 53 weeks, a day or two for the calendar's.
SAME_QUARTER_DAYS = 10


def first_with_a_year_before(dates: pd.DatetimeIndex) -> pd.Timestamp | None:
    """The first of ``dates``, each a quarter's end, that has one a year before it, to ``SAME_QUARTER_DAYS``: where a company's changes begin (14.1); None for none."""
    return next((day for day in dates if (abs((dates - (day - pd.DateOffset(years=1))).days) <= SAME_QUARTER_DAYS).any()), None)


def of_month_ends(xs: np.ndarray) -> bool:
    """Whether the dates ``xs`` (matplotlib day numbers) are months' last days, as month-end figures' are; but the first and the last, which a chart's Start and End can add."""
    days = np.datetime64(get_epoch(), "D") + np.floor(xs[np.isfinite(xs)][1:-1]).astype(np.int64).astype("timedelta64[D]")
    return len(days) > 0 and bool(((days + np.timedelta64(1, "D")).astype("datetime64[M]") != days.astype("datetime64[M]")).all())


def years_on(x: np.ndarray, years: int, month_ends: bool = False) -> np.ndarray:
    """Each date ``x`` (matplotlib day numbers) moved ``years`` years on (back where negative), to the same calendar day and time: 29 February to 28 February. ``month_ends``: a month's last day to that month's last day, 28 February to a 29th too.

    In numpy's datetimes, in seconds, which reach before 1677 (the UK's Bank
    Rate starts in 1694), where pandas' nanosecond timestamps do not.
    """
    out = np.full(len(x), np.nan)
    finite = np.isfinite(x)
    if not finite.any():
        return out
    epoch = np.datetime64(get_epoch(), "s")
    when = epoch + np.round(x[finite] * 86400.0).astype(np.int64).astype("timedelta64[s]")
    day = when.astype("datetime64[D]")
    month = day.astype("datetime64[M]")
    moved = month + np.timedelta64(12 * years, "M")
    length = ((moved + np.timedelta64(1, "M")).astype("datetime64[D]") - moved.astype("datetime64[D]")).astype(np.int64)
    within = np.minimum((day - month.astype("datetime64[D]")).astype(np.int64), length - 1)
    if month_ends:
        within = np.where((day + np.timedelta64(1, "D")).astype("datetime64[M]") != month, length - 1, within)
    new_day = moved.astype("datetime64[D]") + within.astype("timedelta64[D]")
    seconds = (new_day.astype("datetime64[s]") - epoch).astype(np.int64) + (when - day.astype("datetime64[s]")).astype(np.int64)
    out[finite] = seconds / 86400.0
    return out


def day_number(when: pd.Timestamp) -> float:
    """``when`` as a matplotlib day number, by numpy's datetimes (a Start before 1677 included)."""
    seconds = (np.datetime64(when.to_datetime64(), "s") - np.datetime64(get_epoch(), "s")).astype(np.int64)
    return float(seconds) / 86400.0


@dataclass(frozen=True)
class Change:
    """How a curve's change over twelve months is taken and written.

    ``differs``: now less then (a measure in percent, in percentage points;
    an amount that changes sign, in its own unit); else in per cent of the
    value then. ``writer`` writes it, signed. ``keeps_unit``: exported in the
    curve's own unit, not in "%". ``amount``: how the read-out writes the size
    of its own change where it is an amount's ("$64M"); None in bp or pp.
    """

    differs: bool
    writer: Callable[[float], str]
    keeps_unit: bool = False
    amount: Callable[[float], str] | None = None

    @property
    def said(self) -> str:
        """The words after a curve's name where it is exported and read out."""
        return "TTM change" if self.differs else "TTM % change"


# The labels of an axis of changes in percentage points, and of one in per cent.
POINTS_AXIS_LABEL = "TTM change (percentage points)"
PERCENT_AXIS_LABEL = "TTM % change"
# Of an axis of multiples (54.41): what 1x is, and where the amounts are at each date's rate (54.18), that too.
MULTIPLES_AXIS_LABEL = "Multiple of {}{} (Log Scale)"
A_YEAR_EARLIER = "a Year Earlier"

IN_POINTS = Change(True, partial(signed_percent, places=2))
IN_PERCENT = Change(False, partial(signed_percent, places=1))
IN_MULTIPLES = Change(False, multiple_said)  # per cent still, drawn on an axis of multiples


def in_its_unit(value_format: Callable[[float], str], *, amount: bool = False) -> Change:
    """A change in the curve's own unit, written by its ``value_format``: a spread's "+36 pts", or an ``amount``'s "+US$85.2B"."""
    return Change(True, partial(signed_amount, amount_format=value_format), keeps_unit=True, amount=value_format if amount else None)


def change_label(formatter: Callable[[float], str], change: Change) -> Callable[[float], str]:
    """How a line label writes ``change`` where ``formatter`` wrote the value: a projected stretch's still marked "≈"."""
    writer = change.writer
    return (lambda value: PROJECTION_LABEL_PREFIX + writer(value)) if says_projected(formatter) else writer


# ---------------------------------------------------------------------------
# Large percentages as multiples (54.41)
# ---------------------------------------------------------------------------

# Terry, 2026-12-24: "if any of subset of the drawn series has more than 25% of its curves that reach in excess of 200%,
# or less than -50%, at any point in the curve, and are always strictly greater than negative 100%, these should instead
# be drawn on a logarithmic right axis (for the whole subset of such series, ...)".
_MULTIPLES_SHARE = 0.25
_MULTIPLES_OVER = 200.0
_MULTIPLES_UNDER = -50.0
# Per cent: a change worked out in binary that is exactly 200 % or -50 % on paper (0.6 over 0.2) counts as neither over nor under.
_REACH_NOISE = 1e-9


def wants_multiples(curves: Iterable[np.ndarray], config: PlotConfig | None = None) -> bool:
    """Whether curves of one kind, each its values in per cent in the window, are drawn as multiples: more than a quarter of them over 200 % or under -50 % somewhere, and none ever at -100 % or below.

    A curve with no value in the window isn't drawn, so it isn't counted; nor
    is a base nation's flat line, which the caller leaves out. The answer
    hangs on the values alone, so it is asked at every drawing (Terry,
    2026-12-24: "The rule is dynamic and has to be re-evaluated anytime any
    chart is drawn that has pure percentage curves on it"). The three figures
    are settings (batch 55): ``config``'s, else the program's own.
    """
    config = PlotConfig() if config is None else config
    over, under, share = (config.setting(name) for name in ("multiples-over", "multiples-under", "multiples-share"))
    drawn = far = 0
    for values in curves:
        values = values[np.isfinite(values)]
        if not len(values):
            continue
        if values.min() <= NOTHING_LEFT:
            return False
        drawn += 1
        far += bool(values.max() > over + _REACH_NOISE or values.min() < under - _REACH_NOISE)
    return far > share * drawn


def values_in_window(lines: list[Line2D], start: pd.Timestamp | None, end: pd.Timestamp) -> np.ndarray:
    """What one curve, its drawn pieces ``lines``, shows from ``start`` (None: its first point) to the end of the day ``end``: its points there, and its values at the two ends, where it may be drawn across them."""
    pieces = pieces_of(lines)
    if not pieces:
        return np.empty(0)
    first, last = -np.inf if start is None else day_number(start), day_number(end)
    inside = [ys[(xs >= first) & (xs < last + 1.0)] for xs, ys, _stepped in pieces]
    return np.concatenate([*inside, value_at(pieces, np.array([first, last]))])


def read_as_multiples(lines: Iterable[Line2D]) -> None:
    """Have the read-out write ``lines``, in per cent, as multiples too (``multiple_said``); a change of theirs stays in percentage points, and Export chart's figures in per cent."""
    for line in lines:
        remark_reading(line, multiple_said)


def in_place_of(line: Line2D, kept: list[Line2D], change: Change) -> Line2D | None:
    """The piece that stands for a curve in the legend and for its line label once ``to_ttm_change`` kept ``kept``: ``line`` itself, else the first left of the same curve; None where nothing is left of it."""
    if line in kept:
        return line
    marked = series_of(line)
    return next((other for other in kept if marked is not None and (series_of(other) or ("",))[0] == f"{marked[0]}, {change.said}"), None)


def to_ttm_change(lines: list[Line2D], bands: Iterable[Artist], change: Change, start: pd.Timestamp | None) -> list[Line2D]:
    """Make one curve, its drawn pieces ``lines``, its change over the twelve months to each date, from ``start`` on; return the pieces left.

    In per cent, (now ÷ then − 1) × 100, nothing where the year-ago value is
    not above zero (as the read-out's Δ%, decision 145). The year-ago value is
    the curve's on the same calendar day a year before (29 February's on 28
    February), from any of its pieces, a stepped one's the value then in force;
    a month-end figure's on that month's last day, or 28 February 1977 would be
    set against January 1976, whose figure stood until the 29th.
    Each piece keeps its steps and its faintness: it is given the dates a year
    after the curve's own within its span, so a change a year ago shows where
    it falls, and is cut at ``start`` (the curve was drawn from a year before
    it). A band (the U.S. target range) is its midpoint: the upper limit's
    lines and ``bands``, its shading, are taken off. The read-out and Export
    chart write the changes. An amount that changes sign is changed in its own
    unit (``Change.differs``), now less then, so that a deficit narrowing reads
    as a rise. Not batch 47's planned change against the size of the year-ago
    balance, (now − then) ÷ |then|: tried, it read −140,000 % where Canada's
    current account had been near 0 a year before (2009, 2023). A curve known
    at its points alone (a company's value at the quarters' ends, 14.0) is
    changed on those with one a year before, no value between two standing in;
    a company whose year has 52 weeks or 53 ends its quarters on another day
    each year, so a point ``SAME_QUARTER_DAYS`` off is that quarter's (14.1).
    """
    start_x = -np.inf if start is None else day_number(start)
    uppers = [line for line in lines if is_upper(line)]
    lowers = [line for line in lines if not is_upper(line)]
    # The curve's values copied before any line is changed: a piece's year-ago value may be another's.
    low, high = pieces_of(lowers), pieces_of(uppers)
    year_on = np.unique(np.concatenate([years_on(xs[np.isfinite(xs)], 1, stepped and of_month_ends(xs)) for xs, _ys, stepped in low + high]))

    def curve_at(x: np.ndarray, own: np.ndarray | None = None) -> np.ndarray:
        """The curve's value at ``x`` (``own``, a piece's, where given); a range's midpoint."""
        value = value_at(low, x) if own is None else own
        if not high:
            return value
        limit = value_at(high, x)
        return np.where(np.isfinite(limit), (value + limit) / 2.0, value)

    for artist in (*bands, *uppers):
        artist.remove()
    kept: list[Line2D] = []
    for line in lowers:
        xy = np.asarray(line.get_xydata(), dtype=float)
        xs = xy[:, 0][np.isfinite(xy[:, 0])]
        first, last = xs.min(), xs.max()
        x = np.union1d(xs, year_on[(year_on >= first) & (year_on <= last)])
        if first < start_x <= last:
            x = np.union1d(x, [start_x])  # the value in force at Start, where the piece runs across it
        year_ago = years_on(x, -1, line.get_drawstyle().startswith("steps") and of_month_ends(xs))
        if figures_alone(line):
            x = np.unique(xs)
            year_ago = years_on(x, -1)
            nearest = x[np.abs(x[None, :] - year_ago[:, None]).argmin(axis=1)]
            known = np.abs(nearest - year_ago) <= SAME_QUARTER_DAYS
            x, year_ago = x[known], nearest[known]
        year_ago = year_ago[x >= start_x]
        x = x[x >= start_x]
        now = curve_at(x, value_at([line], x))
        then = curve_at(year_ago)
        with np.errstate(invalid="ignore", divide="ignore"):
            y = now - then if change.differs else np.where(then > 0, (now / then - 1.0) * 100.0, np.nan)
        y = with_held_end(line, y)
        if not np.isfinite(y).any():
            line.remove()  # a piece wholly before Start, or with no year before it
            continue
        line.set_data(x, y)
        there = np.isfinite(y)
        mark_taken_from(line, points_read(low + high, np.concatenate([x[there], year_ago[there]])))
        if not change.differs and converted(line) is not None and converted(line).by_date is None:
            mark_converted(line, None)  # both figures at the End's rate, which a change in per cent hasn't
        remark_reading(line, change.writer, amount=change.amount)
        marked = series_of(line)
        if marked is not None:
            name = marked[0].replace(", lower limit", ", midpoint") if uppers else marked[0]
            mark_series(line, f"{name}, {change.said}", marked[1] if change.keeps_unit else YIELD_AXIS)
        kept.append(line)
    return kept
