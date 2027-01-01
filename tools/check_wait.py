#!/usr/bin/env python3
"""Check the wait line (``ratesplot/wait.py``, batch 35.1) and the page's line of drawings (``web._turn``, 35.2), with no network.

* the words: "Please wait about 12 s more (5 s so far)", seconds to about 90 s
  (rounded to 5 above 20), minutes from there, "nearly done";
* the figures (``wait.Figures``): the starting ones; read back from the settings
  file, anything else in it left out; each moved towards what was measured, the
  newest weighing a third; a nation's requests replaced by its last drawing's;
* the sum (``wait.Wait``): the longest host's requests, not all of them; a kept
  download not counted; a chart scaled by its size; the quotes where they reach
  the chart; the drawings ahead and a drawing queued behind;
* the figure shown: it counts down steadily, rises only on a real jump, drops
  at once, and leaves "nearly done" when a step overruns, never 0 or less;
* what ``http._cached`` notes for it: a real download's time less its wait for
  the host's turn, the nation asking, nothing for a failed request;
* the page's drawings: one at a time in the order asked, a stopped one leaving
  the line, the message log naming a wait, what is left of those ahead counted,
  a drawing stopped between charts, or before a request (54.9), teaching nothing.

    python tools/check_wait.py

Exit status 0 only if every check passes. The last good copies its made-up requests
leave are kept in a folder of its own in Temp, removed at its end (batch 41.2).
"""

from __future__ import annotations

import re
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import matplotlib  # noqa: E402

matplotlib.use("Agg")

import temp_folders  # noqa: E402  (tools/, the script's own folder)
from ratesplot import config, http, web, wait  # noqa: E402

# web's import set FRED not asked (54.20), as on the page: these checks count its requests, of its graph CSV (up to 12
# series a request), whatever key this machine has.
http.ask_fred_live(True)
http.fred_api_key = lambda: None
# The two requests --payments added until the U.S. trade each month was baked (9.48): the table's one row of requests
# asked alone, put back so that what counts such a row is still checked.
wait._STARTING_OPTION_ASKED = {**wait._STARTING_OPTION_ASKED, "payments": {"us": [(http.FRED_HOST, 2, wait._ALONE)]}}
from ratesplot.cli import parse_args  # noqa: E402
from ratesplot.config import DEFAULT_CANVAS_PX  # noqa: E402

HOST_A = "https://a.example/data"
HOST_B = "https://b.example/data"


def key(url: str, name: str = "x") -> tuple:
    """A request's cache key as ``http`` makes one: its tag, its address, its parameters."""
    return ("get", url, (("series", name),))


def check_words(check) -> None:
    """The words."""
    cases = [
        (0.6, "1 s"), (1.4, "1 s"), (12.4, "12 s"), (20.0, "20 s"), (21.0, "20 s"), (23.0, "25 s"), (47.0, "45 s"),
        (89.0, "90 s"), (90.0, "2 min"), (120.0, "2 min"), (400.0, "7 min"),
    ]
    for seconds, text in cases:
        check(f"expected {seconds} s: {text}", wait.expected_text(seconds) == text, wait.expected_text(seconds))
    for seconds, text in [(0.0, "0 s"), (5.9, "5 s"), (89.9, "89 s"), (90.0, "1 min 30 s"), (125.0, "2 min 5 s")]:
        check(f"taken {seconds} s: {text}", wait.taken_text(seconds) == text, wait.taken_text(seconds))
    check("the line, Terry's words", wait.wait_text(12.0, 5.0) == "Please wait about 12 s more (5 s so far)", wait.wait_text(12.0, 5.0))
    check("the line in minutes", wait.wait_text(120.0, 95.0) == "Please wait about 2 min more (1 min 35 s so far)", wait.wait_text(120.0, 95.0))
    check("nearly done, never 0 s", wait.wait_text(0.4, 9.0) == "Please wait, nearly done (9 s so far)", wait.wait_text(0.4, 9.0))
    check("nothing says another visitor", not any("visitor" in wait.wait_text(left, 1.0) for left in (0.0, 5.0, 500.0)))


