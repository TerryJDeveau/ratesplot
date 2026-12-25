"""China's Ministry of Finance, read by the bake alone (batch 14.3, decisions 271 and 272): no drawing asks the ministry anything.

Terry, 2026-12-24, on what was put to him (the daily job alone reads the
ministry's yield curve, its history once, then one request a day at most, never
a chart being drawn, the ministry named): "Yes, use them"; and on its debt
releases, read the same way, a few pages at a time: "Yes, official debt". So this module is
imported by the bake (``bake``) and the harnesses, never by a module that
draws: ``cn_data`` reads the baked files (``ratesplot/data/mofcn/``), and a
series missing there is left out, with a warning. The notice under the
ministry's pages, read 2026-12-24: "中华人民共和国财政部 版权所有，如需转载，请注明来源"
(all rights reserved; name the source if you reprint). Every figure is baked as
the ministry gives it.

How it is asked (``Asker``): python-requests' own headers, one request at a
time, ``bake_asker.SPACING_SECONDS`` between two, ``bake_asker.REQUESTS_A_RUN`` a
run at most, the curve's among them (its history apart). A refusal (``http.REFUSALS``)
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
* the monthly releases "地方政府债券发行和债务余额情况", the end of each quarter
  alone: what local governments owe, general debt and special debt together,
  which must add up to the total they give, in 亿 (10^8) yuan, baked as yuan. Newer
  ones are found by title in the ministry's list; those of 2017-12 to 2026-09
  are in ``OLDER_RELEASES``, their addresses read in its lists on 2026-12-24. By
  the releases' own note the balances within a year are the local
  governments' statistics; the final accounts differ (2017's by 0.24 %).
* the end of 2016, before the first release, from the final accounts of 2017
  (``YEAR_END_2016``). The ministry's pages of 2016's accounts, with the end of 2015,
  answered 502 at each of three requests on 2026-12-24: that year end is left out.
* the final accounts' yearly note "关于…年地方政府专项债务余额决算的说明": the
  interest paid on local governments' special debt that year, from 2018, the
  first that gives it.
"""
from __future__ import annotations

import html
import io
import re
import urllib.parse
import warnings
from collections.abc import Callable, Iterator
from dataclasses import dataclass

import pandas as pd

from . import bake_asker
from .bake_asker import NotYet
from .cn_data import MOFCN_LOCAL_DEBT, MOFCN_SPECIAL_INTEREST, MOFCN_YIELD_SERIES
from .config import DATE_COLUMN, MOFCN_BUDGET_URL, MOFCN_CURVE_URL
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


# ---------------------------------------------------------------------------
# The debt of local governments, and the interest on their special debt
# ---------------------------------------------------------------------------

YI = 1e8  # 亿, the unit of the ministry's amounts, in yuan
# A quarter's release is out three to six weeks after it ends, a year's final accounts in the July after it: the daily job
# looks from then, on Mondays.
RELEASE_DUE_AFTER_DAYS = 21
ACCOUNTS_DUE_MONTH = 7

