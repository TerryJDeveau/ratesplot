"""Poland, Czechia, Hungary and Romania (batch 14.3): what their own offices publish, asked for by the bake alone, their policy rates, and how a drawing reads what was baked; the rest of their charts is Eurostat's, the ECB's, the IMF's, the BIS's and FRED's (``euro_data.POLAND``, ``CZECHIA``, ``HUNGARY``, ``ROMANIA``).

Surveyed 2026-12-27 (``G:\\Research\\Claude\\ratesplot_s143_visegrad_ro``: ``survey.md``,
every answer in its ``data``). Five offices, a file each, none with a key:

* **Narodowy Bank Polski** (``static.nbp.pl``): a workbook of POLONIA, the overnight
  rate its banks lend at, every working day from 2005-01-24 (``parse_polonia``).
  ⚠ The sheet holds fractions, 0.0355 for 3.55 %, and 21 days are text with a star,
  ``1,47%*``: days for which the bank gives the rate of the day before, saying so,
  as it does by a note beside the figure on later days. ⚠ ``nbp.pl`` itself answers a program with a bot
  check: never ask it.
* **The Czech National Bank** (``www.cnb.cz``): CZEONIA, every working day from
  2002-01-02, a text file a year (``parse_czeonia``). ⚠ The year is asked by
  ``calendarYear``; any other name is answered with this year's, status 200, so a
  file's years are checked. ⚠ A day without a loan has a volume of 0 and no rate (142 of
  2018 to 2020), and is left out. The bank names a new rate, CZESTR, with no figure yet.
* **The Government Debt Management Agency**, ÁKK (``documents.akk.hu``): Hungary's
  yields every working day, a row a term, in two workbooks (``parse_benchmark``):
  2002-01-03 to 2021-12-30, ended, asked for only where nothing is baked, and 2022 on,
  renewed each night. 3, 6 and 12 months, 3, 5 and 10 years; 20 years from
  2020-05-20 (its 15 years is no term of the program's). ⚠ The 176 figures of 0.00 from 2017 to 2020 are figures,
  the days beside them -0.05 to 0.03; and six days are Saturdays, worked in place of a
  Monday or a Friday, and kept.
* **The Magyar Nemzeti Bank**: HUFONIA, every working day from 2002-01-02, a sheet a
  year (``parse_hufonia``). ⚠ 2011-01-03 stands in two sheets, the same figure, and one
  day's figure is text (2023-04-26). And the ÁKK's yields before 2002, at each month's end from
  1997-02, 10 years from 1999-01 (``parse_month_ends``), equal to the ÁKK's own days at the month ends from 2002 to 0.0003 on
  average; baked once, to 2001-12, and never asked for again.
* **The National Bank of Romania** (``www.bnr.ro``): two tables of its interactive
  database, a CSV each between two days (``parse_bnr``). The average rate of the
  day's deals between banks, from 2005-01-03: ⚠ the bank does not say that they are
  for one night, so no name here does; a day without one has a dash, and is left out. And the fixing of the state's bills and bonds, a
  bid and an ask at 6 and 12 months, 3, 5 and 10 years, from 2011-01-10, which LSEG works out for the bank:
  ⚑ a day's yield here is their midpoint, worked out by the program
  (``midpoints``). ⚠ The 10-year's stands within 0.12 of Eurostat's monthly average by the year to 2022 and 0.33 to 0.54
  above it since 2023, 1.08 in 2025-03.

⚑ **No drawing asks any of them.** The daily job asks, six requests a run and seven in
January, a file each (``http.ce_get``), and a drawing reads the files, or the newest the
job has made, on GitHub (``baked.newest_bake``), as Sweden's Riksbank's (``se_data``).
Each file is read strictly, its columns, its units and one figure a day: one that has
changed shape raises, and its series keeps its bake.

The overnight rates before each bank's days are Eurostat's monthly averages of the
day-to-day rate (``irt_st_m``), from their bake alone (``overnight_rates``): Poland's from
1995-01, Czechia's and Hungary's from 1993-01, Romania's from 1999-02. ⚠ Czechia's was 71.5 % in 1997-05 and
Romania's 114 % in 1999-04: a chart that reaches back to them is flattened by them. The policy rates are the BIS's
(``policy_rates``), as Iceland's: Poland's from 1993-01-16, the Lombard rate to
1998-02-25 and the reference rate since; Czechia's from 1995-12-08, before 1998, the BIS says, "just an approximation of the policy
stance"; Hungary's from 1987-01-02, the bank's deposit or bill rates by turns
(⚠ 6.00 on 2026-06-24 alone, then 6.25 again to 06-30, as the BIS has it); Romania's from 2003-01-06.

Every figure is in the money of today: Romania took four zeros off the leu on
2005-07-01, Poland off the złoty on 1995-01-01, and each source gives its older figures
in the new money.

Terms (read 2026-12-27; ``LICENCE.txt`` beside each folder's files): each office lets its figures be
used if it is named. Narodowy Bank Polski also asks for the day they were obtained and
to be told apart from what was changed (``polonia_named``). Romania's yields are named as the bank's and LSEG's (Terry, 2026-12-27).
"""
from __future__ import annotations

