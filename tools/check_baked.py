#!/usr/bin/env python3
"""Check the live sources' baked history (batch 19.2): its files, their reading, the join to the recent part, the re-bake's report.

Offline, in seconds:

* every file under ``ratesplot/data/`` reads (``baked.parse_series``): the
  bake's form, its dates in order and each once, every value a number or
  none (a date the source lists without one, FRED's);
* every Bank of England database series the program reads
  (``bake.boe_baked_codes``) has a file, and every file there is one of them;
  so does every Bank of Canada Valet series (``bake.boc_baked_codes``),
  every FRED series (``bake.fred_baked_codes``), every ECB Data Portal
  series (``bake.ecb_baked_codes``), every Eurostat series
  (``bake.eurostat_baked_codes``), every ONS time series
  (``bake.ons_baked_codes``), every Bundesbank series
  (``bake.bbk_baked_codes``) and every Statistics Canada vector
  (``bake.statcan_baked_codes``);
* a series written by ``baked.write_series`` reads back float for float,
  its dates without a value too, and its text is the bake's form (comment,
  header, one row per date, empty where there is no value);
* ``baked.with_recent_part``, with made-up answers from the source: the bake,
  then the recent part from its first date (a value the source has revised
  there is the source's; the values before it that a source sends when it
  ignores the date asked for, left out); the source failing: the bake alone,
  with a warning naming the series and its last date; no bake: the whole
  series asked for, as before 19.2; a bake whose last row has no value
  counted from its last value, its rows without one kept; a series declared
  stopped (19.3): its bake alone, nothing asked or said;
* each series declared stopped in ``rates``, ``de_data`` or ``payments``
  (19.3): its bake ends on the date declared;
* ``baked.frame_with_recent_part``, the same for a group of series asked for
  in one request (the Bank of Canada's benchmark yields): one request, from
  the earliest bake's last date less the recent part; only the columns read;
  the answer failing or lacking one of them: the bakes alone;
* ``baked.chart_ending`` (19.2 (b)): a chart ending more than a year before
  a series' or a group's recent part, the bake alone with nothing asked or
  said; ending a year before its first day, asked for; the end of a chart
  prepared within another, or in another thread, its own;
* the re-bake's report (``bake.bake_changes``): new values, each revised value
  with its size, dates within the bake that it lacked; a download that lacks
  dates the file has, refused; a date without a value on both sides
  unchanged, a value given or taken from one, revised;
* the BIS's bulk file, the bake's second route (``bake.bake_bis_history``), made
  up: its policy rates read as its API's CSV gives them, asked for only when
  the API fails, once for them all, a line saying so, the bake's days after its
  last kept; a file without a series read, refused; the consumer prices' file of
  its own, a month dated by its first day, asked for once too (batch 14.3);
* South Africa's prime rate (``za_data.prime_by_days``, batch 14.3), worked out
  from the policy rate by the day, held against the IMF's month ends: from the
  first that differs, by a move of one alone or a day the BIS lacks, the IMF's
  own months, a note saying so;
* its National Treasury's monthly statements, on made-up workbooks, read into the
  program's file of its interest (``tools/add_south_african_interest.py``);
* Brazil's two (``check_brazil``, batch 14.3), on the made-up file and series of
  ``synthetic_sources``: its Treasury's file read as it is written, a cut one
  without its last line and its oldest day; the bond of each term, by hand on
  made-up ones; the file asked whole with no bake, its first bytes after, once
  for every term; its central bank's daily series in pieces of ten years, its
  target cut at today; an answer that is neither refused, the files kept;
* the Swiss National Bank's portal and feed (``check_switzerland``, batch 14.3), on
  the made-up answers of ``synthetic_sources``: a cube read as it is written, other
  codes and dates without a figure left out; every cube asked whole with no file;
  after that which edition is out alone, and a cube's figures where it is a new one,
  the last two years of the daily ones; the feed's days added to its file; another
  page refused, and a failure keeping its cube's files alone; SARON never read; no
  file lacking its edition or the bank's name;
* the European Union's (``check_european_union``, batch 14.3): its amounts asked in euros and every
  nation's as before, its payments of their own table, its interest by years and then by quarters;
* Iceland's (``check_iceland``, batch 14.3), on made-up answers and in the files: Statistics
  Iceland's tables read, their debt securities and loans added up, asked eight seconds apart;
  the IMF's forecasts left out by the bake; the misprints of its real yield not drawn;
* New Zealand's prices, GDP and policy rate (``check_new_zealand``, batch 14.3): the IMF's
  blanks, its forecasts and the years its quarters cover left out by the bake, on made-up
  answers and in the files; the day the policy rate's two parts meet;
* Poland's, Czechia's, Hungary's and Romania's five offices (``check_central_europe``, batch
  14.3), on made-up answers in the offices' own forms, the old Excel ones too: a fraction read as
  a percentage, a starred day as the figure given for it, a day without a deal left out, a 0.00
  kept, a yield the midpoint of its bid and its ask; an answer of another shape refused;
  every file asked for whole with no bake, six requests after it, seven in January, the
  ended workbook and the month ends never again; a corrected day put over its file's, a
  failure keeping its files, a stretch in neither workbook refused; and in the files, where
  the months give way to the days, one debt to another, the policy rate's two parts meet,
  and a sum of no interest is left out;
* the Riksbank's two services (``check_sweden``, batch 14.3), on made-up answers: the
  figures by their days, a bill's 0.0 a blank and a rate's a figure; every series
  asked for whole with no file, after that its last two weeks, the two that have
  ended nothing; a corrected day put over its file's; thirteen seconds between two
  requests; a failure keeping its file; the bank named in every file;
* the Reserve Bank of India's bake (``bake.bake_rbi_history``, decision 264), on
  made-up pages: six requests a run at most, eight seconds between two, the rest
  left for the next run; each figure read where the Bank gives it, the budget's
  estimate left out; nothing asked while nothing is due; a new edition of the
  Handbook asked for on a Monday from July on; a refusal ending the run and
  failing the series asked for, a cell that is not a figure failing its table
  alone, their files left as they were;
* the bake of China's Ministry of Finance (``bake.bake_mofcn_history``, decisions
  271 and 272), on made-up pages: the curve's history in requests of a year at
  most, then one request a day, and none for a curve not out yet; six requests a
  run at most; a new release or note asked for on a Monday once it may be out,
  found by its title; an amount that doesn't add up, a cell that is no yield and
  the release of another month refused; an old page that doesn't answer left for
  the next run; a refusal ending the run, every file as it was;
* the World Bank's (``bake.bake_qpsd_history``): asked for only on a Monday once a
  quarter may be out, a quarter without a figure left out, another series refused;
* the bake of Banco de México's (``bake.bake_banxico_history``, batch 14.3), on
  made-up answers: the service's answer read, a yield worked out from a bond's
  price against one worked out a coupon at a time, the days whose price is wrong
  left out and named, every series in three requests, one that fails keeping
  its files, and nothing asked without a token; a month's own amount of a sum
  since January.

The live checks: ``tools/check_sources.py`` draws through the bake and its
recent part; ``tools/check_drawn_values.py`` checks every drawn value against
each baked source's whole series; ``tools/check_uk_parsers.py`` the warning
when the database redirects or the ONS fails.

Usage (from the project root)::

    python tools/check_baked.py

Exit code 1 if any check fails.
"""

from __future__ import annotations

import contextlib
import csv
import io
import json
import re
import sys
import tempfile
import threading
import time
import zipfile
from datetime import datetime
from functools import partial
from pathlib import Path
from typing import Callable

import numpy as np
import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import add_south_african_interest  # noqa: E402
import synthetic_sources  # noqa: E402  (Banco de México's answers made up; no matplotlib, which the daily job has not)
from ratesplot import alberta_data, au_data, banxico_data, companies, companies_abroad, bcb_data, bake, tesouro_data, bake_asker, baked, bis_data, cdn_data, ce_data, ch_data, cn_data, commodities, config, de_data, dk_data, equities, euro_data, fx, http, imf_data, in_data, is_data, jp_data, listed, latest, metals, mofcn_data, mx_data, no_data, nz_data, payments, qpsd_data, revenue, rates, rbi_data, se_data, snb_data, uk_data, us_data, za_data  # noqa: E402
from ratesplot.config import DATE_COLUMN  # noqa: E402

RESULTS: list[bool] = []


def check(label: str, condition: bool, detail: object = "") -> None:
    RESULTS.append(bool(condition))
    shown = f"  [{detail}]" if not condition or detail else ""
    print(f"{'ok  ' if condition else 'FAIL'} {label}{shown}")


def series(values: dict[str, float], code: str = "X") -> pd.Series:
    """A made-up series in the form the sources' readers return: floats, named, dated, oldest first."""
    dates = pd.DatetimeIndex(pd.to_datetime(list(values), format="%Y-%m-%d"), name=DATE_COLUMN)
    return pd.Series(list(values.values()), index=dates, dtype=float, name=code)


def check_files() -> None:
    # Three files are tables of several companies, kept by hand, not baked series: read below by their own readers.
    table = baked.data_file(companies.COMPANIES_BAKED_SOURCE, companies.BEFORE_LISTING)
    by_hand = [companies.BEFORE_LISTING, companies_abroad.COUNTS, companies_abroad.RESULTS]
    tables = {baked.data_file(companies.COMPANIES_BAKED_SOURCE, name) for name in by_hand}
    files = sorted(path for path in baked.DATA_FOLDER.glob("*/*.csv") if path not in tables)
    problems = []
    for path in files:
        try:
            values = baked.parse_series(path.read_text(encoding="utf-8"), path.stem)
            if values.count() == 0:
                problems.append(f"{path.name}: no values")
        except Exception as exc:
            problems.append(f"{path.name}: {exc}")
    check(f"every baked file reads in the bake's form ({len(files)} files)", bool(files) and not problems, problems)
    try:
        estimates, problem = len(companies._before_listing()), ""
    except Exception as exc:
        estimates, problem = 0, str(exc)
    check("the table of the companies' estimates reads by its own reader", table.exists() and estimates > 0, problem or f"{estimates} estimates")
    try:
        typed, problem = {name: sum(len(companies_abroad.typed_rows(name, code)) for code in companies_abroad.ABROAD) for name in (companies_abroad.COUNTS, companies_abroad.RESULTS)}, ""
    except Exception as exc:
        typed, problem = {}, str(exc)
    check("... and the two tables of the companies not listed in New York by theirs", len(typed) == 2 and all(typed.values()), problem or typed)
    for name, source, read in (
        ("Bank of England", uk_data.BOE_BAKED_SOURCE, bake.boe_baked_codes()),
        ("Bank of Canada", cdn_data.BOC_BAKED_SOURCE, bake.boc_baked_codes()),
        ("FRED", us_data.FRED_BAKED_SOURCE, bake.fred_baked_codes()),
        ("ECB", de_data.ECB_BAKED_SOURCE, bake.ecb_baked_codes()),
        ("Eurostat", de_data.EUROSTAT_BAKED_SOURCE, bake.eurostat_baked_codes()),
        ("ONS", uk_data.ONS_BAKED_SOURCE, bake.ons_baked_codes()),
        ("Bundesbank", de_data.BUNDESBANK_BAKED_SOURCE, bake.bbk_baked_codes()),
        ("Statistics Canada", cdn_data.STATCAN_BAKED_SOURCE, bake.statcan_baked_codes()),
        ("Banco de Portugal", euro_data.BPSTAT_BAKED_SOURCE, bake.bpstat_baked_codes()),
        ("Banque de France", euro_data.WEBSTAT_BAKED_SOURCE, bake.webstat_baked_codes()),
        ("Banco de España", euro_data.BDE_BAKED_SOURCE, bake.bde_baked_codes()),
        ("Banco de México", banxico_data.SIE_BAKED_SOURCE, bake.banxico_baked_codes()),
        ("Treasury of Brazil", tesouro_data.TESOURO_BAKED_SOURCE, bake.tesouro_baked_codes()),
        ("Central Bank of Brazil", bcb_data.BCB_BAKED_SOURCE, bake.bcb_baked_codes()),
        ("Swiss National Bank", snb_data.SNB_BAKED_SOURCE, bake.snb_baked_codes()),
        ("Riksbank", se_data.RIKSBANK_BAKED_SOURCE, bake.riksbank_baked_codes()),
        ("Narodowy Bank Polski", ce_data.NBP_BAKED_SOURCE, bake.nbp_baked_codes()),
        ("Czech National Bank", ce_data.CNB_BAKED_SOURCE, bake.cnb_baked_codes()),
        ("ÁKK", ce_data.AKK_BAKED_SOURCE, bake.akk_baked_codes()),
        ("Magyar Nemzeti Bank", ce_data.MNB_BAKED_SOURCE, bake.mnb_baked_codes()),
        ("National Bank of Romania", ce_data.BNR_BAKED_SOURCE, bake.bnr_baked_codes()),
        ("Statistics Denmark", dk_data.STATBANK_BAKED_SOURCE, bake.statbank_baked_codes()),
        ("U.S. Treasury", latest.TREASURY_BAKED_SOURCE, bake.treasury_baked_codes()),
        ("BIS", bis_data.BIS_BAKED_SOURCE, bake.bis_baked_codes()),
        ("Statistics Norway", no_data.SSB_BAKED_SOURCE, bake.ssb_baked_codes()),
        ("Ministry of Finance", jp_data.MOF_BAKED_SOURCE, bake.mof_baked_codes()),
        ("Bank of Japan", jp_data.BOJ_BAKED_SOURCE, bake.boj_baked_codes()),
        ("IMF", imf_data.IMF_BAKED_SOURCE, bake.imf_baked_codes()),
        ("Reserve Bank of India", in_data.RBI_BAKED_SOURCE, bake.rbi_baked_codes()),
        ("Reserve Bank of Australia", au_data.RBA_BAKED_SOURCE, bake.rba_baked_codes()),
        ("Reserve Bank of Australia (old history)", au_data.RBA_HISTORY_SOURCE, bake.rbahist_baked_codes()),
        ("ABS", au_data.ABS_BAKED_SOURCE, bake.abs_baked_codes()),
        ("ABS spreadsheets", au_data.ABS_SHEETS_SOURCE, bake.absxl_baked_codes()),
        ("Frankfurter", metals.FRANKFURTER_BAKED_SOURCE, bake.frankfurter_baked_codes()),
        ("World Bank", metals.WORLD_BANK_BAKED_SOURCE, bake.worldbank_baked_codes()),
        ("Government of Alberta", commodities.ALBERTA_BAKED_SOURCE, bake.alberta_baked_codes()),
        ("OECD", equities.OECD_BAKED_SOURCE, bake.oecd_baked_codes()),
        ("the companies' values", companies.COMPANIES_BAKED_SOURCE, [*bake.companies_baked_codes(), *by_hand]),
        ("the euro nations' own currencies", fx.G5_BAKED_SOURCE, bake.g5_baked_codes()),
        ("governments' revenue", revenue.REVENUE_BAKED_SOURCE, bake.revenue_baked_codes()),
        ("listed companies", listed.LISTED_BAKED_SOURCE, bake.listed_baked_codes()),
        ("Ministry of Finance of China", cn_data.MOFCN_BAKED_SOURCE, bake.mofcn_baked_codes()),
        ("World Bank (debt statistics)", cn_data.QPSD_BAKED_SOURCE, bake.qpsd_baked_codes()),
        ("U.S. Geological Survey", metals.USGS_BAKED_SOURCE, bake.usgs_baked_codes()),
        ("older oil and gas prices", commodities.OIL_BAKED_SOURCE, bake.oil_baked_codes()),
        ("National Treasury of South Africa", za_data.ZA_TREASURY_SOURCE, [za_data.ZA_TREASURY_INTEREST]),
    ):
        found = {path.stem for path in (baked.DATA_FOLDER / source).glob("*.csv")}
        codes = set(read)
        check(f"every {name} series the program reads has a file, and every file is one of them",
              found == codes, {"missing": sorted(codes - found), "not read": sorted(found - codes)})


def check_written(folder: Path) -> None:
    # Values whose shortest text has many digits, an integer, a tiny and a negative value.
    values = series({"2020-01-01": 5.3714, "2020-01-02": 0.1 + 0.2, "2020-02-01": 4.0, "2020-03-31": 1e-05, "2021-01-01": -0.25})
    path = folder / "written" / "X.csv"
    baked.write_series(path, values, "a made-up series\nits second line")
    text = path.read_text(encoding="utf-8")
    back = baked.parse_series(text, "X")
    check("a written series reads back float for float, its dates the same",
          back.index.equals(values.index) and (back.to_numpy() == values.to_numpy()).all(), back.to_dict())
    lines = text.splitlines()
    check("its text: the comment, the header, a row per value as Python writes the float",
          lines == ["# a made-up series", "# its second line", "date,value", "2020-01-01,5.3714", "2020-01-02,0.30000000000000004",
                    "2020-02-01,4.0", "2020-03-31,1e-05", "2021-01-01,-0.25"], lines)
    # FRED's form: a date it lists without a value (a holiday), here the second and the last.
    holidays = series({"2020-01-01": 1.5, "2020-01-02": float("nan"), "2020-01-03": 1.25, "2020-01-06": float("nan")}, "H")
    path = folder / "written" / "H.csv"
    baked.write_series(path, holidays, "made up")
    text = path.read_text(encoding="utf-8")
    back = baked.parse_series(text, "H")
    check("dates without a value: written as rows with an empty value, read back as NaN on the same dates",
          text.splitlines() == ["# made up", "date,value", "2020-01-01,1.5", "2020-01-02,", "2020-01-03,1.25", "2020-01-06,"]
          and back.equals(holidays) and back.index.equals(holidays.index), text.splitlines())
    for bad, why in (
        ("date,value\n2020-01-02,1.0\n2020-01-01,2.0\n", "dates out of order"),
        ("date,value\n2020-01-01,1.0\n2020-01-01,2.0\n", "a date twice"),
        ("date,price\n2020-01-01,1.0\n", "another header"),
        ("date,value\n2020-01-01,n/a\n", "a value that is not a number"),
        ("date,value\n2020-01-01,nan\n", "the text nan"),
        ("date,value\n,1.0\n", "a row without a date"),
    ):
        try:
            baked.parse_series(bad, "X")
            refused = False
        except Exception:
            refused = True
        check(f"a file with {why} is refused", refused)


def check_join(folder: Path) -> None:
    real_folder = baked.DATA_FOLDER
    baked.DATA_FOLDER = folder
    baked.forget_read_files()
    try:
        history = series({"2026-01-30": 1.0, "2026-06-30": 2.0, "2026-07-31": 3.0, "2026-08-31": 4.0, "2026-09-30": 5.0})
        baked.write_series(folder / "made-up" / "X.csv", history, "made up")
        asked: list[pd.Timestamp | None] = []

        def answering(start: pd.Timestamp | None) -> pd.Series:
            # Sends more than asked for (from 2026-06-30), and has revised 2026-08-31 and added 2026-10-31.
            asked.append(start)
            return series({"2026-06-30": 2.0, "2026-07-31": 3.0, "2026-08-31": 4.5, "2026-09-30": 5.0, "2026-10-31": 6.0})

        joined = baked.with_recent_part("made-up", "X", "made-up X", answering, pd.DateOffset(months=2))
        check("the recent part asked for from two months before the bake's last date", asked == [pd.Timestamp("2026-07-30")], asked)
        expected = series({"2026-01-30": 1.0, "2026-06-30": 2.0, "2026-07-31": 3.0, "2026-08-31": 4.5, "2026-09-30": 5.0,
                           "2026-10-31": 6.0})
        check("the bake before it, the source's values from it on (a revision there taken, a value before it left out)",
              joined.equals(expected) and joined.name == "X" and joined.index.name == DATE_COLUMN, joined.to_dict())

        def failing(start: pd.Timestamp | None) -> pd.Series:
            raise ConnectionError("refused by check_baked")

        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            alone = baked.with_recent_part("made-up", "X", "made-up X", failing, pd.DateOffset(months=2))
        said = printed.getvalue().strip()
        check("the source failing: the bake alone", alone.equals(history), alone.to_dict())
        check("... with a warning naming the series, why, and the bake's last date",
              said == "Warning: made-up X: its recent values unavailable (refused by check_baked); drawn from its baked "
                      "history, to 2026-09-30.", said)
        alone.iloc[0] = 99.0
        check("... a copy: changing it leaves the bake as read", baked.read_series("made-up", "X").iloc[0] == 1.0)

        asked.clear()
        whole = baked.with_recent_part("made-up", "Y", "made-up Y", answering, pd.DateOffset(months=2))
        check("no bake: the whole series asked for, as before 19.2", asked == [None] and len(whole) == 5, asked)

        # A series whose source has stopped (19.3): its bake alone, the source not asked, nothing said.
        asked.clear()
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            alone = baked.with_recent_part("made-up", "X", "made-up X", answering, pd.DateOffset(months=2),
                                           stopped=pd.Timestamp("2026-09-30"))
        check("a series declared stopped: its bake alone, the source not asked, nothing said (19.3)",
              alone.equals(history) and not asked and not printed.getvalue(), (asked, printed.getvalue()))
        whole = baked.with_recent_part("made-up", "Y", "made-up Y", answering, pd.DateOffset(months=2),
                                       stopped=pd.Timestamp("2026-09-30"))
        check("... not baked: the whole series asked for, as any series not yet baked", asked == [None] and len(whole) == 5, asked)
        check_blank_join(folder)
        check_group_join(folder, history)
        check_chart_end(history, answering)
    finally:
        baked.DATA_FOLDER = real_folder
        baked.forget_read_files()


def check_blank_join(folder: Path) -> None:
    """``baked.with_recent_part`` on FRED's form: dates without a value in the bake, its last row one of them."""
    nan = float("nan")
    bake_b = series({"2026-01-30": 1.0, "2026-06-29": nan, "2026-06-30": 2.0, "2026-07-31": 3.0, "2026-08-03": nan}, "B")
    baked.write_series(folder / "made-up" / "B.csv", bake_b, "made up")
    asked: list[pd.Timestamp | None] = []

    def answering(start: pd.Timestamp | None) -> pd.Series:
        asked.append(start)
        return series({"2026-06-29": nan, "2026-06-30": 2.0, "2026-07-31": 3.0, "2026-08-03": nan, "2026-08-04": 4.0}, "B")

    joined = baked.with_recent_part("made-up", "B", "made-up B", answering, pd.DateOffset(months=2))
    check("a bake ending in a date without a value: the recent part counted from its last value",
          asked == [pd.Timestamp("2026-05-31")], asked)
    expected = series({"2026-01-30": 1.0, "2026-06-29": nan, "2026-06-30": 2.0, "2026-07-31": 3.0, "2026-08-03": nan, "2026-08-04": 4.0}, "B")
    check("... the dates without a value kept, the bake's and the source's", joined.equals(expected) and joined.index.equals(expected.index),
          joined.to_dict())

    def failing(start: pd.Timestamp | None) -> pd.Series:
        raise ConnectionError("refused by check_baked")

    printed = io.StringIO()
    with contextlib.redirect_stdout(printed):
        alone = baked.with_recent_part("made-up", "B", "made-up B", failing, pd.DateOffset(months=2))
    said = printed.getvalue().strip()
    check("... the source failing: the bake alone, named to its last value",
          alone.equals(bake_b) and said.endswith("drawn from its baked history, to 2026-07-31."), said)


