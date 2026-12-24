"""The Reserve Bank of India's pages, read by the bake alone (batch 14.3, decision 264, India's second stage): no drawing asks the Bank anything.

Terry, 2026-12-24, on what was put to him (the daily job alone reads the
Bank, a few pages a run, never a chart being drawn): "use RBI in the way that
you stipulated". So this module is imported by the bake (``bake``) and the
harnesses, never by a module that draws: ``in_data`` reads the baked files
(``ratesplot/data/rbi/``), and a series missing there is left out, with a
warning. The Bank's terms (https://www.rbi.org.in/Scripts/Disclaimer.aspx, read
2026-12-24): its material "may be reproduced accurately and without
modification, subject to appropriate acknowledgement", but for third parties'
(the FBIL's and the CCIL's tables are not taken). Every figure is baked as the
Bank gives it, crore as rupees (ten million) and nothing else changed.

How it is asked (``Asker``): python-requests' own headers, one request at a
time, ``SPACING_SECONDS`` between two, ``REQUESTS_A_RUN`` a run at most; what
is left is asked by the next run. A refusal (``http.REFUSALS``) is taken as no:
the run asks nothing more, by this way or another, every file not read yet stays
as it was, and the series asked for fail, so that the daily job's run is marked
failed and someone takes the Bank out of it. A page that is not as this module
knows it, a cell that is not a figure or a mark for none among them, raises: no
cell is guessed.

What is read, each under the name of its baked file (``in_data.RBI_...``):

* the Handbook of Statistics on the Indian Economy, a new edition each summer,
  its tables found by title on the page that lists them, since each edition
  has new numbers: month-end yields of government securities by years left
  (the last four fiscal years), the call money rate's monthly average, the
  interest general government, the Centre and the states pay, and what the
  Centre and the states owe. Older editions, in ``OLDER_PAGES``, were read once,
  2026-12-24, for the months before the newest's first.
* the Weekly Statistical Supplement's "Ratios and Rates": the policy repo rate
  at the end of each of the last five weeks, for the days the BIS lacks yet.
* the monthly "Lending and Deposit Rates of Scheduled Commercial Banks": the
  workbook's rate on fresh housing loans, every month from 2020-04 in each.
"""
from __future__ import annotations

import html
import io
import re
import shutil
import subprocess
import tempfile
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from .config import DATE_COLUMN, RBI_DOCUMENTS_URL, RBI_PAGES_URL
from .http import SourceRefused, rbi_get
from .in_data import (
    RBI_CALL_RATE,
    RBI_DEBT_SERIES,
    RBI_HOUSING_LOANS,
    RBI_INTEREST_SERIES,
    RBI_REPO_RATE,
    RBI_YIELD_SERIES,
)

SPACING_SECONDS = 8
REQUESTS_A_RUN = 6
CRORE = 1e7  # the unit of the Bank's amounts, in rupees
# The page that lists the Handbook's tables, and one table's page; the supplement of one Friday, and one of its tables; the
# year's releases of lending rates, and one release. A document's address is in the release.
HANDBOOK_LIST = RBI_PAGES_URL + "AnnualPublications.aspx?head=Handbook%20of%20Statistics%20on%20Indian%20Economy"
TABLE_PAGE = RBI_PAGES_URL + "PublicationsView.aspx?id={id}"
SUPPLEMENT_PAGE = RBI_PAGES_URL + "WSSViewDetail.aspx?TYPE=Basic&PARAM1={day:%m/%d/%Y}"
SUPPLEMENT_TABLE_PAGE = RBI_PAGES_URL + "WSSView.aspx?Id={id}"
LENDING_LIST = RBI_PAGES_URL + "Pr_DataRelease.aspx?SectionID=369&DateFilter=Year"
RELEASE_PAGE = RBI_PAGES_URL + "BS_PressReleaseDisplay.aspx?prid={id}"

