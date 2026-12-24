#!/usr/bin/env python3
"""Check how the regression pieces cover a curve (batch 36.1): they share the observation where they meet.

* every covering runs from the first observation to the last, each piece
  starting at the observation the one before it ended on, on made-up curves
  of every kind, and within the tolerance of all its observations;
* the small cases: two observations, three on a line, three off it;
* a kink: the break falls on the observation at the kink, both lines exact;
* a jump: a short, steep piece of its own, between the observations either
  side of it, with the rates either side unchanged;
* the circuit breaker (``loosen_short_runs``) keeps its rule and the sharing,
  at both ends of a stretch it fits again;
* the points fitted (54.40): every one in a window of 84 months or fewer, in a longer one the curve's first and each
  month's last; a curve with one figure a month or fewer the same either way;
* the quick form of the fit (54.39) gives the pieces of the plain one kept here, to the last bit, and a curve fitted
  before is not fitted again;
* the wider tolerance of a curve that swings (54.43): its swing measured the
  same from daily, weekly and monthly figures, a steady growth's and a jump's
  none; far fewer pieces on it, never more on any, none changed on a smooth
  curve or under a tolerance typed;
* drawing: each piece begins on the date the one before it ends, the
  tolerance read from the axis as drawn.

No network and no data: the curves are made up.

Usage (from the project root)::

    python tools/check_regression.py

Exit code 1 on any FAIL.
"""

from __future__ import annotations

import contextlib
import io
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]

import verify_charts  # noqa: E402,F401  (unused but first: it sets the Agg backend before pyplot is imported)

del verify_charts
import matplotlib.dates as mdates  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.backends.backend_agg import FigureCanvasAgg  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402

from ratesplot import regression  # noqa: E402
from ratesplot.config import DATE_COLUMN, MasterConversion, PlotConfig  # noqa: E402

_TOLERANCE = math.log(1.01)


def _quarters(count: int) -> np.ndarray:
    """``count`` quarterly dates, in years from the first."""
    return np.arange(count) / 4.0


def _fit(z: np.ndarray, tolerance: float = _TOLERANCE, x: np.ndarray | None = None) -> tuple[np.ndarray, np.ndarray, list[regression.Piece]]:
    x = _quarters(len(z)) if x is None else x
    weights = regression.time_weights(x)
    return x, weights, regression.fit_pieces(x, z, weights, tolerance)


def _shared(pieces: list[regression.Piece], count: int) -> bool:
    """The pieces run from the first observation to the last, each from where the one before it ended."""
    return (
        bool(pieces)
        and pieces[0].first == 0
        and pieces[-1].last == count - 1
        and all(before.last == after.first for before, after in zip(pieces, pieces[1:]))
        and all(piece.first < piece.last for piece in pieces)
    )


def _worst(x: np.ndarray, z: np.ndarray, pieces: list[regression.Piece]) -> float:
    """The largest distance of any observation from its piece's line."""
    return max(
        float(np.abs(z[piece.first : piece.last + 1] - (piece.intercept + piece.slope * x[piece.first : piece.last + 1])).max())
        for piece in pieces
    )


def _curves() -> dict[str, np.ndarray]:
    """Made-up ln(value) series, from smooth to all noise; the random ones seeded, so a run is repeatable."""
    random = np.random.default_rng(36)
    steady = 0.05 * _quarters(120)
    wander = np.cumsum(random.normal(0.012, 0.01, 200))
    return {
        "steady growth": steady,
        "steady, with a little noise": steady + random.normal(0, 0.002, 120),
        "a random walk with drift": wander,
        "seasons on a trend": 0.04 * _quarters(160) + 0.03 * np.sin(np.arange(160) * math.pi / 2),
        "all noise": random.normal(0, 0.05, 80),
        "a fall, a jump and a rise": np.concatenate([1 - 0.02 * _quarters(40), 1.6 + 0.03 * _quarters(40)]),
    }


