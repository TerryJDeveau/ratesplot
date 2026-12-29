"""Joining a nation's sources into one series, and laying the series on the chart's dates.

Shared by the nations' data modules (``cdn_data``, ``uk_data``, ``de_data``), moved here
word for word from ``cdn_data`` (batch 3, 2026-10-06) so a second nation
joins its baked history to its live tables by the same rules:

* ``embedded_frame``: a baked list as a frame;
* ``chain`` / ``splice_archived_series``: sources joined oldest to newest,
  the newer never modified, the older brought to its level by a ramp over
  its last years (see there);
* ``ttm_sum``: quarterly flows summed over the trailing four quarters;
* ``dated_by_quarter_end``: a joined series dated by the day each figure describes;
* ``align_macro``: the macro series forward-filled onto the yield dates, or
  filled in between their observations (``carried``, batch 42.2);
* ``repeats``: the observations that read the same as the one before (batch 54.52).
"""

from __future__ import annotations

import threading
import warnings
from typing import Iterable

import numpy as np
import pandas as pd

from .config import ARCHIVE_CALIBRATION_END_YEAR, ARCHIVE_SPLICE_YEARS, DATE_COLUMN, PlotConfig, macro_column_kind
from .frames import at_quarter_end, normalize_date_column, rows_to_frame

# How far past its last observation a right-axis value is carried onto the
# chart's dates (``align_macro``): a year, longer than any source's period
# (yearly at the longest) and its publication lag (months). A column whose
# source has stopped ends a year after its last value instead of running on.
MACRO_CARRY_LIMIT = pd.Timedelta(days=366)

# On the frame ``align_macro`` and ``us_data.fetch_us_macro`` return: each
# column's observations that read the same as the one before (``repeats``),
# which a change of value cannot show (batch 54.52). ``measures`` takes a
# ratio at each.
REPEATS_ATTR = "repeated_observations"
# On a fetcher's frame, {column: (first date, last date)}: between the two, a
# figure equal to the one before is that one carried on by its source, not an
# observation of its own (the UK's local government debt, ``uk_data``).
CARRIED_ATTR = "carried_by_source"

# warnings.catch_warnings changes the process's warning filters, so two
# threads inside it at once (the nations are prepared side by side, batch
# 19.1) could leave them changed: one thread at a time.
_WARNINGS_LOCK = threading.Lock()


# ---------------------------------------------------------------------------
# Archive splicing
# ---------------------------------------------------------------------------


def embedded_frame(rows: list[tuple[str, float]], column: str) -> pd.DataFrame | None:
    """Return a baked list as a date-indexed frame, or ``None`` when it is empty.

    A list is empty only if the bake has never filled it; callers
    then fall back to the remaining sources.
    """
    return rows_to_frame(rows, column) if rows else None


def chain(sources: Iterable[pd.DataFrame | None], column: str, *, annual_historical: bool) -> pd.DataFrame | None:
    """Join ``sources`` (oldest first) pairwise with ``_splice_or_fallback``; missing ones are skipped.

    Each newer source is authoritative over the older ones where it exists.
    ``annual_historical`` is passed to every join (True when the older
    sources are year-end observations, as for debt).
    """
    result: pd.DataFrame | None = None
    for source in sources:
        result = _splice_or_fallback(result, source, column, annual_historical=annual_historical)
    return result


