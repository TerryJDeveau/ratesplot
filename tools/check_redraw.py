#!/usr/bin/env python3
"""What a change of the controls draws again, and in what order (54.39, ``ratesplot.redraw``).

Terry, 2026-12-23: the comparison looked at waited for six nations' charts, drawn first though nothing of theirs had
changed. The checks:

* ``basis``: which charts a change draws again. The measure compared, its base and its own units: the comparison alone;
  a nation's own choice: its chart alone; what draws nothing: none; the dates, the size: all; another nation ticked:
  its chart and the comparison, and with the exchange rates every chart that draws them; a new day, a chart too old.
* ``same``: every chart kept for a change is drawn afresh with the new choices, and must come out byte for byte as it
  stood. This is what makes keeping it right, whatever the rule says.
* ``reads``: while a nation's chart is drawn, no module but ``config`` reads a choice the rule sets aside (the
  comparison's, the other nations' boxes), and ``config`` only for the two currencies the rule puts in their place.
* ``order``: the tab in front first, its own downloads alone before it; then the others' side by side, then the others
  in the tabs' order, a tab gone to meanwhile next; an automatic start's data first, as before.
* ``stop``: a chart being drawn stops at its next slow step once the choices have changed, not at its end.

``--cache FOLDER``: the regression set's downloads (no request is made for what it holds). ``--only=NAME,...``.
"""

from __future__ import annotations

import argparse
import contextlib
import io
import sys
import threading
import time
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]

import matplotlib  # noqa: E402

matplotlib.use("Agg")

import pandas as pd  # noqa: E402

import regress_charts  # noqa: E402
from ratesplot import config as settings  # noqa: E402
from ratesplot import http, plotting, redraw, regression, wait  # noqa: E402
from ratesplot.cli import parse_args  # noqa: E402
from ratesplot.compare import CHARTS, build_chart  # noqa: E402
from ratesplot.frontend import png_bytes  # noqa: E402

RESULTS: list[bool] = []
# Three nations of two currencies' kinds and the comparison, amounts and rates drawn, both dates given.
BASE = ["--no-gui", "--na:ca,us,gb", "--yields:10y", "--policy", "--debt", "--reg", "-s:1990", regress_charts.PINNED_END, "--no-cur",
        "--compare:density"]


def check(name: str, passed: bool, detail: object = "") -> None:
    RESULTS.append(bool(passed))
    print(f"{'ok  ' if passed else 'FAIL'} {name}" + ("" if passed else f"  [{str(detail)[:600]}]"))


def choices(*more: str, without: tuple[str, ...] = ()) -> settings.PlotConfig:
    """The choices of ``BASE`` less those starting as ``without`` names, and ``more``."""
    return parse_args([token for token in BASE if not token.startswith(without or ("no such",))] + list(more))


def made_for(config: settings.PlotConfig, age: float = 0.0) -> dict[str, redraw.Made]:
    """Every chart of ``config`` as if just drawn, or ``age`` seconds ago."""
    until = time.monotonic() + settings.DOWNLOAD_MAX_AGE_SECONDS - age
    return {chart.key: redraw.Made(redraw.basis(config, chart.key), until) for chart in CHARTS if getattr(config, chart.show_field)}


def again(before: settings.PlotConfig, after: settings.PlotConfig, age: float = 0.0) -> list[str]:
    """The charts drawn again when ``before`` is changed to ``after``."""
    return list(redraw.plan(after, made_for(before, age), None).to_draw)