def check_group_join(folder: Path, history: pd.Series) -> None:
    """``baked.frame_with_recent_part``: a group's series (here X, to 2026-09-30, and Z, to 2026-08-31) baked apart, asked for together."""
    other = series({"2026-01-30": 10.0, "2026-07-31": 30.0, "2026-08-31": 40.0}, "Z")
    baked.write_series(folder / "made-up" / "Z.csv", other, "made up")
    asked: list[pd.Timestamp | None] = []

    def answering(start: pd.Timestamp | None) -> pd.DataFrame:
        # The group's answer: more than asked for, Z revised on 2026-08-31, new values, and a column not read (W).
        asked.append(start)
        frame = pd.concat([
            series({"2026-06-30": 2.0, "2026-07-31": 3.0, "2026-08-31": 4.0, "2026-09-30": 5.0, "2026-10-31": 6.0}),
            series({"2026-06-30": 20.0, "2026-07-31": 30.0, "2026-08-31": 41.0, "2026-09-30": 50.0}, "Z"),
            series({"2026-08-31": 0.0}, "W"),
        ], axis=1).sort_index()
        return frame.rename_axis("date")

    joined = baked.frame_with_recent_part("made-up", ("X", "Z"), "made-up group", answering, pd.DateOffset(months=2))
    check("group: the recent part asked for once, from two months before the earliest of the bakes' last dates",
          asked == [pd.Timestamp("2026-06-30")], asked)
    expected = pd.concat([
        series({"2026-01-30": 1.0, "2026-06-30": 2.0, "2026-07-31": 3.0, "2026-08-31": 4.0, "2026-09-30": 5.0, "2026-10-31": 6.0}),
        series({"2026-01-30": 10.0, "2026-06-30": 20.0, "2026-07-31": 30.0, "2026-08-31": 41.0, "2026-09-30": 50.0}, "Z"),
    ], axis=1).sort_index()
    check("group: the bakes before it, the group's values from it on, the columns read and in their order",
          # The dates' name is the caller's to set (the bake's and the source's differ).
          joined.rename_axis(None).equals(expected.rename_axis(None)) and list(joined.columns) == ["X", "Z"], joined.to_dict())

    def failing(start: pd.Timestamp | None) -> pd.DataFrame:
        raise ConnectionError("refused by check_baked")

    for why, fetch, cause in (
        ("failing", failing, "refused by check_baked"),
        ("lacking a column read", lambda start: answering(start).drop(columns="Z"), "\"['Z'] not in index\""),
    ):
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            alone = baked.frame_with_recent_part("made-up", ("X", "Z"), "made-up group", fetch, pd.DateOffset(months=2))
        said = printed.getvalue().strip()
        check(f"group: the answer {why}: the bakes alone, with a warning naming the group and the bake's last date",
              alone.equals(pd.concat([history, other], axis=1).sort_index())
              and said == f"Warning: made-up group: its recent values unavailable ({cause}); drawn from its baked history, to 2026-09-30.",
              said)
    asked.clear()
    whole = baked.frame_with_recent_part("made-up", ("X", "Y"), "made-up group", answering, pd.DateOffset(months=2))
    check("group: a series of it not baked: the whole group asked for, every column, as before 19.2",
          asked == [None] and list(whole.columns) == ["X", "Z", "W"], asked)


def check_chart_end(history: pd.Series, answer: Callable[[pd.Timestamp | None], pd.Series]) -> None:
    """``baked.chart_ending`` (19.2 (b)): a chart ending more than a year before the recent part asks for nothing.

    X is baked to 2026-09-30, so its recent part begins on 2026-07-30; the
    group of X and Z (Z to 2026-08-31) on 2026-06-30 (``check_group_join``).
    A year (``config.CHART_READS_PAST_END``): a chart reads a series up to one
    of its periods past its last day.
    """
    asked: list[pd.Timestamp | None] = []

    def answering(start: pd.Timestamp | None) -> pd.Series:
        asked.append(start)
        return answer(start)

    def answering_group(start: pd.Timestamp | None) -> pd.DataFrame:
        asked.append(start)
        return pd.concat([answer(start), answer(start).rename("Z")], axis=1)

    def x(end: str) -> tuple[pd.Series, str]:
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed), baked.chart_ending(pd.Timestamp(end)):
            values = baked.with_recent_part("made-up", "X", "made-up X", answering, pd.DateOffset(months=2))
        return values, printed.getvalue()

    alone, said = x("2025-07-29")
    check("a chart ending a year and a day before the recent part: the bake alone, the source not asked, nothing said",
          alone.equals(history) and not asked and not said, (asked, said))
    joined, _said = x("2025-07-30")
    check("... ending a year before its first day: asked for as before", asked == [pd.Timestamp("2026-07-30")] and len(joined) == 6, asked)
    asked.clear()
    with baked.chart_ending(pd.Timestamp("2025-07-29")):
        with baked.chart_ending(pd.Timestamp("2026-12-31")):
            baked.with_recent_part("made-up", "X", "made-up X", answering, pd.DateOffset(months=2))
        baked.with_recent_part("made-up", "X", "made-up X", answering, pd.DateOffset(months=2))
        # Another thread prepares a chart of its own (the nations side by side): this one's end does not reach it.
        other = threading.Thread(target=baked.with_recent_part, args=("made-up", "X", "made-up X", answering, pd.DateOffset(months=2)))
        other.start()
        other.join()
    baked.with_recent_part("made-up", "X", "made-up X", answering, pd.DateOffset(months=2))
    check("... a chart within another: its own end, then the outer one's again; another thread and after the chart: asked for",
          asked == [pd.Timestamp("2026-07-30")] * 3, asked)
    asked.clear()
    with baked.chart_ending(pd.Timestamp("2025-06-29")):
        group = baked.frame_with_recent_part("made-up", ("X", "Z"), "made-up group", answering_group, pd.DateOffset(months=2))
    check("group: a chart ending a year and a day before the group's recent part: the bakes alone, nothing asked",
          not asked and list(group.columns) == ["X", "Z"] and group["X"].dropna().equals(history), asked)
    with baked.chart_ending(pd.Timestamp("2025-06-30")):
        baked.frame_with_recent_part("made-up", ("X", "Z"), "made-up group", answering_group, pd.DateOffset(months=2))
    check("group: ... ending a year before its first day: asked for once", asked == [pd.Timestamp("2026-06-30")], asked)


def check_report() -> None:
    old = series({"2026-01-01": 1.0, "2026-02-01": 2.0, "2026-03-01": 3.0})
    changes = bake.bake_changes(None, old)
    check("report: a new file", changes.lines == ["new file, 3 values"] and changes.new_file and not changes.history_changed,
          changes.lines)
    changes = bake.bake_changes(old, old.copy())
    check("report: nothing new", changes.lines == ["0 new, 0 revised"] and not changes.history_changed and not len(changes.added),
          changes.lines)
    new = series({"2026-01-01": 1.0, "2026-01-15": 1.5, "2026-02-01": 2.25, "2026-03-01": 3.0, "2026-04-01": 4.0, "2026-05-01": 5.0})
    changes = bake.bake_changes(old, new)
    check("report: each revised value with its size, a date the bake lacked, the new values",
          changes.refused is None and changes.history_changed and changes.lines == [
              "revised 2026-02-01: 2.0 -> 2.25 (+0.25)",
              "1 values on dates within the bake that it lacked (2026-01-15)",
              "2 new (2026-04-01 to 2026-05-01), 1 revised",
          ], changes.lines)
    changes = bake.bake_changes(old, series({"2026-01-01": 1.0, "2026-02-01": 2.0, "2026-03-01": 3.0, "2026-04-01": 4.0}))
    check("report: new values alone change no history", not changes.history_changed and list(changes.added) == [pd.Timestamp("2026-04-01")],
          changes.lines)
    changes = bake.bake_changes(old, series({"2026-01-01": 1.0, "2026-03-01": 3.0, "2026-04-01": 4.0}))
    check("report: a download lacking a baked date refused, the date named, and reported withdrawn",
          changes.refused == "1 baked dates are not in the download (2026-02-01)" and changes.history_changed
          and changes.lines == ["1 baked dates are not in the download (2026-02-01)", "1 new (2026-04-01 to 2026-04-01), 0 revised, 1 withdrawn"],
          changes.lines)
    many_old = series({f"2025-{month:02d}-01": float(month) for month in range(1, 13)} | {f"2026-{month:02d}-01": float(month) for month in range(1, 13)})
    many_new = many_old + 0.5
    lines = bake.bake_changes(many_old, many_new).lines
    check("report: the first 20 revisions listed, then their count and the largest",
          len(lines) == 22 and lines[20] == "and 4 more revised, to 2026-12-01; the largest change 0.5" and lines[21] == "0 new, 24 revised",
          lines[19:])
    # FRED's form: dates without a value.
    nan = float("nan")
    blank = series({"2026-01-01": 1.0, "2026-01-02": nan, "2026-01-05": 2.0})
    changes = bake.bake_changes(None, blank)
    check("report: a new file counts its values, not its dates without one", changes.lines == ["new file, 2 values"], changes.lines)
    changes = bake.bake_changes(blank, blank.copy())
    check("report: a date without a value on both sides is unchanged",
          changes.lines == ["0 new, 0 revised"] and not changes.history_changed, changes.lines)
    changes = bake.bake_changes(blank, series({"2026-01-01": nan, "2026-01-02": 1.5, "2026-01-05": 2.0, "2026-01-06": nan}))
    check("report: a value taken away and one given where there was none, revised; a new date without a value, new",
          changes.history_changed and changes.lines == [
              "revised 2026-01-01: 1.0 -> no value",
              "revised 2026-01-02: no value -> 1.5",
              "1 new (2026-01-06 to 2026-01-06), 2 revised",
          ], changes.lines)


def check_stopped_declared() -> None:
    """Each series declared stopped (19.3, beside its series in ``rates``, ``de_data``, ``payments`` or ``euro_data``): its bake ends on the declared date.

    One that does not has been revised, or has started again: its declaration
    is then to be looked at (the drawing reads its bake alone, the new values too).
    """
    declared = {
        (us_data.FRED_BAKED_SOURCE, rates.US_TARGET_SERIES): rates.US_TARGET_ENDED,
        (de_data.ECB_BAKED_SOURCE, ".".join(rates.DE_POLICY_MINIMUM_BID[:2])): rates.DE_MINIMUM_BID_ENDED,
        (de_data.ECB_BAKED_SOURCE, ".".join(rates.DE_EONIA[:2])): rates.DE_EONIA_ENDED,
        # The inflation-linked bonds redeemed (batch 13.3), declared beside the bonds in ``de_data``.
        **{(de_data.BUNDESBANK_BAKED_SOURCE, f"{de_data.DE_LINKED_BOND_FLOW}.{de_data.linked_bond_key(isin)}"): bond.last_value
           for isin, bond in de_data.DE_LINKED_BONDS.items() if bond.last_value is not None},
        # The U.S.' balance of payments under the older manual (batch 23). Canada's archived table is baked into
        # cdn_archive_data, not a data file (Terry, 2026-11-11).
        **{(us_data.FRED_BAKED_SOURCE, code): payments.US_OLD_PAYMENTS_STOPPED
           for code in (*(code for pair in payments.US_OLD_PAYMENTS_SERIES.values() for code in pair), payments.US_OLD_BALANCE_SERIES)},
        # Each euro-area nation's national consumer price index before the harmonised one (batch 14.3's third stage).
        **{(us_data.FRED_BAKED_SOURCE, nation.cpi_history_series): nation.cpi_history_stopped for nation in euro_data.EUROSTAT_NATIONS.values() if nation.cpi_history_series is not None},
        # Australia's quarterly consumer price index, stopped with 2025-Q3 (batch 14.3).
        (au_data.ABS_BAKED_SOURCE, au_data.abs_code(*au_data.ABS_CPI_QUARTERLY)): au_data.ABS_CPI_STOPPED,
        # The Danish overnight rate's trial, which DESTR took the place of (batch 14.3, decision 212).
        (dk_data.STATBANK_BAKED_SOURCE, dk_data.PRE_DESTR): dk_data.PRE_DESTR_STOPPED,
        # India's older 10-year and older GDP on FRED (batch 14.3, decision 264).
        **{(us_data.FRED_BAKED_SOURCE, code): last for code, last in in_data.STOPPED.items()},
        # South Africa's GDP on FRED, read before the IMF's (batch 14.3).
        **{(us_data.FRED_BAKED_SOURCE, code): last for code, last in za_data.STOPPED.items()},
        # Gold's London price at the Bank of England, and the NBER's old silver (54.13).
        (uk_data.BOE_BAKED_SOURCE, metals.BOE_GOLD_SERIES): metals.BOE_GOLD_ENDED,
        (us_data.FRED_BAKED_SOURCE, metals.NBER_SILVER_SERIES): metals.NBER_SILVER_ENDED,
    }
    ends = {key: baked.read_series(*key).last_valid_index() for key in declared}
    wrong = {"/".join(key): f"{ends[key]:%Y-%m-%d}, declared {end:%Y-%m-%d}" for key, end in declared.items() if ends[key] != end}
    check(f"the {len(declared)} series declared stopped: each bake ends on its declared date (19.3)", not wrong,
          wrong or "; ".join(f"{'/'.join(key)} {end:%Y-%m-%d}" for key, end in declared.items()))


def check_euro_reads_listed() -> None:
    """Each euro-area nation's Eurostat series (batch 14.3's fourth stage): those ``euro_data`` and ``payments`` read are those ``de_data.EURO_EUROSTAT_SERIES_READ`` lists, so baked.

    One read but not listed is not baked, and its dataset is asked for whole
    at every drawing (``baked.frame_with_recent_part``): slower, and silent.
    The levels from each ``euro_data.EuroNation``'s ``level_sectors``, the
    balance of payments' items and flows from ``payments``; the rest as
    ``euro_data`` reads them. The nations themselves: ``euro_data``'s, in
    ``config.EURO_NATION_KEYS`` and ``de_data.EURO_GEOS``, in the same order;
    and with them the nations beside the euro area (Denmark, decision 212), in
    ``config.EUROSTAT_NATION_KEYS`` and ``de_data.EUROSTAT_GEOS``.
    """
    nations = euro_data.EURO_NATIONS
    check(f"the euro area's nations after Germany alike in euro_data, config and de_data ({', '.join(nations)})",
          tuple(nations) == config.EURO_NATION_KEYS and tuple(nation.geo for nation in nations.values()) == de_data.EURO_GEOS
          and all(key == nation.key for key, nation in nations.items()),
          {"euro_data": [(key, nation.key, nation.geo) for key, nation in nations.items()], "config": config.EURO_NATION_KEYS,
           "de_data": de_data.EURO_GEOS})

    nations = euro_data.EUROSTAT_NATIONS
    check(f"and with them those beside the euro area ({', '.join(key for key in nations if key not in euro_data.EURO_NATIONS)})",
          tuple(nations) == config.EUROSTAT_NATION_KEYS and tuple(nation.geo for nation in nations.values()) == de_data.EUROSTAT_GEOS
          and all(key == nation.key for key, nation in nations.items()),
          {"euro_data": [(key, nation.key, nation.geo) for key, nation in nations.items()], "config": config.EUROSTAT_NATION_KEYS,
           "de_data": de_data.EUROSTAT_GEOS})

    def as_set(chosen: dict[str, list[dict[str, str]]]) -> set[tuple]:
        return {(dataset, tuple(sorted(each.items()))) for dataset, every in chosen.items() for each in every}

    area = de_data.EUROSTAT_SERIES_READ_BY_GEO.get(de_data.EURO_AREA_GEO)
    check("the euro area's own price index among them, that alone (54.54; prices.euro_area_prices)", area == {"prc_hicp_minr": ({},)}, area)
    by_eurostat = tuple(nation.geo for nation in nations.values() if nation.yield_history_from is not None or nation.convergence_yield)
    check(f"the euro nations whose 10-year reads Eurostat's convergence yield alike in euro_data and de_data "
          f"({', '.join(by_eurostat) or 'none'}; decisions 178 and 210)",
          by_eurostat == de_data.EURO_CONVERGENCE_YIELD_GEOS, {"euro_data": by_eurostat, "de_data": de_data.EURO_CONVERGENCE_YIELD_GEOS})
    with_state = tuple(nation.geo for nation in nations.values() if "p" in nation.level_sectors)
    check(f"the euro nations with a state level alike in euro_data and de_data ({', '.join(with_state) or 'none'}; decision 180)",
          with_state == de_data.EURO_STATE_LEVEL_GEOS, {"euro_data": with_state, "de_data": de_data.EURO_STATE_LEVEL_GEOS})
    by_quarter = tuple(nation.geo for nation in nations.values() if nation.levels_by_quarter)
    check(f"the nations whose levels' interest is read by the quarter alike in euro_data and de_data ({', '.join(by_quarter) or 'none'}; Sweden's, 14.3)",
          by_quarter == de_data.EURO_LEVELS_BY_QUARTER_GEOS, {"euro_data": by_quarter, "de_data": de_data.EURO_LEVELS_BY_QUARTER_GEOS})
    by_year = tuple(nation.geo for nation in nations.values() if nation.years_before_quarters)
    check(f"those whose interest is read by the year before the quarters alike in euro_data and de_data ({', '.join(by_year) or 'none'}; 14.3)",
          by_year == de_data.EURO_YEARS_BEFORE_QUARTERS_GEOS, {"euro_data": by_year, "de_data": de_data.EURO_YEARS_BEFORE_QUARTERS_GEOS})
    by_month = tuple(nations[key].geo for key in ce_data.OVERNIGHT_FROM)
    check(f"those whose overnight rate is Eurostat's by the month before their banks' days alike in ce_data and de_data ({', '.join(by_month)}; 14.3)",
          by_month == de_data.EURO_OVERNIGHT_GEOS, {"ce_data": by_month, "de_data": de_data.EURO_OVERNIGHT_GEOS})
    pairs = [{"bop_item": item, "stk_flow": flow} for item in payments.EURO_PAYMENTS_ITEMS.values() for flow in payments.EURO_PAYMENTS_FLOWS]
    for nation in nations.values():
        levels = sorted({sector for sectors in nation.level_sectors.values() for sector in sectors})
        read = {
            "gov_10q_ggdebt": [{"sector": sector} for sector in (de_data.GENERAL_GOVERNMENT, *levels)],
            "gov_10q_ggnfa": [{"sector": de_data.GENERAL_GOVERNMENT}],
            "gov_10a_main": [{"sector": sector} for sector in levels],
            "namq_10_gdp": [{}], "namq_10_pe": [{}], "prc_hicp_minr": [{}],
            nation.payments_dataset: pairs,
            # Eurostat's months hold none of some pairs for some nations (Spain's goods and services, decision 180; the
            # Netherlands' both pairs, decision 182).
            "bop_c6_m": [pair for pair in pairs if pair["bop_item"] not in de_data.EURO_MONTHS_MISSING.get(nation.geo, ())],
        }
        if nation.levels_by_quarter:  # its levels' interest beside the whole's, not from the yearly accounts (14.3)
            read["gov_10q_ggnfa"] += read.pop("gov_10a_main")
        if nation.years_before_quarters:
            read["gov_10a_main"] += [{"sector": de_data.GENERAL_GOVERNMENT}]
        if nation.geo in by_eurostat:  # its 10-year before the OECD's (decision 178), or alone (210)
            read["irt_lt_mcby_m"] = [{}]
        if nation.geo in by_month:  # its overnight rate before its bank's days (14.3)
            read["irt_st_m"] = [{}]
        listed = as_set({dataset: list(every) for dataset, every in de_data.EUROSTAT_SERIES_READ_BY_GEO.get(nation.geo, {}).items()})
        check(f"{nation.name}'s Eurostat series read are those listed to be baked ({len(listed)}; 14.3's fourth stage)",
              listed == as_set(read), {"read, not listed": sorted(as_set(read) - listed), "listed, not read": sorted(listed - as_set(read))})


