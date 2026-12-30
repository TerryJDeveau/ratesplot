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
import io
import json
import socket
import sys
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import matplotlib
import matplotlib.dates as mdates
import pandas as pd

matplotlib.use("Agg")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ratesplot import commodities, companies, companies_sources as sources, compare, equities, export, fx, hover, options, plotting, real_fx, redraw  # noqa: E402
from ratesplot.cli import sort_tokens  # noqa: E402
from ratesplot.config import COMMODITY_CODES, COMPANIES, COMPANY_CODES, COMPANY_COLOURS, COMPANY_NAMES, EQUITIES, FX_COLOURS, NATIONS, MasterConversion, PlotConfig, company_price  # noqa: E402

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
    with mock.patch.dict(sources.SPLITS, {"NVDA": (("2026-04-10", 10.0),)}):
        undone = sources.shares_on("NVDA", sources.Count(DAY("2026-05-20"), DAY("2026-05-20"), 1.0e10), QUARTER)
        worked_in = sources.shares_on("NVDA", sources.Count(DAY("2026-02-18"), DAY("2026-02-18"), 1.0e9), DAY("2026-06-30"))
    check("a split between the count and the quarter's end is undone, or worked in", (undone, worked_in) == (1.0e9, 1.0e10), (undone, worked_in))


def check_job() -> None:
    print("-- the daily job's step")
    baked = pd.Series([1.6e11, 1.65e11], index=pd.DatetimeIndex([DAY("2025-09-30"), BEFORE]))

    def carried(filed, counts=COUNTS, today="2026-06-20", was=baked, splits=None):
        with answered(the_sec(filed, counts)) as get, mock.patch.dict(sources.SPLITS, {"NVDA": splits or ()}):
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
    check("a filer for every company, and no other", tuple(sources.FILERS) == COMPANY_CODES and set(sources.SPLITS) | set(sources.MOVES_SEEN) <= set(COMPANY_CODES))


# What companies state of themselves (``EntityPublicFloat``, or the report's cover before 2009): the shares outsiders hold, U.S. dollars.
STATED = {
    ("AAPL", "2024-03-31"): 2628553000000, ("AAPL", "2025-03-31"): 3253431000000, ("AAPL", "2010-03-31"): 208565000000,
    ("MSFT", "2023-12-31"): 2800000000000, ("MSFT", "2024-12-31"): 3100000000000, ("MSFT", "2025-12-31"): 3600000000000,
    ("JPM", "2002-06-30"): 67549000000, ("JPM", "2004-06-30"): 80330277311, ("JPM", "2008-06-30"): 117255349362, ("JPM", "2012-06-30"): 134979087091,
    ("JPM", "2022-06-30"): 327588442114, ("JPM", "2024-06-30"): 573443601053, ("JPM", "2025-06-30"): 794433813496,
    ("AMD", "2023-06-30"): 182900000000, ("AMD", "2024-06-30"): 261400000000,  # as first filed; the next year's report gives 232.3 billion for the same day
}
# The first figure of each: the first quarter whose filings a computer can read, or the day it was listed.
FIRSTS = {code: "1999-03-31" for code in COMPANY_CODES} | {
    "NVDA": "1999-01-22", "GOOG": "2004-08-19", "AVGO": "2009-08-06", "TSLA": "2010-06-29", "META": "2012-05-18", "SPCX": "2026-06-12", "ANT": "2026-11-19"}