# The Handbook's tables read, by the titles the list gives them (their numbers change with the edition).
YIELDS_TITLE = "Month-end Yield of SGL Transactions in Government Dated Securities for Various Maturities"
CALL_TITLE = "Weighted Average Call Money Rates"
GENERAL_TITLE = "Receipts and Disbursements of Central and State Governments"
CENTRE_TITLE = "Major Heads of Expenditure of the Central Government"
STATES_TITLE = "Expenditure Pattern of the State Governments"
LIABILITIES_TITLE = "Combined Liabilities of the Central and State Governments"
SUPPLEMENT_TITLE = "Ratios and Rates"
LENDING_TITLE = "Lending and Deposit Rates of Scheduled Commercial Banks"

_MONTHS = ("Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec", "Jan", "Feb", "Mar")
_NO_FIGURE = frozenset({"", "-", "–", ".", "..", "…", "..."})
_FIGURE = re.compile(r"-?\d[\d,]*(\.\d+)?")
_FISCAL_YEAR = re.compile(r"((?:19|20)\d\d)-(\d\d)\b\s*(.*)")


class Budget(Exception):
    """This run has made its ``REQUESTS_A_RUN``: the rest waits for the next."""


class NotYet(Exception):
    """The Bank has not published the next figures yet: nothing to read, and no failure."""


@dataclass
class Asker:
    """The run's requests of the Bank: spaced, counted, and none after a refusal."""

    get: Callable[[str], bytes] = lambda url: rbi_get(url).content
    pause: Callable[[float], None] = time.sleep
    asked: list[str] = field(default_factory=list)
    refused: str | None = None
    _last: float | None = None

    def left(self) -> int:
        return 0 if self.refused else REQUESTS_A_RUN - len(self.asked)

    def __call__(self, url: str) -> bytes:
        if self.refused:
            raise SourceRefused(self.refused)
        if not self.left():
            raise Budget(f"left for the next run ({REQUESTS_A_RUN} requests made)")
        if self._last is not None:
            self.pause(max(0.0, self._last + SPACING_SECONDS - time.monotonic()))
        self.asked.append(url)
        try:
            return self.get(url)
        except SourceRefused as exc:
            self.refused = str(exc)
            raise
        finally:
            self._last = time.monotonic()


# ---------------------------------------------------------------------------
# Tables
# ---------------------------------------------------------------------------


def _text(piece: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]*>", " ", piece))).strip()


def table_rows(page: bytes) -> list[list[str]]:
    """Every table row of one of the Bank's pages, as its cells' text (cut at the tags: the pages are not well-formed)."""
    rows = []
    for row in re.split(r"(?i)<tr\b", page.decode("utf-8", "replace"))[1:]:
        rows.append([_text("<" + re.split(r"(?i)</(?:t[dhr]|table)\b", cell)[0]) for cell in re.split(r"(?i)<t[dh]\b", row)[1:]])
    return rows


def _titled(page: bytes, title: str) -> list[list[str]]:
    """A Handbook table's rows, its page checked to be the table called ``title``."""
    rows = table_rows(page)
    if not any(re.fullmatch(r"(?i)Table \d+ ?: ?" + re.escape(title), cell) for row in rows for cell in row):
        raise ValueError(f"the page is not the Handbook's table {title!r}")
    return rows


def _figure(cell: str) -> float | None:
    """A cell's figure, None for one of the Bank's marks for none; anything else raises."""
    if cell in _NO_FIGURE:
        return None
    if not _FIGURE.fullmatch(cell):
        raise ValueError(f"a cell that is not a figure: {cell[:40]!r}")
    return float(cell.replace(",", ""))


def _fiscal_year(cell: str) -> tuple[int, str] | None:
    """("2024-25 RE") -> (2024, "RE"): a fiscal year, April to March, by the year it begins in, and what is written after it; None for another text."""
    found = _FISCAL_YEAR.fullmatch(cell)
    if found is None:
        return None
    begins = int(found[1])
    if int(found[2]) != (begins + 1) % 100:
        raise ValueError(f"not a fiscal year: {cell!r}")
    return begins, found[3]


