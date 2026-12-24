"""Regression segments on the right-axis curves, each labelled with its growth in %/yr (--reg).

The right axis is logarithmic, so a straight line on it is a constant rate
of growth. Each drawn right-axis curve (debt, GDP, interest, each level of
government, federal debt before 1933; in dollars, as % of GDP or per person)
is cut into as few pieces as possible, and each piece is fitted by least
squares of ln(value) on time in years. The fitted slope b times 100 is the
piece's growth rate in %/yr, the unit of such a slope (Terry, 2026-09-29).

A piece whose observations span a year or more is labelled with the
compound annual rate instead, 100 (e^b - 1), which is what the curve grew
by, on average, in each year of it (Terry asked for it on 2026-09-29): a
slope of 30.0 %/yr is 35.0 %/yr compounded. A shorter piece keeps the
slope: compounding a few months' growth into a year's would be
extrapolation (``rate_text``). One whose observations span a month or less
is labelled with its own rise, "+2.6%", with no "/yr" (batch 54.28; a whole
month too since 54.42, Terry 2026-12-24, decision 266): the euro's 11 days
of 2026-02-26 to 03-09 were a rise of 2.6 %, not a growth of 92 % a year,
and Germany's debt per person fell by 20.1 % in a day at the end of 1991,
which between two months' ends read -254.6 %/yr. The legend's entry then
says so.

What is fitted
--------------
- The curve as plotted, over the window: its *observations*, the dates on
  which the forward-filled curve takes a new value (a quarterly figure at its
  quarter end, an annual one at its year end, the Treasury's debt each
  business day). The value carried to the window start from before it is
  not an observation there, and neither is --cur's projection to today (a
  straight line by construction): pieces run from the first observation in
  the window to the last.
- In a window of more than 84 months, only the last observation of each
  month, and the curve's first; in one of 84 months or fewer, every one
  (54.40, Terry 2026-12-24). An exchange rate takes a new value every day,
  and so does an amount filled in between its figures (Daily values): 28,000
  of them from 1950. One rule for every curve, by the window's length, not
  the curve's. A curve held at its monthly, quarterly or yearly figures has
  one in a month at most, and the same pieces either way. The first is kept
  so that the first piece begins where the curve does, not at the end of
  that month: no stretch of the curve is left without a line (36.1).
- Each observation is weighted by the time it stands for, half the gap to
  each neighbour, so the daily Treasury figures after FRED's last quarter
  count per year as the quarterly ones before them do, not ninety times more.

How the pieces are chosen
-------------------------
- A piece is acceptable when its fitted line lies within the tolerance of
  every observation in it, so at its ends too. The tolerance is a vertical
  distance on the log axis: a percentage of the axis height (what the eye
  sees as "close", whatever the span), 0.3 % (1 % before batch 8) unless
  --reg:TOL gives another (``PlotConfig.regression_tolerance``), but never
  less than 1 % of the value, below which a zoomed-in window would be cut
  up by quarter-to-quarter noise (``tolerance_for``; the constants are in
  ``config``).
- With no --reg:TOL, a curve that swings gets a wider one of its own (54.43,
  Terry 2026-12-24): an exchange rate moves by more than 0.3 % of the axis in
  most months, so four of them from 1971 were cut into 542 pieces, "every
  little almost invisible jiggle and jog". Its tolerance is 0.18 times its
  typical swing in a year times the square root of the years it spans
  (``swing_tolerance``): 13 to 15 % of the value there, 63 pieces. The swing is
  measured from each step's growth against the next one's, by the median, so
  that neither a steady growth nor a jump counts: debt, GDP, interest and the
  population mostly have next to none and keep 0.3 %. It is taken only where
  it is wider and gives fewer pieces.
- The curve is covered by the fewest acceptable pieces; among equally few,
  the least total squared error decides where they break (``fit_pieces``).
- A circuit breaker (Terry, 2026-10-13): where the tolerance is so tight that
  the pieces follow the data's own noise (monthly debt's seasons), it is
  loosened there. Every run of three or more pieces in a row, each spanning
  less than a year (an eighth of the window, on a window under eight
  years), is fitted again on its own, with the least tolerance at which
  each of its pieces is that long, but at most three times the tolerance;
  one or two short pieces are mostly a jump and stay. The message log names
  each stretch so loosened (``loosen_short_runs``).
- Neighbouring pieces share the observation where they meet, one piece's
  last and the next one's first (36.1, Terry 2026-11-03), so no stretch of
  the curve is left without a line, and that observation is within the
  tolerance of both. They are still separate regressions and do not join
  in value: at the date they share, each line stands within the tolerance of
  the observation, not on the other line. A jump in the data (debt in 2020)
  is a short, steep piece of its own.

How they are drawn
------------------
- Each piece is a thick, paler, translucent line in its curve's colour,
  under the curves, from its first observation to its last, so each begins
  on the date the one before it ends.
- Its rate is written beside it, turned to lie along it, in the curve's own
  colour, after the layout, the date limits and the -l labels are final
  (``add_rate_labels``, called by ``legend.finish_legend_and_title``). It
  goes where it covers the least: curves, other pieces, other labels; above
  the piece unless a spot below is clearly better; nearest the piece's
  middle. Where every such spot is crowded it is tried at 90 % and 80 % of
  its size, then further off with a thin leader line to the piece (Terry,
  2026-10-12). Once all are placed, those still crowded are placed again
  against all the others. The legend then avoids the labels, the leaders
  and the pieces, as it avoids everything drawn.

Sizes are multiplied by ``PlotConfig.font_scale`` and line widths by
``PlotConfig.line_scale`` like everything else.
"""

from __future__ import annotations

import hashlib
import math
import threading
from collections import OrderedDict
from dataclasses import dataclass
from typing import Iterable, Sequence

import numpy as np
import pandas as pd
from matplotlib import patheffects
from matplotlib.axes import Axes
from matplotlib.colors import to_rgb
from matplotlib.lines import Line2D
from matplotlib.transforms import Bbox

from .config import DATE_COLUMN, DEFAULT_REGRESSION_TOLERANCE_PCT, REGRESSION_SWING_FACTOR, PlotConfig
from .http import stop_if_left_behind
from .occupancy import CELL_PX, Raster, collect_display_samples