def check_bis_bulk(folder: Path) -> None:
    keys = [key for key, *_words in bake._BIS_POLICY_RATES.values()]
    days = ["2026-11-27", "2026-11-28", "2026-11-30", "2026-12-01"]  # the second a Saturday
    rates = ["4.25", "NaN", "4.5", "4.5"]
    # Its layout: the attributes, then the months and the days, here a day out of its order; a monthly row a nation, and a nation not read.
    rows = [["FREQ", "Frequency", "REF_AREA", "SOURCE_REF", "Series", "2026-11", *days[1:], days[0]]]
    for area in (*(key.split(".")[1] for key in keys), "ZZ"):
        rows.append(["M", "Monthly", area, "a central bank, its rate", f"M:{area}", "4.5", "", "", "", ""])
        rows.append(["D", "Daily", area, "a central bank, its rate", f"D:{area}", "", *rates[1:], rates[0]])

    def zipped(lines: list[list[str]]) -> bytes:
        text, answer = io.StringIO(), io.BytesIO()
        csv.writer(text).writerows(lines)
        with zipfile.ZipFile(answer, "w") as archive:
            archive.writestr("WS_CBPOL_csv_col.csv", "\ufeff" + text.getvalue())
        return answer.getvalue()

    read = bis_data.parse_bis_bulk(zipped(rows), keys)
    api = {}
    for key in keys:
        frequency, area = key.split(".")
        lines = [f"{frequency},{area},{day},{rate}" for day, rate in zip(days, rates)]
        api[key] = bis_data.parse_bis_csv("\n".join(["FREQ,REF_AREA,TIME_PERIOD,OBS_VALUE", *lines]) + "\n", key)
    check("the BIS's bulk file: each rate read as its API's CSV gives it, by day, a day without one left out",
          list(read) == keys and all(read[key].equals(api[key]) and read[key].name == api[key].name and len(read[key]) == 3 for key in keys), [len(rates) for rates in read.values()])
    for lines, why in ((rows[:1] + rows[-2:], "a series the program reads"), ([row[:2] + row[3:] for row in rows], "the areas")):
        try:
            bis_data.parse_bis_bulk(zipped(lines), keys)
            refused = False
        except ValueError:
            refused = True
        check(f"... a file without {why} refused", refused)

    # The consumer prices (batch 14.3), a flow of their own: a unit after the area, the years' columns before the months', and
    # another nation's and another unit's rows.
    prices, prices_flow = [key for key, _title in bake._BIS_PRICES.values()], bis_data.BIS_PRICES_FLOW
    months = ["2026-09", "2026-10", "2026-11"]
    price_rows = [["FREQ", "Frequency", "REF_AREA", "Reference area", "UNIT_MEASURE", "Series", "2025", *months]]
    for area, unit in [key.split(".")[1:] for key in prices] + [("ZA", "771"), ("ZZ", "628")]:
        price_rows.append(["M", "Monthly", area, "a nation, its index", unit, f"M:{area}:{unit}", "", "220.5", "NaN", "222.25"])
    read = bis_data.parse_bis_bulk(zipped(price_rows), prices, prices_flow)
    of_prices = {key: bis_data.parse_bis_csv("\n".join(["FREQ,REF_AREA,UNIT_MEASURE,TIME_PERIOD,OBS_VALUE", *(
        f"{key.replace('.', ',')},{month},{value}" for month, value in zip(months, ("220.5", "NaN", "222.25")))]) + "\n", key, prices_flow) for key in prices}
    check("the prices' bulk file: read as the API's CSV would give it, each month by its first day, one without a value left out",
          list(read) == prices and all(read[key].equals(of_prices[key]) and read[key].name == f"WS_LONG_CPI.{key}"
                                       and list(read[key].index) == [pd.Timestamp("2026-09-01"), pd.Timestamp("2026-11-01")] for key in prices), {key: read[key].to_list() for key in read})
    for reading, why in ((lambda: bis_data.parse_bis_bulk(zipped(rows), prices, prices_flow), "a unit"),
                         (lambda: bis_data.parse_bis_csv("FREQ,REF_AREA,UNIT_MEASURE,TIME_PERIOD,OBS_VALUE\nM,ZA,771,2026-11,5.4\n", prices[0], prices_flow), "the unit read")):
        try:
            reading()
            refused = False
        except ValueError:
            refused = True
        check(f"... an answer without {why} refused", refused)

    kept = bake.bis_download, bake.bis_bulk_download, baked.DATA_FOLDER
    asked: list[str] = []

    def failing(key: str, start: pd.Timestamp | None = None, flow: str = bis_data.BIS_POLICY_FLOW) -> pd.Series:
        raise ConnectionError("503, refused by check_baked")

    def from_bulk(wanted: list[str], flow: str = bis_data.BIS_POLICY_FLOW) -> dict[str, pd.Series]:
        asked.append(",".join(wanted))
        return bis_data.parse_bis_bulk(zipped(price_rows if flow == prices_flow else rows), wanted, flow)

    try:
        baked.DATA_FOLDER = folder / "bulk"
        for code, (key, _title) in bake._BIS_PRICES.items():  # the prices' bake before: a month past the bulk file's last
            newer = series({"2026-12-01": 223.0})
            baked.write_series(baked.data_file("bis", code), pd.concat([of_prices[key], newer]).rename(code), "made up")
        for code, (key, *_words) in bake._BIS_POLICY_RATES.items():  # the bake before: two days past the bulk file's last
            newer = series({"2026-12-02": 4.5, "2026-12-03": 4.75})
            baked.write_series(baked.data_file("bis", code), pd.concat([api[key], newer]).rename(code), "made up")
        baked.forget_read_files()
        bake.bis_download, bake.bis_bulk_download = failing, from_bulk
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            made = bake.bake_bis_history()
        check("its API failing: each flow's bulk file asked for once, for every series of it, a line a series saying so",
              asked == [",".join(keys), ",".join(prices)] and said.getvalue().count("read from its bulk file of WS_CBPOL instead") == len(keys)
              and said.getvalue().count("read from its bulk file of WS_LONG_CPI instead") == len(prices), asked)
        lengths = {code: (5, "2026-12-03") for code in bake._BIS_POLICY_RATES} | {code: (3, "2026-12-01") for code in bake._BIS_PRICES}
        check("... every file written, the bake's days after the bulk file's last kept",
              len(made) == len(lengths) and all(result.written and (result.values, f"{result.last:%Y-%m-%d}") == lengths[result.code] for result in made),
              [f"{result.code}: {result.values} values, {result.error or 'written'}" for result in made])
        asked.clear()
        bake.bis_download = lambda key, start=None, flow=bis_data.BIS_POLICY_FLOW: (of_prices if flow == prices_flow else api)[key]
        with contextlib.redirect_stdout(io.StringIO()):
            bake.bake_bis_history(folder / "from_api")
        check("its API answering: the bulk file not asked for", asked == [], asked)
    finally:
        bake.bis_download, bake.bis_bulk_download, baked.DATA_FOLDER = kept
        baked.forget_read_files()


def check_prime_by_days() -> None:
    """Batch 14.3: South Africa's prime rate, the policy rate plus 3.5 by the day from 2001-09-05, held against the IMF's month ends at every drawing."""
    since, over = za_data.PRIME_WORKED_OUT_FROM, za_data.PRIME_ABOVE_POLICY
    days = pd.date_range("2001-08-01", "2002-03-20", freq="D")
    policy = pd.Series(np.where(days < since, 10.0, np.where(days < "2002-01-16", 9.0, 10.0)), index=days)
    ends = pd.date_range("2001-06-30", "2002-02-28", freq="ME")
    months = pd.Series([13.75, 13.5, 13.0, 12.5, 12.5, 12.5, 12.5, 13.5, 13.5], index=ends)

    def run(imf: pd.Series, bank: pd.Series = policy) -> tuple[pd.Series, str]:
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            made = za_data.prime_by_days(imf, bank)
        return made, said.getvalue()

    made, said = run(months)
    check("South Africa's prime rate: the IMF's month ends to 2001-08, then the policy rate plus 3.5 on each of its days, past the IMF's last month",
          made.equals(pd.concat([months.loc[:"2001-08-31"], policy.loc[since:] + over])) and made.index[-1] == policy.index[-1] and said == "", said)
    apart = months.copy()
    apart["2002-01-31"] = 13.0  # a move of the policy rate the prime rate made half of
    made, said = run(apart)
    check("... a month end apart: from it the IMF's own months, the days to the month end before it, and a note",
          list(made.loc["2001-12-31":].items()) == [(pd.Timestamp("2001-12-31"), 12.5), (pd.Timestamp("2002-01-31"), 13.0), (pd.Timestamp("2002-02-28"), 13.5)]
          and "2002-01 was 13.00%, not the policy rate plus 3.50 (13.50%)" in said, said.strip())
    made, said = run(months, policy.loc[:"2002-01-10"])  # the BIS behind by a move
    check("... the BIS's days behind the IMF's months by a move: the IMF's from that month on",
          made.index[-1] == months.index[-1] and list(made.loc["2002-01-01":]) == [13.5, 13.5] and said.count("Note:") == 1, said.strip())
    made, said = run(months, policy.loc[:"2001-08-31"])
    check("... no day of the policy rate since: the IMF's months alone, nothing said", made.equals(months) and said == "", said)


def check_treasury_statements(folder: Path) -> None:
    """Batch 14.3: South Africa's National Treasury's monthly statements read into the program's file (``tools/add_south_african_interest.py``), on made-up workbooks in their layout; the drawn months the IMF's, then the Treasury's."""
    from openpyxl import Workbook

    names = "April May June July August September October November December January February March".split()

    def statement(name: str, year: int, own: list[float], before: list[float], whole: float | None = None) -> Path:
        """A statement of ``year`` with its own months and the year before's, those not given 0 in the one and None in the other."""
        book = Workbook()
        sheet = book.active
        sheet.title = "Summary"
        blank = [None] * 6
        rows = [[None, "The statement of actual revenue, expenditure and borrowings"], [*blank, f"{year}/{(year + 1) % 100}", *[None] * 13, f"{year - 1}/{year % 100}"],
                [*blank, "Budget", *names, "Year to date", "Preliminary", *names[:11], "March*", "Year to date"], [None, "R thousand", *[None] * 4, "estimate"],
                [None, None, None, "Debt-service costs", None, None, 420.0, *own, *[0] * (12 - len(own)), sum(own) if whole is None else whole,
                 385.0, *before, *[None] * (12 - len(before)), sum(before)]]
        for row in rows:
            sheet.append(row)
        path = folder / f"{name}.xlsx"
        book.save(path)
        return path

    folder = folder / "statements"
    folder.mkdir()
    first = statement("first", 2025, [float(n) + 0.25 for n in range(101, 113)], [float(n) for n in range(1, 13)])
    second = statement("second", 2026, [201.0, 202.0, 203.0], [101.0, 102.0, 103.0])
    read = add_south_african_interest.statement_months(first), add_south_african_interest.statement_months(second)
    check("the National Treasury's statement: its year's months and the year before's twelve, in rand, each at its last day",
          len(read[0]) == 24 and read[0].index[0] == pd.Timestamp("2024-04-30") and read[0]["2025-03-31"] == 12_000.0 and read[0]["2025-04-30"] == 101_250.0
          and read[0].index[-1] == pd.Timestamp("2026-03-31"), len(read[0]))
    check("... a month to come, 0, no figure; the year before's left out where not whole", list(read[1].items()) == [
        (pd.Timestamp("2026-04-30"), 201_000.0), (pd.Timestamp("2026-05-31"), 202_000.0), (pd.Timestamp("2026-06-30"), 203_000.0)], read[1].to_list())
    for wrong, why in ((statement("sum", 2025, [1.0, 2.0], [], whole=9.0), "a year to date its months don't add up to"), (statement("gap", 2025, [1.0, 0.0, 3.0], []), "a month missing between two others")):
        try:
            add_south_african_interest.statement_months(wrong)
            refused = False
        except ValueError:
            refused = True
        check(f"... {why} refused", refused)
    kept = baked.DATA_FOLDER
    try:
        baked.DATA_FOLDER = folder / "data"
        baked.forget_read_files()
        add_south_african_interest.add([(first, "https://example.test/first.xlsx")])
        whole = add_south_african_interest.add([(second, "https://example.test/second.xlsx")])
        text = baked.data_file(za_data.ZA_TREASURY_SOURCE, za_data.ZA_TREASURY_INTEREST).read_text(encoding="utf-8")
        check("... a later statement added to the file: both named with their months, the Treasury named", len(whole) == 27 and "National Treasury, Republic of South Africa" in text
              and "https://example.test/first.xlsx, 2024-04 to 2026-03" in text and "https://example.test/second.xlsx, 2026-04 to 2026-06" in text, len(whole))
        try:
            add_south_african_interest.add([(statement("late", 2027, [1.0], [2.0]), "https://example.test/late.xlsx")])
            refused = False
        except ValueError:
            refused = True
        check("... one that would leave a gap refused", refused)
    finally:
        baked.DATA_FOLDER = kept
        baked.forget_read_files()
    with contextlib.redirect_stdout(io.StringIO()), baked.chart_ending(pd.Timestamp("2010-01-01")):  # the IMF's bake alone, nothing asked
        imf, treasury = za_data.interest_months()
    check("South Africa's interest by the month: the IMF's to its last, then the National Treasury's, no month missing",
          imf.index[-1] < treasury.index[0] == za_data.ZA_TREASURY_FROM and len(pd.concat([imf, treasury]).asfreq("ME").dropna()) == len(imf) + len(treasury),
          f"{imf.index[-1]:%Y-%m}, {treasury.index[0]:%Y-%m} to {treasury.index[-1]:%Y-%m}")


class _ReserveBank:
    """The Reserve Bank of India's pages, made up in its layout: every one the bake asks for, by address."""

    MONTHS = "Apr. May Jun. Jul. Aug. Sep. Oct. Nov. Dec. Jan. Feb. Mar.".split()

    def __init__(self) -> None:
        self.asked: list[str] = []
        self.edition = 2025  # the Handbook's, by the year it begins in: 2025-26
        self.odd_cell: str | None = None  # put in place of one cell of the states' table
        self.refuses_from: int | None = None  # its place among the requests

    @staticmethod
    def yield_of(years: int, month: pd.Timestamp) -> float:
        return round(4 + years / 10 + month.month / 100 + (month.year - 1990) / 1000, 4)

    @staticmethod
    def call_of(month: pd.Timestamp) -> float:
        return round(3 + month.month / 100 + (month.year - 2000) / 100, 2)

    @staticmethod
    def amount_of(column: int, begins: int) -> int:
        return (begins - 1980) * 1000 + column

    @staticmethod
    def page(rows: list[list[object]]) -> bytes:
        cells = "".join("<tr>" + "".join(f"<td align='right'>{cell}</td>" for cell in row) + "</tr>" for row in rows)
        return f"<html><body><table>{cells}</table><a href='x'>Top</a></body></html>".encode()

    def year_months(self, begins: int) -> list[pd.Timestamp]:
        return list(pd.date_range(f"{begins}-04-01", periods=12, freq="MS"))

    def yields(self, first: int, last: int, through: str) -> bytes:
        rows: list[list[object]] = [["Table 178 : Month-End Yield of SGL Transactions in Government Dated Securities for Various Maturities"],
                                    ["Term to maturity (in years)", *self.MONTHS], list(range(1, 14))]
        for begins in range(first, last + 1):
            rows.append([f"{begins}-{(begins + 1) % 100:02d}", *[""] * 12])
            rows += [[years, *(f"{self.yield_of(years, month):.4f}" if month <= pd.Timestamp(through) else "-" for month in self.year_months(begins))]
                     for years in range(1, 31)]
        return self.page(rows)

    def yields_text(self, first: int, last: int) -> bytes:
        lines = ["TABLE 183: YIELD OF SGL TRANSACTIONS IN GOVERNMENT DATED SECURITIES FOR VARIOUS MATURITIES", "1 2 3 4 5 6 7 8 9 10 11 12 13"]
        for begins in range(first, last + 1):
            lines.append(f"{begins}-{(begins + 1) % 100:02d}")
            lines += [" ".join([str(years), *(f"{self.yield_of(years, month):.4f}" for month in self.year_months(begins))]) for years in range(1, 31)]
        lines += [f"{last + 1}-{(last + 2) % 100:02d}", "1 5.6816 5.7742 5.7629"]  # the last year's first months, unnamed
        return b"%PDF" + "\n".join(lines).encode()

    def calls(self, first: int, last: int, through: str) -> bytes:
        rows: list[list[object]] = [["Table 174 : Weighted Average Call Money Rates"], ["Year", *self.MONTHS, "Annual"], list(range(1, 15))]
        for begins in range(first, last + 1):
            months = self.year_months(begins)
            rows.append([f"{begins}-{(begins + 1) % 100:02d}", *[""] * 13])
            rows += [["High", *["9.99"] * 13], ["Low", *["0.10"] * 13],
                     ["Average", *(f"{self.call_of(month):.2f}" if month <= pd.Timestamp(through) else "-" for month in months), "5.00"]]
        return self.page(rows)

    def yearly(self, title: str, first: int, budget: int) -> bytes:
        width, header, _columns = rbi_data._YEARLY[title]
        lead = [] if header[0].startswith("Year") else [["Year", "Revenue Expenditure", "of which"]]
        rows: list[list[object]] = [[f"Table 99 : {title}"], ["(\u20b9 Crore)"], *lead, list(header), list(range(1, width + 1))]
        for begins in range(first, budget + 1):
            rows.append([f"{begins}-{(begins + 1) % 100:02d}", *(self.amount_of(column, begins) for column in range(1, width))])
        if self.odd_cell is not None and title == rbi_data.STATES_TITLE:
            rows[-2][10] = self.odd_cell
        rows.append([f"Notes : 1. Data for {budget - 1}-{budget % 100:02d} are Revised Estimates and data for {budget}-{(budget + 1) % 100:02d} are Budget Estimates."])
        return self.page(rows)

    def get(self, url: str) -> bytes:
        self.asked.append(url)
        if self.refuses_from is not None and len(self.asked) >= self.refuses_from:
            raise http.SourceRefused("the Reserve Bank of India refused the request (418)")
        year = self.edition
        tables = {"yields": (900, rbi_data.YIELDS_TITLE), "calls": (901, rbi_data.CALL_TITLE), "general": (902, rbi_data.GENERAL_TITLE),
                  "debt": (903, rbi_data.LIABILITIES_TITLE), "centre": (904, rbi_data.CENTRE_TITLE), "states": (905, rbi_data.STATES_TITLE)}
        through = f"{year + 1}-06-01"
        by_url: dict[str, Callable[[], bytes]] = {
            rbi_data.HANDBOOK_LIST: lambda: (
                f"<td>Handbook of Statistics on the Indian Economy, {year}-{(year + 1) % 100:02d}</td>" + "".join(
                    f"<a class='link2' href=PublicationsView.aspx?id={page}>Table {page} : {title}</a>" for page, title in tables.values())).encode(),
            rbi_data.TABLE_PAGE.format(id=900): lambda: self.yields(year - 2, year + 1, through),
            rbi_data.TABLE_PAGE.format(id=901): lambda: self.calls(year - 5, year + 1, through),
            rbi_data.TABLE_PAGE.format(id=902): lambda: self.yearly(rbi_data.GENERAL_TITLE, 1996, year),
            rbi_data.TABLE_PAGE.format(id=903): lambda: self.yearly(rbi_data.LIABILITIES_TITLE, 1998, year),
            rbi_data.TABLE_PAGE.format(id=904): lambda: self.yearly(rbi_data.CENTRE_TITLE, 1987, year + 1),
            rbi_data.TABLE_PAGE.format(id=905): lambda: self.yearly(rbi_data.STATES_TITLE, 1987, year),
            rbi_data.OLDER_PAGES[0].address: lambda: self.yields(2021, 2024, "2024-08-01"),
            rbi_data.OLDER_PAGES[1].address: lambda: self.yields(2018, 2021, "2021-07-01"),
            rbi_data.OLDER_PAGES[2].address: lambda: self.yields(2015, 2018, "2018-07-01"),
            rbi_data.OLDER_PAGES[3].address: lambda: self.yields(2013, 2016, "2016-07-01"),
            rbi_data.OLDER_PAGES[4].address: lambda: self.yields_text(2008, 2010),
            rbi_data.OLDER_PAGES[5].address: lambda: self.yields_text(1996, 2004),
            rbi_data.OLDER_PAGES[6].address: lambda: self.calls(2014, 2020, "2020-07-01"),
            rbi_data.OLDER_PAGES[7].address: lambda: self.calls(2010, 2016, "2016-08-01"),
            rbi_data.SUPPLEMENT_PAGE.format(day=pd.Timestamp("2026-12-18")): lambda: b"<a href=WSSView.aspx?Id=77>Ratios and Rates</a><a href=WSSView.aspx?Id=78>Commercial Paper</a>",
            rbi_data.SUPPLEMENT_TABLE_PAGE.format(id=77): lambda: self.page([
                ["Item/Week Ended", "2025", "2026"], ["Dec. 12", "Nov. 13", "Nov. 20", "Nov. 27", "Dec. 4", "Dec. 11"], list(range(1, 7)),
                ["Rates", *[""] * 6], ["Policy Repo Rate", "5.25", "5.50", "5.50", "5.50", "6.00", "6.00"], ["Bank Rate", *["6.25"] * 6]]),
            rbi_data.LENDING_LIST: lambda: "".join(f"<a class='link2' href=BS_PressReleaseDisplay.aspx?prid={page}>{rbi_data.LENDING_TITLE} \u2013 {month} 2026</a>"
                                                   for page, month in ((51, "October"), (52, "November"))).encode(),
            rbi_data.RELEASE_PAGE.format(id=52): lambda: f'<a href="{config.RBI_DOCUMENTS_URL}rdocs/content/docs/LENDING.xlsx" target="_blank">rates</a>'.encode(),
            config.RBI_DOCUMENTS_URL + "rdocs/content/docs/LENDING.xlsx": self.workbook,
        }
        return by_url[url]()

    @staticmethod
    def workbook() -> bytes:
        from openpyxl import Workbook

        book, content = Workbook(), io.BytesIO()
        sheet = book.active
        sheet.title = "Sector-wise Fresh WALR"
        for row in ([None, "Table 9"], [None, "(Fresh Rupee Loans Sanctioned)"], [None, "Month", "Vehicle", "Housing"]):
            sheet.append(row)
        for month in pd.date_range("2020-04-01", "2026-10-01", freq="MS"):
            sheet.append([None, (month + pd.offsets.MonthEnd(0)).to_pydatetime(), 9.5, 7 + month.month / 100])
        sheet.append([None, "Data are provisional."])
        book.save(content)
        return content.getvalue()


