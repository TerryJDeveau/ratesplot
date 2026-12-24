#!/usr/bin/env python3
"""Large percentages drawn as multiples, on a logarithmic axis (54.41; ``changes.wants_multiples``, ``axes._MultipleScale``).

* The rule at its edges: more than a quarter of the curves, above 200 % or below -50 %, none ever at -100 %; a curve with
  nothing in the window not counted; what a curve shows in the window, its values at the window's two ends among it.
* The axis: its ticks from 0.1x to 1Mx, 1x wherever it is in view; the ticks between; the limits, and room made for a legend.
* The comparison: against a base nation, the base's flat line not counted; both sides alike, named for the base; the same
  choices over two windows on two axes; a TTM change; differences in points, never.
* A nation's chart of TTM changes: one kind as multiples on the right, the others in per cent on the left, or with
  rates there on an axis of their own next outside the right one; another unit's curves on the left where it is free,
  else outside; the legend's words.
* The curves keep their per cent: Export chart's figures and units, between two points on the line as drawn; the read-out
  and the line labels say both; the read-out's points on the drawn line, a projection's days between two points too.

    python tools/check_multiples.py [--cache out/download_cache]
"""
from __future__ import annotations

import argparse
import contextlib
import io
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.dates import date2num
from matplotlib.figure import Figure
from matplotlib.legend import Legend
from matplotlib.text import Annotation

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

from regress_charts import PINNED_END, install_disk_cache  # noqa: E402

from ratesplot import cli, compare, export, hover, http  # noqa: E402
from ratesplot.axes import MULTIPLE_SCALE, ExtraAxis, as_percent, configure_extra_axis, format_multiple, move_limits, set_extra_ylim  # noqa: E402
from ratesplot.changes import multiple_said, values_in_window, wants_multiples  # noqa: E402
from ratesplot.config import DATE_COLUMN, nation_by_key  # noqa: E402
from ratesplot.plotting import add_macro_line, resolve_start  # noqa: E402

MULTIPLES_OF_A_YEAR = "Multiple of a Year Earlier (Log Scale)"
# "8.1x (+710%)", "1.03x (+3.4%)", "0.766x (−23.4%)", "1x (0.0%)", a projection's after "≈".
BOTH_WAYS = re.compile(r"≈?[\d.]+[KMBT]?x \([+−]?[\d,]+(\.\d)?%\)")
FAILED: list[str] = []
TOTAL = 0


def check(name: str, ok: object, detail: object = "") -> None:
    global TOTAL
    TOTAL += 1
    print(f"  {'ok  ' if ok else 'FAIL'} {name}" + ("" if ok else f": {str(detail)[:600]}"))
    if not ok:
        FAILED.append(name)


def drawn(chart: str, *tokens: str):
    """One chart of a command line, quietly, laid out: its figure and its settings."""
    with contextlib.redirect_stdout(io.StringIO()):
        config = resolve_start(cli.parse_args(["--no-gui", PINNED_END, "--no-cur", *tokens]))
        figure = compare.build_chart(next(each for each in compare.CHARTS if each.key == chart), config)
    figure.canvas.draw()
    return figure, config


def labels(figure) -> list[str]:
    return [ax.get_ylabel() for ax in figure.axes if ax.yaxis.get_visible()]


def scales(figure) -> list[str]:
    return [ax.get_yscale() for ax in figure.axes if ax.yaxis.get_visible()]


def on(figure, side: int) -> set[str]:
    """The curves on one of a figure's axes, by their exported names less what follows the comma."""
    return {export.series_of(line)[0].split(",")[0] for line in figure.axes[side].get_lines() if export.series_of(line)}


def legend_of(figure) -> list[str]:
    return [text.get_text() for legend in figure.findobj(Legend) for text in legend.get_texts() if text.get_text()]


