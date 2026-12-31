#!/usr/bin/env python3
"""Check the largest companies' market values (batch 57, 14.0) without a network: the SEC's filings read, the guards on what is read, the baked figures against what the companies state themselves, the estimates before a listing, and the rules of their charts.

The answers are small ones written here in the filings' own form; the baked files are the package's own. What a
drawing shows is checked by the regression set's ``companies`` cases, the window's and the page's groups of that name;
that no drawing asks the SEC, by ``tools/check_requests.py``; what it answers today, by ``tools/check_sources.py``.

Usage (from the project root)::

    python tools/check_companies.py
"""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import socket
import sys
import tempfile
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import matplotlib
import matplotlib.dates as mdates
import numpy as np
import pandas as pd
import requests

matplotlib.use("Agg")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ratesplot import bake, commodities, companies, companies_abroad as abroad, companies_releases as releases, companies_sources as sources, compare, equities, export, frontend, fx, hover, http, options, plotting, real_fx, redraw  # noqa: E402
from ratesplot.axes import format_a_share  # noqa: E402
from ratesplot.baked import read_series  # noqa: E402
from ratesplot.cli import sort_tokens  # noqa: E402
from ratesplot.config import COMMODITY_CODES, COMPANIES, COMPANY_CODES, COMPANY_COLOURS, COMPANY_NAMES, COMPANY_SHARE_CURVES, EQUITIES, FX_COLOURS, NATIONS, MasterConversion, PlotConfig, company_price  # noqa: E402

RESULTS: list[bool] = []
DAY = pd.Timestamp
# The End of every line drawn here, and of the files read: a quarter the daily job adds after it changes nothing below.
PINNED = DAY("2026-12-29")
# Units of each currency a U.S. dollar buys, the same every day, so that no rate is asked for: what is checked is the arithmetic.
FLAT = {"CAD": 1.25, "EUR": 0.8, "GBP": 0.5, "JPY": 100.0, "XAU": 0.001}


def check(label: str, condition: bool, detail: object = "") -> None:
    RESULTS.append(bool(condition))
    detail = f"{detail}"
    print(f"{'ok  ' if condition else 'FAIL'} {label}" + (f"  [{detail}]" if not condition or detail != "" else ""))


def raised(call, kind: type[Exception] = ValueError) -> str:
    """The message of the exception ``call`` raises, "" for none."""
    try:
        call()
    except kind as exc:
        return f"{type(exc).__name__}: {exc}"
    return ""


def silently(call):
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        result = call()
    return result, said.getvalue()


def config(line: str) -> PlotConfig:
    payloads, flags, unmatched, misspelled = sort_tokens(line.split())
    if unmatched or misspelled:
        raise ValueError("; ".join((*unmatched, *misspelled)))
    return options.config_from_choices(payloads, flags)


# ---------------------------------------------------------------------------
# The SEC stood in for: one quarter, 2026-03-31, and the one before it
# ---------------------------------------------------------------------------

NVDA, META = sources.FILERS["NVDA"], sources.FILERS["META"]
QUARTER, BEFORE = DAY("2026-03-31"), DAY("2025-12-31")
OTHERS = {f"99999{number:04d}": 40.0 + number for number in range(5)}  # a filing's other shares, about the middle price


def baked(code: str) -> pd.Series:
    """``code``'s listed figures as baked, to ``PINNED``."""
    return companies.market_value(code, PINNED)


def holdings(prices: dict[str, float], unit: float = 1.0, prefix: str = "", held: int = 1000) -> str:
    """A form 13F's table of holdings: ``held`` shares of each CUSIP at ``prices``, its value in units of ``unit`` dollars."""
    rows = "".join(
        f"<{prefix}infoTable><{prefix}nameOfIssuer>ISSUER {cusip}</{prefix}nameOfIssuer><{prefix}cusip>{cusip}</{prefix}cusip><{prefix}value>{price * held / unit}</{prefix}value>"
        f"<{prefix}shrsOrPrnAmt><{prefix}sshPrnamt>{held}</{prefix}sshPrnamt><{prefix}sshPrnamtType>SH</{prefix}sshPrnamtType></{prefix}shrsOrPrnAmt></{prefix}infoTable>"
        for cusip, price in prices.items())
    return f"<informationTable>{rows}</informationTable>"


def the_sec(filed: dict[int, str | dict[str, str]], facts: dict[int, list[tuple[str, str, float]]] | None = None, covers: dict[str, str] | None = None):
    """A stand-in for ``http.sec_get``: each manager's table by its number, or one for each of several quarters ("" for one that fails), a company's counts as (date, filed, shares), and cover pages by the day filed."""
    asked: list[str] = []

    def get(url: str):
        asked.append(url)
        for cik, each in filed.items():
            tables = each if isinstance(each, dict) else {"2026-03-31": each}
            if url.endswith(f"CIK{cik:010d}.json") and "submissions" in url:
                return _json({"filings": {"recent": {"reportDate": list(tables), "form": ["13F-HR"] * len(tables), "accessionNumber": [f"{cik}-{when}" for when in tables], "filingDate": list(tables)}, "files": []}})
            for when, table in tables.items():
                if f"/data/{cik}/{cik}{when.replace('-', '')}/" in url:
                    if not table:
                        raise ConnectionError("503 for the SEC")
                    return _json({"directory": {"item": [{"name": "primary_doc.xml"}, {"name": "table.xml"}]}}) if url.endswith("index.json") else SimpleNamespace(text=table)
        for cik, counts in (facts or {}).items():
            if f"companyconcept/CIK{cik:010d}" in url:
                return _json({"units": {"shares": [{"end": when, "filed": day, "val": value} for when, day, value in counts]}})
        if "submissions" in url and covers:
            return _json({"filings": {"recent": {"reportDate": list(covers), "form": ["10-Q"] * len(covers), "accessionNumber": list(covers), "filingDate": list(covers)}, "files": []}})
        for day, page in (covers or {}).items():
            if day.replace("-", "") in url and url.endswith("R1.htm"):
                return SimpleNamespace(text=page)
        raise AssertionError(f"not stood in for: {url}")

    get.asked = asked
    return get


def _json(answer: object) -> SimpleNamespace:
    return SimpleNamespace(text=json.dumps(answer))


@contextlib.contextmanager
def answered(get):
    sources.forget_answers()
    with mock.patch.object(sources, "sec_get", get):
        yield get
    sources.forget_answers()


def managers(*prices: float, units: tuple[float, ...] = (1.0, 1000.0, 1.0, 1.0)) -> dict[int, str]:
    """The four managers' filings with Nvidia at ``prices``, one after another; 0 for one that holds none."""
    return {cik: holdings(OTHERS | ({NVDA.cusips[0]: price} if price else {}), unit)
            for cik, price, unit in zip((*sources.MANAGERS.values(), *sources.RESERVES.values()), (*prices, *[0.0] * 7), (*units, 1.0, 1.0, 1.0))}


COUNTS = {NVDA.ciks[0]: [("2025-11-20", "2025-11-25", 1.02e9), ("2026-02-18", "2026-02-25", 1.02e9), ("2026-05-20", "2026-05-27", 1.0e9)]}


def cover(*rows: tuple[str, str], scale: str = "") -> str:
    """A report's cover page as the SEC lays it out: a head, then a row a fact."""
    return f"<table><tr><th>Cover page - shares{f' shares in {scale}' if scale else ''}</th></tr>" + "".join(f"<tr><td>{name}</td><td>{value}</td></tr>" for name, value in rows) + "</table>"


def check_reader() -> None:
    print("-- the filings read")
    table = holdings({"67066G104": 170.0}, prefix="ns1:") + (
        "<infoTable><nameOfIssuer>NVIDIA</nameOfIssuer><cusip>67066G104</cusip><value>5</value><sshPrnamt>1</sshPrnamt><sshPrnamtType>SH</sshPrnamtType><putCall>Put</putCall></infoTable>"
        "<infoTable><nameOfIssuer>NVIDIA</nameOfIssuer><cusip>67066G104</cusip><value>9</value><sshPrnamt>1</sshPrnamt><sshPrnamtType>PRN</sshPrnamtType></infoTable>"
        "<infoTable><nameOfIssuer>Apple</nameOfIssuer><cusip>37833100</cusip><value>100</value><sshPrnamt>1</sshPrnamt><sshPrnamtType>SH</sshPrnamtType></infoTable>"
        "<infoTable><nameOfIssuer>Apple</nameOfIssuer><cusip>037833100</cusip><value>300</value><sshPrnamt>3</sshPrnamt><sshPrnamtType>SH</sshPrnamtType></infoTable>")
    held = sources.parse_holdings(table)
    check("a table of holdings: options and bonds left out, two rows of one share added, a CUSIP's lost zero put back", held["67066G104"] == (170000.0, 1000.0) and held["037833100"] == (400.0, 4.0) and held["APPLE"] == (400.0, 4.0), held)
    check("two prices within 0.1 % agree, the nearest two of several, the mean of them", round(sources.agreed_price([100.0, 100.05]), 6) == 100.025 and round(sources.agreed_price([90.0, 100.0, 100.02, 100.09]), 6) == 100.01)
    check("two further apart don't, nor one alone, nor none", sources.agreed_price([100.0, 100.2]) is sources.agreed_price([100.0]) is sources.agreed_price([]) is None)
    pages = {
        "one class": (cover(("Entity Common Stock, Shares Outstanding", "24,221,000,000")), {"": 24.221e9}),
        "classes A and B, a row each": (cover(("Class A Common Stock", ""), ("Entity Common Stock, Shares Outstanding", "2,180,000,000"), ("Class B Common Stock", ""), ("Entity Common Stock, Shares Outstanding", "343,000,000")), {"A": 2.18e9, "B": 3.43e8}),
        "in thousands": (cover(("Entity Common Stock, Shares Outstanding", "2,180,000"), scale="Thousands"), {"": 2.18e9}),
        "a page without a count": (cover(("Entity Registrant Name", "META")), {}),
    }
    for name, (page, wanted) in pages.items():
        check(f"a report's cover, {name}", sources.parse_cover(page) == wanted, sources.parse_cover(page))
    with answered(the_sec(managers(170.0, 170.05, 165.0, 0.0), COUNTS)):
        value, price, shares = sources.value_at("NVDA", QUARTER, DAY("2026-08-01"))
    check("a value: the price two managers agree on, one in dollars and one in thousands, times the count nearest the quarter's end", (round(price, 3), shares) == (170.025, 1.02e9) and abs(value - price * shares) < 1, (price, shares))
    with answered(the_sec(managers(150.0, 170.0, 165.0, 0.0, 170.1), COUNTS)) as get:
        price = sources.price_at("NVDA", QUARTER)
    check("where no two of the four agree, the others are asked", round(price, 2) == 170.05 and any(str(sources.RESERVES["Geode"]) in url for url in get.asked), price)
    with answered(the_sec(managers(150.0, 170.0, 165.0, 0.0, 180.0), COUNTS)):
        apart = raised(lambda: sources.price_at("NVDA", QUARTER))
    check("no two of them all: refused, each named", "no two managers agree" in apart and "Geode 180.00" in apart, apart)
    with answered(the_sec(managers(170.0), COUNTS)):
        alone = raised(lambda: sources.price_at("NVDA", QUARTER))
    check("one manager's price alone: not yet", alone.startswith("NotYet") and "two are needed" in alone, alone)
    four = managers(170.0, 170.05, 170.05, 0.0)
    first, second, third = list(four)[:3]
    blank = holdings(OTHERS | {NVDA.cusips[0]: 170.0}).replace("<value>170000.0</value>", "<value></value>")
    spoiled = {"a value left blank": four | {first: blank}, "a request that fails": four | {first: ""}}
    for name, filed in spoiled.items():
        with answered(the_sec(filed, COUNTS)) as get:
            (price, again), said = silently(lambda: (sources.price_at("NVDA", QUARTER), sources.price_at("NVDA", QUARTER)))
        check(f"one manager's filing can't be read, {name}: passed over, said once, two others being enough", round(price, 2) == round(again, 2) == 170.05 and said.count("can't be read") == 1 and "Swiss National Bank" in said, (price, said))
    with answered(the_sec(four | {first: "", second: blank}, COUNTS)):
        unread, _said = silently(lambda: raised(lambda: sources.price_at("NVDA", QUARTER)))
    check("... but a fault where too few are left by it, each named", unread.startswith("ValueError") and "what Swiss National Bank, CalPERS filed can't be read" in unread, unread)
    with answered(the_sec({}, COUNTS)):
        early, late = (raised(lambda day=day: sources.shares_at("NVDA", QUARTER, DAY(day))) for day in ("2026-05-05", "2026-05-14"))
        nearest = sources.shares_at("NVDA", QUARTER, DAY("2026-05-14")).when
    check("a count before the quarter's end waits while a nearer one may come", early.startswith("NotYet") and "may be nearer" in early and not late and nearest == DAY("2026-02-18"), (early, late))
    other_unit = {NVDA.ciks[0]: [*COUNTS[NVDA.ciks[0]], ("2026-04-01", "2026-04-02", 1000.0)]}
    with answered(the_sec({}, other_unit)):
        kept = sources.shares_at("NVDA", QUARTER, DAY("2026-08-01")).shares
    check("a count in another unit is passed over", kept == 1.02e9, kept)
    classes = {"2026-04-23": cover(("Class A Common Stock", ""), ("Entity Common Stock, Shares Outstanding", "2,180,000,000"), ("Class B Common Stock", ""), ("Entity Common Stock, Shares Outstanding", "343,000,000"))}
    with answered(the_sec({}, covers=classes)):
        meta, berkshire = (sources.shares_at(code, QUARTER, DAY("2026-08-01")).shares for code in ("META", "BRK"))
    check("a company of several classes: each counted, Berkshire's class A as 1,500", meta == 2.523e9 and berkshire == 2.18e9 * 1500 + 3.43e8, (meta, berkshire))
    yearly = {sources.FILERS["TSM"].ciks[0]: [("2024-12-31", "2025-04-17", 2.5e10), ("2025-12-31", "2026-04-16", 3.0e10)]}
    with answered(the_sec({}, yearly)):
        then, after = (sources.shares_at("TSM", DAY(day), DAY("2026-12-01")).shares for day in ("2026-03-31", "2026-06-30"))
    check("a foreign company's yearly count: the newest filed by then, five of its own shares to one in New York", (then, after) == (5.0e9, 6.0e9), (then, after))
    with mock.patch.dict(companies.SPLITS, {"NVDA": (("2026-04-10", 10.0),)}):
        undone = sources.shares_on("NVDA", sources.Count(DAY("2026-05-20"), DAY("2026-05-20"), 1.0e10), QUARTER)
        worked_in = sources.shares_on("NVDA", sources.Count(DAY("2026-02-18"), DAY("2026-02-18"), 1.0e9), DAY("2026-06-30"))
    check("a split between the count and the quarter's end is undone, or worked in", (undone, worked_in) == (1.0e9, 1.0e10), (undone, worked_in))


def check_job() -> None:
    print("-- the daily job's step")
    baked = pd.Series([1.6e11, 1.65e11], index=pd.DatetimeIndex([DAY("2025-09-30"), BEFORE]))

    def carried(filed, counts=COUNTS, today="2026-06-20", was=baked, splits=None):
        with answered(the_sec(filed, counts)) as get, mock.patch.dict(companies.SPLITS, {"NVDA": splits or ()}):
            try:
                result, _said = silently(lambda: sources.carried_on("NVDA", was, DAY(today)))
            except ValueError as failure:
                result = str(failure)
        return result, get.asked

    nothing, asked = carried(managers(170.0, 170.0), today="2026-05-11")
    check("no quarter due: nothing asked, nothing changed", nothing.equals(baked) and not asked, asked)
    due, asked = carried(managers(170.0, 170.0))
    check("one due: its figure added, to the million, those baked as they were", isinstance(due, pd.Series) and due.iloc[-1] == 1.734e11 and due.iloc[:-1].equals(baked) and due.index[-1] == QUARTER and asked, due)
    early, _asked = carried(managers(170.0), today="2026-06-15")
    late, _asked = carried(managers(170.0), today="2026-06-30")
    check("a price missing: waited for, and a fault once 80 days have passed", isinstance(early, pd.Series) and early.equals(baked) and "91 days after the quarter's end" in str(late), (early, late))
    leapt, _asked = carried(managers(680.0, 680.0))
    check("a value over three times the quarter's before: refused", "4.20 times" in str(leapt), leapt)
    doubled = {NVDA.ciks[0]: [*COUNTS[NVDA.ciks[0]][:2], ("2026-04-20", "2026-04-22", 2.04e9)]}
    unsaid, _asked = carried(managers(170.0, 170.0), doubled)
    said, _asked = carried(managers(170.0, 170.0), doubled, splits=(("2026-04-10", 2.0),))
    check("a split of 2 for 1 not in the program: refused by the count, which the value alone would let pass", "shares at 2026-03-31 are 2.00 times" in str(unsaid), unsaid)
    check("... and named there, taken", isinstance(said, pd.Series) and said.iloc[-1] == 1.734e11, said)
    with mock.patch.object(sources, "doubted_count", lambda *_: ""):
        passed, _asked = carried(managers(170.0, 170.0), doubled)
    check("... so without that guard twice the value would stand", isinstance(passed, pd.Series) and passed.iloc[-1] == 3.468e11, passed)
    # A split of 2 for 1 on 2026-03-10: the counts near the quarter's end are both from before it, its price from after.
    counted = {NVDA.ciks[0]: COUNTS[NVDA.ciks[0]][:2]}

    def through_a_split(*moved: float, now: float = 85.0) -> dict[int, dict[str, str]]:
        """The four managers' tables of the quarter and of the one before, at 165 dollars, each holding so many times as many of Nvidia's shares."""
        others = {cusip: price for cusip, price in OTHERS.items()}
        return {cik: {"2025-12-31": holdings(others | {NVDA.cusips[0]: 165.0}), "2026-03-31": holdings(others).replace("</informationTable>", "") + holdings({NVDA.cusips[0]: now}, held=round(1000 * times)).removeprefix("<informationTable>")}
                for cik, times in zip(sources.MANAGERS.values(), moved)}

    split = through_a_split(2.0, 1.96, 2.1, 1.99)
    halved, _asked = carried(split, counted)
    named, _asked = carried(split, counted, splits=(("2026-03-10", 2.0),))
    check("a split between the last count and the quarter's end, not in the program: refused by the managers' numbers, which double alike", "held 2.00 times as many of NVDA's shares at 2026-03-31" in str(halved) and "at 0.52 times the price" in str(halved), halved)
    check("... and named there, taken whole", isinstance(named, pd.Series) and named.iloc[-1] == 1.734e11, named)
    with mock.patch.object(sources, "doubted_holdings", lambda *_: ""):
        passed, _asked = carried(split, counted)
    check("... so without that guard half the value would stand", isinstance(passed, pd.Series) and passed.iloc[-1] == 8.67e10, passed)
    bought = {"each by another number": carried(through_a_split(1.4, 2.0, 1.0, 1.7, now=150.0), counted)[0], "two alike, the price up": carried(through_a_split(1.5, 1.5, 1.5, 1.5, now=180.0), counted)[0],
              "two alike of four": carried(through_a_split(1.4, 1.4, 1.0, 1.0, now=150.0), counted)[0]}
    # TSMC gives its count once a year; two of the four managers read first don't hold it here.
    taiwan = sources.FILERS["TSM"]
    counted_yearly = {taiwan.ciks[0]: [("2024-12-31", "2025-04-17", 2.5e10), ("2025-12-31", "2026-03-01", 2.5e10)]}

    def of_taiwan(holders: tuple[str, ...], failing: tuple[str, ...] = ()) -> object:
        """TSMC's step through a split of 2 for 1 on 2026-03-10 not in the program, held by ``holders``, ``failing``'s filings of the quarter before refused."""
        held = {cik: {"2025-12-31": "" if name in failing else holdings(OTHERS | ({taiwan.cusips[0]: 200.0} if name in holders else {})), "2026-03-31": holdings(OTHERS | ({taiwan.cusips[0]: 100.0} if name in holders else {}), held=2000)}
                for name, cik in (sources.MANAGERS | sources.RESERVES).items()}
        with answered(the_sec(held, counted_yearly)):
            try:
                return silently(lambda: sources.carried_on("TSM", pd.Series([1.0e12], index=pd.DatetimeIndex([BEFORE])), DAY("2026-06-20")))[0]
            except ValueError as failure:
                return str(failure)

    fallen_back, kept_from = of_taiwan(("Northern Trust", "Geode", "Charles Schwab")), of_taiwan(("Swiss National Bank", "CalPERS", "Northern Trust", "New York State Common Retirement Fund"), failing=("Swiss National Bank", "CalPERS", "Northern Trust", "New York State Common Retirement Fund"))
    check("a split told by the managers asked in reserve, where fewer than two of the first four hold the share", "held 2.00 times as many of TSM's shares" in str(fallen_back), fallen_back)
    check("... and refused where filings that can't be read leave fewer than two to tell by", "were split by 2026-03-31, after their last count, can't be told: what Swiss National Bank, CalPERS" in str(kept_from), kept_from)
    after_it = {NVDA.ciks[0]: [("2025-11-20", "2025-11-25", 1.02e9), ("2026-04-20", "2026-04-25", 1.02e9)]}
    with answered(the_sec(through_a_split(1.6, 1.62, 1.6, 1.2, now=150.0), after_it)):
        counted_after = silently(lambda: sources.doubted_holdings("NVDA", QUARTER, DAY("2026-06-20")))[0]
    check("... and not asked of a count made after the quarter's end, which shows a split itself", counted_after == "", counted_after)
    check("managers who only bought more are no split", all(isinstance(each, pd.Series) for each in bought.values()), {name: each for name, each in bought.items() if not isinstance(each, pd.Series)})
    due_from = {day: [f"{quarter:%Y-%m-%d}" for quarter in sources.quarters_due(DAY("2026-09-30"), DAY(day))] for day in ("2027-02-10", "2027-02-11", "2027-05-13")}
    check("a quarter is due 42 days after its end", list(due_from.values()) == [[], ["2026-12-31"], ["2026-12-31", "2027-03-31"]], due_from)
    check("a listing's own day is followed by its first quarter's end", sources.quarters_due(DAY("2026-11-19"), DAY("2027-02-20")) == [DAY("2026-12-31")])
    check("a filer for every company, and no other", tuple(sources.FILERS) == tuple(code for code in COMPANY_CODES if code not in companies.FUND_PRICED) and set(companies.SPLITS) | set(sources.MOVES_SEEN) <= set(COMPANY_CODES))


