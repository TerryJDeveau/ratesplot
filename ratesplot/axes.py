"""Matplotlib axis configuration: scales, tick locators, formatters and limits."""

from __future__ import annotations

import bisect
import functools
import math
import re
import warnings
from decimal import Decimal
from typing import Callable, Iterable, NamedTuple, Sequence

import matplotlib as mpl
import matplotlib.dates as mdates
import matplotlib.scale as mscale
import matplotlib.ticker as ticker
import numpy as np
import pandas as pd
from pandas.errors import OutOfBoundsDatetime
from matplotlib.axes import Axes
from matplotlib.lines import Line2D

from .config import (
    AXIS_LABEL_PAD_PT,
    DATE_PAD_FRACTION,
    DEFAULT_YIELD_YLIM,

    MACRO_MIN_PAD_DECADES,
    MACRO_PAD_FRACTION,
    MIN_DATE_PAD_DAYS,

    YIELD_AXIS_LABEL,
    YIELD_BOTTOM_PAD_FRACTION,
    YIELD_MIN_BOTTOM_PAD,
    YIELD_MIN_TOP_PAD,
    YIELD_TOP_PAD_FRACTION,
    CountryMetadata,
    PlotConfig,
    nation_by_key,
    COMMODITY_WORDS,
    SYMBOLS_AFTER,
)

# Largest-first so the first matching scale wins; the last, no suffix, below a thousand.
_CURRENCY_SCALES = ((1e12, "T"), (1e9, "B"), (1e6, "M"), (1e3, "K"), (1.0, ""))


# A commodity's name, where a text drawn on a chart names one.
_COMMODITY_NAMED = re.compile(rf"\b({COMMODITY_WORDS})\b")


def in_italics(text: str, *, bold: bool = False) -> str:
    """``text`` as a chart draws it: a commodity's name in italics (decision 243; Terry, 2026-12-22: "I also want them built that way in the app text labels"), the rest as it is.

    Every label is plain text in the program, in its log and in what it
    exports; a title, an axis label or a legend's entry passes here as it is
    drawn. matplotlib mixes styles within a text only through its mathtext,
    in which any other "$" is escaped. ``bold`` for a title.
    """
    if not _COMMODITY_NAMED.search(text):
        return text
    style = "mathbfit" if bold else "mathit"
    return _COMMODITY_NAMED.sub(lambda found: rf"$\{style}{{{found.group(1)}}}$".replace(" ", r"\ "), text.replace("$", r"\$"))


def as_plain(text: str) -> str:
    """A text ``in_italics`` made, as it was: for what reads a chart's texts back (Export chart's title)."""
    if "$\\math" not in text:
        return text
    return re.sub(r"\$\\math(?:it|bfit)\{((?:\w|\\ |\.)+)\}\$", lambda found: found.group(1).replace("\\ ", " "), text).replace(r"\$", "$")


def format_currency(value: float, prefix: str = "$") -> str:
    """Format a dollar amount compactly with a T/B/M/K suffix.

    Up to three significant figures are shown and trailing zeros dropped, so
    ``2e9 -> "$2B"``, ``1.5e12 -> "$1.5T"``, ``1.6e10 -> "$16B"``.

    Never in exponent form (8.18), which ``.3g`` alone writes at either end: a
    figure that rounds to 1,000 of its unit is 1 of the next (999.6e3 ->
    ``"$1M"``, not ``"$1e+03K"``), and from 1,000T up whole trillions,
    comma-grouped (``"$1,250T"``); a figure below 0.0001 is written in plain
    decimals to three figures (1.04e-6 -> ``"$0.00000104"``, not
    ``"$1.04e-06"``: a day's change of a debt per person in 1867). Below zero,
    its size with a hyphen first (``"-$5B"``).
    """
    if prefix in SYMBOLS_AFTER:  # a troy ounce's stands after the amount: "10.7B oz" (54.14)
        return f"{format_currency(value, '')} {prefix}"
    if value < 0:
        return "-" + format_currency(-value, prefix)
    index = next((i for i, (scale, _suffix) in enumerate(_CURRENCY_SCALES) if value >= scale), len(_CURRENCY_SCALES) - 1)
    scale, suffix = _CURRENCY_SCALES[index]
    size = value / scale
    text = f"{size:.3g}"
    if "e" in text:
        if size >= 1.0:  # rounded up to 1,000 of its unit
            if index == 0:
                return f"{prefix}{size:,.0f}{suffix}"
            return f"{prefix}1{_CURRENCY_SCALES[index - 1][1]}"
        text = _plain_decimals(size)
    return f"{prefix}{text}{suffix}"


def _plain_decimals(size: float) -> str:
    """A figure below 0.0001 to three significant figures in plain decimals, trailing zeros dropped: 1.04e-06 to ``"0.00000104"``."""
    places = 2 - math.floor(math.log10(size))
    return f"{size:.{places}f}".rstrip("0").rstrip(".")


def format_percent(value: float) -> str:
    """Format a percentage with up to three significant figures: ``0.25%``, ``1.5%``, ``120%``.

    From 1000 up, whole numbers with thousands separators (``.3g`` would
    switch to scientific notation there), and from a figure that rounds to
    1000 (999.6 -> ``1,000%``, 8.18); below 0.0001 in plain decimals to three
    figures (``0.0000123%``), never in exponent form.
    """
    text = f"{value:.3g}"
    if "e" not in text:
        return text + "%"
    if abs(value) >= 1.0:
        return f"{value:,.0f}%"
    return ("-" if value < 0 else "") + _plain_decimals(abs(value)) + "%"