def ticks(low: float, high: float) -> tuple[list[str], object]:
    """The tick labels of an axis of multiples drawn from ``low`` to ``high`` per cent, and its axes."""
    figure = Figure(figsize=(16, 12), dpi=100)
    FigureCanvasAgg(figure)
    ax = figure.subplots()
    ax.plot([0, 1], [low, high])
    config = cli.parse_args(["--no-gui"])
    extra = ExtraAxis(ax, "Multiple", format_multiple, multiples=True)
    configure_extra_axis(ax, config, extra)
    set_extra_ylim(extra)
    figure.canvas.draw()
    return [text.get_text() for text in ax.get_yticklabels() if text.get_text()], ax


def the_rule() -> None:
    print("The rule at its edges")
    calm, far, low = np.array([-10.0, 5.0]), np.array([0.0, 250.0]), np.array([-60.0, 3.0])
    for name, curves, wanted in (
        ("one curve in four is not more than a quarter", [far, calm, calm, calm], False),
        ("one in three is", [far, calm, calm], True),
        ("two in seven are", [far, low, *[calm] * 5], True),
        ("one in five is not", [far, *[calm] * 4], False),
        ("below -50 % counts as above 200 % does", [low, calm, calm], True),
        ("exactly 200 % does not count", [np.array([0.0, 200.0])], False),
        ("200.001 % does", [np.array([0.0, 200.001])], True),
        ("exactly 200 % worked out in binary, 0.6 over 0.2, does not", [np.array([(0.6 / 0.2 - 1) * 100]), np.array([(4.2 / 1.4 - 1) * 100])], False),
        ("exactly -50 % does not count", [np.array([0.0, -50.0])], False),
        ("-50.001 % does", [np.array([0.0, -50.001])], True),
        ("a curve at -100 % keeps every one in even steps", [far, far, np.array([5.0, -100.0])], False),
        ("one below it too", [far, far, np.array([5.0, -130.0])], False),
        ("-99.9 % does not", [far, far, np.array([5.0, -99.9])], True),
        ("a curve with nothing in the window is not counted", [far, calm, calm, np.array([np.nan]), np.array([])], True),
        ("breaks in a curve are passed over", [np.array([np.nan, 300.0, np.nan]), calm], True),
        ("no curve, no multiples", [], False),
    ):
        check(name, wants_multiples(curves) is wanted, wants_multiples(curves))
    figure = Figure()
    ax = figure.subplots()
    x = date2num(pd.DatetimeIndex(["1990-01-01", "2000-01-01", "2010-01-01"]))
    (line,) = ax.plot(x, [0.0, 400.0, 0.0])
    start, end = pd.Timestamp("2004-12-31"), pd.Timestamp("2008-01-01")
    seen = values_in_window([line], start, end)
    check("a line across the window shows its values at the window's ends", np.nanmax(seen) > 190 and np.nanmax(seen) < 210 and np.isfinite(seen).sum() == 2, seen)
    (steps,) = ax.plot(x, [0.0, 400.0, 0.0], drawstyle="steps-post")
    check("a value in force since before the window counts", np.nanmax(values_in_window([steps], start, end)) == 400.0)
    check("one from before it alone does not", np.nanmax(values_in_window([steps], pd.Timestamp("2010-01-01"), pd.Timestamp("2012-01-01"))) == 0.0)


