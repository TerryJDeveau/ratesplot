"""The Bank of England's yield curves, from the files of its Yield curves page: the UK's real yields (batch 13.3), and the nominal yields its database lacks (50.4, 14.13).

Two zips hold each curve: an archive of the months finished (the real curve's
25 MB, the nominal 39, the swaps' 12), and the current month's days, one small
file for every curve. A drawing asks for the second alone, after the bake's
last day; the bake for the first at each month's first run (``bake``).

* Real yields: the spot curve fitted to index-linked gilts, as published.
* The nominal terms, 1 to 30 years: **worked out here**. The Bank publishes its
  nominal curve as spot yields, and as par yields at 5, 10 and 20 years alone
  (its database's IUDSNPY, IUDMNPY and IUDLNPY, drawn until 14.13). A par yield
  is the coupon at which a gilt paying it each half-year would stand at 100, so
  it follows from the spot curve (``par_yields``). Measured 2027-01-02 against
  the Bank's own, over every day both have: 0.00 points apart at the median at 5
  and 10 years, 0.02 (rms); to 2004 within 0.0015 on 997 days in 1,000. Since
  then the Bank's par yields have left its own curve, the 20-year's 0.17 points
  under it in 2023 and 2024, though the spot yields its database publishes equal
  the curve's files every day. So every term is the curve's (Terry, 2027-01-02,
  decision 331), which comes out as early as the database or a day sooner. The
  spot yields themselves are 0.03 to 0.13 points from the par ones at the median
  of each term. By the day from 1979-01-02; 20 years from 1992-02-11, four long
  stretches before it having none (1979-05 to 1980-06, 1980-07 to 1985-01,
  1985-09 to 1986-06, 1991-07 to then); 30 years from 2016-01-04, the curve
  having ended at 25 before.
* 1 and 3 months: the Bank's curve of overnight index swaps, each what a
  market expects the overnight rate (SONIA) to average over the term: no
  yield of a government, whose bills have no series that still goes on. By
  the day from 2009-01-02, made the simple yearly rate a swap of under a year
  is quoted at (``simple_rates``). Over the 102 months to 2017-06 that both
  have, the 3-month is 0.03 points above the bills' yield at the median, 0.09
  (rms) from it.
"""

from __future__ import annotations

import functools
import io
import zipfile
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import datetime

import numpy as np
import pandas as pd

from .baked import chart_reaches, newest_bake, with_recent_part
from .config import (
    BOE_LATEST_CURVES_URL,
    BOE_NOMINAL_CURVE_ARCHIVE_URL,
    BOE_REAL_CURVE_ARCHIVE_URL,
    BOE_SWAP_CURVE_ARCHIVE_URL,
    DATE_COLUMN,
    UK_DAYS_FROM,
    UK_MONTHS_TO,
)
from .http import PUBLISHED_BAKE_OF, uk_get

# The Bank's series are baked (batch 19.2) under ``ratesplot/data/boe/``
# (``tools/bake_archives.py --only boe``), its curves' beside its database's.
BOE_BAKED_SOURCE = "boe"
# Chart column -> its years on the real spot curve, and each one's first day
# (measured 2026-11-04: daily; 5, 7 and 10 years from the first; 20 years with
# none from 1988-10 to 1992-04 or from 1995-12 to 1996-02, breaks in its line;
# 30 years only since the curve was published past 25, 2016).
UK_REAL_TERMS = {"5-Year Real": 5, "7-Year Real": 7, "10-Year Real": 10, "20-Year Real": 20, "30-Year Real": 30}
UK_REAL_EARLIEST = {
    "5-Year Real": pd.Timestamp("1985-01-02"),
    "7-Year Real": pd.Timestamp("1985-01-02"),
    "10-Year Real": pd.Timestamp("1985-01-02"),
    "20-Year Real": pd.Timestamp("1986-06-09"),
    "30-Year Real": pd.Timestamp("2016-01-04"),
}
# The par yields worked out, by their years, and the swaps' rates, by their months, each from its first day (measured
# 2027-01-01 and 02); the 20-year's from the day since which it has no long break, the bake holding its days before it too.
UK_PAR_TERMS = {"1-Year": 1, "2-Year": 2, "3-Year": 3, "5-Year": 5, "7-Year": 7, "10-Year": 10, "20-Year": 20, "30-Year": 30}
UK_SWAP_TERMS = {"1-Month": 1, "3-Month": 3}
UK_CURVE_EARLIEST = {
    **dict.fromkeys(("1-Year", "2-Year", "3-Year", "5-Year", "7-Year"), pd.Timestamp("1979-01-02")), **UK_DAYS_FROM, "30-Year": pd.Timestamp("2016-01-04"),
    **dict.fromkeys(UK_SWAP_TERMS, pd.Timestamp("2009-01-02")),
}
# Where ``curve_series`` records the days it could not find, by the day before them and the day after.
DAYS_MISSING_ATTR = "days_missing"
# A gilt pays its coupon in halves: the spot curve is read at each half-year, as the Bank gives it.
_COUPONS_A_YEAR = 2
# The current month's file is all a drawing asks the Bank for, so it can only
# add days after the bake's last: the recent part begins the day after it. A
# fitted curve's day is not revised there. Days of the months between the two,
# where this copy's bake is older, are the daily job's (``curve_series``).
_CURVE_RECENT = pd.DateOffset(days=-1)
# How far into a month the bake waits for the month before's last days (``trading_days_between``): the Bank's archive may take them in after the month's turn.
ARCHIVE_AWAITED = pd.Timedelta(days=21)