# What companies state of themselves (``EntityPublicFloat``, or the report's cover before 2009): the shares outsiders hold, U.S. dollars.
STATED = {
    ("AAPL", "2024-03-31"): 2628553000000, ("AAPL", "2025-03-31"): 3253431000000, ("AAPL", "2010-03-31"): 208565000000,
    ("MSFT", "2023-12-31"): 2800000000000, ("MSFT", "2024-12-31"): 3100000000000, ("MSFT", "2025-12-31"): 3600000000000,
    ("JPM", "2002-06-30"): 67549000000, ("JPM", "2004-06-30"): 80330277311, ("JPM", "2008-06-30"): 117255349362, ("JPM", "2012-06-30"): 134979087091,
    ("JPM", "2022-06-30"): 327588442114, ("JPM", "2024-06-30"): 573443601053, ("JPM", "2025-06-30"): 794433813496,
    ("AMD", "2023-06-30"): 182900000000, ("AMD", "2024-06-30"): 261400000000,  # as first filed; the next year's report gives 232.3 billion for the same day
}
# The same of two whose founders' families hold much, on the covers dated at a quarter's end: a share of the value that hardly moves from year to year.
OUTSIDERS = {
    "WMT": ((0.585, 0.615), {"1995-03-31": 36044647699, "1996-03-31": 31355857289, "1997-03-31": 37486838461, "1998-03-31": 67141204191, "1999-03-31": 121319774111}),
    "BRK": ((0.52, 0.575), {"1994-03-31": 10435387500, "1995-03-31": 13936050000, "1996-03-31": 21750705600, "1997-03-31": 25503205420, "1998-03-31": 46812567000}),
}
# The first figure of each: the first quarter whose filings a computer can read, or the day it was listed.
# The typed rows before 2019-09 of Samsung, SK hynix and Tencent: how many, and their sum, as compared with the reports.
SUMS = {"counts": (270, "d1f44f65ea86"), "results": (203, "18f9c5aec0a0")}
FIRSTS = {code: "1993-12-31" for code in COMPANY_CODES} | {
    "ASML": "1995-03-31", "AMZN": "1997-05-15", "TSM": "1997-12-31",  # listed in New York 1995-03-15, 1997-05-15 and 1997-10-08
    "NVDA": "1999-01-22", "GOOG": "2004-08-19", "AVGO": "2009-08-06", "TSLA": "2010-06-29", "META": "2012-05-18", "SPCX": "2026-06-12", "ANT": "2026-11-19",
    # Priced from index funds' reports: from their listing, from where the company's own reports begin, and from the first quarter two funds give alike.
    "ARAMCO": "2019-12-11", "TENCENT": "2004-06-16", "SAMSUNG": "1997-12-31", "SKHY": "2004-06-30"}


def check_figures() -> None:
    print("-- the figures, from the baked files")
    drawn = {code: baked(code) for code in COMPANY_CODES}
    check("each company's, above zero, in order", all(len(series) and series.index.is_monotonic_increasing and series.index.is_unique and (series > 0).all() for series in drawn.values()))
    check("from the first quarter filed, or the listing", {code: f"{series.index[0]:%Y-%m-%d}" for code, series in drawn.items()} == FIRSTS, {code: f"{series.index[0]:%Y-%m-%d}" for code, series in drawn.items() if f"{series.index[0]:%Y-%m-%d}" != FIRSTS[code]})
    missing = {code: [f"{day:%Y-%m-%d}" for day in pd.date_range(series.index[0], series.index[-1], freq="QE").difference(series.index)] for code, series in drawn.items()}
    check("then every quarter's end and no other day, but for the four with no price or no footing to be had", {code: days for code, days in missing.items() if days} == {"BRK": ["1994-09-30"], "ASML": ["1995-06-30"], "TSM": ["1998-06-30", "1999-06-30"]}
          and all(series.index[1:].is_quarter_end.all() for series in drawn.values()), {code: days for code, days in missing.items() if days})
    shares = {key: stated / float(drawn[key[0]].loc[key[1]]) for key, stated in STATED.items()}
    check("against what the companies state outsiders hold: 97 to 101 % for four whose insiders hold little", all(0.965 < share < 1.015 for share in shares.values()), f"{min(shares.values()):.3f} to {max(shares.values()):.3f}")
    held = {f"{code} {day}": round(stated / float(drawn[code].loc[day]), 3) for code, (_between, each) in OUTSIDERS.items() for day, stated in each.items()}
    check("... and Walmart's and Berkshire's from 1994 on, whose founders' families hold much: the same share of it year after year", all(OUTSIDERS[name[:3]][0][0] < share < OUTSIDERS[name[:3]][0][1] for name, share in held.items()), held)
    moved = {code: (series / series.shift()).dropna().pipe(lambda ratio: ratio.where(ratio > 1, 1 / ratio)) for code, series in drawn.items()}
    large = {(code, f"{day:%Y-%m-%d}"): round(float(ratio), 2) for code, ratios in moved.items() for day, ratio in ratios.items() if ratio >= sources.LARGEST_MOVE}
    check("no quarter's value moves by three times or more but four that were looked at, AMD's fall of 2001-09, SK hynix's of 2008-12, and its and Micron's rise of 2026-06", large == {("AMD", "2001-09-30"): 3.6, ("SKHY", "2008-12-31"): 3.02, ("MU", "2026-06-30"): 3.42, ("SKHY", "2026-06-30"): 3.26}, large)
    check("the End: nothing after it", companies.market_value("AAPL", DAY("2008-01-15")).index[-1] == DAY("2007-12-31"))
    check("as a currency's price, the listed figures alone", commodities.prices("ANT", PINNED).equals(drawn["ANT"]))
    with mock.patch.object(companies, "read_series", return_value=None):
        gone = raised(lambda: companies.market_value("NVDA"))
    check("one not in the program's history: said in words", "Nvidia's market value is not in the program's history" in gone, gone)


def check_estimates() -> None:
    print("-- before the listing")
    table = companies._before_listing()
    check("a filing with the SEC behind each", table["source"].str.startswith("https://www.sec.gov/Archives/edgar/data/").all())
    check("each is its price times its shares", ((table["usd"] / (table["price"] * table["shares"]) - 1).abs() < 0.002).all(), (table["usd"] / (table["price"] * table["shares"]) - 1).abs().max())
    own = {code: companies.estimated_value(code) for code in COMPANY_CODES}
    check("eight companies have them, each running on to the first listed figure, which is none of them",
          {code for code, series in own.items() if len(series)} == {"NVDA", "GOOG", "AMZN", "META", "AVGO", "TSLA", "SPCX", "ANT"} and all(series.index[-1] < baked(code).index[0] == companies.listed_on(code) for code, series in own.items() if len(series)))
    steps = {code: round((baked(code).iloc[0] / own[code].iloc[-1] - 1) * 100) for code in ("SPCX", "ANT")}
    told = (ROOT / "docs" / "help" / "companies.md").read_text(encoding="utf-8")
    check("the help's steps at the two offerings of 2026 are the files'", f"SpaceX was worth {steps['SPCX']} % more" in told and f"Anthropic {steps['ANT']} % more" in told, steps)
    check("none after a listing", all((table.loc[table["company"] == code, "date"] < companies.market_value(code).index[0]).all() for code in set(table["company"])))
    marks = table.loc[(table["company"] == "SPCX") & table["date"].eq(DAY("2015-01-20"))].iloc[0]
    check("SpaceX's count of 2015: 8,860 million of 2022-12-31 less the 1,616 sold since and 45 a year to employees, the mean of three published years", abs(marks["shares"] / 6.887e9 - 1) < 0.001 and abs(marks["usd"] / 1.0669e10 - 1) < 0.001, (marks["shares"], marks["usd"]))
    head = companies.data_file(companies.COMPANIES_BAKED_SOURCE, companies.BEFORE_LISTING).read_text(encoding="utf-8").partition("company,date")[0]
    check("... which the file says is an estimate, how it is made and its likely error", all(words in head for words in ("is an estimate", "45 million a year", "47, 23 and 64 million", "1 % in 2021, 6 % in 2015")), head[-400:])
    cut = companies.estimated_value("TSLA", DAY("2009-06-30"))
    check("the End: nothing after it, nor the join", len(cut) == 2 and cut.index[-1] == DAY("2009-05-15"), list(cut.index))
    said = [companies.estimates_said(*each) for each in (("AMZN", DAY("1990-01-01"), DAY("2026-01-01")), ("META", DAY("2011-02-01"), DAY("2011-07-01")), ("AAPL", DAY("1990-01-01"), DAY("2026-01-01")), ("TSLA", DAY("2015-01-01"), DAY("2026-01-01")))]
    check("what they rest on, for the log, in the window alone", said == ["from 1995-12-06 to 1996-06-21, by 2 rounds of funding", "from 2011-03-01 to 2011-06-30, by an offer to buy its shares, 2 valuations of the company's own", "", ""], said)
    wrong = {"a kind unknown": ("kind", "rumour"), "a value of 0": ("usd", 0.0), "no source": ("source", None), "a company unknown": ("company", "QQQ")}
    for name, (column, text) in wrong.items():
        spoiled = table.copy().astype({"usd": float})
        spoiled.loc[0, column] = text
        with mock.patch.object(companies.pd, "read_csv", return_value=spoiled):
            failure = raised(companies._before_listing.__wrapped__)
        check(f"the file refused, {name}", "before_listing.csv" in failure, failure)


def flat_history(currency: str, until: pd.Timestamp | None = None, *_others, **_choices) -> pd.Series:
    """Units per U.S. dollar: ``FLAT``'s every day, a company's by its own file."""
    if currency in COMPANY_CODES:
        return 1.0 / companies.market_value(currency, until)
    days = pd.date_range("1990-01-01", until or PINNED, freq="D")
    return pd.Series(FLAT.get(currency, 1.0), index=days)


def rising_prices(_currencies: list[str], _end: pd.Timestamp) -> dict[str, pd.Series]:
    """Consumer prices for ``real_fx._price_indexes``: 100 to 1999-12, 200 from 2000-01, to 2026-11."""
    months = pd.date_range("1990-01-01", "2026-11-01", freq="MS")
    return {currency: pd.Series([100.0 if month.year < 2000 else 200.0 for month in months], index=months) for currency in _currencies}


@contextlib.contextmanager
def no_rates_asked():
    with mock.patch.object(fx, "units_per_usd_history", side_effect=flat_history), mock.patch.object(plotting, "units_per_usd_history", side_effect=flat_history), \
            mock.patch.object(plotting, "fred_ahead_for"), mock.patch.object(compare, "fred_ahead_for"), mock.patch.object(real_fx, "_price_indexes", side_effect=rising_prices), \
            mock.patch.object(plotting, "metals_now", return_value={}), mock.patch.object(compare, "metals_now", return_value={}):
        yield


def curves(line: str, *, by_company: bool = False, listed_alone: bool = False) -> tuple[list, str]:
    """``company_curves`` of every company ``line`` ticks, in the currencies its chart shows it in, at the flat rates."""
    drawn = config(line)
    drawn = replace(drawn, start=drawn.start or DAY("1990-01-01"), end=drawn.end or PINNED)
    wanted = [(company, currency) for company in COMPANIES if getattr(drawn, company.show_field) for currency in drawn.fx_reference(company.key)[1]]
    with no_rates_asked():
        return silently(lambda: [curve for _company, curve in plotting.company_curves(wanted, drawn, adjusted=drawn.fx_adjusted, by_company=by_company, listed_alone=listed_alone)])


def check_lines() -> None:
    print("-- the lines of a chart")
    (one,), said = curves("--compan:aapl -s:1990")
    apple = baked("AAPL")
    check("one line, the figures as they are, in the company's colour, solid", ((one.values / apple - 1).abs() < 1e-12).all() and len(one.values) == len(apple) and one.style["color"] == COMPANY_COLOURS["AAPL"] and "linestyle" not in one.style and one.label == "Apple market value in USD"
          and one.axis_label == "Market Value in USD (Log Scale)" and not one.estimated, (one.label, one.axis_label))
    steps = curves("--compan:aapl -s:1990 --no-daily")[0][0].style
    check("held in steps, and joined under Daily values", steps.get("drawstyle") == "steps-post" and "drawstyle" not in curves("--compan:aapl -s:1990 --daily")[0][0].style, steps)
    both, said = curves("--compan:tsla -s:1990")
    check("the stretch from the last estimate to the first listed figure apart from the estimates, whose figures it isn't among", list(both[1].join.index) == [DAY("2009-08-15"), DAY("2010-06-29")] and both[1].join.iloc[-1] == both[0].values.iloc[0] and both[0].join is None, both[1].join)
    from matplotlib.figure import Figure  # noqa: PLC0415
    drawn = {start: Figure().add_subplot() for start in ("1990-01-01", "2010-01-01")}
    for start, ax in drawn.items():
        plotting.draw_join(ax, both[1], replace(config("--compan:tsla"), start=DAY(start), end=PINNED))
    joined, cut = (ax.get_lines() for ax in drawn.values())
    check("... drawn dashed with no dot, no entry in the legend and no mark of a curve, and only where the window holds both ends", len(joined) == 1 and not cut and joined[0].get_linestyle() == "--" and joined[0].get_marker() == "None"
          and joined[0].get_label().startswith("_") and export.series_of(joined[0]) is None, (len(joined), len(cut)))
    check("two with estimates: the second dashed, dotted at its figures, to the last of them", len(both) == 2 and both[1].estimated and both[1].label == "Tesla market value in USD, before listing, estimated"
          and both[1].style["linestyle"] != "-" and both[1].style["marker"] == "o" and both[1].values.index[-1] == DAY("2009-08-15") and "drawstyle" not in both[1].style, [curve.label for curve in both])
    check("the log says how the values are worked out, and to when", "Market values worked out: a share's price at each quarter's end" in said and f"to {apple.index[-1]:%Y-%m-%d}." in said, said)
    check("... that the dashed line is an estimate and what it rests on", "Tesla before its listing is an estimate" in said and "3 rounds of funding" in said, said)
    late, said = curves("--compan:tsla -s:2015")
    check("a window after the listing: nothing said of estimates", "estimate" not in said, said)
    alone, _said = curves("--compan:tsla -s:1990", listed_alone=True)
    check("the listed line alone for the TTM changes and the shares of a total", [curve.estimated for curve in alone] == [False])
    (first, before), _said = curves("--compan:ant -s:1990")
    check("one listed figure alone, and the estimates before it", len(first.values) == 1 and before.estimated and first.figures_alone and before.figures_alone)
    chart = next(each for each in compare.CHARTS if each.key == "ant")
    line = replace(config("--compan:ant --daily"), start=DAY("2020-01-01"), end=PINNED)
    with no_rates_asked():
        figure, _said = silently(lambda: compare.build_chart(chart, plotting.chart_config(line, "ant")))
    figure.canvas.draw()
    read = hover.chart_lines(figure)
    dot = next(curve for curve in read.curves if curve.name == "Anthropic market value in USD")
    found = read.reading(float(dot.runs[0].x[0]) + 3, float(dot.runs[0].y[0]) + 3, 12)
    check("... is a dot", one_dot(figure, "Anthropic market value in USD"), points(figure, "Anthropic market value in USD"))
    check("... which the read-out says, and not as an estimate", found is not None and found.each[0].name == "Anthropic market value in USD" and found.each[0].when == "2026-11-19" and len(found.each) == 1, found and found.lines)
    table = export.chart_data(figure, line, "ant")
    last = dict(zip(table.names, table.values[-1]))
    check("... and a saved file has once, in the listed column alone", table.dates[-1] == DAY("2026-11-19") and last["Anthropic market value in USD, before listing, estimated"] is None and abs(last["Anthropic market value in USD"] / 1.09723e12 - 1) < 1e-9
          and len(set(table.dates)) == len(table.dates), (table.dates[-1], last))
    check("... with how it is worked out, and that the others are estimates", all(words in table.subtitle for words in ("market value worked out", "before its listing an estimate", export.SEC_NAMED)), table.subtitle)
    several, _said = curves("--na:ca,us --compan:aapl -s:1990")
    check("two currencies: two lines in theirs, each figure at its day's rate", [curve.style["color"] for curve in several] == [FX_COLOURS["USD"], FX_COLOURS["CAD"]] and ((several[1].values / apple - 1.25).abs() < 1e-9).all()
          and several[0].axis_label == "Market Value in Each Currency (Log Scale)", [curve.label for curve in several])
    golden, _said = curves("--na:us --comm:gold --treat --compan:aapl -s:1990")
    check("in gold with the commodities' box", [curve.label for curve in golden] == ["Apple market value in USD", "Apple market value in oz Gold"] and abs(golden[1].values.iloc[-1] / apple.iloc[-1] - 0.001) < 1e-9, [curve.label for curve in golden])
    check("... on an axis of its own beside the dollars', the gold one's", [curve.axis_group for curve in golden] == ["companies", "companies_goods"] and golden[1].axis_label == "Market Value in Troy Ounces of Gold (Log Scale)" and golden[0].axis_label == "Market Value in USD (Log Scale)",
          [curve.axis_label for curve in golden])
    paired, _said = curves("--compan:nvda,aapl --treat-c -s:2020")
    nvidia = baked("NVDA")
    ratio = next(curve for curve in paired if curve.label == "Apple market value in Nvidia")
    check("in another company with the companies' box: at the quarters both have, one over the other", abs(ratio.values.iloc[-1] - apple.iloc[-1] / nvidia.iloc[-1]) < 1e-9 and ratio.values.index[-1] == apple.index[-1]
          and ratio.values.index[1:].is_quarter_end.all() and (ratio.axis_group, ratio.axis_label) == ("companies_firms", "Market Value in Each Company (Log Scale)"), ratio.values.tail(2).tolist())
    with no_rates_asked():
        ounces, _said = silently(lambda: plotting._fx_curves("xau", replace(config("--na:us --comm:gold --compan:nvda,aapl --treat-c -s:2020"), end=PINNED).for_nation("xau"), {}))
    check("on gold's chart the companies too, on one axis of theirs", {curve.label: (curve.axis_group, curve.axis_label) for curve in ounces} == {
        "USD per oz Gold": ("fx", "USD per Troy Ounce of Gold (Log Scale)"), "Nvidia per oz Gold": ("fx_firms", "Units of Each Company per Troy Ounce of Gold (Log Scale)"),
        "Apple per oz Gold": ("fx_firms", "Units of Each Company per Troy Ounce of Gold (Log Scale)")}, {curve.label: curve.axis_label for curve in ounces})
    worth = [company_price(rate) for rate in (1 / 5.504e12, 1 / 8.243e9, 1 / 3.434e8)]
    check("a company the master: what one is worth, not the part of it a dollar buys", worth == ["5.504T", "8.243B", "343.4M"]
          and MasterConversion("NVDA", "USD", 1 / 5.504e12, DAY("2026-09-30"), "x").rate_text == "at 5.504T USD each, 2026-09-30", worth)
    (real,), said = curves("--compan:aapl --fx:real -s:1990")
    check("adjusted for inflation: at the newest month's prices, said in the label, the axis and the log", abs(real.values.iloc[0] / apple.iloc[0] - 2) < 1e-9 and real.values.iloc[-1] == apple.iloc[-1] and real.label == "Apple market value in USD at 2026-11 prices"
          and real.axis_label == "Inf. Adj. Market Value in USD at 2026-11 Prices (Log Scale)" and "at 2026-11 prices" in said, (real.label, real.axis_label))
    with mock.patch.object(companies, "read_series", return_value=None):
        gone, said = curves("--compan:aapl -s:1990")
    check("its file gone: a warning, no line", not gone and "Apple's market value is not in the program's history" in said, said)


def chart(line: str, key: str = compare.CHART.key):
    """The chart ``key`` of ``line``, the comparison's unless given, at the flat rates; and what its log says."""
    drawn = config(line)
    drawn = replace(drawn, start=drawn.start or DAY("1990-01-01"), end=drawn.end or PINNED)
    shown = next(each for each in compare.CHARTS if each.key == key)
    with no_rates_asked():
        figure, said = silently(lambda: compare.build_chart(shown, drawn if shown is compare.CHART else plotting.chart_config(drawn, key)))
    figure.canvas.draw()
    return figure, said, drawn