def the_axis() -> None:
    print("The axis")
    for value, wanted in ((-90, "0.1x"), (0, "1x"), (100, "2x"), (900, "10x"), (9_900, "100x"), (99_900, "1Kx"), (999_900, "10Kx"), (9_999_900, "100Kx"), (99_999_900, "1Mx")):
        check(f"{value:,} % is {wanted}", format_multiple(value) == wanted, format_multiple(value))
    texts, _ax = ticks(-92, 150_000_000)
    powers = ["0.1x", "1x", "10x", "100x", "1Kx", "10Kx", "100Kx", "1Mx"]
    check("from 0.08x to 1.5Mx: every power of ten", [text for text in texts if text in powers] == powers, texts)
    texts, ax = ticks(-40, 1_200)
    check("from 0.6x to 13x: 1x, 2x, 5x and 10x among the ticks", {"1x", "2x", "5x", "10x"} <= set(texts), texts)
    low, high = ax.get_ylim()
    heights = ax.transAxes.inverted().transform(ax.transData.transform([(0, as_percent(m)) for m in (1, 2, 4, 8)]))[:, 1]
    check("a doubling is the same height anywhere", np.allclose(np.diff(heights), np.diff(heights)[0]), heights)
    check("the scale is its own, the data as they were", ax.get_yscale() == MULTIPLE_SCALE and list(ax.get_lines()[0].get_ydata()) == [-40, 1_200])
    minor = [each for each in ax.yaxis.get_minorticklocs() if low <= each <= high]  # the locator's own list runs past the axis, as a log axis's does
    check("unlabelled ticks at the whole multiples between", {300, 500, 700, 800} <= {round(each) for each in minor}
          and not any(text.get_text() for text in ax.get_yticklabels(minor=True)), minor)
    for top in (True, False):
        _texts, ax = ticks(-40, 1_200)
        before = ax.transAxes.inverted().transform(ax.transData.transform([(0, 0.0), (0, 500.0)]))[:, 1]
        far_side = ax.get_ylim()[0 if top else 1]
        move_limits(ax, 0.25, top=top)
        after = ax.transAxes.inverted().transform(ax.transData.transform([(0, 0.0), (0, 500.0)]))[:, 1]
        wanted = before / 1.25 if top else 1 - (1 - before) / 1.25
        check(f"room made for a legend at the {'top' if top else 'bottom'}: every height squeezed by the same share", np.allclose(after, wanted)
              and ax.get_ylim()[0 if top else 1] == far_side, (before, after))
    for value, wanted in ((710.0, "8.1x (+710%)"), (3.4, "1.03x (+3.4%)"), (-60.0, "0.4x (−60.0%)"), (0.0, "1x (0.0%)"), (13_370.4, "135x (+13,370%)"), (99.96, "2x (+100%)")):
        check(f"{value} written {wanted}", multiple_said(value) == wanted, multiple_said(value))


def the_comparison() -> None:
    print("The comparison")
    figure, config = drawn("compare", "--na:ca,us,gb,de,au", "--com:density", "--base:ca", "-l", "-s:1950")
    check("the density against Canada: both sides multiples of Canada", labels(figure) == ["Multiple of Canada (Log Scale)"] * 2 and scales(figure) == [MULTIPLE_SCALE] * 2,
          (labels(figure), scales(figure)))
    check("the two sides alike", figure.axes[0].get_ylim() == figure.axes[1].get_ylim())
    check("the legend names no axis", legend_of(figure) and not any("axis" in text for text in legend_of(figure)), legend_of(figure))
    base = next(line for line in figure.axes[1].get_lines() if export.series_of(line) and export.series_of(line)[0].startswith("Canada"))
    check("Canada flat at 1x, drawn", set(np.asarray(base.get_ydata())) == {0.0})
    ends = [text.get_text() for ax in figure.axes for text in ax.texts if isinstance(text, Annotation)]
    check("the line labels say both", len(ends) == 5 and all(BOTH_WAYS.fullmatch(text) for text in ends), ends)
    read_and_exported(figure, config, "compare", "the density against Canada")

    # The U.S.' GDP is some five times Germany's, the others' under it: one of three goes far, or one of four.
    for others, wanted in (("us,gb,fr", True), ("us,gb,fr,jp", False)):
        figure, _config = drawn("compare", f"--na:{others}", "--com:gdp", "--base:de", "-s:2005")
        far = "one in three" if wanted else "one in four"
        check(f"the base's flat line not counted: {far} beside it{' (one in four with it)' if wanted else ''}",
              (labels(figure)[0] == "Multiple of Germany (Log Scale)") is wanted and (labels(figure)[0] == "% above or below Germany") is not wanted, labels(figure))
    found = [labels(drawn("compare", "--na:ca,gb,de,au", "--com:gdp", "--base:ca", f"-s:{start}")[0])[1] for start in (1955, 2012)]
    check("the same choices over two windows: two axes", found == ["Multiple of Canada (Log Scale)", "% above or below Canada"], found)
    figure, _config = drawn("compare", "--na:ca,us,jp", "--com:debt", "--base:ca", "-s:2000", "--no-end-rates")
    check("amounts at each date's rate: the axis says so", labels(figure) == ["Multiple of Canada, at each date's rate (Log Scale)"] * 2, labels(figure))
    figure, config = drawn("compare", "--na:ca,us", "--com:fx", "--base:silver", "--ttm", "-l", "-s:1978", "--e:1982")
    check("a TTM change: multiples of a year earlier", labels(figure) == [MULTIPLES_OF_A_YEAR] * 2, labels(figure))
    read_and_exported(figure, config, "compare", "silver's TTM change")
    for name, tokens in (("a TTM change against a base, in points", ["--com:gdp", "--ttm", "--base:ca", "-s:1950"]),
                         ("debt as % of GDP against a base, in points", ["--debt", "--com:debt", "-r", "--base:ca", "-s:1950"]),
                         ("the shares of the total", ["--com:gdp", "--base-total", "-s:1950"])):
        figure, _config = drawn("compare", "--na:ca,us,gb,jp", *tokens)
        check(f"{name}: never multiples", MULTIPLE_SCALE not in scales(figure), (labels(figure), scales(figure)))