def check_coverings(check) -> None:
    """Every covering shares its ends, within the tolerance"""
    for name, z in _curves().items():
        x, _weights, pieces = _fit(z)
        check(f"{name}: first to last, each from where the last ended", _shared(pieces, len(z)), [(p.first, p.last) for p in pieces][:8])
        worst = _worst(x, z, pieces)
        check(f"{name}: within the tolerance", worst <= _TOLERANCE + 1e-9, f"{worst:.5f} against {_TOLERANCE:.5f}, {len(pieces)} pieces")


def _plain_fit_pieces(x: np.ndarray, z: np.ndarray, w: np.ndarray, tolerance: float) -> list[tuple[int, int, float, float]]:
    """``regression.fit_pieces`` as it was written first (36.1), one numpy step after another: what the quick form must equal."""
    count = len(x)
    sums = regression._Sums(x - x[0], z - z[0], w)

    def fits(first: int, last: int) -> bool:
        slope, intercept, _ = sums.fit(first, last)
        residuals = (z[first : last + 1] - z[0]) - (intercept + slope * (x[first : last + 1] - x[0]))
        return float(np.abs(residuals).max()) <= tolerance

    reach = np.empty(count, dtype=int)
    last = 1
    for first in range(count - 1):
        last = max(last, first + 1)
        while last + 1 < count and fits(first, last + 1):
            last += 1
        reach[first] = last
    reach[count - 1] = count - 1
    best_pieces, best_error, start = np.zeros(count), np.zeros(count), np.zeros(count, dtype=int)
    for end in range(1, count):
        firsts = np.arange(int(np.searchsorted(reach, end)), end)
        pieces = best_pieces[firsts] + 1
        error = best_error[firsts] + sums.fit(firsts, end)[2]
        for choice in np.lexsort((error, pieces)):
            if fits(int(firsts[choice]), end):
                break
        best_pieces[end], best_error[end], start[end] = pieces[choice], error[choice], firsts[choice]
    runs, end = [], count - 1
    while end > 0:
        runs.append((int(start[end]), end))
        end = int(start[end])
    fitted = [regression._fitted(x, z, w, first, last) for first, last in reversed(runs)]
    return [(piece.first, piece.last, piece.slope, piece.intercept) for piece in fitted]


def check_quick_form(check) -> None:
    """The quick fit equals the plain one, to the last bit; a curve fitted before is not fitted again"""
    random = np.random.default_rng(5439)
    differ, tried = [], 0
    for case in range(120):
        count = int(random.choice([2, 3, 5, 12, 40, 150, 500]))
        gaps = [np.full(count, 1 / 12), random.choice([1, 1, 1, 1, 3], count) / 365.25, random.integers(1, 400, count) / 365.25][case % 3]
        x = np.cumsum(gaps) + random.choice([0.0, 350.0])
        z = np.cumsum(random.normal(0, random.choice([1e-4, 0.002, 0.02, 0.2]), count)) + 0.03 * x + random.choice([0.0, 28.0])
        z = np.round(z, 2) if case % 5 == 0 else z  # level stretches and equal steps: ties
        weights = regression.time_weights(x)
        for tolerance in (0.003, 0.02):
            tried += 1
            quick = [(piece.first, piece.last, piece.slope, piece.intercept) for piece in regression.fit_pieces(x, z, weights, tolerance)]
            if quick != _plain_fit_pieces(x, z, weights, tolerance):
                differ.append((case, tolerance))
    check(f"{tried} made-up curves: the same pieces, to the last bit", not differ, differ[:5])
    fitted: list[int] = []
    original = regression.fit_pieces
    regression.fit_pieces = lambda *args: fitted.append(1) or original(*args)
    try:
        regression._fits.clear()
        once = regression.fitted_segments(x, z, weights, 0.02, 100.0)
        first_time, fitted[:] = len(fitted), []
        again = regression.fitted_segments(x.copy(), z.copy(), weights.copy(), 0.02, 100.0)
        nothing_fitted = not fitted
        z[-1] += 1e-9
        regression.fitted_segments(x, z, weights, 0.02, 100.0)
    finally:
        regression.fit_pieces = original
    check("the same figures again: the pieces kept", first_time >= 1 and nothing_fitted and again == once, (first_time, nothing_fitted))
    check("... a figure changed by the least: fitted again", bool(fitted))


