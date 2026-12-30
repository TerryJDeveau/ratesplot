"""The quarterly results of TSMC and ASML, whose quarters are not in the SEC's tables of facts, read from their releases for the bake alone (14.1; ``companies_sources`` puts twelve months together from them).

A foreign company files its quarter's results as a report of form 6-K, among many others of that form (monthly sales, meetings, the full
statements). The likeliest are asked first, by the days since the quarter's end, their size and their name (``_likely``), and none is believed
before its own text names the quarter. Measured 2026-12-30 (``G:\\Research\\Claude\\ratesplot_b141\\foreign``, whose NOTES.md says what was read and
how it was checked): each of the 48 quarters of 2020-12 to 2026-09 found, by two requests beyond the list of filings; the same figures as the
later filings that repeat them, 58 of 58.

* **TSMC**: its release's first exhibit. A share here is one in New York, five of its own. Its earnings are the U.S. dollars it states itself "per
  ADR unit", its revenue "In US dollars"; the average diluted shares are its own common ones. ⚠ The SEC's tables hold its years alone and by
  other rules (IFRS; its quarters go by Taiwan's, 45.25 dollars of Taiwan a share for 2024 against 44.67): the two are never mixed.
* **ASML**: the exhibit of its summary statements by U.S. rules, in euro, with the year to date and the year before beside the quarter. Its quarters end
  on the Sunday nearest the calendar's.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from html import unescape
from typing import NamedTuple

import pandas as pd

# A company's results are filed this many days after its quarter's end: TSMC's 12 to 21, ASML's 13 to 29.
_FILED_FROM_DAYS, _FILED_BY_DAYS = 8, 45
# How many filings of those days are opened before the quarter is taken as not out yet.
_FILINGS_TRIED = 4
# A quarter's end on its statement is this near the calendar's.
_NEAR_THE_CALENDARS_DAYS = 8
# The sentence of a release and its table give the same revenue, the one rounded to 10 million dollars of Taiwan.
_SENTENCE_AND_TABLE_AGREE = 0.006
_MONTHS = {name: place + 1 for place, name in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split())}

Span = tuple[pd.Timestamp, pd.Timestamp]  # the day before it begins, the day it ends


class Result(NamedTuple):
    """What a release states of a span: earnings of a share in New York, revenue, and the average diluted shares, in shares in New York."""

    earnings: float
    revenue: float
    shares: float


def plain(page: str) -> str:
    """A document as one line of plain text, a loss still in brackets and its closing one joined to the number."""
    page = re.sub(r"(?is)<(script|style|ix:header).*?</\1>|<!--.*?-->|<sup\b.*?</sup>", " ", page)
    page = re.sub(r"[\u2010-\u2015\ufffd]", "-", unescape(re.sub(r"<[^>]+>", " ", page)))
    return re.sub(r"(\d) \)", r"\1)", re.sub(r"\s+", " ", page))


def _value(text: str) -> float:
    return (-1.0 if text[0] in "(-" else 1.0) * float(re.sub(r"[^\d.]", "", text))


def _scaled(figure: str, unit: str) -> float:
    return _value(figure) * {"b": 1e9, "tr": 1e12}[unit]


def tsmc_result(text: str, end: pd.Timestamp) -> dict[Span, Result] | None:
    """TSMC's quarter ended on ``end`` from its release (``plain``); None where it is another quarter's or no release of results. Raises where its sentence and its table disagree, or a figure is missing."""
    name = f"{end.quarter}Q{end.year % 100:02d}"
    if not re.search(rf"\b{name}\b(?=.{{0,200}}?\b[1-4]Q\d\d\b.{{0,200}}?\b[1-4]Q\d\d\b.{{0,120}}?Net (?:sales|revenue))", text, re.I):
        return None
    table = text[re.search(rf"\b{name}\b(?=.{{0,200}}?\b[1-4]Q\d\d\b.{{0,200}}?\b[1-4]Q\d\d\b.{{0,120}}?Net (?:sales|revenue))", text, re.I).start():]
    revenue = re.search(r"Net (?:sales|revenue)\D{0,40}?(\d{1,3}(?:,\d{3})+)(?![.\d])", table, re.I)
    sentence = re.search(r"revenue of NT\$ ?([\d.,]*\d) (b|tr)illion", text)
    earned = re.search(r"\(US\$ ?(\(?-?\d+\.\d+\)?) per AD[RS] unit\)", text)
    dollars = re.search(r"In US dollars, (?:\w+ )?quarter revenue was (?:US)?\$ ?([\d.,]*\d) (b|tr)illion", text)
    shares = re.search(r"Based on ([\d,]+) million", text)
    if not (revenue and sentence and earned and dollars and shares):
        raise ValueError(f"TSMC's release of {name} is worded otherwise: its revenue, its earnings per ADR unit or its shares are not found")
    if abs(_scaled(*sentence.groups()) / (_value(revenue.group(1)) * 1e6) - 1.0) > _SENTENCE_AND_TABLE_AGREE:
        raise ValueError(f"TSMC's release of {name}: its first sentence says {sentence.group(0)}, its table {revenue.group(1)} million")
    span = end - pd.offsets.QuarterEnd(), end
    return {span: Result(_value(earned.group(1)), _scaled(*dollars.groups()), _value(shares.group(1)) * 1e6 / TSMC_SHARES_IN_ONE)}


TSMC_SHARES_IN_ONE = 5.0  # its own common shares in one in New York


def _columns(head: str) -> list[tuple[pd.Timestamp, int]]:
    """The columns of ASML's statement by its heading, "Three months ended, Nine months ended, Sep 28, Sep 27, ... 2025 2026": the end of each and its months."""
    lengths = [{"three": 3, "six": 6, "nine": 9, "twelve": 12}[word.lower()] for word in re.findall(r"(?i)\b(three|six|nine|twelve) months? ended", head)]
    days = re.findall(r"(?i)\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.? (\d{1,2})\b", head)
    years = re.findall(r"\b(20\d\d)\b", head)
    if days and len(days) < len(years):
        days = [day for day in days for _each in range(len(years) // len(days))]
    if not lengths or not days or len(years) < len(days) or len(days) % len(lengths):
        return []
    each = len(days) // len(lengths)
    return [(pd.Timestamp(int(year), _MONTHS[month[:3].lower()], int(day)), lengths[place // each]) for place, ((month, day), year) in enumerate(zip(days, years))]


def _row(text: str, label: str, wanted: int, *, a_share: bool = False) -> list[float]:
    """The first ``wanted`` figures after ``label``, to the next word; a small whole number is a note's and passed over."""
    found = re.search(label, text)
    figures: list[float] = []
    for word in re.findall(r"\(?-?\d[\d,]*(?:\.\d+)?\)?|[A-Za-z]{4,}", text[found.end():found.end() + 300]) if found else ():
        if word[0].isalpha() or len(figures) == wanted:
            break
        word = word.rstrip(",")
        if re.search(r"\.\d\d", word) if a_share else re.search(r"\.\d|\d,\d{3}|\d{3}", word):
            figures.append(_value(word))
    return figures


def asml_result(text: str, end: pd.Timestamp) -> dict[Span, Result] | None:
    """Every column of ASML's summary statement of operations by U.S. rules (``plain``) whose newest quarter ended about ``end``; None where the exhibit is another, or by international rules. Raises where a row lacks a figure."""
    if re.search(r"IFRS|International Financial", text[:600]):
        return None
    for heading in re.finditer(r"(?i)three months? ended", text):
        table = text[heading.start():heading.start() + 4500]
        first = re.search(r"(?i)net (?:system )?sales (?=\(?\d)", table[:420])
        if not first or not re.search(r"(?i)used in computing", table):
            continue
        columns = _columns(table[:first.start()])
        if not any(months == 3 and abs((day - end).days) <= _NEAR_THE_CALENDARS_DAYS for day, months in columns):
            continue
        thousands = re.search(r"(?i)in thousands", table[:420]) is not None
        counted = table[re.search(r"(?i)used in computing", table).end():]
        revenue = _row(table, r"(?i)total net sales(?= \(?\d)", len(columns)) or _row(table, r"(?i)net sales(?= \(?\d)", len(columns))
        earned = _row(table, r"(?i)Diluted net (?:income|loss)[^\d(]*(?:\(loss\)[^\d(]*)?", len(columns), a_share=True)
        shares = _row(counted, "Diluted", len(columns))
        if not len(revenue) == len(earned) == len(shares) == len(columns):
            raise ValueError(f"ASML's statement to {end:%Y-%m-%d} is laid out otherwise: {len(columns)} columns, {len(revenue)} of revenue, {len(earned)} of earnings a share, {len(shares)} of shares")
        in_thousands = thousands or re.search(r"(?i)in thousands", counted[:60]) is not None
        found = {}
        for (day, months), taken, earning, count in zip(columns, revenue, earned, shares):
            # It begins the day after a quarter ended, whose own day, a Sunday, is within days of the calendar's (``companies_sources.SAME_DATE_DAYS``).
            calendars = (day - pd.Timedelta(days=_NEAR_THE_CALENDARS_DAYS)).to_period("Q").end_time.normalize()
            found[calendars - pd.offsets.MonthEnd(months), day] = Result(earning, taken * (1e3 if thousands else 1e6), count * (1e3 if in_thousands else 1e6))
        return found
    return None


RELEASES: dict[str, Callable[[str, pd.Timestamp], dict[Span, Result] | None]] = {"TSM": tsmc_result, "ASML": asml_result}


def _likely(code: str, days: int, size: int, name: str) -> int:
    """How likely a report of form 6-K holds a quarter's results, by the list of filings alone. TSMC's, with its slides, 0.7 to 4 MB, beside a month's revenue of 0.1 MB and the full statements of 3 to 11 after 45 days; ASML's 2.5 to 17 MB and named for the quarter, its yearly report 70 MB or more."""
    if code == "TSM":
        told = re.search(r"(?i)20\d{6}x?6k|6k_20\d{6}", name) is not None
        other = re.search(r"(?i)revenue|month|board|fsx|dividend|agm", name) is not None
        return 3 * (400_000 < size < 4_500_000) + 2 * (10 <= days <= 24) + told - 3 * other
    told = re.search(r"(?i)quarter|q[1-4]", name) is not None
    other = re.search(r"(?i)annual|agm", name) is not None
    return 3 * (1_500_000 < size < 20_000_000) + 2 * (10 <= days <= 30) + 2 * told - 3 * other


def _exhibits(code: str, index: str, document: str) -> list[str]:
    """The exhibits of a filing by its index page, the likeliest first."""
    files = re.findall(r'(?is)href="[^"]*/([^"/]+\.(?:htm|txt))"[^>]*>[^<]*</a>.*?</td>\s*<td[^>]*>\s*([^<]*?)\s*</td>', index)
    found = [name for name, kind in files if kind.upper().startswith("EX")] or [document]
    if code == "ASML":
        found.sort(key=lambda name: (re.search(r"(?i)financial.?statement", name) is None or "ifrs" in name.lower(), re.search(r"(?i)press|presentation|interim", name) is not None))
    return found[:2 if code == "TSM" else 4]


def quarter_result(code: str, end: pd.Timestamp, recent: dict[str, list], folder: str, ask: Callable[[str], str]) -> tuple[dict[Span, Result], pd.Timestamp] | None:
    """What ``code``'s release for the calendar's quarter ``end`` states, and the day it was filed; None where it isn't out. ``recent``: the company's newest filings as the SEC lists them; ``folder``: their address, "{number}" the filing's; ``ask``: a page's text."""
    found = []
    for form, filed, size, number, document in zip(recent["form"], recent["filingDate"], recent["size"], recent["accessionNumber"], recent["primaryDocument"]):
        days = (pd.Timestamp(filed) - end).days
        if form in ("6-K", "6-K/A") and _FILED_FROM_DAYS <= days <= _FILED_BY_DAYS:
            found.append((form != "6-K", -_likely(code, days, size, document), days, filed, number, document))
    for *_order, filed, number, document in sorted(found)[:_FILINGS_TRIED]:
        at = folder.format(number=number.replace("-", ""))
        for name in _exhibits(code, ask(f"{at}/{number}-index.htm"), document):
            if (result := RELEASES[code](plain(ask(f"{at}/{name}")), end)) is not None:
                return result, pd.Timestamp(filed)
    return None


def last_year(code: str, today: pd.Timestamp, recent: dict[str, list], folder: str, ask: Callable[[str], str]) -> list[tuple[dict[Span, Result], pd.Timestamp]]:
    """The newest quarter's release and the three before it, newest first; ``json`` lists, as ``quarter_result`` takes them. Empty where the newest quarter that may be out is not: nothing else is asked for then."""
    newest = (today - pd.Timedelta(days=_FILED_FROM_DAYS)).to_period("Q").start_time.normalize() - pd.Timedelta(days=1)
    first = quarter_result(code, newest, recent, folder, ask)
    if first is None:
        return []
    results = [first]
    for back in range(1, 4):
        end = newest - pd.offsets.QuarterEnd(back)
        before = quarter_result(code, end, recent, folder, ask)
        if before is None:
            raise ValueError(f"{code}'s release for the quarter to {end:%Y-%m-%d} is not found among its filings")
        results.append(before)
    return results


def filings_listed(page: str) -> dict[str, list]:
    """The newest filings of a company, from the SEC's list of them."""
    return json.loads(page)["filings"]["recent"]
