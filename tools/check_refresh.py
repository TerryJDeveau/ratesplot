#!/usr/bin/env python3
"""Check the automatic refresh (``ratesplot/refresh.py``, batch 11.3) where no window is needed.

* the rule for when a refresh can bring nothing new
  (``PlotConfig.refresh_brings_nothing``): the quotes off, an End before
  today, no quoted yield on any chart shown (the spreads count);
* the markets' hours (``refresh.in_market_hours``), each chart's in its own
  zone, a chart without quoted yields not counted;
* the quotes a refresh compares (``latest.quote_state``): those a drawing
  takes, the next day's session and a day after the chart's end left out;
* whether each tick draws again (``refresh.Ticker``): always within market
  hours; outside them at the first tick, then only when a quote has changed;
  never when the feed does not answer;
* the saved files (``export.SavedFiles``, batch 33's rule for every save):
  written through a temporary file swapped in; a file the job wrote
  replaced without a word; one already there that it did not write, or one
  another program holds, kept and the new one written under the next free
  name, "_n" (n from 1, or counted on from a name's own one or two digits),
  and said; that name kept until it too is held; a name picked in the
  window's dialog replaced; the name the dialog offers; nothing left open;
* the command line (``cli.main``, ``cli.keep_saving``): a refresh that can
  bring nothing new says so and draws once; otherwise the console line about
  Ctrl-C, a file written at each tick that is due, none at one that is not,
  and the end on Ctrl-C or when an End given as today has passed;
* a plain window's refresh (``plotting._refresher``, ``refresh.attach``): what
  Refresh does at a tick that is due, nothing at one that is not, the end when
  nothing new can come; the hover read-out taken off and given again
  (``hover.detach``).

No network: the feed, the drawing and the clock are stood in for. The
window's and the page's timers are checked by ``tools/verify_gui.py`` (group
``auto_refresh``) and ``tools/verify_web.py``.

Usage (from the project root)::

    python tools/check_refresh.py
    python tools/check_refresh.py --keep   # a failed check keeps the run's temporary folders

Exit code 1 on any FAIL. The run's two folders in Temp are removed at its end, and
``ratesplot_…`` folders more than a day old at its start (``tools/temp_folders.py``, batch 41.1).
"""

from __future__ import annotations

import contextlib
import io
import os
import sys
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]

import verify_charts  # noqa: E402,F401  (unused but first: it sets the Agg backend before pyplot is imported)

del verify_charts
import temp_folders  # noqa: E402
import matplotlib.dates as mdates  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import requests  # noqa: E402
from matplotlib.backends.backend_agg import FigureCanvasAgg  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402

import ratesplot  # noqa: E402
from ratesplot import cli, compare, export, hover, http, latest, plotting, refresh  # noqa: E402
from ratesplot.config import DATE_COLUMN, MARKET_TIMEZONE, PlotConfig  # noqa: E402
from ratesplot.version import version_text  # noqa: E402

TODAY = pd.Timestamp.today().normalize()


def config(*tokens: str) -> PlotConfig:
    return cli.parse_args(["--no-gui", *tokens])


def at(text: str) -> pd.Timestamp:
    """A moment, written in Toronto's time."""
    return pd.Timestamp(text, tz="America/Toronto").tz_convert("UTC")


def quote(last: str, when: str, change: str = "+0.010") -> dict:
    return {"last": last, "last_time": when, "change": change}


def check_rule(check) -> None:
    """When a refresh can bring nothing new."""
    check("the defaults: a refresh can bring something", config("--au").refresh_brings_nothing is None)
    check("the quotes off: nothing", "--no-cur" in (config("--au", "--no-cur").refresh_brings_nothing or ""))
    yesterday = f"-e:{TODAY - pd.Timedelta(days=1):%Y-%m-%d}"
    check("an End before today: nothing", "before today" in (config("--au", yesterday).refresh_brings_nothing or ""))
    check("an End of today: something", config("--au", f"-e:{TODAY:%Y-%m-%d}").refresh_brings_nothing is None)
    check("an End after today: something", config("--au", f"-e:{TODAY + pd.Timedelta(days=30):%Y-%m-%d}").refresh_brings_nothing is None)
    check("no yield: nothing", "no chart" in (config("--au", "--no-yield").refresh_brings_nothing or ""))
    check("no yield, a spread: something", config("--au", "--no-yield", "--sp").refresh_brings_nothing is None)
    check("Canada's 7-year alone, which has no quote: nothing", config("--au", "-c", "--yields:7").refresh_brings_nothing is not None)
    check("the U.S.'s none, Canada's own: something", config("--au", "--us:yields:none").refresh_brings_nothing is None)
    check("both nations' none: nothing", config("--au", "-c", "-u", "--us:yields:none", "--cdn:yields:none").refresh_brings_nothing is not None)
    every_uk = config("--au", "--na:gb", "--yields:1m,3m,1,2,3,5,7,10,20,30,r30").quoted_columns("uk")
    check("the UK alone: its eight quoted, no repo rate for a bill", every_uk == ("1-Year", "2-Year", "3-Year", "5-Year", "7-Year", "10-Year", "20-Year", "30-Year"), every_uk)
    check("… its 10-year at the factory settings", config("--au", "--na:gb").quoted_columns("uk") == ("10-Year",))


