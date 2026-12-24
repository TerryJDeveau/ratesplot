"""China's Ministry of Finance, read by the bake alone (batch 14.3, decision 271): no drawing asks the ministry anything.

Terry, 2026-12-24, on what was put to him (the daily job alone reads the
ministry's pages, its history once, then one request a day at most, never a
chart being drawn, the ministry named): "Yes, use them". So this module is
imported by the bake (``bake``) and the harnesses, never by a module that
draws: ``cn_data`` reads the baked files (``ratesplot/data/mofcn/``), and a
series missing there is left out, with a warning. The notice under the
ministry's pages, read 2026-12-24: "中华人民共和国财政部 版权所有，如需转载，请注明来源"
(all rights reserved; name the source if you reprint). Every figure is baked as
the ministry gives it.

How it is asked (``Asker``): python-requests' own headers, one request at a
time, ``bake_asker.SPACING_SECONDS`` between two. A refusal (``http.REFUSALS``)
is taken as no: the run asks nothing more, by this way or another, every file
stays as it was, and the series asked for fail, so that the daily job's run is
marked failed and someone takes the ministry out of it. An answer that is not
as this module knows it raises: no cell is guessed.

What is read, each term under the name of its baked file (``cn_data.MOFCN_...``):

* the MOF-China Government Bond Yield Curve, daily from 2006-03-01, at nine
  terms from 3 months to 30 years, in percent to two decimals: the ministry's
  own curve, worked out for it by the central depository (ChinaBond) from
  quotes, deals and issue prices, brought up to date at about 17:30 in Beijing
  each trading day (its instruction, read 2026-12-24). A request gives a year at
  most, as its page does. Days worked at a weekend, to make up for a holiday,
  are in it.
"""
from __future__ import annotations

import io
import re
import warnings
from collections.abc import Callable, Iterator
from dataclasses import dataclass

import pandas as pd

from . import bake_asker
from .cn_data import MOFCN_YIELD_SERIES
from .config import DATE_COLUMN, MOFCN_CURVE_URL
from .http import mofcn_get

# The curve's first day, and the most days one request may span, both ends counted (the page refuses 365 days or more
# from the first to the last: "The download period has to be in one year").
CURVE_FROM = pd.Timestamp("2006-03-01")
CURVE_SPAN_DAYS = 365
# The days before the bake's last that the daily job asks again, so that a day corrected meanwhile arrives; longer than
# the longest holiday, so that an answer always holds a day the bake knows.
CURVE_OVERLAP_DAYS = 14
# The requests the whole history may take, by hand, once (21 were enough on 2026-12-24).
HISTORY_REQUESTS = 25
# From this hour in Beijing on, the day's curve is taken as published (at about 17:30).
CURVE_TIMEZONE = "Asia/Shanghai"
CURVE_PUBLISHED_HOUR = 18

# The workbook's header, its terms in their order as ``cn_data``'s files name them ("YIELD.3M"): the order the header has.
_CURVE_HEADER = ("Date", "3Mo", "6Mo", "1Yr", "2Yr", "3Yr", "5Yr", "7Yr", "10Yr", "30Yr")
_CURVE_CODES = tuple(MOFCN_YIELD_SERIES.values())
_CURVE_DAY = re.compile(r"20\d\d-\d\d-\d\d")
_CURVE_YIELD = re.compile(r"-?\d{1,2}\.\d\d")


@dataclass
class Asker(bake_asker.Asker):
    """The run's requests of the ministry (``bake_asker.Asker``)."""

    get: Callable[[str], bytes] = lambda url: mofcn_get(url).content


def newest_curve_day(now: pd.Timestamp) -> pd.Timestamp:
    """The last day whose curve can be out at ``now`` (UTC): Beijing's today from ``CURVE_PUBLISHED_HOUR`` on, else its yesterday."""
    beijing = now.tz_convert(CURVE_TIMEZONE)
    return beijing.tz_localize(None).normalize() - pd.Timedelta(days=int(beijing.hour < CURVE_PUBLISHED_HOUR))


def curve_spans(first: pd.Timestamp, last: pd.Timestamp) -> Iterator[tuple[pd.Timestamp, pd.Timestamp]]:
    """The days from ``first`` to ``last`` cut into spans one request may ask (``CURVE_SPAN_DAYS``)."""
    while first <= last:
        end = min(first + pd.Timedelta(days=CURVE_SPAN_DAYS - 1), last)
        yield first, end
        first = end + pd.Timedelta(days=1)


def curve_url(first: pd.Timestamp, last: pd.Timestamp) -> str:
    """The address of the curve from ``first`` to ``last``."""
    return MOFCN_CURVE_URL.format(first=first, last=last)


def parse_curve(content: bytes, first: pd.Timestamp, last: pd.Timestamp) -> pd.DataFrame:
    """The curve from ``first`` to ``last``, from the ministry's workbook: a column a term, named as its file ("YIELD.10Y"), in percent, each day dated by itself.

    One sheet, a header (``_CURVE_HEADER``), then a row a day, the newest
    first, every cell text: ``2026-12-23``, and yields of two decimals. Any
    other header, a cell missing or written otherwise, a day twice, out of
    order or outside the days asked raises.
    """
    import openpyxl  # in requirements.txt (Export chart's workbooks); only the bake reads these

    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)  # "Workbook contains no default style"
        book = openpyxl.load_workbook(io.BytesIO(content), data_only=True)
    (sheet,) = book
    header, *rows = list(sheet.iter_rows(values_only=True))
    if tuple(header) != _CURVE_HEADER:
        raise ValueError(f"expected the ministry's curve, its columns {list(_CURVE_HEADER)}, found {list(header)}")
    if not rows:
        raise ValueError(f"the ministry's curve holds no day from {first:%Y-%m-%d} to {last:%Y-%m-%d}")
    for row in rows:
        if not all(isinstance(cell, str) for cell in row) or not _CURVE_DAY.fullmatch(row[0]) or not all(map(_CURVE_YIELD.fullmatch, row[1:])):
            raise ValueError(f"a row of the ministry's curve that is not a day and nine yields: {row}")
    days = pd.DatetimeIndex(pd.to_datetime([row[0] for row in rows], format="%Y-%m-%d"), name=DATE_COLUMN)
    if not (days[:-1] > days[1:]).all() or days[0] > last or days[-1] < first:
        raise ValueError(f"the days of the ministry's curve are not in order, each once, from {first:%Y-%m-%d} to {last:%Y-%m-%d}")
    return pd.DataFrame([[float(cell) for cell in row[1:]] for row in rows], index=days, columns=list(_CURVE_CODES)).iloc[::-1]
