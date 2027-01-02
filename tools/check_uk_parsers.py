#!/usr/bin/env python3
"""Check the UK's parsers against responses saved from the real sources (batch 3); offline, in seconds.

The cloud copy cannot reach the Bank of England, the ONS or CNBC, so the
parsers were written against responses saved on Terry's laptop on
2026-10-06 (``tools/uk_fixtures``). This keeps them honest when the code
changes: each check reads a saved response through the program's own
parser and compares a value read off the response by eye.

* the Bank of England database's CSV (daily and monthly), and the two
  answers it must refuse: its described layout and a redirect to its error
  page; with the redirect, a baked series drawn from its bake alone, with a
  warning (batch 19.2);
* each kind of ONS series: months, quarters, the units £m, £bn (HF6W),
  none (MDYT) and thousands, a changed unit refused, and a four-quarter sum against the
  ONS's own annual figure;
* the ONS fetchers themselves (debt, GDP, interest, population, local debt):
  ``uk_get`` is replaced by a reader of the saved responses, chosen by the URL
  the program asks for, so a request that differs from the one measured fails
  here. The saved responses are cut down (each list's first 4 and last 10
  entries), so the fetchers run without the live sources' bake (batch 19.2):
  each series as the saved response gives it, none joined to a recent part
  of it. With the bake: the ONS refused, a series is its bake alone, with a
  warning; an answer without values in the recent part, the same;
* CNBC's UK quotes: every symbol the chart asks for is there and readable,
  and the 3-month symbol (a repo rate, not a yield) is not asked for;
* the bake's reading of the millennium workbook's period cells;
* the Bank's yield-curve files (50.4), on made-up curves: the par yields and
  the swaps' rates worked out, the bills' yield and the months a spread is
  taken by; the days between this copy's bake and the current month's file;
* what is said of those yields (50.4): the legend's words by the window, and
  a saved file's sentences, on the UK's chart and on a comparison.

The live check of the same sources is ``tools/check_sources.py``.

Usage (from the project root)::

    python tools/check_uk_parsers.py

Exit code 1 if any check fails.
"""

from __future__ import annotations

import contextlib
import datetime as dt
import io
import json
import math
import sys
import tempfile
import zipfile
from pathlib import Path

import openpyxl
import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ratesplot import bake, baked, cli, export, latest, uk_curves, uk_data  # noqa: E402
from ratesplot.config import (  # noqa: E402
    CNBC_QUOTE_URL,
    DEBT_AGGREGATES,
    GDP_COLUMN,
    ONS_TIMESERIES_URL,
    RECENT_PART_REVISED,
    UK,
    UK_DEBT_COLUMN,
    UK_INTEREST_COLUMN,
    UK_MONTHS_TO,
    UK_NATIONAL_DEBT_COLUMN,
    UK_NET_DEBT_COLUMN,
    PlotConfig,
    component_column,
    yield_label,
)
from ratesplot.rates import _difference, spread_label  # noqa: E402

FIXTURES = ROOT / "tools" / "uk_fixtures"
RESULTS: list[bool] = []


def drawing_amounts(**values) -> PlotConfig:
    """A config drawing debt, GDP and interest, which the fetchers bring only for a chart that draws them (off by default since batch 54.19)."""
    return PlotConfig(**{"include_debt": True, "include_gdp": True, "include_interest": True, **values})


def check(label: str, condition: bool, detail: object = "") -> None:
    RESULTS.append(bool(condition))
    shown = f"  [{detail}]" if not condition or detail else ""
    print(f"{'ok  ' if condition else 'FAIL'} {label}{shown}")


def raises(call, *args) -> str | None:
    """The exception's type and message if ``call(*args)`` raises, else None."""
    try:
        call(*args)
    except Exception as exc:  # what is raised is the point
        return f"{type(exc).__name__}: {exc}"
    return None