def par_yields(spot: pd.DataFrame, terms: dict[str, int]) -> pd.DataFrame:
    """The par yields of ``terms``, chart column -> years, from a spot curve of half-years: 200 (1 - D_n) / (D_0.5 + D_1 + ... + D_n), D_t what a pound in t years is worth today.

    The Bank's spot yields are continuously compounded, in percent: D_t is
    exp(-t z_t / 100). Its curve is blank at the half-year on a fifth of its
    days: the straight line through the next two points stands for it, which
    on the days it isn't blank moves the 1-year by 0.001 points at the median
    and 0.02 on one day in 100, the longer terms by less. On 15 days around
    New Year 1990 the year's is blank too, and the next point's stands for
    both. To four decimals, as the Bank publishes its own.
    """
    half, year, next_half = spot.columns[:3]
    times = spot.columns.to_numpy(dtype=float)
    whole = spot.copy()
    whole[half] = whole[half].fillna(2.0 * whole[year] - whole[next_half])
    worth = np.exp(-whole.bfill(axis=1) * times / 100.0)
    coupons = worth.cumsum(axis=1)
    return pd.DataFrame({
        column: (100.0 * _COUPONS_A_YEAR * (1.0 - worth[years]) / coupons[years]).where(spot[years].notna()).round(4) for column, years in terms.items()
    })


def simple_rates(spot: pd.DataFrame, terms: dict[str, int]) -> pd.DataFrame:
    """The simple yearly rates of ``terms``, chart column -> months, from a continuously compounded curve by months, in percent: what a swap or a bill of under a year is quoted at."""
    return pd.DataFrame({
        column: (100.0 * (np.exp(spot[months] * months / 1200.0) - 1.0) * 12.0 / months).round(4) for column, months in terms.items()
    })


@dataclass(frozen=True, eq=False)
class Curve:
    """One of the Bank's curves: where it is, the points of it read, and the chart's columns made of them."""

    workbook: str  # how its workbooks' names begin, in either zip
    archive: str  # the address of its finished months
    points: tuple[float, ...]  # the maturities read: years, or months
    by_months: bool  # its sheet is the short end's, by months, where there is one
    terms: dict[str, int]  # chart column -> its years or months
    made: Callable[[pd.DataFrame, dict[str, int]], pd.DataFrame]  # the columns, from the points
    code: str  # its baked files' names, of a term
    called: str  # in a message


REAL = Curve("GLC Real", BOE_REAL_CURVE_ARCHIVE_URL, tuple(UK_REAL_TERMS.values()), False, UK_REAL_TERMS,
             lambda spot, terms: pd.DataFrame({column: spot[years] for column, years in terms.items()}), "GLC.REAL.SPOT.{}", "real spot curve")
NOMINAL = Curve("GLC Nominal", BOE_NOMINAL_CURVE_ARCHIVE_URL, tuple(half / _COUPONS_A_YEAR for half in range(1, 30 * _COUPONS_A_YEAR + 1)), False, UK_PAR_TERMS,
                par_yields, "GLC.NOMINAL.PAR.{}", "nominal spot curve")
SWAPS = Curve("OIS", BOE_SWAP_CURVE_ARCHIVE_URL, tuple(UK_SWAP_TERMS.values()), True, UK_SWAP_TERMS, simple_rates, "OIS.RATE.{}M", "curve of overnight index swaps")
CURVES = (REAL, NOMINAL, SWAPS)


def curve_of(column: str) -> Curve | None:
    """The curve a chart column of the UK's yields is of; None for a column of none, which the UK does not have."""
    return next((curve for curve in CURVES if column in curve.terms), None)