# A curve needs this many observations in the window to be fitted at all.
_MIN_OBSERVATIONS = 3
# In a window of more months than this a curve is fitted to its first and each month's last observation, else to every one (54.40).
_DAILY_UP_TO_MONTHS = 84
_DAYS_PER_YEAR = 365.25
# A piece whose first and last observations are at least this many days
# apart is labelled with the compound annual rate, a shorter one with the
# slope (see the module docstring). Five quarterly figures, or two annual
# ones, span a year: 365 days, or 366 across a 29 February. Counted in whole
# days, since 365 days is only 0.9993 of the 365.25-day years of ``x``.
_COMPOUND_MIN_DAYS = 365
# A piece spanning no more days than this, a month, is labelled with its own rise (54.28, 54.42). The last business days of
# two successive months are up to 35 days apart (11,700 such steps of the regression set's curves: 25 to 35 days, and
# two months' 56 or more), so a limit of 31 would leave one in six its yearly rate.
_OWN_RISE_DAYS = 35
# The circuit breaker (batch 8.3): a piece is short when its observations
# span fewer days than this (a year, as for the compound rate: a shorter
# piece measures little more than monthly figures' seasons), or than this
# fraction of the window on a window under eight years; a run of at least
# this many short pieces in a row is fitted again with a looser tolerance,
# at most this many times the tolerance, found to within 2**-_LOOSEN_STEPS
# of the range searched. Two short pieces, and a stretch that would need
# more, are mostly a real change, not noise: a jump and the way back (U.S.
# debt over GDP in 2020 needed ±7.0 %, against ±1.2; Canada's municipal
# interest in 2007-2008, ±27.9 against ±2.3), while monthly debt's seasons
# needed about three times the tolerance (UK net debt 1993-2010, ±4.9 %
# against ±1.7). Decision 32 named two pieces; three and the cap were found
# when built, on the regression set.
_MIN_PIECE_DAYS = _COMPOUND_MIN_DAYS
_MIN_PIECE_WINDOW_FRACTION = 1 / 8
_SHORT_RUN = 3
_MAX_LOOSENING = 3.0
_LOOSEN_STEPS = 14

# The pieces: the curve's colour this far towards white, at this opacity and
# width (points, before PlotConfig.line_scale; the curves are 2.5), under the
# curves (lines are at zorder 2).
_LIGHTEN = 0.45
_ALPHA = 0.5
_LINE_WIDTH_PT = 8.0
_ZORDER = 1.5
LEGEND_LABEL = "Regression segments, growth in %/yr"
LEGEND_LABEL_OWN_RISE = f"{LEGEND_LABEL} (in % for a month or less)"  # where a piece is labelled with its own rise

# The labels, in points before PlotConfig.font_scale: size, gap between the
# piece's edge and the text, and the white halo that keeps grid lines out of
# the digits.
_LABEL_FS = 12
_LABEL_GAP_PT = 2.0
_HALO_PT = 2.5
# Candidate positions along a piece, and the sampling of a label's area when
# counting what it would cover, in pixels.
_STEP_PX = CELL_PX
_AREA_SAMPLE_PX = CELL_PX / 2
# Points of labels' areas counted at once: a long piece on a large canvas has thousands of candidates of tens of thousands
# of points each, 8 GB together at 10,240 x 7,680 px (measured 2026-12-24). Taken in blocks they cover the same cells.
_AREA_POINTS_AT_ONCE = 1_000_000
_SAMPLES_PER_CELL = (CELL_PX / _AREA_SAMPLE_PX) ** 2
# What covering a cell costs, counted in cells of a curve (1: the halo keeps
# the digits readable across a curve): another piece's band this much (the
# label would seem to be that piece's; batch 8), another label this much
# (text over text is not readable).
_BAND_CELL_COST = 4
_LABEL_CELL_COST = 10
# A label may stand further off its piece, by up to this many steps of half
# its height, where that uncovers something; each step costs as much as
# covering this many cells of a curve.
_LIFT_STEPS = 3
_LIFT_COST_CELLS = 4
# Below its piece a label costs this much more: "above" is asked for, "if
# possible" (Terry, 2026-09-29), but a clear spot below now beats one above
# that covers another label (2026-10-12; it was 40, four cells of a label).
_BELOW_COST_CELLS = 8
# A spot is crowded where it covers another label, more than this many cells
# of other pieces' bands, or more than this many cells of curves. A label
# whose best spot is crowded is tried smaller, then further off with a
# leader (Terry, 2026-10-12: "a slightly smaller font would sometimes help;
# in extreme cases a call-out line may be needed").
_CROWDED_BAND_CELLS = 2
_CROWDED_LINE_CELLS = 12
# The smaller sizes, as fractions of _LABEL_FS, and what each step down costs.
_SMALLER_SIZES = (0.9, 0.8)
_SMALLER_COST_CELLS = 6
# Further off: up to this many half heights, with a leader line in the
# curve's colour (this wide, in points before line_scale) from the piece's
# edge to the label; a leader costs this much, as well as the steps off.
_LEADER_LIFT_STEPS = 8
_LEADER_WIDTH_PT = 0.8
_LEADER_COST_CELLS = 20
# A label keeps this far inside the axes frame, in points.
_FRAME_GAP_PT = 2.0


@dataclass(frozen=True)
class Piece:
    """One fitted piece: observations ``first`` to ``last`` (inclusive) and their line ``ln y = intercept + slope * x``."""

    first: int
    last: int
    slope: float  # ln units per year; x 100 = %/yr
    intercept: float  # at x = 0 (the x of ``fit_pieces``)


@dataclass(frozen=True)
class RateLabel:
    """A drawn piece waiting for its label (placed once the layout is final)."""

    piece: Line2D  # the pale line; its two points are the piece's ends
    text: str
    color: object  # the curve's own colour
    own_rise: bool = False  # the text its own rise in %, not a yearly rate (``_OWN_RISE_DAYS``)


# ---------------------------------------------------------------------------
# The observations
# ---------------------------------------------------------------------------