def check_hours(check) -> None:
    """The markets' hours, each chart's in its own zone."""
    both = config("-c", "-u")
    check("Tuesday 10:00 Toronto: within", refresh.in_market_hours(both, at("2026-10-27 10:00")))
    check("Tuesday 16:59 Toronto: within", refresh.in_market_hours(both, at("2026-10-27 16:59")))
    check("Tuesday 17:00 Toronto: outside", not refresh.in_market_hours(both, at("2026-10-27 17:00")))
    check("Tuesday 07:59 Toronto: outside", not refresh.in_market_hours(both, at("2026-10-27 07:59")))
    check("… within for the factory settings' nations, the UK's market open", refresh.in_market_hours(config(), at("2026-10-27 07:59")))
    check("Saturday noon: outside", not refresh.in_market_hours(both, at("2026-10-31 12:00")))
    uk = config("--na:gb")
    check("the UK at 04:00 Toronto, 08:00 London: within", refresh.in_market_hours(uk, at("2026-10-27 04:00")))
    # Europe's clocks went back on 2026-10-25, North America's on 2026-11-01: London is 4 hours ahead this week.
    check("the UK at 13:30 Toronto, 17:30 London: outside", not refresh.in_market_hours(uk, at("2026-10-27 13:30")))
    check("the UK with Canada at 13:30 Toronto: within, Canada's", refresh.in_market_hours(config("--na:gb,ca"), at("2026-10-27 13:30")))
    check("Canada shown without yields, the UK with: the UK's hours alone",
          not refresh.in_market_hours(config("--na:gb,ca", "--cdn:yields:none"), at("2026-10-27 13:30")))


def check_quote_state(check) -> None:
    """The quotes a refresh compares: those a drawing takes."""
    answers: dict[str, dict] = {}
    original = latest.fetch_quotes
    asked: list[str] = []

    def fetch(country, columns=None):
        asked.append(country)
        return {column: answers.get(country, {}).get(column) for column in columns}

    latest.fetch_quotes = fetch
    try:
        today = f"{TODAY:%Y-%m-%d}"
        # At today's offset in market time: with -0400 written here, 17:05 read as 16:05 once daylight time ended.
        answers["us"] = {
            "3-Month": quote("3.900%", pd.Timestamp(f"{today} 10:00", tz=MARKET_TIMEZONE).isoformat()),
            "2-Year": quote("3.500%", pd.Timestamp(f"{today} 17:05", tz=MARKET_TIMEZONE).isoformat()),  # the next day's session
            "10-Year": None,
            "30-Year": {"last": "4.6%"},  # no time: unusable
        }
        state = latest.quote_state(config("-u", "--yields:3m,2,10,30"))
        check("the U.S.: one request", asked == ["us"], asked)
        check("the usable quote kept, the next session's and the unusable left out",
              [item[0] for item in state] == ["US3M"], state)
        asked.clear()
        state = latest.quote_state(config("-u", "--yields:3m,2,10,30", f"-e:{TODAY - pd.Timedelta(days=1):%Y-%m-%d}"))
        check("a quote after the chart's end left out", state == (), state)
        asked.clear()
        latest.quote_state(config("--na:ca,us,gb", "--cdn:yields:none"))
        check("only the nations shown with quoted yields asked", asked == ["us", "uk"], asked)
    finally:
        latest.fetch_quotes = original