def check_figures(check) -> None:
    """The figures."""
    figures = wait.Figures()
    check("starting: a chart at the default size", figures.chart_seconds(DEFAULT_CANVAS_PX[0] * DEFAULT_CANVAS_PX[1]) == wait.STARTING_CHART_SECONDS)
    check("a larger chart takes longer, a smaller less, not in proportion",
          figures.chart_seconds(800 * 600) < figures.chart == 1.0 < figures.chart_seconds(4096 * 3072) < 4 * figures.chart)
    keys = {nation.key for nation in (*config.NATIONS, *config.PRIVATE_INDEXES)}  # the commodities and the share indexes among them
    check("every nation has its starting requests, and nothing else does", len(keys) > 70 and set(figures.asked) == keys, sorted(set(figures.asked) ^ keys))
    check("every host a starting request names has its starting figure (53.1)",
          {host for hosts in wait._STARTING_ASKED.values() for host in hosts} <= set(wait._STARTING_HOST_SECONDS))
    expected = figures.expected_requests(["uk"])
    boe = wait._STARTING_HOST_SECONDS["www.bankofengland.co.uk"]
    check("a nation not yet drawn: its starting count, at its host's figure, the nation named",
          {host: len(each) for host, each in expected.items()} == wait._STARTING_ASKED["uk"]
          and expected["www.bankofengland.co.uk"][0] == ("uk", None, boe), expected)
    saved = figures.to_saved()
    again = wait.Figures(saved)
    check("written and read back: the same", again.to_saved() == saved)
    edited = {"chart": "fast", "start": -1, "late": 1e9, "hosts": {"a.example": 2.0, "b.example": "x", 5: 1.0}, "asked": {"de": {"a.example": 2, "b.example": -1}, "uk": 3},
              "requests": {"uk": [["get", HOST_A, [["series", "1"]]], "not a key", [], [True]], "de": "no"}, "always": [["get", HOST_A, [["series", "1"]]], 7], "other": 1}
    read = wait.Figures(edited)
    check("a settings file's nonsense left out", read.chart == wait.STARTING_CHART_SECONDS and read.start == wait.STARTING_START_SECONDS
          and read.late == wait.STARTING_LATE_SECONDS and read.hosts["a.example"] == 2.0 and "b.example" not in read.hosts
          and read.asked["de"] == {"a.example": 2} and read.asked["uk"] == wait._STARTING_ASKED["uk"], read.to_saved())
    check("… a nation's requests and those always asked read back as keys (53.1), taught with no option (53.4)",
          read._keys == {("uk", True): {frozenset(): {key(HOST_A, "1")}}} and read._always == {key(HOST_A, "1")}, (read._keys, read._always))
    check("no settings at all: the starting figures", wait.Figures(["a list"]).to_saved() == saved)
    figures = wait.Figures({"hosts": {"a.example": 1.0, "b.example": 1.0}})
    a, b = key(HOST_A, "1"), key(HOST_B, "2")
    figures.learn([("uk", a, 4.0)], {"uk": {a, b}}, 0.4, [3.0], [1.1])
    check("each figure moved a third of the way", abs(figures.chart - (1.0 + 2.0 / 3)) < 1e-9 and abs(figures.start - 0.2) < 1e-9 and abs(figures.late - 0.5) < 1e-9
          and abs(figures.hosts["a.example"] - 2.0) < 1e-9, figures.to_saved())
    check("a nation's requests are its last drawing's", figures.asked["uk"] == {"a.example": 1, "b.example": 1}, figures.asked["uk"])
    expected = figures.expected_requests(["uk"])
    check("a request measured: its own last time, not its host's", expected["a.example"] == [("uk", a, 4.0)], expected)
    check("a request not measured (it was kept): its host's", expected["b.example"] == [("uk", b, 1.0)], expected)
    figures.learn([], {"us": {a}}, None, [], [])
    check("a request two nations share counted once", sum(len(each) for each in figures.expected_requests(["uk", "us"]).values()) == 2)
    # The euro nations' shared series in the starting counts (2026-12-22): the ECB's main refinancing rate, once.
    ecb = "data-api.ecb.europa.eu"
    starting = wait.Figures()
    euro = ["de", "fr", "pt", "it", "es", "nl", "fi", "ie", "eu"]
    check("the euro nations' starting counts, and the European Union's, each hold the ECB's one request, their shared policy rate",
          ecb in wait._STARTING_SHARED and all(wait._STARTING_ASKED[nation].get(ecb) == 1 for nation in euro)
          and not any(ecb in wait._STARTING_ASKED[nation] for nation in wait._STARTING_ASKED if nation not in euro))
    check("… one euro nation: its request", [each[0] for each in starting.expected_requests(["fr"])[ecb]] == ["fr"], starting.expected_requests(["fr"]))
    check("… nine: one request, the first nation's", [each[0] for each in starting.expected_requests(euro)[ecb]] == ["de"], starting.expected_requests(euro))
    check("… the other hosts each nation's as before",
          {host: len(each) for host, each in starting.expected_requests(["de", "fr"]).items() if host != ecb}
          == {host: sum(wait._STARTING_ASKED[n].get(host, 0) for n in ("de", "fr")) for host in {*wait._STARTING_ASKED["de"], *wait._STARTING_ASKED["fr"]} if host != ecb})
    rate = key("https://data-api.ecb.europa.eu/service/data/FM/B.U2.EUR.4F.KR.MRR_FR.LEV", "MRR")
    drawn = wait.Figures()
    drawn.learn([("de", rate, 0.5)], {"de": {rate}}, None, [], [])
    check("… a nation drawn in the run asking it: its own request, none counted for the others",
          drawn.expected_requests(["fr", "de", "it"])[ecb] == [("de", rate, 0.5)], drawn.expected_requests(["fr", "de", "it"]))
    check("the requests of a drawing reaching today saved, as lists (53.1)",
          figures.to_saved()["requests"] == {"uk": [list(a[:2]) + [[list(a[2][0])]], list(b[:2]) + [[list(b[2][0])]]], "us": [list(a[:2]) + [[list(a[2][0])]]]},
          figures.to_saved()["requests"])
    check("… and read back: the same requests expected in a new run", wait.Figures(figures.to_saved()).expected_requests(["uk"]).keys() == expected.keys())
    past = wait.Figures()
    check("a chart ending in the past, not yet drawn: no requests expected", past.expected_requests(["uk"], live=False) == {}, past.expected_requests(["uk"], live=False))
    past.learn([], {}, None, [], [], nations=["uk"], live=False)
    check("… one that asked for nothing: nothing expected of it, its live row as it was",
          past.expected_requests(["uk"], live=False) == {} and past.asked["uk"] == wait._STARTING_ASKED["uk"]
          and len(past.expected_requests(["uk"])["www.bankofengland.co.uk"]) == wait._STARTING_ASKED["uk"]["www.bankofengland.co.uk"])
    past.learn([], {"uk": {a}}, None, [], [], live=False)
    check("… one that asked: its own request, the saved counts as they were",
          list(past.expected_requests(["uk"], live=False)) == ["a.example"] and past.asked["uk"] == wait._STARTING_ASKED["uk"], past.expected_requests(["uk"], live=False))
    check("… and not saved: only a drawing reaching today's", "uk" not in past.to_saved()["requests"], past.to_saved()["requests"])
    past.learn([], {}, None, [], [], nations=["uk"])
    check("a chart reaching today that asked for nothing: nothing expected, the saved counts kept for a new run",
          past.expected_requests(["uk"]) == {} and past.asked["uk"] == wait._STARTING_ASKED["uk"])
    check("no measurement, no change", abs(figures.start - 0.2) < 1e-9)
    http.enable_download_cache(max_age_seconds=3600)
    try:
        with http._download_cache_lock:
            http._download_cache[a] = (time.monotonic(), time.time(), "body")
        check("a download still kept is not expected", list(figures.expected_requests(["uk"])) == ["b.example"], figures.expected_requests(["uk"]))
        with http._download_cache_lock:
            http._download_cache[a] = (time.monotonic() - 3601, time.time(), "body")
        check("… one older than the limit is", set(figures.expected_requests(["uk"])) == {"a.example", "b.example"})
    finally:
        with http._download_cache_lock:
            http._download_cache.clear()
    # A new run within the hour (53.1): the requests saved, a young copy on disk answers one (54.8 (b)).
    young = key(HOST_A, "young")
    always = key(HOST_B, "always")
    http._keep_copy(young, "a copy")
    http._keep_copy(always, "a copy")
    restarted = wait.Figures({"requests": {"uk": [wait._key_saved(young), wait._key_saved(always)]}, "always": [wait._key_saved(always)]})
    expected = restarted.expected_requests(["uk"])
    check("a new run: a request its young copy answers not expected; one always asked is, its copy notwithstanding",
          list(expected) == ["b.example"] and expected["b.example"][0][1] == always, expected)
    learned = wait.Figures()
    with http.asked_fresh():
        http._fresh_keys.add(always)
    learned.learn([], {"uk": {young, always}}, None, [], [])
    check("… those always asked learned from the drawing (http.always_asked), and saved",
          learned.to_saved()["always"] == [wait._key_saved(always)], learned.to_saved()["always"])
    http._fresh_keys.discard(always)