def lines_of(figure, name: str) -> list:
    """The lines ``figure`` marks as ``name``, as drawn, as a share or as a change; not the estimates before a listing."""
    return [line for ax in figure.axes for line in ax.get_lines() if (mark := export.series_of(line)) and (mark[0] == name or mark[0].startswith(f"{name}, ") and "before listing" not in mark[0])]


def points(figure, name: str) -> pd.Series:
    """The points of ``lines_of``, by date."""
    lines = lines_of(figure, name)
    found = [pd.Series(line.get_ydata(), index=pd.DatetimeIndex([pd.Timestamp(when) for when in mdates.num2date(line.get_xdata(orig=False))]).tz_localize(None)) for line in lines]
    return pd.concat(found) if found else pd.Series(dtype=float)


def one_dot(figure, name: str) -> bool:
    """Whether the curve ``name`` is one figure, shown as a dot."""
    lines = lines_of(figure, name)
    return len(lines) == 1 and lines[0].get_marker() == "o" and len(set(lines[0].get_xdata(orig=False))) == 1


def check_figures_alone() -> None:
    """What stands on a company's own dates, and no other: in another company, in a saved file, over a year, as shares; and one figure left, a dot."""
    print("-- a company's figures, and none between them")
    pair = fx.units_per_unit("NVDA", "BRK")
    late = {"BRK": baked("BRK").iloc[:-1], "NVDA": baked("NVDA")}
    with mock.patch.object(commodities, "market_value", side_effect=lambda code, until=None: late[code]):
        behind = fx.units_per_unit("NVDA", "BRK")
    check("two companies: on the dates both have a figure, one whose newest quarter isn't in yet with none for it", pair.index.equals(companies.market_value("NVDA").index.intersection(companies.market_value("BRK").index))
          and behind.index[-1] == late["BRK"].index[-1] and abs(behind.iloc[-1] - late["BRK"].iloc[-1] / late["NVDA"].loc[late["BRK"].index[-1]]) < 1e-12, behind.tail(2).to_dict())
    check("two never listed on one date together: no rate", fx.units_per_unit("NVDA", "ANT", PINNED).empty)
    drawn, _said = curves("--compan:goog,aapl,meta --treat-c -s:2003 -e:2013")
    named = {curve.label: curve for curve in drawn}
    check("Apple in Alphabet from the first quarter's end both have", named["Apple market value in Alphabet"].values.index[0] == DAY("2004-09-30"), named["Apple market value in Alphabet"].values.head(1).to_dict())
    drawn, _said = curves("--compan:nvda,spcx --treat-c -s:2015")
    before = next(curve for curve in drawn if curve.label == "SpaceX market value in Nvidia, before listing, estimated")
    check("estimates in another company: none is the listing's own figure, and the dashes run to the first quarter both have", before.values.index[-1] == DAY("2026-05-31") and list(before.join.index) == [DAY("2026-05-31"), DAY("2026-06-30")], before.join)
    drawn, _said = curves("--compan:nvda,ant --treat-c -s:2015")
    before = next(curve for curve in drawn if curve.label == "Anthropic market value in Nvidia, before listing, estimated")
    check("... nor where no quarter has both, which has no dashes on", before.values.index[-1] == DAY("2026-09-30") and before.join is None and not any(curve.label == "Anthropic market value in Nvidia" for curve in drawn), before.values.tail(1).to_dict())

    for steps in ("--daily", "--no-daily"):
        figure, _said, line = chart(f"--compan:nvda,spcx,ant --com:companies -s:1994 {steps}")
        table = export.chart_data(figure, line, compare.CHART.key)
        own = {f"{COMPANY_NAMES[code]} market value in USD": baked(code) for code in ("NVDA", "SPCX", "ANT")}
        own |= {f"{COMPANY_NAMES[code]} market value in USD, before listing, estimated": companies.estimated_value(code, PINNED) for code in ("NVDA", "SPCX", "ANT")}
        saved = {name: pd.Series({date: row[place] for date, row in zip(table.dates, table.values) if row[place] is not None}) for place, name in enumerate(table.names)}
        wrong = {name for name, series in own.items() if name not in saved or not saved[name].index.equals(series.loc["1994":].index) or ((saved[name] / series.loc["1994":] - 1).abs() > 1e-9).any()}
        check(f"a saved comparison holds each company's figures on their own dates and nothing on the others', {steps}", set(saved) == set(own) and not wrong, wrong or set(saved) ^ set(own))
    figure, _said, line = chart("--na:ca,us --compan:tsla -s:2008 -e:2012", "tsla")
    table = export.chart_data(figure, line, "tsla")
    check("... and so does a company's own chart", all(date in baked("TSLA").index or date in companies.estimated_value("TSLA").index for date in table.dates) and {row[0] is None for row, date in zip(table.values, table.dates) if date < DAY("2010-06-29")} == {True}, table.dates)
    plain = export._values_on([export._Piece(pd.Series([0.0, 10.0]).to_numpy(), pd.Series([1.0, 3.0]).to_numpy(), False, None)], pd.Series([0.0, 5.0]).to_numpy())
    check("a line that is known between its points is still read there", list(plain) == [1.0, 2.0], plain)

    figure, _said, _line = chart("--compan:nvda,tsla --ttm -s:2010", "tsla")
    changes, tesla = points(figure, "Tesla market value in USD"), baked("TSLA")
    year = {date: (tesla.loc[date] / tesla.loc[date - pd.DateOffset(years=1) + pd.offsets.MonthEnd(0)] - 1) * 100 for date in tesla.index if date >= DAY("2011-06-30")}
    check("a TTM change on the quarters' ends a year apart alone, not a year after a listing, nor at Start", list(changes.index) == list(year) and max(abs(changes.loc[date] - value) for date, value in year.items()) < 1e-6 * 1e4, (list(changes.index[:2]), len(changes), len(year)))
    figure, said, _line = chart("--compan:nvda --ttm -s:2026-08-01", "nvda")
    check("one change left in the window: a dot", one_dot(figure, "Nvidia market value in USD"), points(figure, "Nvidia market value in USD"))
    figure, _said, _line = chart("--na:us,ca --compan:nvda,ant --treat-c --com:fx -s:2020")
    check("one rate left on the comparison: a dot, the others lines", one_dot(figure, "Anthropic per USD") and not one_dot(figure, "Nvidia per USD") and len(points(figure, "Nvidia per USD")) > 20, points(figure, "Anthropic per USD"))
    figure, _said, _line = chart("--na:us --comm:gold --compan:nvda,ant --treat-c -s:2020", "xau")
    check("... and on gold's chart", one_dot(figure, "Anthropic per oz Gold") and not one_dot(figure, "Nvidia per oz Gold"), points(figure, "Anthropic per oz Gold"))
    figure, _said, _line = chart("--na:us,ca --compan:nvda --treat-c --com:rfx -s:2020")
    real = points(figure, "Nvidia per USD")
    check("a rate in a company adjusted for inflation: at the quarters' ends too, none at the months' middles between", len(real) > 20 and real.index.is_quarter_end.all(), real.head(3).to_dict())

    figure, said, line = chart("--eq:ca --compan:nvda,spcx --treat-c -s:2025", "eqca")
    shares, listed = points(figure, "Canadian shares in Nvidia"), points(figure, "Canadian shares in SpaceX")
    index, value = equities.share_index("cdn").loc["2025":], baked("NVDA").loc["2025":]
    ratio = pd.Series({date: index.loc[date.replace(day=1)] / value.loc[date] for date in value.index if date.replace(day=1) in index.index})
    table = export.chart_data(figure, line, "eqca")
    column = table.names.index("Canadian shares in Nvidia")
    check("a share index in a company: for the months of its quarters' ends alone, on the chart and in a saved file", list(shares.index) == [date.replace(day=1) for date in ratio.index] and ((shares.to_numpy() / ratio.to_numpy()) / (shares.iloc[0] / ratio.iloc[0]) - 1).__abs__().max() < 1e-9
          and [date for date, row in zip(table.dates, table.values) if row[column] is not None] == list(shares.index), shares.tail(2).to_dict())
    check("... a listing's month by its quarter's end", abs((listed.loc["2026-06-01"] / listed.iloc[-1]) / ((index.loc["2026-06-01"] / baked("SPCX").loc["2026-06-30"]) / (index.loc[listed.index[-1]] / baked("SPCX").iloc[-1])) - 1) < 1e-9, listed.to_dict())
    figure, _said, _line = chart("--na:ca,us --compan:nvda --com:shares --master:NVDA -s:2020")
    check("... and compared with a company the master", {date.month for date in points(figure, "Canadian shares in Nvidia").index} <= {3, 6, 9, 12}, points(figure, "Canadian shares in Nvidia").tail(2).to_dict())
    figure, _said, _line = chart("--na:ca,us --compan:spcx --com:shares --master:SPCX -s:2026-07-15")
    check("... one figure left there a dot too", one_dot(figure, "Canadian shares in SpaceX"), points(figure, "Canadian shares in SpaceX").to_dict())
    _figure, said, _line = chart("--compan:nvda,aapl,spcx --com:companies --ttm --master:NVDA -s:2020")
    check("one left off for its few figures: the log gives its own first day, not the first both have", "SpaceX's listed figures begin on 2026-06-12" in said, said)

    lines = {"as they are": "--compan:nvda,aapl,msft --com:companies --base-total -s:2024", "one of them the master": "--compan:nvda,aapl,msft --com:companies --base-total --master:NVDA -s:2024", "the Canadian dollar the master": "--na:ca,us --compan:nvda,aapl,msft --com:companies --base-total --master:CAD -s:2024"}
    total = sum(baked(code) for code in ("NVDA", "AAPL", "MSFT")).dropna().loc["2024":]
    for name, line in lines.items():
        figure, _said, _line = chart(line)
        shares = {code: points(figure, f"{COMPANY_NAMES[code]} market value in USD, share of the companies' total") for code in ("NVDA", "AAPL", "MSFT")}
        check(f"shares of the companies' total, {name}: the three, 100 % together", all(len(series) == len(total) and ((series / (baked(code).loc[total.index] / total * 100) - 1).abs() < 1e-9).all() for code, series in shares.items())
              and "Nvidia" in export.title_of(figure), {code: series.tail(1).round(2).to_dict() for code, series in shares.items()})
    figure, _said, _line = chart("--compan:nvda,aapl --master:AAPL --ttm --com:companies --base-total -s:2024")
    apple = points(figure, "Apple market value in USD, share of the companies' total")
    check("... the master's own change over a year isn't 0", len(apple) > 8 and (apple.abs() > 0.1).any(), apple.tail(2).to_dict())
    figure, said, _line = chart("--compan:nvda,spcx,ant --com:companies --base-total -s:2024")
    shares = {name: points(figure, f"{name} market value in USD, share of the companies' total") for name in ("Nvidia", "SpaceX")}
    both = baked("NVDA").index.intersection(baked("SPCX").index)
    check("... on the dates all have a figure alone, so not on the day one was listed; one with a single figure left off and said", all(series.index.equals(both) for series in shares.values()) and points(figure, "Anthropic market value in USD").empty
          and "Anthropic's listed figures begin on 2026-11-19 and are too few" in said and "SpaceX's first figure, 2026-06-12, is the latest" in said, (shares, said))
    figure, _said, line = chart("--na:us,mx --compan:nvda,aapl --com:rcompanies -s:2020")
    table = export.chart_data(figure, line, compare.CHART.key)
    pesos = export._acknowledged([("Nvidia market value in MXN at 2026-11 prices", "fx:")], line, "nvda")
    check("a saved file of values adjusted for inflation says so, by what; one in pesos names the bank whose prices they are", "adjusted for inflation with the consumer prices of the currency each is in" in table.subtitle and "Banco de México" in pesos
          and "Banco de México" not in export._acknowledged([("Nvidia market value in MXN", "fx:")], line, "nvda"), (table.subtitle, pesos))


def check_rules() -> None:
    print("-- when each is drawn, and what it is not")
    check("twenty-two, last of all, in the order of their names", [company.currency for company in COMPANIES] == list(COMPANY_NAMES) and NATIONS[-len(COMPANIES):] == COMPANIES and len(COMPANIES) == 22)
    codes = [code for nation in NATIONS for code in nation.codes]
    check("no code names two, and no company's symbol is a commodity's or a nation's currency", len(codes) == len(set(codes)) and not set(COMPANY_CODES) & ({nation.currency for nation in NATIONS if not nation.company} | set(COMMODITY_CODES)))
    check("a colour each", len(set(COMPANY_COLOURS.values())) == 22 and tuple(COMPANY_COLOURS) == COMPANY_CODES)
    check("off by default", not any(getattr(PlotConfig(), company.show_field) for company in COMPANIES) and not PlotConfig().companies_as_currencies)
    check("by symbol or by name, in either case, in their own order", all(config(line).nations_drawn == config("--companies:nvda,goog,spcx").nations_drawn for line in ("--companies:nvidia,alphabet,spacex", "--compan:GOOGL,SPCX,NVDA", "--compan:goog,spacex,Nvidia")))
    check("with the nations, commodities and share indexes named", [nation.key for nation in config("--na:ca --comm:gold --eq:de --compan:meta").nations_drawn] == ["cdn", "xau", "eqde", "meta"])
    refused = {
        "--companies:xx": "xx is not one of the companies it draws (nvda, aapl", "--companies:gold": "gold is not one of the companies", "--companies:": "empty --companies list", "--companies": "needs a value", "--nvda": "--companies:nvda",
        "--nvda:max:5": "draws its market value and figures of a share, no yields", "--nvda:top:USD5t": "a number as its axis writes it", "--nvda:top:50%": "a number as its axis writes it", "--nvda:top:1t --nvda:bottom:2t": "bottom must be less than top",
        "--comm:nvda": "not one of the commodities", "--eq:nvda": "is not the code of a nation", "--na:ca,us --com:fx --base:nvda": "--master:NVDA quotes", "--master:QQQ": "or a company: NVDA, AAPL",
    }
    said = {line: raised(lambda line=line: config(line)) for line in refused}
    for line, words in refused.items():
        check(f"{line} refused", words in said[line], said[line][:110])
    check("its own limits, numbers of its axis; every chart's are the amounts'", (config("--compan:nvda --nvda:top:10t --nvda:bottom:100b").for_nation("nvda").macro_top, config("--compan:nvda --nvidia:bottom:5").for_nation("nvda").macro_bottom) == (1e13, 5.0)
          and config("--na:ca --compan:nvda --debt --top:20t").for_nation("nvda").macro_top is None)
    whole = config("--na:ca,us --compan:nvda --debt --gdp --yield --policy --cpi -r").for_nation("nvda")
    check("its chart draws no amount, no yield and no other curve", not whole.has_macro_series and not whole.has_left_axis_series and not whole.price_index)
    lines = ("--compan:nvda", "--na:ca,us --compan:nvda", "--na:us --compan:nvda,aapl", "--na:us --compan:nvda,aapl --treat-c", "--na:us --compan:nvda --comm:gold", "--na:us --compan:nvda --comm:gold --treat", "--na:ca,us --compan:nvda --master:CAD", "--compan:nvda,aapl --master:AAPL")
    quoted = {line: config(line).fx_reference("nvda")[1] for line in lines}
    check("U.S. dollars first, then each nation's ticked; a commodity and a company under their own boxes; the master alone",
          list(quoted.values()) == [("USD",), ("USD", "CAD"), ("USD",), ("USD", "AAPL"), ("USD",), ("USD", "XAU"), ("CAD",), ("AAPL",)], quoted)
    check("on another's chart under its box: a share index's, a commodity's", config("--eq:ca --compan:nvda --treat-c").fx_reference("eqca")[1] == ("CAD", "NVDA") and "NVDA" in config("--comm:gold --compan:nvda --treat-c").fx_reference("xau")[1]
          and "NVDA" not in config("--comm:gold --compan:nvda").fx_reference("xau")[1])
    check("off the nations' charts either way", all("NVDA" not in config(f"--na:ca,us --compan:nvda --fx {box}").fx_reference("cdn")[1] for box in ("", "--treat-c")))
    check("among the exchange rates compared under its box alone", ["NVDA" in compare._fx_currencies(config(f"--na:ca,us --compan:nvda --com:fx {box}"), "USD") for box in ("", "--treat-c")] == [False, True])
    why = {line: config(line).companies_as_currency_bring_nothing for line in ("--na:ca,us", "--na:ca,us --compan:nvda", "--compan:nvda,aapl", "--eq:ca --compan:nvda", "--na:ca,us --compan:nvda --com:fx")}
    check("“Also treat as currency”: why it is greyed, and when it isn't", [words is None for words in why.values()] == [False, False, True, True, True] and "no company is ticked" in why["--na:ca,us"], why)
    short = {word: raised(lambda word=word: config(f"--compan:nvda,aapl {word}")) for word in ("--treat-c", "--treat-companies", "--no-treat-companies", "--treat", "--tre")}
    check("its spellings, at least --treat-c; --treat is the commodities'", not any(short.values()) and config("--compan:nvda --treat-c").companies_as_currencies and not config("--compan:nvda --treat").companies_as_currencies and config("--comm:gold --treat").commodities_as_currencies, short)
    check("no price of the moment, so nothing for a refresh to bring", config("--compan:nvda").quoted_columns("nvda") == () and config("--compan:nvda").refresh_brings_nothing is not None)
    def drawn(currencies: tuple[str, ...], title: str = "Market Value", month: pd.Timestamp | None = None) -> list[SimpleNamespace]:
        return [SimpleNamespace(currency=currency, title=title, price_base=month) for currency in currencies]

    in_usd = {title: drawn(("USD",), title) for title in ("Share Price", "Revenue per Share", "Earnings per Share")}
    titles = [plotting.company_title("Nvidia", each, PlotConfig()) for each in (
        drawn(("USD",)), drawn(("USD", "CAD", "XAU", "AAPL")), drawn(("USD",), month=DAY("2026-11-01")), [], [*drawn(("USD",)), *sum(in_usd.values(), [])], [*drawn(("USD", "CAD")), *in_usd["Share Price"]],
        in_usd["Revenue per Share"] + in_usd["Earnings per Share"], in_usd["Earnings per Share"])]
    check("the titles", titles == [
        "Nvidia Market Value in USD", "Nvidia Market Value in USD, CAD, Gold & Apple", "Inflation Adjusted Nvidia Market Value in USD at 2026-11 Prices", "Nvidia: no market value in the window",
        "Nvidia Market Value, Share Price, Revenue & Earnings per Share in USD", "Nvidia Market Value in USD & CAD, Share Price in USD", "Nvidia Revenue & Earnings per Share in USD", "Nvidia Earnings per Share in USD"], titles)
    empty = [plotting.company_title("Nvidia", [], PlotConfig(**choices)) for choices in ({"company_value": False}, {"company_value": False, "company_price": True}, {"company_earnings": True})]
    check("... with nothing to draw", empty == ["Nvidia: no curve chosen", "Nvidia: no figure of a share in the window", "Nvidia: no market value or figure of a share in the window"], empty)
    basis = {line: redraw.basis(config(line), "nvda") for line in ("--na:ca,us --compan:nvda", "--na:ca,us --compan:nvda --com:debt", "--na:ca,us --compan:nvda --us:top:20t", "--na:ca,us --compan:nvda --nvda:top:9t", "--na:ca,us,jp --compan:nvda")}
    same, compared, elsewhere, limited, more = basis.values()
    check("drawn again for its own limit and another currency, not for the comparison's or another nation's choice", same == compared == elsewhere and limited != same and more != same)
    names = {
        "Nvidia market value in CAD": (True, False), "Tesla market value in USD, before listing, estimated": (True, True), "CAD per Nvidia": (True, False), "Nvidia per USD": (True, False),
        "Canadian shares in Nvidia": (True, False), "Aggregate CDN Public Debt": (False, False), "CAD per USD": (False, False), "Canadian shares in CAD": (False, False), "CAD per oz Gold": (False, False),
    }
    line = config("--na:ca,us --compan:nvda,tsla")
    told = {name: (export.SEC_NAMED in export._acknowledged([(name, "fx:")], line, "nvda"), "market value worked out" in (words := export._said_worked_out([(name, "fx:")], line, "nvda")), "an estimate" in words) for name in names}
    check("a saved file names the SEC's reports, says a value is worked out, and an estimate one, wherever a company's value is in a curve", told == {name: (held, held, guessed) for name, (held, guessed) in names.items()}, told)
    check("... and where the amounts are in one, a company the master", "worked out" in export._said_worked_out([("Aggregate CDN Public Debt", export.MACRO_AXIS)], line, "cdn", "NVDA") and not export._said_worked_out([("Aggregate CDN Public Debt", export.MACRO_AXIS)], line, "cdn", "USD"))
    index = EQUITIES[0]
    check("a share index is still no currency", index.currency not in COMPANY_CODES and not index.asset)