def check_treasury_at_new_year(check) -> None:
    """The Treasury's yields in the first days of a year, its file not there yet (404 on 2027-01-02): the last days of the year before all the same."""
    original, asked = latest.latest_get, []

    def get(url, params=None, *, missing_ok=False, **_rest):
        year = params["field_tdr_date_value"]
        asked.append(year)
        if year == 2027:
            if missing_ok:
                return None
            raise requests.HTTPError("404 Client Error: Not Found")
        return SimpleNamespace(text='Date,"10 Yr"\n12/31/2026,4.50\n12/30/2026,4.40\n12/29/2026,4.30\n')

    latest.latest_get = get
    try:
        line = config("-u", "--yields:10", "-s:2026-06-01", "-e:2027-01-02")
        days = latest.treasury_yields_after(pd.Timestamp("2026-12-29"), line, ["10-Year"])
        check("both years asked for, the old year's last days kept", asked == [2026, 2027] and list(days["10-Year"]) == [4.4, 4.5], (asked, days))
        try:
            latest.treasury_yields_after(pd.Timestamp("2027-01-01"), line, ["10-Year"])
            refused = False
        except requests.HTTPError:
            refused = True
        check("the file of a year FRED has days of must be there", refused)
    finally:
        latest.latest_get = original


def check_joined_to_quotes(check) -> None:
    """A yield's line, and a spread's, run on to the quote of the moment however late the source is (2027-01-02, the UK's yields a fortnight late), by a line that gives no figure for the days between, the quote itself read by the hover read-out; every other long gap a break.

    Every source is this many days late whatever weekday today is: the last day published is the last working day
    before, up to two days sooner.
    """
    days = pd.bdate_range(TODAY - pd.Timedelta(days=800), TODAY - pd.Timedelta(days=1))
    days = days[(days < days[330]) | (days > days[345])].rename(DATE_COLUMN)  # three weeks without a figure, long ago
    steps = np.arange(len(days))
    whole = pd.DataFrame({"2-Year": 4.0 + np.sin(steps / 9), "10-Year": 4.5 + np.sin(steps / 7), "20-Year": 5.0 + np.sin(steps / 5)}, index=days)

    def british(late: int) -> pd.DataFrame:
        """The UK's yields to ``late`` days ago at the latest, the 20-year's to three months before the others'."""
        frame = whole.loc[:TODAY - pd.Timedelta(days=late)].copy()
        frame.loc[frame.index[-60]:, "20-Year"] = float("nan")
        return frame

    def drawn(key: str, *tokens: str, uk: int = 1, us: int = 1, quoted: dict[str, int] | None = None) -> tuple[Figure, PlotConfig]:
        """The chart ``key`` of made-up yields, the UK's ``uk`` days late and the U.S.' ``us`` (0: with a figure for today, so no quote), each quoted today or the days of ``quoted`` ago; nothing asked of any source."""
        wanted = config("--na:gb,us", "--yields:2,10,20", "--spreads:10y-2y", f"-s:{TODAY - pd.Timedelta(days=420):%Y-%m-%d}", f"-e:{TODAY:%Y-%m-%d}", *tokens)
        american = whole.loc[:TODAY - pd.Timedelta(days=max(us, 1))] if us else pd.concat([whole, whole.iloc[[-1]].set_axis([TODAY]) + 0.2]).rename_axis(DATE_COLUMN)

        def quotes(country: str, columns=None) -> dict:
            when = pd.Timestamp(f"{TODAY - pd.Timedelta(days=(quoted or {}).get(country, 0)):%Y-%m-%d} 10:00", tz=MARKET_TIMEZONE).isoformat()
            return {column: quote("4.200%" if column != "2-Year" else "3.900%", when) for column in columns}

        original = latest.fetch_quotes, latest.treasury_yields_after, plotting.fetch_uk_yields, plotting.fetch_us_yields, http.log_download
        latest.fetch_quotes, latest.treasury_yields_after = quotes, lambda *_asked: pd.DataFrame()
        plotting.fetch_uk_yields, plotting.fetch_us_yields = lambda _config: british(uk), lambda _config: american.reset_index()
        http.log_download = lambda *_asked, **_how: (_ for _ in ()).throw(ConnectionError("no network in this check"))
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                return (compare.build_figure(wanted) if key == "compare" else plotting.build_figure(next(each for each in plotting.COUNTRIES if each.key == key), wanted)), wanted
        finally:
            latest.fetch_quotes, latest.treasury_yields_after, plotting.fetch_uk_yields, plotting.fetch_us_yields, http.log_download = original

    def published(late: int) -> pd.Timestamp:
        """The last day a source that many days late has."""
        return whole.loc[:TODAY - pd.Timedelta(days=late)].index[-1]

    def curve_of(figure: Figure, name: str):
        """The line of the curve exported as ``name``, and its points by their days."""
        line = next(line for axes in figure.axes for line in axes.get_lines() if (export.series_of(line) or ("",))[0].startswith(name))
        x, y = np.asarray(line.get_xydata(), dtype=float).T
        return line, pd.Series(y, index=pd.DatetimeIndex(mdates.num2date(x)).tz_localize(None))

    def stretch(figure: Figure, name: str, late: int, to: pd.Timestamp = TODAY) -> tuple[int, list[float], list[float], str, str, int]:
        """Of the curve ``name``, its source ``late`` days late and its next figure at ``to``: how many figures it has between the two days; its figures on them; the heights of the line drawn across in its look (none: []); what the read-out says with the pointer on ``to``, and halfway across; and the points the page's script has of that last figure's run."""
        line, points = curve_of(figure, name)
        known, last = points.dropna(), published(late)
        ends = [round(float(known[day].iloc[0]) if isinstance(known.get(day), pd.Series) else float(known.get(day, float("nan"))), 9) for day in (last, to)]
        across = [np.round(np.asarray(other.get_ydata(), dtype=float), 9).tolist() for axes in figure.axes for other in axes.get_lines()
                  if other.get_label() == "_quote" and other.get_color() == line.get_color() and other.get_linewidth() == line.get_linewidth()]
        figure.canvas.draw()
        lines = hover.chart_lines(figure)

        def read(day: float, height: float) -> str:
            x, y = line.axes.transData.transform((day, height))
            found = lines.reading(float(x), float(figure.bbox.height - y), hover.REACH_PX)
            return next((f"{each.value}, {each.when}" for each in (found.each if found else ()) if each.name.startswith(name)), "")

        first, second = mdates.date2num(last), mdates.date2num(to)
        sent = next(curve for curve in hover.payload(lines)["curves"] if curve["name"].startswith(name))["runs"][-1]
        return (int(((known.index > last) & (known.index < to)).sum()), ends, sum(across, []), read(second, ends[1]) if np.isfinite(ends[1]) else "", read((first + second) / 2, sum(ends) / 2) if np.isfinite(ends).all() else "",
                len(sent["d"]) if sum(sent["d"]) == (to - pd.Timestamp("1970-01-01")).days else 0)

    def joined(figure: Figure, name: str, late: int, to: pd.Timestamp = TODAY, *, quoted: bool = True) -> bool:
        """Whether the curve runs on to ``to`` by a line across and no figure between, its last figure alone read, on the day, with the quote's time where that is a quote's."""
        between, ends, across, said, halfway, sent = stretch(figure, name, late, to)
        return between == 0 and bool(np.isfinite(ends).all()) and across == ends and f", {to:%Y-%m-%d}" in said and ("intraday" in said) == quoted and halfway == "" and sent >= 2

    def saved_between(figure: Figure, wanted: PlotConfig, key: str, name: str, late: int) -> list[float | None]:
        """What a data file has for the curve ``name`` on the days between."""
        data = export.chart_data(figure, wanted, key)
        place = next(place for place, each in enumerate(data.names) if each.startswith(name))
        return [row[place] for day, row in zip(data.dates, data.values) if published(late) < day < TODAY]

    chart, wanted = drawn("uk", uk=15)
    names = ("2-Year", "10-Year", "10Y")
    check("fifteen days late: a yield's line, and the spread's, joined to the quote by a line of their own look, no figure on the days between, the read-out giving the quote and its time at the end", all(joined(chart, name, 15) for name in names), [stretch(chart, name, 15) for name in names])
    check("... not one that had ended three months before: that gap is its own", stretch(chart, "20-Year", 15)[2] == [] and stretch(chart, "20-Year", 15)[0] == 0, stretch(chart, "20-Year", 15))
    blank = curve_of(chart, "10-Year")[1]
    blank = blank.index[blank.isna()]
    check("... the weeks without a figure long ago still a break", len(blank) == 2 and blank[0] < published(15) - pd.Timedelta(days=200), blank)
    american, wanted = drawn("us", us=15)
    saved = [saved_between(american, wanted, "us", name, 15) for name in names]
    check("the U.S. yields the same, whose rows are FRED's: joined, read at the quote, and nothing on the days between in a data file", all(joined(american, name, 15) for name in names) and all(set(each) <= {None} for each in saved), ([stretch(american, name, 15) for name in names], saved))
    chart, wanted = drawn("uk", "--ttm", uk=15)
    check("under --ttm its changes the same: no value between, the line across from the last day's change to the quote's own", joined(chart, "10-Year", 15) and joined(chart, "10Y", 15), [stretch(chart, name, 15) for name in ("10-Year", "10Y")])
    figure, wanted = drawn("compare", "--com:10y", uk=15)
    saved = saved_between(figure, wanted, "compare", "United Kingdom", 15)
    check("compared with the U.S., published to yesterday: joined, and blank in a data file on each of the days between", joined(figure, "United Kingdom", 15) and len(saved) >= 9 and set(saved) == {None} and None not in saved_between(figure, wanted, "compare", "United States", 15), (stretch(figure, "United Kingdom", 15), saved))
    for what, tokens, late in (("the U.S. less the UK, unknown on those days for the UK's sake", ("--com:10y", "--base:gb"), {}), ("... where the U.S. has its own figure for today, and no quote", ("--com:10y", "--base:gb"), {"us": 0}),
                               ("... so under --ttm", ("--com:10y", "--base:gb", "--ttm"), {"us": 0}), ("... and the spreads", ("--com:10y-2y", "--base:gb"), {"us": 0})):
        figure, wanted = drawn("compare", *tokens, uk=15, **late)
        check(f"{what}: joined, and blank", joined(figure, "United States", 15) and set(saved_between(figure, wanted, "compare", "United States", 15)) == {None}, stretch(figure, "United States", 15))
    before = TODAY - pd.Timedelta(days=3)
    for base, name in (("us", "United Kingdom"), ("gb", "United States")):
        figure, wanted = drawn("compare", "--com:10y", f"--base:{base}", uk=20, quoted={"uk": 3})
        check(f"the UK's quote three days older than the U.S.', {base} the base: joined to the last day both have", joined(figure, name, 20, before, quoted=False), stretch(figure, name, 20, before))
    figure, wanted = drawn("uk", uk=8)
    points = curve_of(figure, "10-Year")[1]
    check("eight days late, ten at most over a weekend: the line's next point, as any day's", stretch(figure, "10-Year", 8)[2] == [] and not points.iloc[-3:].isna().any() and points.index[-1] == TODAY, points.iloc[-3:])