def observations(macro: pd.DataFrame, column: str, config: PlotConfig, projected_from: pd.Timestamp | None) -> pd.Series:
    """Return a curve's observations in the window (value by date): where the plotted curve takes a new value.

    ``macro`` is the whole prepared frame. Both data layers begin it with a
    row at the window start carrying the values then in effect
    (``cdn_data.align_cdn_macro``, ``us_data.fetch_us_macro``), so its first
    row is never taken as an observation: the value there was observed
    before the window. Rows after ``projected_from`` (--projections) are projection,
    not data. Values a log axis cannot show (zero or less) are left out.

    Where the window, Start to End as drawn, is longer than
    ``_DAILY_UP_TO_MONTHS`` (the setting "segment-months", batch 55), only the
    first observation and each month's last are returned (54.40); a window of
    exactly that many months keeps them all.
    """
    if column not in macro.columns or macro.empty:
        return pd.Series(dtype=float)
    values = macro[column]
    dates = pd.to_datetime(macro[DATE_COLUMN])
    changed = values.notna() & values.ne(values.shift())
    changed.iloc[0] = False
    last = config.end if projected_from is None else min(config.end, projected_from)
    keep = changed & (dates >= config.start) & (dates <= last) & (values > 0)
    observed = pd.Series(values[keep].to_numpy(dtype=float), index=pd.DatetimeIndex(dates[keep]))
    if config.end <= config.start + pd.DateOffset(months=config.setting("segment-months")):
        return observed
    monthly = ~observed.index.to_period("M").duplicated(keep="last")
    monthly[:1] = True
    return observed[monthly]


def time_weights(x: np.ndarray) -> np.ndarray:
    """Weight each observation by the time it stands for: half the gap to each neighbour (in ``x``'s units)."""
    weights = np.zeros(len(x))
    gaps = np.diff(x) / 2
    weights[:-1] += gaps
    weights[1:] += gaps
    return weights


# ---------------------------------------------------------------------------
# Fitting
# ---------------------------------------------------------------------------