def a_nations_chart() -> None:
    print("A nation's chart: South Korea's of 1997 and 1998, when the won lost half its value and debt and GDP did not")
    won = {"USD per KRW", "CAD per KRW"}
    korea = ["--na:ca,us,kr", "--fx", "--ttm", "-s:1993", "--e:2005"]
    figure, config = drawn("kr", *korea, "--debt", "--gdp", "-l")
    check("the rates as multiples on the right, debt and GDP in per cent on the left", labels(figure) == ["TTM % change", MULTIPLES_OF_A_YEAR]
          and scales(figure) == ["linear", MULTIPLE_SCALE] and on(figure, 1) == won and len(on(figure, 0)) == 2, (labels(figure), on(figure, 0), on(figure, 1)))
    said = legend_of(figure)
    check("the legend says which axis each is on", len(said) == 4 and [text.rsplit(" (", 1)[1] for text in said] == ["left axis)"] * 2 + ["right axis)"] * 2, said)
    ends = {text.get_text() for ax in figure.axes[:1] for text in ax.texts if isinstance(text, Annotation)}
    check("those in even steps labelled in per cent alone", len(ends) == 2 and all(re.fullmatch(r"[+−][\d.]+%", text) for text in ends), ends)
    read_and_exported(figure, config, "kr", "South Korea's", only=won)

    figure, _config = drawn("kr", *korea, "--debt", "--gdp", "--policy")
    check("with the policy rate: its change in points alone on the left, debt's and GDP's in per cent on an axis of their own (decision 270)",
          labels(figure) == ["TTM change (percentage points)", MULTIPLES_OF_A_YEAR, "TTM % change"] and scales(figure) == ["linear", MULTIPLE_SCALE, "linear"]
          and len(on(figure, 0)) == 1 and on(figure, 1) == won and len(on(figure, 2)) == 2, (labels(figure), scales(figure), [on(figure, side) for side in range(3)]))
    said = [text.rsplit(" (", 1)[1] for text in legend_of(figure)]
    check("the legend says so", sorted(said) == ["left axis)"] + ["outer right axis)"] * 2 + ["right axis)"] * 2, said)
    figure, _config = drawn("kr", *korea, "--gdp", "--policy", "--pay")
    # By where each stands, left to right: the figure keeps its axes in the order they were made.
    stand = sorted(range(4), key=lambda side: figure.axes[side].yaxis.get_tightbbox(figure.canvas.get_renderer()).x0)
    check("and with the balance of payments: outside that, three on the right", [figure.axes[side].get_ylabel() for side in stand]
          == ["TTM change (percentage points)", MULTIPLES_OF_A_YEAR, "TTM % change", "TTM Change in Nominal KRW"]
          and [len(on(figure, side)) for side in stand] == [1, 2, 1, 3], [(figure.axes[side].get_ylabel(), on(figure, side)) for side in stand])
    said = [text.rsplit(" (", 1)[1] for text in legend_of(figure)]
    check("the legend tells the three apart", sorted(said) == sorted(["left axis)", "middle right axis)"] + ["right axis)"] * 2 + ["outer right axis)"] * 3), said)
    edges = [figure.axes[side].yaxis.get_tightbbox(figure.canvas.get_renderer()) for side in stand[1:]]
    check("no axis over another, none past the picture's edge", all(nearer.x1 < further.x0 + 1 for nearer, further in zip(edges, edges[1:])) and edges[-1].x1 <= figure.bbox.x1, edges)
    figure, _config = drawn("kr", *korea, "--policy")
    check("with the policy rate alone: points on the left, the legend's words still there", labels(figure) == ["TTM change (percentage points)", MULTIPLES_OF_A_YEAR]
          and all(text.endswith(" axis)") for text in legend_of(figure)), (labels(figure), legend_of(figure)))
    figure, _config = drawn("kr", *korea)
    check("the rates alone: both sides multiples, the legend plain", labels(figure) == [MULTIPLES_OF_A_YEAR] * 2 and not any("axis" in text for text in legend_of(figure)),
          (labels(figure), legend_of(figure)))
    figure, _config = drawn("kr", *korea, "--pay")
    check("beside the balance of payments, nothing else on the left: its two curves and their balance, in won, take it, nothing shaded (54.46)", labels(figure) == ["TTM Change in Nominal KRW", MULTIPLES_OF_A_YEAR]
          and len(on(figure, 0)) == 3 and not figure.axes[0].collections, (labels(figure), on(figure, 0)))
    figure, _config = drawn("kr", *korea, "--pay", "--gdp")
    check("and with GDP on the left: outside the right axis", labels(figure) == ["TTM % change", MULTIPLES_OF_A_YEAR, "TTM Change in Nominal KRW"]
          and sum(text.endswith("(outer right axis)") for text in legend_of(figure)) == 3, (labels(figure), legend_of(figure)))
    figure, _config = drawn("kr", *korea, "--debt", "-r")
    check("under % of GDP, debt's change in points takes the left", labels(figure) == ["TTM change in % of TTM GDP (percentage points)", MULTIPLES_OF_A_YEAR], labels(figure))
    figure, _config = drawn("kr", "--na:ca,us,kr", "--fx", "--ttm", "--debt", "--gdp", "-s:2001", "--e:2012")
    check("the same choices from 2001: every change in even steps, as before 10.5", labels(figure) == ["TTM % change"] * 2 and not any("axis" in text for text in legend_of(figure)),
          (labels(figure), legend_of(figure)))