def check_figures() -> None:
    print("-- the figures, from the baked files")
    drawn = {code: baked(code) for code in COMPANY_CODES}
    check("each company's, above zero, in order", all(len(series) and series.index.is_monotonic_increasing and series.index.is_unique and (series > 0).all() for series in drawn.values()))
    check("from the first quarter filed, or the listing", {code: f"{series.index[0]:%Y-%m-%d}" for code, series in drawn.items()} == FIRSTS, {code: f"{series.index[0]:%Y-%m-%d}" for code, series in drawn.items() if f"{series.index[0]:%Y-%m-%d}" != FIRSTS[code]})
    missing = {code: [f"{day:%Y-%m-%d}" for day in pd.date_range(series.index[0], series.index[-1], freq="QE").difference(series.index)] for code, series in drawn.items()}
    check("then every quarter's end and no other day, but for TSMC's 1999-06", {code: days for code, days in missing.items() if days} == {"TSM": ["1999-06-30"]}
          and all(series.index[1:].is_quarter_end.all() for series in drawn.values()), {code: days for code, days in missing.items() if days})
    shares = {key: stated / float(drawn[key[0]].loc[key[1]]) for key, stated in STATED.items()}
    check("against what the companies state outsiders hold: 97 to 101 % for four whose insiders hold little", all(0.965 < share < 1.015 for share in shares.values()), f"{min(shares.values()):.3f} to {max(shares.values()):.3f}")
    moved = {code: (series / series.shift()).dropna().pipe(lambda ratio: ratio.where(ratio > 1, 1 / ratio)) for code, series in drawn.items()}
    large = {(code, f"{day:%Y-%m-%d}"): round(float(ratio), 2) for code, ratios in moved.items() for day, ratio in ratios.items() if ratio >= sources.LARGEST_MOVE}
    check("no quarter's value moves by three times or more but two that were looked at, AMD's fall of 2001-09 and Micron's rise of 2026-06", large == {("AMD", "2001-09-30"): 3.6, ("MU", "2026-06-30"): 3.42}, large)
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
    check("eight companies have them, Amazon's to its offering, the others' running on to the first listed figure, which is none of them",
          {code for code, series in own.items() if len(series)} == {"NVDA", "GOOG", "AMZN", "META", "AVGO", "TSLA", "SPCX", "ANT"} and own["AMZN"].index[-1] == DAY("1997-05-15")
          and {code for code in COMPANY_CODES if companies.runs_to_listing(code)} == {"NVDA", "GOOG", "META", "AVGO", "TSLA", "SPCX", "ANT"} and all(series.index[-1] < baked(code).index[0] for code, series in own.items() if len(series)))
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
    check("what they rest on, for the log, in the window alone", said == ["from 1995-12-06 to 1997-05-15, by 2 rounds of funding, the price of its offering", "from 2011-03-01 to 2011-06-30, by an offer to buy its shares, 2 valuations of the company's own", "", ""], said)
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
    check("eighteen, last of all, in the order of their names", [company.currency for company in COMPANIES] == list(COMPANY_NAMES) and NATIONS[-len(COMPANIES):] == COMPANIES and len(COMPANIES) == 18)
    codes = [code for nation in NATIONS for code in nation.codes]
    check("no code names two, and no company's symbol is a commodity's or a nation's currency", len(codes) == len(set(codes)) and not set(COMPANY_CODES) & ({nation.currency for nation in NATIONS if not nation.company} | set(COMMODITY_CODES)))
    check("a colour each", len(set(COMPANY_COLOURS.values())) == 18 and tuple(COMPANY_COLOURS) == COMPANY_CODES)
    check("off by default", not any(getattr(PlotConfig(), company.show_field) for company in COMPANIES) and not PlotConfig().companies_as_currencies)
    check("by symbol or by name, in either case, in their own order", all(config(line).nations_drawn == config("--companies:nvda,goog,spcx").nations_drawn for line in ("--companies:nvidia,alphabet,spacex", "--compan:GOOGL,SPCX,NVDA", "--compan:goog,spacex,Nvidia")))
    check("with the nations, commodities and share indexes named", [nation.key for nation in config("--na:ca --comm:gold --eq:de --compan:meta").nations_drawn] == ["cdn", "xau", "eqde", "meta"])
    refused = {
        "--companies:xx": "xx is not one of the companies it draws (nvda, aapl", "--companies:gold": "gold is not one of the companies", "--companies:": "empty --companies list", "--companies": "needs a value", "--nvda": "--companies:nvda",
        "--nvda:max:5": "draws its market value alone", "--nvda:top:USD5t": "a number as its axis writes it", "--nvda:top:50%": "a number as its axis writes it", "--nvda:top:1t --nvda:bottom:2t": "bottom must be less than top",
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
    titles = [plotting.company_title("Nvidia", *each) for each in ((("USD",),), (("USD", "CAD", "XAU", "AAPL"),), (("USD",), DAY("2026-11-01")), ((),))]
    check("the titles", titles == ["Nvidia Market Value in USD", "Nvidia Market Value in USD, CAD, Gold & Apple", "Inflation Adjusted Nvidia Market Value in USD at 2026-11 Prices", "Nvidia: no market value in the window"], titles)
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


def _no_network(_socket, address) -> None:
    """In place of ``socket.connect``: nothing here may ask the network."""
    raise AssertionError(f"check_companies asked the network: {address}")


def main() -> int:
    socket.socket.connect = _no_network
    for part in (check_reader, check_job, check_figures, check_estimates, check_lines, check_figures_alone, check_rules, check_comparison):
        part()
    print(f"[companies] {sum(RESULTS)} of {len(RESULTS)} checks passed")
    return 0 if all(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