class _Sums:
    """Running weighted sums, so the least-squares line of any run of observations costs O(1).

    ``x`` and ``z`` are measured from their first values, which keeps the
    centred sums below well conditioned.
    """

    def __init__(self, x: np.ndarray, z: np.ndarray, w: np.ndarray) -> None:
        def running(values: np.ndarray) -> np.ndarray:
            return np.concatenate(([0.0], np.cumsum(values)))

        self.w = running(w)
        self.x = running(w * x)
        self.z = running(w * z)
        self.xx = running(w * x * x)
        self.xz = running(w * x * z)
        self.zz = running(w * z * z)
        self.together = np.array([self.w, self.x, self.z, self.xx, self.xz, self.zz])

    def fit(self, first, last) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Return ``(slope, intercept, squared error)`` of observations ``first..last`` (either may be an array)."""
        a, b = first, np.asarray(last) + 1
        sw = self.w[b] - self.w[a]
        sx = self.x[b] - self.x[a]
        sz = self.z[b] - self.z[a]
        mean_x, mean_z = sx / sw, sz / sw
        cxx = (self.xx[b] - self.xx[a]) - sx * mean_x
        cxz = (self.xz[b] - self.xz[a]) - sx * mean_z
        czz = (self.zz[b] - self.zz[a]) - sz * mean_z
        slope = cxz / cxx
        return slope, mean_z - slope * mean_x, np.maximum(czz - slope * cxz, 0.0)

    def errors(self, first: int, until: int, last: int) -> np.ndarray:
        """The squared errors of the pieces from each of ``first`` to ``until`` (left out) to ``last``: those ``fit`` gives, step for step, the six sums taken together."""
        sums = self.together[:, last + 1, None] - self.together[:, first:until]
        sw, sx, sz, _xx, _xz, czz = sums
        means = sums[1:3] / sw
        cxx, cxz = sums[3:5] - sx * means
        czz = czz - sz * means[1]
        return np.maximum(czz - cxz / cxx * cxz, 0.0)


def fit_pieces(x: np.ndarray, z: np.ndarray, w: np.ndarray, tolerance: float) -> list[Piece]:
    """Cover the observations with the fewest least-squares lines each within ``tolerance`` of all its points.

    ``x`` ascending (years), ``z`` = ln(value), ``w`` the weights. Neighbouring
    pieces share the observation where they meet: ``i..j``, then ``j..k``
    (36.1, Terry 2026-11-03, "Share the figure"), so no interval between two
    observations is left without a line, and that observation must lie
    within the tolerance of both. Among the coverings with fewest pieces, the
    one with the least total weighted squared error is taken, a shared
    observation counting in each of its two pieces.

    1. For each first observation ``i``, ``reach[i]`` is the last one a piece
       starting there can extend to. A piece that fits nearly always still
       fits with its first observation dropped, so ``reach`` is taken never
       to decrease, and one pass with two pointers finds it all.
    2. Dynamic programming over the last observation of the last piece: the
       best covering of observations ``0..j`` ending at ``j`` is the best
       covering of ``0..i`` ending at ``i`` plus the piece ``i..j``, over
       every ``i`` that can reach ``j`` and whose piece fits, compared by
       (pieces, squared error).

    Two observations always fit, exactly, so a covering exists however noisy
    the data. (Before 36.1, when each observation went to one piece, a run of
    three had to be allowed beyond the tolerance for that; with the ends
    shared none is.)
    """
    stop_if_left_behind()  # one of a chart's slow steps: it ends here once other choices are drawn (54.39)
    count = len(x)
    if count < 2:
        return []
    from_x, from_z = x - x[0], z - z[0]
    sums = _Sums(from_x, from_z, w)
    # ``fits`` is asked hundreds of thousands of times for a chart (Terry's comparison of six nations' debt: 689,000, 34 of
    # its 41 s; 54.39), so it works on plain floats: the sums and steps of ``_Sums.fit``, in the same order, which give the
    # same doubles. And the point that last lay beyond the tolerance is tried first: one point beyond it is enough to refuse
    # a piece, and the next piece asked about mostly fails there too.
    run_w, run_x, run_z, run_xx, run_xz = (each.tolist() for each in (sums.w, sums.x, sums.z, sums.xx, sums.xz))
    list_x, list_z = from_x.tolist(), from_z.tolist()
    beyond = 0
    room = np.empty(count)

    def fits(first: int, last: int) -> bool:
        nonlocal beyond
        after = last + 1
        sw, sx, sz = run_w[after] - run_w[first], run_x[after] - run_x[first], run_z[after] - run_z[first]
        cxx = (run_xx[after] - run_xx[first]) - sx * (sx / sw) if sw else 0.0
        if cxx:
            mean_x, mean_z = sx / sw, sz / sw
            slope = ((run_xz[after] - run_xz[first]) - sx * mean_z) / cxx
            intercept = mean_z - slope * mean_x
        else:  # nothing left of the sums' digits: numpy's infinities, where a plain float would raise
            slope, intercept, _ = sums.fit(first, last)
        if first <= beyond <= last and abs(list_z[beyond] - (intercept + slope * list_x[beyond])) > tolerance:
            return False
        off = np.multiply(from_x[first:after], slope, out=room[: after - first])
        off += intercept
        np.subtract(from_z[first:after], off, out=off)
        np.abs(off, out=off)
        furthest = int(off.argmax())
        if off[furthest] <= tolerance:
            return True
        beyond = first + furthest
        return False

    reach = [count - 1] * count
    last = 1
    for first in range(count - 1):
        last = max(last, first + 1)
        while last + 1 < count and fits(first, last + 1):
            last += 1
        reach[first] = last

    # best_*[j]: the best covering of observations 0..j whose last piece ends at j; start[j] is where that piece begins.
    best_pieces = np.zeros(count)
    best_error = np.zeros(count)
    start = np.zeros(count, dtype=int)
    fewest = [0] * count  # ``best_pieces`` as plain numbers
    fell = 0  # the last observation whose covering has fewer pieces than the one before it (made-up series alone, if any)
    earliest = 0  # the first observation that reaches ``end``: ``reach`` never decreases
    more = 1  # the first after it whose covering has more pieces than its own
    for end in range(1, count):
        while reach[earliest] < end:  # ``end - 1`` always reaches ``end``, so there is at least one
            earliest += 1
        # Best first (fewest pieces, then least error, then the earliest), as ``reach`` only comes close: a least-squares
        # line moves when a point is dropped, so a piece within it can lie a little beyond the tolerance (measured on a
        # made-up random walk: 1.006 % against 1 %). Tested only here, on the few it would take. Those with the fewest
        # pieces come first in the row and hold the best nearly always, so the others are looked at only when none of
        # them fits (54.39: a day's value a point, 28,000 of them, the row is some 700 long).
        found = -1
        if fell <= earliest:
            more = max(more, earliest + 1)
            while more < end and fewest[more] == fewest[earliest]:
                more += 1
            error = best_error[earliest:more] + sums.errors(earliest, more, end)
            for _ in range(more - earliest):
                choice = int(error.argmin())
                least = error[choice]
                if not least < np.inf:  # none left, or no number: the whole row, as below
                    break
                if fits(earliest + choice, end):
                    found = earliest + choice
                    break
                error[choice] = np.inf
        if found < 0:
            pieces = best_pieces[earliest:end] + 1
            error = best_error[earliest:end] + sums.errors(earliest, end, end)
            for choice in np.lexsort((error, pieces)):
                if fits(earliest + int(choice), end):
                    break
            found, least = earliest + int(choice), error[choice]
        best_error[end], start[end], fewest[end] = least, found, fewest[found] + 1
        best_pieces[end] = fewest[end]
        if fewest[end] < fewest[end - 1]:
            fell = end

    runs: list[tuple[int, int]] = []
    end = count - 1
    while end > 0:
        runs.append((int(start[end]), end))
        end = int(start[end])
    return [_fitted(x, z, w, first, last) for first, last in reversed(runs)]


def _fitted(x: np.ndarray, z: np.ndarray, w: np.ndarray, first: int, last: int) -> Piece:
    """Fit observations ``first..last`` directly (centred), for the drawn line itself."""
    xs, zs, ws = x[first : last + 1], z[first : last + 1], w[first : last + 1]
    mean_x, mean_z = np.average(xs, weights=ws), np.average(zs, weights=ws)
    slope = float(np.sum(ws * (xs - mean_x) * (zs - mean_z)) / np.sum(ws * (xs - mean_x) ** 2))
    return Piece(first, last, slope, float(mean_z - slope * mean_x))


@dataclass(frozen=True)
class Loosened:
    """A stretch fitted again by the circuit breaker: observations ``first`` to ``last``, and the tolerance used."""

    first: int
    last: int
    tolerance: float  # ln units
    capped: bool  # the most allowed (the setting "segment-loosening"), and still some pieces short


def min_piece_days(config: PlotConfig) -> float:
    """The span below which a piece is short: a year, or an eighth of a window under eight years."""
    window_days = (config.end - config.start).days
    return min(_MIN_PIECE_DAYS, window_days * _MIN_PIECE_WINDOW_FRACTION)


def loosen_short_runs(
    x: np.ndarray, z: np.ndarray, w: np.ndarray, pieces: Sequence[Piece], tolerance: float, min_days: float, most: float = _MAX_LOOSENING
) -> tuple[list[Piece], list[Loosened]]:
    """Fit every run of ``_SHORT_RUN`` or more short pieces again, as loosely as its pieces need to be long.

    ``pieces`` are ``fit_pieces(x, z, w, tolerance)``. A piece is short when
    its observations span fewer than ``min_days`` days. Each run of short
    pieces in a row is fitted again on its own with the least tolerance at
    which every piece in it spans ``min_days`` or more (or the run is one
    piece), up to ``most`` times ``tolerance`` (the setting
    "segment-loosening"); the other pieces are kept. Returns the pieces, and
    the stretches loosened.
    """
    days = np.rint((x - x[0]) * _DAYS_PER_YEAR)
    short = [days[piece.last] - days[piece.first] < min_days for piece in pieces]
    kept: list[Piece] = []
    loosened: list[Loosened] = []
    index = 0
    while index < len(pieces):
        end = index
        while end < len(pieces) and short[end]:
            end += 1
        if end - index < _SHORT_RUN:
            kept.append(pieces[index])  # a long piece, or a lone short one (a jump)
            index += 1
            continue
        first, last = pieces[index].first, pieces[end - 1].last
        loose, refitted, capped = _least_tolerance(
            x[first : last + 1], z[first : last + 1], w[first : last + 1], tolerance, min_days, most
        )
        # The refitted pieces count from the stretch's first observation; their lines use the same x.
        kept.extend(Piece(piece.first + first, piece.last + first, piece.slope, piece.intercept) for piece in refitted)
        loosened.append(Loosened(first, last, loose, capped))
        index = end
    return kept, loosened


def _least_tolerance(
    x: np.ndarray, z: np.ndarray, w: np.ndarray, tolerance: float, min_days: float, most_times: float
) -> tuple[float, list[Piece], bool]:
    """The least tolerance above ``tolerance`` at which ``fit_pieces`` gives no piece shorter than ``min_days``, and those pieces.

    Found by growing the tolerance half again at a time until the pieces are
    long enough (one piece always is), then halving the last step
    ``_LOOSEN_STEPS`` times. It is never more than ``most_times`` times
    ``tolerance``: where that is not enough, the pieces at that tolerance,
    and True.
    """
    most = tolerance * most_times
    days = np.rint((x - x[0]) * _DAYS_PER_YEAR)

    def fitted(trial: float) -> tuple[list[Piece], bool]:
        pieces = fit_pieces(x, z, w, trial)
        return pieces, len(pieces) == 1 or all(days[piece.last] - days[piece.first] >= min_days for piece in pieces)

    low = high = tolerance
    best, long_enough = fitted(high)
    while not long_enough:
        if high >= most:
            return most, best, True
        low, high = high, min(high * 1.5, most)
        best, long_enough = fitted(high)
    for _ in range(_LOOSEN_STEPS):
        middle = (low + high) / 2
        pieces, long_enough = fitted(middle)
        if long_enough:
            high, best = middle, pieces
        else:
            low = middle
    return high, best, False


# The fits made last, by what they were made from (54.39): a curve's figures and tolerance are most often those of the
# drawing before (a refresh, the measure compared changed and changed back), and a long one's fit takes seconds.
_FITS_KEPT = 256
_fits: OrderedDict[bytes, tuple[tuple[Piece, ...], tuple[Loosened, ...]]] = OrderedDict()
_fits_lock = threading.Lock()  # the page's drawings and exports run on threads of their own


def fitted_segments(
    x: np.ndarray, z: np.ndarray, w: np.ndarray, tolerance: float, min_days: float, most: float = _MAX_LOOSENING
) -> tuple[tuple[Piece, ...], tuple[Loosened, ...]]:
    """A curve's pieces (``fit_pieces``) with its runs of short ones loosened (``loosen_short_runs``): fitted now, or as fitted before from the same numbers, to the last bit."""
    made_from = hashlib.sha256(np.concatenate((x, z, w, [tolerance, min_days, most])).tobytes()).digest()
    with _fits_lock:
        found = _fits.get(made_from)
        if found is not None:
            _fits.move_to_end(made_from)
            return found
    pieces, loosened = loosen_short_runs(x, z, w, fit_pieces(x, z, w, tolerance), tolerance, min_days, most)
    with _fits_lock:
        found = _fits[made_from] = tuple(pieces), tuple(loosened)
        while len(_fits) > _FITS_KEPT:
            _fits.popitem(last=False)
    return found