def check_comparison() -> None:
    print("-- the companies compared")
    from matplotlib.figure import Figure

    def of(line: str, listed_alone: bool = False) -> tuple[list[str], str, str]:
        own = replace(config(line), start=config(line).start or DAY("1995-01-01"), end=PINNED)
        with no_rates_asked():
            (drawn, axis, one), said = silently(lambda: compare._draw_companies(Figure().add_subplot(), own, own, listed_alone=listed_alone))
        return [handle.get_label() for each in drawn for handle in each.handles], one, said, axis

    found, one, _said, axis = of("--compan:aapl,tsla --com:companies -s:1995")
    check("each by its name, its estimates in an entry of their own, in U.S. dollars", found == ["Apple", "Tesla", "Tesla, before listing, estimated"] and one == "USD" and axis.label == "Market Value in USD (Log Scale)", (found, one))
    units = {line: of(line)[1] for line in ("--compan:aapl --na:ca,us --com:companies --base:ca", "--compan:aapl --na:ca,us --com:companies --master:CAD", "--compan:aapl,nvda --com:companies --master:NVDA")}
    check("in the base's currency, else the master's", list(units.values()) == ["CAD", "CAD", "NVDA"], units)
    check("the company that is the master has no line of its own", of("--compan:aapl,nvda --com:companies --master:NVDA -s:2015")[0] == ["Apple"], of("--compan:aapl,nvda --com:companies --master:NVDA -s:2015")[0])
    listed, _one, said, _axis = of("--compan:aapl,ant --com:companies", listed_alone=True)
    check("as shares of their total: listed figures alone, one with too few left off and said", listed == ["Apple"] and "Anthropic's listed figures begin on 2026-11-19 and are too few" in said, (listed, said))
    none, _one, said, _axis = of("--na:ca,us --com:companies")
    check("no company ticked: nothing, and said", not none and "no company is ticked" in said, said)
    line = config("--compan:aapl,nvda --com:companies")
    drawn = [SimpleNamespace(nation=company) for company in COMPANIES]
    titles = [compare._titles(drawn[:count], measure, line, in_one=one)[0] for count, measure, one in ((2, "companies", "USD"), (18, "companies", "USD"), (3, "rcompanies", "CAD"), (3, "rcompanies", "XAU"))]
    check("the title names up to six, more by their number; in gold nothing is adjusted, nor said to be", titles[0] == "Nvidia & Apple Market Values in USD" and titles[1] == "Market Values of 18 Companies in USD"
          and "Inflation Adjusted" in titles[2] and titles[2].endswith("in CAD") and titles[3] == "Nvidia, Apple & Alphabet Market Values in Gold", titles)
    acts = {each: config(each).compared_in_master for each in ("--compan:aapl --com:companies --master:CAD --na:ca,us", "--compan:aapl --na:ca,us --com:companies --master:USD", "--compan:aapl --com:companies --master:CAD --na:ca,us --base:us", "--compan:aapl --com:companies --master:CAD --na:ca,us --base-total")}
    check("a master acts on it but beside a base and on shares of the total", [bool(value) for value in acts.values()] == [True, False, False, False], acts)


# ---------------------------------------------------------------------------
# A share's price, earnings and revenue (14.1)
# ---------------------------------------------------------------------------


def spans(*rows: tuple[str, str, float, str]) -> dict[tuple[pd.Timestamp, pd.Timestamp], tuple[float, pd.Timestamp]]:
    """What reports state: (the first day, the last, the figure, the day filed), as ``companies_sources._spans`` gives them."""
    return {(DAY(first) - pd.Timedelta(days=1), DAY(last)): (figure, DAY(filed)) for first, last, figure, filed in rows}


def concept(rows: list[tuple[str, str, float, str]], unit: str = "USD") -> SimpleNamespace:
    """The SEC's answer for a fact with the figures ``rows``, as ``spans`` takes them."""
    return _json({"units": {unit: [{"start": first, "end": last, "val": figure, "filed": filed} for first, last, figure, filed in rows]}})


# A company whose year is the calendar's: 2024, 2025 to September, 2025 whole, 2026 to March and to June; four shares for one on 2026-05-01.
EARNED = spans(("2024-01-01", "2024-12-31", 4.0, "2025-02-01"), ("2025-01-01", "2025-03-31", 1.0, "2025-04-20"), ("2025-01-01", "2025-06-30", 2.4, "2025-07-20"), ("2025-01-01", "2025-12-31", 6.0, "2026-02-01"),
               ("2026-01-01", "2026-03-31", 2.0, "2026-04-20"), ("2026-01-01", "2026-06-30", 1.2, "2026-07-20"))


def check_share_reader() -> None:
    print("-- twelve months of a company's results")
    plain = sources.over_twelve_months({span: figure for span, (figure, _filed) in EARNED.items()})
    wanted = {"2024-12-31": 4.0, "2025-12-31": 6.0, "2026-03-31": 7.0, "2026-06-30": 4.8}
    check("a year's own figure; else the year, plus this year to date, less last year's", {f"{day:%Y-%m-%d}": round(value, 9) for day, value in plain.items()} == wanted, plain.to_dict())
    quarters = {(DAY(first), DAY(last)): figure for first, last, figure in (("2024-12-31", "2025-03-31", 1.0), ("2025-03-31", "2025-06-30", 2.0), ("2025-06-30", "2025-09-30", 3.0), ("2025-09-30", "2025-12-31", 4.0), ("2025-12-31", "2026-03-31", 5.0))}
    check("four quarters where nothing else is stated, and none short of a year", {f"{day:%Y-%m-%d}": value for day, value in sources.over_twelve_months(quarters).items()} == {"2025-12-31": 10.0, "2026-03-31": 14.0}, sources.over_twelve_months(quarters).to_dict())
    del quarters[DAY("2025-03-31"), DAY("2025-06-30")]
    check("a quarter that nothing gives: no twelve months over it", sources.over_twelve_months(quarters).empty)
    weeks = {(DAY("2024-09-28"), DAY("2025-09-27")): 8.0, (DAY("2025-09-27"), DAY("2025-12-27")): 3.0, (DAY("2024-09-30"), DAY("2024-12-28")): 2.0}
    check("a year of 52 weeks, one of its ends given two days off", sources.over_twelve_months(weeks).to_dict() == {DAY("2025-09-27"): 8.0, DAY("2025-12-27"): 9.0}, sources.over_twelve_months(weeks).to_dict())
    check("nothing stated: nothing", sources.over_twelve_months({}).empty)
    # The average shares (57.4). A year of 360 whose quarters have 400, 420 and 410 (a fourth of 210 by subtraction, a loss that leaves the
    # convertible ones out of the year), the quarter before it 380 and the one after 390, with the half-year and the nine months as reports print them.
    ends = [DAY(day) for day in ("2023-12-31", "2024-03-31", "2024-06-30", "2024-09-30", "2024-12-31", "2025-03-31", "2025-06-30")]
    own = {(ends[0], ends[1]): 400.0, (ends[1], ends[2]): 420.0, (ends[2], ends[3]): 410.0, (ends[4], ends[5]): 390.0, (ends[5], ends[6]): 385.0}
    year, to_date = {(ends[0], ends[4]): 360.0}, {(ends[0], ends[2]): 410.0, (ends[0], ends[3]): 410.0, (ends[4], ends[6]): 387.0}

    def mean(*figures: tuple[float, int]) -> float:
        return sum(figure * days for figure, days in figures) / sum(days for _figure, days in figures)

    def averages(shares: dict[tuple[pd.Timestamp, pd.Timestamp], float]) -> dict[str, float]:
        return {f"{day:%Y-%m-%d}": round(value, 6) for day, value in sources.average_shares_over_twelve_months(shares).items()}

    found = averages(own | year | to_date)
    check("the average shares: at a year's end its report's own", found.get("2024-12-31") == 360.0, found)
    check("... else the four quarters' own, a fourth quarter that isn't stated the middle one of those beside it and the year less the other three", found.get("2025-03-31") == round(mean((420, 91), (410, 92), (390, 92), (390, 90)), 6)
          and found.get("2025-06-30") == round(mean((410, 92), (390, 92), (390, 90), (385, 91)), 6) and len(found) == 3, found)
    between = averages(own | {(ends[0], ends[4]): mean((400, 91), (420, 91), (410, 92), (400, 92))} | to_date)
    check("... the year less the other three, where that lies between those beside it", between.get("2025-03-31") == round(mean((420, 91), (410, 92), (400, 92), (390, 90)), 6), between)
    stated_too = averages(own | year | to_date | {(ends[3], ends[4]): 370.0})
    check("... and a fourth quarter's own where it is stated, the year's end still its report's", stated_too.get("2025-03-31") == round(mean((420, 91), (410, 92), (370, 92), (390, 90)), 6) and stated_too.get("2024-12-31") == 360.0, stated_too)
    twice = averages({(DAY("2024-04-02"), ends[2]): 420.5} | own | year | to_date | {(ends[3], DAY("2024-12-30")): 370.0, (ends[3], ends[4]): 371.0})
    check("... and a quarter stated twice, its dates a day or two apart, counted once, as first given", abs(twice.get("2025-03-31", 0.0) - mean((420.5, 91), (410, 92), (370, 92), (390, 90))) < 0.5, twice)
    halves = averages({span: figure for span, figure in (year | to_date | {(ends[0], ends[2]): 350.0}).items()})
    check("... and as a sum is put together where a company states half-years alone", halves.get("2025-06-30") == round((360 * 366 + 387 * 181 - 350 * 182) / (366 + 181 - 182), 6), halves)
    shares = spans(*[(f"{start + pd.Timedelta(days=1):%Y-%m-%d}", f"{end:%Y-%m-%d}", 100.0 if filed < DAY("2026-05-01") else 400.0, f"{filed:%Y-%m-%d}") for (start, end), (_figure, filed) in EARNED.items()])
    revenue = {span: (figure * 1000.0 * (1 if filed < DAY("2026-05-01") else 4), filed) for span, (figure, filed) in EARNED.items()}
    stated = sources.Stated(EARNED, revenue, shares)
    with mock.patch.dict(companies.SPLITS, {"NVDA": (("2026-05-01", 4.0),)}):
        earned, taken = (sources.a_share_over_twelve_months("NVDA", stated, measure) for measure in (companies.EARNINGS, companies.REVENUE))
        with mock.patch.object(companies, "read_series", return_value=earned):
            today = companies.per_share("NVDA", companies.EARNINGS)
        check("figures filed before a split and after it, each in the shares of its date", earned.round(6).to_dict() == {DAY("2024-12-31"): 4.0, DAY("2025-12-31"): 6.0, DAY("2026-03-31"): 7.0, DAY("2026-06-30"): round((6.0 - 2.4) / 4 + 1.2, 6)}, earned.to_dict())
        check("... and drawn in today's", today.round(6).to_dict() == {DAY("2024-12-31"): 1.0, DAY("2025-12-31"): 1.5, DAY("2026-03-31"): 1.75, DAY("2026-06-30"): 2.1}, today.to_dict())
        check("revenue over the average diluted shares of the same months", ((taken / earned - 10.0).abs() < 1e-6).all(), (taken / earned).to_dict())
        check("no doubt of it", sources.doubted_average("NVDA", stated, DAY("1999-01-22")) == "")
    with mock.patch.dict(companies.SPLITS, {"NVDA": (("2026-07-10", 4.0),)}):  # between a quarter's end and its report, which is in the new shares
        late = sources.a_share_over_twelve_months("NVDA", stated, companies.EARNINGS)
    check("a split after a quarter's end and before its report: the report is in the new shares, the figure in those of its date", late.round(6).iloc[-1] == round(6.0 - 2.4 + 1.2 * 4, 6) and late.round(6).iloc[-2] == 7.0, late.to_dict())
    doubt = sources.doubted_average("NVDA", stated, DAY("1999-01-22"))
    check("the split not typed: refused, since the average shares are four times the year before's", "4.00 times those of a year before" in doubt and "a split not in the program" in doubt, doubt)
    check("... but not in the two years after a listing, when preferred shares have become common ones", sources.doubted_average("NVDA", stated, DAY("2025-11-19")) == sources.doubted_average("NVDA", stated, DAY("2024-07-15")) == "")
    with mock.patch.dict(sources.MOVES_SEEN, {"NVDA": ("2025-09-30",)}):
        check("... nor in the year after a move named as true", sources.doubted_average("NVDA", stated, DAY("1999-01-22")) == "")
    with mock.patch.dict(sources.MOVES_SEEN, {"NVDA": ("2025-03-31",)}):
        check("... though in the year after that", "4.00 times" in sources.doubted_average("NVDA", stated, DAY("1999-01-22")))
    with mock.patch.object(sources, "listed_on", return_value=DAY("2025-08-15")), mock.patch.object(sources, "shares_there_were", return_value=pd.Series([500.0, 800.0], index=[DAY("2025-09-30"), DAY("2026-06-30")])), mock.patch.dict(companies.SPLITS, {"NVDA": ()}):
        young = sources.Stated(EARNED, {span: (1000.0, filed) for span, (_figure, filed) in EARNED.items()}, {span: (100.0, filed) for span, (_figure, filed) in EARNED.items()})
        whole = sources.a_share_over_twelve_months("NVDA", young, companies.EARNINGS).round(6).to_dict()
        with mock.patch.object(sources, "listed_on", return_value=DAY("2025-04-10")):
            second = sources.a_share_over_twelve_months("NVDA", sources.Stated(EARNED, young.revenue, {span: (10.0 if span[1] < DAY("2025-07-01") else 100.0, filed) for span, (_figure, filed) in EARNED.items()}), companies.EARNINGS)
        # 600 in 2025 and 120 to June, less 24 in the June before, over 100 x 365 + 100 x 181 - 10 x 181 days' shares; a sum of the figures a share is 4.8.
        check("... and in the year after, the income over the average shares: no figure a share from before the listing is taken off", abs(second.iloc[-1] - 696.0 / ((365 * 100 + 181 * 100 - 181 * 10) / 365)) < 1e-4, second.to_dict())
        check("twelve months that began before the listing: over all the shares there are, not the common ones' average", whole == {DAY("2024-12-31"): 4.0, DAY("2025-12-31"): 1.2, DAY("2026-03-31"): round(700 / 800, 6), DAY("2026-06-30"): 0.6}, whole)

    asked: list[str] = []
    rows = [(f"{start + pd.Timedelta(days=1):%Y-%m-%d}", f"{end:%Y-%m-%d}", figure, f"{filed:%Y-%m-%d}") for (start, end), (figure, filed) in EARNED.items()]
    later = [*rows, ("2025-01-01", "2025-12-31", 9.9, "2026-07-20"), ("2025-12-01", "2025-12-31", 5.0, "2026-02-01")]

    def get(url: str) -> SimpleNamespace:
        asked.append(url)
        if missing in url:
            raise _not_there()
        return concept(later if "EarningsPerShare" in url else [(first, last, 100.0, filed) for first, last, _figure, filed in rows])

    missing = "nothing"
    held = pd.Series([6.0], index=[DAY("2025-12-31")])
    listed = DAY("1999-01-22")
    with answered(get), mock.patch.dict(companies.SPLITS, {"NVDA": ()}):
        early = sources.results_carried_on("NVDA", companies.EARNINGS, held, DAY("2026-04-15"), listed)
        check("nothing asked before a quarter's results may be out", early.equals(held) and not asked, asked)
        found = sources.results_carried_on("NVDA", companies.EARNINGS, held, DAY("2026-08-01"), listed)
        check("each quarter filed since is added, as first filed, what is baked kept", found.round(6).to_dict() == {DAY("2025-12-31"): 6.0, DAY("2026-03-31"): 7.0, DAY("2026-06-30"): 4.8}, found.to_dict())
        check("... from five answers, two of them of its revenue's names", len(asked) == 5 and all("companyconcept/CIK0001045810/us-gaap/" in url for url in asked), asked)
        newest = found.iloc[-1:]
        waits, said = silently(lambda: sources.results_carried_on("NVDA", companies.EARNINGS, newest, DAY("2026-10-25"), listed))
        check("not filed yet: said, and what is baked kept", waits.equals(newest) and "not filed yet" in said, said)
        late = raised(lambda: sources.results_carried_on("NVDA", companies.EARNINGS, newest, DAY("2027-01-10"), listed))
        check("overdue: a fault", "no results of NVDA's since 2026-06-30" in late, late)
        # A quarter that no report gives (Lilly's of 2013-03, whose report named its earnings otherwise), the next one there.
        full = list(rows)
        rows[:] = later[:] = [each for each in rows if each[1] != "2026-03-31"]
        sources.forget_answers()
        hole = raised(lambda: sources.results_carried_on("NVDA", companies.EARNINGS, held, DAY("2026-08-01"), listed))
        check("a quarter missing before the next: a fault, not a hole left in the file", "no twelve months between 2025-12-31 and 2026-06-30" in hole, hole)
        rows[:], later[:] = full, full
        sources.forget_answers()
        # Meta's report of 2012-10-24: the earnings' signs reversed in the SEC's tables.
        losing = lambda url: concept([(start, end, -100.0 if "NetIncomeLoss" in url and end == "2026-06-30" else 100.0 if "EarningsPerShare" not in url else figure, day) for start, end, figure, day in full])
        with answered(losing):
            reversed_sign = raised(lambda: sources.results_carried_on("NVDA", companies.EARNINGS, held, DAY("2026-08-01"), listed))
        check("earnings a share of the other sign than the net income: refused", "of the other sign than its net income to 2026-06-30" in reversed_sign, reversed_sign)
        # Alphabet's revenue, renamed in 2025-07: its last year stands under the old name.
        renamed = lambda url: concept([each for each in full if ("Revenues" in url) == (each[3] >= "2026-07-01")] if "Revenue" in url else [(start, end, 100.0, day) for start, end, _figure, day in full])
        with answered(renamed):
            both = sources.results_carried_on("NVDA", companies.REVENUE, held, DAY("2026-08-01"), listed)
            under = sources._first_filed(1, ("Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax"))
        check("revenue that changed its name: its last year taken from the old one, each figure as first filed", len(both) == 3 and len(under) == len(full), both.to_dict())
        quadrupled = lambda url: concept(later if "EarningsPerShare" in url else [(start, end, 100.0 if day < "2026-05-01" else 400.0, day) for start, end, _figure, day in rows])
        with answered(quadrupled):
            unsaid = raised(lambda: sources.results_carried_on("NVDA", companies.EARNINGS, held, DAY("2026-08-01"), listed))
        check("shares that quadruple with no split typed: the job refuses the quarter", "a split not in the program" in unsaid, unsaid)
        early = [raised(lambda day=day: sources.results_carried_on("ANT", companies.EARNINGS, None, DAY(day), DAY("2026-07-02"))) for day in ("2027-04-20", "2027-10-20")]
        check("a company just listed is waited for to its first yearly report", early[0] == "" and "no results of ANT's since 2026-07-02" in early[1], early)
        first = [sources.first_results("ANT", companies.EARNINGS, DAY(day), DAY("2025-12-20")) for day in ("2026-02-01", "2026-04-25")]
        check("a company with none: its first twelve months after its listing, once they may be out", first == [False, True], first)
        begun = sources.results_carried_on("ANT", companies.EARNINGS, None, DAY("2026-08-01"), DAY("2025-12-20"))
        check("... those that end after it alone", begun.index[0] == DAY("2025-12-31") and len(begun) == 3, begun.to_dict())
    missing = "companyconcept"
    with answered(get):
        none = silently(lambda: sources.first_results("ANT", companies.EARNINGS, DAY("2026-04-25"), DAY("2025-12-20")))[0]
        check("no table of its reports yet: none, and no fault", none is False)
    prices = pd.Series([180.0], index=[DAY("2025-12-31")])
    with answered(the_sec(managers(190.0, 190.0, 190.05, 0))):
        carried = sources.prices_carried_on("NVDA", prices, pd.Series([1.0, 2.0], index=[DAY("2025-12-31"), DAY("2026-03-31")]))
    check("a share's price goes with the value it is in, no quarter without one", carried.to_dict() == {DAY("2025-12-31"): 180.0, DAY("2026-03-31"): 190.0} and sources.prices_carried_on("NVDA", prices, prices).equals(prices), carried.to_dict())


def statement(lengths: tuple[int, ...], ends: tuple[str, ...], earned: tuple[str, ...], revenue: tuple[str, ...], shares: tuple[str, ...], title: str = "Consolidated Statements of Earnings - USD ($) $ in Millions") -> str:
    """Berkshire Hathaway's statement of earnings as the SEC lays it out, with class B's rows and a division's revenue after class A's."""
    def row(*cells: str) -> str:
        return "<tr>" + "".join(f'<td class="nump">{cell}</td>' for cell in cells) + "</tr>"

    blank = ("",) * len(ends)
    return "<table>" + "<tr>" + f'<th class="tl" colspan="2" rowspan="2"><div>{title}</div></th>' + "".join(f"<th>{length} Months Ended</th>" for length in lengths) + "</tr>" + "<tr>" + "".join(f"<th><div>{end}</div></th>" for end in ends) + "</tr>" + (
        row("Total revenues", "", *revenue) + row("Equivalent Class A [Member]", "", *blank) + row("Net earnings per average equivalent", "", *earned) + row("Average equivalent shares outstanding", "", *shares)
        + row("Equivalent Class B [Member]", "", *blank) + row("Net earnings per average equivalent", "[1]", *("$ 9.99",) * len(ends)) + row("Average equivalent shares outstanding", "", *("9",) * len(ends))
        + row("Insurance and Other [Member]", "", *blank) + row("Total revenues", "", *("1",) * len(ends))) + "</table>"