def check_sum(check) -> None:
    """The sum."""
    figures = wait.Figures({"hosts": {"a.example": 1.0, "b.example": 2.0}, "start": 0.1,
                            "asked": {"x": {"a.example": 3, "b.example": 1}, "y": {"b.example": 2}}})
    pixels = DEFAULT_CANVAS_PX[0] * DEFAULT_CANVAS_PX[1]
    whole = wait.Wait(figures, ["x"], pixels).remaining()
    # x alone: its requests in turn, a's 3 at 1 s and b's 1 at 2 s: 5 s; its start 0.1 s; its chart 1 s.
    check("one nation: its requests in turn, the start's work and the chart (53.1)", abs(whole - 6.1) < 1e-6, whole)
    two = wait.Wait(figures, ["x", "y"], pixels).remaining()
    # Side by side: host b's 3 requests 6 s, x's own 5 s, y's own 4 s: the longest, 6 s; two starts, two charts.
    check("two nations: the longer of the longest host's and the longest nation's, each chart in turn", abs(two - (6.0 + 0.2 + 2.0)) < 1e-6, two)
    quoted = wait.Wait(figures, ["x"], pixels, quotes=True).remaining()
    check("the quotes where they reach the chart", abs(quoted - (whole + wait.STARTING_LATE_SECONDS)) < 1e-6, quoted)
    large = wait.Wait(figures, ["x"], 4 * pixels).remaining()
    check("a larger chart, a longer wait", large > whole, large)
    config = parse_args(["--na:ca,us", "-s:2001", "--e:2019"])
    check("a chart ending in the past: no quotes", wait.Wait.of_config(figures, config, ["cdn", "us"])._quotes is False)
    check("… and of the kind that asks for little", wait.Wait.of_config(figures, config, ["cdn", "us"])._live is False)
    check("a chart reaching today: of the kind that asks", wait.Wait.of_config(figures, parse_args(["-c"]), ["cdn"])._live is True)
    check("a start given with one nation: the chart makes the requests", wait.Wait.of_config(figures, parse_args(["-c", "-s:2001"]), ["cdn"])._side_by_side is False)
    check("the automatic start with one nation: a first pass makes them", wait.Wait.of_config(figures, parse_args(["-c", "--start:auto"]), ["cdn"])._side_by_side is True)
    ahead = wait.Wait(figures, ["x"], pixels, ahead=lambda: 30.0).remaining()
    check("the drawings ahead added", abs(ahead - (whole + 30.0)) < 1e-6, ahead)
    behind = wait.Wait(figures, ["x"], pixels)
    behind.then = wait.Wait(figures, ["y"], pixels).whole
    check("a drawing queued behind added", abs(behind.remaining() - (whole + 4.0 + 0.1 + 1.0)) < 1e-6, behind.remaining())
    # A drawing's steps, the clock given.
    downloads = SimpleNamespace(requests=[], asked={}, quote_seconds=0.0, failed={}, together={})
    fixed = wait.Wait(figures, ["x"], pixels)
    fixed.began_work(downloads)
    began = fixed._step_began
    check("its turn come: nothing ahead", abs(fixed.remaining(began) - whole) < 1e-3, fixed.remaining(began))
    fixed._ahead = lambda: 99.0
    check("… what was ahead no longer counted", abs(fixed.remaining(began) - whole) < 1e-3, fixed.remaining(began))
    check("it counts down while a step runs", abs(fixed.remaining(began + 2.0) - (whole - 2.0)) < 1e-3, fixed.remaining(began + 2.0))
    check("a step that overruns counts down no further than the steps after it", abs(fixed.remaining(began + 50.0) - 1.0) < 1e-3, fixed.remaining(began + 50.0))
    fixed.start_ended()
    now = fixed._progress_at
    check("the first pass over: the charts left", abs(fixed.remaining(now) - 1.0) < 1e-3, fixed.remaining(now))
    fixed.chart_begun("x")
    now = fixed._step_began
    check("in the last chart, overrun: never below 0", fixed.remaining(now + 60.0) == 0.0, fixed.remaining(now + 60.0))
    check("… its line says nearly done", "nearly done" in fixed.line(now + 60.0), fixed.line(now + 60.0))
    fixed.chart_ended(True)
    check("its figure for the chart measured", len(fixed._measured_charts) == 1)
    # Requests ending: taken off what is expected, by key where known.
    figures = wait.Figures()
    a1, a2, b1 = key(HOST_A, "1"), key(HOST_A, "2"), key(HOST_B, "1")
    figures.learn([("uk", a1, 5.0), ("uk", a2, 6.0), ("uk", b1, 2.0)], {"uk": {a1, a2, b1}}, None, [], [])
    downloads = SimpleNamespace(requests=[], asked={}, quote_seconds=0.0, failed={}, together={})
    fixed = wait.Wait(figures, ["uk"], pixels)
    fixed.began_work(downloads)
    check("one nation's requests in turn: their sum", abs(fixed._downloads_left() - 13.0) < 1e-9, fixed._downloads_left())
    downloads.requests.append(("uk", a2, 6.0))
    fixed.remaining()
    check("… a request ended: taken off", abs(fixed._downloads_left() - 7.0) < 1e-9, fixed._downloads_left())
    downloads.requests.append(("uk", a1, 5.0))
    fixed.remaining()
    check("… that host done: the other's", abs(fixed._downloads_left() - 2.0) < 1e-9, fixed._downloads_left())
    # With only counts known (a nation not yet drawn).
    figures = wait.Figures({"hosts": {"a.example": 2.0}, "asked": {"de": {"a.example": 3}}})
    downloads = SimpleNamespace(requests=[], asked={}, quote_seconds=0.0, failed={}, together={})
    fixed = wait.Wait(figures, ["de"], pixels)
    fixed.began_work(downloads)
    downloads.requests.append(("de", a1, 1.0))
    fixed.remaining()
    check("… a count known: one taken off", abs(fixed._downloads_left() - 4.0) < 1e-9, fixed._downloads_left())
    # What a whole drawing teaches.
    figures = wait.Figures({"hosts": {"a.example": 1.0}})
    downloads = SimpleNamespace(requests=[("uk", a1, 5.0)], asked={"uk": {a1}}, quote_seconds=0.0, failed={}, together={})
    fixed = wait.Wait(figures, ["uk"], pixels, quotes=True)
    fixed.began_work(downloads)
    fixed._step_began -= 5.5  # the first pass: its 5 s request and 0.5 s of its own
    fixed.start_ended()
    fixed.chart_begun("uk")
    fixed._step_began -= 2.0  # the chart: 2 s, 0.5 of them its quotes
    downloads.quote_seconds = 0.5
    fixed.chart_ended(True)
    fixed.finished()
    check("the first pass's own work", abs(figures.start - (0.1 + (0.5 - 0.1) / 3)) < 0.02, figures.start)
    check("the chart's own time, its quotes aside", abs(figures.chart - (1.0 + 0.5 / 3)) < 0.02, figures.chart)
    check("the quotes", abs(figures.late - (0.2 + 0.3 / 3)) < 1e-6, figures.late)
    check("the host's", abs(figures.hosts["a.example"] - (1.0 + 4.0 / 3)) < 1e-6, figures.hosts["a.example"])
    failed = wait.Figures()
    downloads = SimpleNamespace(requests=[], asked={}, quote_seconds=0.0, failed={a1: OSError("down")}, together={})
    fixed = wait.Wait(failed, ["uk"], pixels)
    fixed.began_work(downloads)
    fixed._step_began -= 90.0
    fixed.start_ended()
    fixed.chart_begun("uk")
    fixed._step_began -= 90.0
    fixed.chart_ended(False)
    fixed.finished()
    check("a source failing teaches nothing of the start or the chart", failed.start == wait.STARTING_START_SECONDS and failed.chart == wait.STARTING_CHART_SECONDS, failed.to_saved())