def read_and_exported(figure, config, key: str, name: str, only: set[str] | None = None) -> None:
    """The multiples on ``figure``: Export chart's figures and the read-out, against the lines as drawn."""
    lines = {}
    for line in figure.axes[1].get_lines():
        marked = export.series_of(line)
        if marked is not None:
            lines.setdefault(marked[0], []).append(line)
    data = export.chart_data(figure, config if key == "compare" else config.for_nation(key), key)
    dates = date2num(pd.DatetimeIndex(data.dates))
    units = {data.units[data.names.index(each)] for each in lines}
    check(f"{name}: exported in %", units == {"%"}, units)
    off, between = 0.0, 0
    for each, pieces in lines.items():
        column = np.array([np.nan if row[data.names.index(each)] is None else row[data.names.index(each)] for row in data.values], dtype=float)
        for line in pieces:
            xy = np.asarray(line.get_xydata(), dtype=float)
            if line.get_drawstyle().startswith("steps") or len(xy) < 2:
                continue
            inside = (dates > xy[0, 0]) & (dates < xy[-1, 0]) & np.isfinite(column)
            # Where the line runs at each date, by its own picture: straight between two points on the canvas.
            points = line.axes.transData.transform(xy)
            at = np.interp(dates[inside], xy[:, 0], points[:, 1])
            exported = line.axes.transData.transform(np.column_stack([dates[inside], column[inside]]))[:, 1]
            good = np.isfinite(at) & np.isfinite(exported)
            off = max(off, float(np.max(np.abs(at - exported)[good], initial=0.0)))
            between += int((good & ~np.isin(dates[inside], xy[:, 0])).sum())
    check(f"{name}: each figure where its line is drawn ({between:,} between two points)", off < 1e-6, f"{off:.2g} px")
    curves = [curve for curve in hover.chart_lines(figure).curves if curve.name in lines]
    texts = [text for curve in curves for text in curve.texts]
    check(f"{name}: the read-out says both ({len(texts):,} values)", texts and all(BOTH_WAYS.fullmatch(text) for text in texts),
          [text for text in texts if not BOTH_WAYS.fullmatch(text)][:5])
    changes = [text for curve in curves for text in curve.changes]
    check(f"{name}: its changes stay in points", changes and all(re.search(r"\b(bp|pp)\b|no change", text) for text in changes), changes[:5])
    if only is not None:
        check(f"{name}: the multiples are the kind that goes far, no other", {each.split(",")[0] for each in lines} == only, set(lines))