# (what is changed, the command line's tokens after the change, those of BASE it leaves out, the charts drawn again)
CHANGES = [
    ("nothing", [], (), []),
    ("the measure compared", ["--compare:population"], ("--compare",), ["compare"]),
    ("the measure compared, to amounts", ["--compare:debt"], ("--compare",), ["compare"]),
    ("the comparison's base", ["--base:us"], (), ["compare"]),
    ("the comparison's own per capita, which a density does not take", ["--compare-per-capita"], (), []),
    ("the comparison's own % of revenue, which a density does not take (58.1)", ["--compare-own-revenue"], (), []),
    ("... and which a debt compared does", ["--compare:debt", "--compare-own-revenue"], ("--compare",), ["compare"]),
    ("the measure compared, to the listed companies' value (25.1)", ["--compare:listed"], ("--compare",), ["compare"]),
    ("the listed companies' value on the nations' charts (25.1)", ["--listed"], (), ["cdn", "us", "uk"]),
    ("the share prices on the nations' charts (25)", ["--stocks"], (), ["cdn", "us", "uk"]),
    ("the hover read-out", ["--no-hover"], (), []),
    ("a nation's own limit", ["--us:max:8"], (), ["us"]),
    ("a nation's own yield terms", ["--cdn:yields:2y,10y"], (), ["cdn"]),
    ("a curve of the nations' charts", ["--gdp"], (), ["cdn", "us", "uk"]),
    ("Start", ["-s:2000"], ("-s",), ["cdn", "us", "uk", "compare"]),
    ("End", ["--e:2025-06-30"], ("--e",), ["cdn", "us", "uk", "compare"]),
    ("the size", ["--dim:1600x900"], (), ["cdn", "us", "uk", "compare"]),
    ("another nation ticked", ["--na:ca,us,gb,de"], ("--na",), ["de", "compare"]),
    ("a nation unticked", ["--na:ca,us"], ("--na",), ["compare"]),
    ("the master currency", ["--master:USD"], (), ["cdn", "uk"]),
]


def check_basis() -> None:
    base = choices()
    for name, more, without, expected in CHANGES:
        found = again(base, choices(*more, without=without))
        check(f"{name}: drawn again {', '.join(expected) or 'none'}", found == expected, found)
    fx = choices("--fx")
    check("another nation ticked, the exchange rates drawn: every chart", again(fx, choices("--fx", "--na:ca,us,gb,jp", without=("--na",)))
          == ["cdn", "us", "uk", "jp", "compare"], again(fx, choices("--fx", "--na:ca,us,gb,jp", without=("--na",))))
    check("... the measure compared, the exchange rates drawn: the comparison alone",
          again(fx, choices("--fx", "--compare:debt", without=("--compare",))) == ["compare"])
    # The master takes effect by the measure compared alone (9.55): under % of GDP the nations' amounts are in no currency.
    before = choices("--master:USD", "--fx")
    after = choices("--master:USD", "--fx", "--compare:fx", without=("--compare",))
    check("a master in effect before and after: the comparison alone", again(before, after) == ["compare"], again(before, after))
    base = choices()
    check("a chart an hour old: drawn again", again(base, base, age=settings.DOWNLOAD_MAX_AGE_SECONDS) == ["cdn", "us", "uk", "compare"])
    check("nothing handed over (a Refresh): every chart", redraw.plan(base, {}, None).to_draw == ("cdn", "us", "uk", "compare"))
    debt = choices("--compare:debt", without=("--compare",))
    per_head = choices("--compare:debt", "--compare-per-capita", without=("--compare",))
    check("the comparison's own per capita, of an amount: the comparison alone", again(debt, per_head) == ["compare"], again(debt, per_head))
    # A blank Start: known only once found, and then kept while only the comparison changes.
    blank = choices("--start:auto", without=("-s",))
    found = replace(blank, start=pd.Timestamp("1981-09-01"))
    dates = redraw.Dates.found(blank, found, time.monotonic() + 100)
    check("a blank Start not found yet: every chart", redraw.plan(blank, made_for(found), None).to_draw == ("cdn", "us", "uk", "compare")
          and redraw.plan(blank, made_for(found), None).dated is None)
    other = choices("--start:auto", "--compare:debt", without=("-s", "--compare"))
    plan = redraw.plan(other, made_for(found), dates)
    check("... found, the measure compared changed: its date kept, the comparison alone", plan.to_draw == ("compare",) and plan.dated is not None
          and plan.dated.start == found.start, plan.to_draw)
    curves = choices("--start:auto", "--gdp", without=("-s",))
    check("... a curve ticked: the start to be found again", redraw.plan(curves, made_for(found), dates).dated is None)
    late = redraw.Dates.found(blank, found, time.monotonic() - 1)
    check("... too old: found again", redraw.plan(blank, made_for(found), late).dated is None)
    tomorrow = replace(blank, end=blank.end + pd.Timedelta(days=1))
    check("... a new day: found again", redraw.plan(tomorrow, made_for(found), dates).dated is None)