def fred(series: str, since: str | None = "2026-01-01") -> tuple:
    """A FRED series' cache key as ``http`` makes one: its recent part's, or the whole series' (``since`` None)."""
    return ("fred", series) if since is None else ("fred", series, since)


def check_together(check) -> None:
    """FRED's requests of many (53.1)."""
    fred_host = http.FRED_HOST
    check("FRED's recent parts answered 12 to a request; a whole series and another host's one each",
          http.answered_together(fred_host, fred("A")) == 12 and http.answered_together(fred_host) == 12
          and http.answered_together(fred_host, fred("A", None)) == 1 and http.answered_together("a.example", key(HOST_A)) == 1)
    figures = wait.Figures({"hosts": {fred_host: 9.0, "a.example": 1.0}, "asked": {"us": {fred_host: 11, "a.example": 2}, "fr": {fred_host: 1, "a.example": 3},
                                                                                     "jp": {fred_host: 2}, "it": {fred_host: 1}}})
    pixels = DEFAULT_CANVAS_PX[0] * DEFAULT_CANVAS_PX[1]
    expected = figures.expected_requests(["fr"])
    check("one FRED series: a request's time", abs(wait.downloads_seconds(expected) - (9.0 + 3.0)) < 1e-9, wait.downloads_seconds(expected))
    thirteen = wait.downloads_seconds({fred_host: [("us", None, 9.0)] * 13}, "us")
    check("13 FRED series asked first together: two requests", abs(thirteen - 18.0) < 1e-9, thirteen)
    expected = figures.expected_requests(["jp"])
    check("a nation's own FRED series, read in turn: a request each", abs(wait.downloads_seconds(expected) - 18.0) < 1e-9, wait.downloads_seconds(expected))
    expected = figures.expected_requests(["fr", "it"])
    check("… two nations' side by side: one request together", abs(wait.downloads_seconds(expected) - 12.0) < 1e-9, wait.downloads_seconds(expected))
    expected = figures.expected_requests(["us", "fr"])
    # The U.S. chart's 11 asked first, one request (9 s); then fr's own chain, FRED's one and a's 3 (12 s), against host a's 5.
    check("the U.S. chart's FRED series asked first, on their own; then the nations side by side",
          abs(wait.downloads_seconds(expected, "us") - (9.0 + 12.0)) < 1e-9, wait.downloads_seconds(expected, "us"))
    check("… a Wait drawing the U.S. counts them first", abs(wait.Wait(figures, ["us", "fr"], pixels)._downloads_left() - 21.0) < 1e-9)
    whole = wait.downloads_seconds({fred_host: [("us", fred("A", None), 9.0), ("us", fred("B", None), 9.0), ("us", fred("C"), 9.0)]}, "us")
    check("a series asked whole: a request of its own, in its nation's turn", abs(whole - 27.0) < 1e-9, whole)
    # A request of many as http notes it: each series its share, and how many the request brought.
    a, b, c = fred("A"), fred("B"), fred("C")
    learned = wait.Figures({"hosts": {fred_host: 6.0}})
    learned.learn([(None, a, 3.0), (None, b, 3.0), (None, c, 3.0), ("fr", fred("D"), 9.0)], {"us": {a, b, c}, "fr": {fred("D")}}, None, [], [],
                  together={a: 3, b: 3, c: 3})
    check("a request of many moves FRED's figure once, by its whole time", abs(learned.hosts[fred_host] - (6.0 + 3.0 / 3 + (9.0 - 7.0) / 3)) < 1e-9, learned.hosts[fred_host])
    check("… each of its series' own time that whole time", all(learned._request_seconds[each] == 9.0 for each in (a, b, c)), learned._request_seconds)
    downloads = SimpleNamespace(requests=[(None, a, 3.0), (None, b, 3.0), ("us", fred("E", None), 8.0), ("fr", key(HOST_A), 1.0)],
                                asked={"us": {a, b, fred("E", None)}, "fr": {key(HOST_A)}}, together={a: 2, b: 2})
    measured = wait.measured_requests(downloads)
    check("a drawing's requests measured: one asked before any nation by the nation whose it was, a request of many its whole time",
          measured[fred_host] == [("us", a, 6.0), ("us", b, 6.0), ("us", fred("E", None), 8.0)] and measured["a.example"] == [("fr", key(HOST_A), 1.0)], measured)
    check("… their time as the first pass makes them", abs(wait.downloads_seconds(measured, "us") - (6.0 + 8.0)) < 1e-9, wait.downloads_seconds(measured, "us"))
    # As the U.S. chart's request of many ends, before any nation is named: counted ones of the U.S. taken off.
    figures = wait.Figures({"hosts": {fred_host: 9.0}, "asked": {"us": {fred_host: 2}, "fr": {fred_host: 1}}})
    downloads = SimpleNamespace(requests=[], asked={}, quote_seconds=0.0, failed={}, together={})
    fixed = wait.Wait(figures, ["us", "fr"], pixels)
    fixed.began_work(downloads)
    downloads.requests.extend([(None, a, 4.5), (None, b, 4.5)])
    fixed.remaining()
    check("… a request made before any nation was named takes off one counted of the U.S.",
          fixed._expected[fred_host] == [("fr", None, 9.0)], fixed._expected)
    # The requests an option adds (53.1): the starting count alone.
    check("the options that add requests", wait.options_of(parse_args(["--payments", "-p"])) == {"payments", "population"}
          and wait.options_of(parse_args(["--population"])) == {"population"} and wait.options_of(parse_args(["--yield"])) == frozenset(), wait.options_of(parse_args(["--payments", "-p"])))
    check("… the factory settings' three rates among them (batch 54.19)", wait.options_of(parse_args([])) == {"policy", "mortgages", "inflation"}, wait.options_of(parse_args([])))
    check("… and the exchange rates adjusted for inflation, not as quoted (54.54)", wait.options_of(parse_args(["--fx:real"])) == {"real-rates"}
          and wait.options_of(parse_args(["--fx"])) == frozenset(), wait.options_of(parse_args(["--fx:real"])))
    check("… and share prices in a master currency or over consumer prices, not as published (25)", wait.options_of(parse_args(["--stocks"])) == frozenset()
          and all(wait.options_of(parse_args(["--na:ca,us", "--stocks", more])) == {"share-prices"} for more in ("--master:USD", "--constant")), wait.options_of(parse_args(["--stocks", "--constant"])))
    starting = wait.Figures()
    plain = starting.expected_requests(["us", "jp"])
    added = starting.expected_requests(["us", "jp"], options={"payments", "population"})
    check("… with the starting counts: the U.S. trade's two asked alone, Japan's population",
          added[fred_host].count(("us", wait._ALONE, 9.0)) == 2 and added[fred_host].count(("jp", None, 9.0)) == plain[fred_host].count(("jp", None, 9.0)) + 1, added)
    payments = starting.expected_requests(["us"], options={"payments"})
    seconds = wait.downloads_seconds(payments, "us") - wait.downloads_seconds(starting.expected_requests(["us"]), "us")
    check("… the two asked alone in the U.S. chart's turn, after its request of many", abs(seconds - 18.0) < 1.0, seconds)
    taught = wait.Figures({"hosts": {fred_host: 9.0}, "asked": {"us": {fred_host: 4}}, "asked_options": {"us": ["payments"]}})
    check("… not with a count a drawing taught with the option (53.4)", taught.expected_requests(["us"], options={"payments"}) == taught.expected_requests(["us"]))
    downloads = SimpleNamespace(requests=[], asked={}, quote_seconds=0.0, failed={}, together={})
    fixed = wait.Wait(starting, ["us"], pixels, options={"payments"})
    fixed.began_work(downloads)
    downloads.requests.append(("us", fred("BOPTEXP", None), 9.0))
    fixed.remaining()
    check("… a series asked whole ending takes off one counted alone",
          fixed._expected[fred_host].count(("us", wait._ALONE, 9.0)) == 1
          and fixed._expected[fred_host].count(("us", None, 9.0)) == wait._STARTING_ASKED["us"][fred_host], fixed._expected[fred_host])