def _month(begins: int, place: int) -> pd.Timestamp:
    """The first day of the ``place``th month (0: April) of the fiscal year beginning in ``begins``."""
    return pd.Timestamp(begins + (place >= 9), (place + 3) % 12 + 1, 1)


def _header(rows: list[list[str]], *cells: str) -> int:
    """The place of the header row that begins with ``cells``; one of the Bank's tables that has none raises."""
    for place, row in enumerate(rows):
        if len(row) >= len(cells) and all(cell.rstrip(".") == wanted for cell, wanted in zip(row, cells)):
            return place
    raise ValueError(f"no header row {' | '.join(cells)[:90]!r}")


def _monthly(found: dict[pd.Timestamp, float], name: str) -> pd.Series:
    if not found:
        raise ValueError(f"no figure of {name}")
    index = pd.DatetimeIndex(list(found), name=DATE_COLUMN)
    return pd.Series(list(found.values()), index=index, dtype=float).sort_index().rename(name)


def parse_yields(page: bytes) -> dict[str, pd.Series]:
    """The month-end yields of the terms read (``in_data.RBI_YIELD_SERIES``), by code, from the Handbook's page: percent, each month dated by its first day; a month without one left out."""
    rows = _titled(page, YIELDS_TITLE)
    rows = rows[_header(rows, "Term to maturity (in years)", *_MONTHS) :]
    cells: list[tuple[int | None, list[str]]] = []
    begins = None
    for row in rows:
        year = _fiscal_year(row[0]) if row else None
        if year is not None:
            begins = year[0]
        elif begins is not None and row and re.fullmatch(r"\d{1,2}", row[0]) and row[1:3] != ["2", "3"]:  # not the columns' numbers
            cells.append((begins, row))
    return _yields(cells)


def parse_yields_text(text: str) -> dict[str, pd.Series]:
    """The same from an old edition's PDF, as ``pdftotext -raw`` gives it: a year on a line of its own, then a line a maturity, its twelve months.

    A line of fewer, the last year's (its first months alone, no mark for
    the others), is left out: which months they are is not written.
    """
    if YIELDS_TITLE.split(" in ")[0].split("Yield ")[1].upper() not in re.sub(r"\s+", " ", text).upper():
        raise ValueError(f"the document is not the Handbook's table of yields ({YIELDS_TITLE!r})")
    cells: list[tuple[int | None, list[str]]] = []
    begins, short = None, set()
    for line in text.splitlines():
        words = line.split()
        year = _fiscal_year(words[0]) if len(words) == 1 else None
        if year is not None:
            begins = year[0]
        elif begins is not None and len(words) > 2 and re.fullmatch(r"\d{1,2}", words[0]) and words[1:3] != ["2", "3"]:
            if all(word in _NO_FIGURE or _FIGURE.fullmatch(word) for word in words[1:]):
                cells.append((begins, words))
                if len(words) != 13:
                    short.add(begins)
    if short - {begins}:
        raise ValueError(f"years with lines of other than twelve months: {sorted(short)}")
    return _yields([(year, words) for year, words in cells if year not in short])


def _yields(cells: list[tuple[int, list[str]]]) -> dict[str, pd.Series]:
    found: dict[str, dict[pd.Timestamp, float]] = {code: {} for code in RBI_YIELD_SERIES.values()}
    codes = {column.split("-")[0]: code for column, code in RBI_YIELD_SERIES.items()}
    seen = set()
    for begins, row in cells:
        if len(row) != 13 or (begins, row[0]) in seen:
            raise ValueError(f"the row of {row[0]} years in {begins}: {len(row) - 1} months, or a second one")
        seen.add((begins, row[0]))
        for place, cell in enumerate(row[1:]):
            value = _figure(cell)
            if value is not None and row[0] in codes:
                found[codes[row[0]]][_month(begins, place)] = value
    return {code: _monthly(months, code) for code, months in found.items() if months}