def splice_archived_series(
    historical: pd.DataFrame,
    current: pd.DataFrame,
    value_column: str,
    *,
    calibration_end_year: int = ARCHIVE_CALIBRATION_END_YEAR,
    transition_years: int = ARCHIVE_SPLICE_YEARS,
    annual_historical: bool = False,
) -> pd.DataFrame:
    """Join the baked archive to the live series with a smooth level bridge.

    The archived and live sources use related but not identical accounting
    definitions, so their levels differ by a roughly constant factor. That
    factor is estimated as the median ``current / historical`` ratio over the
    overlap window (from the live series' start through ``calibration_end_year``).
    The final ``transition_years`` of the archive are then scaled by a
    geometric ramp from 1 toward the ratio, so the archive meets the live
    series without a step. Live observations are never modified.

    Args:
        annual_historical: True when the archive holds year-end observations
            (debt); the live quarterly series is then compared year-end to
            year-end when estimating the ratio.
    """
    historical = historical[[value_column]].dropna().sort_index()
    current = current[[value_column]].dropna().sort_index()
    if historical.empty:
        return current
    if current.empty:
        return historical

    # --- 1. estimate the level ratio over the calibration overlap ------------
    overlap_start = max(historical.index.min(), current.index.min())
    overlap_end = min(historical.index.max(), current.index.max(), pd.Timestamp(year=calibration_end_year, month=12, day=31))

    hist_overlap = historical.loc[overlap_start:overlap_end, value_column]
    current_for_ratio = current.resample("YE").last() if annual_historical else current
    current_overlap = current_for_ratio.loc[overlap_start:overlap_end, value_column]
    if annual_historical:
        # Year-end dates differ slightly between sources; match on year instead.
        hist_overlap = hist_overlap.set_axis(hist_overlap.index.year)
        current_overlap = current_overlap.set_axis(current_overlap.index.year)

    ratios = (current_overlap / hist_overlap).replace([np.inf, -np.inf], np.nan).dropna()
    ratios = ratios[ratios > 0]
    scale_ratio = float(ratios.median()) if not ratios.empty else 1.0

    # --- 2. keep only archive rows that precede the live series --------------
    historical_part = historical.loc[historical.index < current.index.min()].copy()
    if historical_part.empty:
        return current

    # --- 3. geometric ramp over the last ``transition_years`` of the archive --
    # weight goes 0 -> 1 linearly by calendar year, so scale goes 1 -> ratio
    # geometrically. Scaling multiplicatively keeps the series positive.
    years = historical_part.index.year.to_numpy(dtype=float)
    transition_start_year = years.max() - transition_years + 1
    weights = np.clip((years - transition_start_year) / max(transition_years - 1, 1), 0.0, 1.0)
    historical_part[value_column] *= np.power(scale_ratio, weights)

    return pd.concat([historical_part, current]).sort_index()


def _splice_or_fallback(
    archive: pd.DataFrame | None, modern: pd.DataFrame | None, column: str, *, annual_historical: bool
) -> pd.DataFrame | None:
    """Combine whichever of the archive and live series are available."""
    if archive is None:
        return modern
    if modern is None:
        return archive
    return splice_archived_series(archive, modern, column, annual_historical=annual_historical)


def ttm_sum(quarterly: pd.Series) -> pd.Series:
    """Return the sum of each four consecutive quarters (a flow over the trailing year), dated by the last one's end.

    The UK's (ONS) and Germany's (Eurostat) flows are given per quarter,
    not as annual rates: the trailing year is the sum, where the U.S.'s and
    Canada's annualised rates take the mean. A quarter missing inside
    leaves the sums that include it missing. Moved here from ``uk_data``
    (batch 4) so both nations sum alike.
    """
    regular = quarterly.resample("QE").sum(min_count=1)
    return regular.rolling(4, min_periods=4).sum().dropna()


def dated_by_quarter_end(series: pd.DataFrame | pd.Series | None) -> pd.DataFrame | pd.Series | None:
    """Return a joined macro series with each quarter-start date moved to its quarter's end (``frames.at_quarter_end``).

    Done after the joins, which compare the sources on their own dates; it
    moves every date within its year, so the joins are the same either way.
    Year-end debt stays on 31 December.
    """
    if series is None:
        return None
    return series.set_axis(at_quarter_end(series.index))


# ---------------------------------------------------------------------------
# Laying the series on the chart's dates
# ---------------------------------------------------------------------------