def check_options_kept(check) -> None:
    """A nation's requests kept with the options that taught them, and the U.S. chart's list (53.4)."""
    fred_host = http.FRED_HOST
    pixels = DEFAULT_CANVAS_PX[0] * DEFAULT_CANVAS_PX[1]
    check("the options that add requests include the yield axis's policy rates, mortgages and inflation",
          wait.options_of(parse_args(["--policy", "--mortgages", "--inflation", "--payments"])) == {"policy", "mortgages", "inflation", "payments"},
          wait.options_of(parse_args(["--policy", "--mortgages", "--inflation", "--payments"])))
    a, b, c, d = fred("A"), fred("B"), fred("C"), fred("D")
    whole = fred("BOPTEXP", None)
    treasury = key(HOST_A, "treasury")
    figures = wait.Figures({"hosts": {fred_host: 9.0, "a.example": 1.0}})
    figures.learn([], {"us": {a, b, treasury}}, None, [], [])
    figures.learn([], {"us": {a, b, c, whole, treasury}}, None, [], [], options={"payments"})
    check("a nation's requests kept for each set of options", figures._keys[("us", True)] == {frozenset(): {a, b, treasury}, frozenset({"payments"}): {a, b, c, whole, treasury}},
          figures._keys)
    plain = figures.expected_requests(["us"])
    check("… a drawing with none expects those taught with none", {each for _n, each, _s in plain[fred_host]} == {a, b}, plain)
    paid = figures.expected_requests(["us"], options={"payments"})
    check("… one with the option, those taught with it", {each for _n, each, _s in paid[fred_host]} == {a, b, c, whole}, paid)
    more = figures.expected_requests(["us"], options={"payments", "policy"})
    check("… one with more options, those of the nearest set it adds to, and the table's for the rest",
          {each for _n, each, _s in more[fred_host]} == {a, b, c, whole}, more)
    figures.learn([], {"us": {a}}, None, [], [], options={"policy"})
    nearest = figures.expected_requests(["us"], options={"policy", "inflation"})
    check("… the nearest is the one with most of the drawing's options",
          {each for _n, each, _s in nearest[fred_host]} == {a}, nearest)
    fewer = figures.expected_requests(["us"], options={"inflation"})
    check("… those taught with none are within any drawing's", {each for _n, each, _s in fewer[fred_host]} == {a, b}, fewer)
    other = wait.Figures({"hosts": {fred_host: 9.0}})
    other.learn([], {"us": {c}}, None, [], [], options={"payments"})
    other.learn([], {"us": {d}}, None, [], [], options={"policy"})
    newest = other.expected_requests(["us"], options={"inflation"})
    check("… none within the drawing's: the newest", newest == {fred_host: [("us", d, 9.0)]}, newest)
    # Found live 2026-12-16: the default charts drawn, then the U.S. with options; its known requests kept, the
    # options' FRED series counted from the drawing's list and the table.
    default = wait.Figures({"hosts": {fred_host: 9.0, "a.example": 1.0}})
    default.learn([], {"us": {a, b, treasury}}, None, [], [])
    http.enable_download_cache(max_age_seconds=3600)
    try:
        with http._download_cache_lock:
            for each in (a, b, treasury):
                http._download_cache[each] = (time.monotonic(), time.time(), "body")
        options = {"payments", "policy"}
        before = default.expected_requests(["us"], options=options)
        check("… before 53.4's list: the default charts' requests kept, the options' two asked alone the table's",
              before == {fred_host: [("us", wait._ALONE, 9.0)] * 2}, before)
        listed = {"us": [a, c, d]}
        after = default.expected_requests(["us"], options=options, listed=listed)
        check("… with the drawing's list: the new series it asks together counted too, the kept ones not",
              sorted(after[fred_host], key=repr) == sorted([("us", c, 9.0), ("us", d, 9.0), ("us", wait._ALONE, 9.0), ("us", wait._ALONE, 9.0)], key=repr), after)
        seconds = wait.Wait(default, ["us"], pixels, options=options, listed=listed)._downloads_left()
        check("… a request of many for the two, then the two asked alone: 27 s", abs(seconds - 27.0) < 1e-9, seconds)
        dropped = default.expected_requests(["us"], listed={"us": [a]})
        check("… a series the list no longer names, asked together, not counted", dropped == {}, dropped)
    finally:
        with http._download_cache_lock:
            http._download_cache.clear()
    starting = wait.Figures()
    listed = {"us": [c, d, fred("E")]}
    counted = starting.expected_requests(["us"], options={"payments"}, listed=listed)
    check("a nation not yet drawn, with a list: its count's FRED requests replaced by the list, the table's asked alone kept",
          sorted(counted[fred_host], key=repr) == sorted([("us", c, 9.0), ("us", d, 9.0), ("us", fred("E"), 9.0), ("us", wait._ALONE, 9.0), ("us", wait._ALONE, 9.0)], key=repr)
          and {host: len(each) for host, each in counted.items() if host != fred_host} == {host: count for host, count in wait._STARTING_ASKED["us"].items() if host != fred_host},
          counted)
    taught = wait.Figures({"asked": {"us": {fred_host: 13, "a.example": 1}}, "asked_options": {"us": ["payments"]}})
    again = taught.expected_requests(["us"], options={"payments"}, listed=listed)
    check("… a count taught with the option: its two asked alone counted once, from the table",
          [kind for _n, kind, _s in again[fred_host]].count(wait._ALONE) == 2 and len(again[fred_host]) == 5 and len(again["a.example"]) == 1, again)
    check("… with no list (the downloads not kept): the count as it was", len(taught.expected_requests(["us"], options={"payments"})[fred_host]) == 13)
    # Written and read back (the window's settings file).
    saved = figures.to_saved()
    check("the newest requests saved with their options, the count with its own",
          saved["request_options"] == {"us": ["policy"]} and "asked_options" not in default.to_saved()
          and saved["asked_options"] == {"us": ["policy"]}, (saved.get("request_options"), saved.get("asked_options")))
    read = wait.Figures(saved)
    check("… and read back: the same", read.to_saved() == saved and read._keys == {("us", True): {frozenset({"policy"}): {a}}}, read.to_saved())
    nonsense = wait.Figures({"requests": {"us": [wait._key_saved(a)]}, "request_options": {"us": "policy"}, "asked": {"us": {fred_host: 3}}, "asked_options": {"us": [1]}})
    check("… options that are not a list of names: that nation's requests and count left out",
          nonsense._keys == {} and nonsense.asked["us"] == wait._STARTING_ASKED["us"], (nonsense._keys, nonsense.asked["us"]))
    # The U.S. chart's list is the keys us_fred_ahead asks, with the downloads kept; none without them.
    from ratesplot import plotting, us_data

    asked: list[tuple] = []
    real = us_data.fetch_fred_together
    us_data.fetch_fred_together = lambda wanted: asked.extend(http.fred_key(series_id, since) for series_id, since in wanted)
    http.enable_download_cache(max_age_seconds=3600)
    try:
        for tokens in ([], ["--payments", "--policy", "--mortgages", "--inflation", "-p"], ["-u", "--e:2020-12-31"]):
            config = parse_args(["--no-gui", *tokens])
            asked.clear()
            plotting.us_fred_ahead(config.for_nation("us"))
            listed = plotting.listed_ahead(config).get("us", [])
            check(f"the U.S. chart's list is what us_fred_ahead asks ({' '.join(tokens) or 'the default charts'}: {len(listed)})",
                  listed == list(dict.fromkeys(asked)) and all(each[0] == "fred" and len(each) == 3 for each in listed), (listed, asked))
        check("… a chart without the U.S.: no list", plotting.listed_ahead(parse_args(["--no-gui", "-c"])) == {})
        with http._download_cache_lock:
            kept = http._download_cache
            http._download_cache = None
        try:
            check("… the downloads not kept: no list", plotting.listed_ahead(parse_args(["--no-gui"])) == {})
        finally:
            with http._download_cache_lock:
                http._download_cache = kept
    finally:
        us_data.fetch_fred_together = real
        with http._download_cache_lock:
            http._download_cache.clear()