def check_small(check) -> None:
    """The small cases: two observations, three on a line, three off it"""
    check("one observation: no piece", regression.fit_pieces(np.array([0.0]), np.array([1.0]), np.array([1.0]), _TOLERANCE) == [])
    _x, _w, pieces = _fit(np.array([1.0, 1.3]))
    check("two: one piece, exact", [(p.first, p.last) for p in pieces] == [(0, 1)], pieces)
    _x, _w, pieces = _fit(np.array([1.0, 1.1, 1.2]))
    check("three on a line: one piece", [(p.first, p.last) for p in pieces] == [(0, 2)], pieces)
    _x, _w, pieces = _fit(np.array([1.0, 1.5, 1.0]))
    check(
        "three off a line: two pieces meeting at the middle, none allowed beyond the tolerance",
        [(p.first, p.last) for p in pieces] == [(0, 1), (1, 2)],
        pieces,
    )


def check_kink(check) -> None:
    """A kink: the break falls on the observation at the kink"""
    kink = 30
    z = np.concatenate([0.08 * _quarters(kink + 1), 0.08 * kink / 4 + 0.01 * _quarters(50)[1:]])
    x, _weights, pieces = _fit(z)
    check("two pieces, meeting at the kink", [(p.first, p.last) for p in pieces] == [(0, kink), (kink, len(z) - 1)], [(p.first, p.last) for p in pieces])
    check("the first line's slope exact", math.isclose(pieces[0].slope, 0.08, abs_tol=1e-9), pieces[0].slope)
    check("the second line's slope exact", math.isclose(pieces[-1].slope, 0.01, abs_tol=1e-9), pieces[-1].slope)
    check("both lines exact at the kink", _worst(x, z, pieces) < 1e-9, _worst(x, z, pieces))


def check_jump(check) -> None:
    """A jump: a short, steep piece of its own"""
    before, after = 20, 30
    z = np.concatenate([0.04 * _quarters(before), 0.5 + 0.04 * _quarters(before + after)[before:]])
    _x, _weights, pieces = _fit(z)
    runs = [(p.first, p.last) for p in pieces]
    check("three pieces, the middle one across the jump", runs == [(0, before - 1), (before - 1, before), (before, len(z) - 1)], runs)
    check("the rates either side are the curve's own", all(math.isclose(p.slope, 0.04, abs_tol=1e-9) for p in (pieces[0], pieces[-1])), [p.slope for p in pieces])
    check("the piece across the jump is the steepest", pieces[1].slope == max(p.slope for p in pieces), [p.slope for p in pieces])