def pdf_text(content: bytes) -> str:
    """A PDF's text by ``pdftotext -raw``, which the bake needs for the old editions alone."""
    reader = shutil.which("pdftotext")
    if reader is None:
        raise RuntimeError("the Handbook's old tables are PDFs, and pdftotext is not installed")
    with tempfile.TemporaryDirectory(prefix="ratesplot_rbi_") as folder:
        document = Path(folder) / "table.pdf"
        document.write_bytes(content)
        return subprocess.run([reader, "-raw", "-enc", "UTF-8", str(document), "-"], capture_output=True, check=True, timeout=60).stdout.decode("utf-8")


def parse_call_rate(page: bytes) -> pd.Series:
    """The weighted average call money rate, monthly, from the Handbook's page: its rows "Average", percent, each month dated by its first day."""
    rows = _titled(page, CALL_TITLE)
    rows = rows[_header(rows, "Year", *_MONTHS, "Annual") :]
    begins, found = None, {}
    for row in rows:
        year = _fiscal_year(row[0]) if row else None
        if year is not None:
            begins = year[0]
        elif begins is not None and row and row[0] == "Average":
            if len(row) != 14 or _month(begins, 0) in found:
                raise ValueError(f"the averages of {begins}: {len(row) - 1} cells, or a second row")
            for place, cell in enumerate(row[1:13]):
                value = _figure(cell)
                if value is not None:
                    found[_month(begins, place)] = value
    return _monthly(found, RBI_CALL_RATE)


# The yearly tables read: title -> (how many cells a year's row has, the header cells that say which column is which: the
# first row's, then those under it, the columns read: file's name -> the row's cell, counted from 0).
_YEARLY = {
    GENERAL_TITLE: (10, ("Receipts", "of which: Tax Revenue", "Expenditure", "of which: Interest Payments"), {RBI_INTEREST_SERIES["total"]: 4}),
    CENTRE_TITLE: (10, ("Defence Expenditure", "Interest Payments", "Subsidies"), {RBI_INTEREST_SERIES["f"]: 3}),
    STATES_TITLE: (13, ("Capital Outlay", "Loans & Advances by State Governments", "Economic Services", "Social Services", "Interest Payments"), {RBI_INTEREST_SERIES["p"]: 10}),
    LIABILITIES_TITLE: (
        7, ("Year (end-March)", "Domestic Liabilities of the Centre", "External Liabilities of the Centre", "Total Liabilities of the Centre (2+3)",
            "Total Liabilities of the States"), {RBI_DEBT_SERIES["f"]: 3, RBI_DEBT_SERIES["p"]: 4}),
}
_BUDGET_NOTE = re.compile(r"((?:19|20)\d\d)-\d\d are Budget Estimates")


def parse_yearly(page: bytes, title: str) -> dict[str, pd.Series]:
    """A yearly table's columns read (``_YEARLY``), by the baked file's name: rupees, each fiscal year at its last day, 31 March; the year of the budget's estimate, which the table's note names, left out."""
    width, header, columns = _YEARLY[title]
    rows = _titled(page, title)
    place = _header(rows, *header)
    note = _BUDGET_NOTE.search(_text(page.decode("utf-8", "replace")))
    if note is None:
        raise ValueError(f"no note of which year of {title!r} is the budget's estimate")
    budget = int(note[1])
    found: dict[str, dict[pd.Timestamp, float]] = {code: {} for code in columns}
    years = []
    for row in rows[place + 1 :]:
        year = _fiscal_year(row[0]) if row else None
        if year is None:
            continue
        begins, words = year
        if len(row) != width or words not in ("", "RE", "BE") or (words == "BE") > (begins == budget):
            raise ValueError(f"the row {row[0]!r} of {title!r}: {len(row)} cells")
        years.append(begins)
        for code, column in columns.items():
            value = _figure(row[column])
            if value is None:
                raise ValueError(f"no figure of {code} in {row[0]}")
            if begins < budget:
                found[code][pd.Timestamp(begins + 1, 3, 31)] = value * CRORE
    if not years or years != list(range(years[0], budget + 1)):
        raise ValueError(f"the years of {title!r} are not one after another to its budget's, {budget}")
    return {code: _monthly(values, code) for code, values in found.items()}