def par_yields_named(columns: Iterable[str], start: pd.Timestamp, end: pd.Timestamp) -> str:
    """Which of ``columns`` are par yields worked out in the dates from ``start`` to ``end``: "2- and 30-year yields", "2-year yield"; "" for none.

    One whose days begin after ``end`` (``UK_CURVE_EARLIEST``) is not named.
    One that is a published average before (``UK_MONTHS_TO``) is named from its
    year where the dates hold those months: "10-year yield from 1979", "2- and
    10-year yields (the 10-year from 1979)".
    """
    columns = set(columns)
    held = [column for column in UK_PAR_TERMS if column in columns and end >= UK_CURVE_EARLIEST[column]]
    later = {column: f" from {UK_DAYS_FROM[column].year}" for column in held if column in UK_MONTHS_TO and start <= UK_MONTHS_TO[column]}
    years = [str(UK_PAR_TERMS[column]) for column in held]
    if len(held) < 2:
        return "".join(f"{UK_PAR_TERMS[column]}-year yield{later.get(column, '')}" for column in held)
    said = f"{'-, '.join(years[:-1])}- and {years[-1]}-year yields"
    return said + (f" ({', '.join(f'the {UK_PAR_TERMS[column]}-year{since}' for column, since in later.items())})" if later else "")


def two_sources_named(pairs: Iterable[tuple[str, str]], start: pd.Timestamp, end: pd.Timestamp) -> str:
    """Which of the spreads ``pairs`` (terms, "20y") take one term from the published averages and the other from the curve in the dates from ``start`` to ``end``: "20y–10y and 20y–5y"; "" for none.

    The 20-year's with a term whose own days begin in 1979, to the month
    before its own begin: each month's average less the other's of that month.
    """
    begin = {f"{years}y": UK_CURVE_EARLIEST[column].replace(day=1) for column, years in UK_PAR_TERMS.items()}  # a month's figure is dated by its first day
    if start > UK_MONTHS_TO["20-Year"]:
        return ""
    return " and ".join("–".join(pair) for pair in pairs if "20y" in pair and any(begin.get(term, begin["20y"]) < begin["20y"] and end >= begin[term] for term in pair))


def curve_code(column: str) -> str:
    """The name of a curve's term's baked file: the curve and its years, or months (``GLC.REAL.SPOT.10``, ``GLC.NOMINAL.PAR.2``, ``OIS.RATE.3M``)."""
    curve = curve_of(column)
    return curve.code.format(curve.terms[column])


def _sheet_of(curve: Curve, sheets: list[str], workbook: str) -> str:
    """The one sheet of spot yields read: the short end's for a curve by months, where the workbook has one (the swaps' of 2009 to 2015 holds months in its only spot sheet), else the spot curve's."""
    spot = [sheet for sheet in sheets if "spot" in sheet.lower()]
    short = [sheet for sheet in spot if "short" in sheet.lower()]
    found = short if curve.by_months and short else [sheet for sheet in spot if sheet not in short and "spot curve" in sheet.lower()]
    if len(found) != 1:
        raise ValueError(f"{workbook}: expected one sheet of the spot curve, found {sheets}")
    return found[0]


@functools.lru_cache(maxsize=len(CURVES) + 1)
def parse_curve(content: bytes, curve: Curve) -> pd.DataFrame:
    """Read one of the Bank's yield-curve zips: ``curve``'s chart columns, date-indexed.

    Each workbook of the curve holds a sheet of its spot yields: a row of
    its maturities, then a row per day, the date first, an empty cell at a
    maturity with no value (no bonds there that day). A zip with no such
    workbook or sheet, or a sheet with no row of maturities, raises; a month
    with no day yet is no rows. Cached as it is read once for each term: the
    caller's own copy.
    """
    import openpyxl

    rows: dict[pd.Timestamp, dict[float, float]] = {}
    with zipfile.ZipFile(io.BytesIO(content)) as bundle:
        names = [name for name in bundle.namelist() if name.startswith(curve.workbook) and name.endswith(".xlsx")]
        if not names:
            raise ValueError(f"no workbook of the {curve.called} among {bundle.namelist()}")
        for name in names:
            book = openpyxl.load_workbook(io.BytesIO(bundle.read(name)), read_only=True, data_only=True)
            sheet = _sheet_of(curve, book.sheetnames, name)
            places: dict[int, float] | None = None
            for row in book[sheet].iter_rows(values_only=True):
                if places is None:
                    # The row of maturities: numbers after its first cell (2.5, 3 … 25 or 40), which is no day's.
                    if row and not isinstance(row[0], datetime) and sum(isinstance(cell, (int, float)) for cell in row[1:]) > len(UK_REAL_TERMS):
                        places = {place: round(float(cell), 4) for place, cell in enumerate(row) if place and isinstance(cell, (int, float)) and round(float(cell), 4) in curve.points}
                elif row and isinstance(row[0], datetime):
                    values = {point: float(row[place]) for place, point in places.items() if place < len(row) and isinstance(row[place], (int, float))}
                    if values:
                        rows[pd.Timestamp(row[0])] = values
            book.close()
            if places is None:
                raise ValueError(f"{name}: no row of maturities in its sheet {sheet!r}")
    spot = pd.DataFrame.from_dict(rows, orient="index", columns=list(curve.points), dtype=float)
    spot = spot.set_axis(pd.DatetimeIndex(spot.index, name=DATE_COLUMN)).sort_index()
    return curve.made(spot, curve.terms)