def check_circuit_breaker(check) -> None:
    """The circuit breaker: its rule kept, and the sharing, at both ends of a stretch"""
    # A long steady stretch, monthly seasons that cut into short pieces, another steady stretch.
    months = 12 * 30
    x = np.arange(months) / 12.0
    z = 0.03 * x
    seasons = (x >= 10) & (x < 20)
    z = z + np.where(seasons, 0.03 * np.sin(np.arange(months) * math.pi / 3), 0.0)
    weights = regression.time_weights(x)
    tolerance = math.log(1.012)
    tight = regression.fit_pieces(x, z, weights, tolerance)
    min_days = regression._MIN_PIECE_DAYS
    days = np.rint(x * regression._DAYS_PER_YEAR)
    short = [days[p.last] - days[p.first] < min_days for p in tight]
    longest = run = 0
    for flag in short:
        run = run + 1 if flag else 0
        longest = max(longest, run)
    check("the seasons cut the curve into a run of short pieces", longest >= regression._SHORT_RUN, longest)
    pieces, loosened = regression.loosen_short_runs(x, z, weights, tight, tolerance, min_days)
    check("the stretch is loosened", len(loosened) == 1, loosened)
    check("fewer pieces", len(pieces) < len(tight), (len(tight), len(pieces)))
    check("the pieces still share their ends, into and out of the stretch", _shared(pieces, months), [(p.first, p.last) for p in pieces][:8])
    if loosened:
        stretch = loosened[0]
        check("within three times the tolerance", tolerance < stretch.tolerance <= regression._MAX_LOOSENING * tolerance, stretch)
        check("the stretch starts where the piece before it ended", any(p.last == stretch.first for p in pieces), stretch)
        check("and ends where the piece after it starts", any(p.first == stretch.last for p in pieces), stretch)


def check_points(check) -> None:
    """The points fitted: every one up to 84 months, over that the curve's first and each month's last (54.40)"""
    def curve(dates) -> pd.DataFrame:
        """A new value on every one of ``dates``, after the row carried to the window's start, which is no observation."""
        return pd.DataFrame({DATE_COLUMN: [dates[0] - pd.Timedelta(days=1), *dates], "curve": 100.0 + np.arange(len(dates) + 1)})

    def points(frame: pd.DataFrame, start: str, end: str, projected=None, **settings) -> pd.DatetimeIndex:
        return regression.observations(frame, "curve", PlotConfig(start=pd.Timestamp(start), end=pd.Timestamp(end), **settings), projected).index

    daily = curve(pd.date_range("2005-01-01", "2026-12-31", freq="D"))
    exactly = points(daily, "2019-09-15", "2026-09-15")
    check("exactly 84 months: every day", exactly.equals(pd.date_range("2019-09-15", "2026-09-15", freq="D")), len(exactly))
    monthly = pd.DatetimeIndex([pd.Timestamp("2019-09-15"), *pd.date_range("2019-09-30", "2026-08-31", freq="ME"), pd.Timestamp("2026-09-16")])
    over = points(daily, "2019-09-15", "2026-09-16")
    check("a day more: the first day, each month's last and the last day", over.equals(monthly), (len(over), len(monthly)))
    leap = [len(points(daily, "2012-02-29", end)) for end in ("2019-02-28", "2019-03-01")]
    check("from a 29 February, its month's last day: 84 months end on a 28th", leap == [2557, 86], leap)
    rates = MasterConversion("USD", "CAD", 0.7, pd.Timestamp("2026-09-15"), "a source", by_date=pd.Series([0.7], index=[pd.Timestamp("2019-01-01")]))
    for name, end, alone in (("84 months", "2026-09-15", exactly), ("a day more", "2026-09-16", over)):
        converted = points(daily, "2019-09-15", end, master_conversion=rates)
        check(f"at each date's exchange rate, {name}: the same points", converted.equals(alone), len(converted))
    for name, freq in (("monthly", "ME"), ("quarterly", "QE"), ("yearly", "YE")):
        frame = curve(pd.date_range("2005-01-31", "2026-12-31", freq=freq))
        short, long = points(frame, "2019-09-15", "2026-09-15"), points(frame, "2019-09-15", "2026-09-16")
        check(f"a {name} curve: all its figures either side of 84 months", len(short) >= 6 and short.equals(long), (len(short), len(long)))
    three_years = curve(pd.date_range("2020-01-10", "2022-12-31", freq="D"))
    found = points(three_years, "2010-01-01", "2026-09-15")
    check("three years of daily figures in a long window: monthly, by the window, from the curve's own first day",
          found.equals(pd.DatetimeIndex([pd.Timestamp("2020-01-10"), *pd.date_range("2020-01-31", "2022-12-31", freq="ME")])), (len(found), found[:2]))
    check("22 years of daily figures in a window of three: every day", len(points(daily, "2020-01-01", "2022-12-31")) == 1096)
    found = points(daily, "2010-01-01", "2026-09-15", projected=pd.Timestamp("2026-06-10"))
    check("a projection left out: the last point is the last figure's day", found[-1] == pd.Timestamp("2026-06-10") and found[-2] == pd.Timestamp("2026-05-31"), found[-2:])