def check_rbi(folder: Path) -> None:
    today, bank, waits = pd.Timestamp("2026-12-24"), _ReserveBank(), []  # a Thursday
    clock = [0.0]

    def run(on: pd.Timestamp = today) -> tuple[list[bake.SeriesBake], list[str], str]:
        """One run of the bake on made-up pages, its clock moved by its own waits alone: its results, what it asked, what it said."""
        bank.asked.clear()
        baked.forget_read_files()
        said = io.StringIO()
        ask = rbi_data.Asker(get=bank.get, pause=lambda seconds: (waits.append(seconds), clock.__setitem__(0, clock[0] + seconds)))
        with contextlib.redirect_stdout(said):
            made = bake.bake_rbi_history(ask=ask, today=on)
        baked.forget_read_files()
        return made, list(bank.asked), said.getvalue()

    def files() -> dict[str, str]:
        return {path.name: path.read_text(encoding="utf-8") for path in sorted((folder / "rbi_made_up" / "rbi").glob("*.csv"))}

    kept = baked.DATA_FOLDER, rbi_data.pdf_text
    try:
        baked.DATA_FOLDER = folder / "rbi_made_up"
        rbi_data.pdf_text = lambda content: content.removeprefix(b"%PDF").decode()
        bake_asker.time = type("Clock", (), {"monotonic": staticmethod(lambda: clock[0]), "sleep": staticmethod(lambda _seconds: None)})
        runs = []
        while not runs or runs[-1][1]:
            runs.append(run())
        counts = [len(asked) for _made, asked, _said in runs]
        check("the Reserve Bank of India's first bake: six requests a run at most, the rest left for the next, then nothing due",
              counts == [6, 6, 6, 3, 0] and all("left for the next run" in said for _made, _asked, said in runs[:3]) and "nothing due" in runs[-1][2]
              and all(result.written for made, _asked, _said in runs for result in made), counts)
        check("... eight seconds between two requests", len(waits) == sum(counts) - 4 and min(waits) >= bake_asker.SPACING_SECONDS == 8, (len(waits), min(waits)))
        asked = [url for _made, run_asked, _said in runs for url in run_asked]
        check("... each page once, but the Handbook's list", sorted(url for url in asked if asked.count(url) > 1) == [rbi_data.HANDBOOK_LIST] * 2, len(asked))
        read = {code: baked.read_series("rbi", code) for code in in_data.RBI_SERIES_READ}
        months = pd.DatetimeIndex([*pd.date_range("1996-04-01", "2005-03-01", freq="MS"), *pd.date_range("2008-04-01", "2011-03-01", freq="MS"),
                                   *pd.date_range("2013-04-01", "2026-06-01", freq="MS")])
        wrong = {code: None if series is None else len(series) for column, code in in_data.RBI_YIELD_SERIES.items()
                 if (series := read[code]) is None or not series.index.equals(months)
                 or list(series) != [bank.yield_of(int(column.split("-")[0]), month) for month in months]}
        check("... each term's yield every month the pages give, by month and maturity, a last year's unnamed months left out", not wrong, wrong)
        call = read[in_data.RBI_CALL_RATE]
        check("... the call rate: the rows Average alone", list(call.index) == list(pd.date_range("2010-04-01", "2026-06-01", freq="MS"))
              and list(call) == [bank.call_of(month) for month in call.index], len(call))
        places = {in_data.RBI_INTEREST_SERIES["total"]: (4, 1996, 2024), in_data.RBI_INTEREST_SERIES["f"]: (3, 1987, 2025), in_data.RBI_INTEREST_SERIES["p"]: (10, 1987, 2024),
                  in_data.RBI_DEBT_SERIES["f"]: (3, 1998, 2024), in_data.RBI_DEBT_SERIES["p"]: (4, 1998, 2024)}
        wrong = {code: (len(read[code]), str(read[code].index[-1].date())) for code, (column, first, last) in places.items()
                 if list(read[code].index) != [pd.Timestamp(begins + 1, 3, 31) for begins in range(first, last + 1)]
                 or list(read[code]) != [bank.amount_of(column, begins) * 1e7 for begins in range(first, last + 1)]}
        check("... the yearly tables: each its own column, crore as rupees, a fiscal year at 31 March, the budget's estimate left out", not wrong, wrong)
        repo, housing = read[in_data.RBI_REPO_RATE], read[in_data.RBI_HOUSING_LOANS]
        check("... the repo rate at each of the last five weeks' ends, not the year before's", list(repo) == [5.5, 5.5, 5.5, 6.0, 6.0]
              and list(repo.index) == list(pd.date_range("2026-11-13", "2026-12-11", freq="7D")), repo.to_dict())
        check("... the housing loans' column, a month at its first day", list(housing.index) == list(pd.date_range("2020-04-01", "2026-10-01", freq="MS"))
              and list(housing) == [7 + month.month / 100 for month in housing.index], len(housing))
        before = files()
        check("... every file names the Bank as its source, and the Handbook's edition", all("# Source: Reserve Bank of India, " in text for text in before.values())
              and sum("# Edition: 2025-26" in text for text in before.values()) == 14 and len(before) == len(in_data.RBI_SERIES_READ), len(before))

        bank.edition = 2026
        quiet = {str(day.date()): run(day)[1] for day in (pd.Timestamp("2027-06-28"), pd.Timestamp("2027-07-06"))}  # a Monday in June, a Tuesday in July
        check("a new edition: its list not asked for before July, nor but on a Monday", not any(rbi_data.HANDBOOK_LIST in asked for asked in quiet.values()), quiet)
        bank.refuses_from = 1
        made, asked, said = run(pd.Timestamp("2027-07-05"))
        check("a refusal ends the run: one request, every file as it was",
              len(asked) == 1 and "Nothing more is asked of it in this run" in said and files() == before, (len(asked), said))
        check("... and is seen: the series asked for fails, which marks the daily job's run failed, saying what to do",
              [(result.code, result.written, result.error) for result in made] == [
                  (in_data.RBI_REPO_RATE, False, "the Reserve Bank of India refused the request (418): taken as no; take 'rbi' out of tools/rebake.py's LIVE_BAKES")],
              [(result.code, result.error) for result in made])
        bank.refuses_from, bank.odd_cell = None, "12 345 p"
        held = {code: baked.read_series("rbi", code) for code in (in_data.RBI_REPO_RATE, in_data.RBI_HOUSING_LOANS)}
        for code, last in ((in_data.RBI_REPO_RATE, "2027-06-25"), (in_data.RBI_HOUSING_LOANS, "2027-05-01")):  # up to date, so that the Handbook alone is due
            longer = pd.concat([held[code], pd.Series([6.0], index=pd.DatetimeIndex([last]))]).rename(code)
            baked.write_series(baked.data_file("rbi", code), longer, "made up")
        first, second = run(pd.Timestamp("2027-07-05")), run(pd.Timestamp("2027-07-06"))
        newer = baked.read_series("rbi", in_data.RBI_YIELD_SERIES["10-Year"])
        check("... asked for on a Monday from July on, its list and five tables, the sixth the day after", [len(first[1]), len(second[1])] == [6, 2]
              and newer.index[-1] == pd.Timestamp("2027-06-01") and newer.index[0] == months[0], [len(first[1]), len(second[1])])
        states = in_data.RBI_INTEREST_SERIES["p"]
        failed = {result.code: result.error for result in second[0] if result.error}
        check("a cell that is not a figure: its table fails, alone, its file left as it was", list(failed) == [states] and "12 345 p" in failed[states]
              and files()[f"{states}.csv"] == before[f"{states}.csv"], failed)
    finally:
        baked.DATA_FOLDER, rbi_data.pdf_text = kept
        bake_asker.time = time
        baked.forget_read_files()

    # Asked as it is: one request, a refusal known by its status; the Bank's site itself is not asked by any check.
    class Session:
        def __init__(self, status: int) -> None:
            self.status, self.asked = status, 0

        def get(self, _url: str, timeout: int) -> requests.Response:
            self.asked += 1
            answer = requests.Response()
            answer.status_code = self.status
            return answer

    session, outcomes = http.RBI_SESSION, {}
    try:
        for status in (418, 403, 503):
            http.RBI_SESSION = Session(status)
            with contextlib.redirect_stdout(io.StringIO()):
                try:
                    http.rbi_get("https://www.rbi.org.in.invalid/")
                except Exception as exc:
                    outcomes[status] = (type(exc).__name__, http.RBI_SESSION.asked)
    finally:
        http.RBI_SESSION = session
    check("http.rbi_get: asked once whatever it answers; 418 and 403 a refusal, 503 a failure",
          outcomes == {418: ("SourceRefused", 1), 403: ("SourceRefused", 1), 503: ("HTTPError", 1)}, outcomes)


class _ChinasMinistry:
    """China's Ministry of Finance's pages, made up in its layout: the curve's workbook, the lists, the releases, the notes, 2017's tables."""

    ACCOUNTS = "http://yss.mof.gov.cn/2026zyjs/"
    UNIT_CUT = pd.Timestamp("2026-03-31")  # the release whose total is "亿" alone, as in the ministry's own by its reprint

    def __init__(self) -> None:
        self.asked: list[str] = []
        self.refuses_from: int | None = None
        self.odd_yield = self.odd_sum = False
        self.silent: set[str] = set()  # the addresses that answer 502
        self.listed = {pd.Timestamp("2026-12-31"): "202701/t20270126_1.htm"}  # the releases newer than those known

    @staticmethod
    def yield_of(term: int, day: pd.Timestamp) -> float:
        return round(1 + term / 5 + day.month / 100 + (day.year - 2006) / 10, 2)

    @staticmethod
    def debt_of(quarter: pd.Timestamp) -> tuple[int, int]:
        """General and special debt at a quarter's end, 10^8 yuan."""
        return 100_000 + 10 * (quarter.year - 2016) + quarter.month, 200_000 + 100 * (quarter.year - 2016) + quarter.month

    def curve(self, first: pd.Timestamp, last: pd.Timestamp) -> bytes:
        from openpyxl import Workbook

        book, content = Workbook(), io.BytesIO()
        sheet = book.active
        sheet.append(list(mofcn_data._CURVE_HEADER))
        for day in pd.bdate_range(first, last)[::-1]:
            sheet.append([f"{day:%Y-%m-%d}", *(f"{self.yield_of(term, day):.2f}" for term in range(9))])
        if self.odd_yield:
            sheet.cell(row=2, column=5).value = "--"
        book.save(content)
        return content.getvalue()

    def release(self, quarter: pd.Timestamp) -> bytes:
        general, special = self.debt_of(quarter)
        month = "" if quarter.month == 12 else f"{quarter.month}月"
        unit = "亿" if quarter == self.UNIT_CUT else "亿元"
        # Its figures cut by spaces and tags, as the ministry's are, and a note's mark in it.
        return (f"<html><script>var x='截至';</script><p>截至{quarter.year}年{month}末，全国地方政府债务余额<b>{general + special + 9 * self.odd_sum} </b>{unit}[①]。"
                f"其中，一般债务{str(general)[:3]} {str(general)[3:]}亿元，专项债务{special}亿元；政府债务</p></html>").encode()

    @staticmethod
    def note(year: int) -> bytes:
        return f"<h2>关于{year}年地方政府专项债务余额决算的说明</h2><p>专项债务还本额9亿元，付息支出{year - 1000}.25亿元。</p>".encode()

    @staticmethod
    def table(kind: str) -> bytes:
        rows = [(f"一、2016年末地方政府{kind}债务余额实际数", "", "1000.50"), (f"二、2017年末地方政府{kind}债务余额限额", "5000.00", ""),
                (f"三、2017年地方政府{kind}债务发行额", "", "300.25"), (f"四、2017年地方政府{kind}债务还本额", "", "100.00"),
                (f"五、2017年末地方政府{kind}债务余额实际数", "", "1200.75")]
        return ("<table>" + "".join("<tr>" + "".join(f"<td><span>{cell}</span></td>" for cell in row) + "</tr>" for row in rows) + "</table>").encode()

    def get(self, url: str) -> bytes:
        self.asked.append(url)
        if self.refuses_from is not None and len(self.asked) >= self.refuses_from:
            raise http.SourceRefused("China's Ministry of Finance refused the request (403)")
        if url in self.silent:
            raise requests.HTTPError("502 Server Error: Bad Gateway")
        if "yield.chinabond.com.cn" in url:
            first, last = (pd.Timestamp(day) for day in re.findall(r"\d{4}-\d\d-\d\d", url)[:2])
            assert (last - first).days < 365, url
            return self.curve(first, last)
        by_url: dict[str, Callable[[], bytes]] = {
            config.MOFCN_RELEASES_URL: lambda: "".join(
                f'<a href="./{address}">{quarter.year}年{"" if quarter.month == 12 else f"{quarter.month}月"}地方政府债券发行和债务余额情况</a><a href="./x.htm">地方政府债券信息</a>'
                for quarter, address in self.listed.items()).encode(),
            config.MOFCN_BUDGET_URL: lambda: f'<a href="{self.ACCOUNTS}">2026年全国财政决算</a>'.encode(),
            self.ACCOUNTS: lambda: '<a href="./202707/n.htm">关于2026年地方政府专项债务余额决算的说明</a>'.encode(),
            self.ACCOUNTS + "202707/n.htm": lambda: self.note(2026),
            **{address: partial(self.table, kind) for kind, address in mofcn_data.YEAR_END_2016_TABLES.items()},
            **{address: partial(self.note, year) for year, address in mofcn_data.OLDER_NOTES.items()},
            **{address: partial(self.release, quarter) for quarter, address in mofcn_data.OLDER_RELEASES.items()},
            **{config.MOFCN_RELEASES_URL + address: partial(self.release, quarter) for quarter, address in self.listed.items()},
        }
        return by_url[url]()


class _Alberta:
    """The Government of Alberta's site made up: its pages in their own form, and as its PDFs the lines they hold, each month's figures there from the day given."""

    def __init__(self) -> None:
        self.asked: list[str] = []
        self.oil_to, self.gas_to = pd.Timestamp("2026-11-01"), pd.Timestamp("2026-10-01")
        self.instead: dict[str, object] = {}  # an address's end -> the bytes, or the error, answered in its place

    @staticmethod
    def page(titles: dict[str, str]) -> bytes:
        return "".join(f'<h3>\r\n <a class="heading" href="https://open.alberta.ca/dataset/1/download/{name}.pdf" title="{title}"><i></i> {title} </a></h3>' for title, name in titles.items()).encode()

    @staticmethod
    def oil(month: pd.Timestamp) -> float:
        return round(40 + month.year % 10 + month.month / 100, 2)

    @staticmethod
    def gas(month: pd.Timestamp) -> float:
        return round(2 + month.year % 10 / 10 + month.month / 1000, 3)

    def calculation(self, month: pd.Timestamp) -> bytes:
        before = (self.gas(month) - 0.275) * 0.981
        return "\n".join([f"Mo nthly Reference Price Calculations - {month:%B %Y}", "Gas a nd In-Stream Component Reference Prices", f"Gas Reference Price ${before:.2f} /GJ", "Breakdown:",
                          f"Nova Inventory Transfer Purchase Price-Alberta Market Price from NGX ${self.gas(month):.3f} /GJ", "Intra-Alberta Transportation Deduction (IATD) $0.275 /GJ",
                          f"Price Before Pipeline Factor ${self.gas(month) - 0.275:.3f} /GJ", "Pipeline Fuel/Loss Factor 0.981", f"Price Before Amendments ${before:.3f} /GJ", f"Reference Price ${before:.2f} /GJ"]).encode()

    def older(self, month: pd.Timestamp) -> bytes:
        """A calculation of 1994 to 2010: the average price, what is taken off it and the fuel factor; the site's own form of the year, 0.300 taken off in all and a factor of 0.985."""
        average = self.gas(month)
        return "\n".join(["Monthly Reference Price Calculations", f"{month:%B %Y}", f"Natural Gas Reference Price: {month:%B %Y}", f"Weighted Average Price of Alberta Gas: {average:.3f} $/GJ", "Deductions:",
                          "Intra\u2010Alberta Transportation: 0.285 $/GJ", "Marketing Allowance: 0.015 $/GJ", f"Price before Pipeline Factor: {average - 0.3:.3f} $/GJ", "Pipeline Fuel/Loss Factor: .985"]).encode()

    def components(self, year: int) -> bytes:
        months = pd.date_range(f"{year}-01-01", min(pd.Timestamp(f"{year}-12-01"), self.oil_to), freq="MS")
        return "\n".join(["Bitumen Valuation Methodology (BVM) Components", "WCS WCS Dilbit WCS Bitumen Condensate", "Production Settlement Volume Synbit WCS Blend", f"{year} ($CDN/$US) ($US/bbl) ($US/bbl) (Kg/m3@15oC)",
                          *(f"{month:%b} 1.37780 {self.oil(month):.2f} 1.00 2.03 921.1 522.51 753.4" + (" 195.03" if year > 2012 else "") for month in months), f"{year} ($CDN/tonne) Threshold", "Jan 24.45 40.00% 0.00000"]).encode()

    def get(self, url: str) -> bytes:
        self.asked.append(url)
        for ending, answer in self.instead.items():
            if url.endswith(ending):
                if isinstance(answer, Exception):
                    raise answer
                return answer
        if url.endswith("table=OilPrices"):
            months = pd.date_range("1986-01-01", "2026-10-01", freq="MS")
            return json.dumps([{"Date": f"{month:%Y-%m-%d}T00:00:00", "Type ": kind, "Unit": "$US/bbl", "Value": None if kind == "WCS" and month.year < 2005 else self.oil(month)} for month in months for kind in ("WCS", "WTI")]).encode()
        if url.endswith("table=NaturalGasPrices"):
            return json.dumps([{"Date": f"{month:%Y-%m-%d}T00:00:00", "Type ": "NatGas", "Unit": "$CDN/GJ", "Value": 1.5 if month.year < 1994 else round((self.gas(month) - 0.3) * 0.985, 2)}
                               for month in pd.date_range("1988-01-01", "2026-10-01", freq="MS")]).encode()
        if url.endswith("/bvm-components"):
            return self.page({f"BVM components : {year}": f"bvm-{year}" for year in range(2026, 2008, -1)})
        if (year := re.search(r"/monthly-reference-price-calculations-(\d{4})$", url)) is not None:
            return self.page({f"{month:%B %Y}": f"rp-{month:%Y-%m}" for month in pd.date_range(f"{year[1]}-01-01", min(pd.Timestamp(f"{year[1]}-12-01"), self.gas_to), freq="MS")})
        if (year := re.search(r"/bvm-(\d{4})\.pdf$", url)) is not None:
            return self.components(int(year[1]))
        month = pd.Timestamp(re.search(r"/rp-(\d{4}-\d\d)\.pdf$", url)[1])
        return self.calculation(month) if month.year > 2010 else self.older(month)


def check_alberta(folder: Path) -> None:
    """56.10: Alberta's oil and gas prices, read and baked from made-up pages and files in their own forms: asked only once a month can be out, a fault told from a month not out yet."""
    site, waits, clock = _Alberta(), [], [0.0]

    def raised(run) -> str:
        try:
            run()
        except Exception as exc:
            return str(exc)
        return ""

    def run(on: str) -> tuple[dict[str, bake.SeriesBake], int, str]:
        """One run of the bake on ``on``, its clock moved by its own waits alone: its results, how many requests it made, what it said."""
        site.asked.clear()
        baked.forget_read_files()
        said = io.StringIO()
        ask = alberta_data.Asker(get=site.get, requests_a_run=alberta_data.HISTORY_REQUESTS, pause=lambda seconds: (waits.append(seconds), clock.__setitem__(0, clock[0] + seconds)))
        with contextlib.redirect_stdout(said):
            made = {result.code: result for result in bake.bake_alberta_history(ask=ask, today=pd.Timestamp(on))}
        baked.forget_read_files()
        return made, len(site.asked), said.getvalue()

    def held(code: str) -> pd.Series:
        baked.forget_read_files()
        return baked.read_series("alberta", code)

    kept = baked.DATA_FOLDER, alberta_data.pdf_lines
    try:
        baked.DATA_FOLDER = folder / "alberta_made_up"
        alberta_data.pdf_lines = lambda content: content.decode().splitlines()
        bake_asker.time = type("Clock", (), {"monotonic": staticmethod(lambda: clock[0]), "sleep": staticmethod(lambda _seconds: None)})
        made, asked, said = run("2027-01-02")
        check("Alberta's first bake: the dashboard's two tables, the yearly files of oil from 2009, and a file a month of gas, 181 before 2011 on 16 pages and 190 from 2011, eleven seconds between two requests",
              (asked, set(waits)) == (2 + 1 + 18 + 16 + 181 + 16 + 190, {11.0}) and not any(each.error for each in made.values()), (asked, set(waits), {code: each.error for code, each in made.items()}))
        spans = {code: (f"{held(code).index[0]:%Y-%m}", f"{held(code).index[-1]:%Y-%m}", len(held(code))) for code in commodities.ALBERTA_SERIES_READ}
        check("... each from its first month to its last, none missing", spans == {"WCS": ("2005-01", "2026-11", 263), "AECO": ("2011-01", "2026-10", 190), "MKT": ("1988-01", "1993-12", 72),
                                                                             "AVG": ("1994-01", "2010-12", 181), "AVGW": ("1995-01", "2010-09", 23)}, spans)
        check("... every figure as its file has it", all(price == site.oil(month) for month, price in held("WCS").items()) and all(price == (alberta_data.READ_BY_EYE[month]["market price"] if month in alberta_data.READ_BY_EYE else site.gas(month)) for month, price in held("AECO").items()) and set(held("MKT")) == {1.5}
              and all(price == site.gas(month) for month, price in held("AVG").items()))
        check("the months without a calculation worked out from the reference price, to its rounding, in a file apart that says so, none asked for and none among the published ones", bool(((held("AVGW") - pd.Series({month: site.gas(month) for month in held("AVGW").index})).abs() < 0.0062).all())
              and not set(held("AVGW").index) & set(held("AVG").index) and (baked.DATA_FOLDER / "alberta" / "AVGW.csv").read_text(encoding="utf-8").startswith("# WORKED OUT by ratesplot, no published figure"))
        check("nothing asked before a month can be out", [run(day)[1] for day in ("2027-01-02", "2027-01-14")] == [0, 0] and "nothing due" in run("2027-01-14")[2])
        made, asked, said = run("2027-01-18")
        check("on the days it can be, its page and its file asked; not there yet, no failure and nothing written", (made, asked) == ({}, 3) and "nothing for 2026-12 yet" in said and "nothing for 2026-11 yet" in said, (list(made), asked, said))
        site.oil_to, site.gas_to = pd.Timestamp("2026-12-01"), pd.Timestamp("2026-11-01")
        made, asked, _said = run("2027-01-20")
        check("... and once there, added", asked == 4 and (held("WCS").index[-1], held("AECO").index[-1]) == (pd.Timestamp("2026-12-01"), pd.Timestamp("2026-11-01")) and held("AECO").iloc[-1] == site.gas(pd.Timestamp("2026-11-01"))
              and not any(each.error for each in made.values()), asked)
        before = {code: held(code) for code in commodities.ALBERTA_SERIES_READ}
        made, _asked, said = run("2027-03-12")
        check("a month three weeks overdue a fault, its file as it was", "due 2027-02-18: has the page changed" in (made["WCS"].error or "") and "AECO" in made and held("WCS").equals(before["WCS"]), {code: each.error for code, each in made.items()})
        site.gas_to = pd.Timestamp("2026-12-01")
        gone = requests.HTTPError("404", response=type("Answer", (), {"status_code": 404})())
        site.instead = {"calculations-2027": gone, "bvm-components": site.page({f"BVM components : {year}": f"bvm-{year}" for year in range(2026, 2008, -1)})}
        made, _asked, said = run("2027-02-20")
        check("a new year's page not there yet, no fault", made["AECO"].error is None and held("AECO").index[-1] == pd.Timestamp("2026-12-01") and "Alberta's page of the yearly files has nothing for 2027-01 yet" in said, said)
        _made, _asked, said = run("2027-03-20")
        check("... nor for the gas", "no page of 2027's gas prices, has nothing for 2027-01 yet" in said, said)
        site.instead = {"bvm-components": b"<html>Moved</html>", "calculations-2027": http.SourceRefused("the Government of Alberta refused the request (403)")}
        made, asked, said = run("2027-03-20")
        check("a page that lists no file, and a refusal, each a fault of its own", "lists no PDF" in made["WCS"].error and "taken as no; take 'alberta' out" in made["AECO"].error, {code: each.error for code, each in made.items()})
    finally:
        baked.DATA_FOLDER, alberta_data.pdf_lines = kept
        bake_asker.time = time
        baked.forget_read_files()

    month = pd.Timestamp("2025-09-01")
    lines = site.calculation(month).decode().splitlines()
    parse = alberta_data.parse_calculation
    check("a calculation's price, below zero too", parse(lines, month) == (2.509, 2.19) and alberta_data._amount("-$0.120") == alberta_data._amount("($0.120)") == alberta_data._amount("$-0.120") == -0.12)
    wrong = [line.replace("$2.509", "$5.209") for line in lines]
    check("one that doesn't add up refused, another month's, and one without its price", "doesn't add up: (5.209 - 0.275) x 0.981" in raised(lambda: parse(wrong, month)) and "is not October 2025's" in raised(lambda: parse(lines, pd.Timestamp("2025-10-01")))
          and "has no market price" in raised(lambda: parse([line for line in lines if "NGX" not in line], month)))
    check("one whose words are drawn as shapes: the figures read by eye, where they have been, else a fault that says so", parse(["Monthly Reference Price Calculations", "October 2021", "Page 1"], pd.Timestamp("2021-10-01")) == (4.298, 4.01)
          and "to be read by eye" in raised(lambda: parse(["Monthly Reference Price Calculations", "September 2025", "Page 1"], month)))
    oil = site.components(2024).decode().splitlines()
    check("a year's file of oil, the first table alone; another year's refused, and a table without the price", len(alberta_data.parse_components(oil, 2024)) == 12 and "file of 2023 has no table" in raised(lambda: alberta_data.parse_components(oil, 2023))
          and len(alberta_data.parse_components(site.components(2012).decode().splitlines(), 2012)) == 12 and "no table of WCS settlement prices" in raised(lambda: alberta_data.parse_components([line.replace("Settlement", "Posted") for line in oil], 2024)))
    blank = [line.replace(f" {site.oil(pd.Timestamp('2024-11-01')):.2f} ", " ") if line.startswith("Nov ") else line for line in oil]
    check("... and a row with its price blank, whose next figure is not taken for it", "a row of other than 8 figures" in raised(lambda: alberta_data.parse_components(blank, 2024)), raised(lambda: alberta_data.parse_components(blank, 2024)))
    table = json.loads(site.get("table=NaturalGasPrices"))
    check("the dashboard's table refused with a month gone, or in another unit", "lacks a month of MKT" in raised(lambda: alberta_data.parse_dashboard(json.dumps(table[1:]).encode(), "MKT"))
          and "in $US/GJ, not $CDN/GJ" in raised(lambda: alberta_data.parse_dashboard(json.dumps([row | {"Unit": "$US/GJ"} for row in table]).encode(), "MKT")))
    lines = site.older(pd.Timestamp("2001-11-01")).decode().splitlines()
    older = alberta_data.parse_older_calculation
    check("an older calculation's average price, what is taken off it and its factor; another month's file refused, as the link of 1996-11 opens 1997-11's, and one that doesn't add up", older(lines, pd.Timestamp("2001-11-01")) == (site.gas(pd.Timestamp("2001-11-01")), 0.3, 0.985)
          and "is not November 1996's" in raised(lambda: older(site.older(pd.Timestamp("1997-11-01")).decode().splitlines(), pd.Timestamp("1996-11-01")))
          and "doesn't add up" in raised(lambda: older([line.replace("0.285", "0.385") for line in lines], pd.Timestamp("2001-11-01"))))
    slipped = [row | {"Value": 6.96} if row["Date"].startswith("2007-10") else row for row in table]
    check("the reference price the months without a calculation are worked out from: the dashboard's slip of 2007-10 put right, while it gives it, and nothing else changed",
          alberta_data.reference_price(json.dumps(slipped).encode())["2007-10-01"] == 4.96 and alberta_data.reference_price(json.dumps(table).encode()).equals(alberta_data.parse_table(json.dumps(table).encode(), "MKT").loc["1994":]))
    each = alberta_data.OlderCalculation
    known = {pd.Timestamp("1994-12-01"): each(2.0, 0.20, 0.98), pd.Timestamp("1995-03-01"): each(2.0, 0.26, 0.99)}
    made = alberta_data.worked_out(known, pd.Series(1.5, index=pd.date_range("1994-12-01", "1995-03-01", freq="MS")))
    check("worked out between two published months: over the factor and with what is taken off, both on a straight line", made.index.equals(pd.date_range("1995-01-01", "1995-02-01", freq="MS")) and made.tolist() == [round(1.5 / (0.98 + 0.01 / 3) + 0.22, 3), round(1.5 / (0.98 + 0.02 / 3) + 0.24, 3)], made.to_dict())