def format_spread(value: float) -> str:
    """Format a yield spread in basis points, signed, to a tenth: 0.36 -> ``+36 pts``, 0.365 -> ``+36.5 pts``.

    A spread is drawn in percent on the yield axis, but quoted, as the market
    quotes one, in hundredths of a percentage point (Terry, 2026-10-06: a
    spread of 0.36 % is 36 pts, not 0.36). To one decimal of a point, the
    decimal dropped when it is 0 (Terry, 2026-10-15, batch 17.1): spreads
    between two-decimal official yields stay whole, while one with an intraday
    quote (three decimals) or a UK gilt (four) shows its tenth. Counted in
    whole tenths, so float noise (0.36 * 1000 = 360.00000000000006) cannot
    show, and a spread that rounds to nothing reads ``+0 pts``. One point
    either way is ``+1 pt``.
    """
    tenths = int(round(value * 1000))
    number = f"{tenths // 10:+d}" if tenths % 10 == 0 else f"{tenths / 10:+.1f}"
    return f"{number} {'pt' if abs(tenths) == 10 else 'pts'}"


def format_yield(value: float) -> str:
    """Format a yield or rate in percent to three decimals, a third that is 0 dropped: ``4.12%``, ``3.263%``.

    Terry, 2026-10-15 (batch 17.1): "since eighths are still common". The
    official yields, policy and mortgage rates of Canada and the U.S. are
    published to two decimals and read as before (3.70 stays ``3.70%``); an
    intraday quote (CNBC's three decimals, added to the official close by
    --cur) and the Bank of England's gilt yields (four) show a third.
    """
    text = f"{value:.3f}"
    return (text[:-1] if text.endswith("0") else text) + "%"


def format_index(value: float) -> str:
    """Format a consumer price index to one decimal, as the statistics offices publish it: ``123.4``, ``1,023.4`` (batch 13.4).

    FRED gives the U.S. index to three decimals; the others are published
    to one, which is what the end label and the hover read-out write.
    """
    return f"{value:,.1f}"


def format_index_tick(value: float) -> str:
    """An index or exchange rate axis's tick label: the value as written, ``100``, ``112.5``, ``1,000`` (batch 13.4), ``1,000,000``, never in exponent form.

    Python's "g" turns to an exponent from a million up and below 0.0001:
    gold in yen reached "1e+06" in 2026 (found 2026-12-25). There the same six
    significant figures are written out.
    """
    text = f"{value:,g}"
    return f"{Decimal(f'{value:g}'):,f}" if "e" in text else text


def format_population(value: float) -> str:
    """Format a count of persons as the amounts are written, without a currency: ``41.6M``, ``343M``, ``900K`` (batch 13.5)."""
    return format_currency(value, prefix="")


def format_a_share(value: float, prefix: str = "$") -> str:
    """Format what a share costs, earns or takes in (14.1): to the cent from 1 up, ``$186.43``, ``$1,120.71``, below it to three significant figures, ``$0.0441``; a loss with a hyphen first, ``-$1.10``."""
    if prefix in SYMBOLS_AFTER:
        return f"{format_a_share(value, '')} {prefix}"
    if value < 0:
        return "-" + format_a_share(-value, prefix)
    return f"{prefix}{value:,.2f}" if value >= 0.995 else format_currency(value, prefix)


def format_fx(value: float) -> str:
    """Format an exchange rate to five significant figures, as FRED gives the Federal Reserve's: ``1.3612``, ``0.73465``, ``157.23`` (batch 14.2)."""
    if not math.isfinite(value) or value <= 0:
        return f"{value:g}"
    decimals = max(0, 4 - math.floor(math.log10(value)))
    return f"{value:.{decimals}f}"


def format_inflation(value: float) -> str:
    """Format a 12-month rise in prices in percent to one decimal, as the statistics offices publish it: ``3.7%``, ``-0.4%``.

    Batch 13.1. The U.S.' and Canada's rises are computed from their index,
    as the offices compute theirs, so to a tenth they are the published rate;
    the UK's is the ONS's own, published to a tenth. A rise that rounds to
    zero is ``0.0%``, never ``-0.0%``.
    """
    text = f"{value:.1f}"
    return ("0.0" if text == "-0.0" else text) + "%"


# The scale of an axis of multiples (54.41), as ``Axes.set_yscale`` names it.
MULTIPLE_SCALE = "multiple"
# A change of this many per cent is a multiple of nothing: the end a logarithmic axis of multiples never reaches.
NOTHING_LEFT = -100.0


def as_multiple(percent):
    """A change or a difference in per cent as the multiple it makes: 0 to 1, 100 to 2, -90 to 0.1 (a number or an array)."""
    return 1.0 + percent / 100.0


def as_percent(multiple):
    """A multiple as the change in per cent that makes it (``as_multiple``'s inverse)."""
    return (multiple - 1.0) * 100.0


def format_multiple(percent: float) -> str:
    """A change in per cent as its multiple, to three significant figures and a suffix as the amounts are written: ``0.1x`` for -90, ``1x`` for 0, ``8.1x``, ``1Kx``, ``1Mx`` (54.41)."""
    return format_currency(as_multiple(percent), prefix="") + "x"


class _MultipleScale(mscale.FuncScale):
    """The logarithm of the multiple a change in per cent makes (54.41): the curves keep their per cent, and only where they are drawn is logarithmic.

    So Export chart, the read-out and the checks go on reading per cent. At
    -100 % and below nothing is drawn: no curve that comes so far is given
    such an axis (``changes.wants_multiples``).
    """

    name = MULTIPLE_SCALE

    def __init__(self, axis) -> None:
        super().__init__(axis, functions=(self._drawn_at, self._value_at))

    @staticmethod
    def _drawn_at(percent):
        multiple = as_multiple(np.asarray(percent, dtype=float))
        with np.errstate(invalid="ignore", divide="ignore"):
            return np.log10(np.where(multiple > 0, multiple, np.nan))

    @staticmethod
    def _value_at(drawn):
        return as_percent(10.0 ** np.asarray(drawn, dtype=float))

    def limit_range_for_scale(self, vmin, vmax, minpos):
        least = as_percent(1e-12)
        return max(vmin, least), max(vmax, least)


mscale.register_scale(_MultipleScale)