import csv
import io
import re
import warnings
from collections.abc import Callable, Mapping
from datetime import datetime

import pandas as pd

from .baked import newest_bake, read_series
from .bis_data import bis_policy_series
from .config import (
    AKK_BENCHMARK_URL,
    AKK_NAMED,
    BNR_NAMED,
    BNR_TABLE_URL,
    BNR_YIELDS_NAMED,
    CNB_CZEONIA_URL,
    CNB_NAMED,
    DATE_COLUMN,
    MNB_HUFONIA_URL,
    MNB_MONTH_ENDS_URL,
    MNB_NAMED,
    NBP_NAMED,
    NBP_POLONIA_URL,
)
from .de_data import EUROSTAT_BAKED_SOURCE, eurostat_code
from .http import PUBLISHED_BAKE_OF, ce_get, warn_once

# The baked files, ``ratesplot/data/FOLDER/CODE.csv``, a folder an office.
NBP_BAKED_SOURCE = "nbp"
CNB_BAKED_SOURCE = "cnb"
AKK_BAKED_SOURCE = "akk"
MNB_BAKED_SOURCE = "mnb"
BNR_BAKED_SOURCE = "bnr"
# The overnight rates, a file each, and Romania's rate of the deals between banks, by its code in the bank's table.
POLONIA = "POLONIA"
CZEONIA = "CZEONIA"
HUFONIA = "HUFONIA"
INTERBANK = "PMZ_RT"
# Hungary's yields, a file a term: the ÁKK's days, named by its workbook and its name of the term, and the Magyar Nemzeti Bank's
# month ends before them, by its table's name.
AKK_TENORS = {"3-Month": "3M", "6-Month": "6M", "1-Year": "12M", "3-Year": "3Y", "5-Year": "5Y", "10-Year": "10Y", "20-Year": "20Y"}
AKK_YIELD_SERIES = {column: f"BENCHMARK.{tenor}" for column, tenor in AKK_TENORS.items()}
MONTH_END_TERMS = {"3-Month": "3-month", "6-Month": "6-month", "1-Year": "1-year", "3-Year": "3-year", "5-Year": "5-year", "10-Year": "10-year"}
MONTH_END_SERIES = {column: f"en0904.{AKK_TENORS[column]}" for column in MONTH_END_TERMS}
HU_YIELD_EARLIEST = {
    **{column: pd.Timestamp("1997-02-28") for column in ("3-Month", "6-Month", "1-Year", "3-Year", "5-Year")},
    "10-Year": pd.Timestamp("1999-01-31"), "20-Year": pd.Timestamp("2020-05-20"),
}
# The ÁKK's first day, before which Hungary's yields are the month ends; the last of those kept.
AKK_FROM = pd.Timestamp("2002-01-03")
MONTH_ENDS_TO = pd.Timestamp("2001-12-31")
# Romania's yields, a file a term: the midpoint of the fixing's two columns, ``TSFZ_10YBID`` and ``TSFZ_10YASK``, named by their
# common part.
BNR_YIELD_SERIES = {"6-Month": "TSFZ_6M", "1-Year": "TSFZ_12M", "3-Year": "TSFZ_3Y", "5-Year": "TSFZ_5Y", "10-Year": "TSFZ_10Y"}
BNR_YIELDS_FROM = pd.Timestamp("2011-01-10")
# The two tables of the bank's database read, by number, and the columns and units of each.
INTERBANK_TABLE = 606
FIXING_TABLE = 1026
BNR_COLUMNS = {
    INTERBANK_TABLE: {INTERBANK: "(% p.a.)"},
    FIXING_TABLE: {f"{code}{side}": "(%)" for code in BNR_YIELD_SERIES.values() for side in ("BID", "ASK")},
}
# The four nations' keys of the BIS's policy rates, and the last day of Poland's Lombard rate in its one series.
POLICY_KEYS = {"pl": "D.PL", "cz": "D.CZ", "hu": "D.HU", "ro": "D.RO"}
LOMBARD_RATE_TO = pd.Timestamp("1998-02-25")
# How much of a series asked by its days is asked for again, for a day corrected since.
ASKED_AGAIN = pd.DateOffset(days=14)
# How soon after a series' last day the next can be baked: a day's figure is out by the next, and the job runs once a day, so no
# drawing looks for its newer copy before then.
NEXT_AFTER = pd.DateOffset(days=2)
# The first year of CZEONIA.
CZEONIA_FROM_YEAR = 2002
# POLONIA stands in its sheet as a fraction of one: a figure over this is no fraction, and the sheet has changed.
POLONIA_MOST = 0.5
# How far the ÁKK's newer workbook may begin after the bake's last day, the longest it is closed: more is a stretch neither has.
AKK_LONGEST_GAP = pd.Timedelta(days=15)