def check_ticker(check) -> None:
    """Whether each tick draws again."""
    states = iter([("A",), ("A",), ("B",), ("B",)])
    original = refresh.quote_state
    refresh.quote_state = lambda _config: next(states)
    shown = config("-u")
    ticker = refresh.Ticker()

    def due(when: str) -> bool:
        with contextlib.redirect_stdout(io.StringIO()):
            return ticker.due(shown, at(when))

    try:
        check("within market hours: due, the feed not asked", due("2026-10-27 10:00"))
        check("the first tick outside: due", due("2026-10-27 18:00"))
        check("outside, the same quotes: not due", not due("2026-10-27 18:05"))
        check("outside, a quote changed: due", due("2026-10-27 18:10"))
        check("within again: due", due("2026-10-28 09:00"))
        check("outside after it: due again at first", due("2026-10-28 17:30"))

        def down(_config):
            raise ConnectionError("no answer")

        refresh.quote_state = down
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            due = refresh.Ticker().due(shown, at("2026-10-27 18:00"))
        check("the feed down: not due, with a warning", not due and "Warning: intraday quotes unavailable" in printed.getvalue(),
              printed.getvalue())
    finally:
        refresh.quote_state = original


def check_saved_files(check) -> None:
    """The saved files (batches 11.3, 33): a temporary file swapped in; a file this job wrote replaced, any other kept and "_n" written."""
    folder = temp_folders.make("check_refresh")
    files = export.SavedFiles()
    target = str(folder / "rates_ca.png")

    def write(saving: export.SavedFiles, data: bytes, name: str = target, chosen: bool = False) -> tuple[str, str]:
        """The name written, and what was said."""
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            return saving.write(name, data, chosen=chosen), printed.getvalue()

    first, said = write(files, b"one")
    check("a new file: under its name, nothing said", first == target and Path(target).read_bytes() == b"one" and not said,
          (first, said))
    first, said = write(files, b"two")
    check("written again by the same job: replaced without a word", first == target and Path(target).read_bytes() == b"two"
          and not said, (first, said))

    # The case Terry met (2026-10-28): --save:a.xlsx over the a.xlsx of an earlier run.
    workbook = str(folder / "a.xlsx")
    Path(workbook).write_bytes(b"an earlier run's")
    run = export.SavedFiles()
    written, said = write(run, b"this run's", workbook)
    check("a file there the job did not write: kept, the new one a_1, and said", written == str(folder / "a_1.xlsx")
          and Path(workbook).read_bytes() == b"an earlier run's"
          and said == f"  {workbook} is already there; written as {written}.\n", (written, said))
    again, said = write(run, b"refreshed", workbook)
    check("the run's next refresh: a_1 replaced without a word", again == written and Path(written).read_bytes() == b"refreshed"
          and not said, (again, said))
    third, said = write(export.SavedFiles(), b"a third run's", workbook)
    check("another run: a and a_1 there, so a_2, both named", third == str(folder / "a_2.xlsx")
          and f"{workbook}, {written} are already there" in said, (third, said))
    (folder / "a_3.xlsx").write_bytes(b"numbered by hand")
    counted, said = write(export.SavedFiles(), b"mine", str(folder / "a_3.xlsx"))
    check("a name ending in _3: counted on, a_4", counted == str(folder / "a_4.xlsx")
          and (folder / "a_3.xlsx").read_bytes() == b"numbered by hand", counted)
    (folder / "a_99.xlsx").write_bytes(b"two digits")
    check("a_99 there: counted on past it, a_100", write(export.SavedFiles(), b"mine", str(folder / "a_99.xlsx"))[0]
          == str(folder / "a_100.xlsx"))
    # The program's own names end in a date or a time: never counted on from them.
    chart = folder / "cdn_rates_1981-09-01_2026-09-29.png"
    chart.write_bytes(b"theirs")
    check("a chart's name ending in its date: _1 added, the date left alone",
          write(export.SavedFiles(), b"mine", str(chart))[0] == str(folder / "cdn_rates_1981-09-01_2026-09-29_1.png"))
    log = folder / "ratesplot_log_2026-10-28_1507.txt"
    log.write_bytes(b"theirs")
    check("the log's name ending in its time (four digits): _1 added",
          write(export.SavedFiles(), b"mine", str(log))[0] == str(folder / "ratesplot_log_2026-10-28_1507_1.txt"))
    dated = folder / "report_20261028.xlsx"
    dated.write_bytes(b"theirs")
    check("a date without dashes (eight digits): _1 added, never the next day's",
          write(export.SavedFiles(), b"mine", str(dated))[0] == str(folder / "report_20261028_1.xlsx"))
    names = {
        "a.xlsx": "a_1.xlsx", "a_9.xlsx": "a_10.xlsx", "a_007.xlsx": "a_008.xlsx",
        "a_2026.xlsx": "a_2026_1.xlsx", "a_0001.xlsx": "a_0001_1.xlsx", "a_9999.xlsx": "a_9999_1.xlsx",
        "a_999.xlsx": "a_01000.xlsx", "a_01000.xlsx": "a_01001.xlsx", "a_09999.xlsx": "a_10000.xlsx",
        "a_99999.xlsx": "a_0100000.xlsx", "a_261028.xlsx": "a_261028_1.xlsx", "a_9999999.xlsx": "a_010000000.xlsx",
        "a_b_.xlsx": "a_b__1.xlsx", "_3.xlsx": "_3_1.xlsx", "a.b_3.xlsx": "a.b_4.xlsx",
        str(folder / "_3.xlsx"): str(folder / "_3_1.xlsx"), str(folder / "run_7" / "12.xlsx"): str(folder / "run_7" / "12_1.xlsx"),
    }
    after = {name: export.next_path(name) for name in names}
    check("the name after each: four, six and eight digits never counted on, a number reaching one of them given a zero",
          after == names, {name: next_name for name, next_name in after.items() if next_name != names[name]})

    # A name picked in the window's Save As dialog, which asked before replacing it.
    picked = folder / "picked.png"
    picked.write_bytes(b"theirs")
    window = export.SavedFiles()
    check("a name picked and confirmed: replaced under its name",
          write(window, b"mine", str(picked), chosen=True)[0] == str(picked) and picked.read_bytes() == b"mine")
    check("and counted as the window's", window.wrote(str(picked)) and window.wrote(str(picked).upper()))
    check("the dialog offers a name no file has: the window's own counts as taken",
          window.free_path(str(picked)) == str(folder / "picked_1.png")
          and window.free_path(str(folder / "new.png")) == str(folder / "new.png"))

    held = open(target, "rb")  # Python opens without sharing deletion: Windows refuses to replace it
    try:
        first, said = write(files, b"three")
        check("held by another program: written as _1, and said", first == str(folder / "rates_ca_1.png")
              and said == f"  Held by another program: {target}; written as {first} instead.\n", (first, said))
        check("the held file left as it was", Path(target).read_bytes() == b"two")
        chosen, said = write(window, b"picked", target, chosen=True)
        check("a name picked but held: the next free name, both said", chosen == str(folder / "rates_ca_2.png")
              and said == f"  Held by another program: {target}; {first} is already there; written as {chosen} instead.\n",
              (chosen, said))
    finally:
        held.close()
    check("the next refresh keeps _1, though the first is free again", write(files, b"four")[0] == first
          and Path(first).read_bytes() == b"four")
    held = open(first, "rb")
    try:
        second = write(files, b"five")[0]
    finally:
        held.close()
    check("_1 held too: _2 is there already (the window's), so _3", second == str(folder / "rates_ca_3.png")
          and (folder / "rates_ca_2.png").read_bytes() == b"picked", second)
    check("and _3 kept", write(files, b"six")[0] == second)
    check("no temporary file left", not list(folder.glob("*.tmp")), sorted(path.name for path in folder.iterdir()))
    check("no file held open: each can be removed", all(_removable(path) for path in folder.iterdir()))