class LogNiceLocator(ticker.Locator):
    """Log-axis tick positions chosen for even *visual* spacing at "nice" values.

    Uniform coefficient sets do not work on a log axis: the 1→2 gap is six
    times the 8→9 gap, so any set dense enough to fill the former crowds the
    latter. Instead ticks are chosen greedily per gap:

    1. every power of ten in view is a tick;
    2. integer coefficients are added in the order 2, 5, 3, 7, 4, 6, 8, 9,
       each only if it stays at least ``_MIN_SPACING`` label heights from the
       ticks already accepted;
    3. finer coefficients (steps of 0.5, then 0.2, 0.1, 0.05, 0.02, 0.01) are
       added only where they fill a void, again respecting the minimum
       spacing. A void is a stretch of axis more than ``_MAX_GAP / 2`` label
       heights from any label: between two labels that means a gap of
       ``_MAX_GAP``, but beyond the outermost label it means an end gap of
       only half that, since there the end of the axis is the far point.

    So a five-decade span gets 1/2/5 per decade; a two-decade span gains
    3, 4, 7 and 1.5; a span of half a decade gains 1.2, 1.5, 2.5 … and a
    very narrow span gets two-significant-figure values such as 1.4, 1.6.
    The end rule is what labels a percent axis above 100 % (-r): the next
    integer, 200 %, is usually out of view, and the 6-8 label heights left
    above 100 % used to stay bare until 150 % was allowed there.
    """

    _INTEGER_ORDER = (2, 5, 3, 7, 4, 6, 8, 9)
    _REFINEMENT_STEPS = (0.5, 0.2, 0.1, 0.05, 0.02, 0.01)
    # Spacing thresholds in multiples of the tick-label height.
    _MIN_SPACING = 2.5
    _MAX_GAP = 8.0
    # A fractional (void-filling) tick keeps at least this far from either end of the axis.
    _EDGE_CLEARANCE = 1.0

    def __init__(self, label_fontsize: float) -> None:
        super().__init__()
        self.label_fontsize = label_fontsize

    def __call__(self) -> list[float]:
        return self.tick_values(*self.axis.get_view_interval())

    def _axis_length_px(self) -> float:
        bbox = self.axis.axes.get_window_extent()
        return bbox.height if self.axis.axis_name == "y" else bbox.width

    def tick_values(self, vmin: float, vmax: float) -> list[float]:
        if not (vmin > 0 and vmax > vmin):
            return []
        label_px = self.label_fontsize * self.axis.get_figure().dpi / 72.0
        # float(): a numpy scalar converts exactly, so the ticks are the same
        # values, and the cache sees one key for equal inputs of either type.
        return list(self._nice_ticks(float(vmin), float(vmax), self._axis_length_px(), label_px))

    # Matplotlib asks for the ticks 57 times per default chart (drawing, layout,
    # the legend's and end labels' measurements) with only 2 distinct inputs,
    # and the refinement pass below tries 1,600-4,100 candidates each time:
    # 34-46 % of a drawing's time when profiled (2026-09-30). The answer depends
    # only on these four numbers and the class constants, so it is computed once
    # per distinct input; both default charts then draw in 2.2 s instead of
    # 3.35 s. The cache is shared by every chart and thread (lru_cache is
    # thread-safe) and bounded, for the long-running web server; an entry is a
    # handful of floats.
    @classmethod
    @functools.lru_cache(maxsize=4096)
    def _nice_ticks(cls, vmin: float, vmax: float, axis_px: float, label_px: float) -> tuple[float, ...]:
        """The ticks for a view of ``vmin``–``vmax`` on an axis ``axis_px`` long, labels ``label_px`` high."""
        px_per_decade = axis_px / math.log10(vmax / vmin)
        min_spacing = cls._MIN_SPACING * label_px
        max_gap = cls._MAX_GAP * label_px
        edge_clearance = cls._EDGE_CLEARANCE * label_px
        exponents = range(math.floor(math.log10(vmin)), math.ceil(math.log10(vmax)) + 1)

        def in_view(values: Iterable[float]) -> list[float]:
            return sorted(v for v in values if vmin <= v <= vmax)

        def px_between(a: float, b: float) -> float:
            return abs(math.log10(b) - math.log10(a)) * px_per_decade

        accepted = in_view(10.0**e for e in exponents)

        def try_add(value: float, *, require_wide_gap: bool) -> None:
            index = bisect.bisect_left(accepted, value)
            below = accepted[index - 1] if index > 0 else None
            above = accepted[index] if index < len(accepted) else None
            if below is not None and px_between(below, value) < min_spacing:
                return
            if above is not None and px_between(value, above) < min_spacing:
                return
            if require_wide_gap:
                # Fractional labels only fill voids. The gap they split runs to
                # the view edge when there is no accepted tick on that side;
                # such an end gap is a void at half the width (see docstring).
                gap = px_between(below if below is not None else vmin, above if above is not None else vmax)
                is_end_gap = below is None or above is None
                if gap < (max_gap / 2 if is_end_gap else max_gap):
                    return
                # Nor on the frame itself: a label there half overhangs the end
                # of the axis and marks nothing the frame does not.
                if min(px_between(vmin, value), px_between(value, vmax)) < edge_clearance:
                    return
            accepted.insert(index, value)

        for coefficient in cls._INTEGER_ORDER:
            for value in in_view(coefficient * 10.0**e for e in exponents):
                try_add(value, require_wide_gap=False)

        for step in cls._REFINEMENT_STEPS:
            # Coefficients are built from integers (hundredths) to avoid float drift.
            hundredths = range(100, 1000, round(step * 100))
            candidates = in_view(c * 10.0 ** (e - 2) for e in exponents for c in hundredths)
            for value in candidates:
                if not any(math.isclose(value, a, rel_tol=1e-9) for a in accepted):
                    try_add(value, require_wide_gap=True)

        return tuple(accepted)