def check_swing(check) -> None:
    """The default tolerance of a curve that swings: its own, wider (54.43)"""
    def walk(seed: int, dates: pd.DatetimeIndex, swing: float = 0.10) -> np.ndarray:
        """ln(value) on ``dates``: independent steps that spread by ``swing`` in a year, as an exchange rate's nearly do."""
        years = np.diff((dates - dates[0]).days) / regression._DAYS_PER_YEAR
        return np.concatenate([[0.0], np.cumsum(np.random.default_rng(seed).normal(0, swing * np.sqrt(years)))])

    def years(dates: pd.DatetimeIndex) -> np.ndarray:
        return ((dates - dates[0]) / pd.Timedelta(days=1)).to_numpy(dtype=float) / regression._DAYS_PER_YEAR

    def drawn(dates: pd.DatetimeIndex, z: np.ndarray, **settings) -> tuple[int, str]:
        """The pieces drawn for one curve on an axis e^2.6 high (the yen chart's), and what the message log says."""
        macro = pd.DataFrame({DATE_COLUMN: [dates[0] - pd.Timedelta(days=1), *dates], "curve": 100 * np.exp(np.concatenate([[z[0] - 0.01], z]))})
        figure = Figure(figsize=(8, 6), dpi=100)
        FigureCanvasAgg(figure)
        ax = figure.add_subplot()
        ax.set_yscale("log")
        (line,) = ax.plot(macro[DATE_COLUMN], macro["curve"], label="A curve", color="C3")
        middle = 100 * math.exp(float(z.min() + z.max()) / 2)
        ax.set_ylim(middle * math.exp(-1.3), middle * math.exp(1.3))
        config = PlotConfig(start=dates[0] - pd.Timedelta(days=1), end=dates[-1], **settings)
        log = io.StringIO()
        with contextlib.redirect_stdout(log):
            labels = regression.add_regression_segments(ax, macro, [(line, "curve")], {}, config)
        return len(labels), log.getvalue()

    long = {name: pd.date_range("1971-01-31", "2026-08-31", freq=freq) for name, freq in (("monthly", "ME"), ("weekly", "W"), ("daily", "D"))}
    found = {name: regression.typical_swing(years(dates), walk(7, dates)) for name, dates in long.items()}
    check("a swing of 10 % a year read as that from daily, weekly and monthly figures", all(abs(swing - 0.10) < 0.012 for swing in found.values()), found)
    months = long["monthly"]
    x = years(months)
    steady, slowing = 0.05 * x, 0.08 * x - 0.0005 * x * x
    check("a steady growth, and one that slows year by year: next to none", max(regression.typical_swing(x, z) for z in (steady, slowing)) < 1e-3)
    jump = steady + 0.3 * (x > 30) - 0.2 * (x > 45)
    check("two jumps in 56 years: next to none", regression.typical_swing(x, jump) < 1e-3, regression.typical_swing(x, jump))
    check("two observations: none", regression.typical_swing(x[:2], steady[:2]) == 0.0)
    check("a quarter of the years, half the tolerance", abs(regression.swing_tolerance(x / 4, walk(7, months) / 2) / regression.swing_tolerance(x, walk(7, months)) - 0.5) < 1e-9)

    counts = {}
    for seed in range(6):
        z = walk(seed, months)
        counts[seed] = (drawn(months, z, regression_tolerance=0.3)[0], drawn(months, z)[0])
    check("six made-up exchange rates: a quarter of the pieces or fewer", all(new * 4 <= old for old, new in counts.values()), counts)
    check("and at least four each", all(new >= 4 for _old, new in counts.values()), counts)
    pieces, log = drawn(months, walk(0, months))
    check("the message log says so, once, with both counts", log.count("widened to") == 1 and f"{pieces} pieces, not {counts[0][0]}" in log, log)
    typed = drawn(months, walk(0, months), regression_tolerance=0.3)
    check("a tolerance typed is used as it is", typed[0] > 40 and "widened" not in typed[1], typed)
    for name, z in (("steady", steady), ("slowing", slowing), ("with two jumps", jump)):
        old, new = drawn(months, z, regression_tolerance=0.3), drawn(months, z)
        check(f"a {name} curve: as at 0.3 %", old == new and "widened" not in new[1], (old, new))
    # A wider tolerance can give more pieces, the loosening of short ones then not stepping in: such a one is not taken.
    more = []
    for seed in range(20):
        dates = pd.date_range("1990-03-31", "2026-06-30", freq="QE")
        z = 0.05 * years(dates) + walk(seed, dates, 0.02)
        more.append((drawn(dates, z, regression_tolerance=0.3)[0], drawn(dates, z)[0]))
    check("twenty curves that swing a little: never more pieces", all(new <= old for old, new in more), more)


