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
  last kept; a file without a series read, refused.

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
import sys
import tempfile
import threading
import zipfile
from pathlib import Path
from typing import Callable

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ratesplot import au_data, bake, baked, bis_data, cdn_data, config, de_data, dk_data, euro_data, imf_data, in_data, jp_data, latest, metals, no_data, payments, rates, uk_data, us_data  # noqa: E402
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
    files = sorted(baked.DATA_FOLDER.glob("*/*.csv"))
    problems = []
    for path in files:
        try:
            values = baked.parse_series(path.read_text(encoding="utf-8"), path.stem)
            if values.count() == 0:
                problems.append(f"{path.name}: no values")
        except Exception as exc:
            problems.append(f"{path.name}: {exc}")
    check(f"every baked file reads in the bake's form ({len(files)} files)", bool(files) and not problems, problems)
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
        ("Statistics Denmark", dk_data.STATBANK_BAKED_SOURCE, bake.statbank_baked_codes()),
        ("U.S. Treasury", latest.TREASURY_BAKED_SOURCE, bake.treasury_baked_codes()),
        ("BIS", bis_data.BIS_BAKED_SOURCE, bake.bis_baked_codes()),
        ("Statistics Norway", no_data.SSB_BAKED_SOURCE, bake.ssb_baked_codes()),
        ("Ministry of Finance", jp_data.MOF_BAKED_SOURCE, bake.mof_baked_codes()),
        ("Bank of Japan", jp_data.BOJ_BAKED_SOURCE, bake.boj_baked_codes()),
        ("IMF", imf_data.IMF_BAKED_SOURCE, bake.imf_baked_codes()),
        ("Reserve Bank of Australia", au_data.RBA_BAKED_SOURCE, bake.rba_baked_codes()),
        ("Reserve Bank of Australia (old history)", au_data.RBA_HISTORY_SOURCE, bake.rbahist_baked_codes()),
        ("ABS", au_data.ABS_BAKED_SOURCE, bake.abs_baked_codes()),
        ("ABS spreadsheets", au_data.ABS_SHEETS_SOURCE, bake.absxl_baked_codes()),
        ("Frankfurter", metals.FRANKFURTER_BAKED_SOURCE, bake.frankfurter_baked_codes()),
        ("World Bank", metals.WORLD_BANK_BAKED_SOURCE, bake.worldbank_baked_codes()),
        ("U.S. Geological Survey", metals.USGS_BAKED_SOURCE, bake.usgs_baked_codes()),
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
        **{(us_data.FRED_BAKED_SOURCE, nation.cpi_history_series): nation.cpi_history_stopped for nation in euro_data.EUROSTAT_NATIONS.values()},
        # Australia's quarterly consumer price index, stopped with 2025-Q3 (batch 14.3).
        (au_data.ABS_BAKED_SOURCE, au_data.abs_code(*au_data.ABS_CPI_QUARTERLY)): au_data.ABS_CPI_STOPPED,
        # The Danish overnight rate's trial, which DESTR took the place of (batch 14.3, decision 212).
        (dk_data.STATBANK_BAKED_SOURCE, dk_data.PRE_DESTR): dk_data.PRE_DESTR_STOPPED,
        # India's older 10-year and older GDP on FRED (batch 14.3, decision 264).
        **{(us_data.FRED_BAKED_SOURCE, code): last for code, last in in_data.STOPPED.items()},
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

    by_eurostat = tuple(nation.geo for nation in nations.values() if nation.yield_history_from is not None or nation.convergence_yield)
    check(f"the euro nations whose 10-year reads Eurostat's convergence yield alike in euro_data and de_data "
          f"({', '.join(by_eurostat) or 'none'}; decisions 178 and 210)",
          by_eurostat == de_data.EURO_CONVERGENCE_YIELD_GEOS, {"euro_data": by_eurostat, "de_data": de_data.EURO_CONVERGENCE_YIELD_GEOS})
    with_state = tuple(nation.geo for nation in nations.values() if "p" in nation.level_sectors)
    check(f"the euro nations with a state level alike in euro_data and de_data ({', '.join(with_state) or 'none'}; decision 180)",
          with_state == de_data.EURO_STATE_LEVEL_GEOS, {"euro_data": with_state, "de_data": de_data.EURO_STATE_LEVEL_GEOS})
    pairs = [{"bop_item": item, "stk_flow": flow} for item in payments.EURO_PAYMENTS_ITEMS.values() for flow in payments.EURO_PAYMENTS_FLOWS]
    for nation in nations.values():
        levels = sorted({sector for sectors in nation.level_sectors.values() for sector in sectors})
        read = {
            "gov_10q_ggdebt": [{"sector": sector} for sector in (de_data.GENERAL_GOVERNMENT, *levels)],
            "gov_10q_ggnfa": [{"sector": de_data.GENERAL_GOVERNMENT}],
            "gov_10a_main": [{"sector": sector} for sector in levels],
            "namq_10_gdp": [{}], "namq_10_pe": [{}], "prc_hicp_minr": [{}],
            "bop_c6_q": pairs,
            # Eurostat's months hold none of some pairs for some nations (Spain's goods and services, decision 180; the
            # Netherlands' both pairs, decision 182).
            "bop_c6_m": [pair for pair in pairs if pair["bop_item"] not in de_data.EURO_MONTHS_MISSING.get(nation.geo, ())],
        }
        if nation.geo in by_eurostat:  # its 10-year before the OECD's (decision 178), or alone (210)
            read["irt_lt_mcby_m"] = [{}]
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

    kept = bake.bis_download, bake.bis_bulk_download, baked.DATA_FOLDER
    asked: list[str] = []

    def failing(key: str, start: pd.Timestamp | None = None) -> pd.Series:
        raise ConnectionError("503, refused by check_baked")

    def from_bulk(wanted: list[str]) -> dict[str, pd.Series]:
        asked.append(",".join(wanted))
        return bis_data.parse_bis_bulk(zipped(rows), wanted)

    try:
        baked.DATA_FOLDER = folder / "bulk"
        for code, (key, *_words) in bake._BIS_POLICY_RATES.items():  # the bake before: two days past the bulk file's last
            newer = series({"2026-12-02": 4.5, "2026-12-03": 4.75})
            baked.write_series(baked.data_file("bis", code), pd.concat([api[key], newer]).rename(code), "made up")
        baked.forget_read_files()
        bake.bis_download, bake.bis_bulk_download = failing, from_bulk
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            made = bake.bake_bis_history()
        check("its API failing: the bulk file asked for once, for every rate, a line a series saying so",
              asked == [",".join(keys)] and said.getvalue().count("read from its bulk file of WS_CBPOL instead") == len(keys), asked)
        check("... every file written, the bake's days after the bulk file's last kept",
              all(result.written and result.values == 5 and result.last == pd.Timestamp("2026-12-03") for result in made), [f"{result.code}: {result.values} values, {result.error or 'written'}" for result in made])
        asked.clear()
        bake.bis_download = lambda key, start=None: api[key]
        with contextlib.redirect_stdout(io.StringIO()):
            bake.bake_bis_history(folder / "from_api")
        check("its API answering: the bulk file not asked for", asked == [], asked)
    finally:
        bake.bis_download, bake.bis_bulk_download, baked.DATA_FOLDER = kept
        baked.forget_read_files()


def main() -> int:
    check_files()
    check_stopped_declared()
    check_euro_reads_listed()
    with tempfile.TemporaryDirectory(prefix="ratesplot_check_baked_") as temporary:
        check_written(Path(temporary))
        check_join(Path(temporary))
        check_bis_bulk(Path(temporary))
    check_report()
    passed = sum(RESULTS)
    print(f"[baked] {passed} of {len(RESULTS)} checks passed")
    return 0 if passed == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