def curve_latest(curve: Curve) -> pd.DataFrame:
    """Ask the Bank for the current month's file of its curves: ``curve``'s days so far this month (``parse_curve``)."""
    return parse_curve(uk_get(BOE_LATEST_CURVES_URL).content, curve).copy()


def curve_archive(curve: Curve) -> pd.DataFrame:
    """Ask the Bank for its archive of ``curve``: every finished month (``parse_curve``); for the bake alone, and a copy with no bake."""
    return parse_curve(uk_get(curve.archive).content, curve).copy()


def _bank_holiday(day: pd.Timestamp) -> bool:
    """Whether ``day`` is one of England's holidays that can be a month's last weekday: Good Friday, Easter Monday, the last Mondays of May and August.

    With the weekends they give the last day of the curve in 573 of the 575
    months from 1979-01 to 2026-11; the other two ended with a holiday of one
    year alone (1999-12-31, 2011-04-29).
    """
    easter = pd.Timestamp(day.year, 1, 1) + pd.offsets.Easter()
    return day in (easter - pd.Timedelta(days=2), easter + pd.Timedelta(days=1)) or (
        day.month in (5, 8) and day.dayofweek == 0 and (day + pd.Timedelta(days=7)).month != day.month)


def trading_days_between(last: pd.Timestamp, month: pd.Timestamp) -> pd.DatetimeIndex:
    """The days after ``last`` and before ``month``'s first that the curve must have: the end of a month that the file of the next one does not hold."""
    days = pd.bdate_range(last + pd.Timedelta(days=1), month.replace(day=1) - pd.Timedelta(days=1))
    return days[[not _bank_holiday(day) for day in days]]


def curve_series(column: str) -> pd.Series:
    """Return one term of the Bank's curves, without missing days: its baked history, then the days of the current month's file after it.

    As ``uk_data.iadb_series`` (batch 19.2), but for what the recent part can
    be (``_CURVE_RECENT``). If the Bank fails, the baked history alone, to
    its last date, with a warning. Where the bake lacks days of the months
    before the file's (``trading_days_between``: a copy not updated since, the
    page long after its last Reboot), they are the daily job's newest bake's,
    from GitHub (``baked.newest_bake``); where that lacks some too, the last
    day before them and the first after are in ``attrs[DAYS_MISSING_ATTR]``.
    """
    curve, code = curve_of(column), curve_code(column)
    label = f"Bank of England {code}"

    def answer(start: pd.Timestamp | None) -> pd.Series:
        latest = curve_latest(curve)
        if start is None:
            whole = pd.concat([curve_archive(curve), latest])
            return whole.loc[~whole.index.duplicated(keep="last"), column].sort_index().dropna()
        days = latest[column].dropna()
        last = start + _CURVE_RECENT
        month = days.index[0] if len(days) else pd.Timestamp.now(tz="Europe/London").tz_localize(None).normalize()
        if not len(trading_days_between(last, month)) or not chart_reaches(start):
            return days
        newest = newest_bake(BOE_BAKED_SOURCE, code, label, PUBLISHED_BAKE_OF.format(what="the Bank of England's curves"), newer_after=pd.DateOffset(days=1),
                             drawn_to=days.index[-1] if len(days) else None)
        between = newest.loc[(newest.index >= start) & (newest.index < month.replace(day=1))].dropna()
        last = between.index[-1] if len(between) else last
        if len(days) and len(trading_days_between(last, month)):
            missing.append((last, days.index[0]))
        return pd.concat([between, days])

    missing: list[tuple[pd.Timestamp, pd.Timestamp]] = []
    series = with_recent_part(BOE_BAKED_SOURCE, code, label, answer, _CURVE_RECENT)
    if missing:
        series.attrs[DAYS_MISSING_ATTR] = missing[0]
    return series