def drawn(config: settings.PlotConfig, key: str) -> bytes:
    chart = next(chart for chart in CHARTS if chart.key == key)
    with contextlib.redirect_stdout(io.StringIO()), http.drawing_downloads():
        return png_bytes(build_chart(chart, config))


def check_same() -> None:
    """Charts kept for a change, drawn afresh with the choices after it: the same bytes. Several changes at once, each chart kept through them all."""
    less = ("--reg", "--policy", "--compare")  # quicker to draw
    base = choices("--compare:density", "--dim:1000x800", without=less)
    several = choices("--compare:debt", "--compare-per-capita", "--base:us", "--us:max:8", "--na:ca,us,gb,de", "--no-hover", "--dim:1000x800",
                      without=(*less, "--na"))
    plain, rates = choices("--fx", "--master:USD", "--dim:1000x800", without=less), choices(
        "--fx", "--master:USD", "--compare:fx", "--dim:1000x800", without=less)
    for name, before, after, keys in (
        ("the measure compared, its base and units, another nation's limit and another nation ticked", base, several, ("cdn", "uk")),
        ("the master currency", base, choices("--compare:density", "--master:USD", "--dim:1000x800", without=less), ("us", "compare")),
        ("the measure compared, the exchange rates drawn and a master in effect", plain, rates, ("cdn", "us")),
        ("a nation's own limit and a curve of the nations' charts", base, choices(
            "--compare:density", "--us:max:8", "--gdp", "--dim:1000x800", without=less), ("compare",)),
    ):
        kept = [key for key in keys if key not in again(before, after)]
        differ = [key for key in kept if drawn(before, key) != drawn(after, key)]
        check(f"{name} changed: {', '.join(keys)} kept, byte for byte as drawn afresh", kept == list(keys) and not differ, (kept, differ))


def check_reads() -> None:
    """Who reads the choices set aside while a nation's chart is drawn."""
    aside = set(redraw._COMPARISON_ALONE) | set(redraw._NATIONS_TICKED)
    allowed = {"for_nation", "master_for", "fx_reference"}  # what ``redraw.basis`` puts in their place, and what makes a nation's own settings
    config_file = settings.__file__
    strangers: set[str] = set()
    original = settings.PlotConfig.__getattribute__

    def watched(self, name):
        if name in aside:
            frame, inside = sys._getframe(1), None
            while frame is not None and (frame.f_code.co_filename == config_file or frame.f_code is watched.__code__):
                if frame.f_code.co_filename == config_file:
                    inside = frame.f_code.co_name  # at the end, the one another module called
                frame = frame.f_back
            where = Path(frame.f_code.co_filename).name if frame is not None else "?"
            if where not in ("dataclasses.py", "<string>") and inside not in allowed and not frame.f_code.co_filename.startswith("<"):
                strangers.add(f"{name}: {where} {frame.f_code.co_name}" + (f" through {inside}" if inside else ""))
        return original(self, name)

    every = choices("--fx", "--master:USD", "--gdp", "--interest", "--inflation", "--mortgages", "--dim:1000x800", without=("--reg",))
    counts = choices("--population", "--spreads", "--payments", "--ttm", "--dim:1000x800", without=("--reg", "--debt"))
    settings.PlotConfig.__getattribute__ = watched
    try:
        for config, keys in ((every, ("cdn", "us", "uk")), (counts, ("us", "uk"))):
            for key in keys:
                drawn(config, key)
    finally:
        settings.PlotConfig.__getattribute__ = original
    check("a nation's chart reads none of the choices set aside but through its currencies", not strangers, sorted(strangers))