# The releases of each quarter's end, by the addresses the ministry's lists gave on 2026-12-24 (none before 2017-12; the ends
# of 2018-Q1, 2018-Q3 and 2019-Q1, for which central government's debt has no figure, are left out). Read once, while the bake lacks them.
_LIST = "http://yss.mof.gov.cn/zhuantilanmu/dfzgl/sjtj/"
_NEW_LIST = "https://zwgls.mof.gov.cn/tjsj/"
OLDER_RELEASES = {
    pd.Timestamp(day): address for day, address in (
        ("2017-12-31", _LIST + "201801/t20180117_2797514.htm"),
        ("2018-06-30", _LIST + "201807/t20180718_2967220.htm"),
        ("2018-12-31", _LIST + "201901/t20190123_3131019.htm"),
        ("2019-06-30", _LIST + "201907/t20190718_3302838.htm"),
        ("2019-09-30", _LIST + "201910/t20191024_3408894.htm"),
        ("2019-12-31", _LIST + "202001/t20200121_3462828.htm"),
        ("2020-03-31", _LIST + "202004/t20200407_3494386.htm"),
        ("2020-06-30", _LIST + "202007/t20200708_3545777.htm"),
        ("2020-09-30", _LIST + "202010/t20201021_3607825.htm"),
        ("2020-12-31", _LIST + "202101/t20210125_3649040.htm"),
        ("2021-03-31", _LIST + "202104/t20210420_3688898.htm"),
        ("2021-06-30", _LIST + "202107/t20210726_3740404.htm"),
        ("2021-09-30", _LIST + "202111/t20211101_3762326.htm"),
        ("2021-12-31", _LIST + "202202/t20220209_3786613.htm"),
        ("2022-03-31", _LIST + "202205/t20220518_3811261.htm"),
        ("2022-06-30", _LIST + "202207/t20220726_3829548.htm"),
        ("2022-09-30", _LIST + "202211/t20221103_3849441.htm"),
        ("2022-12-31", _LIST + "202301/t20230128_3864087.htm"),
        ("2023-03-31", _LIST + "202304/t20230426_3881032.htm"),
        ("2023-06-30", _LIST + "202307/t20230728_3899191.htm"),
        ("2023-09-30", _LIST + "202310/t20231027_3913516.htm"),
        ("2023-12-31", _LIST + "202401/t20240130_3927707.htm"),
        ("2024-03-31", _LIST + "202404/t20240430_3933918.htm"),
        ("2024-06-30", _LIST + "202407/t20240731_3940804.htm"),
        ("2024-09-30", _LIST + "202410/t20241029_3946473.htm"),
        ("2024-12-31", _LIST + "202501/t20250124_3955049.htm"),
        ("2025-03-31", _NEW_LIST + "202511/t20251101_3975521.htm"),
        ("2025-06-30", _NEW_LIST + "202511/t20251101_3975524.htm"),
        ("2025-09-30", _NEW_LIST + "202511/t20251101_3975527.htm"),
        ("2025-12-31", _NEW_LIST + "202601/t20260130_3983021.htm"),
        ("2026-03-31", _NEW_LIST + "202605/t20260508_3989284.htm"),
        ("2026-06-30", _NEW_LIST + "202607/t20260727_3994357.htm"),
        ("2026-09-30", _NEW_LIST + "202610/t20261027_4003589.htm"),
    )
}
# The end of 2016: the tables of 2017's final accounts of general and of special debt, whose first line it is.
YEAR_END_2016 = pd.Timestamp("2016-12-31")
YEAR_END_2016_TABLES = {"一般": _LIST + "201807/t20180717_2963340.htm", "专项": _LIST + "201807/t20180717_2963338.htm"}
# The yearly notes of special debt, by year.
OLDER_NOTES = {
    2018: _LIST + "201907/t20190722_3305545.htm",
    2019: _LIST + "202008/t20200827_3576185.htm",
    2020: "http://yss.mof.gov.cn/2020zyjs/202106/t20210629_3727286.htm",
    2021: _LIST + "202211/t20221103_3849464.htm",
    2022: "http://yss.mof.gov.cn/2022zyjs/202307/t20230714_3896411.htm",
    2023: "http://yss.mof.gov.cn/2023zyjs/202407/t20240716_3939577.htm",
    2024: "http://yss.mof.gov.cn/2024zyjs/202507/t20250715_3967874.htm",
    2025: "http://yss.mof.gov.cn/2025zyjs/202607/t20260715_3993576.htm",
}

_AMOUNT = r"(\d+(?:\.\d+)?)"
# "亿" alone after the total: the release of 2026-03 leaves the 元 out there, by its reprint (中新经纬; the page itself is the daily job's to read).
_BALANCE = re.compile(
    r"截至(20\d\d)年(?:(\d{1,2})月)?末，全国地方政府债务余额" + _AMOUNT + "亿元?.{0,60}?其中，一般债务" + _AMOUNT + "亿元，专项债务" + _AMOUNT + "亿元"
)
_RELEASE = re.compile(r"(20\d\d)年(?:(\d{1,2})月)?地方政府债券发行和债务余额情况")


def _decoded(page: bytes) -> str:
    """A page of the ministry's as text, without its scripts."""
    return re.sub(r"(?is)<(script|style)\b.*?</\1>", "", page.decode("utf-8"))


def _words(piece: str) -> str:
    """The words of a piece of a page: its tags, its spaces, which cut its figures ("54823 1 亿"), and its marks of notes ("[①]") taken out, its commas the Chinese one."""
    return re.sub(r"\s+|\[[^\]]{0,3}\]", "", html.unescape(re.sub(r"<[^>]*>", "", piece))).replace(",", "，")


def parse_local_debt(page: bytes, quarter: pd.Timestamp) -> float:
    """What local governments owed on ``quarter``'s last day, in yuan, from its monthly release: "截至2026年9月末，全国地方政府债务余额606539亿元。其中，一般债务180769亿元，专项债务425770亿元".

    The release of another month, a page without the sentence (its own words quoted, since the daily job alone may read
    it), or a general and a special debt that don't add up to the total (but for the unit each is rounded to) raises.
    """
    words = _words(_decoded(page))
    found = _BALANCE.search(words)
    if found is None:
        near = re.search(r".{0,12}地方政府债务余额\d.{0,60}", words)
        raise ValueError(f"the release of {quarter:%Y-%m} gives no balance of local governments' debt as known: " + (near[0] if near else f"{len(words)} characters without one"))
    if (int(found[1]), int(found[2] or 12)) != (quarter.year, quarter.month):
        raise ValueError(f"expected the release of {quarter:%Y-%m}, found the balance of {found[1]}-{found[2] or 12}")
    total, general, special = (float(found[place]) for place in (3, 4, 5))
    if abs(general + special - total) > 1:
        raise ValueError(f"the balance of {quarter:%Y-%m}: {general:g} and {special:g} don't add up to {total:g}")
    return round(total * YI)