def parse_repo_rate(page: bytes, edition: pd.Timestamp) -> pd.Series:
    """The policy repo rate at the end of each week of the supplement of ``edition`` (a Friday), percent, dated by the week's last day, a Friday.

    The columns are the same week a year before, then the last five weeks,
    their days written without a year: each is taken as the last such day
    before the edition, the first a year before the last, and all must be
    Fridays, the five a week apart.
    """
    rows = table_rows(page)
    place = _header(rows, "Item/Week Ended")
    days = []
    for cell in rows[place + 1]:
        day = pd.to_datetime(f"{cell.replace('.', '')} {edition.year}", format="%b %d %Y")
        days.append(day if day < edition else day - pd.DateOffset(years=1))
    weeks = days[1:]
    days[0] = min((weeks[-1] - pd.DateOffset(years=1) + pd.Timedelta(days=shift) for shift in range(-3, 4)),
                  key=lambda day: (f"{day:%b %d}" != f"{days[0]:%b %d}", abs((weeks[-1] - pd.Timedelta(days=364) - day).days)))
    if [f"{day:%b} {day.day}" for day in days] != [cell.replace(".", "") for cell in rows[place + 1]] or any(day.dayofweek != 4 for day in days) or any(
            (later - earlier).days != 7 for earlier, later in zip(weeks, weeks[1:])):
        raise ValueError(f"the weeks of the supplement of {edition:%Y-%m-%d} are not the last Fridays: {rows[place + 1]}")
    (row,) = [row for row in rows[place:] if row and row[0] == "Policy Repo Rate"]
    if len(row) != len(days) + 1:
        raise ValueError(f"the policy repo rate has {len(row) - 1} cells for {len(days)} weeks")
    values = {day: _figure(cell) for day, cell in zip(days, row[1:])}
    return _monthly({day: value for day, value in values.items() if value is not None}, RBI_REPO_RATE)


def parse_housing_loans(content: bytes) -> pd.Series:
    """The weighted average rate on fresh rupee loans sanctioned for housing, monthly, from the lending rates' workbook (its table 9): percent, each month dated by its first day."""
    import openpyxl  # in requirements.txt (Export chart's workbooks); only the bake reads these

    book = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    sheets = [sheet for sheet in book if sheet.title.strip().startswith("Sector-wise Fresh")]
    if len(sheets) != 1:
        raise ValueError(f"no sheet of the sectors' fresh loans: {book.sheetnames}")
    rows = [["" if cell is None else cell for cell in row] for row in sheets[0].iter_rows(values_only=True)]
    if not any("(Fresh Rupee Loans Sanctioned)" in str(cell) for row in rows[:6] for cell in row):
        raise ValueError("the sheet is not of fresh rupee loans sanctioned")
    place = next((at for at, row in enumerate(rows) if "Month" in [str(cell).strip() for cell in row]), None)
    if place is None:
        raise ValueError("no header row with Month")
    header = [str(cell).strip() for cell in rows[place]]
    month, housing = header.index("Month"), header.index("Housing")
    found = {}
    for row in rows[place + 1 :]:
        if not hasattr(row[month], "year"):
            break
        if not isinstance(row[housing], (int, float)):
            raise ValueError(f"no figure of housing loans in {row[month]:%Y-%m}")
        found[pd.Timestamp(row[month]).to_period("M").to_timestamp()] = float(row[housing])
    values = _monthly(found, RBI_HOUSING_LOANS)
    if not values.index.equals(pd.date_range(values.index[0], values.index[-1], freq="MS", name=DATE_COLUMN)):
        raise ValueError("the months of the housing loans are not one after another")
    return values


# ---------------------------------------------------------------------------
# Finding the newest
# ---------------------------------------------------------------------------