def check_drawing(check) -> None:
    """Drawing: each piece begins on the date the one before it ends"""
    dates = pd.date_range("2000-03-31", periods=100, freq="QE")
    values = np.concatenate([np.exp(0.08 * _quarters(50)), np.exp(0.08 * 49 / 4) * np.exp(-0.02 * _quarters(50))])
    # The first row is the value carried to the window's start, not an observation (``regression.observations``).
    macro = pd.DataFrame({DATE_COLUMN: [pd.Timestamp("2000-01-01"), *dates], "curve": [values[0] * 0.99, *values]})
    figure = Figure(figsize=(8, 6), dpi=100)
    FigureCanvasAgg(figure)
    ax = figure.add_subplot()
    ax.set_yscale("log")
    (line,) = ax.plot(dates, values, label="A curve", color="C3")
    ax.set_ylim(0.5, 100)
    config = PlotConfig(start=pd.Timestamp("2000-01-01"), end=pd.Timestamp("2025-01-01"))
    labels = regression.add_regression_segments(ax, macro, [(line, "curve")], {}, config)
    drawn = [np.asarray(label.piece.get_xydata(), dtype=float) for label in labels]
    check("more than one piece", len(drawn) >= 2, len(drawn))
    check("each begins on the date the one before it ends", all(a[1, 0] == b[0, 0] for a, b in zip(drawn, drawn[1:])), drawn)
    check("the first from the first observation", drawn and mdates.num2date(drawn[0][0, 0]).date() == dates[0].date(), drawn[:1])
    check("the last to the last observation", drawn and mdates.num2date(drawn[-1][1, 0]).date() == dates[-1].date(), drawn[-1:])