class _ComplementLogLocator(ticker.LogLocator):
    """Integer-coefficient log ticks that are not already major ticks (for the minor grid)."""

    def __init__(self, major: ticker.Locator) -> None:
        super().__init__(base=10, subs=tuple(range(2, 10)), numticks=20)
        self._major = major

    def tick_values(self, vmin: float, vmax: float) -> list[float]:
        majors = self._major.tick_values(vmin, vmax)
        return [
            v for v in super().tick_values(vmin, vmax)
            if not any(math.isclose(v, m, rel_tol=1e-9) for m in majors)
        ]


class _InMultiples(ticker.Locator):
    """A log axis's locator on an axis of multiples (``_MultipleScale``): its ticks chosen among the multiples, given in per cent."""

    def __init__(self, log_locator: ticker.Locator) -> None:
        super().__init__()
        self._log_locator = log_locator

    def set_axis(self, axis) -> None:
        super().set_axis(axis)
        self._log_locator.set_axis(axis)

    def __call__(self) -> list[float]:
        return self.tick_values(*self.axis.get_view_interval())

    def tick_values(self, vmin: float, vmax: float) -> list[float]:
        return [as_percent(multiple) for multiple in self._log_locator.tick_values(as_multiple(vmin), as_multiple(vmax))]


def _axis_type(config: PlotConfig) -> tuple[float, float, float]:
    """The type of an axis's title and of its ticks, and the gap between them, in points: the settings' sizes (batch 55) by ``PlotConfig.font_scale``."""
    scale = config.font_scale
    return config.setting("axis-size") * scale, config.setting("tick-size") * scale, AXIS_LABEL_PAD_PT * scale


def configure_yield_axis(ax: Axes, config: PlotConfig, *, label: str = YIELD_AXIS_LABEL) -> None:
    """Configure a linear percentage axis used for bond yields.

    The label, its pad and the tick labels are as large as ``config`` has
    them (``_axis_type``).

    Tick steps are restricted to 1, 2, 5 × 10ⁿ. Every such step is either a
    whole number or an exact divisor of 1, so whenever the visible range
    contains a whole-number yield that value is a labelled tick. (Matplotlib's
    default step set also allows 1.5, 2.5, 3, 4, 6 and 8, which produce ticks
    like 0.6, 1.2, 1.8 … that skip the integers.)
    """
    label_fs, tick_fs, pad = _axis_type(config)
    ax.set_ylabel(in_italics(label), fontsize=label_fs, labelpad=pad)
    ax.set_yscale("linear")
    ax.yaxis.set_major_locator(ticker.MaxNLocator(nbins=12, steps=[1, 2, 5, 10], prune=None))
    ax.yaxis.set_minor_locator(ticker.AutoMinorLocator(2))
    ax.yaxis.set_major_formatter(ticker.ScalarFormatter())
    ax.tick_params(axis="y", which="both", labelsize=tick_fs)


def configure_macro_axis(ax: Axes, metadata: CountryMetadata, config: PlotConfig) -> None:
    """Configure the log-scaled axis used for the macroeconomic series.

    It carries dollars, or with ``-r`` percentages of GDP; either way the
    values span decades, so the same log scale and tick locator serve both,
    and only the label and tick format differ. Fonts are scaled by
    ``config.font_scale``; the tick locator is given the *scaled* label
    size, because its spacing rules are counted in label heights.
    """
    label_fs, tick_fs, pad = _axis_type(config)
    ax.set_ylabel(in_italics(metadata.macro_axis_label(config)), fontsize=label_fs, labelpad=pad)
    ax.set_yscale("log")
    # Labelled major ticks are chosen for even spacing (see LogNiceLocator);
    # the remaining integer multiples carry the unlabelled minor grid. The
    # minor formatter must be silenced explicitly: matplotlib's default labels
    # minor log ticks in scientific notation on short spans.
    major = LogNiceLocator(tick_fs)
    ax.yaxis.set_major_locator(major)
    ax.yaxis.set_minor_locator(_ComplementLogLocator(major))
    if config.in_percent:
        ax.yaxis.set_major_formatter(ticker.FuncFormatter(lambda value, _pos: format_percent(value)))
    else:
        ax.yaxis.set_major_formatter(
            ticker.FuncFormatter(lambda value, _pos: format_currency(value, metadata.currency_prefix))
        )
    ax.yaxis.set_minor_formatter(ticker.NullFormatter())
    ax.tick_params(axis="y", which="both", labelsize=tick_fs)


class ExtraAxis(NamedTuple):
    """An extra axis and its curve's unit (the consumer price index, batch 13.4; the population, 13.5; each its own, 14.1): the axis, its label, how its ticks are written, and the least room above and below its curves (``_log_padded_limits``).

    ``linear``: an axis of changes, which fall as well as rise (--ttm on a
    nation's chart, batch 54.17), in place of a log one. ``multiples``: an
    axis of changes or differences in per cent drawn as multiples (54.41),
    logarithmic. ``limits``: a metal's own Bottom and Top (54.14), None where
    the axis fits its curves.
    """

    axes: Axes
    label: str
    tick_format: Callable[[float], str]
    min_pad_decades: float = MACRO_MIN_PAD_DECADES
    linear: bool = False
    limits: tuple[float | None, float | None] = (None, None)
    multiples: bool = False