def tolerance_for(ax: Axes, config: PlotConfig) -> float:
    """Return the fitting tolerance in ln units for curves on ``ax`` (a log axis with its limits set).

    It is the chosen percentage of the axis height (--reg:TOL, else the
    default), but never below a share of the value (1 % is ln 1.01; the
    setting "segment-floor").
    """
    low, high = ax.get_ylim()
    span = abs(math.log(high / low)) if low > 0 and high > 0 else 0.0
    percent = DEFAULT_REGRESSION_TOLERANCE_PCT if config.regression_tolerance is None else config.regression_tolerance
    return max(percent / 100 * span, math.log1p(config.setting("segment-floor") / 100))


def typical_swing(x: np.ndarray, z: np.ndarray) -> float:
    """How far a curve typically swings in a year about its own drift, in ln units (0 with fewer than three observations).

    ``x`` ascending (years), ``z`` = ln(value). Each step's yearly growth is
    compared with the next one's: on a curve whose steps are independent of
    each other, as an exchange rate's nearly are, with a spread of s in a
    year, the difference spreads by s times the root of 1/dt + 1/dt', dt and
    dt' being the two steps' lengths. The median of the differences so scaled
    gives s (0.6745 is the median of a normal spread of 1). A steady or
    slowly changing growth gives next to nothing, and so does a jump or two,
    which the median passes over.
    """
    if len(x) < 3:
        return 0.0
    steps = np.diff(x)
    changes = np.abs(np.diff(np.diff(z) / steps))
    return float(np.median(changes / np.sqrt(1 / steps[1:] + 1 / steps[:-1])) / 0.6745)


def swing_tolerance(x: np.ndarray, z: np.ndarray, factor: float = REGRESSION_SWING_FACTOR) -> float:
    """The tolerance a curve's own swings ask for, in ln units (54.43): ``factor`` (the setting "segment-swing") times ``typical_swing`` times the root of the years it spans."""
    return factor * typical_swing(x, z) * math.sqrt(x[-1] - x[0])


def _percent(tolerance: float) -> str:
    """A tolerance in ln units as a percentage of the value: ``"1.7 %"``."""
    return f"{100.0 * math.expm1(tolerance):.1f} %"


def _span_text(days: float) -> str:
    """The circuit breaker's least span in words: "a year", "6 months", "12 days"."""
    if days >= _MIN_PIECE_DAYS:
        return "a year"
    months = round(days / (_DAYS_PER_YEAR / 12))
    return f"{months} month{'s' if months != 1 else ''}" if months >= 1 else f"{round(days)} days"


def rate_text(slope: float, span_days: int) -> str:
    """Write a piece's growth as %/yr with one decimal and its sign: ``+6.8%/yr``, ``−1.2%/yr``; one of a month or less as its own rise, ``+2.6%``.

    ``slope`` is in ln units per year, and ``span_days`` the days from the
    piece's first observation to its last. Over ``_COMPOUND_MIN_DAYS`` or
    more the rate is compounded, 100 (e^slope - 1); over fewer it is the
    slope itself, 100 slope; over ``_OWN_RISE_DAYS`` or fewer what the
    fitted line rises by from the one observation to the other (54.28).
    """
    own_rise = span_days <= _OWN_RISE_DAYS
    if own_rise:
        growth = math.expm1(slope * span_days / _DAYS_PER_YEAR)
    else:
        growth = math.expm1(slope) if span_days >= _COMPOUND_MIN_DAYS else slope
    percent = round(100.0 * growth, 1)
    unit = "%" if own_rise else "%/yr"
    if percent == 0:
        return f"0.0{unit}"
    return f"{percent:+.1f}{unit}".replace("-", "\N{MINUS SIGN}")


# ---------------------------------------------------------------------------
# Drawing the pieces
# ---------------------------------------------------------------------------


def _lighter(color) -> tuple[float, float, float]:
    """Return ``color`` moved ``_LIGHTEN`` of the way towards white."""
    return tuple(channel + (1.0 - channel) * _LIGHTEN for channel in to_rgb(color))


def _piece_style(color, config: PlotConfig) -> dict:
    return {
        "color": _lighter(color),
        "alpha": config.setting("segment-strength"),
        "linewidth": config.setting("segment-width") * config.line_scale,
        "solid_capstyle": "butt",
    }