def check_mofcn(folder: Path) -> None:
    """The bake of China's Ministry of Finance's figures, and the World Bank's debt, on made-up answers."""
    ministry, waits, clock = _ChinasMinistry(), [], [0.0]
    curve, debt, interest = tuple(cn_data.MOFCN_YIELD_SERIES.values()), cn_data.MOFCN_LOCAL_DEBT, cn_data.MOFCN_SPECIAL_INTEREST

    def run(when: str, *, whole: bool = False) -> tuple[list[bake.SeriesBake], list[str], str]:
        """One run of the bake at ``when`` (UTC) on made-up pages, its clock moved by its own waits alone."""
        ministry.asked.clear()
        baked.forget_read_files()
        said = io.StringIO()
        ask = mofcn_data.Asker(get=ministry.get, pause=lambda seconds: (waits.append(seconds), clock.__setitem__(0, clock[0] + seconds)),
                               requests_a_run=mofcn_data.HISTORY_REQUESTS if whole else bake_asker.REQUESTS_A_RUN)
        with contextlib.redirect_stdout(said):
            made = bake.bake_mofcn_history(ask=ask, now=pd.Timestamp(when, tz="UTC"))
        baked.forget_read_files()
        return made, list(ministry.asked), said.getvalue()

    def files() -> dict[str, str]:
        return {path.name: path.read_text(encoding="utf-8") for path in sorted((folder / "mofcn_made_up" / "mofcn").glob("*.csv"))}

    def errors(made: list[bake.SeriesBake]) -> dict[str, str]:
        return {result.code: result.error for result in made if result.error}

    kept = baked.DATA_FOLDER
    try:
        baked.DATA_FOLDER = folder / "mofcn_made_up"
        bake_asker.time = type("Clock", (), {"monotonic": staticmethod(lambda: clock[0]), "sleep": staticmethod(lambda _seconds: None)})
        made, asked, _said = run("2026-12-23 09:00", whole=True)  # a Wednesday, 17:00 in Beijing: the day before's the last
        check("China's ministry's curve, its first bake: whole, in requests of a year at most, eight seconds apart, nothing else asked for",
              len(asked) == 21 <= mofcn_data.HISTORY_REQUESTS and all("yield.chinabond.com.cn" in url for url in asked) and [result.code for result in made] == list(curve)
              and all(result.written for result in made) and len(waits) == 20 and min(waits) >= bake_asker.SPACING_SECONDS == 8, (len(asked), len(waits)))
        days = pd.bdate_range("2006-03-01", "2026-12-22")
        wrong = [code for term, code in enumerate(curve) if not (held := baked.read_series("mofcn", code)).index.equals(days)
                 or list(held) != [ministry.yield_of(term, day) for day in days]]
        check("... each term's yield on every day, by its own column", not wrong, wrong)
        made, asked, _said = run("2026-12-23 09:59")
        check("... not asked again before the day's curve is out (18:00 in Beijing); the older pages, six requests a run", len(asked) == 6
              and not any("chinabond" in url for url in asked) and {result.code for result in made} == {interest}, asked)
        _made, asked, _said = run("2026-12-23 10:00")
        check("... after it, one request, from two weeks before the bake's last day", "2026-12-08" in asked[0] and "2026-12-23" in asked[0] and len(asked) == 6
              and sum("chinabond" in url for url in asked) == 1 and baked.read_series("mofcn", curve[0]).index[-1] == pd.Timestamp("2026-12-23"), asked)

        slow = mofcn_data.OLDER_RELEASES[pd.Timestamp("2024-03-31")]
        ministry.silent = {slow}
        runs, all_asked = 0, []
        while runs < 12:
            made, asked, said = run("2026-12-23 11:00")
            runs, all_asked = runs + 1, all_asked + asked
            if errors(made) or asked == [slow]:
                break
        held = {code: baked.read_series("mofcn", code) for code in (debt, interest)}
        check("... the older releases, notes and tables each read once, over the runs it takes; one that does not answer left, no failure, asked again by the next",
              not errors(made) and asked == [slow] and "did not answer" in said and all(all_asked.count(url) == 1 for url in set(all_asked) - {slow})
              and len(held[debt]) == len(mofcn_data.OLDER_RELEASES) and len(held[interest]) == len(mofcn_data.OLDER_NOTES), (runs, len(held[debt]), len(held[interest])))
        ministry.silent = set()
        run("2026-12-23 11:00")
        held = {code: baked.read_series("mofcn", code) for code in (debt, interest)}
        check("... a release's balance, general and special debt together, 10^8 yuan as yuan; the end of 2016 the two tables' first lines",
              held[debt].to_dict() == {mofcn_data.YEAR_END_2016: 2001.0e8, **{quarter: float(sum(ministry.debt_of(quarter))) * 1e8 for quarter in mofcn_data.OLDER_RELEASES}}, len(held[debt]))
        check("... a year's interest on special debt", held[interest].to_dict() == {pd.Timestamp(year, 12, 31): (year - 1000 + 0.25) * 1e8 for year in mofcn_data.OLDER_NOTES}, held[interest].to_dict())
        before = files()
        check("... every file names the ministry as its source, in both languages", len(before) == len(cn_data.MOFCN_SERIES_READ)
              and all("# Source: Ministry of Finance of the People's Republic of China (中华人民共和国财政部)" in text for text in before.values()), len(before))

        def other_than_curve(when: str) -> list[str]:
            return [url for url in run(when)[1] if "chinabond" not in url]

        check("a new release: not looked for before three weeks after the quarter, nor but on a Monday", not other_than_curve("2027-01-18 03:00") and not other_than_curve("2027-01-26 03:00"))
        listed, ministry.listed = ministry.listed, {}
        made, asked, said = run("2027-01-25 03:00")
        check("... not in the ministry's list yet: said, no failure", asked == [config.MOFCN_RELEASES_URL] and not errors(made) and "2026-12 is not out" in said, (asked, said))
        ministry.listed = listed
        looked = other_than_curve("2027-02-01 03:00")
        check("... found in it by its title, on the next Monday", looked == [config.MOFCN_RELEASES_URL, config.MOFCN_RELEASES_URL + listed[pd.Timestamp("2026-12-31")]]
              and baked.read_series("mofcn", debt).index[-1] == pd.Timestamp("2026-12-31"), looked)
        ministry.listed = {}  # the next release never out here
        check("a year's note: not looked for before July", ministry.ACCOUNTS not in run("2027-06-28 03:00")[1])
        made, asked, _said = run("2027-07-05 03:00")
        check("... then on a Monday, the budget department's page, the list of the accounts, the note, by their titles",
              asked[-3:] == [config.MOFCN_BUDGET_URL, ministry.ACCOUNTS, ministry.ACCOUNTS + "202707/n.htm"] and not errors(made)
              and baked.read_series("mofcn", interest).index[-1] == pd.Timestamp("2026-12-31"), asked)

        before = files()
        ministry.odd_yield = True
        made, _asked, _said = run("2027-07-06 03:00")
        check("a cell that is no yield: the curve's nine files fail, left as they were", set(errors(made)) == set(curve) and "not a day and nine yields" in made[0].error and files() == before, errors(made))
        ministry.odd_yield, ministry.odd_sum, ministry.listed = False, True, {pd.Timestamp("2027-03-31"): "202704/t.htm"}
        made, _asked, _said = run("2027-07-12 03:00")
        check("a release whose two debts don't add up to its total: refused, its file as it was", set(errors(made)) == {debt} and "don't add up" in errors(made)[debt] and files()[f"{debt}.csv"] == before[f"{debt}.csv"], errors(made))
        ministry.odd_sum, page = False, ministry.release(pd.Timestamp("2027-02-28"))
        try:
            mofcn_data.parse_local_debt(page, pd.Timestamp("2027-03-31"))
            wrong = "read"
        except ValueError as exc:
            wrong = str(exc)
        check("... the release of another month refused", "expected the release of 2027-03" in wrong, wrong)
        said = []
        for page in ("<p>截至2027年3月末，全国地方政府债务余额约为<b>30</b>万亿元。截至2027年3月底，地方政府债务余额301216亿元。</p>", "<p>502 Bad Gateway</p>"):
            try:
                mofcn_data.parse_local_debt(page.encode(), pd.Timestamp("2027-03-31"))
            except ValueError as exc:
                said.append(str(exc))
        check("... one that words it another way refused, its words quoted; one without a balance, saying so",
              len(said) == 2 and "截至2027年3月底，地方政府债务余额301216亿元" in said[0] and said[1].endswith("13 characters without one"), said)
        before, ministry.refuses_from = files(), 1
        made, asked, said = run("2027-07-19 03:00")
        check("a refusal ends the run: one request, every file as it was, the series asked for failing, saying what to do", len(asked) == 1 and files() == before
              and set(errors(made)) == set(curve) and all("take 'mofcn' out of tools/rebake.py's LIVE_BAKES" in text for text in errors(made).values()), (asked, errors(made)))
    finally:
        baked.DATA_FOLDER, bake_asker.time = kept, time
        baked.forget_read_files()

    # The World Bank's.
    code = cn_data.CENTRAL_DEBT_CODE
    country, series = code.split(".", 1)
    answers = {"YR2025Q4": 41.0e12, "YR2026Q2": None, "YR2026Q1": 42.0e12}

    def answer(of: str = series, whose: str = country) -> bytes:
        return json.dumps({"page": 1, "pages": 1, "source": {"data": [
            {"variable": [{"concept": "Country", "id": whose}, {"concept": "Series", "id": of}, {"concept": "Time", "id": time_of}], "value": value}
            for time_of, value in answers.items()]}}).encode()

    asked, real = [], http.qpsd_get
    kept = baked.DATA_FOLDER
    try:
        baked.DATA_FOLDER = folder / "qpsd_made_up"
        named = re.compile(r"/country/(\w+)/series/([\w.]+)/")
        qpsd_data.qpsd_get = lambda url: (asked.append(url), type("Answer", (), {"content": answer(named.search(url)[2], named.search(url)[1])}))[1]
        counts = []
        for day in ("2026-12-23", "2026-10-07", "2026-10-12", "2026-10-13"):  # nothing baked; a Wednesday; a Monday past the 100 days; a Tuesday
            baked.forget_read_files()
            with contextlib.redirect_stdout(io.StringIO()):
                bake.bake_qpsd_history(today=pd.Timestamp(day))
            counts.append(len(asked))
        baked.forget_read_files()
        check("the World Bank's debts, China's central government's, Mexico's three and South Africa's: whole with nothing baked, then only on a Monday, 100 days after the quarter they lack",
              counts == [5, 5, 10, 10] and set(bake.qpsd_baked_codes()) == {path.stem for path in (baked.DATA_FOLDER / "qpsd").glob("*.csv")} and baked.read_series("qpsd", code).to_dict() == {pd.Timestamp("2025-12-31"): 41.0e12, pd.Timestamp("2026-03-31"): 42.0e12}, counts)
        try:
            qpsd_data.parse_qpsd(answer("DP.DOD.DECT.CR.GG"), code)
            wrong = "read"
        except ValueError as exc:
            wrong = str(exc)
        check("... another series refused; its file names the World Bank and its licence", "expected the World Bank's" in wrong
              and "CC BY 4.0" in baked.data_file("qpsd", code).read_text(encoding="utf-8"), wrong)
    finally:
        baked.DATA_FOLDER, qpsd_data.qpsd_get = kept, real
        baked.forget_read_files()


def check_banxico(folder: Path) -> None:
    """Batch 14.3: Banco de México's answers read, the yields worked out from its prices, and their bake."""
    answer = synthetic_sources.sie
    address = "https://www.banxico.org.mx/SieAPIRest/service/v1/series/{}/datos"

    def raised(run) -> str:
        try:
            run()
        except Exception as exc:
            return str(exc) or type(exc).__name__
        return ""

    def made_up(rows: list[tuple[str, str]], code: str = "SF1") -> bytes:
        return json.dumps({"bmx": {"series": [{"idSerie": code, "titulo": "", "datos": [{"fecha": day, "dato": value} for day, value in rows]}]}}).encode()

    read = banxico_data.parse_sie(made_up([("02/11/2026", "1,234.50"), ("01/11/2026", "N/E"), ("30/10/2026", "9.27")]), ["SF1"])["SF1"]
    check("Banco de México's answer: a day as day/month/year, a comma for the thousands, N/E no figure, oldest first",
          read.to_dict() == {pd.Timestamp("2026-10-30"): 9.27, pd.Timestamp("2026-11-02"): 1234.5}, read.to_dict())
    check("... a series not in it, and a date given twice, refused", "no series SF2" in raised(lambda: banxico_data.parse_sie(made_up([]), ["SF2"]))
          and "twice" in raised(lambda: banxico_data.parse_sie(made_up([("01/11/2026", "1"), ("01/11/2026", "2")]), ["SF1"])))
    empty = banxico_data.parse_sie(answer(address.format("SF61745") + "/2030-01-01/2099-12-31"), ["SF61745"])["SF61745"]
    check("... one with no figure in the span asked: empty, no failure", empty.empty and isinstance(empty.index, pd.DatetimeIndex))
    check("a chart's ids in requests of twenty, each once", [len(ids) for ids in banxico_data.in_requests([*(f"SF{n}" for n in range(45)), "SF3"])] == [20, 20, 5])

    # A bond at its coupon's rate is worth its face value on a coupon's day; a second working of the price, a coupon at a time, in
    # synthetic_sources, whose yields come back from it to the fourth decimal.
    par = mx_data.clean_price(np.array([8.0, 8.0]), np.array([182.0, 1820.0]), np.array([8.0, 8.0]))
    check("a bond yielding its coupon's rate, on a coupon's day: worth 100", np.allclose(par, 100.0, atol=1e-9), par.tolist())
    whole = {code: synthetic_sources.sie_series(code).dropna() for ids in mx_data.MX_SIE_READ.values() for code in ids}
    worst = {}
    for ids, (name, years, first, real) in synthetic_sources._SIE_BONDS.items():
        column = next(column for column, codes in (mx_data.BONDS | mx_data.REAL_BONDS).items() if codes == ids)
        worked = mx_data.bond_yield(column, whole)
        wanted = pd.Series(synthetic_sources._yield_path(name, worked.index, years, synthetic_sources._MX_REAL_OFFSET if real else synthetic_sources._MX_OFFSET), index=worked.index)
        off = (worked - wanted).abs().drop(pd.DatetimeIndex(list(synthetic_sources._SIE_WRONG.get(name, {}))))
        worst[column] = float(off.max())
    check("every term's yield worked out from its price, the real ones' over the UDI: the one the price was made from", max(worst.values()) < 1e-9, worst)

    days = pd.bdate_range("2026-01-05", periods=6)
    def terms(*moves: tuple[float, ...]) -> dict[str, pd.Series]:
        return {f"{n}": pd.Series(np.array(values) + 8.0 + n, index=days) for n, values in enumerate(moves)}
    still = (0.0, 0.01, 0.0, 0.01, 0.0, 0.0)
    cases = {
        "one term off both neighbours by a quarter point, another still: left out": (terms((0, 0, 0.3, 0, 0, 0), still), {"0": [days[2]], "1": []}),
        "every term off alike: kept": (terms((0, 0, 0.3, 0, 0, 0), (0, 0, 0.2, 0, 0, 0)), {"0": [], "1": []}),
        "off by less than a quarter point: kept": (terms((0, 0, 0.24, 0, 0, 0), still), {"0": [], "1": []}),
        "a step that stays: kept": (terms((0, 0, 0.3, 0.3, 0.3, 0.3), still), {"0": [], "1": []}),
        "the last day, with no day after it: kept": (terms((0, 0, 0, 0, 0, -0.9), still), {"0": [], "1": []}),
        "a fall, the other term rising that day: left out": (terms((0, 0, -0.3, 0, 0, 0), (0, 0, 0.2, 0, 0, 0)), {"0": [days[2]], "1": []}),
    }
    for words, (yields, wanted) in cases.items():
        found = mx_data.wrong_price_days(yields)
        check(f"a wrong price: {words}", found == wanted, found)
    sums = mx_data.of_the_month(series({"2025-11-01": 90.0, "2025-12-01": 100.0, "2026-01-01": 7.0, "2026-02-01": 15.0, "2026-04-01": 40.0}))
    check("a month's own amount of a sum since January: January's as it is, the others' less the month before's, none after a missing one",
          sums.to_dict() == {pd.Timestamp("2025-12-01"): 10.0, pd.Timestamp("2026-01-01"): 7.0, pd.Timestamp("2026-02-01"): 8.0}, sums.to_dict())

    asked: list[str] = []
    fails: list[str] = []

    def get(url: str, **_words) -> object:
        asked.append(url)
        if any(code in url for code in fails):
            raise ConnectionError("no answer")
        return type("Answer", (), {"content": answer(url)})

    def run(**words) -> tuple[dict[str, bake.SeriesBake], str]:
        asked.clear()
        baked.forget_read_files()
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            made = bake.bake_banxico_history(**words)
        baked.forget_read_files()
        return {result.code: result for result in made}, said.getvalue()

    kept = baked.DATA_FOLDER, banxico_data.banxico_get, http.banxico_token
    try:
        baked.DATA_FOLDER = folder / "banxico_made_up"
        banxico_data.banxico_get = get
        made, said = run()
        ids = [code for url in asked for code in url.split("/series/")[1].split("/")[0].split(",")]
        check("Banco de México's bake: every series whole in three requests, twenty at most in one, each once", len(asked) == 3 and all(url.endswith("/datos") for url in asked)
              and len(ids) == len(set(ids)) == len({code for each in mx_data.MX_SIE_READ.values() for code in each}) and max(url.count(",") for url in asked) == 19, len(ids))
        check("... a file for each the program reads", set(made) == set(bake.banxico_baked_codes()) and all(result.written for result in made.values()), len(made))
        text = baked.data_file("banxico", "YIELD.10Y").read_text(encoding="utf-8")
        ten = baked.read_series("banxico", "YIELD.10Y")
        check("... the 10-year's yields without the two days its price is wrong, named in its comment and printed", "2008-12-24, 2026-06-12" in text.split("date,value")[0]
              and "YIELD.10Y: 2 days left out, their price taken as wrong: 2008-12-24, 2026-06-12" in said and not ten.index.isin(["2008-12-24", "2026-06-12"]).any(), said.splitlines()[1:3])
        texts = [path.read_text(encoding="utf-8") for path in (baked.DATA_FOLDER / "banxico").glob("*.csv")]
        check("... every file names Banco de México with its address, as its terms ask", all(each.startswith("# Banco de México (www.banxico.org.mx), ") for each in texts), len(texts))
        year = baked.read_series("banxico", "SF45473")
        check("... the others as published: the 364-day bill's zeros, the interest's sums since January", (year == 0).sum() == 4
              and baked.read_series("banxico", "SG72").equals(whole["SG72"].rename("SG72").rename_axis(DATE_COLUMN)), int((year == 0).sum()))

        before = {path.name: path.read_bytes() for path in (baked.DATA_FOLDER / "banxico").glob("*.csv")}
        fails.append("SP68257")
        made, said = run()
        failed = {code for code, result in made.items() if result.error}
        lost = {code for code, each in mx_data.MX_SIE_READ.items() if any(one in next(url for url in asked if "SP68257" in url) for one in each)}
        check("... a request that fails: the files of its series kept, the real yields among them, the others baked", failed == lost and "YIELD.R10" in failed and "YIELD.10Y" not in failed
              and {path.name: path.read_bytes() for path in (baked.DATA_FOLDER / "banxico").glob("*.csv")} == before, sorted(failed))
        fails.clear()

        # A price of the last day, wrong, is seen so a day later: a day withdrawn, which the daily job sends to a person.
        longer = pd.concat([ten, series({f"{ten.index[-1] + pd.Timedelta(days=1):%Y-%m-%d}": 1.0})]).rename("YIELD.10Y")
        baked.write_series(baked.data_file("banxico", "YIELD.10Y"), longer, "made up")
        refused = run()[0]["YIELD.10Y"]
        taken = run(accept_withdrawn=True)[0]["YIELD.10Y"]
        check("... a day baked and since taken as wrong: its file kept, or written for a person to merge", not refused.written and refused.changes.refused is not None and taken.written, refused.changes.refused)

        banxico_data.banxico_get, http.banxico_token = kept[1], lambda: None
        before = {path.name: path.read_bytes() for path in (baked.DATA_FOLDER / "banxico").glob("*.csv")}
        made, _said = run()
        check("... without a token: nothing asked, each series failed and its file kept", all("BOM_QUERY_TOKEN is not set" in (result.error or "") for result in made.values())
              and {path.name: path.read_bytes() for path in (baked.DATA_FOLDER / "banxico").glob("*.csv")} == before, {result.error for result in made.values()})
    finally:
        baked.DATA_FOLDER, banxico_data.banxico_get, http.banxico_token = kept
        baked.forget_read_files()