def check_by_class() -> None:
    print("-- a company that states its results by class of share")
    pages = {
        "2026-02-20": statement((12,), ("Dec. 31, 2025", "Dec. 31, 2024"), ("$ 46,500", "$ 61,500"), ("371,000", "370,000"), ("1,440,000", "1,441,000")),
        "2025-05-02": statement((3,), ("Mar. 31, 2025", "Mar. 31, 2024"), ("$ 3,000", "$ 8,000"), ("90,000", "89,000"), ("1,440,000", "1,441,000")),
        "2026-05-04": statement((3,), ("Mar. 31, 2026", "Mar. 31, 2025"), ("$ (1,500)", "$ 3,200"), ("94,000", "90,500"), ("1,438,000", "1,440,000")),
        "2026-08-08": statement((3, 6), ("Jun. 30, 2026", "Jun. 30, 2025", "Jun. 30, 2026", "Jun. 30, 2025"), ("$ 6,000", "$ 9,000", "$ 4,500", "$ 12,000"), ("95,000", "92,000", "189,000", "182,000"), ("1,430,000",) * 4),
    }
    found = sources.parse_earnings_by_class(pages["2026-08-08"], 1500.0)
    half = found[DAY("2025-12-31"), DAY("2026-06-30")]
    check("each column by its months, class A's as class B's, the whole revenue and no division's", len(found) == 4 and half == (3.0, 189e9, 1430000 * 1500.0) and found[DAY("2026-03-31"), DAY("2026-06-30")][0] == 4.0, found)
    check("a loss in brackets", sources.parse_earnings_by_class(pages["2026-05-04"], 1500.0)[DAY("2025-12-31"), DAY("2026-03-31")][0] == -1.0)
    wrong = {"another page": statement((3,), ("Mar. 31, 2026",), ("$ 1",), ("2",), ("3",), title="Consolidated Balance Sheets - USD ($) $ in Millions"), "a row gone": pages["2026-05-04"].replace("Total revenues", "Revenues")}
    refused = {name: raised(lambda page=page: sources.parse_earnings_by_class(page, 1500.0)) for name, page in wrong.items()}
    check("laid out otherwise: refused in words", "no statement of earnings" in refused["another page"] and "no revenue" in refused["a row gone"], refused)

    def get(url: str) -> SimpleNamespace:
        if "submissions" in url:
            return _json({"filings": {"recent": {"reportDate": list(pages), "form": ["10-K" if day == "2026-02-20" else "10-Q" for day in pages], "accessionNumber": list(pages), "filingDate": list(pages)}, "files": []}})
        return SimpleNamespace(text=next(page for day, page in pages.items() if day.replace("-", "") in url and url.endswith("R4.htm")))

    with answered(get):
        carried = {measure: sources.results_carried_on("BRK", measure, pd.Series([31.0], index=[DAY("2025-12-31")]), DAY("2026-08-20"), DAY("1999-03-31")).round(4).to_dict() for measure in (companies.EARNINGS, companies.REVENUE)}
    check("twelve months from its reports, each figure as first filed", carried[companies.EARNINGS] == {DAY("2025-12-31"): 31.0, DAY("2026-03-31"): 28.0, DAY("2026-06-30"): 26.0}, carried)
    check("a reader for each whose results the SEC's tables lack", set(sources.READERS) == {"BRK", "TSM", "ASML"}, sorted(sources.READERS))


TSMC_SAYS = (
    "TSMC Reports Third Quarter EPS of NT$29.43 HSINCHU, Taiwan, R.O.C., Oct. 15, 2026 -- TSMC today announced consolidated revenue of NT$1,494.24 billion, net income of NT$763.10 billion, and diluted earnings per share of "
    "NT$29.43 (US$4.60 per ADR unit) for the third quarter ended September 30, 2026. In US dollars, third quarter revenue was $46.72 billion, which increased 41.2% year-over-year. "
    "(Unit: NT$ million, except for EPS) 3Q26 Amount a 3Q25 Amount 2Q26 Amount YoY Inc. (Dec.) % QoQ Inc. (Dec.) % Net sales 1,494,243 989,918 1,300,000 50.9 14.9 Net income 763,100 452,302 700,000 68.7 9.0 EPS (NT$) 29.43 b 17.44 c 27.00 "
    "a: 3Q2026 figures have not been approved by Board of Directors b: Based on 25,930 million weighted average outstanding shares"
)
ASML_SAYS = (
    "ASML - Summary US GAAP Consolidated Statements of Operations (unaudited, in millions euro, except per share data) Three months ended, Nine months ended, Sep 28, Sep 27, Sep 28, Sep 27, 2025 2026 2025 2026 Net system sales 5,554.2 7,000.0 16,889.7 20,000.0 "
    "Net service and field option sales 1,962.0 2,500.0 6,059.8 7,300.0 Total net sales 7,516.2 9,500.0 22,949.5 27,300.0 Net income 2,124.5 2,900.0 6,770.0 8,100.0 Basic net income per ordinary share 5.49 7.55 17.38 21.00 "
    "Diluted net income per ordinary share 1) 5.48 7.54 17.37 20.97 Weighted average number of ordinary shares used in computing per share amounts (in millions): Basic 387.4 384.0 389.5 385.6 Diluted 1) 387.6 384.6 389.8 386.2"
)


def check_releases() -> None:
    print("-- TSMC's and ASML's releases")
    end = DAY("2026-09-30")
    taiwan = releases.tsmc_result(releases.plain(TSMC_SAYS), end)
    check("TSMC's quarter in its own U.S. dollars, a share of five", taiwan == {(DAY("2026-06-30"), end): releases.Result(4.6, 46.72e9, 5186e6)}, taiwan)
    refused = raised(lambda: releases.tsmc_result(TSMC_SAYS.replace("1,494,243", "1,594,243"), end)), raised(lambda: releases.tsmc_result(TSMC_SAYS.replace("per ADR unit", "each"), end))
    check("... refused where its sentence and its table disagree, or a figure isn't found", "its first sentence says" in refused[0] and "worded otherwise" in refused[1], refused)
    check("... another quarter's, and another exhibit: neither", releases.tsmc_result(TSMC_SAYS, DAY("2026-06-30")) is None and releases.tsmc_result("TSMC September 2026 Revenue Report", end) is None)
    dutch = releases.asml_result(ASML_SAYS, end)
    check("ASML's four columns, each on its own Sunday, begun at the calendar's quarter", dutch is not None and dutch[DAY("2026-06-30"), DAY("2026-09-27")] == releases.Result(7.54, 9500e6, 384.6e6) and dutch[DAY("2024-12-31"), DAY("2025-09-28")] == releases.Result(17.37, 22949.5e6, 389.8e6) and len(dutch) == 4, dutch)
    check("... in thousands; a loss in brackets", releases.asml_result(ASML_SAYS.replace("2026 Net system", "2026 (in thousands) Net system").replace("5.48 7.54", "(5.48) 7.54"), end)[DAY("2025-06-30"), DAY("2025-09-28")][:2] == (-5.48, 7516.2 * 1e3))
    check("... none by international rules, nor of another quarter; a row short of a figure refused", releases.asml_result("IFRS " + ASML_SAYS, end) is None and releases.asml_result(ASML_SAYS, DAY("2026-06-30")) is None and "laid out otherwise" in raised(lambda: releases.asml_result(ASML_SAYS.replace("5.48 7.54 17.37", "5.48 7.54"), end)))
    ends = pd.to_datetime(["2025-12-31", "2026-03-31", "2026-06-30", "2026-09-30"])
    asked: list[str] = []

    def get(url: str) -> SimpleNamespace:
        asked.append(url)
        if "submissions" in url:
            listed = [("6-K", when + pd.Timedelta(days=days), size, f"0-{place}-{size}", name) for place, when in enumerate(ends) for days, size, name in ((10, 100_000, "tsm-revenue.htm"), (15, 2_000_000, "tsm-20260101x6k.htm"), (44, 9_000_000, "tsm-fs.htm"))]
            return _json({"filings": {"recent": dict(zip(("form", "filingDate", "size", "accessionNumber", "primaryDocument"), map(list, zip(*[(form, f"{day:%Y-%m-%d}", size, number, name) for form, day, size, number, name in listed]))))}})
        if url.endswith("-index.htm"):
            return SimpleNamespace(text='<a href="/Archives/x/ex991.htm">ex991.htm</a></td> <td scope="row">EX-99.1</td>')
        when = ends[int(url.split("/")[-2][1])]
        this, before, last = (f"{day.quarter}Q{day.year % 100}" for day in (when, when - pd.DateOffset(years=1), when - pd.offsets.QuarterEnd()))
        return SimpleNamespace(text=TSMC_SAYS.replace("3Q26 Amount a 3Q25 Amount 2Q26", f"{this} Amount a {before} Amount {last}"))

    held = pd.Series([15.0], index=[DAY("2026-06-30")])
    with answered(get):
        carried = [sources.results_carried_on("TSM", measure, held, DAY("2026-10-20"), DAY("1999-03-31")) for measure in (companies.EARNINGS, companies.REVENUE)]
        requests = len(asked)
    check("twelve months from the last four releases, asked for once for both", [round(float(each.iloc[-1]), 3) for each in carried] == [18.4, round(4 * 46.72 / 5.186, 3)] and requests == 9 and list(carried[0].index) == [DAY("2026-06-30"), end], (carried, requests))
    with answered(get):
        asked.clear()
        ends = ends[:3]
        waits, said = silently(lambda: sources.results_carried_on("TSM", companies.EARNINGS, held, DAY("2026-10-20"), DAY("1999-03-31")))
    check("its newest quarter not out: one request, and nothing more is asked", waits.equals(held) and "not filed yet" in said and len(asked) == 1, asked)


def _not_there() -> Exception:
    failure = RuntimeError("404 Not Found")
    failure.response = SimpleNamespace(status_code=404)
    return failure


def share_curves(line: str) -> tuple[list, str]:
    """``company_share_curves`` of the one company ``line`` ticks, at the flat rates."""
    drawn = config(line)
    drawn = replace(drawn, start=drawn.start or DAY("1990-01-01"), end=drawn.end or PINNED)
    company = next(each for each in COMPANIES if getattr(drawn, each.show_field))
    with no_rates_asked():
        return silently(lambda: plotting.company_share_curves(company, drawn.fx_reference(company.key)[1][0], drawn, adjusted=drawn.fx_adjusted, listed_alone=drawn.ttm, value_drawn=drawn.company_value))


def check_share_figures() -> None:
    print("-- a share's figures as baked")
    for code in COMPANY_CODES:
        value, price = baked(code), companies.per_share(code, companies.PRICE, PINNED)
        if not price.index.equals(value.index):
            check(f"{code}: a price for each market value, and no other", False, value.index.symmetric_difference(price.index))
    held = {code: {measure: companies.per_share(code, measure, PINNED) for measure in (companies.PRICE, companies.EARNINGS, companies.REVENUE)} for code in COMPANY_CODES}
    check("a price for every market value of every company", all(held[code][companies.PRICE].index.equals(baked(code).index) for code in COMPANY_CODES))
    check("results of every company but Anthropic, which has filed none since its listing", [code for code in COMPANY_CODES if held[code][companies.EARNINGS].empty or held[code][companies.REVENUE].empty] == ["ANT"])
    gaps = {f"{code} {measure}": [f"{day:%Y-%m-%d}" for day, before in zip(values.index[1:], values.index) if (day - before).days > 105] for code, each in held.items() for measure, values in each.items() if measure != companies.PRICE and len(values)}
    yearly = {f"ASML {measure}": ["2000-12-31", "2001-12-31", "2002-06-30", "2002-12-31"] for measure in (companies.EARNINGS, companies.REVENUE)}  # its reports before 2003 are by the year and the half-year
    yearly |= {f"SKHY {measure}": [f"{year}-{end}" for year in range(2005, 2008) for end in ("06-30", "12-31")] for measure in (companies.EARNINGS, companies.REVENUE)}  # its reports before 2008 are by the half-year
    yearly |= {"SAMSUNG earnings": ["1998-12-31", "1999-12-31", "2000-06-30", "2000-12-31"], "SAMSUNG revenue": [f"{year}-12-31" for year in range(1998, 2009)]}  # the group's sales by the year alone to 2008
    check("no quarter missing between a company's first results and its last, but ASML's before 2002-12, SK hynix's before 2008, Samsung's before 2001 and its revenue before 2009", {name: days for name, days in gaps.items() if days} == yearly, {name: days for name, days in gaps.items() if days})
    begins = {code: f"{held[code][companies.EARNINGS].index[0]:%Y-%m-%d}" for code in COMPANY_CODES if not held[code][companies.EARNINGS].empty}
    check("... from about where the prices begin, from the listing, or from the first that could be read", {code: begins[code] for code in ("AAPL", "MSFT", "MU", "LLY", "BRK", "AMD", "JPM", "WMT")}
          == {"AAPL": "1993-09-24", "MSFT": "1993-09-30", "MU": "1993-09-02", "LLY": "1993-12-31", "BRK": "1993-12-31", "AMD": "1993-12-26", "JPM": "1993-12-31", "WMT": "1994-01-31"} and all(
        0 <= (DAY(begins[code]) - baked(code).index[0]).days <= 92 for code in ("NVDA", "GOOG", "AMZN", "META", "AVGO", "TSLA", "SPCX")) and begins["TSM"] == "2003-09-30" and begins["ASML"] == "1999-12-31", begins)
    margin = {code: held[code][companies.EARNINGS] / held[code][companies.REVENUE] for code in begins}
    apart = {code: [f"{day:%Y-%m-%d}" for day in held[code][companies.EARNINGS].index.symmetric_difference(held[code][companies.REVENUE].index)] for code in begins}
    check("earnings and revenue on the same dates, but Walmart's first two, whose revenue of 1993-04 no report gives, and Samsung's between two years' ends before 2008-12, and no margin above 0.7 but SK hynix's, a gain of 53 trillion won on its investments in the quarter to 2026-06 in it", {code: days for code, days in apart.items() if days} == {"WMT": ["1994-01-31", "1994-04-30"], "SAMSUNG": ["2000-06-30", *(f"{day:%Y-%m-%d}" for day in pd.date_range("2001-03-31", "2008-09-30", freq="QE") if day.month != 12)]} and all(each.max() < 0.7 for code, each in margin.items() if code != "SKHY") and margin["SKHY"].loc[:"2026-03-31"].max() < 0.7 < margin["SKHY"].max() < 0.87, {code: round(float(each.max()), 2) for code, each in margin.items()})
    moved = {f"{code} {day:%Y-%m-%d}": round(move, 2) for code in COMPANY_CODES for day, move in (held[code][companies.PRICE] / held[code][companies.PRICE].shift()).dropna().items() if not 1 / 4.0 < move < 4.0}
    check("no split left in a price: none moves by over 4 times in a quarter (AMD's fell to 0.28 of itself in 2001-09)", not moved, moved)
    # The shares there are, in today's: by them a split left out or put twice shows at once, and so does a class of shares not counted.
    now = {code: (baked(code) / baked_share(code, companies.PRICE)) * [companies.split_between(code, day, DAY.max) for day in baked(code).index] for code in COMPANY_CODES}
    steps = {code: (each / each.shift() - 1).dropna() for code, each in now.items()}
    early = {(code, f"{day:%Y-%m}") for code, each in steps.items() for day, step in each.loc[:"1999-03-31"].items() if abs(step) > 0.015}
    check("to 1999-03 the shares move by over 1.5 % in a quarter only where some were sold, given for a business, for loans or for work, or taken in", early == {
        ("AMD", "1995-03"), ("AMD", "1996-03"), ("JPM", "1994-09"), ("JPM", "1995-06"), ("JPM", "1996-03"), ("LLY", "1995-09"), ("AAPL", "1998-03"), ("AMZN", "1998-06"), ("AMZN", "1998-09"),
        ("AMZN", "1998-12"), ("MU", "1998-09"), ("TSM", "1998-09"), ("BRK", "1996-12"), ("BRK", "1998-12"), ("AMD", "1996-12"), ("JPM", "1996-12"), ("MSFT", "1998-12"), ("NVDA", "1999-03"),
        ("SAMSUNG", "1998-06"), ("SAMSUNG", "1998-09"), ("SAMSUNG", "1999-03")}, sorted(early))
    large = {(code, f"{day:%Y-%m}") for code, each in steps.items() for day, step in each.items() if not 1 / 1.33 < 1 + step < 1.33}
    check("... and over all the years by a third or more only in the great mergers: Chemical's and Chase's, J.P. Morgan's, Bank One's, Broadcom's and Xilinx'", large == {
        ("JPM", "1996-03"), ("JPM", "2000-12"), ("JPM", "2004-09"), ("AVGO", "2016-03"), ("AMD", "2022-03")}, sorted(large))
    # A year's revenue over the average shares, both as the report prints them (Berkshire's a class A share's, a thirtieth here), and AMD's four quarters across its merger.
    year = {("AAPL", "1995-09-29"): 11062 / 123.047, ("LLY", "1995-12-31"): 6763.8 / 584.049, ("MSFT", "1996-06-30"): 8671 / 640, ("AMD", "1995-12-31"): 2429.724 / 107.035, ("JPM", "1995-12-31"): 8455 / 263.8,
            ("MU", "1995-08-31"): 2952.7 / 216.2, ("BRK", "1995-12-31"): 4487.7 / 1.187102 / 30}
    got = {(code, day): float(baked_share(code, companies.REVENUE).get(DAY(day), float("nan"))) for code, day in year}
    check("a year's revenue a share is the report's own revenue over its own shares", all(abs(got[each] / figure - 1) < 0.002 for each, figure in year.items()), {each: (round(got[each], 3), round(figure, 3)) for each, figure in year.items()})
    # Between two years' ends the revenue is over the mean of the four quarters' own average shares (57.4), as the reports and the releases of the fourth quarters print them:
    # AMD's to 2005-06 (from 359 million by subtraction), Nvidia's to 2009-10 (515), Broadcom's to 2018-08 (415), Meta's to 2013-09 (2,630) and ten more; and Meta's earnings then, the four quarters' published ones.
    # Millions: the revenue of the twelve months, and the shares of each quarter with its days.
    four = {("AMD", "2005-06-26"): (4989.711, ((417.576, 91), (375.308, 91), (393.077, 91), (405.739, 91))), ("NVDA", "2009-10-25"): (2825.097, ((537.595, 91), (542.307, 91), (546.639, 91), (574.381, 91))),
            ("AVGO", "2018-08-05"): (20248.0, ((424, 91), (426, 98), (448, 91), (441, 91))), ("META", "2013-09-30"): (6871.0, ((2506, 92), (2499, 90), (2502, 91), (2528, 92))),
            ("AMZN", "2002-06-30"): (3407.48, ((368.052, 92), (384.045, 92), (373.031, 90), (376.937, 91))), ("AMZN", "2013-09-30"): (70133, ((461, 92), (463, 90), (456, 91), (457, 92))),
            ("TSLA", "2020-06-30"): (25708, ((184, 92), (187, 92), (199, 91), (207, 91))), ("MU", "2005-12-01"): (4981.7, ((701.3, 91), (648.2, 91), (650.0, 91), (707.1, 91))),
            ("ASML", "2006-04-02"): (2473.677, ((542.348, 91), (486.156, 91), (487.253, 97), (545.732, 92))), ("LLY", "2018-09-30"): (24277.8, ((1051.091, 92), (1049.8, 90), (1030.2, 91), (1026.3, 92))),
            ("GOOG", "2016-06-30"): (81761, ((694.319, 92), (697.025, 92), (699.311, 91), (696.847, 91))), ("JPM", "2009-06-30"): (82611, ((3444.6, 92), (3737.5, 92), (3758.7, 90), (3824.1, 91))),
            ("MSFT", "2003-03-31"): (31375, ((11061, 91), (10916, 92), (10882, 92), (10864, 90))), ("WMT", "2003-07-31"): (251307, ((4434, 92), (4425, 92), (4395, 89), (4388, 92)))}
    drawn = {(code, day): float(baked_share(code, companies.REVENUE)[DAY(day)]) for code, day in four}
    check("between years' ends a revenue a share is over the mean of the four quarters' own average shares", all(
        abs(drawn[each] / (revenue / (sum(shares * days for shares, days in spans) / sum(days for _shares, days in spans))) - 1) < 1e-4 for each, (revenue, spans) in four.items()), drawn)
    check("... and Meta's earnings then are its four quarters' published ones", abs(float(baked_share("META", companies.EARNINGS)[DAY("2013-09-30")]) - (0.03 + 0.09 + 0.13 + 0.17)) < 0.006)
    # The SEC's table gives Amazon's quarter to 2012-12-31 the figures of a year before (0.38 and 17,431 million for 0.21 and 21,268), as its yearly report has them there.
    check("... and Amazon's to 2013-09: the year, with these nine months, less the nine of the year before", abs(float(baked_share("AMZN", companies.EARNINGS)[DAY("2013-09-30")]) - (0.21 + 0.07)) < 0.006)
    quarters = {"1996-03-31": 0.59 + 0.30 + 0.07 + 0.18, "1996-06-30": 0.30 + 0.07 + 0.18 - 0.26, "1996-09-29": 0.07 + 0.18 - 0.26 - 0.28}
    held_then = {day: float(baked_share("AMD", companies.EARNINGS)[DAY(day)]) for day in quarters}
    check("AMD's twelve months across its merger with NexGen: the quarters its later reports give, a profit to 1996-06 and a loss to 1996-09", all(abs(held_then[day] - figure) < 0.035 for day, figure in quarters.items()), held_then)
    # Each a figure the company stated itself, in the shares of that day: a report's, diluted, for the year.
    said = {("AAPL", "2025-09-27"): 7.46, ("NVDA", "2026-01-25"): 4.90, ("WMT", "2026-01-31"): 2.73, ("TSLA", "2025-12-31"): 1.08, ("META", "2025-12-31"): 23.49,
            ("MSFT", "2000-06-30"): 1.70, ("AMZN", "2001-12-31"): -1.56, ("MU", "2001-08-30"): -1.05, ("WMT", "2005-01-31"): 2.41, ("GOOG", "2005-12-31"): 5.02, ("LLY", "2007-12-31"): 2.71, ("JPM", "2007-12-31"): 4.38,
            ("AAPL", "1995-09-29"): 3.45, ("MSFT", "1995-06-30"): 2.32, ("MU", "1995-08-31"): 3.90, ("WMT", "1995-01-31"): 1.17, ("LLY", "1996-12-31"): 2.72, ("JPM", "1993-12-31"): 5.77, ("BRK", "1996-12-31"): round(2064.79 / 30, 4),  # by the rules of those years, but Lilly's, whose 1.36 of 1998 is of half a share
            ("AMD", "1995-12-31"): 2.81, ("LLY", "1999-09-30"): 2.26,
            ("BRK", "2008-12-31"): round(3224 / 30, 4), ("BRK", "2025-12-31"): round(46563 / 1500, 4), ("ASML", "2025-12-31"): 24.71}
    found = {(code, day): float(baked_share(code, companies.EARNINGS).get(DAY(day), float("nan"))) for code, day in said}
    check("a year's earnings are the yearly report's own", all(abs(found[each] - figure) < 0.006 for each, figure in said.items()), found)