def _removable(path: Path) -> bool:
    try:
        path.rename(path.with_suffix(path.suffix + ".moved"))
    except OSError:
        return False
    return True


def check_command_line(check) -> None:
    """The command line: drawn once where nothing new can come; otherwise written again until Ctrl-C."""
    saved: list[str] = []
    originals = (cli.save_charts, cli.resolve_start, cli.time.sleep, cli.Ticker, cli.forget_old_downloads)
    sleeps: list[float] = []
    plan: list[object] = []

    def save_charts(drawn, files=None):
        saved.append(drawn.save)
        return []

    def sleep(seconds):
        sleeps.append(seconds)
        step = plan.pop(0)
        if isinstance(step, BaseException):
            raise step

    class Ticker:
        def due(self, _config, now=None):
            return bool(plan.pop(0))

    cli.save_charts, cli.resolve_start, cli.time.sleep, cli.Ticker = save_charts, lambda drawn: drawn, sleep, Ticker
    cli.forget_old_downloads = lambda: "the latest quotes, and 0 download(s) over an hour old fetched again"
    try:
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            cli.main(["--au", "--no-cur", "--save:r.png", "-s:2020"])
        first = printed.getvalue().splitlines()[0] if printed.getvalue() else ""
        # The build is read from the checkout's .git folder; in a worktree .git is a file, and the program names none.
        shown = f"RatesPlot v{ratesplot.__version__}" + (", build: " if (ROOT / ".git").is_dir() else "")
        check("--save's first line: the version and the build, as --version prints them",
              first == f"RatesPlot {version_text()}" and first.startswith(shown), first)
        check("nothing new can come: said, drawn once", saved == ["r.png"] and "nothing new can come" in printed.getvalue()
              and "Ctrl-C" not in printed.getvalue(), printed.getvalue())

        saved.clear()
        plan[:] = [None, True, None, False, KeyboardInterrupt()]  # sleep, due, sleep, not due, Ctrl-C
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            cli.main(["--au:10", "--save:r.png", "-s:2020"])
        out = printed.getvalue()
        check("the console line: every 10 minutes, Ctrl-C ends it", "Automatic refresh every 10 minutes: press Ctrl-C to end it." in out, out)
        check("10 minutes between ticks", sleeps and all(seconds == 600 for seconds in sleeps), sleeps)
        check("written at the start and at the tick due, not at the other", saved == ["r.png", "r.png"], saved)
        check("ended by Ctrl-C, and said", "Automatic refresh ended (Ctrl-C)." in out, out)

        saved.clear()
        today = f"-e:{TODAY:%Y-%m-%d}"
        plan[:] = [None]
        reads = iter([config("--au", today, "--save:r.png"), config("--au", "-e:2020-01-02", "--save:r.png")])
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            cli.keep_saving(lambda: next(reads), export.SavedFiles(), [])
        check("an End given as today, now past: ended by itself, and said", "Automatic refresh ended: the End date" in printed.getvalue()
              and saved == [], printed.getvalue())
    finally:
        cli.save_charts, cli.resolve_start, cli.time.sleep, cli.Ticker, cli.forget_old_downloads = originals