def parse_opening_balance(page: bytes, kind: str, year: int) -> float:
    """The balance local governments' debt of ``kind`` ("一般" general, "专项" special) had at the end of the year before, in yuan, from ``year``'s final accounts' table of it: its first line, "一、2016年末地方政府一般债务余额实际数".

    Checked by the table's own arithmetic: that, more what was issued, less what was repaid, is the year's own end.
    """
    cells = [_words(cell) for cell in re.split(r"(?i)</t[dh]>", _decoded(page))]

    def figure(label: str) -> float:
        place = next((at for at, cell in enumerate(cells) if re.search(label, cell)), None)
        figures = [cell for cell in cells[place + 1 : place + 3] if re.fullmatch(_AMOUNT, cell)] if place is not None else []
        if len(figures) != 1:
            raise ValueError(f"the table of {year}'s {kind} debt has no one figure of {label}")
        return float(figures[0])

    opening, issued, repaid, closing = (figure(label) for label in (
        rf"{year - 1}年末地方政府{kind}债务余额实际数$", rf"{year}年地方政府{kind}债务发行额$", rf"{year}年地方政府{kind}债务还本额$",
        rf"{year}年末地方政府{kind}债务余额实际数$"))
    if abs(opening + issued - repaid - closing) > 0.02:
        raise ValueError(f"the table of {year}'s {kind} debt: {opening:g} + {issued:g} - {repaid:g} is not {closing:g}")
    return round(opening * YI)


def parse_special_interest(page: bytes, year: int) -> float:
    """The interest local governments paid on their special debt in ``year``, in yuan, from its final accounts' note ("付息支出8351.57亿元"); another year's note, or one without the figure, raises."""
    words = _words(_decoded(page))
    if f"关于{year}年地方政府专项债务余额决算的说明" not in words:
        raise ValueError(f"the page is not {year}'s note of local governments' special debt")
    figures = re.findall("付息支出" + _AMOUNT + "亿元", words)
    if len(figures) != 1:
        raise ValueError(f"{year}'s note of special debt gives {len(figures)} figures of interest")
    return round(float(figures[0]) * YI)


def _links(page: bytes, address: str) -> Iterator[tuple[str, str]]:
    """Each link of a page at ``address``: its words, and where it goes."""
    for found in re.finditer(r'(?is)<a\b[^>]*?href="([^"]+)"[^>]*>(.*?)</a>', _decoded(page)):
        yield _words(found[2]), urllib.parse.urljoin(address, html.unescape(found[1]))


def release_address(page: bytes, address: str, quarter: pd.Timestamp) -> str:
    """The address of the release of ``quarter``'s last month in the ministry's list of them (``page``, at ``address``); ``NotYet`` where it isn't there."""
    for words, goes_to in _links(page, address):
        named = _RELEASE.fullmatch(words)
        if named is not None and (int(named[1]), int(named[2] or 12)) == (quarter.year, quarter.month):
            return goes_to
    raise NotYet(f"the release of {quarter:%Y-%m} is not out")


def accounts_address(page: bytes, year: int) -> str:
    """The address of the page that lists ``year``'s final accounts, linked from the budget department's front page ("2025年全国财政决算"); ``NotYet`` where it isn't there."""
    for words, goes_to in _links(page, MOFCN_BUDGET_URL):
        if words in (f"{year}年全国财政决算", f"{year}年中央财政决算"):
            return goes_to
    raise NotYet(f"the final accounts of {year} are not out")


def note_address(page: bytes, address: str, year: int) -> str:
    """The address of ``year``'s note of local governments' special debt in the list of its final accounts (``page``, at ``address``)."""
    for words, goes_to in _links(page, address):
        if words.startswith(f"关于{year}年地方政府专项债务余额决算的说明"):
            return goes_to
    raise NotYet(f"the note of {year}'s special debt is not out")


def newest_release(today: pd.Timestamp) -> pd.Timestamp:
    """The last quarter's end whose release can be out on ``today`` (``RELEASE_DUE_AFTER_DAYS``)."""
    return today - pd.Timedelta(days=RELEASE_DUE_AFTER_DAYS - 1) - pd.offsets.QuarterEnd(1)


def dated(code: str, day: pd.Timestamp, value: float) -> dict[str, pd.Series]:
    """One figure of file ``code`` (``MOFCN_LOCAL_DEBT``, ``MOFCN_SPECIAL_INTEREST``) as a series of it."""
    assert code in (MOFCN_LOCAL_DEBT, MOFCN_SPECIAL_INTEREST), code
    return {code: pd.Series([value], index=pd.DatetimeIndex([day], name=DATE_COLUMN), dtype=float, name=code)}