def baked_share(code: str, measure: str) -> pd.Series:
    """A share's figures of ``code`` as its file holds them, in the shares of each date."""
    return companies.read_series(companies.COMPANIES_BAKED_SOURCE, companies.share_code(code, measure)).loc[:PINNED]


def check_share_lines() -> None:
    print("-- a share's lines on the chart")
    check("none by default; the market value is", share_curves("--compan:aapl")[0] == [] and PlotConfig().company_value and not any(getattr(PlotConfig(), each.field) for each in COMPANY_SHARE_CURVES))
    three, said = share_curves("--compan:aapl --share --earn --reve -s:1990 --daily")
    kept = {curve.label: curve for curve in three}
    check("each named, in its colour, its values the figures in today's shares", list(kept) == ["Apple share price in USD", "Apple TTM revenue per share in USD", "Apple TTM earnings per share in USD"]
          and all(curve.values.equals(companies.per_share("AAPL", each.measure, PINNED)) and curve.style["color"] == each.colour and curve.figures_alone for curve, each in zip(three, COMPANY_SHARE_CURVES)), list(kept))
    check("price and revenue on one log axis, earnings on a linear one", [(curve.axis_group, curve.linear) for curve in three] == [("company_share", False), ("company_share", False), ("company_earnings", True)]
          and [curve.axis_label for curve in three] == ["Share Price & TTM Revenue per Share in USD (Log Scale)"] * 2 + ["TTM Earnings per Share in USD"], [curve.axis_label for curve in three])
    check("... whose label names what is on it alone", share_curves("--compan:aapl --share")[0][0].axis_label == "Share Price in USD (Log Scale)")
    check("the log says where each comes from", "Apple's share price: at each quarter's end" in said and "Apple's results over twelve months" in said and "as first filed" in said, said)
    check("joined by straight lines with Daily values, held in steps without", all("drawstyle" not in curve.style for curve in three) and all(curve.style.get("drawstyle") == "steps-post" for curve in share_curves("--compan:aapl --share --earn --reve --no-daily")[0]))
    both, said = share_curves("--compan:tsla --share --earn --no-mark -s:1990")
    before = next(curve for curve in both if curve.estimated)
    check("a price before the listing dashed, an estimate, its stretch to the listed line apart", before.label == "Tesla share price in USD, before listing, estimated" and before.style["linestyle"] != "-" and before.join.iloc[-1] == both[0].values.iloc[0]
          and abs(before.values.iloc[0] * 15.0 / companies._before_listing().query("company == 'TSLA'")["price"].iloc[0] - 1.0) < 1e-9 and "Tesla's share price before its listing is what some shares were sold or valued at" in said, (before.values.to_dict(), said))
    check("... not for the changes, and the earnings begin at the listing", [curve.estimated for curve in share_curves("--compan:tsla --share --ttm")[0]] == [False] and not any(curve.estimated for curve in both if curve.kind == "company_earnings") and both[-1].values.index[0] >= baked("TSLA").index[0])
    cad, _said = share_curves("--na:ca,us --compan:aapl --share --earn --master:CAD -s:1990")
    usd, _said = share_curves("--na:ca,us --compan:aapl --share --earn -s:1990")
    check("in one currency, U.S. dollars, or the master's", {curve.currency for curve in usd} == {"USD"} and {curve.currency for curve in cad} == {"CAD"} and all(((a.values / b.values - 1.25).abs() < 1e-9).all() for a, b in zip(cad, usd)))
    euro, _said = share_curves("--na:de,us --compan:asml --share --earn --reve --master:EUR -s:1990")
    dollars, _said = share_curves("--compan:asml --share --earn --reve -s:1990")
    check("ASML's results, stated in euro, as stated in euro and turned into dollars", euro[2].values.equals(companies.per_share("ASML", companies.EARNINGS, PINNED)) and abs(float((dollars[2].values / euro[2].values).iloc[-1]) - 1.25) < 1e-9 and abs(float((dollars[0].values / euro[0].values).iloc[-1]) - 1.25) < 1e-9)
    none, said = share_curves("--compan:nvda,aapl --share --master:AAPL")
    check("none in another company, and said", none == [] and "billionths of Apple" in said, said)
    ant, said = share_curves("--compan:ant --share --earn")
    check("Anthropic: its price, and no earnings yet, said", [curve.kind for curve in ant] == ["company_price"] * 2 and "Anthropic has no TTM earnings per share by the End" in said, said)
    real, said = share_curves("--compan:aapl --share --earn --fx:real -s:1990")
    check("adjusted for inflation: at the newest month's prices, said in the label, the axis and the log", abs(real[0].values.iloc[0] / usd[0].values.iloc[0] - 2) < 1e-9 and real[1].label == "Apple TTM earnings per share in USD at 2026-11 prices"
          and real[1].axis_label == "Inf. Adj. TTM Earnings per Share in USD at 2026-11 Prices" and "Figures of a share adjusted for inflation" in said, (real[1].axis_label, said))
    with mock.patch.object(companies, "read_series", return_value=None):
        gone, said = share_curves("--compan:aapl --share --earn")
    check("their files gone: said, no line", not gone and "Apple's share price is not in the program's history" in said and "no TTM earnings per share" in said, said)

    def axes_of(line: str) -> dict[str, tuple[str, str, bool]]:
        figure = chart(line, "amd")[0]
        figure.canvas.draw()
        left = next(ax for ax in figure.axes if ax.get_xlabel() == "Date")
        return {export.series_of(each)[0]: (ax.get_yscale(), ax.get_ylabel(), ax is left) for ax in figure.axes for each in ax.get_lines() if export.series_of(each)}

    every = axes_of("--compan:amd --share --earn --reve -s:2009")
    check("the market value on the right, the earnings on the left, linear, price and revenue outside", {name.removeprefix("AMD "): (scale, left) for name, (scale, _label, left) in every.items()} == {
        "market value in USD": ("log", False), "share price in USD": ("log", False), "TTM revenue per share in USD": ("log", False), "TTM earnings per share in USD": ("linear", True)}, every)
    lone = axes_of("--compan:amd --earn --no-mark -s:2009")
    check("earnings alone: on the right, mirrored on the left, linear", lone == {"AMD TTM earnings per share in USD": ("linear", "TTM Earnings per Share in USD", False)}, lone)
    figure, said, _config = chart("--compan:amd --earn --no-mark --reg -s:2009", "amd")
    check("no segments are fitted to earnings, and the log says why", "no segments are fitted to AMD TTM earnings per share in USD" in said and not any(line.get_label() == "_regression" for ax in figure.axes for line in ax.get_lines()), said)
    lowest = points(figure, "AMD TTM earnings per share in USD").min()
    check("a loss is drawn", lowest < -1.0 and any(ax.get_ylim()[0] < lowest for ax in figure.axes), lowest)
    apple = chart("--compan:aapl --share --earn --reve --ttm -s:2015", "aapl")[0]
    changed = points(apple, "Apple TTM earnings per share in USD")
    figures = companies.per_share("AAPL", companies.EARNINGS, PINNED)
    check("changes of a year of 52 weeks: each quarter against the same one a year before, a day or a week off", len(changed) >= 40 and abs(changed.iloc[-1] - (figures.iloc[-1] / figures.iloc[-5] - 1) * 100) < 1e-6, (len(changed), changed.tail(1).to_dict()))
    near = {start: points(chart(f"--compan:aapl --earn --ttm -s:{start}", "aapl")[0], "Apple TTM earnings per share in USD").index[0] for start in ("2023-09-20", "2023-09-28")}
    check("... from the first quarter in the window, though the one a year before it ended days sooner in the year", set(near.values()) == {DAY("2023-09-30")}, near)
    limited = {}
    for typed in ("--share --no-mark --nvda:top:10t --nvda:bottom:100b", "--share --no-mark --nvda:top:500 --nvda:bottom:1", "--share --nvda:top:500 --nvda:bottom:1", "--share --no-mark --nvda:bottom:-3", "--earn --no-mark --nvda:bottom:-3 --nvda:top:12"):
        figure, said, _config = chart(f"--compan:nvda {typed} -s:2015", "nvda")
        limited[typed] = tuple(round(float(each), 3) for each in next(ax for ax in figure.axes if ax.get_xlabel() != "Date").get_ylim()), "is passed over" in said
    ranges = list(limited.values())
    check("limits that hold none of what is on the right axis are passed over, and said; those that hold some stand; a loss may bound earnings alone", ranges[0][1] and ranges[0][0][1] < 1000 and ranges[1] == ((1.0, 500.0), False)
          and ranges[2][1] and ranges[2][0][1] > 1e12 and ranges[3][1] and ranges[3][0][0] > 0 and ranges[4] == ((-3.0, 12.0), False), limited)
    money = [format_a_share(*each) for each in ((186.434, "$"), (1120.7, "$"), (0.04404, "$"), (-1.1, "$"), (-0.0441, "C$"), (0.999, "$"), (0.0, "$"))]
    check("written to the cent, a loss with a hyphen, a price under one to three figures", money == ["$186.43", "$1,120.70", "$0.044", "-$1.10", "-C$0.0441", "$1.00", "$0"], money)
    line = config("--compan:nvda --share --earn --reve")
    words = {name: export._said_worked_out([(name, "fx:USD a share")], line, "nvda") for name in ("Nvidia share price in USD", "Nvidia TTM earnings per share in USD", "Nvidia TTM revenue per share in USD", "Canadian shares in CAD")}
    check("a saved file says how each is worked out, and names the SEC's reports", [any(part in said for part in ("a share's price", "added up from", "worked out: twelve")) for said in words.values()] == [True, True, True, False]
          and all((export.SEC_NAMED in export._acknowledged([(name, "fx:")], line, "nvda")) == bool(said) for name, said in words.items()), words)
    figure, _said, line = chart("--compan:aapl --share --earn --reve -s:2015", "aapl")
    table = export.chart_data(figure, line, "aapl")
    check("... and in what unit", dict(zip(table.names, table.units)) == {"Apple market value in USD": "USD", "Apple share price in USD": "USD a share", "Apple TTM revenue per share in USD": "USD a share", "Apple TTM earnings per share in USD": "USD a share"}, table.units)
    basis = {line: (redraw.basis(config(line), "nvda"), redraw.basis(config(line), "cdn"), redraw.basis(config(line), compare.CHART.key)) for line in ("--na:ca,us --compan:nvda --com:companies", "--na:ca,us --compan:nvda --com:companies --share", "--na:ca,us --compan:nvda --com:companies --no-mark")}
    plain, *others = basis.values()
    check("ticking one draws the companies' charts again, no nation's and not the comparison", all(each[0] != plain[0] and each[1:] == plain[1:] for each in others))
    shown = {tab: frontend.block_shown("company-curves", tab) for tab in ("nvda", "ant", "cdn", "xau", "eqca", compare.CHART.key, None)}
    check("their boxes on a company's tab alone", [tab for tab, on in shown.items() if on] == ["nvda", "ant"], shown)


# ---------------------------------------------------------------------------
# Those not listed in New York: index funds' reports (form N-PORT), and the tables typed by hand
# ---------------------------------------------------------------------------

def fund_report(series: str, held: dict[str, tuple[float, float, float]], prefix: str = "", extra: str = "") -> str:
    """A form N-PORT of the fund ``series`` holding each ISIN of ``held``: (its price in its own currency, that currency's units to a U.S. dollar, the shares held)."""
    rows = "".join(
        f'<{prefix}invstOrSec><{prefix}name>X</{prefix}name><{prefix}identifiers><{prefix}isin value="{isin}"/></{prefix}identifiers><{prefix}balance>{shares}</{prefix}balance><{prefix}units>NS</{prefix}units>'
        f'<{prefix}currencyConditional curCd="KRW" exchangeRt="{rate}"/><{prefix}valUSD>{price * shares / rate!r}</{prefix}valUSD></{prefix}invstOrSec>'
        for isin, (price, rate, shares) in held.items())
    return f"<{prefix}edgarSubmission><{prefix}genInfo><{prefix}seriesName>A Fund</{prefix}seriesName><{prefix}seriesId>{series}</{prefix}seriesId></{prefix}genInfo>{rows}{extra}</{prefix}edgarSubmission>"


@contextlib.contextmanager
def the_funds(reports: dict[tuple[str, str], list[str]], refused: Exception | None = None):
    """The SEC stood in for: each family's reports of a quarter, (family, the quarter's end) to their texts, in the order they were filed, a day apart, each after the first of its quarter's three an amended one ("" for one whose first bytes fail); ``refused`` answers everything else. Yields what was asked, whole and in part."""
    asked: dict[str, list[str]] = {"whole": [], "start": []}
    texts = {f"{abroad.FAMILIES[family]}-{when}-{place}": text for (family, when), each in reports.items() for place, text in enumerate(each)}

    def get(url: str):
        asked["whole"].append(url)
        if refused is not None:
            raise refused
        for family, cik in abroad.FAMILIES.items():
            if url.endswith(f"CIK{cik:010d}.json"):
                mine = [number for number in texts if number.startswith(f"{cik}-")]
                return _json({"filings": {"recent": {
                    "reportDate": [number[len(str(cik)) + 1:][:10] for number in mine] + ["2026-03-31"], "form": ["NPORT-P/A" if number.endswith("-2") else "NPORT-P" for number in mine] + ["497"],
                    "accessionNumber": [*mine, "0-0"], "filingDate": [f"2026-05-2{number[-1]}" for number in mine] + ["2026-05-29"]}}})
        return SimpleNamespace(text=text_of(url))

    def text_of(url: str) -> str:
        return next(text for number, text in texts.items() if f"/{number.replace('-', '')}/primary_doc.xml" in url)

    def get_start(url: str, size: int) -> str:
        asked["start"].append(url)
        if text_of(url) == "refused":
            raise http.SourceRefused("the SEC refused the request (403)")
        if not text_of(url):
            raise ConnectionError("404 for that report")
        return text_of(url)[:size]

    abroad.forget_answers()
    with mock.patch.object(abroad, "sec_get", get), mock.patch.object(abroad, "sec_get_start", get_start):
        yield asked
    abroad.forget_answers()


HYNIX, OTHER_FUND = abroad.ABROAD["SKHY"], "S000000001"
HYNIX_ISIN = HYNIX.shares[abroad.COMMON]


def both_families(prices: tuple[float, float], when: str = "2026-03-31", rates: tuple[float, float] = (1500.0, 1500.0), held: tuple[float, float] = (1000.0, 50.0)) -> dict[tuple[str, str], list[str]]:
    """Both families' reports of ``when``, SK hynix's share at ``prices`` won, 0 for a fund that holds none; another fund's report filed after each, so read before it."""
    return {(family, when): [fund_report(series, {HYNIX_ISIN: (price, rate, shares)} if price else {"XX": (1.0, 1.0, 1.0)}, prefix="ns1:"), fund_report(OTHER_FUND, {HYNIX_ISIN: (1.0, 1.0, 1.0)})]
            for (family, series), price, rate, shares in zip(HYNIX.funds.items(), prices, rates, held)}