def carried(values: pd.Series, *, filled: bool, dates: pd.Series | pd.Index | None = None) -> pd.Series:
    """Return ``values`` with each row that has none given one from the observations around it; missing before the first.

    As before batch 42, each value held until the next (``filled`` False:
    a forward fill). With ``filled`` (Daily values, batch 42.2; Terry,
    decision 125), each row between two observations takes the straight
    line between them, by days, so a curve drawn through its rows passes
    straight through its observations; after the last, the last value is
    held, as before (a projection, --projections, carries it on). For a
    sum over the twelve months to its date (TTM GDP, interest, the
    balance of payments) this is the sum over the twelve months to each
    day with each quarter's flow spread evenly across its quarter, the
    quarter leaving the window counted (42.3): the sum at a fraction f
    through quarter k+1 is TTM(k) + f · [TTM(k+1) − TTM(k)]. No break
    between two observations however far apart (Canada's debt of 1933 to
    1943, a year-end figure every few years, runs straight between them
    as it was held flat before). ``dates``: the rows' dates, where the
    index is not (the U.S. frame's).
    """
    if not filled:
        return values.ffill()
    when = pd.DatetimeIndex(values.index if dates is None else pd.to_datetime(dates)).asi8
    known = values.notna().to_numpy()
    if not known.any():
        return values
    # np.interp holds the last value after the last observation, and the
    # first before the first, which is blanked: nothing is known there.
    numbers = np.interp(when, when[known], values.to_numpy(dtype=float)[known])
    numbers[when < when[known].min()] = np.nan
    return pd.Series(numbers, index=values.index, name=values.name)


def repeats(
    values: pd.Series, *, filled: bool, carried_by_source: tuple[pd.Timestamp, pd.Timestamp] | None = None
) -> tuple[tuple[pd.Timestamp, pd.Timestamp], ...]:
    """Return the observations of ``values`` (date-indexed, a row without one missing) equal to the one before, each as ``(after, through)`` (batch 54.52).

    The rows of a chart that show such an observation are those later than
    ``after`` up to ``through``, its date, and the first on or after
    ``through``. With ``filled`` (Daily values) ``after`` is the date of the
    observation before: each row on the flat line between the two is a value
    of its own, as on any other line between two observations. Otherwise
    ``after`` is ``through``, leaving the one row. ``carried_by_source``:
    see ``CARRIED_ATTR``.
    """
    known = values.dropna().sort_index()
    again = known.eq(known.shift()).to_numpy()
    if carried_by_source is not None:
        first, last = carried_by_source
        again = again & ~((known.index >= first) & (known.index <= last))
    return tuple((known.index[at - 1 if filled else at], known.index[at]) for at in np.flatnonzero(again))


def _without_frequency(part: pd.DataFrame) -> pd.DataFrame:
    """``part`` with no frequency set on its dates, so that it can be joined to others by them.

    ⚠ pandas 3.0.6 loses rows where two frames' dates have the same one: of a
    frame that begins before the first and ends after it, those after the
    first's end (2026-12-28: South Korea's local revenue of 2025 beside its
    debt to 2024). A series dated by the ends of its years has one.
    """
    if getattr(part.index, "freq", None) is None:
        return part
    return part.set_axis(pd.DatetimeIndex(part.index, freq=None))