def check_brazil(folder: Path) -> None:
    """Batch 14.3: Brazil's Treasury's file of rates and its central bank's series, read and baked from made-up answers in their own forms."""
    head = "Tipo Titulo;Data Vencimento;Data Base;Taxa Compra Manha;Taxa Venda Manha;PU Compra Manha;PU Venda Manha;PU Base Manha\n"
    bill, bond = "Tesouro Prefixado", "Tesouro Prefixado com Juros Semestrais"

    def raised(run) -> str:
        try:
            run()
        except Exception as exc:
            return str(exc) or type(exc).__name__
        return ""

    def rows(*each: tuple[str, str, str, str, str]) -> bytes:
        return (head + "".join(f"{';'.join(row)};1.234,50;1.230,25;1.230,25\n" for row in each)).encode("latin-1")

    read = tesouro_data.parse_rates(rows((bill, "01/01/2028", "23/12/2026", "13,54", "13,66"), (bill, "01/07/2027", "23/12/2026", "0,00", "0,00"),
                                         (bill, "01/01/2027", "23/12/2026", "0,06", "0,18"), (bond, "01/01/2021", "04/03/2010", "13,00", "13,10"), (bond, "01/01/2021", "05/03/2010", "12,71", "12,78")))
    check("Brazil's Treasury's file: day/month/year, a comma for the decimals, the middle of the two rates; no row where either is 0.06 or less, nor the bond due 2021 before 2010-03-05",
          list(read.itertuples(index=False, name=None)) == [(bill, pd.Timestamp("2028-01-01"), pd.Timestamp("2026-12-23"), 13.6), (bond, pd.Timestamp("2021-01-01"), pd.Timestamp("2010-03-05"), 12.745)],
          read.to_dict("records"))
    three_days = rows((bill, "01/01/2028", "23/12/2026", "13,54", "13,66"), (bill, "01/01/2028", "22/12/2026", "13,44", "13,56"), (bill, "01/01/2028", "21/12/2026", "13,34", "13,46"))
    part = tesouro_data.parse_rates(three_days[:-20], cut=True)
    check("... its first bytes alone: the line broken off and the oldest whole day before it left out", list(part["day"]) == [pd.Timestamp("2026-12-23")], list(part["day"]))
    check("... an answer that is another page, or holds no day, refused", "gave no file of rates" in raised(lambda: tesouro_data.parse_rates(b"<html>manuten\xe7\xe3o</html>"))
          and "no whole day" in raised(lambda: tesouro_data.parse_rates(three_days[: len(head) + 40], cut=True)))

    def offered(kind: str, day: str, *bonds: tuple[str, float]) -> pd.DataFrame:
        return pd.DataFrame({"kind": kind, "due": pd.to_datetime([due for due, _rate in bonds]), "day": pd.Timestamp(day), "rate": [rate for _due, rate in bonds]})

    cases = {
        "the 1-year, of bonds with 0.6 and 1.1 years left: the second": ("1-Year", offered(bill, "2026-05-28", ("2027-01-01", 13.0), ("2027-07-01", 14.0)), [14.0]),
        "the 1-year, none between 0.5 and 1.6 years: none": ("1-Year", offered(bill, "2022-07-04", ("2023-01-01", 13.0), ("2024-07-01", 14.0)), []),
        "the 2-year, two bonds 182 and 183 days from 730.5: the nearer, though a year's fraction rounds them alike": (
            "2-Year", offered(bill, "2020-07-02", ("2022-01-01", 3.5), ("2023-01-01", 4.6)), [3.5]),
        "the 10-year before 2007-01-17: none; that day: the bond of 9.96 years, not that of 6.96": (
            "10-Year", pd.concat([offered(bond, "2007-01-16", ("2014-01-01", 12.0)), offered(bond, "2007-01-17", ("2014-01-01", 12.0), ("2017-01-01", 12.8))]), [12.8]),
        "the 20-year real, another kind's bond as long: none": ("20-Year Real", offered(bond, "2026-01-02", ("2046-01-01", 7.0)), []),
    }
    for words, (column, bonds, wanted) in cases.items():
        found = tesouro_data.term_yield(column, bonds).tolist()
        check(f"... {words}", found == wanted, found)

    asked: list[str] = []
    fails: list[str] = []

    def get(url: str, params: dict | None = None, *, first_bytes: int | None = None, **_words) -> object:
        params = params or {}
        named = f"the file's first {first_bytes}" if first_bytes else "the whole file" if "tesouro" in url else f"{url.split('sgs.')[1].split('/')[0]} {params.get('dataInicial', '')}-{params.get('dataFinal', '')}"
        asked.append(named)
        if any(named.startswith(each) for each in fails):
            return type("Answer", (), {"content": b'{"error": "sem dados"}'})
        content = synthetic_sources.br_treasury_file()[:first_bytes] if "tesouro" in url else synthetic_sources.br_bank(url, tuple(sorted(params.items())))
        return type("Answer", (), {"content": content})

    def run(baker) -> dict[str, bake.SeriesBake]:
        asked.clear()
        baked.forget_read_files()
        with contextlib.redirect_stdout(io.StringIO()):
            made = baker()
        baked.forget_read_files()
        return {result.code: result for result in made}

    def files(source: str) -> dict[str, bytes]:
        return {path.name: path.read_bytes() for path in (baked.DATA_FOLDER / source).glob("*.csv")}

    kept = baked.DATA_FOLDER, tesouro_data.br_get, bcb_data.br_get, bcb_data._today
    try:
        baked.DATA_FOLDER = folder / "brazil_made_up"
        tesouro_data.br_get = bcb_data.br_get = get
        bcb_data._today = lambda: pd.Timestamp("2026-10-10")
        made = run(bake.bake_tesouro_history)
        whole = tesouro_data.parse_rates(synthetic_sources.br_treasury_file())
        check("Brazil's Treasury's bake with no file: the whole asked once, every term's yield written", asked == ["the whole file"] and set(made) == set(bake.tesouro_baked_codes())
              and all(result.written for result in made.values()), (asked, [result.error for result in made.values() if result.error]))
        check("... each as the file's bonds give it, its comment naming the Treasury and the licence", all(
            baked.read_series("tesouro", term.code).to_list() == tesouro_data.term_yield(column, whole).to_list() for column, term in tesouro_data.TERMS.items())
              and all(b"Tesouro Nacional" in text and b"Open Database License" in text for text in files("tesouro").values()))
        before = files("tesouro")
        for code in made:  # the bake as it stood a week before
            values = baked.read_series("tesouro", code)
            baked.write_series(baked.data_file("tesouro", code), values.loc[: values.index[-1] - pd.Timedelta(days=7)], "a week before")
        made = run(bake.bake_tesouro_history)
        check("... its files there: the first bytes alone, one request for every term, and each file whole again", len(asked) == 1 and asked[0].startswith("the file's first ") and files("tesouro") == before
              and {len(result.changes.added) for result in made.values()} == {5}, (asked, {len(result.changes.added) for result in made.values()}))
        fails.append("the file's")
        made = run(bake.bake_tesouro_history)
        check("... an answer that is no file of rates: every series failed, their files kept", all("gave no file of rates" in (result.error or "") for result in made.values()) and files("tesouro") == before,
              {result.error for result in made.values()})
        fails.clear()

        made = run(bake.bake_bcb_history)
        pieces = {code: [each.split(" ", 1)[1] for each in asked if each.startswith(f"{code} ")] for code in bake.bcb_baked_codes()}
        check("the Central Bank of Brazil's bake with no file: the target in three pieces of ten years at most, the Selic in five, end to end, the monthly ones whole in one",
              pieces["432"] == ["05/03/1999-04/03/2009", "05/03/2009-04/03/2019", "05/03/2019-31/12/2027"] and len(pieces["1178"]) == 5 and all(pieces[code] == ["-"] for code in ("20774", "13761", "4380")), pieces)
        check("... every series written, its comment naming the bank", set(made) == set(bake.bcb_baked_codes()) and all(result.written for result in made.values())
              and all(b"Banco Central do Brasil" in text for text in files("bcb").values()), [result.error for result in made.values() if result.error])
        before = files("bcb")
        made = run(bake.bake_bcb_history)
        check("... its files there: the daily ones' last two years, one request each, nothing changed", len(asked) == 5 and {each.split(" ")[0]: each.split(" ")[1].split("-")[0] for each in asked}["432"] == "30/09/2024"
              and files("bcb") == before, asked)
        fails.append("432")
        made = run(bake.bake_bcb_history)
        check("... an answer that is no list of rows: that series failed, its file kept, the others baked", "gave no rows of 432" in (made["432"].error or "") and files("bcb") == before
              and not any(result.error for code, result in made.items() if code != "432"), made["432"].error)
        fails.clear()
        bcb_data._today = lambda: pd.Timestamp("2026-09-20")
        ahead = bcb_data.sgs_download("432", pd.Timestamp("2026-09-01"))
        check("... the target's rows for the days to come, none read after today in Brasília", ahead.index[-1] == pd.Timestamp("2026-09-20") and len(ahead) == 20, ahead.index[-1])
        check("... a row without a figure left out; no figure at all, and a date twice, refused",
              bcb_data.parse_sgs(b'[{"data": "02/01/2026", "valor": "14.90"}, {"data": "01/01/2026", "valor": ""}]', "1").to_dict() == {pd.Timestamp("2026-01-02"): 14.9}
              and "gave no figures" in raised(lambda: bcb_data.parse_sgs(b"[]", "1"))
              and "twice" in raised(lambda: bcb_data.parse_sgs(b'[{"data": "01/01/2026", "valor": "1"}, {"data": "01/01/2026", "valor": "2"}]', "1")))
    finally:
        baked.DATA_FOLDER, tesouro_data.br_get, bcb_data.br_get, bcb_data._today = kept
        baked.forget_read_files()


def check_switzerland(folder: Path) -> None:
    """Batch 14.3: the Swiss National Bank's cubes and feed, read and baked from made-up answers in their own forms (``synthetic_sources.snb``)."""
    def raised(run) -> str:
        try:
            run()
        except Exception as exc:
            return str(exc) or type(exc).__name__
        return ""

    def cube(name: str, *rows: str, columns: str = '"Date";"D0";"D1";"Value"') -> bytes:
        return ("\ufeff" + "\r\n".join([f'"CubeId";"{name}"', '"PublishingDate";"2026-12-01 14:30"', "", columns, *rows]) + "\r\n").encode("utf-8")

    small = snb_data.Cube("zikrepro", (("M",), ("MV", "10")), "1980-01", None, pd.DateOffset(months=3))
    edition, read = snb_data.parse_cube(cube("zikrepro", '"1980-02";"M";"MV";"4.25"', '"1980-01";"M";"MV";"4"', '"1980-01";"M";"10";', '"1980-02";"M";"10";"-0.5"', '"1980-01";"05Q";"MV";"9"'), small)
    check("the Swiss National Bank's cube: its edition, each series by its codes, a month by its first day, oldest first, a date without a figure and another code left out, a figure under nothing kept",
          edition == "2026-12-01 14:30" and {code: list(values.items()) for code, values in read.items()} == {
              "zikrepro.M.MV": [(pd.Timestamp("1980-01-01"), 4.0), (pd.Timestamp("1980-02-01"), 4.25)], "zikrepro.M.10": [(pd.Timestamp("1980-02-01"), -0.5)]}, (edition, read))
    quarters = snb_data.Cube("bopcurrq", (("T0",), ("E",)), "1983-Q1", None, pd.DateOffset(months=5))
    check("... a quarter by its last day, a day by itself", list(snb_data.parse_cube(cube("bopcurrq", '"1983-Q1";"T0";"E";"17207.61975808"'), quarters)[1]["bopcurrq.T0.E"].items())
          == [(pd.Timestamp("1983-03-31"), 17207.61975808)]
          and list(snb_data.parse_cube(cube("snbgwdzid", '"2026-12-18";"LZ";"0"', '"2026-12-18";"SARON";"0.41"', columns='"Date";"D0";"Value"'), snb_data.POLICY_RATE)[1]["snbgwdzid.LZ"].items())
          == [(pd.Timestamp("2026-12-18"), 0.0)])
    check("... another page, another cube, other columns, a series without a figure, a date twice: refused",
          "expected the Swiss National Bank's cube" in raised(lambda: snb_data.parse_cube(b"<html>Wartung</html>", small))
          and "expected the Swiss National Bank's cube" in raised(lambda: snb_data.parse_cube(cube("zikredlauf", '"1980-01";"M";"MV";"4"'), small))
          and "columns" in raised(lambda: snb_data.parse_cube(cube("zikrepro", '"1980-01";"M";"4"', columns='"Date";"D0";"Value"'), small))
          and "gives no figure of M.10" in raised(lambda: snb_data.parse_cube(cube("zikrepro", '"1980-01";"M";"MV";"4"'), small))
          and "twice" in raised(lambda: snb_data.parse_cube(cube("zikrepro", '"1980-01";"M";"MV";"4"', '"1980-01";"M";"MV";"5"'), small)))
    check("... the edition its lastUpdate names, as its figures' own line writes it", snb_data.parse_edition(b'{"editionDate":"20261201_1430","publicSinceDate":"20261201_1430"}') == "2026-12-01 14:30")
    feed = synthetic_sources.snb("https://www.snb.ch/public/rss/en/interestRates")
    days = snb_data.parse_feed(feed)
    check("the bank's feed: its 10-year alone, by the day it is of, oldest first; SARON and the discount of 2023 in it passed over",
          days.index.is_monotonic_increasing and days.index[-1] == pd.Timestamp("2026-07-15") and b"SARH" in feed and 0.41 not in days.to_list() and pd.Timestamp("2023-04-13") not in days.index, days.tail(2).to_dict())
    check("... a feed without it, or with a day twice, refused", "gives no R10" in raised(lambda: snb_data.parse_feed(feed.replace(b"R10", b"R11")))
          and "or twice" in raised(lambda: snb_data.parse_feed(feed.replace(b"2026-07-14", b"2026-07-15"))))
    named = [name for name in (*snb_data.SNB_CODES, *(code for each in snb_data.CUBES for codes in each.dimensions for code in codes)) if "SAR" in name.upper()]
    check("SARON among nothing asked for or read", not named and not list((baked.DATA_FOLDER / "snb").glob("*SAR*")), named)

    asked: list[str] = []
    fails: list[str] = []
    editions: dict[str, str] = {}

    def get(url: str, **_words) -> object:
        asked.append(url.split("/cube/")[-1].replace("/data/csv/en?", " ").replace("/lastUpdate", " lastUpdate") if "/cube/" in url else "the feed")
        if any(each in asked[-1] for each in fails):
            raise requests.HTTPError("503 Server Error")
        content = synthetic_sources.snb(url)
        for old, new in editions.items():
            content = content.replace(old.encode(), new.encode())
        return type("Answer", (), {"content": content})

    def run() -> dict[str, bake.SeriesBake]:
        asked.clear()
        baked.forget_read_files()
        with contextlib.redirect_stdout(io.StringIO()):
            made = bake.bake_snb_history(accept_withdrawn=True)
        baked.forget_read_files()
        return {result.code: result for result in made}

    def files() -> dict[str, bytes]:
        return {path.name: path.read_bytes() for path in (baked.DATA_FOLDER / "snb").glob("*.csv")}

    kept = baked.DATA_FOLDER, snb_data.snb_get
    try:
        baked.DATA_FOLDER = folder / "switzerland_made_up"
        snb_data.snb_get = get
        made = run()
        check("its bake with no file: each cube asked whole, once, from its first period, what is read of it alone, then the feed; no edition asked for", asked == [
            "rendeiduebd dimSel=D0(CHF),D1(1J,2J,3J,5J,7J,10J,20J,30J)&fromDate=1988-01-01", "snbgwdzid dimSel=D0(LZ)&fromDate=2019-06-13",
            "zikrepro dimSel=D0(M),D1(MV,20,30,50,10)&fromDate=1980-01", "bopcurrq dimSel=D0(T0,T4,T7,T9),D1(E,A)&fromDate=1983-Q1", "the feed"], asked)
        check("... every series written, as the made-up cubes have it, each file naming the bank and, but the feed's, its edition", set(made) == set(bake.snb_baked_codes()) and all(result.written for result in made.values())
              and all(baked.read_series("snb", code).round(6).equals(synthetic_sources.ch_series(code).round(6).rename(code).rename_axis("DATE")) for code in snb_data.CUBE_OF)
              and all(b"Swiss National Bank" in text and (b"# Edition of 2026-0" in text) != (name.startswith("interestRates")) for name, text in files().items()),
              [result.error for result in made.values() if result.error])
        before = files()
        made = run()
        check("... its files there and no edition new: which is out asked of each cube, and the feed, nothing else; nothing changed",
              asked == ["rendeiduebd lastUpdate", "snbgwdzid lastUpdate", "zikrepro lastUpdate", "bopcurrq lastUpdate", "the feed"] and files() == before
              and not any(result.error or len(result.changes.added) for result in made.values()), asked)
        for code in snb_data.CUBE_OF:  # the files as an edition before had them
            values = baked.read_series("snb", code)
            baked.write_series(baked.data_file("snb", code), values.iloc[:-3], "Edition of 2026-06-01 14:30, Zurich time")
        baked.write_series(baked.data_file("snb", snb_data.FEED_CODE), pd.Series({pd.Timestamp("2026-06-24"): 1.111, pd.Timestamp("2026-06-25"): 9.0}).rename(snb_data.FEED_CODE), "a run before")
        made = run()
        yields_from = (synthetic_sources.ch_series("rendeiduebd.CHF.10J").index[-4] - pd.DateOffset(years=2)).strftime("%Y-%m-%d")
        check("... a new edition of each: the daily cubes' last two years asked for, the others whole, and each file as the new edition has it",
              [each for each in asked if each.startswith("rendeiduebd")] == ["rendeiduebd lastUpdate", f"rendeiduebd dimSel=D0(CHF),D1(1J,2J,3J,5J,7J,10J,20J,30J)&fromDate={yields_from}"]
              and sum("fromDate=1980-01" in each or "fromDate=1983-Q1" in each for each in asked) == 2
              and {name: text for name, text in files().items() if not name.startswith("interestRates")} == {name: text for name, text in before.items() if not name.startswith("interestRates")}
              and {len(result.changes.added) for code, result in made.items() if code != snb_data.FEED_CODE} == {3}, asked)
        found = baked.read_series("snb", snb_data.FEED_CODE)
        check("... the feed's days put over its file's, the ones it no longer gives kept", found["2026-06-24"] == 1.111 and found["2026-06-25"] == days["2026-06-25"] and len(found) == len(days) + 1, found.head(3).to_dict())
        before = files()
        editions |= {"20260701_1430": "20260801_1430", "2026-07-01 14:30": "2026-08-01 14:30"}
        fails += ["rendeiduebd dimSel", "the feed"]
        made = run()
        failed = {code for code, result in made.items() if result.error}
        check("... a cube's figures and the feed not to be had: their series failed, their files kept, the others baked", failed == {*snb_data.YIELDS.codes, snb_data.FEED_CODE}
              and all(files()[f"{code}.csv"] == before[f"{code}.csv"] for code in failed) and b"Edition of 2026-08-01" in files()["zikrepro.M.MV.csv"], sorted(failed))
        kept_edition = snb_data.edition_held(snb_data.YIELDS), snb_data.edition_held(snb_data.MORTGAGES)
        path = baked.data_file("snb", snb_data.MORTGAGES.codes[0])
        path.write_text(path.read_text(encoding="utf-8").replace("2026-08-01", "2026-07-01"), encoding="utf-8")
        check("... the edition held: a cube's files' own; none where they are not all of one, so that it is asked for again", kept_edition == ("2026-07-01 14:30", "2026-08-01 14:30") and snb_data.edition_held(snb_data.MORTGAGES) is None,
              (kept_edition, snb_data.edition_held(snb_data.MORTGAGES)))
    finally:
        baked.DATA_FOLDER, snb_data.snb_get = kept
        baked.forget_read_files()

    gdp = baked.read_series("imf", ch_data.OLDER_GDP_KEY)
    check("Switzerland's GDP by the year, the IMF's outlook: baked to 1994, none of its forecasts", gdp is not None and gdp.index[-1] == pd.Timestamp("1994-12-31") and len(gdp) == 15, None if gdp is None else gdp.index[-1])
    drawn = baked.read_series("snb", "rendeiduebd.CHF.10J")
    months = baked.read_series("fred", ch_data.OLDER_YIELD).dropna()
    both = pd.concat([drawn.groupby(drawn.index.to_period("M")).last(), months.groupby(months.index.to_period("M")).last()], axis=1).dropna()
    gap = (both.iloc[:, 0] - both.iloc[:, 1]).abs()
    check("its 10-year: the bank's at each month's end and the OECD's months within 0.006 since 1988, so the join is of one series", len(gap) >= 467 and gap.max() <= 0.006, (len(gap), round(gap.max(), 4)))
    policy, own = baked.read_series("bis", "WS_CBPOL.D.CH"), baked.read_series("snb", "snbgwdzid.LZ")
    apart = (policy - own).dropna()
    check("its policy rate: the BIS's and the bank's own equal on every day both have since 2019-06-13", len(apart) >= 1_961 and not apart.any(), (len(apart), apart[apart != 0].head(3).to_dict()))