# ---------------------------------------------------------------------------
# Asked by the bake alone
# ---------------------------------------------------------------------------


def _by_day(days: list, values: list, code: str, what: str) -> pd.Series:
    """The figures ``values`` of the ``days``, oldest first; none, or a day twice, raises, naming ``what``."""
    series = pd.Series(values, index=pd.DatetimeIndex(days, name=DATE_COLUMN), dtype=float, name=code).sort_index()
    if series.empty or series.isna().any():
        raise ValueError(f"{what} has no figure, or a day without one")
    if series.index.has_duplicates:
        raise ValueError(f"{what} has two figures of {series.index[series.index.duplicated()][0]:%Y-%m-%d}")
    return series


def _words(cell: object) -> str:
    """A heading as one line of words."""
    return " ".join(str(cell or "").split())


# A starred day of POLONIA's sheet, the day before's rate: "1,47%*".
_STARRED = re.compile(r"(\d+,\d+)%\*")


def parse_polonia(content: bytes) -> pd.Series:
    """Return POLONIA from Narodowy Bank Polski's workbook, its first sheet: each day dated by itself, in percent; a starred day (``_STARRED``) the figure the bank gives for it. A sheet of other columns, a figure that is no fraction, or a day without one raises."""
    import openpyxl  # in requirements.txt (Export chart's workbooks); only the bake reads these

    rows = openpyxl.load_workbook(io.BytesIO(content), data_only=True).worksheets[0].iter_rows(values_only=True)
    heading = [_words(cell) for cell in next(rows)[:2]]
    if heading != ["Data wyliczenia", "Stawka"]:
        raise ValueError(f"expected POLONIA's sheet, its columns the day and the rate, found {heading}")
    days, values = [], []
    for day, rate, *_others in rows:
        if day is None and rate is None:
            continue
        starred = _STARRED.fullmatch(rate.strip()) if isinstance(rate, str) else None
        if starred:
            rate = float(starred[1].replace(",", ".")) / 100
        if not isinstance(day, datetime) or not isinstance(rate, (int, float)) or abs(rate) > POLONIA_MOST:
            raise ValueError(f"expected a day of POLONIA and its rate as a fraction, found {day!r}, {rate!r}")
        days.append(day)
        values.append(round(rate * 100, 4))
    return _by_day(days, values, POLONIA, "POLONIA's sheet")