def configure_extra_axis(ax: Axes, config: PlotConfig, extra: ExtraAxis) -> None:
    """Configure the log axis of the extra axis's curve (batch 13.4), labelled and ticked as ``extra`` says.

    The macro axis's locator: on a log axis a straight stretch of the curve
    is a steady rate of growth, and --reg's pieces give it in %/yr. An axis
    of changes (``ExtraAxis.linear``) is the yield axis's kind; one of
    multiples has the log axis's ticks at the multiples (54.41).
    """
    if extra.linear:
        configure_yield_axis(ax, config, label=extra.label)
        ax.yaxis.set_major_formatter(ticker.FuncFormatter(lambda value, _pos: extra.tick_format(value)))
        return
    label_fs, tick_fs, pad = _axis_type(config)
    ax.set_ylabel(in_italics(extra.label), fontsize=label_fs, labelpad=pad)
    ax.set_yscale(MULTIPLE_SCALE if extra.multiples else "log")
    major = LogNiceLocator(tick_fs)
    minor = _ComplementLogLocator(major)
    ax.yaxis.set_major_locator(_InMultiples(major) if extra.multiples else major)
    ax.yaxis.set_minor_locator(_InMultiples(minor) if extra.multiples else minor)
    ax.yaxis.set_major_formatter(ticker.FuncFormatter(lambda value, _pos: extra.tick_format(value)))
    ax.yaxis.set_minor_formatter(ticker.NullFormatter())
    ax.tick_params(axis="y", which="both", labelsize=tick_fs)


def colour_axis(ax: Axes, colour: str, *, left: bool = False) -> None:
    """Draw an axis in ``colour``: its title, its tick labels and marks, major and minor, and its spine (batch 40.1).

    ``left``: the left axis mirroring the right one. Every twin draws a frame
    there, the last on top, so each one's spine takes the colour.
    """
    ax.yaxis.label.set_color(colour)
    ax.tick_params(axis="y", which="both", colors=colour)
    for spine in [twin.spines["left"] for twin in ax.figure.axes] if left else [ax.spines["right"]]:
        spine.set_color(colour)


def set_extra_ylim(extra: ExtraAxis) -> None:
    """Pad the extra curve's range logarithmically, as the macro axis's (batch 13.4), by the extra axis's own least; Top and Bottom are the macro axis's alone."""
    if extra.multiples:
        limits = _multiple_padded_limits(extra.axes, extra.min_pad_decades)
    else:
        limits = _linear_padded_limits(extra.axes) if extra.linear else _log_padded_limits(extra.axes, extra.min_pad_decades)
    if limits is not None:
        # A metal's own Bottom and Top (54.14), where given and one leaves the other end below or above it.
        own = tuple(auto if given is None else given for given, auto in zip(extra.limits, limits))
        extra.axes.set_ylim(*(own if own[0] < own[1] else limits))


def _linear_padded_limits(ax: Axes) -> tuple[float, float] | None:
    """The limits of an axis of changes drawn from its data (batch 54.17), in whatever unit: padded in the yield axis's shares; None without data."""
    ax.relim()
    if not ax.has_data():
        return None
    low, high = (float(value) for value in ax.dataLim.intervaly)
    if not math.isfinite(low) or not math.isfinite(high):
        return None
    if low == high:
        room = abs(low) * YIELD_TOP_PAD_FRACTION or 1.0  # a change that never changes: a flat line in the middle
        return low - room, high + room
    span = (high - low) / (1.0 - YIELD_BOTTOM_PAD_FRACTION - YIELD_TOP_PAD_FRACTION)
    return low - YIELD_BOTTOM_PAD_FRACTION * span, high + YIELD_TOP_PAD_FRACTION * span


def _log_padded_limits(ax: Axes, min_pad_decades: float = MACRO_MIN_PAD_DECADES) -> tuple[float, float] | None:
    """The limits of a log axis drawn from its data: their range widened by ``MACRO_PAD_FRACTION`` of its decades each way (at least ``min_pad_decades``); None without positive data."""
    ax.relim()
    if not ax.has_data():
        return None
    data_ymin, data_ymax = ax.dataLim.intervaly
    if data_ymin <= 0 or data_ymax <= 0 or data_ymin >= data_ymax:
        # Non-positive values cannot be shown on a log axis.
        return None
    log_low, log_high = np.log10(data_ymin), np.log10(data_ymax)
    pad = max((log_high - log_low) * MACRO_PAD_FRACTION, min_pad_decades)
    return 10 ** (log_low - pad), 10 ** (log_high + pad)


def _multiple_padded_limits(ax: Axes, min_pad_decades: float) -> tuple[float, float] | None:
    """The limits, in per cent, of an axis of multiples drawn from its data (54.41): its range padded as a log axis's (``_log_padded_limits``); None without data above -100 %."""
    ax.relim()
    if not ax.has_data():
        return None
    low, high = (float(value) for value in ax.dataLim.intervaly)
    if not (math.isfinite(low) and math.isfinite(high) and low > NOTHING_LEFT):
        return None
    log_low, log_high = math.log10(as_multiple(low)), math.log10(as_multiple(high))
    pad = max((log_high - log_low) * MACRO_PAD_FRACTION, min_pad_decades)
    return as_percent(10 ** (log_low - pad)), as_percent(10 ** (log_high + pad))


def move_limits(ax: Axes, share: float, *, top: bool) -> None:
    """Move the upper (``top``) or the lower limit of ``ax`` out by ``share`` of its height, on its own scale (36.3)."""
    low, high = ax.get_ylim()
    scale = ax.get_yscale()
    if scale == "log":
        factor = (high / low) ** share
        ax.set_ylim((low, high * factor) if top else (low / factor, high))
    elif scale == MULTIPLE_SCALE:
        least, most = as_multiple(low), as_multiple(high)
        factor = (most / least) ** share
        ax.set_ylim((low, as_percent(most * factor)) if top else (as_percent(least / factor), high))
    else:
        span = (high - low) * share
        ax.set_ylim((low, high + span) if top else (low - span, high))


def move_lines(lines: Iterable[Line2D], ax: Axes) -> None:
    """Put ``lines``, drawn on another axes of the same figure, on ``ax``: their curves' axis is known only once their values are (54.41)."""
    for line in lines:
        if line.axes is ax:
            continue
        line.remove()
        line.set_transform(ax.transData)
        ax.add_line(line)
        line.set_clip_path(ax.patch)