def check_sweden(folder: Path) -> None:
    """Batch 14.3: the Riksbank's yields, rates and SWESTR, read and baked from made-up answers in their own forms (``synthetic_sources.riksbank``)."""
    def raised(run) -> str:
        try:
            run()
        except Exception as exc:
            return str(exc)
        return ""

    def answer(*rows: tuple[str, float]) -> bytes:
        return json.dumps([{"date": day, "value": value} for day, value in rows]).encode()

    bill, rate = se_data.YIELD_SERIES["1-Month"], se_data.POLICY_RATE
    days = se_data.parse_riksbank(answer(("2026-07-14", 1.93), ("2026-07-13", 0.0), ("2026-07-10", 1.8)), bill)
    check("the Riksbank's figures by their days, oldest first; a bill's 0.0, its blank before the next bill takes over, left out",
          days.to_dict() == {pd.Timestamp("2026-07-10"): 1.8, pd.Timestamp("2026-07-14"): 1.93}, days.to_dict())
    days = se_data.parse_riksbank(answer(("2020-01-08", 0.0), ("2020-01-07", -0.25)), rate)
    check("... a policy rate's 0.0 a figure", days.to_list() == [-0.25, 0.0], days.to_list())
    check("... a bond's too", se_data.parse_riksbank(answer(("2020-01-08", 0.0)), se_data.YIELD_SERIES["10-Year"]).to_list() == [0.0])
    days = se_data.parse_riksbank(b'[{"rate":1.932,"date":"2026-12-22","pctl12_5":1.9,"volume":32942}]', se_data.OVERNIGHT_RATE)
    check("... SWESTR's its rate", days.to_dict() == {pd.Timestamp("2026-12-22"): 1.932}, days.to_dict())
    check("... no day, another page, a day twice, a bill of blanks alone: refused",
          "expected the Riksbank's days" in raised(lambda: se_data.parse_riksbank(b"", rate)) and "expected the Riksbank's days" in raised(lambda: se_data.parse_riksbank(b"[]", rate))
          and "expected the Riksbank's days" in raised(lambda: se_data.parse_riksbank(b'{"statusCode": 429, "message": "Rate limit is exceeded."}', rate))
          and "twice" in raised(lambda: se_data.parse_riksbank(answer(("2020-01-08", 0.0), ("2020-01-08", 0.1)), rate))
          and "gives no figure" in raised(lambda: se_data.parse_riksbank(answer(("2026-07-13", 0.0)), bill)))

    asked: list[tuple[str, str]] = []
    fails: list[str] = []
    corrected: dict[str, dict[str, float]] = {}

    def get(url: str, **_words) -> object:
        code = url.split("/all/")[1].split("?")[0] if "/all/" in url else url.split("/Observations/")[1].split("/")[0]
        asked.append((code, re.search(r"\d{4}-\d\d-\d\d", url)[0]))
        if code in fails:
            raise requests.HTTPError("503 Server Error")
        rows = json.loads(synthetic_sources.riksbank(url))
        for row in rows:
            named = "rate" if "rate" in row else "value"
            row[named] = corrected.get(code, {}).get(row["date"], row[named])
        return type("Answer", (), {"content": json.dumps(rows).encode()})

    def run() -> dict[str, bake.SeriesBake]:
        asked.clear()
        baked.forget_read_files()
        with contextlib.redirect_stdout(io.StringIO()):
            made = bake.bake_riksbank_history(accept_withdrawn=True)
        baked.forget_read_files()
        return {result.code: result for result in made}

    def files() -> dict[str, bytes]:
        return {path.stem: path.read_bytes() for path in (baked.DATA_FOLDER / "riksbank").glob("*.csv")}

    kept = baked.DATA_FOLDER, se_data.riksbank_get
    try:
        baked.DATA_FOLDER = folder / "sweden_made_up"
        se_data.riksbank_get = get
        made = run()
        check("its bake with no file: every series asked for whole, once", asked == [(code, "1900-01-01") for code in se_data.RIKSBANK_CODES], asked)
        check("... each written as the made-up answers have it, its file naming the bank", set(made) == set(bake.riksbank_baked_codes()) and all(result.written for result in made.values())
              and all(baked.read_series("riksbank", code).round(3).equals(synthetic_sources.riksbank_series(code).round(3).rename(code).rename_axis("DATE")) for code in se_data.RIKSBANK_CODES)
              and all(b"Sveriges Riksbank" in text for text in files().values()), [result.error for result in made.values() if result.error])
        before = files()
        made = run()
        since = {code: f"{synthetic_sources.riksbank_series(code).index[-1] - pd.Timedelta(days=14):%Y-%m-%d}" for code in se_data.RIKSBANK_CODES if code not in se_data.ENDED}
        check("... its files there: nine requests, each series' last two weeks, the discount and the marginal rate, which have ended, none; nothing changed",
              asked == list(since.items()) and len(asked) == 9 and files() == before and not any(result.error for result in made.values()), asked)
        corrected["SWESTR"], corrected[rate] = {"2026-09-28": 1.234}, {"2026-08-03": 9.0}
        fails.append(bill)
        made = run()
        check("... a day of the last two weeks corrected since: put over its file's; one before them, not asked for, kept",
              baked.read_series("riksbank", "SWESTR")["2026-09-28"] == 1.234 and files()[rate] == before[rate] and len(baked.read_series("riksbank", "SWESTR")) == len(synthetic_sources.riksbank_series("SWESTR")))
        check("... a series that fails keeps its file, the others baked", {code for code, result in made.items() if result.error} == {bill} and files()[bill] == before[bill], [code for code, result in made.items() if result.error])
    finally:
        baked.DATA_FOLDER, se_data.riksbank_get = kept
        baked.forget_read_files()

    clock, waited, sent = [1000.0], [], []
    kept = http.time, http._get_for_the_bake, http._riksbank_last
    try:
        http.time = type("Clock", (), {"monotonic": staticmethod(lambda: clock[0]), "sleep": staticmethod(lambda seconds: (waited.append(round(seconds, 6)), clock.__setitem__(0, clock[0] + seconds)))})
        http._get_for_the_bake, http._riksbank_last = lambda _session, whose, url, _timeout: sent.append((whose, clock[0])), -float("inf")
        for passes in (0.0, 2.0, 20.0):
            clock[0] += passes
            http.riksbank_get("https://api.riksbank.se/")
    finally:
        http.time, http._get_for_the_bake, http._riksbank_last = kept
    check("two requests to the Riksbank thirteen seconds apart at the least, the first and one later than that at once", waited == [11.0] and [at for _whose, at in sent] == [1000.0, 1013.0, 1033.0], (waited, sent))

    values = {column: baked.read_series("riksbank", code) for column, code in se_data.YIELD_SERIES.items()}
    check("Sweden's yields as baked: each from its first day, no weekend, a bill never 0, none from 1990-01-25 to 02-18", all(
        series.index[0] == se_data.YIELD_EARLIEST[column] and not (series.index.dayofweek >= 5).any() and ("Month" not in column or (series != 0).all())
        and series.loc["1990-01-25":"1990-02-18"].empty for column, series in values.items()), {column: str(series.index[0])[:10] for column, series in values.items()})
    discount, marginal, policy = se_data.policy_rates()
    check("its policy rate: three rates, each to the day before the next, 500 % from 1992-09-17", (discount.index[0], discount.index[-1], marginal.index[-1]) == (pd.Timestamp("1907-11-11"), pd.Timestamp("1987-01-29"), pd.Timestamp("1994-05-31"))
          and policy.index[0] == pd.Timestamp("1994-06-01") and marginal.max() == marginal["1992-09-17"] == 500.0, (discount.index[-1], marginal.index[-1], policy.index[0], marginal.max()))
    gdp = baked.read_series("imf", euro_data.SWEDEN.older_gdp[0])
    check("Sweden's GDP by the year, the IMF's outlook: baked to 1992, none of its later years or forecasts", gdp is not None and gdp.index[-1] == pd.Timestamp("1992-12-31") and len(gdp) == 13, None if gdp is None else gdp.index[-1])


def check_new_zealand(folder: Path) -> None:
    """Batch 14.3: what the bake leaves out of New Zealand's series of the IMF's, on made-up answers (``synthetic_sources.imf_series``) and in the files; and where its policy rate's two parts meet."""
    kept = baked.DATA_FOLDER, http._cached
    try:
        baked.DATA_FOLDER = folder / "new_zealand_made_up"
        http._cached = lambda key, download: synthetic_sources.synth(key)
        baked.forget_read_files()
        with contextlib.redirect_stdout(io.StringIO()):
            made = {result.code: result for result in bake.bake_imf_history(accept_withdrawn=True) if result.code.startswith("NZL.")}
        baked.forget_read_files()
        prices, years = (baked.read_series("imf", code) for code in (nz_data.NZ_CPI_KEY, nz_data.NZ_OLDER_GDP_KEY))
    finally:
        baked.DATA_FOLDER, http._cached = kept
        baked.forget_read_files()
    codes = {key for keys in nz_data.NZ_IMF_READ.values() for key in keys}
    check("New Zealand's series of the IMF's, all baked", set(made) == codes and all(result.written for result in made.values()), [f"{code}: {result.error}" for code, result in made.items() if result.error])
    check("... its prices from 1925-Q3, the quarters before them, most given as 0, left out", prices is not None and prices.index[0] == pd.Timestamp("1925-09-30") and (prices > 0).all(), None if prices is None else prices.head(3).to_dict())
    check("... its GDP by the year to 1987, the years its quarters cover and the forecasts left out", years is not None and (years.index[0].year, years.index[-1].year, len(years)) == (1980, 1987, 8), None if years is None else list(years.index.year))
    prices, years = (baked.read_series("imf", code) for code in (nz_data.NZ_CPI_KEY, nz_data.NZ_OLDER_GDP_KEY))
    quarters = pd.period_range("1925Q3", prices.index[-1].to_period("Q"), freq="Q")
    check("in the files: its prices every quarter from 1925-Q3, none 0", list(prices.index.to_period("Q")) == list(quarters) and (prices > 0).all(), (prices.index[0], len(prices), len(quarters)))
    check("... its GDP by the year 1980 to 1987", (years.index[0].year, years.index[-1].year, len(years)) == (1980, 1987, 8), list(years.index.year))
    overnight, official = nz_data.policy_rates()
    check("its policy rate: the overnight cash rate to 1999-03-16, 265 % on 1985-03-08, the Official Cash Rate from the next day", (overnight.index[0], overnight.index[-1], official.index[0]) == (pd.Timestamp("1985-01-04"), pd.Timestamp("1999-03-16"), pd.Timestamp("1999-03-17"))
          and overnight.max() == overnight["1985-03-08"] == 265.0 and official.iloc[0] == 4.5, (overnight.index[0], overnight.index[-1], official.index[0], overnight.max(), official.iloc[0]))
    check("... the second in quarter points alone, never at 0 or below", ((official * 4) % 1 == 0).all() and official.min() == 0.25, official.min())
    rates = baked.read_series("imf", nz_data.NZ_MONEY_MARKET_KEY)
    check("its money market rate's blank, the 0 of 2025-01, in the file and not in what is drawn", rates.loc["2025-01-31"] == 0.0 and pd.Timestamp("2025-01-01") not in nz_data.money_market_rate().index and (nz_data.money_market_rate() > 0).all())


def check_central_europe(folder: Path) -> None:
    """Batch 14.3: Poland's, Czechia's, Hungary's and Romania's own offices, read and baked from made-up answers in their own forms (``synthetic_sources.ce_office``), and their files as their charts join them."""
    def raised(run) -> str:
        try:
            run()
        except Exception as exc:
            return str(exc)
        return ""

    office, made_up = synthetic_sources.ce_office, synthetic_sources.ce_series
    xls, xlsx = synthetic_sources._xls, synthetic_sources._xlsx
    day = datetime(2026, 9, 1)

    # The readers.
    polonia = ce_data.parse_polonia(xlsx([["Data wyliczenia", "Stawka", "Wolumen"], [datetime(2026, 9, 2), 0.0355, 1.0], [day, "1,47%*", 1.0], [datetime(2026, 9, 3), 0, 1.0], [None, None, "a note"]]))
    check("POLONIA: a fraction of its sheet a percentage here, a day in text with a star the figure given for it, a 0 a figure", polonia.to_dict() == {pd.Timestamp("2026-09-01"): 1.47, pd.Timestamp("2026-09-02"): 3.55, pd.Timestamp("2026-09-03"): 0.0}, polonia.to_dict())
    check("... other columns, a percentage for a fraction, text without a star, a day twice: refused",
          "its columns the day and the rate" in raised(lambda: ce_data.parse_polonia(xlsx([["Data", "Stawka"], [day, 0.03]])))
          and "its rate as a fraction" in raised(lambda: ce_data.parse_polonia(xlsx([["Data wyliczenia", "Stawka"], [day, 3.55]])))
          and "its rate as a fraction" in raised(lambda: ce_data.parse_polonia(xlsx([["Data wyliczenia", "Stawka"], [day, "n/a"]])))
          and "two figures" in raised(lambda: ce_data.parse_polonia(xlsx([["Data wyliczenia", "Stawka"], [day, 0.03], [day, 0.03]]))))
    heading = "Date|Volume (CZK mio)|Rate\n"
    czeonia = ce_data.parse_czeonia((heading + "02 Jan 2019|7000|1.91\n03 Jan 2019|0|\n04 Jan 2019|400|0.00\n").encode(), 2019)
    check("CZEONIA: a day without a loan left out, a 0.00 a figure; none of a year only begun", czeonia.to_dict() == {pd.Timestamp("2019-01-02"): 1.91, pd.Timestamp("2019-01-04"): 0.0}
          and ce_data.parse_czeonia(heading.encode(), 2027).empty, czeonia.to_dict())
    check("... another year's days, other columns, a loan without its rate: refused", "answered with 02 Jan 2019" in raised(lambda: ce_data.parse_czeonia((heading + "02 Jan 2019|7000|1.91\n").encode(), 2018))
          and "its columns" in raised(lambda: ce_data.parse_czeonia(b"Date|Rate\n02 Jan 2019|1.91\n", 2019)) and raised(lambda: ce_data.parse_czeonia((heading + "02 Jan 2019|7000|\n").encode(), 2019)) != "")
    columns = ["Date", "Settle Date", "Tenor", "Name", "Isin", "Maturity Date", "Yield"]

    def benchmark(*rows: tuple[datetime, str, float], terms: tuple[str, ...] = tuple(ce_data.AKK_TENORS.values()), names: list[str] = columns) -> dict[str, pd.Series]:
        whole = [*rows, *((day, term, 5.0) for term in terms)]
        return ce_data.parse_benchmark(xlsx([names, *([when, when, term, "2030/A", "HU", when, value] for when, term, value in whole)]))

    read = benchmark((datetime(2020, 3, 14), "3M", 0.0), (datetime(2020, 3, 14), "15Y", 9.0))
    check("the ÁKK's yields: a row a term, a 0.00 and a Saturday kept, a term the program has none of left out", set(read) == set(ce_data.AKK_YIELD_SERIES.values())
          and read["BENCHMARK.3M"].to_dict() == {pd.Timestamp("2020-03-14"): 0.0, pd.Timestamp(day): 5.0} and len(read["BENCHMARK.10Y"]) == 1, read["BENCHMARK.3M"].to_dict())
    check("... a term missing, a term's day twice, other columns: refused", "12M yield has no figure" in raised(lambda: benchmark(terms=("3M", "6M", "3Y", "5Y", "10Y", "20Y")))
          and "two figures" in raised(lambda: benchmark((day, "5Y", 5.1))) and "their columns" in raised(lambda: benchmark(names=[*columns[:-1], "Price"])))
    first, second = pd.Timestamp("2011-01-03"), pd.Timestamp("2011-01-04")
    hufonia = ce_data.parse_hufonia(xls({"info": [["HUFONIA"]], "2010": [["Date", "HUFONIA"], [first, 5.51]], "2011": [["dátum", "átlag"], [first, 5.51], [second, "-0.05"]]}))
    check("HUFONIA: a sheet a year, a day in two with one figure one day, a figure in text a figure", hufonia.to_dict() == {first: 5.51, second: -0.05}, hufonia.to_dict())
    check("... a day with two figures, a sheet of other columns, one without a day: refused", "two figures of 2011-01-03" in raised(lambda: ce_data.parse_hufonia(xls({"2010": [["Date", "HUFONIA"], [first, 5.51]], "2011": [["Date", "HUFONIA"], [first, 5.52]]})))
          and "its columns" in raised(lambda: ce_data.parse_hufonia(xls({"2011": [["Date", "BUBOR"], [first, 5.5]]}))) and "has no day" in raised(lambda: ce_data.parse_hufonia(xls({"2011": [["Date", "HUFONIA"], ["2011-01-03", 5.5]]}))))
    names = ["End of the month", *ce_data.MONTH_END_TERMS.values()]

    def month_ends(*rows: list, unit: str = "percent") -> dict[str, pd.Series]:
        return ce_data.parse_month_ends(xls({"benchmark": [["Benchmark yields"], [None] * 6 + [unit], names, *rows, ["Source: ÁKK"]]}))

    read = month_ends(["November 2001", 10.0, 9.9, 9.8, 9.0, 8.5, None], ["December", 9.73, 9.48, 9.01, 8.19, 7.71, 7.1], [], ["January 2002", 9.0, 9.0, 9.0, 9.0, 9.0, 9.0])
    check("Hungary's yields at the month ends: each by its month's last day, a blank left out, none after 2001-12", read["en0904.3M"].to_dict() == {pd.Timestamp("2001-11-30"): 10.0, pd.Timestamp("2001-12-31"): 9.73}
          and read["en0904.10Y"].to_dict() == {pd.Timestamp("2001-12-31"): 7.1}, {code: len(values) for code, values in read.items()})
    row = [9.0] * 6
    check("... a month out of its order, another unit: refused", "months go from" in raised(lambda: month_ends(["October 2001", *row], ["December", *row])) and "in percent" in raised(lambda: month_ends(["October 2001", *row], unit="index")))

    def table(*rows: str, units: str = "(% p.a.);(mil. lei)", codes: str = "PMZ_RT;PMZ_VT") -> pd.DataFrame:
        return ce_data.parse_bnr("\n".join(["Nota:;;", "Data;rata;volum", f";{units}", f";{codes}", *rows]).encode("utf-8-sig"), ce_data.BNR_COLUMNS[ce_data.INTERBANK_TABLE])

    read = table("2026-09-23;5.58;100", "2026-09-22;-;-", "2026-09-21;5.60;90")
    check("the National Bank of Romania's table: its days oldest first, a dash no figure", list(read.index) == [pd.Timestamp(f"2026-09-{number}") for number in (21, 22, 23)]
          and read["PMZ_RT"].dropna().to_list() == [5.6, 5.58], read["PMZ_RT"].to_dict())
    check("... another unit, a column missing, a day twice, no figure, a page: refused", "in (% p.a.)" in raised(lambda: table("2026-09-23;5.58;1", units="(%);(mil. lei)")) and "PMZ_RT" in raised(lambda: table("2026-09-23;5.58;1", codes="PMZ_X;PMZ_VT"))
          and "a day twice" in raised(lambda: table("2026-09-23;5.58;1", "2026-09-23;5.58;1")) and "no figure" in raised(lambda: table("2026-09-23;-;-"))
          and "expected a table" in raised(lambda: ce_data.parse_bnr(b"<html>", {})))
    fixing = pd.DataFrame({f"TSFZ_{term}{side}": [value, value if side == "BID" else float("nan")] for term in ("6M", "12M", "3Y", "5Y", "10Y") for side, value in (("BID", 7.27), ("ASK", 7.14))})
    middle = ce_data.midpoints(fixing)
    check("Romania's yields: the midpoint of the bid and the ask, none on a day with one of them alone", (middle.iloc[0] == 7.205).all() and middle.iloc[1].isna().all(), middle.to_dict())

    # The bakes.
    asked: list[str] = []
    fails: list[str] = []
    answers: dict[str, bytes] = {}

    def get(url: str, _whose: str, **_words) -> object:
        asked.append(url)
        if any(part in url for part in fails):
            raise requests.HTTPError("503 Server Error")
        return type("Answer", (), {"content": next((content for part, content in answers.items() if part in url), None) or office(url)})

    bakes = {"nbp": bake.bake_nbp_history, "cnb": bake.bake_cnb_history, "akk": bake.bake_akk_history, "mnb": bake.bake_mnb_history, "bnr": bake.bake_bnr_history}
    codes = {"nbp": bake.nbp_baked_codes(), "cnb": bake.cnb_baked_codes(), "akk": bake.akk_baked_codes(), "mnb": bake.mnb_baked_codes(), "bnr": bake.bnr_baked_codes()}

    def run(*offices: str) -> dict[str, bake.SeriesBake]:
        asked.clear()
        baked.forget_read_files()
        with contextlib.redirect_stdout(io.StringIO()):
            made = [result for name in offices or bakes for result in bakes[name](accept_withdrawn=True)]
        baked.forget_read_files()
        return {result.code: result for result in made}

    def files() -> dict[str, bytes]:
        return {f"{name}/{path.stem}": path.read_bytes() for name in bakes for path in (baked.DATA_FOLDER / name).glob("*.csv")}

    renewed = [config.NBP_POLONIA_URL, config.CNB_CZEONIA_URL.format(year=2026), config.AKK_BENCHMARK_URL.format(book="BENCHMARK"), config.MNB_HUFONIA_URL,
               config.BNR_TABLE_URL.format(table=606, first="16-09-2026"), config.BNR_TABLE_URL.format(table=1026, first="16-09-2026")]
    kept = baked.DATA_FOLDER, ce_data.ce_get, ce_data.newest_czeonia
    try:
        baked.DATA_FOLDER = folder / "central_europe_made_up"
        ce_data.ce_get, ce_data.newest_czeonia = get, partial(kept[2], pd.Timestamp("2026-09-30"))
        made = run()
        years = [config.CNB_CZEONIA_URL.format(year=year) for year in range(2002, 2027)]
        check("their bake with no file: every file of theirs once, 32 requests", sorted(asked) == sorted([config.NBP_POLONIA_URL, *years, *(config.AKK_BENCHMARK_URL.format(book=book) for book in ("BENCHMARK", "BENCHMARK_2021")),
              config.MNB_HUFONIA_URL, config.MNB_MONTH_ENDS_URL, *(config.BNR_TABLE_URL.format(table=table, first="") for table in (606, 1026))]), asked)
        apart = {code: float((baked.read_series(name, code) - made_up(code)).abs().max()) if len(baked.read_series(name, code)) == len(made_up(code)) else "another length" for name in codes for code in codes[name]}
        check("... each series written, as the made-up answers have it", set(made) == {code for each in codes.values() for code in each} and all(result.written for result in made.values()) and all(isinstance(value, float) and value < 6e-5 for value in apart.values()),
              ([result.error for result in made.values() if result.error], {code: value for code, value in apart.items() if not isinstance(value, float) or value >= 6e-5}))
        wanted = {"nbp": "Narodowy Bank Polski", "cnb": "Czech National Bank", "akk": "Government Debt Management Agency (ÁKK)", "mnb": "Magyar Nemzeti Bank", "bnr": "National Bank of Romania"}
        check("... its office named in every file, LSEG beside the bank in a yield of Romania's, which says it is worked out and from which two columns", all(wanted[name.split("/")[0]].encode() in text for name, text in files().items())
              and all((b"LSEG" in text and b"a yield worked out by ratesplot, the midpoint" in text and f"{name.split('/')[1]}BID and {name.split('/')[1]}ASK".encode() in text) == ("TSFZ" in name) for name, text in files().items()), sorted(files()))
        before = files()
        made = run()
        check("... its files there: six requests, the ended workbook and the month ends none, the two tables from two weeks before their last day; nothing changed", asked == renewed and files() == before and not any(result.error for result in made.values()), asked)
        ce_data.newest_czeonia = partial(kept[2], pd.Timestamp("2027-01-15"))
        run("cnb")
        check("... in January the year before too, the new one only begun: nothing changed", asked == [config.CNB_CZEONIA_URL.format(year=year) for year in (2026, 2027)] and files() == before, asked)
        answers["calendarYear=2027"] = b"\n"
        late = run("cnb")
        ce_data.newest_czeonia = partial(kept[2], pd.Timestamp("2027-01-02"))
        made = run("cnb")
        check("... the new year's file with nothing in it at all, as on 2027-01-02: no fault then, one on the 15th", not any(result.error for result in made.values()) and files() == before
              and all("its columns" in (result.error or "") for result in late.values()), ([result.error for result in made.values()], [result.error for result in late.values()]))
        del answers["calendarYear=2027"]
        ce_data.newest_czeonia = partial(kept[2], pd.Timestamp("2026-09-30"))
        answers["cid=606"] = office(renewed[4]).replace(b'"2026-09-28";"500.0";"5.56"', b'"2026-09-28";"500.0";"9.99"')
        fails[:] = ["hufonia.xls", "cid=1026"]
        made = run()
        check("... a day of the last two weeks corrected since: put over its file's", baked.read_series("bnr", "PMZ_RT")["2026-09-28"] == 9.99 and len(baked.read_series("bnr", "PMZ_RT")) == len(made_up("PMZ_RT")), baked.read_series("bnr", "PMZ_RT").tail(4).to_dict())
        check("... an office's file that fails keeps the files read from it, the others baked", {code for code, result in made.items() if result.error} == {"HUFONIA", *ce_data.BNR_YIELD_SERIES.values()}
              and {name for name, text in files().items() if text != before[name]} == {"bnr/PMZ_RT"}, [code for code, result in made.items() if result.error])
        fails.clear()
        late = [["Date", "Settle Date", "Tenor", "Name", "Isin", "Maturity Date", "Yield"], *([datetime(2026, 11, 2)] * 2 + [term, "2030/A", "HU", datetime(2036, 1, 1), 5.0] for term in ce_data.AKK_TENORS.values())]
        answers["BENCHMARK.xlsx"] = xlsx(late)
        made = run("akk")
        check("... a workbook that begins weeks after the bake's last day: refused, the files kept", all("what lies between is in neither" in (result.error or "") for result in made.values()) and {name: text for name, text in files().items() if name[:3] == "akk"} == {name: text for name, text in before.items() if name[:3] == "akk"},
              [result.error for result in made.values()])
    finally:
        baked.DATA_FOLDER, ce_data.ce_get, ce_data.newest_czeonia = kept
        baked.forget_read_files()

    # The files.
    licences = [name for name in bakes if not (baked.DATA_FOLDER / name / "LICENCE.txt").exists()]
    check("in the files: each office's terms beside them", not licences, licences)
    held = {code: baked.read_series(name, code) for name in codes for code in codes[name]}
    firsts = {code: f"{values.index[0]:%Y-%m-%d}" for code, values in held.items()}
    check("... each series from its first day", firsts == {"POLONIA": "2005-01-24", "CZEONIA": "2002-01-02", "HUFONIA": "2002-01-02", "PMZ_RT": "2005-01-03", **dict.fromkeys(ce_data.BNR_YIELD_SERIES.values(), "2011-01-10"),
          **dict.fromkeys(ce_data.AKK_YIELD_SERIES.values(), "2002-01-03"), "BENCHMARK.20Y": "2020-05-20", **dict.fromkeys(ce_data.MONTH_END_SERIES.values(), "1997-02-28"), "en0904.10Y": "1999-01-31"}, firsts)
    yields = [held[code] for code in ce_data.AKK_YIELD_SERIES.values()]
    check("... Hungary's 176 figures of 0.00 from 2017 to 2020 and its six Saturdays to 2021 kept, its month ends ending with 2001-12", sum(int((values.loc["2017":"2020"] == 0).sum()) for values in yields) == 176
          and len(held["BENCHMARK.10Y"].loc[:"2021"][lambda values: values.index.dayofweek == 5]) == 6 and {str(held[code].index[-1])[:10] for code in ce_data.MONTH_END_SERIES.values()} == {"2001-12-31"},
          (sum(int((values.loc["2017":"2020"] == 0).sum()) for values in yields), len(held["BENCHMARK.10Y"].loc[:"2021"][lambda values: values.index.dayofweek == 5])))
    check("... POLONIA a percentage, its starred days figures; CZEONIA without the 142 days of 2018 to 2020 that had no loan", held["POLONIA"].max() > 1 and not held["POLONIA"].isna().any() and len(pd.bdate_range("2018", "2020-12-31")) - len(held["CZEONIA"].loc["2018":"2020"]) >= 142,
          (held["POLONIA"].max(), len(held["CZEONIA"].loc["2018":"2020"])))
    with contextlib.redirect_stdout(io.StringIO()), baked.chart_ending(pd.Timestamp("1950-01-01")):  # the files alone
        joined = {key: ce_data.overnight_rates(key) for key in ce_data.OVERNIGHT_FROM}
        lombard, reference = ce_data.policy_rates("pl")
        chart = config.PlotConfig(include_debt=True, include_gdp=True, include_interest=True, components="fm")
        debts = {nation.key: euro_data._quarterly_debt(nation, ("S13",)) for nation in (euro_data.POLAND, euro_data.CZECHIA, euro_data.HUNGARY, euro_data.ROMANIA)}
        whole = {nation.key: euro_data.fetch_debt(nation, chart).iloc[:, 0].dropna() for nation in (euro_data.HUNGARY, euro_data.POLAND)}
        levels = euro_data.fetch_components(euro_data.ROMANIA, chart)
        fixed, prices = rates.mortgage_rate("1-5", "pl"), {key: euro_data.fetch_consumer_prices(euro_data.EUROSTAT_NATIONS[key]) for key in ("pl", "cz", "hu", "ro")}
    check("each overnight rate: Eurostat's months to the month its bank's days begin in, then the days", {key: (f"{months.index[0]:%Y-%m}", f"{months.index[-1]:%Y-%m}", f"{days.index[0]:%Y-%m-%d}") for key, (months, days) in joined.items()} == {
          "pl": ("1995-01", "2005-01", "2005-01-24"), "cz": ("1993-01", "2002-01", "2002-01-02"), "hu": ("1993-01", "2002-01", "2002-01-02"), "ro": ("1999-02", "2005-01", "2005-01-03")},
          {key: (str(months.index[0])[:7], str(months.index[-1])[:7], str(days.index[0])[:10]) for key, (months, days) in joined.items()})
    check("Poland's policy rate: the Lombard rate to 1998-02-25, 27 %, the reference rate from the day after, 24", (lombard.index[0], lombard.index[-1], reference.index[0]) == (pd.Timestamp("1993-01-16"), pd.Timestamp("1998-02-25"), pd.Timestamp("1998-02-26"))
          and (lombard.iloc[-1], reference.iloc[0]) == (27.0, 24.0), (lombard.index[-1], lombard.iloc[-1], reference.index[0], reference.iloc[0]))
    older, own = whole["hu"].loc[:"1994-12-31"], whole["hu"].loc["1995-01-01":]
    check("Hungary's debt: the BIS's quarters from 1969-Q4 to 1994-Q4, then Eurostat's from 1995-Q1, 12 % up between them, none missing", (older.index[0], older.index[-1], own.index[0]) == tuple(map(pd.Timestamp, ("1969-12-31", "1994-12-31", "1995-03-31")))
          and len(older) == 101 and own.iloc[: len(debts["hu"])].equals(debts["hu"].rename(own.name)) and 0.11 < own.iloc[0] / older.iloc[-1] - 1 < 0.13, (older.index[0], own.index[0], own.iloc[0] / older.iloc[-1] - 1))
    check("Poland's debt: the ECB's year ends of 1995 to 1999, then Eurostat's quarters", list(whole["pl"].index[:6]) == [*(pd.Timestamp(year, 12, 31) for year in range(1995, 2000)), pd.Timestamp("2000-03-31")], list(whole["pl"].index[:6]))
    local = next(levels[column] for column in levels if "Interest" in column and "[m]" in column).dropna()
    check("Romania's local interest: the sums of nothing to 1999 left out, none under a leu", (local >= 1).all() and local.index[0] < pd.Timestamp("2001"), local.head(3).to_dict())
    check("Poland's mortgage rate fixed for 1 to 5 years: from 2021-05, its bake whole", fixed.values.index[0] == pd.Timestamp("2021-05-01") and baked.read_series("ecb", f"MIR.{rates.EURO_MORTGAGE_SERIES['pl']['1-5']}").index[0].year == 2005, fixed.values.index[0])
    check("their prices: each national index's first month, every month since, no step where Eurostat's begins", {key: f"{values.index[0]:%Y-%m}" for key, values in prices.items()} == {"pl": "1989-01", "cz": "1990-01", "hu": "1980-01", "ro": "1990-10"}
          and all(len(values) == len(pd.date_range(values.index[0], values.index[-1], freq="MS")) and 0.9 < values["1996-01-01"] / values["1995-12-01"] < 1.1 for values in prices.values()), {key: (str(values.index[0])[:7], len(values)) for key, values in prices.items()})
    years = {code: baked.read_series("imf", code) for code in ("POL.NGDP.A", "HUN.NGDP.A", "ROU.NGDP.A")}
    check("their GDP by the year, the IMF's outlook: 1980 to 1994, none of its later years or forecasts", all(list(values.index.year) == list(range(1980, 1995)) for values in years.values()), {code: (values.index[0], values.index[-1]) for code, values in years.items()})
    rates_held = {code: baked.read_series("imf", code) for code in fx.IMF_RATES_READ.values()}
    check("their exchange rates by the month, the IMF's: to 1998-12, every month from the first", all(values.index[-1] == pd.Timestamp("1998-12-31") and len(values) == len(pd.period_range(values.index[0], values.index[-1], freq="M")) for values in rates_held.values()),
          {code: (values.index[0], values.index[-1], len(values)) for code, values in rates_held.items()})