def polonia_download() -> pd.Series:
    """Ask Narodowy Bank Polski for its workbook of POLONIA, whole (``parse_polonia``)."""
    return parse_polonia(ce_get(NBP_POLONIA_URL, NBP_NAMED).content)


_CNB_MONTHS = {name: number for number, name in enumerate(("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"), start=1)}
_CNB_HEADING = "Date|Volume (CZK mio)|Rate"
_CNB_YEAR_BEGINS_WITHIN = 10  # days of January in which a new year's file may still hold nothing at all


def parse_czeonia(content: bytes, year: int) -> pd.Series:
    """Return a year of CZEONIA from the Czech National Bank's text file: each day dated by itself, in percent, a day without a loan left out; none of a year only begun. Other columns, or a day of another year, raises."""
    heading, *lines = content.decode("utf-8-sig").split("\n")
    if heading.strip() != _CNB_HEADING:
        raise ValueError(f"expected CZEONIA's file of {year}, its columns {_CNB_HEADING}, found {heading[:60]!r}")
    days, values = [], []
    for line in filter(None, map(str.strip, lines)):
        written, volume, rate = line.split("|")
        day, month, its_year = written.split()
        if int(its_year) != year:
            raise ValueError(f"asked the Czech National Bank for CZEONIA of {year}, answered with {written}")
        if rate or float(volume):  # neither: a day without a loan
            days.append(pd.Timestamp(year, _CNB_MONTHS[month], int(day)))
            values.append(float(rate))
    if not days:
        return pd.Series(dtype=float, index=pd.DatetimeIndex([], name=DATE_COLUMN), name=CZEONIA)
    return _by_day(days, values, CZEONIA, f"CZEONIA's file of {year}")


def czeonia_download(year: int, *, begun: bool = True) -> pd.Series:
    """Ask the Czech National Bank for one year of CZEONIA (``parse_czeonia``); none where the answer is empty and the year has not ``begun``, its first day not yet published (2027's on 2027-01-02)."""
    content = ce_get(CNB_CZEONIA_URL.format(year=year), CNB_NAMED).content
    return parse_czeonia(content if content.strip() or begun else _CNB_HEADING.encode(), year)


def newest_czeonia(today: pd.Timestamp | None = None) -> pd.Series:
    """CZEONIA for the bake: its file's days with this year's asked for again put over them, and last year's in January, or every year since its last day's; every year where it is not baked."""
    today = pd.Timestamp.today().normalize() if today is None else today
    held = read_series(CNB_BAKED_SOURCE, CZEONIA)
    if held is None or held.dropna().empty:
        first, held = CZEONIA_FROM_YEAR, None
    else:
        held = held.dropna()
        first = min(held.index[-1].year, (today - pd.DateOffset(months=1)).year)
    asked = [czeonia_download(year, begun=year < today.year or today.dayofyear > _CNB_YEAR_BEGINS_WITHIN) for year in range(first, today.year + 1)]
    kept = [] if held is None else [held.loc[held.index.year < first]]
    return pd.concat([part for part in (*kept, *asked) if len(part)]).rename(CZEONIA)


_AKK_HEADING = ("Date", "Settle Date", "Tenor", "Name", "Isin", "Maturity Date", "Yield")