def ordered(config: settings.PlotConfig, fronts: list[str | None], *, made: dict | None = None, resolve=None, fail: str | None = None) -> list[str]:
    """What ``redraw.draw_charts`` does, by name, with its work stood in for: ``fronts``, the tab in front each time it is asked for (the last for ever)."""
    did: list[str] = []
    asked = iter(fronts)
    last: list[str | None] = [None]

    def front() -> str | None:
        last[0] = next(asked, last[0])
        return last[0]

    def draw(chart, _dated):
        did.append(chart.key)
        if chart.key == fail:
            raise ValueError("made to fail")
        return chart.key

    def found(config, front=None):
        did.append(f"dates, {front} first")
        return replace(config, start=config.start or pd.Timestamp("1981-09-01"))

    original = redraw.download_others
    redraw.download_others = lambda _config, keys: did.append(f"downloads of {' '.join(keys)}")
    try:
        plan = redraw.plan(config, made or {}, None)
        line = wait.Wait.of_config(wait.Figures(), config, plan.to_draw, front=plan.front(fronts[0]))
        with contextlib.redirect_stdout(io.StringIO()), http.drawing_downloads() as downloads:
            redraw.draw_charts(plan, line, downloads, front, resolve=resolve or found, draw=draw,
                               drawn=lambda key, result, _made: did.append(f"{result} shown"),
                               not_drawn=lambda key, _why: did.append(f"{key} not drawn"),
                               front_shown=lambda _dated, _dates, still: did.append(f"front ready, behind: {' '.join(still)}"))
    finally:
        redraw.download_others = original
    return did


