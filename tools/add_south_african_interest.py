#!/usr/bin/env python3
"""Add the months of South Africa's interest that a monthly statement of its National Treasury gives to the program's file of them.

Batch 14.3 (Terry, 2026-12-25: the Treasury's statements "can be used for interest after March 2025"). The program asks the
Treasury for nothing, at a drawing or in the daily job: when a later statement is in hand, saved as a workbook, this tool reads
its months into ``ratesplot/data/zatreasury/`` (``za_data.ZA_TREASURY_INTEREST``), each figure as the workbook has it, so none is
typed by eye::

    python tools/add_south_african_interest.py STATEMENT.xlsx ADDRESS [STATEMENT.xlsx ADDRESS ...]

ADDRESS is where the statement was published; the file's comment keeps every statement's, with the months taken from it, since
the Treasury's terms ask that it be named. The statement is "The statement of actual revenue, expenditure and borrowings with
regard to the National Revenue Fund", published each month under section 32 of the Public Finance Management Act; the row read
is "Debt-service costs" of its sheet "Summary" (its "Table 4" has the same row, its months a little different), in thousands of
rand, each month's own: a fiscal year's twelve from April, a month still to come written as 0, and beside them the year before's.
The year before's are taken where all twelve are there. A month already in the file takes the later statement's figure.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ratesplot import baked  # noqa: E402
from ratesplot.config import DATE_COLUMN, ZA_TREASURY_NAMED  # noqa: E402
from ratesplot.za_data import ZA_TREASURY_INTEREST, ZA_TREASURY_SOURCE  # noqa: E402

SHEET, ROW, UNIT = "Summary", "Debt-service costs", "R thousand"
_THOUSAND = 1_000
_STATEMENT = "Statement: "


def statement_months(workbook: Path) -> pd.Series:
    """Return the months of ``ROW`` in one statement, in rand, each dated by its last day: its own fiscal year's to date, and the year before's if all twelve are given.

    Raises where the sheet isn't laid out as expected, a month is missing
    between two others, or a year's months don't add up to its "Year to date"
    within a thousand rand.
    """
    from openpyxl import load_workbook

    rows = [list(row) for row in load_workbook(workbook, data_only=True, read_only=True)[SHEET].iter_rows(values_only=True)]
    header = next((at for at, row in enumerate(rows) if row.count("April") == 2), None)
    if not header or not any(UNIT in row for row in rows[: header + 3]):
        raise ValueError(f"{workbook.name}: no two years of months, or not in thousands of rand, on its sheet {SHEET}")
    found = [row for row in rows if ROW in [cell.strip() for cell in row if isinstance(cell, str)]]
    if len(found) != 1:
        raise ValueError(f"{workbook.name}: {len(found)} rows of {ROW} on its sheet {SHEET}")
    months: dict[pd.Timestamp, float] = {}
    starts = [at for at, name in enumerate(rows[header]) if name == "April"]
    for place, start in enumerate(starts):
        names = [str(name).rstrip("*") for name in rows[header][start : start + 13]]
        if names[11:] != ["March", "Year to date"]:
            raise ValueError(f"{workbook.name}: expected April to March and the year to date, found {names}")
        label = next(str(cell) for cell in reversed(rows[header - 1][: start + 1]) if cell is not None)  # "2025/26", over the year's columns
        figures = [cell or 0 for cell in found[0][start : start + 13]]
        known = max((at + 1 for at, value in enumerate(figures[:12]) if value), default=0)
        if place and known < 12:
            continue  # the year before, given only to the month this year has reached: the statement a year ago had it
        if not all(figures[:known]) or abs(sum(figures[:12]) - figures[12]) > 1:
            raise ValueError(f"{workbook.name}: {label}'s months of {ROW} have a gap, or don't add up to its year to date")
        for at, value in enumerate(figures[:known]):
            months[pd.Timestamp(int(label[:4]), 4, 1) + pd.offsets.MonthEnd(at + 1)] = float(round(value * _THOUSAND))
    return pd.Series(months, dtype=float).sort_index().rename(ZA_TREASURY_INTEREST).rename_axis(DATE_COLUMN)


def add(statements: list[tuple[Path, str]]) -> pd.Series:
    """Write the months of ``statements`` (each a workbook and its address) into the program's file, over what it holds; return the whole."""
    path = baked.data_file(ZA_TREASURY_SOURCE, ZA_TREASURY_INTEREST)
    held = baked.read_series(ZA_TREASURY_SOURCE, ZA_TREASURY_INTEREST)
    named = [line.removeprefix("# ") for line in path.read_text(encoding="utf-8").splitlines() if line.startswith(f"# {_STATEMENT}")] if path.is_file() else []
    months = {} if held is None else held.to_dict()
    for workbook, address in statements:
        read = statement_months(workbook)
        months |= read.to_dict()
        named = [line for line in named if address not in line] + [f"{_STATEMENT}{address}, {read.index[0]:%Y-%m} to {read.index[-1]:%Y-%m}"]
    whole = pd.Series(months, dtype=float).sort_index().rename(ZA_TREASURY_INTEREST).rename_axis(DATE_COLUMN)
    if len(whole) != len(pd.period_range(whole.index[0], whole.index[-1], freq="M")):
        raise ValueError("a month would be missing between two others: add the statement that has it first")
    baked.write_series(path, whole, "\n".join((
        f"{ZA_TREASURY_NAMED[:1].upper()}{ZA_TREASURY_NAMED[1:]}: debt-service costs, a month's own, in rand, each month dated by its last day.",
        "From its monthly statement of actual revenue, expenditure and borrowings with regard to the National Revenue Fund,",
        "published under section 32 of the Public Finance Management Act, 1999: its sheet Summary, in thousands of rand there.",
        *named,
        "Written by tools/add_south_african_interest.py from the statements' workbooks, read by ratesplot.za_data; not edited by hand.",
        "Nothing asks the Treasury for it: a later statement's months are added with that tool.",
    )))
    baked.forget_read_files()
    return whole


def main(argv: list[str]) -> int:
    if not argv or len(argv) % 2:
        print(__doc__)
        return 2
    whole = add([(Path(argv[at]), argv[at + 1]) for at in range(0, len(argv), 2)])
    print(f"{ZA_TREASURY_INTEREST}: {len(whole)} months, {whole.index[0]:%Y-%m} to {whole.index[-1]:%Y-%m}; the last twelve R{whole.iloc[-12:].sum() / 1e9:,.3f} billion")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
