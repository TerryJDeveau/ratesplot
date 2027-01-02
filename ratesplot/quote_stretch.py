"""The stretch of a yield's line from the last day its source published to the quote of the moment, where the source is late (2027-01-02).

Up to ``config.DAILY_YIELD_GAP`` the quote is the line's next point, as any day's is. Past it the line is broken there,
so that no figure is read off it for the days between, which nobody published: not by the hover read-out, a saved
file, a change over twelve months or a comparison. What is drawn across is a line of its own, marked as no curve
(``export.mark_series``), as the stretch between a company's last estimate and its listing is (``plotting.draw_join``).
It is drawn once the curves are what the chart shows (``join``): changes, or differences from a base nation, from
the last day's to the quote's own, if it has one.

Each line that holds a quote carries the two days (``mark``). Not one that had itself ended long before the last day
its nation's other yields were published: that gap is its own, and stays open.
"""
from __future__ import annotations

from collections.abc import Iterable

import numpy as np
import pandas as pd
from matplotlib.dates import date2num
from matplotlib.lines import Line2D

from .config import DAILY_YIELD_GAP

_STRETCH_ATTR = "_ratesplot_quote_stretch"  # the last day published and the quote's, as matplotlib numbers days


def _known(line: Line2D) -> np.ndarray:
    """The points of ``line`` with a figure."""
    xy = np.asarray(line.get_xydata(), dtype=float)
    return xy[np.isfinite(xy).all(axis=1)]


def mark(line: Line2D, quoted_after: pd.Timestamp | None) -> None:
    """Record on ``line``, as it is drawn, the last day it was published and the quote after it; ``quoted_after``, the last day any yield of the nation was (``latest.QUOTED_AFTER_ATTR``), None where no quote is drawn."""
    if quoted_after is None:
        return
    days, last = _known(line)[:, 0], date2num(quoted_after)
    published, quotes = days[days <= last], days[days > last]
    if len(published) and len(quotes) and last - published[-1] <= DAILY_YIELD_GAP.days:
        setattr(line, _STRETCH_ATTR, (float(published[-1]), float(quotes[0])))


def against(line: Line2D, base: Iterable[Line2D]) -> None:
    """Record that ``line`` is now a difference from ``base``'s curve: it is known to the last day both were published, and again on the day both have a quote."""
    own = getattr(line, _STRETCH_ATTR, None)
    of_base = next((stretch for each in base if (stretch := getattr(each, _STRETCH_ATTR, None)) is not None), None)
    if own is not None and of_base is not None:
        setattr(line, _STRETCH_ATTR, (min(own[0], of_base[0]), max(own[1], of_base[1])))


def join(lines: Iterable[Line2D]) -> None:
    """Draw the stretch of each of ``lines`` that is broken before its quote, in the line's own look, under a name that is in no legend."""
    for line in list(lines):
        stretch = getattr(line, _STRETCH_ATTR, None)
        if stretch is None:
            continue
        points, (last, quote) = _known(line), stretch
        before, after = points[points[:, 0] <= last], points[points[:, 0] >= quote]
        if not len(before) or not len(after) or before[-1, 0] < last or after[0, 0] - last <= DAILY_YIELD_GAP.days:
            continue
        joining = Line2D([before[-1, 0], after[0, 0]], [before[-1, 1], after[0, 1]])
        joining.update_from(line)
        joining.set_label("_quote")
        line.axes.add_line(joining)