def check_order() -> None:
    config = choices()
    rest = ["cdn", "cdn shown", "us", "us shown", "uk", "uk shown"]
    found = ordered(config, ["compare"])
    check("the comparison in front: drawn first, then the others' downloads side by side, then they in the tabs' order", found
          == ["compare", "compare shown", "front ready, behind: cdn us uk", "downloads of cdn us uk", *rest], found)
    found = ordered(config, ["uk"])
    check("a nation in front: likewise", found == ["uk", "uk shown", "front ready, behind: cdn us compare", "downloads of cdn us", *rest[:4], "compare", "compare shown"], found)
    found = ordered(config, ["compare", "uk"])
    check("a tab gone to while the first is drawn: next, before the others' downloads", found
          == ["compare", "compare shown", "uk", "uk shown", "front ready, behind: cdn us", "downloads of cdn us", *rest[:4]], found)
    found = ordered(config, ["compare", "compare", "uk"])
    check("... while the others are downloaded: next too", found[4:6] == ["uk", "uk shown"], found)
    kept = {key: made for key, made in made_for(config).items() if key in ("compare", "cdn")}
    found = ordered(config, ["compare"], made=kept)
    check("the tab in front kept: ready at once, those changed behind it", found
          == ["front ready, behind: us uk", "downloads of us uk", "us", "us shown", "uk", "uk shown"], found)
    found = ordered(choices("--compare:debt", without=("--compare",)), ["compare"], made=made_for(config))
    check("the measure compared changed: the comparison drawn, and nothing else done", found == ["compare", "compare shown"], found)
    # What the wait line counts where the charts kept are known only once the dates are found.
    blank = choices("--start:auto", without=("-s",))
    made = made_for(replace(blank, start=pd.Timestamp("1981-09-01")))
    del made["uk"]
    plan = redraw.plan(blank, made, None)
    line = plan.wait(wait.Figures(), "uk")
    counted: list[list[str]] = []
    with contextlib.redirect_stdout(io.StringIO()), http.drawing_downloads() as downloads:
        redraw.draw_charts(plan, line, downloads, lambda: "uk", resolve=lambda config, front=None: replace(config, start=pd.Timestamp("1981-09-01")),
                           draw=lambda chart, _dated: counted.append(list(line._charts_left)), drawn=lambda *_each: None,
                           not_drawn=lambda *_each: None, front_shown=lambda *_each: None)
    check("a blank Start found as it was: the charts kept are taken off the wait, and off what it learns",
          plan.to_draw == ("cdn", "us", "uk", "compare") and counted == [["uk"]] and line._nations == ["uk"], (counted, line._nations))
    found = ordered(choices("--start:auto", without=("-s",)), ["compare"])
    check("a blank Start: found first with every nation's data, so no downloads after it", found
          == ["dates, compare first", "compare", "compare shown", "front ready, behind: cdn us uk", *rest], found)
    found = ordered(config, ["compare"], fail="compare")
    check("the tab in front failing: said, and the others drawn", found[:3] == ["compare", "compare not drawn", "front ready, behind: cdn us uk"]
          and found[-1] == "uk shown", found)
    found = ordered(config, [None])
    check("no tab in front (a first visit): the first one", found[:2] == ["cdn", "cdn shown"], found)

    # What is asked for before the comparison is shown: its own nations' figures, none of their charts'.
    keys: list[tuple] = []
    inner = http._cached

    def noted(key, download):
        keys.append(key)
        return inner(key, download)

    http._cached = noted
    try:
        with contextlib.redirect_stdout(io.StringIO()), http.drawing_downloads():
            dated = plotting.resolve_start(config, front="compare")
            before = len(keys)
            build_chart(CHARTS[-1], dated)
        compared = {str(key) for key in keys}
        keys.clear()
        with contextlib.redirect_stdout(io.StringIO()), http.drawing_downloads():
            for chart in CHARTS[:3]:
                build_chart(chart, dated)
        nations = {str(key) for key in keys}
    finally:
        http._cached = inner
    check(f"both dates given: nothing asked for to find them; {len(compared)} requests for the densities, {len(nations)} for the three nations' charts",
          before == 0 and len(compared) < len(nations) / 2, (before, len(compared), len(nations)))


def check_stop() -> None:
    """A chart with its regression segments, left behind as they are being fitted."""
    config = choices("--gdp", "--interest")
    chart = CHARTS[0]
    stopped = threading.Event()
    calls = SimpleNamespace(made=0)
    original = regression.fit_pieces

    def fit_pieces(*args, **kwargs):
        calls.made += 1
        if calls.made == 2:
            stopped.set()
        return original(*args, **kwargs)

    ended = "drawn to its end"
    regression.fit_pieces = fit_pieces
    regression._fits.clear()  # those an earlier check made
    try:
        with contextlib.redirect_stdout(io.StringIO()), http.drawing_downloads(stopped=stopped):
            build_chart(chart, config)
    except http.DrawingStopped:
        ended = "stopped"
    finally:
        regression.fit_pieces = original
    check("a chart left behind stops at its next slow step", ended == "stopped" and calls.made == 2, (ended, calls.made))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--cache", type=Path, default=ROOT / "out" / "download_cache")
    groups = {"basis": check_basis, "same": check_same, "reads": check_reads, "order": check_order, "stop": check_stop}
    parser.add_argument("--only", default=",".join(groups))
    args = parser.parse_args()
    regress_charts.install_disk_cache(http, args.cache)
    for name in args.only.split(","):
        began = time.monotonic()
        groups[name]()
        print(f"[{name}] {time.monotonic() - began:.1f} s")
    print(f"[redraw] {sum(RESULTS)} of {len(RESULTS)} checks passed")
    return 0 if all(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