def check_funds() -> None:
    print("-- a price from index funds' reports")
    check("the companies so priced: those no manager's list is read for", set(abroad.ABROAD) == companies.FUND_PRICED == set(COMPANY_CODES) - set(sources.FILERS) and tuple(sources.FILERS) == tuple(code for code in COMPANY_CODES if code not in companies.FUND_PRICED))
    text = fund_report("S000000009", {"A": (300.0, 1500.0, 10.0), "B": (5.0, 1.0, 3.0)}, extra=(
        '<invstOrSec><identifiers><isin value="A"/></identifiers><balance>30</balance><units>NS</units><currencyConditional curCd="KRW" exchangeRt="1500"/><valUSD>6.0</valUSD></invstOrSec>'
        '<invstOrSec><identifiers><isin value="C"/></identifiers><balance>30</balance><units>PA</units><valUSD>6.0</valUSD></invstOrSec>'
        '<invstOrSec><identifiers><isin value="D"/></identifiers><balance>-30</balance><units>NS</units><valUSD>-6.0</valUSD></invstOrSec>'
        '<invstOrSec><identifiers><isin value="E"/></identifiers><balance>4</balance><units>NS</units><curCd>USD</curCd><valUSD>8.0</valUSD></invstOrSec>'))
    held = abroad.parse_fund_holdings(text)
    check("two positions in a share taken together; a bond, a share owed left out; one in U.S. dollars at 1", set(held) == {"A", "B", "E"} and held["A"].shares == 40.0 and abs(held["A"].usd - 0.2) < 1e-12 and held["A"].rate == 1500.0 and held["E"] == abroad.Holding(2.0, 1.0, 4.0), held)
    check("a report's fund, by its first bytes; none where they don't say", (abroad.parse_series(text[:200]), abroad.parse_series("<x>")) == ("S000000009", ""))

    def price(reports) -> tuple[object, dict[str, list[str]]]:
        with the_funds(reports) as asked:
            try:
                return abroad.price_abroad("SKHY", abroad.COMMON, QUARTER), asked
            except ValueError as failure:
                return failure, asked

    agreed, asked = price(both_families((900000.0, 900000.0)))
    check("two families alike: the price in U.S. dollars", isinstance(agreed, float) and abs(agreed - 600.0) < 1e-9, agreed)
    check("... each fund found by the first bytes of its family's reports, that one alone read whole", len(asked["start"]) == 4 and sum(url.endswith(".xml") for url in asked["whole"]) == 2, asked)
    for name, reports, words in (
        ("a price that one of them moved, 0.2 % apart: refused", both_families((900000.0, 901800.0)), "the funds differ on SKHY's common share"),
        ("the price alike and the exchange rate not: refused", both_families((900000.0, 900000.0), rates=(1500.0, 1510.0)), "the funds differ"),
        ("one family alone that holds it: refused", both_families((900000.0, 0.0)), "SPDR alone holds SKHY's common share"),
        ("neither: refused", both_families((0.0, 0.0)), "no family alone holds"),
        ("alike in U.S. dollars and not in won: refused", both_families((900000.0, 906000.0), rates=(1500.0, 1510.0)), "the funds differ"),
    ):
        failure, _asked = price(reports)
        check(name, isinstance(failure, ValueError) and not isinstance(failure, sources.NotYet) and words in str(failure), failure)
    late, _asked = price({key: each for key, each in both_families((900000.0, 900000.0)).items() if key[0] == "SPDR"})
    check("a family's report not out: not yet", isinstance(late, sources.NotYet) and "Franklin's fund has not reported" in str(late), late)
    amended = both_families((909000.0, 900000.0))
    amended["SPDR", "2026-03-31"].append(fund_report(HYNIX.funds["SPDR"], {HYNIX_ISIN: (900000.0, 1500.0, 1000.0)}))
    mended, _asked = price(amended)
    check("a report amended since: as amended", isinstance(mended, float) and abs(mended - 600.0) < 1e-9, mended)
    unread = both_families((900000.0, 900000.0))
    unread["SPDR", "2026-03-31"].append("")
    past, _asked = price(unread)
    check("another fund's report that can't be read: passed over", isinstance(past, float) and abs(past - 600.0) < 1e-9, past)
    unread["SPDR", "2026-03-31"] = [""]
    failure, _asked = price(unread)
    check("... but where the fund isn't among the others, said, and no quarter that is not out yet", isinstance(failure, ValueError) and not isinstance(failure, sources.NotYet) and "can't be read (404 for that report)" in str(failure), failure)
    unread["SPDR", "2026-03-31"] = ["<html>The site is being mended</html>"]
    failure, _asked = price(unread)
    check("... nor one whose first bytes name no fund, a page in its place", isinstance(failure, ValueError) and not isinstance(failure, sources.NotYet) and "names no fund" in str(failure), failure)
    unread["SPDR", "2026-03-31"] = ["refused"] * 5
    failure, asked = price(unread)
    check("a refusal among the first bytes: no more of them asked for", isinstance(failure, http.SourceRefused) and len(asked["start"]) == 1, (failure, asked))
    with the_funds({}, http.SourceRefused("the SEC refused the request (403)")) as asked:
        answers = [raised(lambda: abroad.price_abroad(code, abroad.COMMON, QUARTER)) for code in (*abroad.ABROAD, *abroad.ABROAD)]
    check("a refusal: every price's fault, and asked once for all of them", all("403" in each for each in answers) and len(asked["whole"]) == 1, (answers, asked))
    near, _asked = price(both_families((900000.0, 900450.0)))
    check("0.05 % apart: taken, their mean", isinstance(near, float) and abs(near - 600.15) < 1e-9, near)

    was = pd.Series([500.0], index=pd.DatetimeIndex([BEFORE]))

    def carried(reports, today: str, splits: tuple[tuple[str, float], ...] = (), seen: tuple[str, ...] = ()) -> tuple[object, dict[str, list[str]]]:
        with the_funds(reports) as asked, mock.patch.dict(companies.SPLITS, {"SKHY": splits}), mock.patch.dict(sources.MOVES_SEEN, {"SKHY": seen}):
            try:
                return silently(lambda: abroad.prices_abroad("SKHY", abroad.COMMON, was, DAY(today)))[0], asked
            except ValueError as failure:
                return str(failure), asked

    before = both_families((750000.0, 750000.0), "2025-12-31")
    nothing, asked = carried(both_families((900000.0, 900000.0)), "2026-05-23")
    check("no quarter due: nothing asked, nothing changed", isinstance(nothing, pd.Series) and nothing.equals(was) and not asked["whole"], nothing)
    due, asked = carried(both_families((900000.0, 900000.0)), "2026-05-24")
    check("one due: added, those baked as they were, the quarter before's reports not asked for", isinstance(due, pd.Series) and due.tolist() == [500.0, 600.0] and due.index[-1] == QUARTER and all("20260331" in url for url in asked["whole"] if url.endswith(".xml")), due)
    waiting, _asked = carried({}, "2026-06-20")
    overdue, _asked = carried({}, "2026-06-30")
    check("a report missing: waited for, and a fault once 90 days have passed", isinstance(waiting, pd.Series) and waiting.equals(was) and "91 days after the quarter's end" in str(overdue), (waiting, overdue))
    halved = both_families((375000.0, 375000.0), held=(2000.0, 101.0)) | before
    check("a price halved as the funds' shares doubled: refused, a split not told of", "a split not in the program" in str(carried(halved, "2026-06-01")[0]), carried(halved, "2026-06-01")[0])
    told, _asked = carried(halved, "2026-06-01", (("2026-02-10", 2.0),))
    check("... told of: taken as traded", isinstance(told, pd.Series) and told.iloc[-1] == 250.0, told)
    true, _asked = carried(halved, "2026-06-01", seen=("2026-03-31",))
    check("... or a true move, named as one: taken", isinstance(true, pd.Series) and true.iloc[-1] == 250.0, true)
    alone = both_families((375000.0, 375000.0), held=(2000.0, 101.0)) | {key: each if key[0] == "SPDR" else [fund_report(HYNIX.funds["Franklin"], {"XX": (1.0, 1.0, 1.0)})] for key, each in before.items()}
    one, _asked = carried(alone, "2026-06-01")
    check("... shown by one family alone, the other having held none before: no split is told by that", isinstance(one, pd.Series) and one.iloc[-1] == 250.0, one)
    later = both_families((900000.0, 900000.0), "2026-06-30") | {key: each for key, each in both_families((900000.0, 900000.0)).items() if key[0] == "SPDR"}
    stopped, _asked = carried(later, "2026-06-29")
    gap, _asked = carried(later, "2026-08-30")
    check("a quarter not out and the next one out: neither added, and a fault in time", isinstance(stopped, pd.Series) and stopped.equals(was) and "152 days after the quarter's end" in str(gap), (stopped, gap))
    fallen, _asked = carried(both_families((375000.0, 375000.0)) | before, "2026-06-01")
    check("a price halved with the shares held as they were: taken", isinstance(fallen, pd.Series) and fallen.iloc[-1] == 250.0, fallen)


def check_older(results: pd.DataFrame, table_of: Callable[[str], pd.DataFrame]) -> None:
    """The years before 2019-09 (57.5): prices from the funds' older reports, shares and results by the half-year where that is all there is."""
    files = lambda name: read_series(companies.COMPANIES_BAKED_SOURCE, name)  # noqa: E731
    firsts = files("TENCENT").iloc[0], files("TENCENT_price").iloc[0]
    check("Tencent begins on the day it was listed, at the 3.70 Hong Kong dollars of its offering", abs(firsts[1] * 7.7981 - 3.70) < 1e-6 and firsts[0] == round(firsts[1] * 1680641260, -6) and companies.listed_on("TENCENT") == DAY("2004-06-16"), firsts)
    steps = {day: float(files("TENCENT_price")[DAY(day)]) * rate for day, rate in (("2004-06-30", 7.7995), ("2008-12-31", 7.7501), ("2014-03-31", 7.7584), ("2014-06-30", 7.7506))}
    check("its closing prices in Hong Kong dollars: 4.30, 50.00, 539.50, and 118.20 after five shares were made of one", all(abs(price / want - 1) < 6e-4 for price, want in zip(steps.values(), (4.30, 50.0, 539.5, 118.2))), steps)
    prices = {code: companies.per_share(code, companies.PRICE, PINNED) for code in ("SAMSUNG", "TENCENT")}
    check("a share's price in today's shares goes on across a split: Samsung's fifty for one, Tencent's five", abs(prices["SAMSUNG"][DAY("2018-03-31")] - 2308.847 / 50) < 1e-4 and abs(prices["TENCENT"][DAY("2014-03-31")] - 69.55 / 5) < 1e-3
          and all(0.7 < prices[code][DAY(after)] / prices[code][DAY(before)] < 1.3 for code, before, after in (("SAMSUNG", "2018-03-31", "2018-06-30"), ("TENCENT", "2014-03-31", "2014-06-30"))))
    won = {day: float(files("SKHY_price")[DAY(day)]) * rate / close - 1 for day, rate, close in (("2008-09-30", 1206.95, 20000), ("2010-06-30", 1221.97, 24700), ("2011-09-30", 1178.05, 21350), ("2012-12-31", 1070.57, 25750))}
    check("SK hynix's prices in won, at the rate that makes Samsung's a whole 1,000: on the Korean exchange's steps", all(abs(off) < 1e-4 for off in won.values()), won)
    first = DAY("2009-12-31")
    check("Samsung's value at 2009-12: what it held itself taken off each class", files("SAMSUNG")[first] == round(float(files("SAMSUNG_price")[first]) * (147299337 - 19027950) + float(files("SAMSUNG_preferred")[first]) * (22833427 - 2979693), -6), files("SAMSUNG")[first])
    printed = {("SAMSUNG", "2009-12-31"): 64586.0, ("SAMSUNG", "2017-12-31"): 299868.0, ("SKHY", "2008-12-31"): -10273.0, ("SKHY", "2014-12-31"): 5842.0, ("TENCENT", "2007-12-31"): 0.853, ("TENCENT", "2013-12-31"): 8.298}
    check("a year's earnings a share as the older yearly reports print them", all(float(files(f"{code}_earnings")[DAY(when)]) == figure for (code, when), figure in printed.items()))
    check("SK hynix's twelve months to a June before 2008: the year, plus this half, less the last one", float(files("SKHY_earnings")[DAY("2006-06-30")]) == 4128 + 1365 - 1239)
    check("the first year after a listing goes over all the shares there were", abs(float(files("TENCENT_earnings")[DAY("2004-06-30")]) / ((0.244 * 1321.151 + 0.170 * 1300.263 - 0.103 * 1359.808) / 1680.641260) - 1) < 1e-3)

    def told(last: str, since: str = "2004-06-30", **changed: float) -> str:
        """What is said of SK hynix's result to ``last``, some of its figures changed; left out where none is."""
        table = results.copy()
        row = table.index[(table["company"] == "SKHY") & (table["last"] == DAY(last))][0]
        for column, value in changed.items():
            table[column] = table[column].astype(float)
            table.loc[row, column] = value
        table = table if changed else table.drop(index=row)
        with mock.patch.object(abroad, "_table", side_effect=lambda name: table if name == abroad.RESULTS else table_of(name)):
            return raised(lambda: abroad.results_abroad("SKHY", companies.EARNINGS, DAY(since)))

    apart = [told("2010-06-30", shares=627.506582), told("2009-12-31", shares=520.0, earnings=-347785 / 520), told("2009-12-31", shares=640.0, earnings=-347785 / 640)]
    check("average shares far from those there were: refused, but at a quarter's end named in MOVES_SEEN, as with convertible bonds in 2010", apart[0] == "" and "0.882 times" in apart[1] and "1.09 times" in apart[2], apart)
    gone = {last: told(last) for last in ("2006-06-30", "2007-09-30", "2008-06-30")}
    check("a half-year left out before every quarter was reported: said of nothing; a quarter after: said", not gone["2006-06-30"] and "no twelve months to 2008-09-30" in gone["2007-09-30"] and "no twelve months to 2009-06-30" in gone["2008-06-30"], gone)
    check_samsung_before_2010(results, table_of)
    due = {code: abroad.to_be_typed(code, files(f"{code}_price").index[0], DAY("2026-12-31")) for code in ("SAMSUNG", "SKHY", "TENCENT")}
    check("nothing of the older years is asked to be typed", not any(due.values()), due)


def check_samsung_before_2010(results: pd.DataFrame, table_of: Callable[[str], pd.DataFrame]) -> None:
    """Samsung from 1997-12 (57.5): against the closes it printed itself, at the Federal Reserve's rate of the day, and what its reports leave out."""
    files = {name: read_series(companies.COMPANIES_BAKED_SOURCE, f"SAMSUNG{name}") for name in ("", "_price", "_preferred", "_earnings", "_revenue")}
    common, preferred = files["_price"], files["_preferred"]
    first = DAY("1997-12-31")
    check("Samsung's first value: 98,070,040 common shares and 23,893,427 preferred less those it held, each at its own price", files[""][first] == round(float(common[first]) * (98070040 - 3457318) + float(preferred[first]) * (23893427 - 869693), -6), files[""][first])
    rate = read_series("fred", "DEXKOUS").dropna()
    closes = dict(zip(pd.date_range("2004-03-31", "2007-12-31", freq="QE"), (572000, 477000, 458000, 450500, 502000, 494000, 588000, 659000, 630000, 603000, 664000, 613000, 563000, 566000, 575000, 556000)))
    off = {f"{day:%Y-%m}": float(common[day]) * float(rate.asof(day)) / close - 1 for day, close in closes.items()}
    check("its sixteen closes of 2004 to 2007 as its yearly reports print them, at the official rate, within 0.2 %", all(abs(each) < 0.002 for each in off.values()), off)
    ends = {day: float(preferred[DAY(day)]) * float(rate.asof(DAY(day))) / close - 1 for day, close in (("2001-12-31", 113500), ("2002-12-31", 150000), ("2003-12-31", 245500), ("2005-12-31", 491000))}
    check("its preferred share's at four years' ends as its notes print them", all(abs(each) < 0.001 for each in ends.values()), ends)
    ratio = (preferred / common).loc[:"2004-06-30"]
    guessed = [day for before, day, after in zip(ratio.index, ratio.index[1:], ratio.index[2:]) if abs(ratio[day] - (ratio[before] + ratio[after]) / 2) < 1e-7]
    check("the preferred share's eleven estimated prices, the March and September ones to 2003-09 but 2001-09's: midway between the ratios beside them, and no other", [f"{day:%Y-%m}" for day in guessed]
          == [f"{year}-{month}" for year in range(1998, 2004) for month in ("03", "09") if (year, month) != (2001, "09")], guessed)
    check("... and the comment of its file names each as estimated", all(f"{day:%Y-%m}" in companies.data_file(companies.COMPANIES_BAKED_SOURCE, "SAMSUNG_preferred").read_text(encoding="utf-8").partition("ESTIMATED")[2].partition("date,value")[0] for day in guessed))
    counts = table_of(abroad.COUNTS)
    held = {(f"{row.date:%Y-%m}", row[3]): int(row.shares) for row in counts.loc[counts["company"] == "SAMSUNG"].itertuples()}
    check("its shares at 1999-03: those at the year's end and the 9,580,000 sold in February; with June's sale, those at June's end", held["1999-03", "common"] == held["1998-12", "common"] + 9580000 == held["1999-06", "common"] - 15400000)
    check("... at 2000-09 June's: the 3,000,000 and 400,000 it bought back were bought in October", all(held["2000-09", share] == held["2000-06", share] for share in ("common", "preferred")) and held["2000-12", "preferred"] == held["2000-06", "preferred"] - 400000)
    figures = {"1998-12-31": -3582.0, "1999-12-31": 18877.0, "2000-06-30": 18877.0 + 18147 - 8316, "2004-12-31": 66881.0, "2008-09-30": 48924.0 + 37482 - 33987}
    check("its earnings a share as printed at the years' ends, and added up between them", all(float(files["_earnings"][DAY(day)]) == figure for day, figure in figures.items()), {day: float(files["_earnings"][DAY(day)]) for day in figures})
    revenue = files["_revenue"]
    check("its revenue a share by the year alone to 2008-12, then by the quarter: 118.38 trillion won over 147,963,702 plus the preferred shares there were", [day.month for day in revenue.loc[:"2008-12-31"].index] == [12] * 12
          and abs(float(revenue[DAY("2008-12-31")]) / (118.38e12 / (127963702 + 19853734)) - 1) < 1e-5 and abs(float(revenue[DAY("2009-03-31")]) / ((118.38 + 28.670961 - 26.01) * 1e12) * 147.87e6 - 1) < 2e-3, revenue.loc[:"2009-03-31"])

    def told(last: str, **changed: float) -> str:
        """What is said of Samsung's result to ``last``, some of its figures changed."""
        table = results.copy()
        row = table.index[(table["company"] == "SAMSUNG") & (table["last"] == DAY(last))][0]
        for column, value in changed.items():
            table[column] = table[column].astype(float)
            table.loc[row, column] = value
        with mock.patch.object(abroad, "_table", side_effect=lambda name: table if name == abroad.RESULTS else table_of(name)):
            return raised(lambda: abroad.results_abroad("SAMSUNG", companies.EARNINGS, first))

    blank = float("nan")
    check("an older part of a year with no revenue and no average shares: taken", told("2000-03-31") == "" and told("2005-03-31") == "")
    check("... with earnings that aren't its income's, over the shares there were: refused", "one of the two mistyped" in told("2000-03-31", earnings=8106.0) and "one of the two mistyped" in told("2000-03-31", income=1995717.0), told("2000-03-31", earnings=8106.0))
    check("... with neither earnings nor average shares, or a revenue of nothing: refused", "neither earnings nor average shares" in told("2000-03-31", earnings=blank) and "no revenue" in told("2005-03-31", revenue=0.0), told("2000-03-31", earnings=blank))
    check("nothing else may be blank: a year's revenue, 2008's by the quarter, an average that its report prints", all(words in told(last, **{figure: blank}) for last, figure, words in (
        ("2003-12-31", "revenue", "no revenue"), ("2008-03-31", "revenue", "no revenue"), ("2010-06-30", "revenue", "no revenue"), ("2005-03-31", "shares", "no average shares"), ("2009-06-30", "shares", "no average shares"))))

    def blanked(code: str, last: str) -> str:
        """What is said of ``code``'s rows with the revenue to ``last`` left blank."""
        table = results.copy()
        table.loc[(table["company"] == code) & (table["last"] == DAY(last)), "revenue"] = blank
        with mock.patch.object(abroad, "_table", side_effect=lambda name: table if name == abroad.RESULTS else table_of(name)):
            return raised(lambda: abroad.typed_rows(abroad.RESULTS, code))

    check("... nor any of another company's", all("no revenue" in blanked(code, last) for code, last in (("SKHY", "2006-12-31"), ("TENCENT", "2007-12-31"))))
    # A quarter's end named in MOVES_SEEN loses its guards, and a yearly revenue has none: what was compared with the reports, by a reader of its own, stands by its sum.
    older = {name: [line for line in companies.data_file(companies.COMPANIES_BAKED_SOURCE, name).read_text(encoding="utf-8").splitlines()
                    if line.startswith(("SAMSUNG,", "SKHY,", "TENCENT,")) and line.split(",")[1 if name == abroad.COUNTS else 2] < "2019-09"] for name in (abroad.COUNTS, abroad.RESULTS)}
    sums = {name: (len(lines), hashlib.md5("\n".join(lines).encode()).hexdigest()[:12]) for name, lines in older.items()}
    check("the rows before 2019-09 as they were compared with the companies' reports on 2026-12-31 (one corrected since: its new sum here)", sums == SUMS, sums)