def parse_benchmark(content: bytes) -> dict[str, pd.Series]:
    """Return Hungary's yields from one of the ÁKK's workbooks, by their baked files' names (``AKK_YIELD_SERIES``): each day dated by itself, in percent, as it gives them, 0.00 among them. Other columns, a term missing, or a term's day twice raises."""
    import openpyxl  # in requirements.txt (Export chart's workbooks); only the bake reads these

    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)  # openpyxl's, that the renewed workbook has no default style
        rows = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=True).worksheets[0].iter_rows(values_only=True)
    heading = tuple(next(rows)[:len(_AKK_HEADING)])
    if heading != _AKK_HEADING:
        raise ValueError(f"expected the ÁKK's benchmark yields, their columns {_AKK_HEADING}, found {heading}")
    days: dict[str, list] = {tenor: [] for tenor in AKK_TENORS.values()}
    values: dict[str, list] = {tenor: [] for tenor in days}
    for row in rows:
        if row[2] in days:
            days[row[2]].append(row[0])
            values[row[2]].append(row[6])
    return {code: _by_day(days[tenor], values[tenor], code, f"the ÁKK's {tenor} yield") for code, tenor in zip(AKK_YIELD_SERIES.values(), days)}


def benchmark_download(book: str = "BENCHMARK") -> dict[str, pd.Series]:
    """Ask the ÁKK for one of its two workbooks of Hungary's yields (``parse_benchmark``): the one renewed each night, or ``BENCHMARK_2021``, 2002 to 2021."""
    return parse_benchmark(ce_get(AKK_BENCHMARK_URL.format(book=book), AKK_NAMED).content)


def newest_benchmark() -> dict[str, pd.Series]:
    """Hungary's yields for the bake, by their files' names: the days of each file before the newer workbook's first, then that workbook's; the older workbook too, asked for once, where a term that it has is not baked."""
    newer = benchmark_download()
    held = {code: read_series(AKK_BAKED_SOURCE, code) for code in AKK_YIELD_SERIES.values()}
    if any(series is None or series.dropna().empty for series in held.values()):
        held = benchmark_download("BENCHMARK_2021")
    whole = {}
    for code, days in newer.items():
        before = held[code].dropna()
        if days.index[0] - before.index[-1] > AKK_LONGEST_GAP:
            raise ValueError(f"the ÁKK's workbook begins {days.index[0]:%Y-%m-%d}, after {code}'s last day baked, {before.index[-1]:%Y-%m-%d}: what lies between is in neither")
        whole[code] = pd.concat([before.loc[before.index < days.index[0]], days]).rename(code)
    return whole


def parse_hufonia(content: bytes) -> pd.Series:
    """Return HUFONIA from the Magyar Nemzeti Bank's workbook (``.xls``), a sheet a year: each day dated by itself, in percent. A day in two sheets with one figure is one day; with two, or a sheet of other columns, raises."""
    import xlrd  # the bake alone reads these: not in requirements.txt (the daily job installs it)

    book = xlrd.open_workbook(file_contents=content)
    found: dict[pd.Timestamp, float] = {}
    for sheet in book.sheets():
        if not re.fullmatch(r"\d{4}", sheet.name):  # the sheet "info"
            continue
        heading = [_words(cell).lower() for cell in sheet.row_values(0)[:2]]
        if heading not in (["date", "hufonia"], ["dátum", "átlag"], ["datum", "atlag"]):
            raise ValueError(f"expected HUFONIA's sheet of {sheet.name}, its columns the day and the rate, found {heading}")
        rows = [row for row in range(sheet.nrows) if sheet.cell_type(row, 0) == xlrd.XL_CELL_DATE]
        if not rows:
            raise ValueError(f"HUFONIA's sheet of {sheet.name} has no day")
        for row in rows:
            day, rate = pd.Timestamp(xlrd.xldate_as_datetime(sheet.cell_value(row, 0), book.datemode)), float(sheet.cell_value(row, 1))
            if found.setdefault(day, rate) != rate:
                raise ValueError(f"HUFONIA has two figures of {day:%Y-%m-%d}: {found[day]} and {rate}")
    return _by_day(list(found), list(found.values()), HUFONIA, "HUFONIA's workbook")