def check_page_counts(check) -> None:
    """FRED not asked (the web page, 9.48): its requests counted as GitHub's, one a series."""
    from ratesplot import plotting

    fred_host, github = http.FRED_HOST, http.GITHUB_RAW_HOST
    asked = wait._STARTING_ASKED
    here = wait.Figures().expected_requests(["us", "fr", "jp"], options={"population"})
    http.enable_download_cache(max_age_seconds=3600)
    try:
        http.ask_fred_live(False)
        figures = wait.Figures()
        page = figures.expected_requests(["us", "fr", "jp"], options={"population"})
        # Japan's population added to the counts (none of Japan's own since the factory settings, 54.19).
        count = sum(asked[nation].get(fred_host, 0) for nation in ("us", "fr", "jp")) + 1
        check("the starting counts of FRED's requests GitHub's on the page, at its figure",
              fred_host not in page and [seconds for _n, _k, seconds in page[github]] == [wait._STARTING_HOST_SECONDS[github]] * count
              and len(here[fred_host]) == count and github not in here, (count, len(page.get(github, []))))
        check("… the other hosts' as they were", {host: each for host, each in page.items() if host != github} == {host: each for host, each in here.items() if host != fred_host})
        for tokens in ([], ["--payments", "--policy", "--mortgages", "--inflation", "-p"]):
            config = parse_args(["--no-gui", *tokens])
            listed = plotting.listed_ahead(config)
            series = [each[0] for each in plotting._us_fred_series(config.for_nation("us")) if len(each) < 3 or each[2] is None]
            check(f"… the U.S. chart's list its files on GitHub ({' '.join(tokens) or 'the default charts'}: {len(listed['us'])})",
                  listed["us"] == [http.published_bake_key("fred", code) for code in dict.fromkeys(series)], (listed["us"], series))
            counted = figures.expected_requests(["us"], listed=listed)
            check("… counted in place of the starting count, a request each",
                  len(counted[github]) == len(listed["us"]) and http.answered_together(github, listed["us"][0]) == 1 and fred_host not in counted, counted)
    finally:
        http.ask_fred_live(True)
        with http._download_cache_lock:
            http._download_cache.clear()


def check_record(check) -> None:
    """The record (53.1)."""
    import json
    import os

    figures = wait.Figures({"hosts": {"a.example": 1.0}, "asked": {"uk": {"a.example": 2}}})
    pixels = DEFAULT_CANVAS_PX[0] * DEFAULT_CANVAS_PX[1]
    a1, a2 = key(HOST_A, "1"), key(HOST_A, "2")
    folder = temp_folders.make("check_wait_record")
    where = folder / "record.jsonl"
    before = os.environ.get(wait.RECORD_VARIABLE)
    try:
        os.environ.pop(wait.RECORD_VARIABLE, None)
        check("no record asked for: none kept", wait.Wait(figures, ["uk"], pixels).recording is False and wait.record_file() is None)
        os.environ[wait.RECORD_VARIABLE] = str(where)
        fixed = wait.Wait(figures, ["uk"], pixels, began=100.0)
        check("the variable names a file: the record asked for", fixed.recording is True and wait.record_file() == where)
        fixed.line(100.0)
        downloads = SimpleNamespace(requests=[], asked={"uk": {a1, a2}}, quote_seconds=0.0, failed={}, together={})
        fixed.began_work(downloads)
        downloads.requests.extend([("uk", a1, 1.5), ("uk", a2, 1.5)])
        fixed._step_began -= 3.2  # the first pass: 3.2 s, its turn come at once
        fixed._turn_at -= 3.2
        fixed._pass_began -= 3.2
        fixed.start_ended()
        fixed.chart_begun("uk")
        fixed._step_began -= 1.1
        fixed.chart_ended(True)
        check("no record before the drawing's end", fixed.record() is None and fixed.record_line() == "")
        fixed.finished()
        record = fixed.record()
        check("the record: the first figure shown, the plan by host and the parts measured",
              record is not None and record["expected"] == round(2.0 + 0.1 + 1.0, 3) and record["plan"]["hosts"] == {"a.example": [2, 2.0]}
              and record["measured"]["hosts"] == {"a.example": [2, 3.0]} and record["measured"]["downloads"] == 3.0
              and abs(record["measured"]["first_pass"] - 3.2) < 0.05 and abs(record["measured"]["charts"] - 1.1) < 0.05
              and record["shown"][0] == [0.0, 3.1] and record["nations"] == ["uk"], record)
        lines = where.read_text(encoding="utf-8").splitlines()
        check("… added to the file, a line of JSON", len(lines) == 1 and json.loads(lines[0]) == record, lines)
        line = fixed.record_line()
        check("… and its summary for the message log",
              line.startswith("Wait line's record (53.1): expected 3 s, taken ") and "the longest a.example 2 in 2.0 s" in line
              and "the longest a.example 2 in 3.0 s" in line and line.endswith("Shown every 5 s: 3.\n"), line)
        where.unlink()
        os.environ[wait.RECORD_VARIABLE] = str(folder / "no such folder" / "record.jsonl")
        failing = wait.Wait(figures, ["uk"], pixels)
        failing.began_work(SimpleNamespace(requests=[], asked={}, quote_seconds=0.0, failed={}, together={}))
        failing.start_ended()
        failing.finished()
        check("a record that cannot be written spoils nothing", failing.record() is not None)
    finally:
        if before is None:
            os.environ.pop(wait.RECORD_VARIABLE, None)
        else:
            os.environ[wait.RECORD_VARIABLE] = before
    with _Stand(0.0):
        job = web._new_job(_config(1000, "-c"), ())
        job.wait.recording = True
        drawing = web._draw(job.config, (), job)
        check("the page's drawing asked for its record: the summary at its log's end (web._draw)",
              drawing.log.splitlines()[-1].startswith("Wait line's record (53.1): expected "), drawing.log)
        drawing = web._draw(_config(1000, "-c"), ())
        check("… and not when not asked", "Wait line's record" not in drawing.log, drawing.log)