def text(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def check_iadb() -> None:
    daily = uk_data.parse_iadb_csv(text("boe_iadb_daily.csv"))
    check("IADB daily: the 10-year par yield on 2026-09-30", daily.loc["2026-09-30", "IUDMNPY"] == 5.3714)
    check("IADB daily: Bank Rate on 2026-10-05, the yields blank that day",
          daily.loc["2026-10-05", "IUDBEDR"] == 3.75 and daily.loc["2026-10-05", "IUDMNPY"] != daily.loc["2026-10-05", "IUDMNPY"])
    check("IADB daily: every series the chart reads is a column",
          {"IUDBEDR"} <= set(daily.columns), list(daily.columns))
    monthly = uk_data.parse_iadb_csv(text("boe_iadb_monthly.csv"))
    check("IADB monthly: dated by the month's last day; the 2-year fixed for August 2026",
          monthly.loc["2026-08-31", "IUMBV34"] == 4.92 and monthly.index[0] == pd.Timestamp("2025-01-31"))
    check("IADB: the described layout (CSVF=CT) is refused", raises(uk_data.parse_iadb_csv, text("boe_iadb_described.csv")) is not None)
    check("IADB: its error page is refused", raises(uk_data.parse_iadb_csv, text("boe_iadb_error_905.txt")) is not None)

    def redirected(url, params=None, **_kwargs):
        response = requests.Response()
        response.status_code, response.url = 200, "https://www.bankofengland.co.uk/boeapps/database/ErrorPage.asp?ei=905"
        response.history = [requests.Response()]
        response._content = b"<html>error</html>"
        return response

    real_get, uk_data.uk_get = uk_data.uk_get, redirected
    printed = io.StringIO()
    try:
        message = raises(uk_data.iadb_download, "IUDBEDR")
        with contextlib.redirect_stdout(printed):
            series = uk_data.iadb_series("IUDBEDR")
    finally:
        uk_data.uk_get = real_get
    check("IADB: a redirect raises, naming the page", message is not None and "ErrorPage" in message, message)
    bake_ = baked.read_series(uk_data.BOE_BAKED_SOURCE, "IUDBEDR")
    said = printed.getvalue()
    check("IADB (19.2): the recent part redirected, Bank Rate is its bake alone, with a warning naming it and its last date",
          bake_ is not None and series.equals(bake_) and "Bank of England IUDBEDR: its recent values unavailable" in said
          and f"drawn from its baked history, to {bake_.index[-1]:%Y-%m-%d}." in said, said.strip())


def ons(cdid: str) -> dict:
    return json.loads(text(f"ons_{cdid.lower()}.json"))


def check_ons() -> None:
    bkpx = uk_data.parse_ons_series(ons("BKPX"), "BKPX", "months")
    check("ONS BKPX months: August 2026, £m, dated its last day", bkpx.loc["2026-08-31"] == 3_195_774)
    quarters = uk_data.parse_ons_series(ons("BKPX"), "BKPX", "quarters")
    check("ONS BKPX quarters: 1975 Q1 dated 1975-03-31", quarters.index[0] == pd.Timestamp("1975-03-31") and quarters.iloc[0] == 53_670)
    mdyt = uk_data.parse_ons_series(ons("MDYT"), "MDYT", "quarters")
    check("ONS MDYT (no unit in its description): 2026 Q2", mdyt.loc["2026-06-30"] == 138_883)
    check("ONS MDYT has no months", uk_data.parse_ons_series(ons("MDYT"), "MDYT", "months").empty)
    hf6w = uk_data.parse_ons_series(ons("HF6W"), "HF6W", "months")
    check("ONS HF6W (£bn): August 2026", hf6w.loc["2026-08-31"] == 2_985.5)
    ebaq = uk_data.parse_ons_series(ons("EBAQ"), "EBAQ", "quarters")
    check("ONS EBAQ (thousands): 2026 Q2", ebaq.loc["2026-06-30"] == 69_628)
    changed = ons("YBHA")
    changed["description"]["unit"] = "bn"
    check("ONS: a changed unit is refused", raises(uk_data.parse_ons_series, changed, "YBHA", "quarters") is not None)
    nmyx = uk_data.parse_ons_series(ons("NMYX"), "NMYX", "quarters")
    annual = {row["date"]: float(row["value"]) for row in ons("NMYX")["years"] if row["value"]}
    check("ONS NMYX: four quarters of 2025 sum to the ONS's 2025 figure",
          uk_data.ttm_sum(nmyx).loc["2025-12-31"] == annual["2025"], (uk_data.ttm_sum(nmyx).loc["2025-12-31"], annual["2025"]))
    # The saved response keeps 1946's four quarters, then 2024 on: one sum for 1946, none across the gap.
    sums = uk_data.ttm_sum(nmyx)
    check("ONS: four consecutive quarters make a sum; a gap of quarters leaves none across it",
          sums.index[0] == pd.Timestamp("1946-12-31") and sums.loc["1947":"2024-09-30"].empty, list(sums.index[:3]))


# The saved ONS responses, by the URL the program asks for each (``uk_data.ONS_SERIES``).
SAVED_ONS = {ONS_TIMESERIES_URL.format(path=uk_data.ONS_SERIES[cdid][0]): f"ons_{cdid.lower()}.json"
             for cdid in ("BKPX", "HF6W", "MDYT", "EBAQ", "YBHA", "NMYX")}
# The dataset YBHA is published in sooner (batch 43.3), here with no quarter more.
SAVED_ONS[ONS_TIMESERIES_URL.format(path=uk_data.ONS_SOONER["YBHA"])] = "ons_ybha.json"


def answer(url: str, body: bytes) -> requests.Response:
    response = requests.Response()
    response.status_code, response.url, response.encoding = 200, url, "utf-8"
    response._content = body
    return response


def saved_get(url: str, params: dict | None = None, **_kwargs) -> requests.Response:
    """Answer a request from the saved ONS responses, as ``http.uk_get`` would; a request never measured raises."""
    if params or url not in SAVED_ONS:
        raise requests.ConnectionError(f"no saved response for {url} {params}")
    return answer(url, (FIXTURES / SAVED_ONS[url]).read_bytes())


def workbook(sheets: dict[str, list[list]]) -> bytes:
    book = openpyxl.Workbook(write_only=True)
    for name, rows in sheets.items():
        sheet = book.create_sheet(name)
        for row in rows:
            sheet.append(row)
    written = io.BytesIO()
    book.save(written)
    return written.getvalue()


def bundle(**books: bytes) -> bytes:
    written = io.BytesIO()
    with zipfile.ZipFile(written, "w") as archive:
        for name, body in books.items():
            archive.writestr(f"{name.replace('_', ' ')} daily data.xlsx", body)
    return written.getvalue()


def check_curves() -> None:
    """The Bank's yield-curve files (50.4, ``uk_curves``): the sheet, the par yields and the swaps' rates, on made-up curves whose answers are known."""
    day, later = dt.datetime(2020, 1, 2), dt.datetime(2020, 1, 3)
    halves = [half / 2 for half in range(1, 61)]
    flat = [["years:", *halves], [None], [day, *[4.0] * 60], [later, None, *[4.0] * 49, *[None] * 10]]
    swaps = {"1. fwds, short end": [["months:", *range(1, 61)], [day, *[9.0] * 60]], "3. spot, short end": [["months:", *range(1, 61)], [day, *[6.0] * 60]],
             "4. spot curve": [["years:", *halves[:20]], [day, *[8.0] * 20]]}
    zipped = bundle(GLC_Nominal=workbook({"info": [["text"]], "2. fwd curve": [["years:", *halves], [day, *[9.0] * 60]], "3. spot, short end": [["months:", *range(1, 61)], [day, *[9.0] * 60]],
                                          "4. nominal spot curve": flat}), OIS=workbook(swaps))
    par = uk_curves.parse_curve(zipped, uk_curves.NOMINAL)
    level = round(200 * (math.exp(0.02) - 1), 4)
    check("curves: on a flat curve of 4% every par yield is the same coupon paid in halves, 4.0403%", level == 4.0403 and (par.loc["2020-01-02"] == level).all() and list(par) == list(uk_curves.UK_PAR_TERMS), par.to_dict())
    check("curves: a day blank at the half-year has its par yields, and none past the curve's end", (par.loc["2020-01-03", ["1-Year", "2-Year", "3-Year", "5-Year", "7-Year", "10-Year", "20-Year"]] == level).all() and math.isnan(par.loc["2020-01-03", "30-Year"]), par.loc["2020-01-03"].to_dict())
    rising = pd.DataFrame([[2.0, 3.0, 3.5, 4.0]], columns=[0.5, 1.0, 1.5, 2.0])
    worth = [math.exp(-time * rate / 100) for time, rate in ((0.5, 2.0), (1.0, 3.0), (1.5, 3.5), (2.0, 4.0))]
    coupon = float(uk_curves.par_yields(rising, {"2-Year": 2}).iloc[0, 0])
    check("curves: a gilt paying the 2-year par yield in halves is worth 100 on a rising curve", abs(sum(coupon / 2 * each for each in worth) + 100 * worth[-1] - 100) < 1e-4, coupon)
    coupon = float(uk_curves.par_yields(rising.assign(**{"0.5": math.nan}).drop(columns=[0.5]).rename(columns={"0.5": 0.5})[[0.5, 1.0, 1.5, 2.0]], {"2-Year": 2}).iloc[0, 0])
    worth[0] = math.exp(-0.5 * 2.5 / 100)  # the line through 1 year's 3.0 and 1.5 years' 3.5
    check("curves: ... and with its half-year blank, where the line through the next two points stands for it", abs(sum(coupon / 2 * each for each in worth) + 100 * worth[-1] - 100) < 1e-4, coupon)
    rates = uk_curves.parse_curve(zipped, uk_curves.SWAPS)
    check("curves: the swaps by months, from the short end's sheet, made simple yearly rates", [round(float(rates.iloc[0][name]), 4) for name in ("1-Month", "3-Month")] == [6.015, 6.0452], rates.to_dict())
    old = bundle(OIS=workbook({"1. fwd curve": swaps["1. fwds, short end"], "2. spot curve": swaps["3. spot, short end"]}))
    check("curves: ... and from the only spot sheet of 2009 to 2015", uk_curves.parse_curve(old, uk_curves.SWAPS).equals(rates))
    for what, content in (("no workbook of the curve", bundle(OIS=workbook(swaps))), ("no sheet of spot yields", bundle(GLC_Nominal=workbook({"2. fwd curve": flat}))), ("no row of maturities", bundle(GLC_Nominal=workbook({"4. spot curve": flat[2:]})))):
        check(f"curves: {what}: refused", bool(raises(uk_curves.parse_curve, content, uk_curves.NOMINAL)))
    check_days_and_months()
    check_newest_days()
    check_one_term_apart()
    bills = uk_data.bill_yields()
    check("the bills' yield from their discount: 16.2838 in 1980-03 is 16.9729, by the month's last day, to 2008-12", bills.get(pd.Timestamp("1980-03-31")) == 16.9729 and len(bills) == 408
          and bills.index[-1] == pd.Timestamp("2008-12-31") and bills.index.is_month_end.all(), (bills["1980-03"].to_dict(), len(bills)))
    days = pd.bdate_range("2000-01-03", "2000-04-28")
    columns = {"20-Year": pd.Series([5.0, 6.0], index=pd.DatetimeIndex(["2000-01-01", "2000-02-01"])), "3-Month": pd.Series([1.0, 2.0, 3.0], index=pd.DatetimeIndex(["2000-01-31", "2000-02-29", "2000-03-31"])),
               "2-Year": pd.Series(range(len(days)), index=days, dtype=float)}
    beside = uk_data._beside_months(columns, {"20-Year": pd.Timestamp("2000-02-01"), "3-Month": pd.Timestamp("2000-03-31")})
    two = columns["2-Year"]
    check("a spread's other side by the month: its average beside an average; beside a month's end its last figure, on that day, and a term's average of the month where that is all there is",
          beside == {"20-Year": {"2-Year": {pd.Timestamp("2000-01-01"): two.loc["2000-01"].mean(), pd.Timestamp("2000-02-01"): two.loc["2000-02"].mean()}},
                     "3-Month": {"20-Year": {pd.Timestamp("2000-01-31"): 5.0, pd.Timestamp("2000-02-29"): 6.0}, "2-Year": {pd.Timestamp(day): two.loc[:day].iloc[-1] for day in ("2000-01-31", "2000-02-29", "2000-03-31")}}}, beside)
    frame = pd.concat(columns.values(), axis=1, keys=columns, sort=True)
    both, mixed = (_difference(frame, *pair, beside).dropna() for pair in (("20-Year", "3-Month"), ("2-Year", "3-Month")))
    check("... and the spreads drawn of them, each on the month's last day", both.to_dict() == {pd.Timestamp("2000-01-31"): 4.0, pd.Timestamp("2000-02-29"): 4.0}
          and [str(day.date()) for day in mixed.index] == ["2000-01-31", "2000-02-29", "2000-03-31"], (both.to_dict(), mixed.to_dict()))


def check_days_and_months() -> None:
    """The 5-, 10- and 20-year from the curve, the last two after their published monthly averages (50.6), from the baked files alone, no request made."""
    def no_answer(*_args, **_kwargs):
        raise requests.ConnectionError("refused by check_uk_parsers")

    real_get, uk_curves.uk_get = uk_curves.uk_get, no_answer
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            config = cli.parse_args(["--no-gui", "--na:gb", "-s:1970", "--e:2026-09-30", "--yields:5,10,20", "--spreads:20y-10y"])
            frame = uk_data.fetch_uk_yields(config)
    finally:
        uk_curves.uk_get = real_get
    ten, twenty, five = (frame[f"{years}-Year"].dropna() for years in (10, 20, 5))
    through = frame.attrs[uk_data.YIELD_HISTORY_ATTR]
    day = pd.Timestamp
    check("the 10-year: its monthly averages to 1978-12 (13.11), its own days from 1979-01-02 (12.953), nothing on the 1st between",
          ten[day("1978-12-01")] == 13.11 and ten[day("1979-01-02")] == 12.953 and day("1979-01-01") not in ten.index and through["10-Year"] == day("1978-12-01"), ten["1978-11":"1979-01-05"].to_dict())
    check("the 20-year: its monthly averages to 1992-01 (9.33), its own days from 1992-02-11 (9.0922), none of the curve's before",
          twenty[day("1992-01-01")] == 9.33 and twenty["1992-02"].index[0] == day("1992-02-11") and twenty[day("1992-02-11")] == 9.0922 and through["20-Year"] == day("1992-01-01")
          and twenty[:"1992-01"].index.is_month_start.all(), twenty["1991-12":"1992-02-13"].to_dict())
    check("the 5-year from 1979-01-02, with no months before it", five.index[0] == day("1979-01-02") and "5-Year" not in through, five.index[0])
    # The coupon of a gilt at 100 by the spot yields the Bank's file of 2003-09-12 gives (its published 10-year that day, 4.9666, is a misprint).
    check("2003-09-12: the curve's 4.6254, not the misprint published", ten[day("2003-09-12")] == 4.6254, ten[day("2003-09-12")])
    check("the words' dates: the last month and the first day drawn", all(frame.attrs[uk_data.YIELD_HISTORY_ATTR][column] == last and frame[column].dropna().loc[last:].index[1] == uk_curves.UK_CURVE_EARLIEST[column] for column, last in UK_MONTHS_TO.items()), UK_MONTHS_TO)
    spread = _difference(frame, "20-Year", "10-Year", frame.attrs[uk_data.BESIDE_MONTHS_ATTR]).dropna()
    beside = 13.68 - ten["1979-01"].mean()
    check("20y-10y: the averages' difference to 1978-12; in 1979-01 the 20-year's average less the 10-year's own of the month; by the day from 1992-02-11",
          abs(spread[day("1978-12-01")] - 0.11) < 1e-9 and abs(spread[day("1979-01-01")] - beside) < 1e-9 and day("1979-01-02") not in spread.index
          and spread["1992-02"].index[0] == day("1992-02-11") and abs(spread[day("1992-02-11")] - (9.0922 - 9.3675)) < 1e-9, spread["1978-12":"1979-02"].to_dict())


def check_newest_days() -> None:
    """The curve's newest days, from made-up files of the current month on the baked history cut short: they are drawn; the days between are GitHub's; those nobody has are said to be missing; what the bake makes of an archive that lags."""
    day, column, code = pd.Timestamp, "10-Year", "GLC.NOMINAL.PAR.10"
    whole = baked.read_series(uk_curves.BOE_BAKED_SOURCE, code)
    every = pd.concat({name: baked.read_series(uk_curves.BOE_BAKED_SOURCE, uk_curves.curve_code(name)) for name in uk_curves.UK_PAR_TERMS}, axis=1, sort=True)
    file_of = lambda month: every.loc[month] + 0.5  # noqa: E731 - no figure of the bake's: what is drawn of it can only be the file's
    asked: list[object] = []
    kept = uk_curves.curve_latest, uk_curves.curve_archive, baked.read_series, baked.newer_published

    def put_back() -> None:
        uk_curves.curve_latest, uk_curves.curve_archive, baked.read_series, baked.newer_published = kept

    def drawn(bake_to: str, github_to: str | None = None, *, latest: pd.DataFrame = file_of("2026-09"), end: str | None = None) -> pd.Series:
        """The 10-year where this copy's bake ends on ``bake_to`` and GitHub's on ``github_to`` (None: it has no later one)."""
        asked.clear()

        def github(_source, _code, _label, held, _group, drawn_to):
            asked.append(drawn_to)
            return held if github_to is None else whole.loc[:github_to]

        uk_curves.curve_latest = lambda _curve: latest.copy()
        baked.read_series = lambda source, name: whole.loc[:bake_to].copy() if name == code else kept[2](source, name)
        baked.newer_published = github
        try:
            with baked.chart_ending(day(end)) if end else contextlib.nullcontext():
                return uk_curves.curve_series(column)
        finally:
            put_back()

    ends = {str(month): max(each for each in pd.date_range(month.start_time, month.end_time.normalize()) if len(uk_curves.trading_days_between(each - pd.Timedelta(days=1), each + pd.Timedelta(days=32))) and each.dayofweek < 5
                            and not uk_curves._bank_holiday(each)) for month in pd.period_range("1979-01", "2026-11", freq="M")}
    wrong = [month for month, last in ends.items() if every.loc[month].index[-1] != last]
    check("the last day the curve must have of each month from 1979-01: the one it has, but for two holidays of one year alone", wrong == ["1999-12", "2011-04"], wrong)
    month = file_of("2026-09")[column]
    found = drawn("2026-09-10")
    check("the newest days: the current month's file after the bake's last day, GitHub not asked", found[:"2026-09-10"].equals(whole[:"2026-09-10"]) and found["2026-09-11":].equals(month["2026-09-11":]) and not asked and not found.attrs, asked)
    found = drawn("2026-08-28")
    check("... a bake that ends with the month before, its last Monday a holiday: GitHub not asked", found.index[-1] == month.index[-1] and not asked and not found.attrs, asked)
    found = drawn("2026-07-30", "2026-07-31", latest=file_of("2026-08"))
    check("... one day short of it: that day from GitHub", found[day("2026-07-31")] == whole[day("2026-07-31")] and len(asked) == 1 and not found.attrs, asked)
    found = drawn("2026-07-10", "2026-08-31")
    check("... one that ends in an earlier month: the days between from GitHub, every one; a warning of GitHub's would give the last day drawn", found[:"2026-08-31"].equals(whole[:"2026-08-31"]) and found["2026-09"].equals(month) and asked == [month.index[-1]] and not found.attrs, asked)
    for github_to, last in ((None, "2026-07-10"), ("2026-08-10", "2026-08-10"), ("2026-08-27", "2026-08-27")):
        found = drawn("2026-07-10", github_to)
        check(f"... GitHub's ending {github_to or 'no later'}: the days missing after {last} are told", found.index[found.index < "2026-09"][-1] == day(last) and found.index[-1] == month.index[-1] and found.attrs == {uk_curves.DAYS_MISSING_ATTR: (day(last), month.index[0])}, found.attrs)
    found = drawn("2026-07-10", "2026-08-31", latest=file_of("2026-09").iloc[:0])
    check("... a file with no day yet: GitHub's days all the same", found.equals(whole[:"2026-08-31"]) and len(asked) == 1, (asked, found.index[-1]))
    found = drawn("2026-07-10", end="2026-07-01")
    check("... a chart that ends by the bake's last day: GitHub not asked", not asked and not found.attrs, asked)
    said = io.StringIO()
    uk_curves.curve_latest = lambda _curve: file_of("2026-09")
    baked.read_series = lambda source, name: None if (values := kept[2](source, name)) is None else values.loc[:"2026-07-10"] if name.startswith("GLC.NOMINAL") else values
    baked.newer_published = lambda _source, _code, _label, held, *_rest: held
    try:
        with contextlib.redirect_stdout(said):
            uk_data.fetch_uk_yields(cli.parse_args(["--no-gui", "--na:gb", "-s:2020", "--e:2026-09-30", "--yields:5,10,20"]))
    finally:
        put_back()
    check("... said once for all the terms", said.getvalue().count("no figure of the Bank of England's curves after 2026-07-10 and before 2026-09-01 (5-Year, 10-Year, 20-Year)") == 1 and said.getvalue().count("no figure") == 1, said.getvalue())
    uk_curves.curve_latest, uk_curves.curve_archive = (lambda _curve: every.loc["2026-08-26":"2026-09-10"] + 0.5), (lambda _curve: every.loc[:"2026-08-31"])
    baked.read_series = lambda _source, _code: None
    try:
        new = uk_curves.curve_series(column)
    finally:
        put_back()
    check("... with no bake, the archive and the month's file sharing days: each once, the file's", new.index.is_unique and new.index.is_monotonic_increasing and new[day("2026-08-26")] == round(whole[day("2026-08-26")] + 0.5, 10) and new[day("2026-08-25")] == whole[day("2026-08-25")], new["2026-08-24":"2026-08-28"].to_dict())

    def baked_now(held_to: str, today: str, archive_to: str) -> tuple[pd.Index, bool, str]:
        """The days the bake writes of the gilts' curve of 2026 on a day whose file runs to ``today``, whether it read the archive, and what it said."""
        read: list[bool] = []
        uk_curves.curve_latest = lambda _curve: every.loc[day(today).replace(day=1):today].copy()
        uk_curves.curve_archive = lambda _curve: (read.append(True), every.loc["2026":archive_to].copy())[1]
        baked.read_series = lambda _source, name: every.loc["2026":held_to, next(each for each in every if uk_curves.curve_code(each) == name)].dropna()
        printed = io.StringIO()
        try:
            with contextlib.redirect_stdout(printed):
                return bake._curve_for_the_bake(uk_curves.NOMINAL).index, bool(read), printed.getvalue()
        finally:
            put_back()

    days = lambda last: every.loc["2026":last].index  # noqa: E731
    for what, held_to, today, archive_to, wanted, wanted_read, told in (
        ("a day more of the month: the archive is not read", "2026-09-10", "2026-09-11", "2026-08-31", days("2026-09-11"), False, False),
        ("the first of a month, the archive whole: read, and every day there", "2026-08-14", "2026-09-02", "2026-08-31", days("2026-09-02"), True, False),
        ("... the archive late: the bake waits for it, so that no later day stands before it", "2026-08-14", "2026-09-02", "2026-07-31", days("2026-08-14"), True, True),
        ("... and so the next day, reading it again", "2026-08-14", "2026-09-03", "2026-08-14", days("2026-08-14"), True, True),
        ("... three weeks into the month: no longer", "2026-08-14", "2026-09-22", "2026-07-31", days("2026-09-22").drop(every.loc["2026-08-15":"2026-08-31"].index), True, False),
        ("... late, but the bake has the days: it doesn't wait", "2026-08-28", "2026-09-02", "2026-07-31", days("2026-09-02"), True, False),
    ):
        index, read, said_ = baked_now(held_to, today, archive_to)
        check(f"the bake, {what}", index.equals(wanted) and read == wanted_read and ("baked to 2026-08-14 until it has" in said_) == told, (index[-3:].tolist(), read, said_))


def check_one_term_apart() -> None:
    """A term of the bake that moves apart from its neighbours from one day to the next: a fitted curve's terms move together, so a figure put in wrong shows. The most each has moved apart, 2 to 10 years: 0.117 points from 1992-03 (1992-09-17), 0.068 from 2004."""
    terms = {years: baked.read_series(uk_curves.BOE_BAKED_SOURCE, uk_curves.curve_code(column)) for column, years in uk_curves.UK_PAR_TERMS.items()}
    moves = pd.concat(terms, axis=1, sort=True).diff()
    for years, (shorter, longer), since, most in ((1, (2, 3), "1992-03", 0.2), *((years, pair, since, most) for years, pair in {2: (1, 3), 3: (2, 5), 5: (3, 7), 7: (5, 10), 10: (7, 20)}.items() for since, most in (("1992-03", 0.15), ("2004", 0.1))), (20, (10, 30), "2016-02", 0.1)):
        place = (years - shorter) / (longer - shorter)
        apart = (moves[years] - (moves[shorter] * (1 - place) + moves[longer] * place)).abs().loc[since:]
        check(f"the bake: on no day since {since} does the {years}-year move {most} points apart from the {shorter}- and {longer}-year", apart.count() > 2700 and apart.max() < most and apart.last_valid_index() == moves.index[-1], (apart.idxmax(), apart.max()))


def check_words() -> None:
    """What is said of the UK's yields worked out (50.4): the legend's names by the window (``config.yield_label``), a saved file's sentences (``export._said_worked_out``)."""
    for column, key, start, end, wanted in (
        ("2-Year", "uk", "1990-01-01", "2026-12-31", "2-Year Yield (worked out)"), ("30-Year", "uk", "2020-01-01", "2026-12-31", "30-Year Yield (worked out)"),
        ("1-Month", "uk", "1990-01-01", "2026-12-31", "1-Month Yield (OIS)"), ("10-Year", "uk", "1990-01-01", "2026-12-31", "10-Year Yield (worked out)"),
        ("10-Year", "uk", "1970-01-01", "2026-12-31", "10-Year Yield (worked out from 1979)"), ("10-Year", "uk", "1970-01-01", "1979-01-01", "10-Year Yield"), ("10-Year", "uk", None, None, "10-Year Yield (worked out from 1979)"),
        ("20-Year", "uk", "1979-01-02", "1992-01-31", "20-Year Yield"), ("20-Year", "uk", "1992-01-01", "2026-12-31", "20-Year Yield (worked out from 1992)"), ("20-Year", "uk", "1992-01-02", "2026-12-31", "20-Year Yield (worked out)"),
        ("20-Year", "uk", "1990-01-01", "1992-02-10", "20-Year Yield"), ("20-Year", "uk", "1990-01-01", "1992-02-11", "20-Year Yield (worked out from 1992)"),
        ("5-Year", "uk", "1970-01-01", "2026-12-31", "5-Year Yield (worked out)"), ("10-Year", "us", "1990-01-01", "2026-12-31", "10-Year Yield"),
        ("3-Month", "uk", "1990-01-01", "2026-12-31", "3-Month Yield (Treasury Bills, OIS from 2009)"), ("3-Month", "uk", None, None, "3-Month Yield (Treasury Bills, OIS from 2009)"),
        ("3-Month", "uk", "1990-01-01", "2008-12-31", "3-Month Yield (Treasury Bills)"), ("3-Month", "uk", "1990-01-01", "2009-01-01", "3-Month Yield (Treasury Bills)"), ("3-Month", "uk", "1990-01-01", "2009-01-02", "3-Month Yield (Treasury Bills, OIS from 2009)"),
        ("3-Month", "uk", "2008-12-31", "2026-12-31", "3-Month Yield (Treasury Bills, OIS from 2009)"), ("3-Month", "uk", "2009-01-01", "2026-12-31", "3-Month Yield (OIS)"),
        ("7-Year Yield Less Later Inflation", "uk", "1990-01-01", "2026-12-31", "7-Year Yield Less Later Inflation"), ("2-Year", "us", "1990-01-01", "2026-12-31", "2-Year Yield"),
    ):
        found = yield_label(column, key, *(None if day is None else pd.Timestamp(day) for day in (start, end)))
        check(f"the legend: {key}'s {column} from {start} to {end}: {wanted}", found == wanted, "" if found == wanted else found)

    def par(years: str) -> str:
        return f"the UK's {years} worked out, as par yields, from the Bank of England's spot curve"

    bills = "the UK's 3-month yield before 2009 worked out from its Treasury bills' rate of discount"

    def swaps(months: str) -> str:
        return f"the UK's {months} from 2009 worked out from the Bank of England's curve of overnight index swaps, no government's yield"

    three = swaps("3-month yield")
    one = lambda column, start="1990-01-01": yield_label(column, "uk", pd.Timestamp(start), pd.Timestamp("2026-12-31"))  # noqa: E731
    charts = [
        ("its 10-year alone", "uk", "", "1990", [one("10-Year")], par("10-year yield")), ("its 2-year", "uk", "", "1990", [one("2-Year")], par("2-year yield")),
        ("its 10-year from 1970", "uk", "", "1970", [one("10-Year", "1970-01-01")], par("10-year yield from 1979")), ("its 10-year to 1978", "uk", "--e:1978-12-31", "1970", ["10-Year Yield"], ""),
        ("its 20-year to 1991", "uk", "--e:1991-12-31", "1970", ["20-Year Yield"], ""), ("the change over twelve months of its 10-year from 1979-06", "uk", "--ttm", "1979-06", ["10-Year Yield (worked out), TTM change"], par("10-year yield from 1979")),
        ("its 1-, 2-, 10- and 30-year", "uk", "", "1990", [one(name) for name in ("30-Year", "10-Year", "2-Year", "1-Year")], par("1-, 2-, 10- and 30-year yields")),
        ("its 2-, 10- and 20-year from 1970", "uk", "", "1970", [one(name, "1970-01-01") for name in ("20-Year", "10-Year", "2-Year")], par("2-, 10- and 20-year yields (the 10-year from 1979, the 20-year from 1992)")),
        ("its 10- and 20-year from 1985", "uk", "", "1985", [one(name, "1985-01-01") for name in ("20-Year", "10-Year")], par("10- and 20-year yields (the 20-year from 1992)")),
        ("its 2- and 10-year to 1978, the 2-year not drawn", "uk", "--e:1978-12-31", "1970", [one("10-Year", "1970-01-01"), one("2-Year", "1970-01-01")], ""),
        ("its 20y-10y from 1985", "uk", "", "1985", [spread_label(("20y", "10y"))], f"{par('10- and 20-year yields (the 20-year from 1992)')}; the UK's 20y–10y from 1979 to 1992-01 of two sources: the 20-year's published average of each month less the curve's average of the other term"),
        ("the U.S. 20y-10y from 1985", "us", "", "1985", [spread_label(("20y", "10y"))], ""),
        ("its 20y-10y from 1992-01-10", "uk", "", "1992-01-10", [spread_label(("20y", "10y"))], par("10- and 20-year yields")),
        ("its 20y-10y to 1979-01-01, the curve's average of that month", "uk", "--e:1979-01-01", "1970", [spread_label(("20y", "10y"))], "the UK's 20y–10y from 1979 to 1992-01 of two sources: the 20-year's published average of each month less the curve's average of the other term"),
        ("its 20y-10y to 1978", "uk", "--e:1978-12-31", "1970", [spread_label(("20y", "10y"))], ""),
        ("its 7-year less later inflation", "uk", "", "1990", [one("7-Year Yield Less Later Inflation")], par("7-year yield")),
        ("its 10-year less the target", "uk", "", "1990", [one("10-Year Yield Less Target")], par("10-year yield")),
        ("its spread 10y-2y", "uk", "", "1990", [spread_label(("10y", "2y"))], par("2- and 10-year yields")), ("its spread 20y-10y", "uk", "", "1993", [spread_label(("20y", "10y"))], par("10- and 20-year yields")),
        ("its 3-month from 1990", "uk", "", "1990", [one("3-Month")], f"{bills}; {three}"), ("its 3-month from 2009", "uk", "", "2009", [one("3-Month", "2009-01-01")], three),
        ("the change over twelve months of its 3-month from 2009-06, which 2008's bills are taken from", "uk", "--ttm", "2009-06", [f"{one('3-Month', '2009-06-01')}, TTM change"], f"{bills}; {three}"),
        ("its 3-month from 1990 to the 1st of 2009", "uk", "--e:2009-01-01", "1990", [one("3-Month")], bills),
        ("its 3-month from 1990 to 2000", "uk", "--e:2000-12-31", "1990", [one("3-Month")], bills), ("its 1- and 3-month from 2009", "uk", "", "2009", [one("3-Month", "2009-01-01"), one("1-Month")], swaps("1- and 3-month yields")),
        ("its change over twelve months of 10y-2y", "uk", "--ttm", "1990", [f"{spread_label(('10y', '2y'))}, TTM change"], par("2- and 10-year yields")),
        ("... and of its 2-year", "uk", "--ttm", "1990", [f"{one('2-Year')}, TTM change"], par("2-year yield")),
        ("its spread 30y-3m from 1990", "uk", "", "1990", [spread_label(("30y", "3m"))], f"{par('30-year yield')}; {bills}; {three}"), ("its 1-month", "uk", "", "1990", [one("1-Month")], swaps("1-month yield")),
        ("the U.S. 2-year", "us", "", "1990", [yield_label("2-Year", "us")], ""),
    ]
    both, without = ["United Kingdom", "United States"], ["Canada", "United States"]
    for measure, start, wanted in (("2y", "1990", par("2-year yield")), ("10y", "1990", par("10-year yield")), ("10y", "1970", par("10-year yield from 1979")), ("10y-2y", "1990", par("2- and 10-year yields")), ("i30", "1990", par("30-year yield")),
                                   ("3m", "1990", f"{bills}; {three}"), ("3m", "2009", three), ("10y-3m", "1990", f"{par('10-year yield')}; {bills}; {three}")):
        charts += [(f"the comparison of {measure} from {start}, the UK in it", export.COMPARE_KEY, measure, start, both, wanted), (f"the comparison of {measure} from {start}, the UK not in it", export.COMPARE_KEY, measure, start, without, "")]
    for what, key, measure, start, names, wanted in charts:
        config = cli.parse_args(["--no-gui", "--na:gb,ca,us", f"-s:{start}", "--e:2026-12-31", *([measure if measure.startswith("--") else f"--compare:{measure}"] if measure else [])])
        found = export._said_worked_out([(name, export.YIELD_AXIS) for name in names], config, key)
        check(f"a saved file of {what}: {wanted or 'nothing said'}", found == wanted, "" if found == wanted else found)
    for terms, wanted in (("3m", "UK Short-Term Yields"), ("1m,3m", "UK Short-Term Yields"), ("3m,10y", "UK Gilt Yields (fitted par)"), ("2y", "UK Gilt Yields (fitted par)"), ("3m,r10", "UK Gilt Yields"), ("r10", "UK Gilt Real Yields")):
        found = UK.title_for(yields_drawn=True, macro_keys_drawn=(), config=cli.parse_args(["--no-gui", "--na:gb", f"--yields:{terms}"]))
        check(f"the title over the UK's {terms}: {wanted}", found == wanted, "" if found == wanted else found)
    for terms, end, wanted in (("10y,20y", "1978-12-31", "UK Gilt Yields"), ("2y,10y", "1979-01-02", "UK Gilt Yields (fitted par)"), ("20y", "1992-02-10", "UK Gilt Yields"), ("3m,20", "1985-12-31", "UK Gilt Yields"), ("10y,20y", "1992-02-10", "UK Gilt Yields (fitted par)")):
        found = UK.title_for(yields_drawn=True, macro_keys_drawn=(), config=cli.parse_args(["--no-gui", "--na:gb", f"--yields:{terms}", f"--e:{end}"]))
        check(f"... over its {terms} to {end}: {wanted}", found == wanted, "" if found == wanted else found)


def check_fetchers() -> None:
    """The program's ONS fetchers, served the saved responses, with no bake (batch 19.2): each series as the saved response gives it."""
    real_get, uk_data.uk_get = uk_data.uk_get, saved_get
    real_folder, no_bake = baked.DATA_FOLDER, tempfile.TemporaryDirectory(prefix="ratesplot_no_bake_")
    baked.DATA_FOLDER = Path(no_bake.name)
    baked.forget_read_files()
    printed = io.StringIO()
    try:
        # Both aggregate debts: net debt is asked for only when chosen (batch 10.4).
        config = drawing_amounts(start=pd.Timestamp("1950-01-01"), end=pd.Timestamp("2026-10-07"), debt_aggregates=DEBT_AGGREGATES)
        with contextlib.redirect_stdout(printed):
            debt = uk_data.fetch_uk_debt(config)
            gdp = uk_data.fetch_uk_gdp(config)
            interest = uk_data.fetch_uk_interest(config)
            people = uk_data.fetch_uk_population()
            local = uk_data.fetch_uk_components(drawing_amounts(start=config.start, end=config.end, components="m", include_interest=False))
    finally:
        uk_data.uk_get = real_get
        baked.DATA_FOLDER = real_folder
        baked.forget_read_files()
        no_bake.cleanup()
    gross, net, national = (debt[column].dropna() for column in (UK_DEBT_COLUMN, UK_NET_DEBT_COLUMN, UK_NATIONAL_DEBT_COLUMN))
    check("fetchers: gross debt by month (BKPX, August 2026 £3,195,774m), the national debt alone before 1975-03",
          gross.loc["2026-08-31"] == 3_195_774e6 and gross.index[0] == pd.Timestamp("1975-03-31")
          and national.index[-1] < pd.Timestamp("1975-03-31"), (gross.index[0], national.index[-1]))
    check("fetchers: net debt by month (HF6W, August 2026 £2,985.5bn)", net.loc["2026-08-31"] == 2_985.5e9, net.tail(1).to_dict())
    quarters = uk_data.parse_ons_series(ons("YBHA"), "YBHA", "quarters")
    check("fetchers: GDP ends in the saved YBHA's last four quarters summed, in pounds",
          gdp[GDP_COLUMN].dropna().iloc[-1] == uk_data.ttm_sum(quarters).iloc[-1] * 1e6
          and gdp[GDP_COLUMN].last_valid_index() == pd.Timestamp("2026-06-30"))
    annual = {row["date"]: float(row["value"]) for row in ons("NMYX")["years"] if row["value"]}
    check("fetchers: interest's 2025 sum is the ONS's 2025 figure, in pounds (NMYX)",
          interest[UK_INTEREST_COLUMN].loc["2025-12-31"] == annual["2025"] * 1e6)
    check("fetchers: the population, 2026 Q2 dated by its middle (69,628 thousand on 2026-05-16), the baked years before 1955",
          people.loc["2026-05-16"] == 69_628_000 and people.index[0] < pd.Timestamp("1955-01-01"), people.tail(1).to_dict())
    check("fetchers: local government debt by quarter (MDYT, 2026 Q2 £138,883m)",
          local[component_column("debt", "m")].loc["2026-06-30"] == 138_883e6, list(local.columns))
    said = printed.getvalue()
    check("fetchers: no warning (every request one measured, no bake read)", "Warning" not in said, said.strip())


def check_ons_bake() -> None:
    """With the bake (batch 19.2): the ONS refused, or answering without values in the recent part, a series is its bake alone, with a warning."""

    def refused(url: str, params: dict | None = None, **_kwargs) -> requests.Response:
        raise requests.ConnectionError("refused by check_uk_parsers")

    cut = ons("MDYT")
    cut["quarters"] = cut["quarters"][:4]  # 1966 alone: nothing in the last 24 months

    def answering_cut(url: str, params: dict | None = None, **_kwargs) -> requests.Response:
        return answer(url, json.dumps(cut).encode())

    for cdid, get, cause in (("BKPX", refused, "refused by check_uk_parsers"), ("MDYT", answering_cut, None)):
        bake_ = baked.read_series(uk_data.ONS_BAKED_SOURCE, cdid)
        last = bake_.index[-1]
        cause = cause or f"the ONS gave no values of {cdid} from {last - RECENT_PART_REVISED:%Y-%m-%d}"
        real_get, uk_data.uk_get = uk_data.uk_get, get
        printed = io.StringIO()
        try:
            with contextlib.redirect_stdout(printed):
                series = uk_data.ons_series(cdid)
        finally:
            uk_data.uk_get = real_get
        said = printed.getvalue().strip()
        check(f"ONS (19.2): {cdid} {'refused' if get is refused else 'answered without the recent part'}: its bake alone, in pounds, "
              "with a warning naming it, why, and its last date",
              series.equals(bake_ * 1e6) and said == f"Warning: ONS {cdid}: its recent values unavailable ({cause}); drawn from its baked "
                                                      f"history, to {last:%Y-%m-%d}.", said)


def check_cnbc() -> None:
    quotes = {quote["symbol"]: quote for quote in json.loads(text("cnbc_gb_quotes.json"))["FormattedQuoteResult"]["FormattedQuote"]}
    asked = latest._quote_symbols("uk", ["5-Year", "10-Year", "20-Year"])
    check("CNBC: every UK symbol asked for is in the feed", set(asked.values()) <= set(quotes), sorted(quotes))
    check("CNBC: the 3-month repo rate is not asked for", "GB3M-GB" not in asked.values())
    readable = []
    for symbol in asked.values():
        quote = quotes[symbol]
        value = latest._percent(quote["last"])
        when = pd.Timestamp(quote["last_time"]).tz_convert("UTC")
        latest._day_change(quote)
        readable.append(latest._PLAUSIBLE_YIELD[0] <= value <= latest._PLAUSIBLE_YIELD[1] and when.year == 2026)
    check("CNBC: each UK quote's yield, time (offsets differ) and change are read", all(readable))
    check("CNBC: the feed is the one latest reads", "quote.cnbc.com" in CNBC_QUOTE_URL)


def check_bake_periods() -> None:
    date = bake._millennium_date
    cases = [
        ("fy", ("1690/91", "End September"), None, "1691-09-30"),
        ("fy", ("1974/75", "31st March"), None, "1975-03-31"),
        ("fy", ("1750/51", "5th January"), None, "1751-01-05"),
        ("fy", ("1799/00", "5th January"), None, "1800-01-05"),
        ("year", (1700.0, None), None, "1700-12-31"),
        ("midyear", ("1922", None), None, "1922-06-30"),
        ("month", (1753, "Aug"), None, "1753-08-01"),
        ("month", (None, "Jan"), pd.Timestamp("1935-12-01"), "1936-01-01"),
        ("month", (None, "Feb"), pd.Timestamp("1936-01-01"), "1936-02-01"),
        ("month", (dt.datetime(1963, 1, 31), "3.0213"), None, "1963-01-01"),  # M14: a month by its last day (18.4)
        ("day", (dt.datetime(1833, 1, 1), None), None, "1833-01-01"),
        ("day", ("02/11/2017", None), None, "2017-11-02"),
    ]
    found = [(cells, date(kind, cells, previous)) for kind, cells, previous, _expected in cases]
    check("bake: the millennium workbook's period cells", all(when == pd.Timestamp(expected) for (_c, when), (*_x, expected) in zip(found, cases)),
          [(cells, str(when.date())) for cells, when in found])
    check("bake: a row with no period has none", date("month", (None, None), pd.Timestamp("2017-03-01")) is None)
    check("bake: a financial year whose years do not follow is refused", raises(date, "fy", ("1690/92", "End September"), None) is not None)
    check("bake: a month with no year before it is refused", raises(date, "month", (None, "Aug"), None) is not None)


def main() -> int:
    for group in (check_iadb, check_ons, check_curves, check_words, check_fetchers, check_ons_bake, check_cnbc, check_bake_periods):
        group()
    passed = sum(RESULTS)
    print(f"[uk parsers] {passed} of {len(RESULTS)} checks passed")
    return 0 if passed == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
