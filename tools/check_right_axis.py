"""Batch 40: a right axis in its one series' colour, its title in the currency, the inflation curve's name, the note.

Each chart is drawn through ``plotting.build_figure`` from the regression set's downloads, and the axes read as drawn:

* 40.1: which right axis is coloured, on the title, tick labels, tick marks and spine alike, and which stays black: one
  series with others on the chart, the only series on it, two on the axis, a level, the index on the right axis and
  outside it, the population, --reg's pieces not counted; the left axis where it mirrors the right, and otherwise as it was;
* 40.5: the right axis's title under each measure, its currency named once and first, the axes not in a currency as they
  were;
* 40.4: the inflation curve's name in the legend, and a character the output's encoding lacks not stopping the program;
* 40.3: the note on a month with no index, on the charts that show one and no others;
* 54.45: a term an axis's title shortens in full where it fits; 54.46: the balance of payments' shading in the legend, each
  colour the chart has;
* 54.28: the room above and below the Compare tab's exchange rates, a floor of its own; the price indexes compared as they
  were;
* seen with batch 40: every y axis inside the picture on the charts that ran past it; the price index's last figure held across
  its month, or to the End if that comes first, and the population's line not held.

    python tools/check_right_axis.py [--cache out/cache_b24s2]
"""
from __future__ import annotations

import argparse
import io
import sys
from pathlib import Path

import numpy as np
from matplotlib.colors import to_hex
from matplotlib.dates import num2date
from matplotlib.figure import Figure
from matplotlib.legend import Legend
from matplotlib.patches import Rectangle

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

from regress_charts import PINNED_END, install_disk_cache  # noqa: E402

from ratesplot import cli, compare, export, http, plotting  # noqa: E402
from ratesplot.config import COMPARED_FX_MIN_PAD_DECADES, MACRO_MIN_PAD_DECADES, MACRO_PAD_FRACTION, MACRO_PLOT_STYLES, MARKET_DEBT_BESIDE_NET  # noqa: E402
from ratesplot.console import this_thread_output_to, tolerant_output  # noqa: E402
from ratesplot.plotting import COUNTRIES, build_figure, resolve_start  # noqa: E402

BLACK = "#000000"
GDP, INTEREST, NET = (to_hex(MACRO_PLOT_STYLES[key]["color"]) for key in ("gdp", "interest", "net_debt"))
FEDERAL = to_hex(MACRO_PLOT_STYLES["debt_f"]["color"])
INDEX, POPULATION = to_hex("deeppink"), to_hex("darkgoldenrod")

# The command line, then the colours expected of the right axis and of the axis outside it (None: there is none).
COLOURS: dict[str, tuple[list[str], str, str | None]] = {
    "GDP and a yield": (["-u", "--gdp", "--yields:10"], GDP, None),
    "interest and a yield": (["-u", "--interest", "--yields:10"], INTEREST, None),
    "debt and a yield: black is its colour": (["-u", "--debt", "--yields:10"], BLACK, None),
    "GDP and the policy rate": (["-u", "--gdp", "--policy"], GDP, None),
    "GDP and inflation": (["-u", "--gdp", "--inflation"], GDP, None),
    "GDP alone on the chart": (["-u", "--gdp"], BLACK, None),
    "two on the axis": (["-u", "--gdp", "--debt"], BLACK, None),
    "three on the axis and a yield": (["-u", "--gdp", "--debt", "--interest", "--yields:10"], BLACK, None),
    "one level and a yield": (["-u", "--debt:f", "--yields:10"], FEDERAL, None),
    "two levels and a yield": (["-u", "--debt:fs", "--yields:10"], BLACK, None),
    "the UK's net debt and a yield": (["--nations:gb", "--aggregate:net", "--yields:10"], NET, None),
    "the UK's gross and net debt and a yield": (["--nations:gb", "--aggregate:gross,net", "--yields:10"], BLACK, None),
    "the UK's debt at market value, in a colour of its own, and a yield": (["--nations:gb", "--aggregate:market", "--yields:10"], to_hex(MARKET_DEBT_BESIDE_NET), None),
    "the UK's three debts and a yield": (["--nations:gb", "--aggregate:gross,net,market", "--yields:10"], BLACK, None),
    "Germany's debt at market value and a yield": (["--nations:de", "--aggregate:market", "--yields:10"], NET, None),
    "Japan's debt at market value and a yield": (["--nations:jp", "--aggregate:market", "--yields:10"], NET, None),
    "Japan's debt at both values and a yield": (["--nations:jp", "--aggregate:gross,market", "--yields:10"], BLACK, None),
    "as % of GDP, interest and a yield": (["-u", "-r", "--interest", "--yields:10"], INTEREST, None),
    "--reg's pieces are not series": (["-u", "--gdp", "--yields:10", "--reg"], GDP, None),
    "the index on the right axis and a yield": (["-u", "--cpi", "--yields:10"], INDEX, None),
    "the index alone on the chart": (["-u", "--cpi"], BLACK, None),
    "GDP, and the index outside": (["-u", "--gdp", "--cpi"], GDP, INDEX),
    "two on the axis, and the index outside": (["-u", "--gdp", "--debt", "--cpi"], BLACK, INDEX),
    "debt, and the population outside": (["-u", "--debt", "--population"], BLACK, POPULATION),
}