def set_yield_ylim(ax: Axes, config: PlotConfig) -> None:
    """Apply explicit or data-driven yield limits with readable padding.

    Either bound may be pinned by the user; the other is taken from the data.
    """
    ax.relim()
    if not ax.has_data():
        ax.set_ylim(*DEFAULT_YIELD_YLIM)
        return

    data_ymin, data_ymax = ax.dataLim.intervaly
    low = config.yield_ymin if config.yield_ymin is not None else float(data_ymin)
    high = config.yield_ymax if config.yield_ymax is not None else float(data_ymax)
    if low >= high:
        low, high = DEFAULT_YIELD_YLIM

    # Padding is a fraction of the *final* displayed span (so the data occupies
    # exactly 1 - bottom - top of the axis), clamped to absolute minimums so a
    # flat series still gets breathing room.
    final_span = (high - low) / (1.0 - YIELD_BOTTOM_PAD_FRACTION - YIELD_TOP_PAD_FRACTION)
    pad_low = max(YIELD_BOTTOM_PAD_FRACTION * final_span, YIELD_MIN_BOTTOM_PAD)
    pad_high = max(YIELD_TOP_PAD_FRACTION * final_span, YIELD_MIN_TOP_PAD)
    ax.set_ylim(low - pad_low, high + pad_high)


def set_macro_ylim(ax: Axes, config: PlotConfig, currency: str = "") -> None:
    """Apply explicit limits, or pad the data range logarithmically.

    Fallbacks are in the units of the axis's measure, scaled for the chart's
    own ``currency`` (``config.default_macro_ylim``).
    """
    default_low, default_high = config.default_macro_ylim(currency)
    if config.has_explicit_macro_limits:
        # A single pinned bound keeps the default for the other end rather than
        # mixing user and data-driven values on one axis.
        lower = config.macro_bottom if config.macro_bottom is not None else default_low
        upper = config.macro_top if config.macro_top is not None else default_high
        ax.set_ylim(lower, upper)
        return

    limits = _log_padded_limits(ax)
    ax.set_ylim(*(limits if limits is not None else (default_low, default_high)))


# Tick spacing (days) from which ticks are monthly or longer, not daily.
_SHORTEST_MONTH_DAYS = 28
# The least gap between two neighbouring date labels, in ems of the labels' own
# font (25 px on the default canvas). See _DateLocator, batch 48.
_DATE_LABEL_GAP_EM = 1.0
# The most choices of ticks one locator keeps (each a few numbers), bounded for
# the long-running web server.
_SPACED_CHOICES_KEPT = 64