def check_steady(check) -> None:
    """The figure shown."""
    figures = wait.Figures()
    worked_out = {"value": 30.0}
    steady = wait.Wait(figures, [], 1000, began=100.0)
    steady.remaining = lambda now=None: worked_out["value"]
    check("the first look: as worked out", steady.line(100.0) == "Please wait about 30 s more (0 s so far)", steady.line(100.0))
    worked_out["value"] = 30.0
    check("a sum that stays put: counted down all the same", steady.line(105.0) == "Please wait about 25 s more (5 s so far)", steady.line(105.0))
    worked_out["value"] = 31.0
    check("a small rise: not shown", steady.line(106.0) == "Please wait about 25 s more (6 s so far)", steady.line(106.0))
    worked_out["value"] = 60.0
    check("a real jump: shown", steady.line(107.0) == "Please wait about 60 s more (7 s so far)", steady.line(107.0))
    worked_out["value"] = 10.0
    check("a drop: shown at once", steady.line(108.0) == "Please wait about 10 s more (8 s so far)", steady.line(108.0))
    worked_out["value"] = 2.0
    check("a step overrunning: the small rise not shown once it has run out", "nearly done" in steady.line(130.0), steady.line(130.0))
    worked_out["value"] = 0.0
    check("nearly done, and never 0 or less", steady.line(140.0) == "Please wait, nearly done (40 s so far)", steady.line(140.0))


def check_noted(check) -> None:
    """What ``http._cached`` notes."""
    http.enable_download_cache(max_age_seconds=3600)
    with http._download_cache_lock:
        http._download_cache.clear()
    try:
        with http.drawing_downloads() as downloads:
            http.asking_for("uk")
            http._cached(key(HOST_A), lambda: (time.sleep(0.05), "body")[1])
            http._cached(key(HOST_A), lambda: "not asked: kept")
            http.asking_for(None)
            http._cached(key(HOST_B), lambda: "asked with no nation")
            try:
                http._cached(key(HOST_B, "bad"), lambda: (_ for _ in ()).throw(ValueError("no")))
            except ValueError:
                pass
        check("a real download noted once, with the nation and its time", len([r for r in downloads.requests if r[1] == key(HOST_A)]) == 1
              and downloads.requests[0][0] == "uk" and downloads.requests[0][2] >= 0.05, downloads.requests)
        check("the nation's requests, kept or not", downloads.asked == {"uk": {key(HOST_A)}}, downloads.asked)
        check("a request with no nation noted without one", any(r[0] is None and r[1] == key(HOST_B) for r in downloads.requests))
        check("a failed request not noted", not any(r[1] == key(HOST_B, "bad") for r in downloads.requests))
        check("the kept request is answered as kept", http.download_is_kept(key(HOST_A)) and not http.download_is_kept(key(HOST_B, "bad")))

        # A request's wait for its host's turn is another's time.
        slow = threading.Event()
        held = threading.Event()

        def first() -> None:
            with http.host_turn(HOST_A):
                held.set()
                slow.wait(5)

        with http.drawing_downloads() as downloads:
            thread = threading.Thread(target=first)
            thread.start()
            held.wait(5)
            threading.Timer(0.2, slow.set).start()

            def second() -> str:
                with http.host_turn(HOST_A):
                    return "body"

            http._cached(key(HOST_A, "after"), second)
            thread.join()
        noted = downloads.requests[0][2]
        check("the wait for a host's turn taken out of a request's time", noted < 0.1, noted)
        with http.drawing_downloads() as downloads:
            http.note_quote_seconds(0.25)
            http.note_quote_seconds(0.25)
        check("the quotes' seconds added up", downloads.quote_seconds == 0.5, downloads.quote_seconds)
    finally:
        with http._download_cache_lock:
            http._download_cache.clear()


class _Stand:
    """``web``'s drawing with its work stood in for: a chart takes ``seconds``, ``began`` lists the order they began in."""

    def __init__(self, seconds: float = 0.2) -> None:
        self.seconds = seconds
        self.began: list[str] = []
        self.gate: threading.Event | None = None
        self.saved = {name: getattr(web, name) for name in ("resolve_start", "build_figure", "png_bytes", "ChartGeometry")}
        self.chart_lines = web.hover.chart_lines

    def __enter__(self) -> _Stand:
        web.resolve_start = lambda config, front=None: config
        web.png_bytes = lambda figure: b"png"
        web.ChartGeometry = SimpleNamespace(from_figure=lambda figure, drawn: None)
        web.hover.chart_lines = lambda figure: None

        def build(country, drawn):
            self.began.append(f"{drawn.width_px}:{country.key}")
            if self.gate is not None:
                self.gate.wait(10)
            time.sleep(self.seconds)
            return object()

        web.build_figure = build
        return self

    def __exit__(self, *_exc: object) -> None:
        for name, value in self.saved.items():
            setattr(web, name, value)
        web.hover.chart_lines = self.chart_lines


def _config(width: int, *more: str):
    return parse_args(["--na:ca,us", "-s:2001", "--e:2019", f"--dim:{width}x900", *more])


def _until(condition, seconds: float = 10.0) -> bool:
    began = time.monotonic()
    while time.monotonic() - began < seconds:
        if condition():
            return True
        time.sleep(0.01)
    return False