# The charts whose left axis repeats a coloured right axis, having nothing of its own, and that colour.
MIRRORS = {"GDP, and the index outside": GDP}

# The command line, then the right axis's title.
TITLES: dict[str, tuple[list[str], str]] = {
    "U.S.": (["-u", "--debt"], "Nominal USD (Log Scale)"),
    "Canada": (["-c", "--debt"], "Nominal CAD (Log Scale)"),
    "the UK": (["--nations:gb", "--debt"], "Nominal GBP (Log Scale)"),
    "Germany": (["--nations:de", "--debt", "-s:2010"], "Nominal EUR (Log Scale)"),
    "per capita": (["-u", "--debt", "-p"], "Nominal USD per Capita (Log Scale)"),
    "inflation adjusted": (["-c", "--debt", "--constant"], "Inflation Adjusted CAD at 2026-09 Prices (Log Scale)"),
    "inflation adjusted per capita": (["-c", "--debt", "--constant", "-p"], "Inflation Adjusted CAD per Capita at 2026-09 Prices (Log Scale)"),
    "as % of GDP: no currency": (["-u", "--debt", "-r"], "Percent of TTM GDP (Log Scale)"),
    "the listed companies' value alone (25.1)": (["-u", "--listed"], "Nominal USD (Log Scale)"),
    "as % of own revenue: no currency": (["-u", "--debt:f", "--own"], "Percent of Own TTM Revenue (Log Scale)"),
}
MASTER_TITLES: dict[str, tuple[list[str], str, str]] = {
    "in a master currency": (["-c", "-u", "--debt", "--master:USD"], "Nominal USD (at ", " per CAD, 2026-09-01 – Log Scale)"),
    "per capita in a master currency": (["-c", "-u", "--debt", "-p", "--master:USD"], "Nominal USD per Capita (at ", " per CAD, 2026-09-01 – Log Scale)"),
    "inflation adjusted in a master currency": (["-c", "-u", "--debt", "--constant", "--master:USD"], "Inf. Adj. USD at 2026-09 Prices (at ", " per CAD, 2026-09-01 – Log Scale)"),
}

RISE_NOTE = ("  Note: no U.S. consumer price index for 2025-10: the Bureau of Labor Statistics collected no prices in the 2025 "
             "shutdown, so no 12-month rise for 2025-10 or 2026-10")
HOLD = "; the index's line holds 2025-09's across the month"
# Charts whose left or right axis ran past the picture's edge before 7.16, and two that never did.
INSIDE: dict[str, list[str]] = {
    "a mirrored left axis, per person": ["--na:de", "--gdp", "-p", "-l", "-s:1950"],
    "a mirrored left axis beside the index": ["-u", "--gdp", "--cpi", "-s:2010"],
    "a mirrored left axis, to 1996": ["--na:de", "--gdp", "--debt", "-s:1985", "--e:1996"],
    "the index on its own axis": ["--gdp", "--debt", "--na:us", "--cpi", "-l", "--reg", "-s:1990"],
    "the population on its own axis": ["--gdp", "--debt", "--na:ca", "--population", "-l", "-s:1990"],
    "the defaults": ["-u"],
}

# The command line, then the note expected in full (None: no note).
NOTES: dict[str, tuple[list[str], str | None]] = {
    "the inflation curve over the month": (["-u", "--inflation", "-s:2025-01-01"], RISE_NOTE + "."),
    "the index over the month": (["-u", "--cpi", "-s:2025-01-01"], "  Note: no U.S. consumer price index for 2025-10: the Bureau of Labor Statistics collected no prices in the 2025 shutdown" + HOLD + "."),
    "both over the month": (["-u", "--inflation", "--cpi", "-s:2025-01-01"], RISE_NOTE + HOLD + "."),
    "the window inside the month": (["-u", "--inflation", "-s:2025-10-05", "--e:2025-10-20"], RISE_NOTE + "."),
    "the inflation curve before the month": (["-u", "--inflation", "-s:2024-01-01", "--e:2025-09-30"], None),
    "the inflation curve between the two": (["-u", "--inflation", "-s:2025-11-01", "--e:2026-09-30"], None),
    "the index a year on": (["-u", "--cpi", "-s:2026-10-01", "--e:2026-11-30"], None),
    "Canada's curve over the month": (["-c", "--inflation", "-s:2025-01-01"], None),
    "debt over the month": (["-u", "--debt", "-s:2025-01-01"], None),
}