def check_typed() -> None:
    print("-- the tables typed by hand, and what is worked out from them")
    counts, results = abroad._table(abroad.COUNTS), abroad._table(abroad.RESULTS)
    begins = {code: read_series(companies.COMPANIES_BAKED_SOURCE, f"{code}_price").index[0] for code in abroad.ABROAD}
    text = {name: companies.data_file(companies.COMPANIES_BAKED_SOURCE, name).read_text(encoding="utf-8") for name in (abroad.COUNTS, abroad.RESULTS)}
    first = {name: next(line for line in each.splitlines() if line.startswith("SAMSUNG,2025") or line.startswith("SAMSUNG,2025-12-31,common")) for name, each in text.items()}

    def refused(name: str, old: str, new: str, code: str = "SAMSUNG") -> tuple[str, bool]:
        """What is said of the table ``name`` with a row changed, and whether another company's rows are read all the same."""
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / f"{name}.csv"
            path.write_text(text[name].replace(old, new, 1), encoding="utf-8")
            abroad.forget_answers()
            with mock.patch.object(abroad, "data_file", return_value=path):
                failure = raised(lambda: abroad.typed_rows(name, code))
                others = "SAMSONG" in failure or len(abroad.typed_rows(name, "TENCENT")) > 20
        abroad.forget_answers()
        return failure, others

    row = first[abroad.COUNTS]
    figure = row.split(",")[3]
    for name, new, words in (
        ("a company unknown", row.replace("SAMSUNG", "SAMSONG"), "a company unknown: SAMSONG"), ("a class unknown", row.replace(",common,", ",golden,"), "SAMSUNG has no golden share"), ("a row twice", f"{row}\n{row}", "typed twice"),
        ("no source", ",".join(row.split(",")[:4]) + ",", "no source"), ("nought", row.replace(figure, "0"), "not above zero"), ("a day that ends no quarter", row.replace("-31,", "-30,"), "not a quarter's end"),
        ("a year mistyped, to come", row.replace(",2025-", ",2055-"), "a day to come"), ("ten times as many, a figure mistyped", row.replace(figure, figure + "0"), "9.92 times the shares of"),
        ("a tenth more, one given for ten held and not told", row.replace(figure, str(round(int(figure) * 1.1))), "1.09 times the shares of"), ("a tenth as many", row.replace(figure, figure[:-1]), "0.0992 times the shares of"),
        ("a day there isn't", row.replace("-31,", "-32,"), "can't be read: date '2025-"), ("a letter in it", row.replace(figure, f"{figure}o"), f"can't be read: shares '{figure}o'"),
        ("commas in it", row.replace(figure, f"{int(figure):,}"), "cells, not 5"), ("no day", f"SAMSUNG,,{row.split(',', 2)[2]}", "can't be read: date ''"),
    ):
        failure, others = refused(abroad.COUNTS, row, new)
        check(f"a number of shares with {name}: refused, the other companies' read", "counts.csv" in failure and words in failure and others, failure[:300])
    aramco = next(line for line in text[abroad.RESULTS].splitlines() if line.startswith("ARAMCO,2024-01-01,2024-12-31"))
    samsung = next(line for line in text[abroad.RESULTS].splitlines() if line.startswith("SAMSUNG,2026-01-01,2026-03-31,,7056,47101190,133873444,"))
    newest = next(line for line in text[abroad.RESULTS].splitlines() if line.startswith("SAMSUNG,2026-01-01,2026-09-30,,29012,193578792,500626123,"))
    jumps = "times that of the one before it, a figure mistyped"
    for name, old, new, words in (
        ("neither earnings nor income", aramco, aramco.replace(",105038,", ",,"), "2024-12-31: no income"), ("a span that ends before it begins", aramco, aramco.replace("2024-01-01", "2025-01-01"), "not of the year to date"),
        ("no revenue", aramco, aramco.replace(",480446,", ",,"), "no revenue"), ("a row twice", aramco, f"{aramco}\n{aramco}", "typed twice"), ("earnings and no income", samsung, samsung.replace(",47101190,", ",,"), "2026-03-31: no income"),
        ("the first day of the year before's row", samsung, samsung.replace("2026-01-01", "2025-01-01"), "not of the year to date"), ("a first day a month late", samsung, samsung.replace("2026-01-01", "2026-02-01"), "not of the year to date"),
        ("no average shares", samsung, samsung.replace(",6674.972,", ",,"), "no average shares"), ("earnings ten times too small", samsung, samsung.replace(",7056,", ",705.6,"), "over 5% off the income"),
        ("earnings with a wrong sign", samsung, samsung.replace(",7056,", ",-7056,"), "over 5% off the income"), ("an income ten times too large", samsung, samsung.replace(",47101190,", ",471011900,"), "over 5% off the income"),
        ("a revenue ten times too large", samsung, samsung.replace(",133873444,", ",1338734440,"), jumps), ("a revenue ten times too small", samsung, samsung.replace(",133873444,", ",13387344,"), jumps),
        ("a revenue ten times too large, the newest", newest, newest.replace(",500626123,", ",5006261230,"), f"2026-09-30: the quarter's own revenue 27.4 {jumps}"),
        ("a year's revenue ten times too small", aramco, aramco.replace(",480446,", ",48044,"), f"-2.57 {jumps}"),
        ("the third quarter's own figures typed for the nine months'", newest, newest.replace(",29012,193578792,", f",{29012 - 18420},{193578792 - 122905000},"), "2026-09-30: the quarter's own income is a loss after a profit"),
        ("the income of the year before's row", samsung, samsung.replace(",7056,47101190,", ",1192,8028407,"), "2025-03-31: the income of another row"),
        ("a day there isn't", samsung, samsung.replace("2026-03-31", "2026-03-32"), "2026-01-01,2026-03-32: can't be read: last '2026-03-32'"), ("commas in a figure", samsung, samsung.replace(",47101190,", ',"47,101,190",'), "can't be read: income '47,101,190'"),
        ("a mistyped day its shares are counted on", samsung, samsung.replace(",,7056,", ",2026-04-31,7056,"), "can't be read: counted '2026-04-31'"),
    ):
        code = old.partition(",")[0]
        failure, others = refused(abroad.RESULTS, old, new, code)
        check(f"a result with {name}: refused, the other companies' read", f"results.csv, {code}" in failure and words in failure and others, failure[:300])
    with mock.patch.dict(sources.MOVES_SEEN, {"SAMSUNG": (*sources.MOVES_SEEN["SAMSUNG"], "2026-03-31", "2026-06-30", "2026-09-30")}):
        true = [refused(abroad.RESULTS, samsung, samsung.replace(old, new), "SAMSUNG")[0] for old, new in ((",133873444,", ",280000000,"), (",7056,", ",6000,"))]
    check("... a true one, named in MOVES_SEEN: taken", true == ["", ""], true)

    def doubted(**changed: object) -> str:
        """What is said of Tencent's newest result with some of its figures changed."""
        table = abroad._table(abroad.RESULTS).copy()
        last = table.index[(table["company"] == "TENCENT") & (table["last"] == DAY("2026-09-30"))][0]
        for column, value in changed.items():
            table[column] = table[column].astype(float)
            table.loc[last, column] = value
        kept = abroad._table
        with mock.patch.object(abroad, "_table", side_effect=lambda name: table if name == abroad.RESULTS else kept(name)):
            return raised(lambda: abroad.results_abroad("TENCENT", companies.EARNINGS, DAY("2019-09-30")))

    apart = [doubted(earnings=193.54, income=1777270.0), doubted(shares=91560.0, earnings=1.9354), doubted(shares=915.6, earnings=193.54), doubted(earnings=19.355)]
    check("a figure typed ten times too large: its earnings and income by the revenue, its average shares by those there are; too few of them too", "times the revenue" in apart[0] and "10.1 times those there were" in apart[1] and "0.101 times those there were" in apart[2] and not apart[3], apart)
    check("a result in the shares of after a split, not said to be: refused", "goes into the column counted" in doubted(earnings=19.354 / 5, shares=9156.0 * 5))
    kept = abroad._table
    for name, day, words in (("a year left out, its next quarters typed", "2025-12-31", "no twelve months to 2026-03-31, 2026-06-30, 2026-09-30"), ("a quarter left out, the year after typed", "2025-06-30", "no twelve months to 2026-06-30")):
        fewer = results.loc[~((results["company"] == "TENCENT") & (results["last"] == DAY(day)))]
        with mock.patch.object(abroad, "_table", side_effect=lambda table, fewer=fewer: fewer if table == abroad.RESULTS else kept(table)):
            said = [raised(lambda: abroad.results_abroad("TENCENT", measure, DAY("2019-09-30"))) for measure in (companies.EARNINGS, companies.REVENUE)]
        check(f"{name}: said, no quarter passed over in silence", all(words in each for each in said), said)
    check_older(results, kept)
    check("each row's source an address", counts["source"].str.startswith("https://").all() and results["source"].str.startswith("https://").all())

    shares = abroad.shares_abroad
    check("the shares of a day: its own row's; the nearest one's, by the splits between", shares("TENCENT", "common", DAY("2025-12-31")) == 9120235999 and shares("TENCENT", "common", DAY("2025-12-20")) == 9120235999
          and shares("TENCENT", "common", DAY("2025-11-15")) == 9120235999 != shares("TENCENT", "common", DAY("2025-11-14"))  # as near to 2025-09-30: the later
          and abs(shares("ARAMCO", "common", DAY("2022-06-30")) / (199911.7e6 * 1.1) - 1) < 1e-12 and shares("ARAMCO", "common", DAY("2022-03-31")) == 199911.7e6)
    files = lambda name: read_series(companies.COMPANIES_BAKED_SOURCE, name)  # noqa: E731
    today = files("TENCENT").index[-1] + pd.Timedelta(days=abroad.FUNDS_AFTER_DAYS - 1)
    again = {(code, measure): abroad.carried_on_abroad(code, measure, files, today) for code in abroad.ABROAD for measure in ("", companies.PRICE, companies.EARNINGS, companies.REVENUE)} | {
        ("SAMSUNG", abroad.PREFERRED): abroad.carried_on_abroad("SAMSUNG", abroad.PREFERRED, files, today)}
    off = [f"{code} {measure}" for (code, measure), each in again.items() if not (each.equals(files(f"{code}_{measure}" if measure else code)) or (each.index.equals(files(f"{code}_{measure}" if measure else code).index) and np.allclose(each, files(f"{code}_{measure}" if measure else code), rtol=1e-12)))]
    check("every baked file is what the tables and the prices give, no quarter being due", not off, off)
    day = DAY("2025-12-31")
    both = float(files("SAMSUNG_price")[day]) * 5827808935 + float(files("SAMSUNG_preferred")[day]) * 802371203
    check("Samsung's value: the common shares at their price and the preferred at theirs", abs(float(files("SAMSUNG")[day]) / both - 1) < 1e-5, (float(files("SAMSUNG")[day]), both))
    won = {when: float(files("SKHY_price")[DAY(when)]) * rate for when, rate in (("2022-12-31", 1264.5), ("2023-12-31", 1287.9))}  # the rates of the funds' reports
    check("SK hynix's prices of 2022-12 and 2023-12 are the lowest close of 2022 and the highest of 2023's last quarter in its prospectus", abs(won["2022-12-31"] - 75000) < 1 and abs(won["2023-12-31"] - 141500) < 1, won)
    # As its yearly reports print them, two decimals for Saudi Aramco's in riyals; 2024's in the shares of 2024.
    printed = {("SAMSUNG", "2024-12-31"): 4950.0, ("SKHY", "2023-12-31"): -13244.0, ("TENCENT", "2025-12-31"): 24.153}
    check("a year's earnings a share as the yearly report prints them", all(float(files(f"{code}_earnings")[DAY(when)]) == figure for (code, when), figure in printed.items())
          and all(abs(float(files("ARAMCO_earnings")[DAY(when)]) * 3.75 - riyals) < 0.0051 for when, riyals in (("2023-12-31", 1.87), ("2024-12-31", 1.63), ("2025-12-31", 1.44))))
    check("twelve months across a year's end: the year, plus this year to date, less the same of the year before", float(files("TENCENT_earnings")[DAY("2026-09-30")]) == round(24.153 + 19.354 - 17.882, 6) and float(files("SAMSUNG_earnings")[DAY("2026-03-31")]) == 6603 + 7056 - 1192)
    check("revenue over the average diluted shares, Samsung's of both classes", abs(float(files("SAMSUNG_revenue")[day]) / (333605938e6 / 6702754e3) - 1) < 1e-5 and abs(float(files("ARAMCO_revenue")[day]) / (445654 / 241882) - 1) < 1e-5)

    # A quarter whose number of shares isn't typed yet, then typed: the tables and the prices to ``PINNED``, whatever has been typed since.
    counts, results = counts.loc[counts["date"] <= PINNED], results.loc[results["last"] <= PINNED]
    files = lambda name: read_series(companies.COMPANIES_BAKED_SOURCE, name).loc[:PINNED]  # noqa: E731
    pinned = mock.patch.object(abroad, "_table", side_effect=lambda name: counts if name == abroad.COUNTS else results)
    pinned.start()
    to_day = mock.patch.object(abroad, "_now", return_value=DAY("2027-08-20"))
    to_day.start()
    later = {"TENCENT_price": pd.concat([files("TENCENT_price"), pd.Series([float(files("TENCENT_price").iloc[-1])], index=pd.DatetimeIndex(["2026-12-31"]))])}
    history = lambda name: later.get(name, files(name))  # noqa: E731
    waiting = abroad.carried_on_abroad("TENCENT", "", history, DAY("2027-01-10"))
    typed = pd.concat([counts, counts.iloc[[-1]].assign(company="TENCENT", date=DAY("2026-12-31"), shares=9.0e9)])
    with mock.patch.object(abroad, "_table", side_effect=lambda name: typed if name == abroad.COUNTS else results):
        after = abroad.carried_on_abroad("TENCENT", "", history, DAY("2027-01-10"))
    price = float(later["TENCENT_price"].iloc[-1])
    check("a quarter not typed yet: at the number before it; worked out again once it is typed", waiting.iloc[-1] == round(price * 9092605595, -6) and after.iloc[-1] == round(price * 9.0e9, -6) and after.iloc[:-1].equals(waiting.iloc[:-1]), (waiting.iloc[-1], after.iloc[-1]))
    due = {code: tuple(abroad.to_be_typed(code, begins[code], DAY(day)) for day in ("2027-04-29", "2027-04-30")) for code in abroad.ABROAD}
    wanted = {code: f"{code}: to be typed from its own report: " + ", ".join([*(f"its {share} shares at 2026-12-31 (counts.csv)" for share in each.shares), "its results to 2026-12-31 (results.csv)"]) for code, each in abroad.ABROAD.items()}
    check("what is to be typed: nothing for 119 days, then the number of each class and the results by name", all(not early and late == wanted[code] for code, (early, late) in due.items()), due)
    more = pd.concat([counts, counts.iloc[[-1]].assign(company="TENCENT", date=DAY("2027-03-31"), shares=9.0e9)]), pd.concat([results, results.iloc[[-1]].assign(company="TENCENT", first=DAY("2027-01-01"), last=DAY("2027-03-31"), income=float(results.iloc[-1]["income"]) + 1)])
    with mock.patch.object(abroad, "_table", side_effect=lambda name: more[0] if name == abroad.COUNTS else more[1]):
        skipped = abroad.to_be_typed("TENCENT", begins["TENCENT"], DAY("2027-08-20"))
        with mock.patch.object(abroad, "_now", return_value=DAY("2027-03-01")):
            early = raised(lambda: abroad.to_be_typed("TENCENT", begins["TENCENT"], DAY("2027-03-01")))
    check("... a quarter left out and the next one typed: said, and the next one refused before its day", skipped == wanted["TENCENT"] and "a day to come" in early, (skipped, early))
    without = counts.loc[~((counts["company"] == "SAMSUNG") & (counts["class"] == "preferred") & (counts["date"] == DAY("2026-03-31")))]
    with mock.patch.object(abroad, "_table", side_effect=lambda name: without if name == abroad.COUNTS else results):
        hole = abroad.to_be_typed("SAMSUNG", begins["SAMSUNG"], DAY("2026-12-29"))
    check("... a class left out in the middle, the newer ones typed: said", hole == "SAMSUNG: to be typed from its own report: its preferred shares at 2026-03-31 (counts.csv)", hole)
    yearly = [abroad.to_be_typed("ARAMCO", begins["ARAMCO"], DAY(day)) for day in ("2026-12-29", "2027-07-29")]
    check("... a company that gives its own shares once a year asked for them once a year", not yearly[0] and yearly[1].count("counts.csv") == 1 and yearly[1].endswith("its results to 2027-03-31 (results.csv)"), yearly)
    late = raised(lambda: abroad.carried_on_abroad("SKHY", companies.EARNINGS, files, DAY("2027-04-30")))
    check("... said as a fault of its results, its value not held up", "SKHY: to be typed" in late and len(abroad.values_abroad("SKHY", {"common": files("SKHY_price")})) == len(files("SKHY")), late)
    with mock.patch.dict(companies.SPLITS, {"TENCENT": (("2027-02-10", 5.0),)}):
        typed = pd.concat([counts, counts.iloc[[-1]].assign(company="TENCENT", date=DAY("2027-03-31"), shares=4.5e10)])
        with mock.patch.object(abroad, "typed_rows", return_value=typed.loc[typed["company"] == "TENCENT"]):
            split = [abroad.shares_abroad("TENCENT", "common", DAY(day)) for day in ("2027-02-20", "2027-02-09", "2026-10-20")]
    check("a number typed after a split: undone for a day before it", split == [4.5e10, 9.0e9, 9092605595.0], split)
    prices = {share: files(f"SAMSUNG_{'price' if share == 'common' else share}") for share in ("common", "preferred")}
    check("classes priced on different dates: refused", "prices on different dates" in raised(lambda: abroad.values_abroad("SAMSUNG", prices | {"preferred": prices["preferred"].iloc[:-1]})))
    leapt = pd.concat([files("TENCENT_price").iloc[:-1], files("TENCENT_price").iloc[-1:] * 3.4])
    check("a value over three times the quarter's before: refused", "a split not in the program" in raised(lambda: abroad.values_abroad("TENCENT", {"common": leapt})))
    check("a file of prices gone: said", "have no history to add to" in raised(lambda: abroad.carried_on_abroad("TENCENT", "", lambda name: None, DAY("2026-12-20"))))
    # Its results don't wait for the funds: nothing is asked for them, whatever the day.
    with the_funds({}, http.SourceRefused("the SEC refused the request (403)")) as asked, mock.patch.object(abroad, "_table", side_effect=lambda name: counts if name == abroad.COUNTS else results):
        kept = abroad.carried_on_abroad("SKHY", companies.EARNINGS, files, DAY("2027-04-01"))
    check("the results asked of no fund", len(kept) == len(files("SKHY_earnings")) and not asked["whole"], asked)
    pinned.stop()
    to_day.stop()


def check_abroad_bake() -> None:
    print("-- the daily job's bake of them, and the first bytes of a report")
    asked: list[tuple[str, str]] = []

    def carried(code: str, measure: str, history, _today) -> pd.Series:
        asked.append((code, measure))
        return history(f"{code}_{measure}" if measure else code)

    forgotten = mock.Mock()
    unchanged = {name: (lambda place: lambda *args: args[place])(place) for name, place in (("carried_on", 1), ("prices_carried_on", 1), ("results_carried_on", 2))}
    with tempfile.TemporaryDirectory() as folder, mock.patch.object(abroad, "carried_on_abroad", carried), mock.patch.object(abroad, "forget_answers", forgotten), mock.patch.multiple(sources, first_results=lambda *_args: False, **unchanged):
        baked_now, _said = silently(lambda: bake.bake_companies_history(Path(folder)))
        same = [each.code for each in baked_now if each.error or not each.written]
        written = {path.stem for path in Path(folder).glob("*.csv")}
    check("each file of theirs by their own reader, the preferred share's too, the others by the managers'", sorted(asked) == sorted([(code, measure) for code in abroad.ABROAD for measure in ("", "price", "earnings", "revenue")] + [("SAMSUNG", "preferred")])
          and not same and written == set(bake.companies_baked_codes()) and forgotten.called, (sorted(asked), same))

    def answer(pieces: list[bytes], status: int = 200):
        closing = mock.MagicMock(status_code=status)
        closing.raise_for_status.side_effect = requests.HTTPError(f"{status} for that address") if status >= 400 else None
        closing.iter_content.return_value = iter(pieces)
        closing.__enter__.return_value = closing
        return mock.patch.object(http.SEC_SESSION, "get", return_value=closing)

    with mock.patch.object(http.time, "sleep"):
        with answer([b"<seri", b"esId>S000014048<", b"never read"]):
            start = silently(lambda: http.sec_get_start("https://www.sec.gov/x", 20))[0]
        with answer([], 403):
            refusal = raised(lambda: silently(lambda: http.sec_get_start("https://www.sec.gov/x", 20)), http.SourceRefused)
        with answer([b"<seriesId>S000014048"], 500):
            failure = raised(lambda: silently(lambda: http.sec_get_start("https://www.sec.gov/x", 20)), requests.HTTPError)
    check("the first bytes, however short the pieces they come in; a refusal said as one, a failure as another", start == "<seriesId>S000014048" and "refused the request (403)" in refusal and "500 for that address" in failure, (start, refusal, failure))


def check_abroad_words() -> None:
    print("-- whose reports a figure is said to be from")
    check("whose holdings the prices are from", [companies.holders_named(codes) for codes in (["NVDA"], ["SAMSUNG", "SKHY"], ["TENCENT", "NVDA"])] == ["money managers'", "index funds'", "money managers' and index funds'"])
    line = config("--na:kr --compan:nvda,samsung,amd --share")
    told = {name: (export._acknowledged([(name, "fx:")], line, "nvda"), export._said_worked_out([(name, "fx:")], line, "nvda")) for name in ("Nvidia market value in USD", "Samsung market value in KRW", "Samsung share price in KRW", "KRW per SK hynix")}
    check("a saved file: Nvidia's as before; Samsung's and SK hynix's from index funds' reports and their own", export.SEC_NAMED in told["Nvidia market value in USD"][0] and "money managers' reports" in told["Nvidia market value in USD"][1]
          and all("index funds' reports to the U.S. Securities and Exchange Commission and the companies' own reports" in source and "money managers" not in source + words and "index funds' reports" in words for name, (source, words) in told.items() if not name.startswith("Nvidia")), told)
    pair = [("Nvidia market value in USD", "companies"), ("Tencent market value in USD", "companies")]
    check("... both kinds: both", "money managers' and index funds' reports" in export._acknowledged(pair, line, "nvda") and "from money managers' and index funds' reports, times" in export._said_worked_out(pair, line, "nvda"))
    kept, said = curves("--compan:nvda,samsung")
    check("the message log", bool(kept) and "from money managers' and index funds' reports to the U.S." in said and "from index funds' reports" in curves("--compan:samsung,tencent")[1], said)
    check("the exchange rate's source", "index funds' filings with the SEC and its own reports" in commodities.price_source("SKHY", QUARTER) and commodities.price_source("NVDA", QUARTER).endswith("worked out from filings with the SEC"))
    drawn = replace(config("--compan:samsung,nvda --master:SAMSUNG"), start=DAY("2019-01-01"), end=PINNED)
    nvidia = next(company for company in COMPANIES if company.currency == "NVDA")
    with no_rates_asked():
        against, said = silently(lambda: plotting.company_curves([(nvidia, "SAMSUNG")], drawn, adjusted=False, by_company=False, listed_alone=False))
    check("... Nvidia's value in Samsung, on its own chart: both companies' holders", [curve.currency for _company, curve in against if not curve.estimated] == ["SAMSUNG"] and "from money managers' and index funds' reports" in said, said)
    own = share_curves("--compan:samsung --share")[1]
    check("... a share's price", "Samsung's share price: at each quarter's end, from index funds' reports" in own, own)
    master = export._said_worked_out([("Aggregate Public Debt", "")], line, "kr", "SKHY")
    check("... amounts in one as the master", "index funds' reports" in master and "money managers" not in master, master)
    said = {name: bake.companies_comment(name, "X") for name in bake.companies_baked_codes() if name.partition("_")[0] in abroad.ABROAD}
    check("each file of theirs says so, and in which currency", len(said) == 17 and all("ratesplot.companies_abroad" in each and "13F" not in each for each in said.values()) and "won" in said["SKHY_earnings"] and "yuan" in said["TENCENT_revenue"] and "U.S. dollars, as it gives them" in said["ARAMCO_earnings"], len(said))


def _no_network(_socket, address) -> None:
    """In place of ``socket.connect``: nothing here may ask the network."""
    raise AssertionError(f"check_companies asked the network: {address}")


def main() -> int:
    socket.socket.connect = _no_network
    for part in (check_reader, check_job, check_figures, check_estimates, check_lines, check_figures_alone, check_rules, check_comparison, check_share_reader, check_by_class, check_releases, check_share_figures, check_share_lines, check_funds, check_typed, check_abroad_bake, check_abroad_words):
        part()
    print(f"[companies] {sum(RESULTS)} of {len(RESULTS)} checks passed")
    return 0 if all(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