def legend_entry(config: PlotConfig, labels: Iterable[RateLabel]) -> Line2D:
    """The one legend entry for all the pieces: a grey piece and what their ``labels`` are."""
    words = LEGEND_LABEL_OWN_RISE if any(label.own_rise for label in labels) else LEGEND_LABEL
    return Line2D([], [], label=words, **_piece_style("black", config))


def add_regression_segments(
    ax: Axes,
    macro: pd.DataFrame,
    curves: Iterable[tuple[Line2D, str]],
    projected: dict[str, pd.Timestamp],
    config: PlotConfig,
) -> list[RateLabel]:
    """Fit and draw the pieces of each drawn right-axis curve; return their labels, to be placed later.

    ``ax`` is the right axis, with its limits already set (they give the
    tolerance, and the pieces must not change them). ``curves`` pairs each
    drawn curve's line with its column in ``macro``, the whole prepared frame;
    ``projected`` maps a column to the date its data end (--projections).
    With no --reg:TOL a curve that swings is fitted by its own tolerance
    (``swing_tolerance``) where that is wider and gives fewer pieces; the
    message log says so.
    """
    nominal = tolerance_for(ax, config)
    min_days, most = min_piece_days(config), config.setting("segment-loosening")
    labels: list[RateLabel] = []
    for line, column in curves:
        observed = observations(macro, column, config, projected.get(column))
        if len(observed) < _MIN_OBSERVATIONS:
            continue
        dates = observed.index
        x = ((dates - dates[0]) / pd.Timedelta(days=1)).to_numpy(dtype=float) / _DAYS_PER_YEAR
        z = np.log(observed.to_numpy())
        weights = time_weights(x)
        tolerance = nominal
        pieces, loosened = fitted_segments(x, z, weights, tolerance, min_days, most)
        own = swing_tolerance(x, z, config.setting("segment-swing")) if config.regression_tolerance is None else 0.0
        if own > nominal:
            fewer = fitted_segments(x, z, weights, own, min_days, most)
            if len(fewer[0]) < len(pieces):
                print(
                    f"Regression segments: {line.get_label()}: tolerance ±{_percent(nominal)} widened to ±{_percent(own)}, "
                    f"as the curve swings by about {_percent(typical_swing(x, z))} in a year: {len(fewer[0])} pieces, not {len(pieces)}"
                )
                tolerance, (pieces, loosened) = own, fewer
        for stretch in loosened:
            why = (
                f"the most allowed; some pieces still under {_span_text(min_days)}"
                if stretch.capped
                else f"for pieces of {_span_text(min_days)} or more"
            )
            print(
                f"Regression segments: {line.get_label()}, {dates[stretch.first]:%Y-%m-%d} to "
                f"{dates[stretch.last]:%Y-%m-%d}: tolerance ±{_percent(tolerance)} loosened to "
                f"±{_percent(stretch.tolerance)} there, {why}"
            )
        for piece in pieces:
            ends = [piece.first, piece.last]
            values = np.exp(piece.intercept + piece.slope * x[ends])
            (drawn,) = ax.plot(
                dates[ends], values, label="_regression", zorder=_ZORDER, scalex=False, scaley=False,
                **_piece_style(line.get_color(), config),
            )
            span_days = (dates[piece.last] - dates[piece.first]).days
            labels.append(RateLabel(drawn, rate_text(piece.slope, span_days), line.get_color(), own_rise=span_days <= _OWN_RISE_DAYS))
    return labels


# ---------------------------------------------------------------------------
# Placing the labels
# ---------------------------------------------------------------------------


def _label_area(anchors: np.ndarray, along: np.ndarray, up: np.ndarray, width: float, height: float) -> np.ndarray:
    """Return points filling the label rectangle whose baseline-side centre is each of ``anchors``.

    ``anchors`` has shape (N, 2); the result (N, P, 2). ``along`` is the
    unit vector along the text, ``up`` the unit vector from the side facing
    the piece to the far side.
    """
    s = np.linspace(-width / 2, width / 2, max(2, math.ceil(width / _AREA_SAMPLE_PX) + 1))
    t = np.linspace(0.0, height, max(2, math.ceil(height / _AREA_SAMPLE_PX) + 1))
    offsets = (s[:, None, None] * along + t[None, :, None] * up).reshape(-1, 2)
    return anchors[:, None, :] + offsets[None, :, :]


def _piece_points(piece: Line2D, width_px: float) -> np.ndarray:
    """Return points filling a drawn piece, a thick straight line ``width_px`` wide, in display coordinates."""
    start, end = piece.axes.transData.transform(np.asarray(piece.get_xydata(), dtype=float))
    length = float(np.hypot(*(end - start)))
    along = (end - start) / length if length > 0 else np.array([1.0, 0.0])
    normal = np.array([-along[1], along[0]])
    s = np.linspace(0.0, length, max(2, math.ceil(length / _AREA_SAMPLE_PX) + 1))
    t = np.linspace(-width_px / 2, width_px / 2, max(2, math.ceil(width_px / _AREA_SAMPLE_PX) + 1))
    return (start + s[:, None, None] * along + t[None, :, None] * normal).reshape(-1, 2)