def drawn(tokens: list[str]) -> tuple[dict, list[str]]:
    """The figures of a command line, with what its drawing printed."""
    printed: list[str] = []
    with this_thread_output_to(printed.append):
        config = resolve_start(cli.parse_args(["--no-gui", PINNED_END, *tokens]))
        figures = {country.key: build_figure(country, config) for country in COUNTRIES if getattr(config, country.show_field)}
    return figures, "".join(printed).splitlines()


def axis_colours(axes) -> set[str]:
    """Every colour the right axis ``axes`` is drawn in: its title, tick labels, tick marks and spine."""
    ticks = [*axes.yaxis.get_major_ticks(), *axes.yaxis.get_minor_ticks()]
    return {
        to_hex(axes.yaxis.label.get_color()),
        to_hex(axes.spines["right"].get_edgecolor()),
        *(to_hex(tick.label2.get_color()) for tick in ticks),
        *(to_hex(tick.tick2line.get_color()) for tick in ticks),
    }


def left_colours(figure) -> set[str]:
    """Every colour the left axis is drawn in: its title, tick labels, tick marks and the spine each twin draws there."""
    axes = figure.axes[0]
    ticks = [*axes.yaxis.get_major_ticks(), *axes.yaxis.get_minor_ticks()]
    return {
        to_hex(axes.yaxis.label.get_color()),
        *(to_hex(twin.spines["left"].get_edgecolor()) for twin in figure.axes),
        *(to_hex(tick.label1.get_color()) for tick in ticks),
        *(to_hex(tick.tick1line.get_color()) for tick in ticks),
    }


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--cache", type=Path, help="download cache folder (default out/download_cache)")
    args = parser.parse_args(argv)
    install_disk_cache(http, (args.cache or ROOT / "out" / "download_cache").resolve())
    failed: list[str] = []
    total = 0

    def check(name: str, ok: bool, detail: object = "") -> None:
        nonlocal total
        total += 1
        print(f"  {'ok  ' if ok else 'FAIL'} {name}" + ("" if ok else f": {detail}"))
        if not ok:
            failed.append(name)

    print("40.1: the axis's colour")
    for name, (tokens, right, outer) in COLOURS.items():
        figure = next(iter(drawn(tokens)[0].values()))
        check(f"{name}: the right axis", axis_colours(figure.axes[1]) == {right}, axis_colours(figure.axes[1]))
        if outer is None:
            check(f"{name}: no axis outside it", len(figure.axes) == 2, len(figure.axes))
        else:
            check(f"{name}: the axis outside it", len(figure.axes) == 3 and axis_colours(figure.axes[2]) == {outer}, axis_colours(figure.axes[-1]))
        left = MIRRORS.get(name, BLACK)
        check(f"{name}: the left axis {'mirrors it' if name in MIRRORS else 'as it was'}", left_colours(figure) == {left}, left_colours(figure))

    print("40.5: the right axis's title")
    for name, (tokens, title) in TITLES.items():
        label = next(iter(drawn(tokens)[0].values())).axes[1].get_ylabel()
        check(name, label == title, label)
    for name, (tokens, before, after) in MASTER_TITLES.items():
        label = drawn(tokens)[0]["cdn"].axes[1].get_ylabel()
        check(name, label.startswith(before) and label.endswith(after) and label.count("USD") == 1, label)
    index_label = drawn(["-u", "--cpi", "--yields:10"])[0]["us"].axes[1].get_ylabel()
    check("the price index's axis as it was", index_label == "Consumer Price Index (1982-84 = 100, Log Scale)", index_label)

    print("54.45: a term in the axis's title in full where it fits")
    alone, converted = ["-c", "--debt", "--constant", "-p"], ["-c", "-u", "--debt", "--constant", "-p", "--master:USD"]  # the rate in the title too
    for name, tokens, fits in (("3600x1800", alone, True), ("1600x800", alone, True), ("3600x1800, with a master's rate", converted, False)):
        figure = drawn([*tokens, f"--dim:{name.split(',')[0]}"])[0]["cdn"]
        titles, renderer = [axis.yaxis.label for axis in figure.axes[:2]], figure.canvas.get_renderer()
        long = titles[1].get_window_extent(renderer).height / figure.axes[1].get_window_extent(renderer).height
        check(f"at {name}: {'in full' if fits else 'short'}, the same on both sides, and no longer than the axis",
              {title.get_text().startswith("Inflation Adjusted ") for title in titles if title.get_text()} == {fits} and long <= 1.0,
              ([title.get_text() for title in titles], round(long, 2)))

    print("54.46: the balance of payments' shading in the legend")

    def entries(tokens: list[str]) -> tuple[list[str], list[str], int]:
        """The legend's names on the one chart of ``tokens``, those of its patches, and how many colours of shading it holds."""
        figure = next(iter(drawn(tokens)[0].values()))
        legend = figure.findobj(Legend)[0]
        pairs = [(text.get_text(), handle) for text, handle in zip(legend.get_texts(), legend.legend_handles) if text.get_text()]
        shades = {area.get_label() for axis in figure.axes for area in axis.collections if str(area.get_label()).startswith("_payments_")}
        return [name for name, _handle in pairs], [name for name, handle in pairs if isinstance(handle, Rectangle)], len(shades)

    credits, debits = "Excess of credits over debits", "Excess of debits over credits"
    pair = ["TTM Current Account Credits", "TTM Current Account Debits"]
    for name, tokens, expected in (
        ("the U.S. from 1960, the curves crossing: both", ["-u", "--payments", "-s:1960"], [credits, debits]),
        ("without Daily values, in steps: both", ["-u", "--payments", "--no-daily", "-s:1960"], [credits, debits]),
        ("the U.S. from 2010: debits over credits alone", ["-u", "--payments", "-s:2010"], [debits]),
        ("Japan from 2015: credits over debits alone", ["--na:jp", "--payments", "-s:2015"], [credits]),
        ("the U.S.' trade from 2010", ["-u", "--payments:trade", "-s:2010"], ["Excess of imports over exports"]),
        ("the TTM changes: none, nothing shaded", ["-u", "--payments", "--ttm", "-s:1990"], []),
        ("no balance of payments: none", ["-u", "--debt", "--gdp", "-s:2010"], []),
    ):
        names, patches, shades = entries(tokens)
        check(name, patches == expected and (shades >= len(expected) if expected else shades == 0), (names, shades))
    for tokens, label, unit in ((["-u", "--payments", "--ttm"], "TTM Current Account Balance", "TTM Change in Nominal USD"),
                                (["-u", "--payments:trade", "--ttm"], "TTM Trade Balance", "TTM Change in Nominal USD"),
                                (["-u", "--payments", "--ttm", "-r"], "TTM Current Account Balance / TTM GDP", "TTM change in % of TTM GDP (percentage points)"),
                                (["-u", "--payments", "--ttm", "-p"], "TTM Current Account Balance per Capita", "TTM Change in Nominal USD per Capita")):
        figure = next(iter(drawn([*tokens, "-s:1990"])[0].values()))
        lines = {}
        for line in figure.axes[1].get_lines():
            if export.series_of(line) is not None and line.get_alpha() is None:
                lines.setdefault(export.series_of(line)[0], np.asarray(line.get_xydata(), dtype=float))
        money_in, money_out, balance = (next((xy for name, xy in lines.items() if words in name), np.empty((0, 2))) for words in
                                        ((("Credits", "Debits") if "Current" in label else ("Exports", "Imports")) + (label,)))
        same = len(balance) > 100 and np.allclose(balance[:, 1], np.interp(balance[:, 0], *money_in.T) - np.interp(balance[:, 0], *money_out.T), rtol=1e-6, atol=1e-6 * np.nanmax(np.abs(balance[:, 1])))
        check(f"{' '.join(tokens)}: {label}, its change credits' less debits', through 0 on their axis",
              same and any(name.startswith(label) for name in lines) and balance[:, 1].min() < 0 < balance[:, 1].max() and figure.axes[1].get_ylabel() == unit, (list(lines), figure.axes[1].get_ylabel()))
    names, _patches, _shades = entries(["--payments", "--debt", "--gdp", "--interest", "--fx", "--na:us,ca", "-s:1960"])
    where = [names.index(each) if each in names else -1 for each in (*pair, credits, debits)]
    check("right after the two curves, others following", where == list(range(where[0], where[0] + 4)) and where[0] >= 0, names)
    x, up_then_level = np.arange(3.0), np.array([1.0, 2.0, 2.0])
    axis = Figure().add_subplot()
    touching = [plotting._shade_gap(axis, x, up_then_level, np.array(below), 0.45, filled=filled) for below, filled in
                (([1.0, 1.0, 2.0], True), ([1.0, 2.0, 2.0], True), ([1.0, 2.0, 1.0], False), ([1.0, 2.0, 1.0], True))]
    check("a colour counts where it lasts: not where the curves only touch, nor, held, on the last date alone",
          touching == [("surplus",), (), (), ("surplus",)], touching)

    print("40.4: the inflation curve's name")
    legends = next(iter(drawn(["-u", "--inflation"])[0].values())).findobj(Legend)
    names = [text.get_text() for one in legends for text in one.get_texts()]
    check("in the legend", "Inflation (CPI, 12-month Δ%)" in names, names)
    raw = io.BytesIO()
    stand_in = io.TextIOWrapper(raw, encoding="cp1252")
    kept = sys.stdout
    sys.stdout = stand_in
    try:
        tolerant_output()
        print("Δ")
        stand_in.flush()
    except UnicodeEncodeError as exc:
        check("a pipe in cp1252 takes it", False, exc)
    else:
        check("a pipe in cp1252 takes it", raw.getvalue().startswith(b"?"), raw.getvalue())
    finally:
        sys.stdout = kept

    print("40.3: the note")
    for name, (tokens, note) in NOTES.items():
        lines = [line for line in drawn(tokens)[1] if "consumer price index for" in line]
        check(name, lines == ([] if note is None else [note]), lines)

    print("Every y axis inside the picture")
    for name, tokens in INSIDE.items():
        figure = next(iter(drawn(tokens)[0].values()))
        figure.canvas.draw()
        boxes = [axis.yaxis.get_tightbbox(figure.canvas.get_renderer()) for axis in figure.axes]
        left, right = min(box.x0 for box in boxes if box is not None), max(box.x1 for box in boxes if box is not None)
        check(name, left >= 0 and right <= figure.bbox.width, (round(left, 1), round(right, 1), figure.bbox.width))

    print("The price index's last month")
    # Daily values off: since 8.11 the index is filled in day by day between its months' middles, and batch 40's
    # holding across its month is what a chart without them draws.
    # A Start given: since 54.19 a blank one moves back with the End, and a chart of 2029 holds no index.
    index_axis = "-u --cpi --yields:10 --no-daily -s:2025-01-01"
    def last_two(end: str) -> tuple[tuple[str, str], bool]:
        """The chart's last two points on the index's line, and whether they hold one value."""
        line = next(line for line in drawn([*index_axis.split(), end])[0]["us"].axes[1].get_lines() if not line.get_label().startswith("_"))
        days, values = num2date(line.get_xdata(orig=False)[-2:]), line.get_ydata()[-2:]
        return (f"{days[0]:%Y-%m-%d}", f"{days[1]:%Y-%m-%d}"), bool(values[0] == values[1])

    ends, held = last_two("--e:2026-06-20")
    check("held to an End inside the month", ends == ("2026-06-01", "2026-06-20") and held, (ends, held))
    ends, held = last_two("--e:2026-06-01")
    check("an End on the month's first day: nothing to hold", ends == ("2026-05-01", "2026-06-01") and not held, (ends, held))
    ends, held = last_two("--e:2030-01-01")
    check("an End far off: across its own month and no further", held and ends[0].endswith("-01") and ends[1].endswith("-01") and ends[1] < "2027", (ends, held))
    population = [line for line in drawn(["-u", "--population", "--yields:10"])[0]["us"].axes[1].get_lines() if not line.get_label().startswith("_")][0].get_ydata()
    check("the population's line not held", population[-1] != population[-2], population[-2:])

    for name, tokens, floor in (("the exchange rates compared", ["--na:ca,gb", "--com:fx"], COMPARED_FX_MIN_PAD_DECADES),
                                ("the price indexes compared", ["--na:ca,us", "--com:cpi"], MACRO_MIN_PAD_DECADES)):
        with this_thread_output_to(io.StringIO().write):
            figure = compare.build_figure(cli.parse_args(["--no-gui", PINNED_END, "-s:2025-06-01", *tokens]))
        left, right = figure.axes[:2]
        low, high = np.log10(right.dataLim.intervaly)
        below, above = low - np.log10(right.get_ylim()[0]), np.log10(right.get_ylim()[1]) - high
        room = max((high - low) * MACRO_PAD_FRACTION, floor)
        check(f"54.28: {name}: {room:.3f} of a decade above and below, the left axis the same",
              np.allclose([below, above], room) and left.get_ylim() == right.get_ylim(), (below, above, high - low))

    print(f"[right axis] {total - len(failed)} of {total} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