def align_macro(
    yields_all: pd.DataFrame, series: Iterable[pd.DataFrame | None], config: PlotConfig
) -> pd.DataFrame:
    """Forward-fill the macro series (frames of one or more columns; None = absent) onto the yield dates.

    With Daily values (``config.daily``, batch 42.2) each smooth column is
    filled in between its observations instead (``carried``), and each
    observation in the window is a row of its own.

    Returns a frame with a ``DATE`` column plus one column per available series,
    its columns' repeated observations in ``attrs[REPEATS_ATTR]``.
    When yields are deselected a daily calendar over the window is used instead.

    Where the window starts before the first yield, the window start and the
    macro series' own dates up to that first yield are added, so a curve
    that begins before any yield (federal debt from 1867, GDP from 1926; the
    oldest yield is 1919) is drawn from the window start, as it would be
    with yields deselected.

    A value is carried at most ``MACRO_CARRY_LIMIT`` past its column's last
    observation, and the line stops there: a figure holds until the next is
    published, months later, but a column whose source stopped must not run
    on flat (2026-10-21: with Statistics Canada down, Canada's debt, GDP and
    interest, left with their baked history to 1994, were drawn flat from
    1994 to the day on the web page). A market value (``SeriesKind.priced``,
    25.1) isn't carried at all: it moves every day, and ends at its last figure
    unless ``latest.project_to_now`` carries it on by share prices.
    """
    if yields_all.empty:
        plot_index = pd.date_range(config.start, config.end, freq="D")
    else:
        plot_index = pd.DatetimeIndex(yields_all.index)
    parts = [_without_frequency(part) for part in series if part is not None]
    if not parts:
        return pd.DataFrame({DATE_COLUMN: plot_index})

    with _WARNINGS_LOCK, warnings.catch_warnings():
        # pandas warns about concatenating frames with differing index dtypes/names.
        warnings.simplefilter("ignore", FutureWarning)
        macro = pd.concat(parts, axis=1, sort=False)
        first_yield = plot_index.min()
        if not yields_all.empty and config.start < first_yield:
            before_yields = macro.index[(macro.index > config.start) & (macro.index < first_yield)]
            plot_index = plot_index.union(before_yields).union(pd.DatetimeIndex([config.start]))
        if config.daily:
            # Daily values (batch 42.2): each observation in the window a row
            # of its own, so a curve drawn through its rows passes through
            # each observation on its date, whatever the yields' dates.
            plot_index = plot_index.union(macro.index[(macro.index >= config.start) & (macro.index <= config.end)])
        for column in macro.columns:
            if macro_column_kind(column).priced and macro[column].notna().any():
                # A market value ends at its last figure (below): a row on its day, whatever the yields' dates, and one the day after, blank.
                last_day = macro[column].dropna().index.max()
                plot_index = plot_index.union([day for day in (last_day, last_day + pd.Timedelta(days=1)) if config.start <= day <= config.end])
        every = macro.reindex(macro.index.union(plot_index)).sort_index()
        aligned = every.apply(lambda column: carried(column, filled=config.daily and macro_column_kind(column.name).filled_in))
        aligned = aligned.reindex(plot_index)
    carried_by_source = {column: span for part in parts for column, span in part.attrs.get(CARRIED_ATTR, {}).items()}
    repeated = {
        column: repeats(
            macro[column], filled=config.daily and macro_column_kind(column).filled_in, carried_by_source=carried_by_source.get(column)
        )
        for column in macro.columns
    }
    for column in aligned.columns:
        # The latest date, not the last row: concat with sort=False leaves the
        # dates unsorted (a series' dates missing from the first come after it).
        last = macro[column].dropna().index.max()
        if not pd.isna(last):
            priced = macro_column_kind(column).priced
            aligned.loc[aligned.index > last + (pd.Timedelta(0) if priced else MACRO_CARRY_LIMIT), column] = float("nan")
            if priced and not config.daily:
                # In steps, a yearly value is held for its year; a year with no figure (India's 2018, New Zealand's 2010 and 2011) is blank.
                known = macro[column].dropna().sort_index().index
                for figure, following in zip(known, known[1:]):
                    if following > (over := figure + pd.DateOffset(years=1)):
                        aligned.loc[(aligned.index >= over) & (aligned.index < following), column] = float("nan")
    result = normalize_date_column(aligned.rename_axis(DATE_COLUMN).reset_index())
    result.attrs[REPEATS_ATTR] = repeated
    return result