def handbook_edition(page: bytes) -> tuple[str, dict[str, str]]:
    """The newest edition's year ("2025-26") and each table's page number by title, from the page that lists the Handbook's tables."""
    text = page.decode("utf-8", "replace")
    edition = re.search(r"Handbook of Statistics on the Indian Economy, ((?:19|20)\d\d-\d\d)\b", text)
    if edition is None:
        raise ValueError("the list of the Handbook's tables names no edition")
    tables: dict[str, str] = {}
    for found in re.finditer(r"(?i)PublicationsView\.aspx\?id=(\d+)[^>]*>([^<]*)", text):
        title = re.fullmatch(r"Table \d+ ?: ?(.*)", _text(found[2]))
        if title is not None:
            tables.setdefault(title[1], found[1])
    return edition[1], tables


def supplement_table(page: bytes) -> str:
    """The page number of the supplement's "Ratios and Rates"; ``NotYet`` where the supplement of that day lists no table."""
    tables = {_text(found[2]): found[1] for found in re.finditer(r"(?i)WSSView\.aspx\?Id=(\d+)[^>]*>([^<]*)", page.decode("utf-8", "replace"))}
    if not tables:
        raise NotYet("the supplement of that Friday is not out")
    return tables[SUPPLEMENT_TITLE]


def newest_release(page: bytes) -> tuple[pd.Timestamp, str]:
    """The newest release of lending rates in the year's list: the month it is named for, and its page number."""
    found = {}
    for release in re.finditer(r"(?i)BS_PressReleaseDisplay\.aspx\?prid=(\d+)[^>]*>([^<]*)", page.decode("utf-8", "replace")):
        named = re.fullmatch(re.escape(LENDING_TITLE) + r" ?[–-] ?(\w+ \d{4})", _text(release[2]))
        if named is not None:
            found[pd.to_datetime(named[1], format="%B %Y")] = release[1]
    if not found:
        raise ValueError("the list names no release of lending rates")
    return max(found), found[max(found)]


def release_workbook(page: bytes) -> str:
    """The address of the workbook a release of lending rates links to, on the Bank's documents host alone."""
    found = set(re.findall(r'(?i)href="?(' + re.escape(RBI_DOCUMENTS_URL) + r'[^"\s>]+\.xlsx)', page.decode("utf-8", "replace")))
    if len(found) != 1:
        raise ValueError(f"the release links to {len(found)} workbooks")
    return found.pop()


@dataclass(frozen=True)
class OlderPage:
    """An old edition of a Handbook table, read once: its address, whose series and which months it gives that no newer page does."""

    address: str
    title: str
    first: pd.Timestamp  # the first month asked of it: read while the bake has no figure there


# The month-end yields and the call rate before the newest editions' years, the newer editions first (where two give a month,
# the newer's figure stands): the fewest that reach every month found (none of 2005-07 to 2008-03 or 2011-07 to 2013-03 was;
# the survey of 2026-12-24). Two are PDFs.
OLDER_PAGES = (
    OlderPage(TABLE_PAGE.format(id=22654), YIELDS_TITLE, pd.Timestamp("2021-08-01")),
    OlderPage(TABLE_PAGE.format(id=20581), YIELDS_TITLE, pd.Timestamp("2018-08-01")),
    OlderPage(TABLE_PAGE.format(id=18646), YIELDS_TITLE, pd.Timestamp("2016-08-01")),
    OlderPage(TABLE_PAGE.format(id=17320), YIELDS_TITLE, pd.Timestamp("2013-04-01")),
    OlderPage(RBI_DOCUMENTS_URL + "rdocs/Publications/PDFs/183T_HBS120911.pdf", YIELDS_TITLE, pd.Timestamp("2008-04-01")),
    OlderPage(RBI_DOCUMENTS_URL + "rdocs/Publications/PDFs/66043.pdf", YIELDS_TITLE, pd.Timestamp("1996-04-01")),
    OlderPage(TABLE_PAGE.format(id=19908), CALL_TITLE, pd.Timestamp("2016-09-01")),
    OlderPage(TABLE_PAGE.format(id=17316), CALL_TITLE, pd.Timestamp("2010-04-01")),
)