class _Layers:
    """What a label would cover, cell by cell over the axes: curves, regression bands, labels.

    Three counts on the occupancy raster's cells: the curves (1 where one
    runs) with the leaders drawn so far; how many pieces (bands) cover each
    cell; and how many labels do, the rate labels placed so far and the -l
    labels. Labels and leaders are added and taken away again, so that a
    label can be placed a second time.
    """

    def __init__(self, ax: Axes, curves: np.ndarray, bands: Sequence[np.ndarray], obstacles: Sequence[Bbox]) -> None:
        self.raster = Raster.from_axes(ax, curves)
        self.lines = (self.raster.cells > 0).astype(np.int32).ravel()
        self.leaders = np.zeros_like(self.lines)
        self.bands = np.zeros_like(self.lines)
        self.band_cells = [self.cells_of(points) for points in bands]
        for cells in self.band_cells:
            self.bands[cells] += 1
        self.labels = np.zeros_like(self.lines)
        for obstacle in obstacles:
            box = Raster(self.raster.x0, self.raster.y0, self.raster.rows, self.raster.cols, 0, np.zeros_like(self.raster.cells))
            box.mark_box(obstacle)
            self.labels += box.cells.ravel()
        self._own = np.zeros(len(self.lines), dtype=bool)

    def flat(self, points: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Each point's cell as a flat index (0 where outside the axes), and a mask of those inside.

        The cells of ``Raster.cells_at``, computed here without building its
        (row, column) pairs: this runs for every sample of every candidate.
        """
        points = points.reshape(-1, 2)
        raster = self.raster
        col = np.floor((points[:, 0] - raster.x0) / CELL_PX).astype(np.intp)
        row = np.floor((points[:, 1] - raster.y0) / CELL_PX).astype(np.intp)
        inside = (col >= 0) & (col < raster.cols) & (row >= 0) & (row < raster.rows)
        return np.where(inside, row * raster.cols + col, 0), inside

    def cells_of(self, points: np.ndarray) -> np.ndarray:
        """The distinct cells ``points`` fall in, as flat indices (those inside the axes)."""
        flat, inside = self.flat(points)
        return np.unique(flat[inside])

    def covered(self, area: np.ndarray, own_band: int) -> np.ndarray:
        """Cells of curves, of other bands and of labels under each candidate area, shape (N, 3).

        ``area`` has shape (N, P, 2); ``own_band`` is the label's own piece,
        whose band it may touch.
        """
        flat, inside = self.flat(area)
        count = area.shape[0]
        self._own[self.band_cells[own_band]] = True
        lines = ((self.lines[flat] + (self.leaders[flat] > 0)) * inside).reshape(count, -1).sum(axis=1)
        bands = ((self.bands[flat] - self._own[flat]) * inside).reshape(count, -1).sum(axis=1)
        labels = ((self.labels[flat] > 0) & inside).reshape(count, -1).sum(axis=1)
        self._own[self.band_cells[own_band]] = False
        return np.stack([lines, bands, labels], axis=1) / _SAMPLES_PER_CELL

    def add(self, spot: _Spot, sign: int = 1) -> None:
        """Mark a placed label, and its leader, as covering their cells (``sign`` -1 takes them away)."""
        self.labels[self.cells_of(spot.area)] += sign
        if spot.leader is not None:
            self.leaders[self.cells_of(spot.leader)] += sign


@dataclass
class _Spot:
    """A place for a label: the points it covers, what they cover, and how the text is set there."""

    area: np.ndarray  # (P, 2) display points of the label's rectangle
    covered: np.ndarray  # cells of curves, other bands, labels
    fixed: float  # its cost apart from what it covers: steps off, below, smaller, leader
    centre: float  # display pixels along the piece from its start
    off_middle: float  # how far ``centre`` is from the piece's middle
    side: float  # 1 above the piece, -1 below
    stand_off: float  # display pixels from the piece's centre line to the text
    size: float  # of _LABEL_FS
    leader: np.ndarray | None  # display points along its leader line, if it has one

    @property
    def score(self) -> float:
        return float(self.covered @ _COVER_COSTS) + self.fixed

    @property
    def crowded(self) -> bool:
        lines, bands, labels = self.covered
        return labels > 0 or bands > _CROWDED_BAND_CELLS or lines > _CROWDED_LINE_CELLS


# What each covered cell costs: a curve's, another band's, another label's.
_COVER_COSTS = np.array([1.0, _BAND_CELL_COST, _LABEL_CELL_COST])


def add_rate_labels(ax: Axes, labels: Sequence[RateLabel], config: PlotConfig, obstacles: Sequence[Bbox] = ()) -> list[Bbox]:
    """Write each piece's rate along it, where it covers the least; return the labels' display extents.

    ``ax`` is the chart's main axes (its twin has the same frame). The
    layout and both axes' limits must be final. ``obstacles`` (the -l
    labels) and each label already placed are avoided as other text; the
    shortest pieces, which have the least room, are labelled first.

    Candidates: the label's centre steps along the piece, keeping the label
    within the piece's length where it fits in it, and anywhere over the
    piece where it does not; and the label may stand up to ``_LIFT_STEPS``
    half heights further off, above the piece or below it. Each is scored
    by what it covers (``_COVER_COSTS``: a curve, another piece's band,
    another label), plus ``_LIFT_COST_CELLS`` per step off and
    ``_BELOW_COST_CELLS`` below; the lowest wins, then the one nearest the
    piece's middle. A label that would leave the axes is not a candidate.

    Where the winner is crowded (``_Spot.crowded``), the label is tried at
    each of ``_SMALLER_SIZES``, then at full size further off, up to
    ``_LEADER_LIFT_STEPS`` half heights, with a leader line to the piece's
    edge, each at its cost; the lowest of all wins. Once every label is
    placed, each still crowded is placed again, worst first, against all
    the others.
    """
    figure = ax.figure
    renderer = figure.canvas.get_renderer()
    px_per_pt = figure.dpi / 72.0
    pieces = [label.piece for label in labels]
    band_px = config.setting("segment-width") * config.line_scale * px_per_pt
    label_fs = config.setting("rate-size")
    layers = _Layers(
        ax, collect_display_samples(ax, exclude=pieces), [_piece_points(piece, band_px) for piece in pieces], obstacles
    )
    frame = ax.get_window_extent(renderer).padded(-_FRAME_GAP_PT * config.font_scale * px_per_pt)
    halo_px = _HALO_PT * config.font_scale * px_per_pt / 2
    # From the piece's centre line to the text: half the piece's width, then the gap.
    edge_px = band_px / 2
    offset_px = edge_px + _LABEL_GAP_PT * config.font_scale * px_per_pt

    def ends_px(label: RateLabel) -> np.ndarray:
        return label.piece.axes.transData.transform(np.asarray(label.piece.get_xydata(), dtype=float))

    def sizes_of(label: RateLabel) -> dict[float, tuple[float, float]]:
        """The label's width and height with its halo, at each size tried, measured unturned."""
        probe = label.piece.axes.annotate(label.text, xy=(0, 0), xycoords="data", annotation_clip=False)
        measured = {}
        for size in (1.0, *_SMALLER_SIZES):
            probe.set_fontsize(label_fs * config.font_scale * size)
            box = probe.get_window_extent(renderer)
            measured[size] = (box.width + 2 * halo_px, box.height + 2 * halo_px)
        probe.remove()
        return measured

    def candidates(index: int, size: float, lifts: np.ndarray, fixed: float, leader: bool) -> _Spot | None:
        """The best spot for label ``index`` at ``size``, standing off by each of ``lifts`` half heights."""
        start, end = geometry[index]["ends"]
        length, along, normal = geometry[index]["length"], geometry[index]["along"], geometry[index]["normal"]
        width, height = geometry[index]["sizes"][size]
        if length > width:
            centres = np.arange(width / 2, length - width / 2 + 1e-9, _STEP_PX)
        else:
            centres = np.linspace(0.0, length, max(2, math.ceil(length / _STEP_PX) + 1))
        centre_grid, lift_grid = (grid.ravel() for grid in np.meshgrid(centres, lifts, indexing="ij"))
        stand_off = offset_px + lift_grid * height / 2
        # Every candidate above the piece, then every one below it.
        sides = np.repeat([1.0, -1.0], len(centre_grid))
        centre_all, lift_all, stand_all = np.tile(centre_grid, 2), np.tile(lift_grid, 2), np.tile(stand_off, 2)
        anchors = start + centre_all[:, None] * along + (sides * stand_all)[:, None] * normal
        # Below the piece the label's far side is downwards.
        below = sides < 0

        def area_of(chosen: slice) -> np.ndarray:
            """The areas of some candidates, all on one side of the piece."""
            return _label_area(anchors[chosen], along, -normal if below[chosen.start] else normal, width, height)

        at_once = max(1, _AREA_POINTS_AT_ONCE // area_of(slice(0, 1)).shape[1])
        a_side = len(centre_grid)
        inside, covered = np.zeros(2 * a_side, dtype=bool), np.zeros((2 * a_side, 3))
        for side in (0, a_side):
            for first in range(side, side + a_side, at_once):
                block = slice(first, min(first + at_once, side + a_side))
                area = area_of(block)
                inside[block] = np.all(
                    (area[..., 0] >= frame.x0) & (area[..., 0] <= frame.x1) & (area[..., 1] >= frame.y0) & (area[..., 1] <= frame.y1),
                    axis=1,
                )
                if inside[block].any():
                    covered[block] = layers.covered(area, index)
        if not inside.any():
            return None
        costs = fixed + _LIFT_COST_CELLS * lift_all + _BELOW_COST_CELLS * below
        score = covered @ _COVER_COSTS + costs
        score[~inside] = np.inf
        off_middle = np.abs(centre_all - length / 2)
        best = int(np.lexsort((off_middle, score))[0])
        on_piece = start + centre_all[best] * along
        return _Spot(
            area=area_of(slice(best, best + 1))[0], covered=covered[best], fixed=float(costs[best]), centre=float(centre_all[best]),
            off_middle=float(off_middle[best]), side=float(sides[best]), stand_off=float(stand_all[best]), size=size,
            leader=_leader_points(on_piece, sides[best] * normal, edge_px, stand_all[best]) if leader else None,
        )

    def search(index: int) -> _Spot | None:
        """The best spot for label ``index``: at full size, close to its piece; failing that, the fallbacks."""
        stop_if_left_behind()  # as in ``fit_pieces``
        near = np.arange(_LIFT_STEPS + 1)
        spot = candidates(index, 1.0, near, 0.0, leader=False)
        if spot is None or not spot.crowded:
            return spot
        tried = [spot]
        for step, size in enumerate(_SMALLER_SIZES, start=1):
            tried.append(candidates(index, size, near, _SMALLER_COST_CELLS * step, leader=False))
        far = np.arange(_LIFT_STEPS + 1, _LEADER_LIFT_STEPS + 1)
        tried.append(candidates(index, 1.0, far, _LEADER_COST_CELLS, leader=True))
        return min((item for item in tried if item is not None), key=lambda item: (item.score, item.off_middle))

    def rescore(index: int, spot: _Spot) -> _Spot:
        """``spot`` with what it covers counted again, against the labels placed since."""
        spot.covered = layers.covered(spot.area[None, :, :], index)[0]
        return spot

    geometry = []
    for label in labels:
        start, end = ends_px(label)
        length = float(np.hypot(*(end - start)))
        along = (end - start) / length if length > 0 else np.array([1.0, 0.0])
        normal = np.array([-along[1], along[0]])  # upwards: the dates increase along the piece
        geometry.append({"ends": (start, end), "length": length, "along": along, "normal": normal, "sizes": sizes_of(label)})

    spots: dict[int, _Spot] = {}
    for index in sorted(range(len(labels)), key=lambda item: geometry[item]["length"]):
        spot = search(index)
        if spot is None:
            continue  # the piece lies outside the axes (explicit --top/--bottom)
        spots[index] = spot
        layers.add(spot)
    # The second pass: each label still crowded, against all the others, worst first.
    for index in list(spots):
        layers.add(spots[index], -1)
        rescore(index, spots[index])
        layers.add(spots[index])
    for index in sorted((item for item in spots if spots[item].crowded), key=lambda item: -spots[item].score):
        layers.add(spots[index], -1)
        again = search(index)
        if again is not None and (again.score, again.off_middle) < (rescore(index, spots[index]).score, spots[index].off_middle):
            spots[index] = again
        layers.add(spots[index])

    extents: list[Bbox] = []
    for index, spot in spots.items():
        label = labels[index]
        along, normal = geometry[index]["along"], geometry[index]["normal"]
        point = geometry[index]["ends"][0] + spot.centre * along
        to_data = label.piece.axes.transData.inverted()
        shift_pt = spot.side * spot.stand_off / px_per_pt * normal
        text = label.piece.axes.annotate(
            label.text, xy=tuple(to_data.transform(point)), xycoords="data",
            xytext=(float(shift_pt[0]), float(shift_pt[1])), textcoords="offset points",
            fontsize=label_fs * config.font_scale * spot.size, color=label.color, ha="center",
            va="bottom" if spot.side > 0 else "top", rotation=math.degrees(math.atan2(along[1], along[0])),
            rotation_mode="anchor", annotation_clip=False,
            path_effects=[patheffects.withStroke(linewidth=_HALO_PT * config.font_scale, foreground="white")],
        )
        extents.append(text.get_window_extent(renderer).padded(halo_px))
        if spot.leader is not None:
            ends = to_data.transform(spot.leader[[0, -1]])
            (leader,) = label.piece.axes.plot(
                ends[:, 0], ends[:, 1], color=label.color, linewidth=_LEADER_WIDTH_PT * config.line_scale,
                label="_leader", zorder=_ZORDER + 0.1, scalex=False, scaley=False,
            )
            extents.append(leader.get_window_extent(renderer))
    return extents


def _leader_points(on_piece: np.ndarray, outwards: np.ndarray, edge_px: float, stand_off: float) -> np.ndarray:
    """Points along a leader: from the piece's edge straight out to the label's near side."""
    return on_piece + np.linspace(edge_px, stand_off, max(2, math.ceil((stand_off - edge_px) / _AREA_SAMPLE_PX) + 1))[:, None] * outwards
