"""The stretch of a yield's line from the last day its source published to the quote of the moment, where the source is late (2027-01-02).

Up to ``config.DAILY_YIELD_GAP`` the quote is the line's next point, as any day's is. Past it the line is broken there,
so that no figure is read off it for the days between, which nobody published: not by the hover read-out, a saved
file, a change over twelve months or a comparison. What is drawn across is a line of its own, marked as no curve
(``export.mark_series``), as the stretch between a company's last estimate and its listing is (``plotting.draw_join``).
It is drawn once the curves are what the chart shows (``join``): changes, or differences from a base nation, from
the last day's to the next the curve has, which is the quote's or, against a base nation whose source alone is late,
the curve's own figure of that day.

Each line that holds a quote carries the last day it was published (``mark``). Not one that had itself ended long
before the last day its nation's other yields were published: that gap is its own, and stays open.
"""
from __future__ import annotations

from collections.abc import Iterable

import numpy as np
import pandas as pd
from matplotlib.dates import date2num
from matplotlib.lines import Line2D

from .config import DAILY_YIELD_GAP
from .export import held_end, series_of

_PUBLISHED_ATTR = "_ratesplot_published_to"  # the last day published before a quote, as matplotlib numbers days


def _known(line: Line2D) -> np.ndarray:
    """The points of ``line`` with a figure."""
    xy = np.asarray(line.get_xydata(), dtype=float)
    return xy[np.isfinite(xy).all(axis=1)]


def _near(day: float, last: float) -> bool:
    """Whether a line whose last figure to ``last`` is ``day``'s was published to that day, and had not ended long before it."""
    return last - day <= DAILY_YIELD_GAP.days


def mark(line: Line2D, quoted_after: pd.Timestamp | None) -> None:
    """Record on ``line``, as it is drawn, the last day it was published, where a quote follows it; ``quoted_after``, the last day any yield of the nation was (``latest.QUOTED_AFTER_ATTR``), None where no quote is drawn."""
    if quoted_after is None:
        return
    days, last = _known(line)[:, 0], date2num(quoted_after)
    published = days[days <= last]
    if len(published) and len(published) < len(days) and _near(published[-1], last):
        setattr(line, _PUBLISHED_ATTR, float(published[-1]))


def against(line: Line2D, base: Iterable[Line2D]) -> None:
    """Record that ``line`` is now a difference from ``base``'s curve: where either has a quote, it is known to the last day both were published."""
    marked = [last for each in (line, *base) if (last := getattr(each, _PUBLISHED_ATTR, None)) is not None]
    if marked:
        setattr(line, _PUBLISHED_ATTR, min(marked))


def join(lines: Iterable[Line2D]) -> None:
    """Draw the stretch of each of ``lines`` that is broken after its last day published, to the next figure it has, straight and in the line's own look, under a name that is in no legend."""
    for line in list(lines):
        last = getattr(line, _PUBLISHED_ATTR, None)
        if last is None:
            continue
        points = _known(line)
        before, after = points[points[:, 0] <= last], points[points[:, 0] > last]
        if not len(before) or not len(after) or not _near(before[-1, 0], last) or _near(before[-1, 0], after[0, 0]):
            continue
        joining = Line2D([before[-1, 0], after[0, 0]], [before[-1, 1], after[0, 1]])
        joining.update_from(line)
        joining.set_drawstyle("default")
        joining.set_label("_quote")
        line.axes.add_line(joining)


def readable_ends(lines: Iterable[Line2D]) -> None:
    """Make the ends of each of ``lines`` what the hover read-out reads there, the window's and the page's, once they are what the chart shows.

    A last figure that stands alone (a quote after such a stretch; the first of a yield's own days, where the chart
    ends on it) has its point twice over, as ``plotting.show_alone`` gives a company's one figure: the read-out reads
    the stretches between points, and would say nothing where the end label stands. A month's level held on to the
    first of the days (``export.held_end``) ends a second before that day, whose figure is its own.
    """
    for line in lines:
        if series_of(line) is None:
            continue
        x, y = np.asarray(line.get_xdata()), np.asarray(line.get_ydata(), dtype=float)  # its dates, or matplotlib's day numbers
        known = np.flatnonzero(np.isfinite(y))
        if not len(known):
            continue
        last = int(known[-1])
        if held_end(line):
            second = np.timedelta64(1, "s") if np.issubdtype(x.dtype, np.datetime64) else 1.0 / 86400.0
            x = np.append(x[:-1], x[-1] - second)
        elif last == 0 or not np.isfinite(y[last - 1]):
            x, y = np.insert(x, last, x[last]), np.insert(y, last, y[last])
        else:
            continue
        line.set_data(x, y)