def check_plain_window(check) -> None:
    """A plain window's refresh: what Refresh does at a tick that is due; the hover read-out given again."""
    prepared: list[PlotConfig] = []
    dropped: list[int] = []
    original = plotting.forget_old_downloads
    plotting.forget_old_downloads = lambda: dropped.append(1) or "3 dropped"

    def prepare(own):
        prepared.append(own)
        return "yields", "macro", "rates"

    class Due:
        def __init__(self, answer):
            self.answer = answer

        def due(self, _config, now=None):
            return self.answer

    try:
        shown = config("-u", "--au")
        check("no refresh asked for: none", plotting._refresher("us", prepare, None) is None)
        refreshed = plotting._refresher("us", prepare, lambda: shown)
        with contextlib.redirect_stdout(io.StringIO()):
            result = refreshed(Due(True))
        check("a tick due: the old downloads dropped, the chart prepared again, its own config last",
              dropped == [1] and result[:3] == ("yields", "macro", "rates") and result[3] == prepared[-1]
              and prepared[-1] == shown.for_nation("us"), result)
        check("a tick not due: nothing", refreshed(Due(False)) is None and len(prepared) == 1)
        past = plotting._refresher("us", prepare, lambda: replace(shown, end=pd.Timestamp("2020-01-02")))
        try:
            past(Due(True))
            ended = False
        except refresh.Ended:
            ended = True
        check("nothing new can come any more: ended", ended)

        # The window's side, on an Agg canvas (its timers never fire there): a tick's result drawn on its thread.
        figure = Figure()
        FigureCanvasAgg(figure)
        drawn: list[object] = []
        refresh.attach(figure, 5, lambda ticker: "the inputs", drawn.append)
        window = figure._ratesplot_refresh_window
        check("its timer every 5 minutes", window.timers[0].interval == 5 * 60_000, window.timers[0].interval)
        window.working = True
        with contextlib.redirect_stdout(io.StringIO()):
            window._work()
        window._poll()
        check("a result drawn on the window's thread", drawn == ["the inputs"] and not window.working)
        window.refreshed = lambda ticker: (_ for _ in ()).throw(refresh.Ended("the End date is past"))
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            window._work()
        window._poll()
        check("ended: said, nothing drawn", "Automatic refresh ended: the End date is past." in printed.getvalue() and drawn == ["the inputs"])

        figure = Figure()
        FigureCanvasAgg(figure)
        hover.attach(figure)
        callbacks = sum(len(handlers) for handlers in figure.canvas.callbacks.callbacks.values())
        hover.detach(figure)
        left = sum(len(handlers) for handlers in figure.canvas.callbacks.callbacks.values())
        check("the read-out taken off: its three callbacks gone", callbacks - left == 3 and not hasattr(figure, "_hover_window"),
              (callbacks, left))
    finally:
        plotting.forget_old_downloads = original


def main() -> int:
    results: list[bool] = []

    def check(label: str, condition: bool, detail: object = "") -> None:
        results.append(bool(condition))
        shown = f"  [{detail}]" if not condition and detail != "" else ""
        print(f"{'ok  ' if condition else 'FAIL'} {label}{shown}", flush=True)

    temp_folders.begin(temp_folders.keep_asked())
    os.chdir(temp_folders.make("check_refresh_cwd"))  # cli.main's stand-in writes nothing, but just in case
    for group in (check_rule, check_hours, check_quote_state, check_treasury_at_new_year, check_joined_to_quotes, check_ticker, check_saved_files, check_command_line, check_plain_window):
        print(f"-- {group.__doc__.splitlines()[0]}")
        try:
            group(check)
        except Exception as exc:  # the group stops; its failure is counted and shown
            check(f"{group.__name__} ran to its end", False, f"{type(exc).__name__}: {exc}")
    print(f"[refresh] {sum(results)} of {len(results)} checks passed")
    temp_folders.end(failed=not all(results))
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