class _DateLocator(mdates.AutoDateLocator):
    """AutoDateLocator that takes its own fallback without warning about it, and keeps its labels apart.

    AutoDateLocator uses the coarsest frequency (years, months, days, hours …)
    that gives at least ``minticks`` ticks, then the first interval in that
    frequency's list that gives at most ``maxticks``. A span just short of
    ``minticks`` years drops to months, where even the longest interval (6
    months) gives one or two ticks more than ``maxticks``. Matplotlib then
    warns "unable to pick an appropriate interval" and uses 6 months anyway.
    With the chart's limits that happens for spans of about 5.6-6 years (major
    ticks) and 11.6-12 years (minor ticks).

    That fallback is the right answer: it continues the 6-monthly ticks of
    slightly shorter spans. The alternative that silences the warning by
    configuration (adding a 12-month interval) was tried and rejected: for the
    minor ticks it lands every 1 January, on top of the major ticks, and the
    chart loses its minor ticks and grid altogether. So the fallback is kept,
    and only that one warning is suppressed. Tick positions are exactly
    matplotlib's for every span (checked from 7 days to 120 years), but for
    the two changes to the labelled major ticks below.

    With ``thin_month_ends`` (the labelled major ticks) one more thing is
    changed. Daily ticks every 2 or 4 days are laid on days of the month
    (1, 5, 9 … 29) and start again on the 1st, so the last tick of a month
    can fall only 1-3 days before the next month's 1st, and on windows of a
    few weeks their labels ran together ("2026-08-292026-09-01", Terry,
    2026-09-28). A tick closer than the regular spacing to a following
    month start is dropped; the month start is kept. Only daily ticks: the
    gaps between monthly or yearly ticks vary with the months' lengths, and
    a first version that ignored this dropped every tick after a short
    month. Checked over 2,580 windows from 7 days to 120 years: only such
    ticks go (windows of 10 to 42 days), nothing is added, no short gap is
    left, and the minor ticks are untouched.

    And the labels are kept apart (batch 48). Where the axis's major ticks
    would put two neighbouring labels less than ``_DATE_LABEL_GAP_EM`` of
    their font apart, the choice is made again with fewer ticks allowed:
    maxticks lowered (a longer interval within the frequency: 1, 2, 4, 7,
    14 days; 1, 2, 3, 4, 6 months …), then minticks (a coarser frequency:
    months for days, years for months), until they stand apart, or, where
    none does, the choice with the widest gap. A window with fewer than six
    month starts (about 4.6 to 6 months) falls from months to days, and the
    longest daily interval, 14 days, gave up to 13 labels of ten characters:
    "2026-06-012026-06-15" on the default 2048 px chart (found by
    NG_analysis, 2026-11-17); on the page's 800 px phone canvas nearly every
    span from one month to a year overlapped. The labels are measured as
    drawn: written by the axis's own formatter, in their font, on the
    figure's canvas, each centred on its tick. Only the axis's major locator
    does this (it finds that for itself, so no caller passes anything new),
    on a level x axis drawn on a canvas that measures text (Agg's, Tk's);
    the minor ticks, and any window whose labels already stand apart, keep
    matplotlib's choice.
    """

    def __init__(self, *, minticks: int, maxticks: int, thin_month_ends: bool = False) -> None:
        super().__init__(minticks=minticks, maxticks=maxticks)
        self.thin_month_ends = thin_month_ends
        # The (minticks, maxticks) that keeps the labels apart, None for this
        # locator's own, by what that depends on (``_labels_key``).
        self._spaced_choices: dict[tuple, tuple[int, int] | None] = {}

    def get_locator(self, dmin, dmax):
        key = self._labels_key(dmin, dmax)
        if key is None:
            return self._locator(dmin, dmax)
        if key not in self._spaced_choices:
            if len(self._spaced_choices) >= _SPACED_CHOICES_KEPT:
                self._spaced_choices.clear()
            self._spaced_choices[key] = self._spaced(dmin, dmax, key)
        return self._locator(dmin, dmax, self._spaced_choices[key])

    def _locator(self, dmin, dmax, choice: tuple[int, int] | None = None):
        """Matplotlib's locator for the span, with ``choice``, a (minticks, maxticks), in place of this one's own."""
        own = self.minticks, self.maxticks
        if choice is not None:
            self.minticks, self.maxticks = choice[0], dict.fromkeys(own[1], choice[1])
        try:
            with warnings.catch_warnings():
                warnings.filterwarnings("ignore", message="AutoDateLocator was unable to pick an appropriate interval")
                return super().get_locator(dmin, dmax)
        finally:
            self.minticks, self.maxticks = own

    def _labels_key(self, dmin, dmax) -> tuple | None:
        """What the labels' spacing depends on; None where it is not looked at (see the class docstring)."""
        axis = self.axis
        if axis is None or axis.axis_name != "x" or axis.get_major_locator() is not self:
            return None
        figure = axis.get_figure(root=True)
        if figure is None or not hasattr(figure.canvas, "get_renderer"):
            return None
        label = axis.majorTicks[0].label1
        if label.get_rotation() != 0:
            return None
        length = axis.axes.get_window_extent().width
        if not length > 0:
            return None
        return (
            float(mdates.date2num(dmin)), float(mdates.date2num(dmax)), float(length),
            hash(label.get_fontproperties()), float(figure.dpi), id(axis.get_major_formatter()),
        )

    def _spaced(self, dmin, dmax, key: tuple) -> tuple[int, int] | None:
        """The first choice, from this locator's own on to ever fewer ticks, whose labels stand apart (see the class docstring)."""
        vmin, vmax, length = key[0], key[1], key[2]
        figure = self.axis.get_figure(root=True)
        renderer = figure.canvas.get_renderer()
        font = self.axis.majorTicks[0].label1.get_fontproperties()
        formatter = self.axis.get_major_formatter()
        least = _DATE_LABEL_GAP_EM * font.get_size_in_points() * figure.dpi / 72.0
        most = max(self.maxticks.values())
        choices = [None, *((minticks, maxticks) for minticks in range(self.minticks, 0, -1) for maxticks in range(most, 1, -1))]
        seen = set()
        widest, widest_gap = None, -math.inf
        for choice in choices:
            ticks = np.asarray(self._thinned(self._locator(dmin, dmax, choice).tick_values(dmin, dmax)), dtype=float)
            if tuple(ticks) in seen:
                continue
            seen.add(tuple(ticks))
            # The formatter writes each label as this choice's frequency does (AutoDateFormatter reads this locator's).
            gap = self._least_gap(ticks, formatter.format_ticks(ticks), vmin, vmax, length, renderer, font)
            if gap >= least:
                return choice
            if gap > widest_gap:
                widest, widest_gap = choice, gap
        return widest

    @staticmethod
    def _least_gap(ticks, labels, vmin: float, vmax: float, length: float, renderer, font) -> float:
        """The least gap in pixels between two neighbouring labels, each centred on its tick; inf for fewer than two."""
        drawn = [
            (float((tick - vmin) / (vmax - vmin) * length), renderer.get_text_width_height_descent(text, font, ismath=False)[0])
            for tick, text in zip(ticks, labels)
            if text and vmin <= tick <= vmax
        ]
        return min(
            ((right - right_width / 2) - (left + left_width / 2) for (left, left_width), (right, right_width) in zip(drawn, drawn[1:])),
            default=math.inf,
        )

    def __call__(self):
        return self._thinned(super().__call__())

    def tick_values(self, vmin, vmax):
        return self._thinned(super().tick_values(vmin, vmax))

    def _thinned(self, ticks):
        """Drop a tick closer than the regular spacing to a following month start (see the class docstring)."""
        values = np.asarray(ticks, dtype=float)
        if not self.thin_month_ends or len(values) < 3:
            return ticks
        gaps = np.diff(values)
        regular = float(np.median(gaps))
        if regular >= _SHORTEST_MONTH_DAYS:
            # Monthly and yearly ticks: their gaps vary with the months' lengths, which is not crowding.
            return ticks
        keep = np.ones(len(values), dtype=bool)
        for index, gap in enumerate(gaps):
            if gap < regular - 1e-9 and mdates.num2date(values[index + 1]).day == 1:
                keep[index] = False
        return values[keep]


def _date_locator(*, minticks: int, maxticks: int, thin_month_ends: bool = False) -> mdates.AutoDateLocator:
    """Return the chart's date locator (see ``_DateLocator``)."""
    return _DateLocator(minticks=minticks, maxticks=maxticks, thin_month_ends=thin_month_ends)


def scale_line_widths(*axes_and_scale: Axes | float) -> None:
    """Widen the plotted lines, axes frame and tick marks by ``PlotConfig.line_scale``.

    The widths in ``config`` (and matplotlib's defaults for frame and ticks)
    are designed for the default canvas. Must run after every data line is
    plotted and before the legend is made, so legend samples copy the scaled
    widths. Dash patterns follow the width automatically (``lines.scale_dashes``).
    Grid lines are scaled where the grid is switched on, in ``apply_axes_formatting``.
    Called with the chart's axes, then the scale: ``(ax_yield, ax_macro,
    [ax_index,] line_scale)``.
    """
    *axes, line_scale = axes_and_scale
    for ax in axes:
        for line in ax.get_lines():
            line.set_linewidth(line.get_linewidth() * line_scale)
        for spine in ax.spines.values():
            spine.set_linewidth(spine.get_linewidth() * line_scale)
        for axis_name in ("x", "y"):
            for which in ("major", "minor"):
                ax.tick_params(
                    axis=axis_name,
                    which=which,
                    width=mpl.rcParams[f"{axis_name}tick.{which}.width"] * line_scale,
                    length=mpl.rcParams[f"{axis_name}tick.{which}.size"] * line_scale,
                )