def check_european_union() -> None:
    """Batch 14.3: the European Union's requests, in euros where a nation's are in its currency, and its files as its chart joins them; the euro area's policy rate and overnight rate, Germany's from 1999, named so."""
    union = euro_data.EUROPEAN_UNION
    asked = {dataset: de_data.eurostat_query(dataset, union.geo) for dataset in de_data.EUROSTAT_SERIES_READ_BY_GEO[union.geo]}
    units = {dataset: unit for dataset, (_params, unit) in asked.items()}
    check("the European Union's amounts asked in euros, no national currency", units == {
        "gov_10q_ggdebt": "MIO_EUR", "gov_10q_ggnfa": "MIO_EUR", "gov_10a_main": "MIO_EUR", "namq_10_gdp": "CP_MEUR", "namq_10_pe": "THS_PER",
        "prc_hicp_minr": "I25", "bop_c6_m": "MIO_EUR", "irt_lt_mcby_m": "MCBY", "bop_eu6_q": "MIO_EUR"}
        and all(params["geo"] == "EU27_2020" and "NAC" not in str(params.get("unit", "")) for params, _unit in asked.values()), units)
    params = asked["bop_eu6_q"][0]
    check("... its payments with the world outside it, by quarters, unadjusted, the whole economy's alone", (params["partner"], params["freq"], params["s_adj"], params["sector10"], params["sectpart"]) == ("EXT_EU27_2020", "Q", "NSA", "S1", "S1"), params)
    same = [(dataset, geo) for dataset, (params, unit) in de_data.EUROSTAT_QUERIES.items() for geo in ("DE", "FR", "DK", "PL", "IS") if de_data.eurostat_query(dataset, geo) != (params | {"geo": geo}, unit)]
    check("... every nation's request as it was", not same, same)
    with contextlib.redirect_stdout(io.StringIO()), baked.chart_ending(pd.Timestamp("1950-01-01")):  # the files alone
        chart = config.PlotConfig(include_debt=True, include_gdp=True, include_interest=True)
        interest = euro_data.fetch_interest(union, chart).iloc[:, 0]
        prices = euro_data.fetch_consumer_prices(union)
        debt, levels = euro_data._quarterly_debt(union, ("S13",)), sum(euro_data._quarterly_debt(union, (sector,)) for sector in ("S1311", "S1312", "S1313"))
        official, germany, overnight, market = rates.eu_policy_target(), rates.de_policy_target(), rates.eu_policy_market(), rates.de_policy_market()
    check("its policy rate: Germany's on every day from 1999, none before, named as the euro area's", official.values.index[0] == pd.Timestamp("1999-01-01")
          and official.values.equals(germany.values.loc["1999":]) and official.holds.equals(germany.holds.loc["1999":]) and official.label == "ECB Main Refinancing Rate (euro area)", (official.label, len(official.values)))
    check("its overnight rate: Germany's, named as the euro area's", overnight.values.equals(market.values) and overnight.holds.equals(market.holds)
          and overnight.label == "Overnight Rate (EONIA, €STR from 2019-10) (euro area)", (overnight.label, len(overnight.values)))
    check("its interest: a year each to 2001, then four quarters from 2002-Q4 on, no step where they meet", list(interest.index[:8].year) == list(range(1995, 2003)) and interest.index[8] == pd.Timestamp("2003-03-31")
          and abs(interest["2002-12-31"] / interest["2001-12-31"] - 1) < 0.05, interest.iloc[5:10].to_dict())
    check("its prices: from 1999-12, no index joined before them", prices.index[0] == pd.Timestamp("1999-12-01") and prices.is_monotonic_increasing is False and len(prices) == len(pd.date_range(prices.index[0], prices.index[-1], freq="MS")), prices.index[0])
    check("its three levels' debts: as much as the whole or up to 3 % more, what they owe each other in them", ((levels / debt - 1).between(0.0, 0.03)).all(), (round((levels / debt - 1).min(), 4), round((levels / debt - 1).max(), 4)))


def check_iceland(folder: Path) -> None:
    """Batch 14.3: Statistics Iceland's tables read and baked from made-up answers in their own form (``synthetic_sources.statice``), the time kept between two requests, the IMF's series as its bake leaves them, and the misprints of the real yield."""
    def raised(run) -> str:
        try:
            run()
        except Exception as exc:
            return str(exc)
        return ""

    def table(name: str = "THJ05181", **changed) -> dict:
        answer = json.loads(json.dumps(synthetic_sources.statice(name)))
        for dimension, labels in changed.items():
            answer["dimension"][{"unit": "Eining", "rows": "Skipting", "years": "Ár"}[dimension]]["category"]["label"].update(labels)
        return answer

    answer, width = table(), 29
    rows = {label: answer["value"][place * width : (place + 1) * width] for place, label in enumerate(answer["dimension"]["Skipting"]["category"]["label"].values())}
    wanted = [(bonds + loans) * 1e6 for bonds, loans in zip(rows["3313 Securities other than shares"][:-1], rows["33x4 Loans"][:-1])]
    debt = is_data.parse_statice(answer, "THJ05181")
    check("Statistics Iceland's table: its securities and all loans added up, in krónur, at each year's last day; neither the loans at home and abroad again nor its accounts payable; a year without its loans left out",
          debt.round(0).to_list() == [round(value, 0) for value in wanted] and (debt.index[0], debt.index[-1], len(debt)) == (pd.Timestamp("1998-12-31"), pd.Timestamp("2025-12-31"), 28), debt.tail(3).to_dict())
    local = is_data.parse_statice(table("THJ05381"), "THJ05381")
    check("... a local government's, which has no securities: its loans alone", len(local) == 28 and round(local.iloc[0]) == round(synthetic_sources.statice("THJ05381")["value"][2 * width] * 1e6), local.head(2).to_dict())
    check("... another unit, no row of loans, a quarter for a year: refused",
          "expected Statistics Iceland's THJ05181 in Million ISK" in raised(lambda: is_data.parse_statice(table(unit={"0": "Percent of GDP"}), "THJ05181"))
          and "no row of loans" in raised(lambda: is_data.parse_statice(table(rows={"3": "34x4 Loans"}), "THJ05181"))
          and "expected years" in raised(lambda: is_data.parse_statice(table(years={"1998": "1998Q1"}), "THJ05181")))

    asked: list[str] = []
    fails: list[str] = []

    def post(url: str, payload: dict, **_words) -> object:
        name = url.rsplit("/", 1)[1].removesuffix(".px")
        asked.append(name)
        if name in fails:
            raise http.SourceRefused("Statistics Iceland refused the request (429)")
        assert payload["response"] == {"format": "json-stat2"} and url.startswith("https://px.hagstofa.is/pxen/api/v1/en/"), (url, payload)
        return type("Answer", (), {"json": staticmethod(lambda: synthetic_sources.statice(name))})

    def run() -> dict[str, bake.SeriesBake]:
        asked.clear()
        baked.forget_read_files()
        with contextlib.redirect_stdout(io.StringIO()):
            made = bake.bake_statice_history(accept_withdrawn=True)
        baked.forget_read_files()
        return {result.code: result for result in made}

    def files() -> dict[str, bytes]:
        return {path.stem: path.read_bytes() for path in (baked.DATA_FOLDER / "statice").glob("*.csv")}

    tables = ["THJ05181", "THJ05281", "THJ05381"]
    kept = baked.DATA_FOLDER, is_data.statice_post, http._cached
    try:
        baked.DATA_FOLDER = folder / "iceland_made_up"
        is_data.statice_post = post
        made = run()
        check("its bake: three tables, one request each", asked == tables and set(made) == set(bake.statice_baked_codes()) and all(result.written for result in made.values()), (asked, [result.error for result in made.values() if result.error]))
        check("... each file naming the source of the figures added up, its licence and that the sum is the program's",
              len(files()) == 3 and all(all(word in text for word in (b"Statistics Iceland", b"CC BY 4.0", b"worked out by ratesplot")) for text in files().values()), sorted(files()))
        before = files()
        fails.append("THJ05281")
        made = run()
        check("... a table refused keeps its file, the others asked all the same, unchanged", asked == tables and files() == before and {code for code, result in made.items() if result.error} == {"THJ05281.DEBT"}, asked)
        http._cached = lambda key, download: synthetic_sources.synth(key)
        with contextlib.redirect_stdout(io.StringIO()):
            made = {result.code: result for result in bake.bake_imf_history(accept_withdrawn=True) if result.code.startswith("ISL.")}
        baked.forget_read_files()
        older = {code: baked.read_series("imf", code) for code in (is_data.IS_OLDER_DEBT_KEY, is_data.IS_OLDER_GDP_KEY)}
        check("its series of the IMF's, all baked: debt to 1997 and GDP to 1994, the years after them and the forecasts left out", set(made) == {key for keys in is_data.IS_IMF_READ.values() for key in keys} and all(result.written for result in made.values())
              and [(values.index[0].year, values.index[-1].year) for values in older.values()] == [(1982, 1997), (1980, 1994)], {code: (values.index[0], values.index[-1]) for code, values in older.items()})
    finally:
        baked.DATA_FOLDER, is_data.statice_post, http._cached = kept
        baked.forget_read_files()

    # The time between two requests, and a refusal, by the clock and a session made up.
    clock, slept, answers = [1000.0], [], [200, 200, 429]
    session = type("Session", (), {"post": lambda _self, url, **_words: type("Answer", (), {"status_code": answers.pop(0), "raise_for_status": lambda _self: None})()})()
    kept = http.STATICE_SESSION, http._statice_last, http.time, http.log_download

    def sleep(seconds: float) -> None:
        slept.append(round(seconds, 3))
        clock[0] += seconds

    try:
        http.STATICE_SESSION, http._statice_last, http.log_download = session, -float("inf"), lambda *_a, **_k: None
        http.time = type("Clock", (), {"monotonic": staticmethod(lambda: clock[0]), "sleep": staticmethod(sleep), "perf_counter": staticmethod(time.perf_counter), "time": staticmethod(time.time)})
        http.statice_post("https://px.hagstofa.is/a", {})
        clock[0] += 3.0
        http.statice_post("https://px.hagstofa.is/b", {})
        refused = raised(lambda: http.statice_post("https://px.hagstofa.is/c", {}))
    finally:
        http.STATICE_SESSION, http._statice_last, http.time, http.log_download = kept
    check("two requests to it eight seconds apart at the least; a 429 a refusal, asked once", slept == [5.0, 8.0] and refused == "Statistics Iceland refused the request (429)" and not answers, (slept, refused))

    debt, gdp = (baked.read_series("imf", code) for code in (is_data.IS_OLDER_DEBT_KEY, is_data.IS_OLDER_GDP_KEY))
    check("in the files: the IMF's debt 1982 to 1997, its GDP 1980 to 1994, every year", list(debt.index.year) == list(range(1982, 1998)) and list(gdp.index.year) == list(range(1980, 1995)), (list(debt.index.year), list(gdp.index.year)))
    codes = {path.stem: baked.read_series("statice", path.stem) for path in (baked.DATA_FOLDER / "statice").glob("*.csv")}
    whole = codes.get(is_data.GENERAL_DEBT)
    check("... Statistics Iceland's three debts from 1998, every year, the state's Housing Financing Fund in them from 1999, and its licence beside them",
          set(codes) == set(is_data.STATICE_SERIES) and all(list(values.index.year) == list(range(1998, values.index[-1].year + 1)) for values in codes.values())
          and whole.iloc[0] == 265_216e6 and whole.iloc[1] > 1.8 * whole.iloc[0] and (baked.DATA_FOLDER / "statice" / "LICENCE.txt").exists(), None if whole is None else whole.head(2).to_dict())
    given = baked.read_series("imf", is_data.IS_REAL_YIELD_KEY)
    given = given.set_axis(given.index.to_period("M").start_time)
    copy = baked.read_series("fred", is_data.IS_REAL_YIELD_OECD_SERIES)
    with contextlib.redirect_stdout(io.StringIO()), baked.chart_ending(pd.Timestamp("1950-01-01")):
        drawn = is_data._real_yield()
    wrong = is_data.REAL_YIELD_FROM_OECD
    apart = (given - copy).dropna()
    # Three other months are 0.9 apart (1992-06, 1993-07 and 1993-08), where the OECD's stands out from the months beside it, not the IMF's.
    check("its real yield: the seven months the IMF gives three points too high, there alone, drawn at the OECD's figures", ((given[wrong] - copy[wrong] - 3.0).abs() < 0.35).all() and (drawn[wrong] == copy[wrong]).all()
          and (apart.drop(wrong).abs() < 1.0).all(), apart[apart.abs() > 0.5].round(2).to_dict())
    check("... 2025-10, a fraction for a percentage, in the file and not drawn; the nine months the IMF lacks missing; every other month its own", given["2025-10-01"] < 0.05 and pd.Timestamp("2025-10-01") not in drawn.index
          and not len(drawn.loc["2022-09":"2023-05"]) and drawn.drop(wrong).equals(given.drop(wrong.union(is_data.REAL_YIELD_BLANKS)).rename(drawn.name).rename_axis(drawn.index.name)), len(drawn))


def main() -> int:
    # GitHub's daily job runs this between its bake and its publishing, and installs no matplotlib: with the command line's module
    # imported here (2026-12-27) the step failed, and that day's values were not published.
    drawing = sorted(name for name in ("matplotlib", "PIL", "streamlit") if sys.modules.get(name))
    check("nothing imported here that the daily job has not installed: no matplotlib", not drawing, drawing)
    check_files()
    check_stopped_declared()
    check_euro_reads_listed()
    with tempfile.TemporaryDirectory(prefix="ratesplot_check_baked_") as temporary:
        check_written(Path(temporary))
        check_join(Path(temporary))
        check_bis_bulk(Path(temporary))
        check_prime_by_days()
        check_treasury_statements(Path(temporary))
        check_rbi(Path(temporary))
        check_alberta(Path(temporary))
        check_mofcn(Path(temporary))
        check_banxico(Path(temporary))
        check_brazil(Path(temporary))
        check_switzerland(Path(temporary))
        check_sweden(Path(temporary))
        check_new_zealand(Path(temporary))
        check_iceland(Path(temporary))
        check_central_europe(Path(temporary))
        check_european_union()
    check_report()
    passed = sum(RESULTS)
    print(f"[baked] {passed} of {len(RESULTS)} checks passed")
    return 0 if passed == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