def check_labels(check) -> None:
    """The labels: a yearly rate, or over a month or less the piece's own rise (54.28, 54.42)"""
    minus = "\N{MINUS SIGN}"
    for slope, days, text in (
        (0.30, 366, "+35.0%/yr"),  # a year or more: compounded
        (0.30, 365, "+35.0%/yr"),
        (0.30, 364, "+30.0%/yr"),  # shorter: the slope
        (-0.30, 36, f"{minus}30.0%/yr"),  # the shortest with a yearly rate
        (-0.30, 35, f"{minus}2.8%"),  # a month between two last business days: e^(-0.30 * 35 / 365.25) - 1
        (-2.546, 31, f"{minus}19.4%"),  # Germany's debt per person, 1991-11-30 to 12-31, once -254.6%/yr
        (0.852, 28, "+6.7%"),  # two monthly figures, February's
        (0.852, 27, "+6.5%"),  # e^(0.852 * 27 / 365.25) - 1
        (0.852, 11, "+2.6%"),  # the euro's 11 days in 2026
        (-0.852, 11, f"{minus}2.5%"),
        (0.01, 1, "0.0%"),
        (0.0, 40, "0.0%/yr"),
        (0.0, 31, "0.0%"),
    ):
        check(f"a slope of {slope} over {days} days: {text}", regression.rate_text(slope, days) == text, regression.rate_text(slope, days))
    # Daily figures: level, 11 days' climb of 2.6 %, level.
    dates = pd.date_range("2026-01-01", periods=200, freq="D")
    z = np.concatenate([np.zeros(90), np.linspace(0.0, math.log(1.026), 12), np.full(98, math.log(1.026))]) + 1e-6 * np.arange(200)
    config = PlotConfig(start=dates[0], end=dates[-1])
    for name, values, own in (("a jump of 11 days", np.exp(z), True), ("a year's steady climb", np.exp(0.3 * np.arange(200) / 365.25), False)):
        figure = Figure(figsize=(8, 6), dpi=100)
        FigureCanvasAgg(figure)
        ax = figure.add_subplot()
        ax.set_yscale("log")
        (line,) = ax.plot(dates, values, color="C3")
        ax.set_ylim(0.9, 1.2)
        macro = pd.DataFrame({DATE_COLUMN: dates, "curve": values})
        labels = regression.add_regression_segments(ax, macro, [(line, "curve")], {}, config)
        short = [label.text for label in labels if label.own_rise]
        check(f"{name}: {'a piece labelled with its own rise' if own else 'yearly rates alone'}",
              bool(short) == own and all(label.text.endswith("%/yr") != label.own_rise for label in labels), [label.text for label in labels])
        words = regression.legend_entry(config, labels).get_label()
        check(f"{name}: the legend says so" if own else f"{name}: the legend as before",
              words == (regression.LEGEND_LABEL_OWN_RISE if own else regression.LEGEND_LABEL), words)
    # Over 84 months, where a curve's points are a month apart: a fall of a fifth in one day.
    dates = pd.date_range("2000-01-01", "2010-12-31", freq="D")
    values = np.exp(0.05 * np.arange(len(dates)) / 365.25) * np.where(dates < "2006-05-17", 1.0, 0.8)
    figure = Figure(figsize=(8, 6), dpi=100)
    FigureCanvasAgg(figure)
    ax = figure.add_subplot()
    ax.set_yscale("log")
    (line,) = ax.plot(dates, values, color="C3")
    ax.set_ylim(0.5, 2)
    config = PlotConfig(start=dates[0], end=dates[-1])
    labels = regression.add_regression_segments(ax, pd.DataFrame({DATE_COLUMN: dates, "curve": values}), [(line, "curve")], {}, config)
    check("a day's fall of a fifth between two months' ends: its own fall, the rest at 5.1 % a year",
          [label.text for label in labels] == ["+5.1%/yr", f"{minus}19.7%", "+5.1%/yr"], [label.text for label in labels])


def main() -> int:
    results: list[bool] = []

    def check(label: str, condition: bool, detail: object = "") -> None:
        results.append(bool(condition))
        shown = f"  [{detail}]" if not condition and detail != "" else ""
        print(f"{'ok  ' if condition else 'FAIL'} {label}{shown}", flush=True)

    for group in (check_coverings, check_quick_form, check_small, check_kink, check_jump, check_circuit_breaker, check_points, check_swing, check_drawing, check_labels):
        print(f"-- {group.__doc__.splitlines()[0]}")
        try:
            group(check)
        except Exception as exc:  # the group stops; its failure is counted and shown
            check(f"{group.__name__} ran to its end", False, f"{type(exc).__name__}: {exc}")
    print(f"[regression] {sum(results)} of {len(results)} checks passed")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