def apply_axes_formatting(
    ax_yield: Axes,
    ax_macro: Axes,
    config: PlotConfig,
    metadata: CountryMetadata,
    left_label: str | None = None,
    extra_axes: Sequence[ExtraAxis] = (),
) -> None:
    """Configure the shared x-axis and both y-axes after all lines are plotted.

    ``ax_macro`` is a ``twinx()`` of ``ax_yield``. When only one family of
    curves is selected the unused axis mirrors the other so the chart never
    shows a second, meaningless scale. ``left_label`` is the left axis's
    label when it is not ``config.left_axis_label`` (a spread drawn).
    ``extra_axes``: the axes of the consumer price index (batch 13.4) and
    the population (13.5), nearest the chart first (two at most, 14.1): the
    first ``ax_macro`` itself when no curve of the macro axis is chosen (the
    curve is then the right axis's, and mirrored on the left when nothing is
    on it), every other an axis of its own outside it, but for one on
    ``ax_yield``, the left axis's own (TTM changes in a currency beside
    multiples, 54.41): the left then repeats nothing.
    """
    label_fs, tick_fs, _pad = _axis_type(config)
    first = extra_axes[0] if extra_axes else None
    ax_extra = first.axes if first is not None else None
    outer = [extra.axes for extra in extra_axes if extra.axes not in (ax_macro, ax_yield)]
    on_the_left = any(extra.axes is ax_yield for extra in extra_axes)
    scale_line_widths(ax_yield, ax_macro, *outer, config.line_scale)
    ax_yield.set_xlabel("Date", fontsize=label_fs)
    ax_yield.tick_params(axis="both", which="major", labelsize=tick_fs)
    ax_yield.tick_params(axis="both", which="minor", labelsize=(config.setting("tick-size") - 4) * config.font_scale)
    major_dates = _date_locator(minticks=6, maxticks=12, thin_month_ends=True)
    ax_yield.xaxis.set_major_locator(major_dates)
    # The formatter is set explicitly, tied to that locator. Left to matplotlib,
    # a chart without yields (nothing plotted on this axis, only on its twin)
    # gets its date units only when apply_date_xlim sets the limits, and then
    # a fresh AutoDateFormatter replaces this one, tied to a default locator
    # that never runs and so formats every tick as a year: "2025, 2025, 2025,
    # 2026 …" on a 15-month window. This is the formatter a yield chart already
    # had, so their labels are unchanged.
    ax_yield.xaxis.set_major_formatter(mdates.AutoDateFormatter(major_dates))
    ax_yield.xaxis.set_minor_locator(_date_locator(minticks=12, maxticks=24))
    grid_width = mpl.rcParams["grid.linewidth"] * config.line_scale
    ax_yield.grid(True, which="major", linestyle="--", alpha=0.40, linewidth=grid_width)
    ax_yield.grid(True, which="minor", linestyle=":", alpha=0.22, linewidth=grid_width)

    label = left_label or config.left_axis_label
    nation = nation_by_key(metadata.key)
    currency = nation.currency if nation is not None else ""
    for extra in extra_axes:
        configure_extra_axis(extra.axes, config, extra)
        set_extra_ylim(extra)
    if ax_extra is ax_macro and ax_extra is not None:
        # An extra curve the only right-axis curve: drawn as it would be with others.
        if on_the_left:
            pass  # configured with the extra axes above
        elif config.has_left_axis_series:
            configure_yield_axis(ax_yield, config, label=label)
            set_yield_ylim(ax_yield, config)
        else:
            configure_extra_axis(ax_yield, config, first)
            ax_yield.set_ylim(ax_extra.get_ylim())
    elif config.has_left_axis_series and config.has_macro_series:
        configure_yield_axis(ax_yield, config, label=label)
        set_yield_ylim(ax_yield, config)
        configure_macro_axis(ax_macro, metadata, config)
        set_macro_ylim(ax_macro, config, currency)
    elif config.has_left_axis_series:
        configure_yield_axis(ax_yield, config, label=label)
        set_yield_ylim(ax_yield, config)
        configure_yield_axis(ax_macro, config, label=label)
        ax_macro.set_ylim(ax_yield.get_ylim())
    elif config.has_macro_series:
        configure_macro_axis(ax_macro, metadata, config)
        set_macro_ylim(ax_macro, config, currency)
        configure_macro_axis(ax_yield, metadata, config)
        ax_yield.set_ylim(ax_macro.get_ylim())
    else:
        # Nothing selected on either y-axis (e.g. ``--no-yield --no-debt
        # --no-gdp --no-interest``): keep the figure usable but hide the twin.
        ax_macro.set_visible(False)


def apply_date_xlim(ax: Axes, config: PlotConfig) -> None:
    """Pad the requested date range slightly so lines do not touch the plot border."""
    span_days = max((config.end - config.start).days, MIN_DATE_PAD_DAYS)
    pad = pd.Timedelta(days=max(span_days * DATE_PAD_FRACTION, MIN_DATE_PAD_DAYS))
    try:
        left = config.start - pad
    except OutOfBoundsDatetime:
        # Before pandas' nanosecond timestamps begin (1677-09-21): a chart may
        # start at 1600 (batch 28.3, config.EARLIEST_DATE). The margin in
        # seconds there only: in seconds everywhere, it moved every chart's
        # limits by part of a second, and some PNGs by a pixel.
        left = config.start - pad.as_unit("s")
    ax.set_xlim(left, config.end + pad)