def the_projections() -> None:
    """A projection to today, which no chart ended in the past has: two made-up nations' debts, drawn, compared and moved as the comparison does."""
    print("A projection, drawn between two points")
    figure = Figure(figsize=(16, 12), dpi=100)
    FigureCanvasAgg(figure)
    left = figure.subplots()
    right = left.twinx()
    config = cli.parse_args(["--no-gui", "-s:2015", "--e:2026-09-01"])
    days = pd.DatetimeIndex(["2015-01-01", "2020-01-01", "2025-01-01", "2026-09-01"])
    curves = []
    for nation, amounts in ((nation_by_key("cdn"), [10.0, 12.0, 14.0, 15.0]), (nation_by_key("us"), [40.0, 80.0, 90.0, 100.0])):
        before = set(left.get_lines())
        line = add_macro_line(left, pd.DataFrame({DATE_COLUMN: days, "debt": amounts}), enabled=True, column="debt", label=nation.name,
                              style={"color": "black"}, value_format=str, strength=0.4, projected_from=days[2])
        curve = compare._Drawn(nation, [line], [(line, lambda value: f"≈{value}")], config)
        curve.artists = set(left.get_lines()) - before
        curves.append(curve)
    compare._against_base(left, curves, points=False)
    moved = compare._as_multiples(curves, right, config, against_base=True)
    check("one nation of one beside the base, up to 6.7x: multiples, every line moved, the base's too", moved and not left.get_lines() and len(right.get_lines()) == 4,
          (moved, left.get_lines(), right.get_lines()))
    extra = ExtraAxis(right, "Multiple", format_multiple, multiples=True)
    configure_extra_axis(right, config, extra)
    set_extra_ylim(extra)
    left.set_xlim(days[0], days[-1])
    figure.canvas.draw()
    height, off, seen = figure.bbox.height, 0.0, 0
    for line, curve in zip(right.get_lines(), hover.chart_lines(figure).curves):
        if curve.projected:
            points = right.transData.transform(np.asarray(line.get_xydata(), dtype=float))
            for run in curve.runs:
                seen += len(run.x)
                off = max(off, float(np.max(np.abs(np.interp(run.x, points[:, 0], height - points[:, 1]) - run.y))))
    # hover.py fills in a projection's days in even steps of per cent, where the axis draws them in the multiple's
    # logarithm: a pixel apart where the multiple itself grows 14 % within the projection.
    check(f"the read-out's {seen:,} points of the projections on their lines, one 11 % up in 20 months", seen > 100 and off < 0.5, f"{off:.2g} px, {seen}")
    said = [formatter(1100.0) for _line, formatter in curves[1].end_labels]
    check("a projected value's label still marked “≈”", said == ["≈12x (+1,100%)"], said)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--cache", type=Path, help="download cache folder (default out/download_cache)")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    install_disk_cache(http, (args.cache or ROOT / "out" / "download_cache").resolve())
    the_rule()
    the_axis()
    the_comparison()
    a_nations_chart()
    the_projections()
    print(f"[multiples] {TOTAL - len(FAILED)} of {TOTAL} checks passed")
    return 1 if FAILED else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