def _started(config) -> web._Job:
    """A job begun on its worker, as ``web._start_job`` does, without a page's session state."""
    job = web._new_job(config, ())
    with web._DRAWINGS_LOCK:
        web._DRAWINGS.append(job)
    threading.Thread(target=web._run_job, args=(job,), daemon=True).start()
    return job


def check_line_of_drawings(check) -> None:
    """The page's drawings."""
    with _Stand(0.05) as stand:
        stand.gate = threading.Event()
        first = _started(_config(1000))
        check("the first begins", _until(lambda: stand.began == ["1000:cdn"]), stand.began)
        second = _started(_config(1100))
        third = _started(_config(1200))
        check("three in the line, in the order asked", web._DRAWINGS == [first, second, third])
        time.sleep(0.15)
        check("the second and third wait", stand.began == ["1000:cdn"], stand.began)
        own = [each.wait.before_next() for each in (first, second, third)]  # to each one's front chart, after which it steps aside (54.39)
        check("what is ahead counted, each drawing once, to its front chart", abs(third.wait.remaining() - sum(own)) < 0.1
              and abs(second.wait.remaining() - sum(own[:2])) < 0.1 and own[1] < second.wait.own_remaining(), (third.wait.remaining(), own))
        third.stopped.set()
        check("a stopped one leaves the line before its turn", _until(lambda: third.done.is_set()) and third not in web._DRAWINGS, web._DRAWINGS)
        stand.gate.set()
        check("the others end", _until(lambda: first.done.is_set() and second.done.is_set()))
        check("each drawn in turn, whole", stand.began == ["1000:cdn", "1000:us", "1100:cdn", "1100:us"], stand.began)
        check("the stopped one drew nothing", not third.drawing.pngs and third.drawing.drawn is None and third.drawing.error is None, third.drawing)
        check("the line is empty, the lock free", not web._DRAWINGS and not web._DRAWING_LOCK.locked())
        check("the first drawing's charts", sorted(first.drawing.pngs) == ["cdn", "us"], sorted(first.drawing.pngs))
        check("no wait of a second: no line in the first's log", "Waited" not in first.drawing.log, first.drawing.log)

    with _Stand(0.6) as stand:
        first = _started(_config(1000, "-c"))
        second = _started(_config(1100, "-c"))
        check("both end", _until(lambda: first.done.is_set() and second.done.is_set()))
        check("the message log names a wait of a second or more", first.drawing.seconds < 1.5 and "Waited" not in first.drawing.log, first.drawing.log)
    with _Stand(1.2) as stand:
        first = _started(_config(1000, "-c"))
        second = _started(_config(1100, "-c"))
        check("both end", _until(lambda: first.done.is_set() and second.done.is_set()))
        check("… “Waited 2 s for an earlier drawing.”", re.search(r"^Waited [12] s for an earlier drawing\.$", second.drawing.log, re.M), second.drawing.log)

    with _Stand(0.05) as stand:
        figures_before = web._FIGURES.to_saved()
        stand.gate = threading.Event()
        job = _started(_config(1000))
        check("a drawing under way", _until(lambda: stand.began == ["1000:cdn"]), stand.began)
        job.stopped.set()
        stand.gate.set()
        check("stopped: it ends", _until(lambda: job.done.is_set()))
        check("… between charts: the second not begun", stand.began == ["1000:cdn"], stand.began)
        check("… and it teaches nothing", web._FIGURES.to_saved() == figures_before)

    # Batch 54.9: a request it would have made is not made, and the readers' ``except Exception`` does not take the stop for a failure.
    with _Stand(0.0) as stand:
        figures_before = web._FIGURES.to_saved()
        reached, left_now, asked = threading.Event(), threading.Event(), []

        def asks(country, drawn):
            stand.began.append(country.key)
            reached.set()
            left_now.wait(5)
            try:
                http._cached(("test", "https://a.example/left_behind"), lambda: asked.append(1) or "answer")
            except Exception as exc:  # noqa: BLE001 - as the readers of the sources do
                stand.began.append(f"taken for a failure: {exc}")

        web.build_figure = asks
        job = _started(_config(1000))
        check("a drawing about to ask a source", reached.wait(10))
        before = job.wait.own_remaining()
        job.leave_behind()
        left = job.wait.own_remaining()
        left_now.set()
        check("left behind: of its wait only the step under way is left", left <= before and left <= web._FIGURES.chart_seconds(1000 * 900) + web._FIGURES.late, (before, left))
        check("… it ends without the request, and without another chart",
              _until(lambda: job.done.is_set()) and not asked and stand.began == ["cdn"], (asked, stand.began))
        check("… no failure: nothing raised, no chart named as failed, no NOT DRAWN line, no traceback",
              job.failure is None and job.drawing.error is None and not job.drawing.failed
              and http.NOT_DRAWN not in job.drawing.log and "Traceback" not in job.drawing.log, (job.failure, job.drawing.failed, job.drawing.log))
        check("… it teaches nothing, and the line and the lock are free",
              web._FIGURES.to_saved() == figures_before and not web._DRAWINGS and not web._DRAWING_LOCK.locked())
        waiting = web._new_job(_config(1100), ())
        waiting.leave_behind()
        check("one left behind before its turn: nothing left of its wait", waiting.wait.own_remaining() == 0.0, waiting.wait.own_remaining())

    with _Stand(0.0):
        web.build_figure = lambda country, drawn: (_ for _ in ()).throw(ValueError("a chart that cannot be drawn"))
        job = _started(_config(1000, "-c"))
        check("a chart failing: named, the drawing ended", _until(lambda: job.done.is_set()) and "cdn" in job.drawing.failed, job.drawing)
        check("… and the line empty", not web._DRAWINGS and not web._DRAWING_LOCK.locked())


def main() -> int:
    results: list[bool] = []

    def check(label: str, condition: bool, detail: object = "") -> None:
        results.append(bool(condition))
        shown = f"  [{detail}]" if not condition and detail != "" else ""
        print(f"{'ok  ' if condition else 'FAIL'} {label}{shown}", flush=True)

    # web's import turned the last good copies on in the person's own folder, where the made-up
    # requests of check_noted (a.example, b.example) were kept until batch 41.2: a folder of its own.
    temp_folders.begin(temp_folders.keep_asked())
    http.enable_last_good_copies(temp_folders.make("check_wait_copies"))
    for group in (check_words, check_figures, check_sum, check_together, check_options_kept, check_page_counts, check_steady, check_noted, check_line_of_drawings, check_record):
        print(f"-- {group.__doc__.splitlines()[0]}")
        try:
            group(check)
        except Exception as exc:  # the group stops; its failure is counted and shown
            check(f"{group.__name__} ran to its end", False, f"{type(exc).__name__}: {exc}")
    print(f"[wait] {sum(results)} of {len(results)} checks passed")
    temp_folders.end(failed=not all(results))
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