def hufonia_download() -> pd.Series:
    """Ask the Magyar Nemzeti Bank for its workbook of HUFONIA, whole (``parse_hufonia``)."""
    return parse_hufonia(ce_get(MNB_HUFONIA_URL, MNB_NAMED).content)


_MNB_MONTHS = {name: number for number, name in enumerate(
    ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"), start=1)}


def parse_month_ends(content: bytes) -> dict[str, pd.Series]:
    """Return Hungary's yields at the month ends to 2001-12 from the Magyar Nemzeti Bank's table (``.xls``), by their baked files' names (``MONTH_END_SERIES``): each dated by its month's last day, in percent, a month without one left out. Other columns, or a month out of its order, raises."""
    import xlrd  # the bake alone reads these: not in requirements.txt (the daily job installs it)

    sheet = xlrd.open_workbook(file_contents=content).sheets()[0]
    rows = [sheet.row_values(row) for row in range(sheet.nrows)]
    top = next((place for place, row in enumerate(rows) if row[0] == "End of the month"), None)
    if top is None or not set(MONTH_END_TERMS.values()) <= set(rows[top]) or rows[top - 1][-1] != "percent":
        raise ValueError("expected the Magyar Nemzeti Bank's benchmark yields by the end of the month, in percent")
    months, kept = [], []
    for row in rows[top + 1:]:
        name, _space, year = str(row[0]).strip().partition(" ")
        if not name:
            continue  # between two years
        if name not in _MNB_MONTHS:
            break  # the table's source, under it
        month = pd.Period(year=int(year) if year else months[-1].year, month=_MNB_MONTHS[name], freq="M")
        if months and month != months[-1] + 1:
            raise ValueError(f"the Magyar Nemzeti Bank's months go from {months[-1]} to {month}")
        months.append(month)
        kept.append(row)
    ends = [month.end_time.normalize() for month in months]
    found = {}
    for column, term in MONTH_END_TERMS.items():
        place = rows[top].index(term)
        known = [(end, row[place]) for end, row in zip(ends, kept) if row[place] != "" and end <= MONTH_ENDS_TO]
        found[MONTH_END_SERIES[column]] = _by_day([end for end, _value in known], [value for _end, value in known], MONTH_END_SERIES[column], f"the {term} yield")
    return found


def month_ends_download() -> dict[str, pd.Series]:
    """Ask the Magyar Nemzeti Bank for Hungary's yields at the month ends (``parse_month_ends``)."""
    return parse_month_ends(ce_get(MNB_MONTH_ENDS_URL, MNB_NAMED).content)


# A figure missing in the National Bank of Romania's tables: nothing, or a dash.
_BNR_BLANKS = ("", "-")


def parse_bnr(content: bytes, columns: Mapping[str, str]) -> pd.DataFrame:
    """Return ``columns`` (each one's code and unit) of a table of the National Bank of Romania's from its CSV: each day dated by itself, oldest first, a figure missing, or a dash for a day without a deal, NaN. A column missing, another unit, a day twice, or no day raises.

    The table's name and notes stand first, then a row of names that begins
    ``Data``, a row of units and a row of codes, then a day a row, newest first.
    """
    rows = list(csv.reader(io.StringIO(content.decode("utf-8-sig")), delimiter=";"))
    top = next((place for place, row in enumerate(rows) if row and row[0] == "Data"), None)
    if top is None or len(rows) < top + 4:
        raise ValueError(f"expected a table of the National Bank of Romania's, found {content[:60]!r}")
    units, codes, days = rows[top + 1], rows[top + 2], [row for row in rows[top + 3:] if row and row[0]]
    for code, unit in columns.items():
        if code not in codes or units[codes.index(code)] != unit:
            raise ValueError(f"expected {code} in {unit} among the National Bank of Romania's columns {codes[1:]}, in {units[1:]}")
    index = pd.DatetimeIndex(pd.to_datetime([row[0] for row in days], format="%Y-%m-%d"), name=DATE_COLUMN)
    frame = pd.DataFrame({code: [float("nan") if row[codes.index(code)] in _BNR_BLANKS else float(row[codes.index(code)]) for row in days] for code in columns}, index=index, dtype=float)
    if frame.dropna(how="all").empty or index.has_duplicates:
        raise ValueError(f"the National Bank of Romania gives no figure of {', '.join(columns)}, or a day twice")
    return frame.sort_index()


def midpoints(fixing: pd.DataFrame) -> pd.DataFrame:
    """Romania's yields, a column a baked file (``BNR_YIELD_SERIES``): the midpoint of the fixing's bid and ask, on the days it has both."""
    return pd.DataFrame({code: ((fixing[f"{code}BID"] + fixing[f"{code}ASK"]) / 2).round(4) for code in BNR_YIELD_SERIES.values()})


def bnr_download(table: int, start: pd.Timestamp | None = None) -> pd.DataFrame:
    """Ask the National Bank of Romania for one of its two tables (``parse_bnr``), from ``start`` or whole: a column a baked file, the fixing's its midpoints."""
    first = "" if start is None else f"{start:%d-%m-%Y}"
    frame = parse_bnr(ce_get(BNR_TABLE_URL.format(table=table, first=first), BNR_NAMED).content, BNR_COLUMNS[table])
    return midpoints(frame) if table == FIXING_TABLE else frame


def newest_bnr(table: int, codes: tuple[str, ...]) -> dict[str, pd.Series]:
    """Series ``codes`` of one of the National Bank of Romania's tables for the bake: each file's days with the last two weeks' asked for again put over them, one request; the table whole where any is not baked."""
    baked = [read_series(BNR_BAKED_SOURCE, code) for code in codes]
    if any(series is None or series.dropna().empty for series in baked):
        frame = bnr_download(table)
        return {code: frame[code].dropna() for code in codes}
    held = [series.dropna() for series in baked]
    start = min(series.index[-1] for series in held) - ASKED_AGAIN
    frame = bnr_download(table, start)
    return {code: pd.concat([series.loc[series.index < start], frame[code].dropna()]).rename(code) for code, series in zip(codes, held)}


# ---------------------------------------------------------------------------
# Read by a drawing
# ---------------------------------------------------------------------------


# The last day of POLONIA as a drawing last read it, which may be later than its file's: the day its figures are as at.
_polonia_to: pd.Timestamp | None = None


def polonia_named() -> str:
    """Narodowy Bank Polski named as its terms ask: "Narodowy Bank Polski (nbp.pl), data updated as at 2026-12-18", the last day of the figures obtained."""
    held = read_series(NBP_BAKED_SOURCE, POLONIA)
    last = _polonia_to if _polonia_to is not None or held is None else held.last_valid_index()
    return NBP_NAMED if last is None else f"{NBP_NAMED}, data updated as at {last:%Y-%m-%d}"


def _office_series(source: str, code: str, named: str, note: Callable[[], str]) -> pd.Series:
    """One of the offices' series as baked, or as the daily job has baked it since (``baked.newest_bake``), never asked of the office, whatever is missing (raises where nothing is baked); ``note()`` names it in the message log."""
    global _polonia_to
    whose = named if named == NBP_NAMED else f"the {named}"
    values = newest_bake(source, code, f"{named} {code}", PUBLISHED_BAKE_OF.format(what=f"the figures of {whose}"), newer_after=NEXT_AFTER)
    if values is None or values.dropna().empty:
        raise ValueError(f"not in the program's history, and {whose} is not asked")
    values = values.dropna()
    if code == POLONIA:
        _polonia_to = values.index[-1]
    warn_once(f"  Note: {note()}.")
    return values


def akk_series(code: str) -> pd.Series:
    """Return one of Hungary's daily yields as the ÁKK gives them (``AKK_YIELD_SERIES``)."""
    return _office_series(AKK_BAKED_SOURCE, code, AKK_NAMED, lambda: f"Hungary's bond yields are from the {AKK_NAMED}")


def month_end_series(code: str) -> pd.Series:
    """Return one of Hungary's yields at the month ends to 2001-12 (``MONTH_END_SERIES``), each dated by its month's last day: its bake alone, no more of them to come."""
    values = read_series(MNB_BAKED_SOURCE, code)
    if values is None or values.dropna().empty:
        raise ValueError(f"not in the program's history, and the {MNB_NAMED} is not asked")
    return values.dropna()


def bnr_yield_series(code: str) -> pd.Series:
    """Return one of Romania's daily yields (``BNR_YIELD_SERIES``): the midpoint of the fixing's bid and ask."""
    return _office_series(BNR_BAKED_SOURCE, code, BNR_YIELDS_NAMED, lambda: f"Romania's bond yields are worked out as the midpoints of the bid and the ask of the fixing of the {BNR_YIELDS_NAMED}")


# Each nation's overnight rate: Eurostat's code for the nation, its office's folder, file and name, and what the message log calls it.
_OVERNIGHT = {
    "pl": ("PL", NBP_BAKED_SOURCE, POLONIA, NBP_NAMED, lambda: f"Poland's overnight rate is from {polonia_named()}"),
    "cz": ("CZ", CNB_BAKED_SOURCE, CZEONIA, CNB_NAMED, lambda: f"Czechia's overnight rate is from the {CNB_NAMED}"),
    "hu": ("HU", MNB_BAKED_SOURCE, HUFONIA, MNB_NAMED, lambda: f"Hungary's overnight rate is from the {MNB_NAMED}"),
    "ro": ("RO", BNR_BAKED_SOURCE, INTERBANK, BNR_NAMED, lambda: f"Romania's rate of deals between banks is from the {BNR_NAMED}"),
}
OVERNIGHT_FROM = {"pl": pd.Timestamp("2005-01-24"), "cz": pd.Timestamp("2002-01-02"), "hu": pd.Timestamp("2002-01-02"), "ro": pd.Timestamp("2005-01-03")}


def overnight_rates(key: str) -> tuple[pd.Series, pd.Series]:
    """Return nation ``key``'s overnight rate in its two parts, in percent: Eurostat's monthly averages, each dated by its month's first day, until the office's days begin, and those days; either alone where the other is not baked (neither raises).

    The months are read from their bake alone, none of them being drawn once
    the days begin; the month the days begin in is kept to their first, so the line has no gap (Poland's begin on a 24th).
    """
    geo, source, code, named, note = _OVERNIGHT[key]
    months = read_series(EUROSTAT_BAKED_SOURCE, eurostat_code("irt_st_m", geo=geo))
    months = pd.Series(dtype=float, index=pd.DatetimeIndex([], name=DATE_COLUMN)) if months is None else months.dropna()
    months = months.set_axis(months.index.to_period("M").to_timestamp().rename(DATE_COLUMN))
    try:
        days = _office_series(source, code, named, note)
    except ValueError:
        if months.empty:
            raise
        return months, months.iloc[:0]
    return months.loc[months.index < days.index[0]], days


def policy_rates(key: str) -> tuple[pd.Series, ...]:
    """Return nation ``key``'s policy rate, daily, as the BIS joins its central bank's (``bis_data.bis_policy_series``): Poland's in two, the Lombard rate to 1998-02-25 and the reference rate from the day after; the others' in one."""
    rates = bis_policy_series(POLICY_KEYS[key])
    if key != "pl":
        return (rates,)
    return rates.loc[rates.index <= LOMBARD_RATE_TO], rates.loc[rates.index > LOMBARD_RATE_TO]
