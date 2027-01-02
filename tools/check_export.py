#!/usr/bin/env python3
"""Check Export chart (``ratesplot/export.py``, batch 11.1): the data written against the lines drawn.

Each case is drawn as ``tools/regress_charts.py`` draws it (``--e:2026-09-01``
first, its download cache), through ``plotting.build_figure``, as the window,
the page and ``--save`` draw it. For each chart:

* the rows: one for each date in the window on which a curve drawn
  (``export.mark_series``) has a point, and no other;
* the columns: one for each curve marked, and none for a line not marked
  (the regression segments, their bands, the leaders);
* every point of every curve in the window: its value is the exported value
  on its date (where two pieces of a curve meet on a date, either's);
* every date between two points: a curve drawn as steps exports its value in
  force (its last point's), one drawn as a line a value between the two
  points' (the straight line between them, as the axis draws it);
* the units row: the consumer price index's (batch 13.4) "index, <its
  base>", on its own axis or the right axis's, and no other curve's; on the
  comparison chart "index, <a date> = 100", the first date every nation's
  index has a value, each 100 on it; an amount's there by the comparison's
  own -r, -p and --constant (``COMPARED_UNITS``), not the nations';
* the CSV read back: every value to 15 significant digits, every blank where
  the chart has no line.

Then ``--save`` itself, from the command line (``cli.main``): a PNG per chart
equal, dot for dot, to the regression set's (``tools/verify_charts.run``; its
bytes are packed harder and say more since batch 55),
and an XLSX read back with openpyxl, a sheet per chart named as its tab, the
dates as dates, each value the chart's; the XLSX saved again by a run of its
own written as ``rates_1.xlsx``, the first kept (batch 33).

The version (batch 37.2): each chart's second row its subtitle, then
"; v7.9, build: 1a2b3c4", or the subtitle alone under --no-ver, nothing else
in the file changed; ``--ver`` alone writes nothing, with ``--save`` it saves.

The saved files' settings (batch 55, ``saved_files``): a file at each one's
least and most, or each of its words, read back: the dots, the packing, the
dots per inch, the page, the ground; the watermark where it shows, by the dots
that differ, and where it is hidden, by ``file_reader``, after a JPG of
another quality, a change of size and a screenshot too, and none found where
there is none; what a file says of itself, item by item, in the packet and in
the plain fields, and each left out; no folder, computer or user name in any
file; the same file from the command line; and ``--about-file``.

Usage (from the project root)::

    python tools/check_export.py                    # the cases below
    python tools/check_export.py --cases default,c_p
    python tools/check_export.py --synthetic        # made-up data, no network
    python tools/check_export.py --only-files       # the saved files' settings alone (two minutes), and --no-files all else

Exit code 1 on any FAIL.
"""

from __future__ import annotations

import argparse
import contextlib
import csv
import getpass
import io
import math
import os
import platform
import re
import shutil
import subprocess
import sys
import urllib.parse
import zipfile
import zlib
from collections.abc import Callable, Sequence
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]

import verify_charts  # noqa: E402  (first: it sets the Agg backend before pyplot is imported)
import matplotlib.dates as mdates  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402
from PIL import ExifTags, Image, ImageFilter  # noqa: E402

import synthetic_sources  # noqa: E402
from regress_charts import CASES, PINNED_END, install_disk_cache  # noqa: E402

from ratesplot import baked, cli, endlabels, export, file_properties, file_reader, hover, http, pdf_files, plotting, saved_files, settings  # noqa: E402
from ratesplot.compare import CHART, CHARTS, build_chart  # noqa: E402
from ratesplot.config import COMPARE_KEY, COMPARE_TAB_TITLE, DATE_COLUMN, POPULATION_LABEL, PRICE_INDEX_ADJUSTED_LABEL, PRICE_INDEX_BASES, PRICE_INDEX_LABEL, WEB_PAGE_ADDRESS, nation_by_key  # noqa: E402
from ratesplot.console import this_thread_output_to  # noqa: E402
from ratesplot.frontend import TAB_TITLES, png_bytes  # noqa: E402
from ratesplot.options import OPTIONS  # noqa: E402
from ratesplot.plotting import resolve_start  # noqa: E402
from ratesplot.rates import RateCurve  # noqa: E402
from ratesplot.version import asks_version_alone, version_line, version_text  # noqa: E402

# The defaults; Canada from 1867 (its monthly yields, then its daily ones) with
# --reg; -r with --reg on a log axis; levels under -r; per capita; the UK and
# Germany with their rates, spreads and mortgages; the four policy rates with
# the U.S. target range as a band; all four nations; the amounts in one master
# currency at constant prices (13.2); the price index on its own axis with
# --reg, and alone on the right axis (13.4); the population, the same two (13.5);
# the real yields, with the UK's breaks and Germany's terms between its bonds (13.3).
DEFAULT_CASES = (
    "default", "c_reg1867", "u_reg_r", "c_lv_r", "c_p", "uk_rates", "de_rates", "policy_both", "all4", "constant_master",
    "cpi", "cpi_long", "population", "population_long", "real_alone",
    "stocks", "stocks_master_real",  # batch 25: a nation's share prices beside its debt; in U.S. dollars over consumer prices
    # Batch 23: the balance of payments' pair, beside debt and GDP, with end labels; the UK's in U.S. dollars.
    "u_pay_mix", "uk_pay_master",
    # Germany's, a sum each month, in U.S. dollars beside the U.S.'s, fitted.
    "de_pay_master_reg",
    # Its TTM changes, the balance a third curve (54.46).
    "ttm_pay",
    "in_rates",  # the Reserve Bank of India's figures, acknowledged in the second row (decision 264)
    "cn_rates",  # China's Ministry of Finance's and the others', the same (decisions 271 and 272)
    "mx_rates",  # Banco de México's and the World Bank's, the same (batch 14.3)
    "za_debts_r",  # the World Bank's and the National Treasury's of South Africa, the same (batch 14.3)
    "za_rates",  # the Treasury's, and its prime lending rate, which the program works out
    "br_rates",  # Brazil's Treasury's and its central bank's, with their licence (batch 14.3)
    "br_debts_r",  # the central bank's debt, without it
    "ch_rates",  # the Swiss National Bank's, named (batch 14.3)
    "se_rates",  # Sveriges Riksbank's, named (batch 14.3)
    "pl_rates", "cz_rates", "hu_rates", "ro_rates",  # their own offices', each named, Poland's with its day (batch 14.3)
    "hu_y1997",  # Hungary's month ends, its central bank's, before its debt agency's days
    "pl_lv",  # Poland's levels, nobody to name
    "eu_lv",  # the European Union's three levels, nobody to name (batch 14.3)
    "is_lv",  # worked out from Statistics Iceland's figures, said and named (batch 14.3)
    "us_face_market",  # the Dallas Fed's federal debt at market value, named (batch 54.55)
    "uk_short_2012", "uk_spreads_months",  # the UK's worked-out terms, its month ends and its spreads month against month (50.4)
    "cmp_market",  # the same among the nations' compared
    "cmp_gap",  # the BIS's market value over its face value, in %, nobody to name
    "cmp_cpi_nl",  # the price indexes compared, rebased where the Netherlands' begins, after Start
    "u_own_lv", "own_left_out",  # % of each government's own revenue (batch 58.1)
    "own_prices_levels", "own_prices_states",  # at the prices each level of government pays; the states and the local governments apart (58.2)
    "listed_r", "listed_yearly", "cmp_listed_r",  # the listed companies' value, its sources named (25.1)
    "cmp_commodities", "cmp_rcommodities_reg",  # the commodities' prices compared (56.3), the World Bank named; adjusted, and how
    "monthly_ore_held",  # iron ore's contract years, worked out for a tonne, and said (56.2 (d))
)
# The comparison chart under its own -r, -p and --constant (batch 51.2), and the unit its amounts are exported in.
COMPARED_UNITS = {
    "cmp_debt_own_r_reg": "% of TTM GDP",
    "cmp_gdp_eur_own_pc": "€ per person",
    "cmp_cur_own_pc_con": "US$ per person at 2026-09 prices",
    "cmp_debt_pc_own_total": "US$",  # the nations' charts per person, the comparison not
    "cmp_own_debt": "% of own TTM revenue",  # batch 58.1
    "cmp_listed_r": "% of TTM GDP",  # 25.1
}
# --save is run from the command line on these: two nations, four with their own levels, then two and the comparison chart.
SAVE_CASES = ("default", "nat_levels", "cmp_cpi_nl")
OUT = ROOT / "out" / "check_export"
DIGITS = 15  # the significant digits a CSV's numbers are written to (export._text)


# Whose figures the listed companies' value is on the charts of the cases drawing it (25.1), as a data file's subtitle says it.
_LISTED_BANK = "the World Bank (the companies on each nation's exchanges, turned from U.S. dollars at each year's last rate)"
_LISTED_SAID = {
    **dict.fromkeys(("cdn", "fr", "ie"), "the OECD (Financial balance sheets, listed shares)"), "eu": "Eurostat",
    "us": "the Federal Reserve Board (the shares of funds taken out of its total)", **dict.fromkeys(("ch", "in", "za", "au"), _LISTED_BANK),
    COMPARE_KEY: f"the OECD (Financial balance sheets, listed shares), the Federal Reserve Board (the shares of funds taken out of its total), the Bank of Japan and {_LISTED_BANK}",
}


_UK_CURVE = "worked out, as par yields, from the Bank of England's spot curve"
_UK_SWAPS = "from 2009 worked out from the Bank of England's curve of overnight index swaps, no government's yield"
# What the second row says of the UK's yields in each case that holds worked-out ones, in full (50.4, 50.6); uk_rates has its 2-year in the spread alone.
UK_SAID = {
    "uk_rates": f"; the UK's 2-, 5-, 10- and 20-year yields {_UK_CURVE}",
    "all4": f"; the UK's 5-, 10- and 20-year yields {_UK_CURVE}",
    **dict.fromkeys(("cpi", "population"), f"; the UK's 5-, 10- and 20-year yields (the 20-year from 1992) {_UK_CURVE}"),
    **dict.fromkeys(("cmp_market", "cmp_gap", "cmp_listed_r"), f"; the UK's 10-year yield {_UK_CURVE}"),
    "uk_short_2012": f"; the UK's 2-year yield {_UK_CURVE}; the UK's 1- and 3-month yields {_UK_SWAPS}",
    "uk_spreads_months": f"; the UK's 2-, 10-, 20- and 30-year yields (the 10-year from 1979, the 20-year from 1992) {_UK_CURVE}; the UK's 20y–10y from 1979 to 1992-01 of two sources: the 20-year's published average of each month less the curve's average of the other term; the UK's 3-month yield before 2009 worked out from its Treasury bills' rate of discount; the UK's 3-month yield {_UK_SWAPS}",
}


def _own_prices_said(names: Sequence[str]) -> str:
    """What a data file says of U.S. debt and interest at the prices each level of government pays (58.2), "" where there are none."""
    if not any("at Own Prices" in name for name in names):
        return ""
    apart = any(name.startswith(("State US", "State TTM", "Local US", "Local TTM")) for name in names)
    return ("; debt and interest at own prices: each level's adjusted for inflation with the U.S. Bureau of Economic Analysis' price index of what that level of government buys"
            + (" (the states' and the local governments', taken apart, with that of the two together)" if apart else "") + ", not consumer prices")


def _listed_said(key: str, names: Sequence[str]) -> str:
    """What a data file says of the listed companies' value among ``names``, "" where there is none: the sources, each once."""
    drawn = any(name.startswith("Listed Companies' Value") or name.endswith(("(by place of listing)", "(with multinationals seated there)")) for name in names)
    return f"; with figures of {_LISTED_SAID[key]}" if drawn else ""


def _shares_said(said: str, names: Sequence[str]) -> str:
    """``said``, a data file's sources, with the share prices' where ``names`` hold them (batch 25): the OECD's, named with the rest; and that those adjusted for inflation are worked out."""
    shares = [name for name in names if " shares in " in name]
    if not shares:
        return said
    return (f"{said} and " if said else "; with figures of ") + "the OECD (Financial market, share prices)" + (
        "; the share prices adjusted for inflation worked out from the indexes published and consumer prices" if any(name.endswith(", inf. adj.") for name in shares) else "")


def _prices_said(key: str, names: Sequence[str], start: pd.Timestamp) -> str:
    """What is said of the commodities' prices, compared (56.3) or on a chart of one, where the cases here hold some by the month: the World Bank named, and how those compared are adjusted for inflation."""
    by_the_month = key in (COMPARE_KEY, "xag", "cpr", "wht", "iro") or (key == "xau" and start.year < 1979)
    if not by_the_month or not names or not all(" per " in name for name in names):
        return ""
    return "; with figures of the World Bank" + ("; the commodities' prices adjusted for inflation worked out from the prices quoted and the currency's consumer prices" if names[0].endswith(", inf. adj.") else "") + (
        "; iron ore's price before 2006 worked out for a tonne of ore 63.5 % iron, from Brazil's contract price per 1 % of iron" if key == "iro" and start.year < 2006 else "")


def _drawn(tokens: list[str]) -> list[tuple[str, object, object]]:
    """Each chart a case draws, the comparison chart among them: (its key, figure, its config), as the window draws them, their output dropped."""
    config = cli.parse_args(["--no-gui", *tokens])
    with this_thread_output_to(None):
        drawn = resolve_start(config)
        return [
            (country.key, build_chart(country, drawn), drawn.for_nation(country.key))
            for country in CHARTS
            if getattr(drawn, country.show_field)
        ]


def _dots(data: bytes) -> Image.Image:
    """A saved picture's dots, red, green, blue and how much each covers."""
    return Image.open(io.BytesIO(data)).convert("RGBA")


def _same_dots(one: bytes, other: bytes) -> bool:
    return (a := _dots(one)).size == (b := _dots(other)).size and a.tobytes() == b.tobytes()


def _same(a: float, b: float, digits: int = DIGITS) -> bool:
    return a == b or math.isclose(a, b, rel_tol=10.0 ** (1 - digits), abs_tol=1e-300)


def check_chart(check, label: str, figure, config, key: str) -> None:
    """The checks of one chart's exported data against its drawn lines (the module docstring's list)."""
    data = export.chart_data(figure, config, key)
    pieces = export._pieces(figure)
    start, end = (mdates.date2num(pd.Timestamp(value).to_pydatetime()) for value in (config.start, config.end))
    unmarked = [line for ax in figure.axes for line in ax.get_lines()
                if getattr(line, export._SERIES_ATTR, None) is None and len(line.get_xdata()) > 1]
    check(f"{label}: a column for each curve marked, none for the {len(unmarked)} lines not marked",
          data.names == tuple(name for name, _axis in pieces) and len(set(data.names)) == len(data.names), data.names)
    points = np.unique(np.concatenate([piece.x for each in pieces.values() for piece in each]))
    points = points[(points >= start) & (points <= end)]
    wanted = [pd.Timestamp(mdates.num2date(day).replace(tzinfo=None)).normalize() for day in points]
    check(f"{label}: a row for each date a curve has a point on, {len(wanted)}, and no other", list(data.dates) == wanted,
          (len(data.dates), len(wanted)))
    row_of = {day: row for row, day in enumerate(points)}
    wrong: list[str] = []
    between: list[str] = []
    for column, ((name, _axis), each) in enumerate(pieces.items()):
        exported = np.array([np.nan if values[column] is None else values[column] for values in data.values])
        on_date: dict[float, list[float]] = {}
        for piece in each:
            for x, y in zip(piece.x, piece.y):
                if start <= x <= end and np.isfinite(y):
                    on_date.setdefault(x, []).append(float(y))
        for x, ys in on_date.items():
            value = exported[row_of[x]]
            if not any(_same(value, y) for y in ys):
                wrong.append(f"{name} {mdates.num2date(x):%Y-%m-%d}: {value} not {ys}")
        # Between two points of a piece: the value in force (steps), or one between the two (a line).
        for piece in each:
            inside = (points > piece.x[0]) & (points < piece.x[-1])
            for day in points[inside]:
                if day in on_date:
                    continue  # a point of this curve on the date: checked above
                at = np.searchsorted(piece.x, day, side="right") - 1
                if not (np.isfinite(piece.y[at]) and np.isfinite(piece.y[at + 1])):
                    continue  # a break in the line
                value = exported[row_of[day]]
                low, high = sorted((piece.y[at], piece.y[at + 1]))
                ok = _same(value, piece.y[at]) if piece.steps else low - 1e-12 * abs(low) <= value <= high + 1e-12 * abs(high)
                if not ok:
                    between.append(f"{name} {mdates.num2date(day):%Y-%m-%d}: {value} ({piece.y[at]}, {piece.y[at + 1]})")
    check(f"{label}: every point's value exported on its date", not wrong, wrong[:3])
    check(f"{label}: every date between two points: the step's value, or the line's", not between, between[:3])
    rows = list(csv.reader(io.StringIO(export.delimited_bytes(data, ",").decode("utf-8-sig"))))
    # Batch 37.2: the subtitle drawn, then the version; alone under --no-ver, the rest of the data as it is.
    subtitle = getattr(figure, export._SUBTITLE_ATTR).get_text()
    subtitle += _shares_said(_listed_said(key, data.names) or _prices_said(key, data.names, config.start) or {  # their cases here hold the figures (decisions 264, 271 and 272)
        "in": "; with figures of the Reserve Bank of India, as it published them",
        "uk": UK_SAID.get(label.partition(" ")[0], ""),
        "us": "; with figures of the Federal Reserve Bank of Dallas" if any("market value" in name for name in data.names) else _own_prices_said(data.names),  # batch 54.55
        COMPARE_KEY: "; with figures of the Federal Reserve Bank of Dallas" if any(name.startswith("United States") and "market value" in name for name in data.names) else "",
        "cn": "; with figures of China's Ministry of Finance, the World Bank, China's National Bureau of Statistics and the IMF",
        "mx": "; with figures of Banco de México (www.banxico.org.mx) and the World Bank",
        "za": "; with figures of the World Bank and the National Treasury, Republic of South Africa" if any("General Government" in name for name in data.names)
              else "; with figures of the National Treasury, Republic of South Africa; the prime lending rate from 2001-09-05 worked out as the policy rate plus 3.50 points",
        "br": "; with figures of Tesouro Nacional (Tesouro Transparente), Open Database License and Banco Central do Brasil, Open Database License" if "Selic Target" in data.names
              else "; with figures of Banco Central do Brasil",
        "ch": "; with figures of the Swiss National Bank",
        "se": "; with figures of Sveriges Riksbank",
        "pl": f"; with figures of Narodowy Bank Polski (nbp.pl), data updated as at {baked.read_series('nbp', 'POLONIA').last_valid_index():%Y-%m-%d}" if any("POLONIA" in name for name in data.names) else "",
        "cz": "; with figures of the Czech National Bank",
        "hu": "; with figures of the Government Debt Management Agency (ÁKK) and the Magyar Nemzeti Bank",
        "ro": "; with figures of the National Bank of Romania and LSEG (each yield the midpoint of their bid and ask) and the National Bank of Romania",
        "is": "; with figures of Statistics Iceland, whose figures of securities and loans are added up",
    }.get(key, ""), data.names)
    check(f"{label}: the second row: the subtitle drawn, then the version", rows[1] == [f"{subtitle}; {version_text()}"], rows[1])
    plain = export.chart_data(figure, replace(config, version=False), key)
    check(f"{label}: under --no-ver the subtitle alone, the rest the same", plain == replace(data, subtitle=subtitle), plain.subtitle)
    is_index = [name.rpartition(": ")[2] in (PRICE_INDEX_LABEL, PRICE_INDEX_ADJUSTED_LABEL) for name, _axis in pieces]
    if any(is_index):
        if key == COMPARE_KEY:
            date, values = next((date, values) for date, values in zip(data.dates, data.values) if None not in values)
            index_unit = f"index, {date:%Y-%m-%d} = 100"
            # To 5 digits: a curve with no point of its own there is rebased by the straight line between two points and
            # exported by the logarithm's, as its axis draws it.
            check(f"{label}: every index 100 on {date:%Y-%m-%d}, the first date each has a value",
                  all(math.isclose(value, 100.0, rel_tol=1e-5) for value in values), values)
        else:
            index_unit = f"index, {PRICE_INDEX_BASES[key]}"
        units = list(zip(data.names, data.units))
        check(f"{label}: the price index's unit {index_unit!r} in the units row, and no other curve's",
              all((unit == index_unit) == index for (_name, unit), index in zip(units, is_index))
              and rows[3] == ["(YYYY-MM-DD)", *(f"({unit})" for unit in data.units)], units)
    is_population = [name == POPULATION_LABEL for name, _axis in pieces]
    if any(is_population):
        units = list(zip(data.names, data.units))
        check(f"{label}: the population's unit 'persons' in the units row, and no other curve's",
              all((unit == "persons") == population for (_name, unit), population in zip(units, is_population))
              and rows[3] == ["(YYYY-MM-DD)", *(f"({unit})" for unit in data.units)], units)
    shares = [column for column, name in enumerate(data.names) if " shares in " in name]  # batch 25: 100 on its first date in the window
    if shares and key != COMPARE_KEY and not config.ttm:
        (column,) = shares
        first = next(date for date, values in zip(data.dates, data.values) if values[column] is not None)
        value = next(values[column] for values in data.values if values[column] is not None)
        check(f"{label}: the share prices 100 on {first:%Y-%m-%d}, their first date, so their unit, and no other curve's",
              math.isclose(value, 100.0, rel_tol=1e-12) and [unit == f"index, {first:%Y-%m-%d} = 100" for unit in data.units] == [at == column for at in range(len(data.units))],
              (value, list(zip(data.names, data.units))))
    body = rows[4:]
    read_back = all(
        (cell == "") == (value is None) and (cell == "" or _same(float(cell), value))
        for row, values in zip(body, data.values) for cell, value in zip(row[1:], values)
    )
    check(f"{label}: the CSV read back: {len(body)} rows, each value to {DIGITS} digits, each blank a blank",
          len(body) == len(data.dates) and read_back and [row[0] for row in body] == [f"{d:%Y-%m-%d}" for d in data.dates])


def check_save(check, name: str) -> None:
    """``--save`` from the command line: each chart's PNG the regression set's, and the XLSX read back."""
    from openpyxl import load_workbook

    tokens = [PINNED_END, *CASES[name]]
    folder = OUT / name
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    with contextlib.redirect_stdout(io.StringIO()):
        regression = verify_charts.run(folder / "regression", tokens)
        cli.main([*tokens, f"--save:{folder / 'rates.png'}"])
        cli.main([*tokens, f"--save:{folder / 'rates.xlsx'}"])
    drawn = list(_drawn(tokens))
    nations = [nation_by_key(key) for key, _figure, _config in drawn]  # None for the comparison chart
    codes = [COMPARE_KEY if nation is None else nation.codes[0] for nation in nations]
    saved = [folder / f"rates_{code}.png" for code in codes]
    check(f"{name}: --save:rates.png wrote {', '.join(path.name for path in saved)}", all(path.exists() for path in saved),
          sorted(path.name for path in folder.iterdir()))
    same = [path.exists() and _same_dots(path.read_bytes(), chart.read_bytes()) for path, chart in zip(saved, regression)]
    check(f"{name}: each PNG the regression set's, dot for dot", len(saved) == len(regression) and all(same), same)
    book = load_workbook(folder / "rates.xlsx")
    titles = [COMPARE_TAB_TITLE if nation is None else nation.name for nation in nations]
    check(f"{name}: --save:rates.xlsx, a sheet per chart named as its tab", book.sheetnames == titles, book.sheetnames)
    # Batch 33, the case Terry met (2026-10-28): --save:rates.xlsx again, in a
    # run of its own, keeps the first run's workbook and writes rates_1.xlsx.
    before = (folder / "rates.xlsx").read_bytes()
    printed = io.StringIO()
    with contextlib.redirect_stdout(printed):
        cli.main([*tokens, f"--save:{folder / 'rates.xlsx'}"])
    said = printed.getvalue()
    check(f"{name}: --save:rates.xlsx run again: the first kept, rates_1.xlsx written, and said",
          (folder / "rates.xlsx").read_bytes() == before and (folder / "rates_1.xlsx").exists()
          and f"{folder / 'rates.xlsx'} is already there; written as {folder / 'rates_1.xlsx'}." in said
          and f"Saved {folder / 'rates_1.xlsx'}" in said, said)
    for (key, figure, config), title in zip(drawn, titles):
        if title not in book.sheetnames:
            continue
        data = export.chart_data(figure, config, key)
        sheet = book[title]
        rows = list(sheet.iter_rows(values_only=True))
        header = rows[0][0] == data.title and rows[2][1:] == data.names and rows[3][0] == "(YYYY-MM-DD)"
        dates = [row[0] for row in rows[4:]] == [date.to_pydatetime() for date in data.dates]
        styled = all(cell.number_format == "yyyy-mm-dd" for cell in sheet["A"][4:])
        # Batch 37.3: rows 3 and 4 right-justified, wrapped so a long name keeps its start; rows 1 and 2 and the values as they were.
        heads = [cell for row in sheet.iter_rows(min_row=3, max_row=4) for cell in row]
        check(f"{name}: sheet {title}: each of the {len(heads)} cells of rows 3 and 4 right-justified and wrapped, rows 1 and 2 not",
              len(heads) == 2 * (1 + len(data.names)) and all(cell.alignment.horizontal == "right" and cell.alignment.wrap_text for cell in heads)
              and all(sheet[cell].alignment.horizontal is None for cell in ("A1", "A2", "A5", "B5"))
              and sheet.column_dimensions["A"].width >= 15,  # at 13 Excel wrapped "(YYYY-MM-DD)" (seen in Excel, 2026-11-04)
              [(cell.coordinate, cell.alignment.horizontal, cell.alignment.wrap_text) for cell in heads][:4])
        # Each number to the CSV's 15 digits, exactly (export._cell).
        values = all(
            tuple(row[1:1 + len(data.names)]) == tuple(None if v is None else float(format(v, f".{DIGITS}g")) for v in values)
            for row, values in zip(rows[4:], data.values)
        )
        check(f"{name}: sheet {title}: title, names, {len(data.dates)} dates shown YYYY-MM-DD, every value the CSV's",
              header and dates and styled and values and len(rows) == 4 + len(data.dates),
              (header, dates, styled, values, len(rows)))


def check_version_saved(check) -> None:
    """Batch 37.2, from the command line: the saved data with the version, without it under --no-ver; --ver with --save saves, alone it writes nothing."""
    from openpyxl import load_workbook

    tokens = [PINNED_END, *CASES["default"]]
    folder = OUT / "version"
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)

    def saved(name: str, *options: str) -> str:
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            cli.main([*tokens, *options, f"--save:{folder / name}"])
        return printed.getvalue()

    def second_and_rest(path: Path) -> tuple[str, list[list[str]]]:
        rows = list(csv.reader(io.StringIO(path.read_bytes().decode("utf-8-sig")), delimiter="\t" if path.suffix == ".tsv" else ","))
        return rows[1][0], [*rows[:1], *rows[2:]]

    for extension in (".csv", ".tsv"):
        saved(f"with{extension}")
        saved(f"plain{extension}", "--no-ver")
        for code in ("ca", "us"):
            own, own_rest = second_and_rest(folder / f"with_{code}{extension}")
            bare, bare_rest = second_and_rest(folder / f"plain_{code}{extension}")
            check(f"{extension} {code}: the subtitle, '; ' and the version by default, the subtitle alone under --no-ver, the rest the same",
                  own == f"{bare}; {version_text()}" and own_rest == bare_rest and version_text() not in bare, (own, bare))
    saved("with.xlsx")
    saved("plain.xlsx", "--no-ver")
    own, bare = load_workbook(folder / "with.xlsx"), load_workbook(folder / "plain.xlsx")
    check("XLSX: each sheet's A2 likewise", own.sheetnames == bare.sheetnames and all(
        own[name]["A2"].value == f"{bare[name]['A2'].value}; {version_text()}" and version_text() not in bare[name]["A2"].value for name in own.sheetnames),
        [own[name]["A2"].value for name in own.sheetnames])
    saved("with.png")
    saved("plain.png", "--no-ver")
    check("the images: the dots unchanged by --no-ver, their program named without its version", all(
        _same_dots(one := (folder / f"with_{code}.png").read_bytes(), other := (folder / f"plain_{code}.png").read_bytes())
        and file_reader.held_in(one).about.program == f"RatesPlot {version_text()}" and file_reader.held_in(other).about.program == "RatesPlot"
        for code in ("ca", "us")))
    said = saved("ver.csv", "--ver")
    check("--ver with --save: the version printed first, as --save does, and the files saved",
          said.startswith(f"RatesPlot {version_text()}\n") and (folder / "ver_ca.csv").read_bytes() == (folder / "with_ca.csv").read_bytes(), said[:200])
    before = sorted(path.name for path in folder.iterdir())
    printed = io.StringIO()
    with contextlib.redirect_stdout(printed):
        cli.main(["--ver"])
    check("--ver alone: the version printed, nothing else, nothing written",
          printed.getvalue() == f"RatesPlot {version_text()}\n" and sorted(path.name for path in folder.iterdir()) == before, printed.getvalue())


def check_version_alone(check) -> None:
    """``ratesplot.py -v`` as a program of its own: the line ``cli.main`` prints, the charting libraries never loaded; the quick answer takes nothing the table would not."""
    def run(*arguments: str) -> tuple[subprocess.CompletedProcess, set[str]]:
        done = subprocess.run([sys.executable, "-X", "importtime", str(ROOT / "ratesplot.py"), *arguments], capture_output=True, text=True, encoding="utf-8")
        return done, {line.rpartition("|")[2].strip() for line in done.stderr.splitlines() if line.startswith("import time:")}

    heavy = {"numpy", "pandas", "matplotlib", "requests", "ratesplot.cli", "ratesplot.options"}
    for spelling in ("-v", "--ver", "Version"):
        done, loaded = run(spelling)
        check(f"ratesplot.py {spelling}: the version, and no charting library loaded",
              done.returncode == 0 and done.stdout == f"{version_line()}\n" and "ratesplot.version" in loaded and not loaded & heavy,
              (done.returncode, done.stdout, loaded & heavy, done.stderr[-300:]))
    done, loaded = run("--ver-sion")
    check("... a spelling left to the option table: the same line, the long way",
          done.returncode == 0 and done.stdout == f"{version_line()}\n" and heavy <= loaded, (done.returncode, done.stdout, heavy - loaded))
    done, loaded = run("--version:1")
    check("... --version:1 refused as before", done.returncode == 2 and "--version takes no value" in done.stderr and not done.stdout, (done.returncode, done.stdout, done.stderr[-300:]))

    # Every leading part of every option's name, as it stands, after "no-" and with a value: what the quick answer takes is the version to the table too.
    parts = {name[:length] for option in OPTIONS for name in option.names for length in range(1, len(name) + 1)}
    tokens = [f"--{form}" for part in sorted(parts) for form in (part, f"no-{part}", f"{part}:1")]
    taken = [token for token in tokens if asks_version_alone([token])]
    check(f"of {len(tokens)} spellings the quick answer takes the 7 of --version, each the table's",
          taken == [f"--{'version'[:length]}" for length in range(1, 8)] and all(cli.sort_tokens([token]) == ({}, {"version": True}, [], []) for token in taken), taken)
    check("a line of none or of two options is not the quick answer's",
          not any(asks_version_alone(line) for line in ([], [""], ["--"], ["-v", "-v"], ["-v", "--save:r.png"], ["--no-ver"])))


def check_compared_units(check, name: str) -> None:
    """The comparison chart of case ``name`` alone, its amounts' unit the one its own -r, -p and --constant give (``COMPARED_UNITS``)."""
    with this_thread_output_to(None):
        config = resolve_start(cli.parse_args(["--no-gui", PINNED_END, *CASES[name]]))
        figure = build_chart(CHART, config)
    data = export.chart_data(figure, config.for_nation(COMPARE_KEY), COMPARE_KEY)
    check(f"{name}: each of its {len(data.names)} curves in {COMPARED_UNITS[name]!r}", set(data.units) == {COMPARED_UNITS[name]}, data.units)


def check_month_held(check) -> None:
    """A yield, and a spread, known by the month and then by the day (2027-01-02): the last month's level drawn on to the first day where that comes within 45 days of the month's first, which a data file has had all along; a longer gap left open, and a month without a figure."""
    months = pd.Series([9.56, 9.33], index=pd.DatetimeIndex(["1991-12-01", "1992-01-01"]))
    config = cli.parse_args(["--no-gui", "--na:gb", "-s:1991-06", "--e:1992-12-31", "--yields:20"])

    def drawn(first_day: str, *, spread: bool, monthly: pd.Series = months) -> tuple[list[tuple[str, float]], list[float]]:
        """The points of the steps drawn, and what a data file says on a day before the first and on that day."""
        days = pd.Series([9.09, 9.07, 9.11], index=pd.bdate_range(first_day, periods=3))
        both = pd.concat([monthly, days]).rename_axis(DATE_COLUMN)
        figure = Figure()
        axes = figure.add_subplot()
        if spread:
            curve = RateCurve("spread_20y-10y", "20Y\u201310Y Spread", both, {"color": "indigo"}, monthly.index[-1], spread=True, months_broken=True)
            plotting.add_rate_lines(axes, [curve], config)
        else:
            plotting.add_stepped_yield_lines(axes, both.to_frame("20-Year"), config, "uk", {"20-Year": monthly.index[-1]}.get)
        steps = axes.get_lines()[0]
        on = mdates.date2num([days.index[0] - pd.Timedelta(days=1), days.index[0]])
        (pieces,) = export._pieces(figure).values()
        return [(f"{when:%Y-%m-%d}", float(value)) for when, value in zip(pd.DatetimeIndex(steps.get_xdata()), steps.get_ydata())], export._values_on(pieces, np.asarray(on)).tolist()

    for spread in (False, True):
        what = "a spread" if spread else "a yield"
        points, saved = drawn("1992-02-11", spread=spread)
        check(f"{what} by the month reaches the day its own days begin, as a data file has it", points == [("1991-12-01", 9.56), ("1992-01-01", 9.33), ("1992-02-11", 9.33)] and saved == [9.33, 9.09], (points, saved))
        points, _saved = drawn("1992-02-17", spread=spread)
        check(f"... {what} whose days begin 47 days after the month did: the gap left", points == [("1991-12-01", 9.56), ("1992-01-01", 9.33)], points)
    # Month-end figures: the level from the month's last day to the next working day.
    points, _saved = drawn("1992-02-03", spread=False, monthly=months.set_axis(pd.DatetimeIndex(["1991-12-31", "1992-01-31"])))
    check("... of month-end figures too", points[-1] == ("1992-02-03", 9.33), points)
    # A chart that ends on the first of the days: its label is that day's figure, as the data file's last row has it, never the month's (2027-01-02).
    for nation, end, term, month, day in (("ca", "2001-01-02", "10", 5.35, 5.28), ("gb", "1992-02-11", "20", 9.33, 9.092), ("ro", "2011-01-10", "10", 6.66, 7.205), ("mx", "2003-05-18", "10", 8.49, 8.965), ("de", "1997-08-07", "10", 5.76, 5.95), ("ca", "2001-01-02", "i30", 3.447, 3.355)):
        line = [f"--na:{nation},us", f"--yields:{term}", "--no-policy", "--no-inflation", "--no-mortgages", f"-s:{pd.Timestamp(end) - pd.DateOffset(years=15):%Y-%m-%d}", f"--e:{end}", f"--com:{term}y"]
        for key, figure, drawn_as in _drawn(line):
            if key == "us":
                continue
            own = next(each for axes in figure.axes for each in axes.get_lines() if export.series_of(each) is not None and (key != "compare" or not export.series_of(each)[0].startswith("United States")))
            at, label = endlabels._curve_end(own)
            data = export.chart_data(figure, drawn_as, key)
            saved = next(value for row in reversed(data.values) if (value := row[data.names.index(export.series_of(own)[0])]) is not None)
            check(f"{nation} to {end}, {'compared' if key == 'compare' else 'its chart'}: labelled by the day's figure, {day}, not the month's {month}", abs(label - day) < 0.001 and abs(saved - day) < 0.001, (label, saved))
            # So the hover read-out, with the pointer where either ends; the month's level is the day's before.
            figure.canvas.draw()
            held = next(each for each in own.axes.get_lines() if export.held_end(each) and export.series_of(each) == export.series_of(own))
            lines, said = hover.chart_lines(figure), []
            for height in (label, float(held.get_ydata()[-1])):
                x, y = own.axes.transData.transform((at, height))
                found = lines.reading(float(x), float(figure.bbox.height - y), hover.REACH_PX)
                said.append(next(((each.value, each.when) for each in (found.each if found else ()) if each.name == export.series_of(own)[0]), ("", "")))
            first_day = pd.Timestamp(mdates.num2date(at)).tz_localize(None)
            check("... and read so, no reading of that day being the month's", said[0][1] == f"{first_day:%Y-%m-%d}" and abs(float(said[0][0].partition("%")[0] or "nan") - day) < 0.006 and (said[1] == said[0] or said[1][1].startswith(f"{first_day - pd.Timedelta(days=1):%Y-%m-%d} (observed ")), said)


def check_own_revenue_units(check, name: str) -> None:
    """The U.S. chart of case ``name`` under --own-revenue (batch 58.1): its amounts in % of own TTM revenue, its yields in %, and neither GDP nor the balance of payments among them."""
    for key, figure, config in _drawn([PINNED_END, *CASES[name]]):
        data = export.chart_data(figure, config, key)
        amounts = {unit for title, unit in zip(data.names, data.units) if "Yield" not in title}
        check(f"{name} {key}: its {len(data.names)} curves' units", amounts == {"% of own TTM revenue"} and {unit for title, unit in zip(data.names, data.units) if "Yield" in title} <= {"%"}
              and not any("GDP" in title or "Current Account" in title for title in data.names), list(zip(data.names, data.units)))


def check_acknowledged(check) -> None:
    """India's and China's charts of the Reserve Bank's or the ministry's figures or of none, and the comparison, by the curves they hold alone."""
    amounts, rates = "amounts", export.YIELD_AXIS
    india, ministry = "with figures of the Reserve Bank of India, as it published them", "with figures of China's Ministry of Finance"
    local, debt = ministry, "with figures of China's Ministry of Finance, the World Bank and China's National Bureau of Statistics"
    interest = "with figures of China's Ministry of Finance, China's National Bureau of Statistics and the IMF"

    def said(key: str, names: list[str], axis: str, wanted: str) -> None:
        found = export._acknowledged([(name, axis) for name in names], cli.parse_args(["--no-gui", f"--na:{key}"]), key)
        check(f"{key}: the chart of {', '.join(names)}: {'acknowledged' if wanted else 'nothing to say'}", found == wanted, found)

    for names, axis, wanted in ((["10-Year Yield"], rates, True), (["Repo Rate"], rates, True), (["TTM Interest Paid / TTM GDP"], amounts, True), (["State Indian Public Debt"], amounts, True),
                                (["Inflation (CPI, 12-month \u0394%)"], rates, False), (["Indian General Government Debt (face value)", "TTM Nominal GDP"], amounts, False)):
        said("in", names, axis, india if wanted else "")
    check("another nation's chart: nothing to say", export._acknowledged([("10-Year Yield", rates)], cli.parse_args(["--no-gui", "--na:in"]), "kr") == "")

    def compared(code: str, measure: str, name: str, wanted: str) -> None:
        found = export._acknowledged([(name, rates)], cli.parse_args(["--no-gui", f"--na:ca,{code}", f"--com:{measure}"]), "compare")
        check(f"compared, {measure}, {name}: {'acknowledged' if wanted else 'nothing to say'}", found == wanted, found)

    for measure, name, wanted in (("10y", "India", True), ("mortgage", "India (new loans)", True), ("interest", "India", True), ("10y", "Canada", False), ("gdp", "India", False), ("inflation", "India", False)):
        compared("in", measure, name, india if wanted else "")
    # China's (decisions 271 and 272): each source named where its figures are.
    for names, axis, wanted in ((["10-Year Yield"], rates, ministry), (["10Y\u22122Y Yield Spread"], rates, ministry), (["1-Year Loan Prime Rate"], rates, ""),
                                (["Chinese General Government Debt (official) / TTM GDP"], amounts, debt), (["Chinese General Government Debt (IMF estimate)", "TTM Nominal GDP"], amounts, ""),
                                (["Central Chinese Public Debt"], amounts, debt), (["Local Chinese Public Debt"], amounts, local), (["TTM Interest Paid"], amounts, interest)):
        said("cn", names, axis, wanted)
    for measure, name, wanted in (("10y", "China", ministry), ("debt", "China", debt), ("interest", "China", interest), ("gdp", "China", ""), ("inflation", "China", "")):
        compared("cn", measure, name, wanted)
    # Mexico's (batch 14.3): Banco de México with its address, as its terms ask, and the World Bank.
    banxico, world_bank = "with figures of Banco de México (www.banxico.org.mx)", "with figures of the World Bank"
    for names, axis, wanted in ((["10-Year Yield"], rates, banxico), (["Inflation (CPI, 12-month \u0394%)"], rates, banxico), (["Consumer price index"], amounts, banxico),
                                (["TTM Federal Interest Paid / TTM GDP"], amounts, banxico), (["Mexican General Government Debt"], amounts, world_bank),
                                (["Mexican Public Sector Debt (incl. Pemex, state banks)"], amounts, world_bank),
                                (["State & Municipal Mexican Public Debt"], amounts, world_bank), (["State & Municipal TTM Interest Paid", "Federal Mexican Public Debt", "TTM Nominal GDP"], amounts, "")):
        said("mx", names, axis, wanted)
    for measure, name, wanted in (("10y", "Mexico", banxico), ("mortgage", "Mexico (15-year, offered)", banxico), ("interest", "Mexico (federal)", banxico),
                                  ("inflation", "Mexico", banxico), ("debt", "Mexico", world_bank), ("gdp", "Mexico", "")):
        compared("mx", measure, name, wanted)
    # The World Bank's monthly prices of commodities (56.2 (b)), on any chart that holds one, named once.
    for key, names, wanted in (("cpr", ["CAD per tonne Copper"], world_bank), ("wti", ["CAD per bbl WTI", "MMBtu Japan LNG per bbl WTI"], world_bank), ("wti", ["CAD per bbl WTI"], ""), ("hhg", ["CAD per MMBtu Henry Hub NG"], ""),
                               ("compare", ["USD per tonne Wheat"], world_bank), ("mx", ["Mexican General Government Debt", "MXN per tonne Rice at 2026-11 prices"], f"{world_bank} and Banco de México (www.banxico.org.mx)")):
        found = export._acknowledged([(name, amounts) for name in names], cli.parse_args(["--no-gui", "--na:mx", "--comm:copper,wti", "--com:fx"]), key)
        check(f"{key}: {', '.join(names)}: {'the World Bank named' if wanted else 'nothing to say'}", found == wanted, found)
    # The metals' months before their daily prices (Terry, 2026-12-28), where the window holds one; amounts drawn in a commodity.
    imf, both = "with figures of the IMF", "with figures of the World Bank and the IMF"
    for line, names, wanted in (("-s:1978-06-01", ["CAD per oz Gold"], world_bank), ("-s:1979-01-02", ["CAD per oz Gold"], ""), ("-s:1950 --e:1959-12-31", ["CAD per oz Gold"], ""),
                                ("-s:2004", ["CAD per oz Silver at 2026-11 prices"], world_bank), ("-s:2005-01-03", ["CAD per oz Silver"], ""), ("-s:2008-06-30", ["oz Platinum per USD"], world_bank),
                                ("-s:2008-07-01", ["oz Platinum per USD", "oz Palladium per USD"], ""), ("-s:2009-01-01 --ttm", ["CAD per oz Platinum, TTM % change"], world_bank),
                                ("-s:2000", ["CAD per oz Palladium"], imf), ("-s:2000", ["CAD per oz Platinum", "oz Palladium per oz Platinum"], both), ("-s:2020", ["CAD per oz Gold", "tonne Wheat per oz Gold"], world_bank)):
        found = export._acknowledged([(name, "fx:") for name in names], cli.parse_args(["--no-gui", "--na:ca", *line.split()]), "xau")
        check(f"{line}: {', '.join(names)}: {found or 'nothing to say'}", found == wanted, (found, wanted))
    for line, amounts_in, axis, wanted in (("-s:1970", "XAU", export.MACRO_AXIS, ""), ("-s:1970 --no-end-rates", "XAU", export.MACRO_AXIS, world_bank), ("-s:1980 --no-end-rates", "XAU", export.MACRO_AXIS, ""), ("-s:1970 --e:1975-12-31", "XAU", export.MACRO_AXIS, world_bank),
                                           ("-s:2020", "WHT", export.MACRO_AXIS, world_bank), ("-s:1990 --no-end-rates", "XPD", export.MACRO_AXIS, imf), ("-s:1970 --no-end-rates", "XAU", rates, ""), ("-s:1970 --no-end-rates", "WTI", export.MACRO_AXIS, ""), ("-s:1970", None, export.MACRO_AXIS, "")):
        found = export._acknowledged([("Aggregate CDN Public Debt", axis)], cli.parse_args(["--no-gui", "--na:ca", *line.split()]), "cdn", amounts_in)
        check(f"{line}: {'a yield' if axis == rates else 'an amount'} in {amounts_in or 'its own currency'}: {found or 'nothing to say'}", found == wanted, (found, wanted))
    # The U.S. gas's months, 1960 to 1996, by the same rule (56.5): its years before them are the EIA's, its days after them FRED's.
    for line, names, amounts_in, wanted in (("-s:1980", ["CAD per MMBtu Henry Hub NG"], None, world_bank), ("-s:1922 --e:1959-12-31", ["CAD per MMBtu Henry Hub NG"], None, ""), ("-s:1922 --e:1960-01-31", ["CAD per MMBtu Henry Hub NG"], None, world_bank),
                                            ("-s:1997-01-06", ["MMBtu Henry Hub NG per USD"], None, world_bank), ("-s:1997-01-07", ["MMBtu Henry Hub NG per USD"], None, ""), ("-s:1997-06-01 --ttm", ["CAD per MMBtu Henry Hub NG, TTM % change"], None, world_bank),
                                            ("-s:1970 --no-end-rates", [], "HHG", world_bank), ("-s:1970", [], "HHG", ""), ("-s:1950", ["CAD per bbl WTI"], None, "")):
        found = export._acknowledged([*((name, "fx:") for name in names), ("Aggregate CDN Public Debt", export.MACRO_AXIS)], cli.parse_args(["--no-gui", "--na:ca", *line.split()]), "cdn", amounts_in)
        check(f"{line}: {', '.join(names) or 'an amount in ' + str(amounts_in)}: {found or 'nothing to say'}", found == wanted, (found, wanted))
    # Alberta's two (56.10), on any chart that holds one: in another currency, in another commodity, and amounts drawn in one.
    alberta = "with figures of the Government of Alberta (Open Government Licence - Alberta)"
    for names, amounts_in, wanted in ((["CAD per MMBtu AECO NG (Alberta Average Price before 2011, in part worked out)"], None, alberta), (["USD per bbl WCS at 2026-11 prices"], None, alberta), (["bbl WTI per bbl WCS"], None, alberta),
                                      (["CAD per bbl WTI"], None, ""), ([], "WCS", alberta), (["MMBtu AECO NG per MMBtu Europe NG"], None, "with figures of the World Bank and the Government of Alberta (Open Government Licence - Alberta)")):
        found = export._acknowledged([*((name, "fx:") for name in names), ("Aggregate CDN Public Debt", export.MACRO_AXIS)], cli.parse_args(["--no-gui", "--na:ca", "-s:2012"]), "cdn", amounts_in)
        check(f"{', '.join(names) or 'an amount in ' + str(amounts_in)}: {found or 'nothing to say'}", found == wanted, (found, wanted))
    # South Africa's (batch 14.3): the World Bank where its general government's debt is drawn, which a comparison never is; its
    # National Treasury where its interest is, on a chart that reaches the Treasury's first month.
    treasury = "with figures of the National Treasury, Republic of South Africa"
    for names, axis, wanted in ((["South African General Government Debt (every liability)"], amounts, world_bank), (["South African National Government Debt", "TTM Nominal GDP"], amounts, ""),
                                (["10-Year Yield", "Prime Lending Rate"], rates, ""), (["TTM National Government Interest Paid / TTM GDP"], amounts, treasury),
                                (["South African General Government Debt (every liability)", "TTM National Government Interest Paid"], amounts,
                                 "with figures of the World Bank and the National Treasury, Republic of South Africa")):
        said("za", names, axis, wanted)
    compared("za", "debt", "South Africa (national)", "")
    compared("za", "interest", "South Africa (national)", treasury)
    for end, wanted in (("2024-07-30", ""), ("2024-07-31", treasury)):
        found = export._acknowledged([("TTM National Government Interest Paid", amounts)], cli.parse_args(["--no-gui", "--na:za", "--interest", f"--e:{end}"]), "za")
        check(f"za: its interest to {end}: {'its National Treasury named' if wanted else 'nothing to say'}", found == wanted, found)
    for key, names, end, wanted in (("za", ["Repo Rate", "Prime Lending Rate \u2013 0.50"], "2020", True), ("za", ["Prime Lending Rate"], "2001", False), ("za", ["Repo Rate"], "2020", False),
                                    ("cdn", ["Prime Rate (chartered banks)"], "2020", False)):
        found = export._said_worked_out([(name, rates) for name in names], cli.parse_args(["--no-gui", "--na:ca,za", f"--e:{end}"]), key)
        check(f"{key}: {', '.join(names)} to {end}: {'its prime rate said to be worked out' if wanted else 'nothing said to be worked out'}",
              found == ("the prime lending rate from 2001-09-05 worked out as the policy rate plus 3.50 points" if wanted else ""), found)
    # Brazil's (batch 14.3): its Treasury and its central bank with the licence of their open data; the bank alone for its debt and,
    # on a chart that reaches back to them, for GDP's first months; once where both are drawn.
    treasury, bank, bank_alone = "Tesouro Nacional (Tesouro Transparente), Open Database License", "Banco Central do Brasil, Open Database License", "Banco Central do Brasil"
    measured = "Brazilian General Government Debt (central bank's measure)"
    for names, axis, start, wanted in ((["10-Year Yield", "10-Year Real Yield"], rates, "2000", treasury), (["10Y\u22122Y Yield Spread"], rates, "2000", treasury),
                                       (["Selic Target", "Overnight Rate (Selic)"], rates, "2000", bank), (["Housing Loans (new loans, avg.)"], rates, "2000", bank),
                                       (["10-Year Yield", "Selic Target"], rates, "2000", f"{treasury} and {bank}"), (["Inflation (CPI, 12-month \u0394%)"], rates, "2000", ""),
                                       ([measured], amounts, "2000", bank_alone), (["Brazilian General Government Debt", "TTM Interest Payable", "TTM Nominal GDP"], amounts, "2000", ""),
                                       (["TTM Nominal GDP"], amounts, "1996-11-30", bank_alone), (["TTM Nominal GDP"], amounts, "1996-12-01", "")):
        found = export._acknowledged([(name, axis) for name in names], cli.parse_args(["--no-gui", "--na:br", f"-s:{start}"]), "br")
        check(f"br: the chart of {', '.join(names)} from {start}: {'acknowledged' if wanted else 'nothing to say'}", found == (f"with figures of {wanted}" if wanted else ""), found)
    found = export._acknowledged([("Selic Target", rates), (measured, amounts), ("TTM Nominal GDP", amounts)], cli.parse_args(["--no-gui", "--na:br", "-s:1995"]), "br")
    check("br: its central bank's rates, debt and GDP together: the bank named once", found == f"with figures of {bank}", found)
    for measure, name, wanted in (("10y", "Brazil", treasury), ("policy", "Brazil", bank), ("mortgage", "Brazil (new loans)", bank), ("debt", "Brazil", ""), ("inflation", "Brazil", "")):
        compared("br", measure, name, f"with figures of {wanted}" if wanted else "")
    # Switzerland's (batch 14.3): the Swiss National Bank for its yields, rates and balance of payments, for nothing else.
    bank = "the Swiss National Bank"
    for names, axis, wanted in ((["10-Year Yield"], rates, bank), (["10-Year Yield Less Later Inflation"], rates, bank), (["10Y\u22122Y Yield Spread"], rates, bank),
                                (["SNB Discount Rate, Middle of the Target Range from 2000-01, SNB Policy Rate from 2019-06"], rates, bank), (["10-Year Mortgage (published rates, avg.)"], rates, bank),
                                (["TTM Current Account Credits", "TTM Current Account Debits"], amounts, bank), (["TTM Exports / TTM GDP"], amounts, bank), (["TTM Current Account Balance"], amounts, bank),
                                (["Inflation (CPI, 12-month \u0394%)"], rates, ""), (["Swiss General Government Debt", "TTM Nominal GDP", "TTM Interest Payable", "Federal Swiss Public Debt"], amounts, "")):
        found = export._acknowledged([(name, axis) for name in names], cli.parse_args(["--no-gui", "--na:ch"]), "ch")
        check(f"ch: the chart of {', '.join(names)}: {'acknowledged' if wanted else 'nothing to say'}", found == (f"with figures of {wanted}" if wanted else ""), found)
    for measure, name, wanted in (("10y", "Switzerland", bank), ("policy", "Switzerland", bank), ("mortgage", "Switzerland (10-year fixed, published)", bank), ("current", "Switzerland", bank),
                                  ("trade", "Switzerland", bank), ("debt", "Switzerland", ""), ("inflation", "Switzerland", ""), ("gdp", "Switzerland", "")):
        compared("ch", measure, name, f"with figures of {wanted}" if wanted else "")
    # Sweden's (batch 14.3): Sveriges Riksbank for its yields, spreads, policy and overnight rates, for nothing else.
    bank = "Sveriges Riksbank"
    for names, axis, wanted in ((["10-Year Yield"], rates, bank), (["1-Month Yield"], rates, bank), (["10-Year Yield Less Target"], rates, bank), (["10-Year Yield Less Later Inflation"], rates, bank),
                                (["10Y\u22122Y Yield Spread"], rates, bank), (["Discount Rate, Marginal Rate from 1987-01, Policy Rate from 1994-06"], rates, bank), (["Overnight Rate (SWESTR)"], rates, bank),
                                (["Variable-Rate Mortgage (new loans, avg.)", "Inflation (CPI, 12-month \u0394%)"], rates, ""),
                                (["Swedish General Government Gross Debt", "TTM Nominal GDP", "TTM Interest Payable", "Central Swedish Public Debt", "TTM Current Account Credits"], amounts, "")):
        found = export._acknowledged([(name, axis) for name in names], cli.parse_args(["--no-gui", "--na:se"]), "se")
        check(f"se: the chart of {', '.join(names)}: {'acknowledged' if wanted else 'nothing to say'}", found == (f"with figures of {wanted}" if wanted else ""), found)
    for measure, name, wanted in (("10y", "Sweden", bank), ("policy", "Sweden", bank), ("10y-2y", "Sweden", bank), ("mortgage", "Sweden (variable rate)", ""), ("current", "Sweden", ""),
                                  ("debt", "Sweden", ""), ("inflation", "Sweden", ""), ("gdp", "Sweden", "")):
        compared("se", measure, name, f"with figures of {wanted}" if wanted else "")
    # Poland's, Czechia's, Hungary's and Romania's (batch 14.3): their own offices, each for its own figures from its first day; the policy rate is
    # the BIS's, the mortgage rates the ECB's, the amounts Eurostat's.
    polish = f"Narodowy Bank Polski (nbp.pl), data updated as at {baked.read_series('nbp', 'POLONIA').last_valid_index():%Y-%m-%d}"
    czech, agency, magyar, romanian = "the Czech National Bank", "the Government Debt Management Agency (ÁKK)", "the Magyar Nemzeti Bank", "the National Bank of Romania"
    fixing = "the National Bank of Romania and LSEG (each yield the midpoint of their bid and ask)"
    nobodys = (["Inflation (CPI, 12-month \u0394%)", "1\u20135-Year Mortgage (new loans, avg.)", "Variable-Rate Mortgage (new loans, avg.)"], rates)
    for key, curves, start, wanted in (
        ("pl", (["Overnight Rate (monthly avg., POLONIA from 2005-01)"], rates), "2000", polish), ("pl", (["Overnight Rate (monthly avg.)"], rates), "1995 --e:2004", ""),
        ("pl", (["10-Year Yield", "10-Year Yield Less Target", "Lombard Rate, Reference Rate from 1998-02"], rates), "1995", ""), ("pl", nobodys, "2006", ""),
        ("pl", (["Polish General Government Gross Debt", "TTM Nominal GDP", "Central Polish Public Debt", "TTM Current Account Credits"], amounts), "1995", ""),
        ("cz", (["Overnight Rate (monthly avg., CZEONIA from 2002-01)"], rates), "2000", czech), ("cz", (["10-Year Yield", "Czech National Bank Policy Rate"], rates), "2000", ""), ("cz", nobodys, "2006", ""),
        ("hu", (["10-Year Yield"], rates), "2010", agency), ("hu", (["3-Month Yield"], rates), "1997", f"{agency} and {magyar}"), ("hu", (["1-Year Yield"], rates), "1997 --e:2001-06", magyar),
        ("hu", (["10-Year Yield Less Target"], rates), "2010", agency), ("hu", (["10-Year Yield Less Later Inflation"], rates), "2010", agency), ("hu", (["10Y\u22123M Yield Spread"], rates), "2010", agency),
        ("hu", (["Overnight Rate (HUFONIA)"], rates), "2010", magyar), ("hu", (["10-Year Yield", "Overnight Rate (HUFONIA)"], rates), "2010", f"{agency} and {magyar}"),
        ("hu", (["Magyar Nemzeti Bank Policy Rate"], rates), "2010", ""), ("hu", nobodys, "2010", ""), ("hu", (["Hungarian General Government Gross Debt", "TTM Interest Payable"], amounts), "1969", ""),
        ("ro", (["10-Year Yield"], rates), "2005", fixing), ("ro", (["10-Year Yield"], rates), "2005 --e:2010", ""), ("ro", (["10Y\u22123Y Yield Spread"], rates), "2012", fixing),
        ("ro", (["Interbank Rate (the day's deals, avg.)"], rates), "2012", romanian), ("ro", (["5-Year Yield", "Interbank Rate (the day's deals, avg.)"], rates), "2012", f"{fixing} and {romanian}"),
        ("ro", (["National Bank of Romania Policy Rate"], rates), "2012", ""), ("ro", nobodys, "2012", ""), ("ro", (["Romanian General Government Gross Debt", "Local TTM Interest Payable"], amounts), "1995", ""),
    ):
        names, axis = curves
        found = export._acknowledged([(name, axis) for name in names], cli.parse_args(["--no-gui", f"--na:{key}", *f"-s:{start}".split()]), key)
        check(f"{key}: the chart of {', '.join(names)} from {start}: {'acknowledged' if wanted else 'nothing to say'}", found == (f"with figures of {wanted}" if wanted else ""), found)
    for code, measure, name, wanted in (("hu", "10y", "Hungary", f"{agency} and {magyar}"), ("hu", "10y-2y", "Hungary", f"{agency} and {magyar}"), ("hu", "policy", "Hungary", ""), ("hu", "mortgage", "Hungary (fixed 1 to 5 years)", ""),
                                        ("ro", "10y", "Romania", fixing), ("ro", "t10", "Romania", fixing), ("ro", "policy", "Romania", ""), ("ro", "debt", "Romania", ""), ("pl", "10y", "Poland", ""), ("pl", "policy", "Poland", ""),
                                        ("cz", "10y", "Czechia", ""), ("cz", "inflation", "Czechia", "")):
        found = export._acknowledged([(name, rates)], cli.parse_args(["--no-gui", f"--na:ca,{code}", f"--com:{measure}", "-s:1995"]), "compare")
        check(f"compared, {measure}, {name}: {'acknowledged' if wanted else 'nothing to say'}", found == (f"with figures of {wanted}" if wanted else ""), found)
    # Iceland's (batch 14.3): Statistics Iceland for its debt, whole or by level and in every measure, for nothing else.
    office = "Statistics Iceland, whose figures of securities and loans are added up"
    for names, axis, wanted in ((["Icelandic General Government Debt"], amounts, office), (["Central Icelandic Public Debt", "Local TTM Interest Payable"], amounts, office), (["Icelandic General Government Debt / TTM GDP"], amounts, office),
                                (["TTM Nominal GDP", "TTM Interest Payable", "TTM Current Account Credits"], amounts, ""), (["10-Year Real Yield", "Central Bank of Iceland Policy Rate", "Inflation (CPI, 12-month \u0394%)"], rates, "")):
        found = export._acknowledged([(name, axis) for name in names], cli.parse_args(["--no-gui", "--na:is"]), "is")
        check(f"is: the chart of {', '.join(names)}: {'acknowledged' if wanted else 'nothing to say'}", found == (f"with figures of {wanted}" if wanted else ""), found)
    for measure, name, wanted in (("debt", "Iceland", office), ("r10", "Iceland", ""), ("policy", "Iceland", ""), ("interest", "Iceland", ""), ("gdp", "Iceland", "")):
        compared("is", measure, name, f"with figures of {wanted}" if wanted else "")
    # The peso's rate before FRED's first day is Banco de México's too, on any nation's chart.
    for start, wanted in (("1980", banxico), ("2000", "")):
        found = export._acknowledged([("MXN per USD", amounts), ("CAD per USD", amounts)], cli.parse_args(["--no-gui", "--na:us,mx", "--fx", f"-s:{start}"]), "us")
        check(f"us: the peso's rate from {start}: {'acknowledged' if wanted else 'nothing to say'}", found == wanted, found)


# ---------------------------------------------------------------------------
# The saved files' settings (batch 55)
# ---------------------------------------------------------------------------

PICTURES = (".png", ".jpg", ".pdf", ".svg")
SIGNED = "© 2026 Ж “members”, 50 % & <all>"
TRANSFORMED: dict[str, Callable[[Image.Image], Image.Image]] = {
    **{f"a JPG of {quality}": lambda picture, quality=quality: _as_jpg(picture, quality) for quality in (55, 75, 85, 95)},
    **{f"{share} % of its size": lambda picture, share=share: _resized(picture, share / 100) for share in (50, 75, 150)},
    "a screenshot at two thirds": lambda picture: _resized(picture, 2 / 3, Image.Resampling.BILINEAR),
    "a screenshot at half, as a JPG of 75": lambda picture: _as_jpg(_resized(picture, 0.5), 75),
}


def _as_jpg(picture: Image.Image, quality: int) -> Image.Image:
    buffer = io.BytesIO()
    picture.convert("RGB").save(buffer, "JPEG", quality=quality)
    return Image.open(buffer)


def _resized(picture: Image.Image, share: float, how: Image.Resampling = Image.Resampling.LANCZOS) -> Image.Image:
    return picture.resize((round(picture.width * share), round(picture.height * share)), how)


def _ink_apart(one: Image.Image, other: Image.Image, dots: int = 8) -> float:
    """The share of what is drawn on either picture that has nothing drawn on the other within so many dots: letters are a little narrower or wider at another size."""
    ink = [np.asarray(picture.convert("L")) < 160 for picture in (one, other)]
    near = [np.asarray(picture.convert("L").filter(ImageFilter.MinFilter(2 * dots + 1))) < 190 for picture in (one, other)]
    return max(float((~near[1][ink[0]]).mean()), float((~near[0][ink[1]]).mean()))


def _on_white(picture: Image.Image) -> Image.Image:
    ground = Image.new("RGBA", picture.size, "white")
    return Image.alpha_composite(ground, picture.convert("RGBA")).convert("RGB")


def _unpacked(data: bytes) -> bytes:
    """A file's bytes with what is packed in it (a PDF's streams, a workbook's parts) unpacked after them."""
    parts = [data]
    if data.startswith(b"PK"):
        with zipfile.ZipFile(io.BytesIO(data)) as book:
            parts += [book.read(name) for name in book.namelist()]
    for found in re.finditer(rb"stream\r?\n", data) if data.startswith(b"%PDF") else ():
        with contextlib.suppress(zlib.error):
            parts.append(zlib.decompressobj().decompress(data[found.end():]))
    return b"\n".join(parts)


class SavedCheck:
    """One chart, and the files made of it by one text of settings or another."""

    def __init__(self, check, tokens: list[str], key: str) -> None:
        self.check = check
        self.tokens = tokens
        config = cli.parse_args(["--no-gui", *tokens])
        with this_thread_output_to(None):
            self.config = resolve_start(config)
            self.figure = build_chart(next(chart for chart in CHARTS if chart.key == key), self.config)
        self.key = key
        self.png = png_bytes(self.figure)
        self.drawn = _dots(self.png).convert("RGB")
        named = (getpass.getuser(), platform.node(), Path.home().name, str(Path.home()), str(ROOT), ROOT.as_posix(), f"{os.sep}ratesplot{os.sep}")
        self.private = {name.lower() for name in named if name}
        self.leaks: list[str] = []
        self.made = 0

    def file(self, extension: str, text: str = "", most_px: int = 8192) -> bytes:
        """The file under the settings of ``text``; each is searched for a folder, a computer's name and a user's."""
        config = self.config.saved_with(settings.parse_settings(text) if text else ())
        data = saved_files.file_bytes(extension, [saved_files.SavedChart(self.figure, self.png, config, self.key, TAB_TITLES[self.key])], most_px)
        self.made += 1
        searched = _unpacked(data).lower()
        self.leaks += [f"{extension} {text}: {name}" for name in self.private
                       if any(name.encode(encoding) in searched for encoding in ("utf-8", "utf-16-le", "utf-16-be"))]
        return data

    def held(self, extension: str, text: str = "") -> file_reader.Held:
        return file_reader.held_in(self.file(extension, text))

    # -- the pictures -----------------------------------------------------

    def pictures(self) -> None:
        check, file, drawn = self.check, self.file, self.drawn
        plain = {extension: file(extension) for extension in PICTURES}
        check("at the defaults a PNG's dots are those drawn", _same_dots(plain[".png"], self.png))
        buffer = io.BytesIO()
        self.figure.savefig(buffer, format="jpeg", dpi=self.figure.dpi, pil_kwargs={"quality": 95})
        check("and a JPG's those of Matplotlib's own at 95", _same_dots(plain[".jpg"], buffer.getvalue()))
        whole = 3 * drawn.width * drawn.height
        packed = {level: file(".png", f"png-compression={level}") for level in (0, 1, 9)}
        sizes = {level: len(data) for level, data in packed.items()}
        check(f"PNG compression 0, 1 and 9: {sizes[0]:,}, {sizes[1]:,} and {sizes[9]:,} bytes, the dots the same",
              all(_same_dots(data, self.png) for data in packed.values()) and sizes[0] > whole > sizes[1] > sizes[9] == len(plain[".png"])
              and sizes[9] < len(self.png), sizes)
        tables = {quality: Image.open(io.BytesIO(file(".jpg", f"jpg-quality={quality}"))).quantization[0][0] for quality in (50, 95)}
        check("JPG quality 50 and 95: their tables", tables == {50: 16, 95: 2}, tables)
        for scale in (1.5, 3):
            for extension in (".png", ".jpg"):
                made = _dots(file(extension, f"picture-scale={scale}")).convert("RGB")
                apart = _ink_apart(made.resize(drawn.size, Image.Resampling.BOX), drawn)
                check(f"{extension} at {scale} times the dots: its size, and the same layout",
                      made.size == (round(drawn.width * scale), round(drawn.height * scale)) and apart < 0.001, (made.size, apart))
        check("no more dots than the most there may be", max(_dots(file(".png", "picture-scale=3", 3000)).size) == 3000
              and _dots(file(".png", "picture-scale=3", max(drawn.size))).size == drawn.size)
        for dpi in (50, 1200):
            png, jpg = (Image.open(io.BytesIO(file(extension, f"picture-dpi={dpi}"))) for extension in (".png", ".jpg"))
            exif = jpg.getexif()
            said = (round(png.info["dpi"][0]), round(jpg.info["dpi"][0]), exif.get(ExifTags.Base.XResolution))
            check(f"{dpi} dots per inch, as a PNG, a JPG and its EXIF say, the dots the same", said == (dpi, dpi, dpi) and png.size == jpg.size == drawn.size, said)
        clear = _dots(file(".png", "background=transparent"))
        alpha = np.asarray(clear)[..., 3]
        apart = np.abs(np.asarray(_on_white(clear), dtype=int) - np.asarray(drawn, dtype=int)).max()
        check("a transparent PNG: most of its ground clear, and on white what is drawn", (alpha == 0).mean() > 0.4 and alpha.max() == 255 and apart <= 3,
              ((alpha == 0).mean(), apart))
        check("a JPG is white in any case", _same_dots(file(".jpg", "background=transparent"), plain[".jpg"]))
        svgs = {word: file(".svg", f"svg-text={word}") for word in ("shapes", "text")}
        check("SVG text as shapes and as text", b"<text" not in svgs["shapes"] and svgs["text"].count(b"<text") > 10 and svgs["shapes"] == plain[".svg"])
        ground = [re.search(rb'<g id="patch_1">.*?</g>', file(".svg", f"background={word}"), re.S)[0] for word in ("white", "transparent")]
        check("and its ground white or none", b"fill: #ffffff" in ground[0] and b"fill: #ffffff" not in ground[1], ground)
        self.pages(plain[".pdf"])
        check("the chart is as it was", png_bytes(self.figure) == self.png)

    def pages(self, plain: bytes) -> None:
        def box(pdf: bytes) -> tuple[float, float]:
            return tuple(float(side) for side in re.findall(rb"/MediaBox \[ 0 0 ([\d.]+) ([\d.]+) \]", pdf)[-1])

        def matrix(pdf: bytes) -> tuple[float, ...]:
            return tuple(float(number) for number in re.search(rb"q ([\d.]+) 0 0 ([\d.]+) ([\d.]+) ([\d.]+) cm\nendstream", pdf).groups())

        width, height = (side * 0.72 for side in self.drawn.size)
        near = lambda one, other: all(abs(a - b) < 0.02 for a, b in zip(one, other))  # noqa: E731
        self.check("a PDF's page the chart's own size", near(box(plain), (width, height)), box(plain))
        for word, sides in (("letter", (612, 792)), ("a4", (595.276, 841.89))):
            for holds in ("drawing", "picture"):
                pdf = self.file(".pdf", f"pdf-page={word},pdf-holds={holds}")
                page = sides[::-1] if width > height else sides
                scale, _same_scale, left, bottom = matrix(pdf)
                self.check(f"on {word}, a {holds}: the page lies as the chart does, the chart in its middle, half an inch or more around it",
                           near(box(pdf), page) and near((2 * left + width * scale, 2 * bottom + height * scale), page) and abs(min(left, bottom) - 36) < 0.02, (box(pdf), matrix(pdf)))
        text = b" Tf" in _unpacked(plain)
        pictures = list(pdf_files.pictures_in(self.file(".pdf", "pdf-holds=picture")))
        self.check("a PDF that holds a drawing has text and no picture, one that holds a picture the drawn dots", text and not list(pdf_files.pictures_in(plain))
                   and len(pictures) == 1 and pictures[0].tobytes() == self.drawn.tobytes())
        clear = self.file(".pdf", "pdf-holds=picture,background=transparent,picture-scale=1.5")
        self.check("a transparent one of more dots: its own mask, its page the same", b"/SMask" in clear and near(box(clear), (width, height))
                   and next(pdf_files.pictures_in(clear)).size == (round(self.drawn.width * 1.5), round(self.drawn.height * 1.5)))

    # -- the watermark ----------------------------------------------------

    def seen(self) -> None:
        """The watermark visible: what of the picture it changes."""
        drawn = np.asarray(self.drawn, dtype=int)
        frame = self.figure.axes[0].get_position()
        rows, columns = np.indices(drawn.shape[:2])
        across, up = columns / drawn.shape[1], 1 - rows / drawn.shape[0]

        def changed(text: str) -> np.ndarray:
            made = np.asarray(_dots(self.file(".png", f"watermark=Draft,{text}")).convert("RGB"), dtype=int)
            differs = (made != drawn).any(axis=2)
            wrong.extend([text] if (made > drawn + 1).any() or (drawn - made)[drawn.max(axis=2) < 10].max() > 1 else [])  # 1: rounded otherwise
            return differs

        wrong: list[str] = []
        wanted_there = {  # by the middle of what differs, as a share of the frame
            "left": lambda x, _y: x < 0.35, "right": lambda x, _y: x > 0.65, "top": lambda _x, y: y > 0.65, "bottom": lambda _x, y: y < 0.35,
            "centre": lambda x, y: abs(x - 0.5) < 0.1 and abs(y - 0.5) < 0.1,
        }
        for place in ("centre", "top-left", "top-right", "bottom-left", "bottom-right"):
            differs = changed(f"watermark-place={place},watermark-size=60,watermark-angle=0")
            x, y = ((across[differs].mean() - frame.x0) / frame.width, (up[differs].mean() - frame.y0) / frame.height)
            inside = ((across[differs] >= frame.x0) & (across[differs] <= frame.x1) & (up[differs] >= frame.y0) & (up[differs] <= frame.y1)).all()

            wanted = all(wanted_there[word](x, y) for word in place.split("-"))
            self.check(f"a watermark, {place}: there, inside the frame, and nowhere else", wanted and inside and 0.001 < differs.mean() < 0.05, (x, y, inside, differs.mean()))
        repeated = changed("watermark-place=repeated,watermark-size=40")
        halves = [half.mean() for part in np.array_split(repeated, 2) for half in np.array_split(part, 2, axis=1)]
        self.check("repeated: in every quarter of the picture", min(halves) > 0.01, halves)
        shares = {size: changed(f"watermark-size={size}").mean() for size in (8, 60, 400)}
        self.check("its size: more dots for more points", 0 < shares[8] < shares[60] < shares[400], shares)
        shades = {strength: int((drawn - np.asarray(_dots(self.file(".png", f"watermark=Draft,watermark-strength={strength}")).convert("RGB"), dtype=int)).max())
                  for strength in (1, 15, 100)}
        self.check("its strength: 1 % hardly darker than the ground, 100 % black", shades[1] in (2, 3) and 36 <= shades[15] <= 40 and shades[100] == 255, shades)
        fonts = [changed(f"watermark-font={font}").tobytes() for font in ("sans", "bold", "serif", "mono")]
        self.check("four fonts, four pictures", len(set(fonts)) == 4)
        shapes = {}
        for angle in (-90, 0, 90):
            ys, xs = np.nonzero(changed(f"watermark-angle={angle}"))
            shapes[angle] = float(np.ptp(ys) / np.ptp(xs))
        self.check("turned: wide at 0, tall at 90 either way", shapes[0] < 0.6 and shapes[90] > 1.6 and shapes[-90] > 1.6, shapes)
        self.check("nothing drawn is hidden: what is black stays black, and nothing is paler", not wrong, wrong)
        differs = changed("watermark-angle=0,watermark=" + "Wide%20" * 39 + "x")
        self.check("a text of the most letters is drawn small enough to stay in the frame",
                   differs.any() and (across[differs] >= frame.x0).all() and (across[differs] <= frame.x1).all())
        for extension in PICTURES:
            self.check(f"{extension}: the watermark in it too, and in none of what it says", self.file(extension, "watermark=Draft") != self.file(extension)
                       and file_reader.held_in(self.file(extension, "watermark=Draft")).about.mark == "")

    def hidden(self) -> None:
        """The watermark hidden: found where it is, and only there."""
        written = settings.by_name("watermark").written(SIGNED)
        for extension in PICTURES:
            for shows in ("properties", "pixels", "both"):
                held = self.held(extension, f"watermark={written},watermark-shows={shows}")
                faint = [file_reader.watermark.faint_words_in(picture) is not None for picture in held.pictures]
                in_picture = held.unseen == SIGNED if extension in (".pdf", ".svg") else faint == [True]
                none_in_picture = held.unseen == "" and not any(faint)
                self.check(f"{extension}, hidden in {shows}: found there and only there", held.about.mark == (SIGNED if shows != "pixels" else "")
                           and (in_picture if shows != "properties" else none_in_picture), (held.about.mark, held.unseen, faint))
        for text, extension in (("pdf-holds=picture", ".pdf"), ("background=transparent", ".png"), ("picture-scale=2", ".png"),
                                ("pdf-holds=picture,background=transparent", ".pdf")):
            held = self.held(extension, f"watermark={written},watermark-shows=pixels,{text}")
            self.check(f"{extension}, {text}: the faint words found", len(held.pictures) == 1 and file_reader.watermark.faint_words_in(held.pictures[0]) is not None)
        marked = _dots(self.file(".png", "watermark=Draft,watermark-shows=pixels")).convert("RGB")
        apart = np.asarray(self.drawn, dtype=int) - np.asarray(marked, dtype=int)
        self.check("faint: two steps less blue, no more, and nothing else",
                   set(np.unique(apart[..., 2])) <= {0, 1, 2} and not apart[..., :2].any() and (apart[..., 2] == 2).mean() > 0.05, np.unique(apart).tolist())
        for quality in (50, 95):
            jpg = _dots(self.file(".jpg", f"watermark=Draft,watermark-shows=pixels,jpg-quality={quality}"))
            self.check(f"in a JPG saved at {quality}: found", file_reader.watermark.faint_words_in(jpg) is not None)
        for name, transform in TRANSFORMED.items():
            found = [file_reader.watermark.faint_words_in(transform(picture)) is not None for picture in (marked, self.drawn)]
            self.check(f"after {name}: found, and none in one without them", found == [True, False], found)

    # -- what a file says -------------------------------------------------

    def properties(self) -> None:
        check = self.check
        line = file_properties.command_line(self.config)
        again = cli.parse_args(["--no-gui", *line.split()[2:]])
        check("the command line in a file draws the same chart, dot for dot", png_bytes_of(again, self.key) == self.png, line)
        link = file_properties.web_link(self.config)
        address = urllib.parse.urlsplit(link)
        opened = urllib.parse.parse_qs(address.query, keep_blank_values=True)["chart"][0]
        check("the web link in a file is the public page's, and draws the same chart, dot for dot", f"{address.scheme}://{address.netloc}{address.path}" == WEB_PAGE_ADDRESS
              and opened.split() == line.split()[2:] and png_bytes_of(cli.parse_args(["--no-gui", *opened.split()]), self.key) == self.png, link)
        every = ("file-title=A%20title%20%C3%A9,file-author=%C3%89.%20%D0%96,file-comment=A%20%28remark%29%20%5C%20%3Cof%3E%20mine%2C%20%26%20more,"
                 "file-time=in")
        nothing = "file-title=none,file-program=out,file-sources=out,file-line=out,file-link=out"
        others = re.compile(rb"RatesPlot|ratesplot\.(?:py|streamlit)|matplotlib|openpyxl|Microsoft Excel|xmpmeta|<metadata>|CreationDate|/Producer|Exif|dcterms:(?:created|modified)", re.I)
        wanted = {"title": "A title é", "author": "É. Ж", "comment": "A (remark) \\ <of> mine, & more", "program": f"RatesPlot {version_text()}", "line": line, "link": link,
                  "sources": export.sources_of(self.figure, self.config, self.key)}
        wanted["sources"] = wanted["sources"][:1].upper() + wanted["sources"][1:]
        for extension in (*PICTURES, ".xlsx"):
            data = self.file(extension, every)
            held = file_reader.held_in(data)
            said = {name: getattr(held.about, name) for name in wanted}
            check(f"{extension}: each item as asked, the time in UTC, and nothing else",
                  said == wanted and re.fullmatch(r"20\d\d-\d\d-\d\dT\d\d:\d\d:\d\dZ", held.about.time) and not held.others, (said, held.about.time, held.others))
            plain = self.plain(extension, data)
            check(f"{extension}: and in its plain fields {', '.join(plain)}", plain and all(plain[name] == wanted[name] for name in plain), plain)
            if extension != ".xlsx":
                packet = file_properties.read_packet(data)
                check(f"{extension}: the packet has every one", {name: getattr(packet, name) for name in wanted} == wanted, packet)
            for name in ("program", "sources", "line", "link"):
                left = file_reader.held_in(self.file(extension, f"file-{name}=out")).about
                rest = all(getattr(left, other) == wanted[other] for other in ("program", "sources", "line", "link") if other != name)
                check(f"{extension}: {name} left out, the rest there", getattr(left, name) == "" and left.title and rest, left)
            left = file_reader.held_in(self.file(extension, "file-title=none")).about
            check(f"{extension}: no title", left.title == "" and left.program)
            silent = self.file(extension, nothing)
            check(f"{extension}: with every item out it says nothing, nor what wrote it", not (found := others.findall(_unpacked(silent))) and not file_reader.held_in(silent).about, found)
            check(f"{extension}: the same twice, no time in it", self.file(extension) == self.file(extension) and self.held(extension).about.time == "")
        check("its own title by default", self.held(".png").about.title == self.figure._suptitle.get_text())
        check("a CSV has none", self.file(".csv", every) == self.file(".csv"))
        marked = file_properties.command_line(self.config.saved_with(settings.parse_settings("watermark=Secret,watermark-shows=both,file-author=B")))
        check("the line has none of the saved files' settings, a hidden watermark's words least of all", marked == line, marked)
        marked = file_properties.web_link(self.config.saved_with(settings.parse_settings("watermark=Secret,watermark-shows=both,file-author=B")))
        check("nor has the link", marked == link, marked)

    def plain(self, extension: str, data: bytes) -> dict[str, str]:
        """The items a file has in its plain fields, read without the program's reader where another can."""
        if extension == ".png":
            text = Image.open(io.BytesIO(data)).text
            return {name: str(text.get(file_properties.PNG_NAMES[name], "")) for name in ("title", "author", "comment", "program", "sources", "line", "link")}
        if extension == ".jpg":
            exif, base = Image.open(io.BytesIO(data)).getexif(), ExifTags.Base
            wide = {"title": base.XPTitle, "author": base.XPAuthor, "comment": base.XPComment}
            return {name: exif[tag].decode("utf-16-le").rstrip("\0") for name, tag in wide.items()} | {"program": exif[base.Software]}
        if extension == ".pdf":
            held = pdf_files.read_properties(data)
            return {name: held.get(label, "") for name, label in file_properties.PDF_NAMES.items() if name not in ("time", "mark")}
        if extension == ".xlsx":
            from openpyxl import load_workbook

            book = load_workbook(io.BytesIO(data))
            own = {prop.name: prop.value for prop in book.custom_doc_props.props}
            return {"title": book.properties.title, "author": book.properties.creator, "comment": book.properties.description,
                    "sources": own.get("Sources", ""), "line": own.get("Command line", ""), "link": own.get("Web link", "")}
        return {"title": file_properties.read_packet(data).title}  # an SVG has the packet alone

    # -- from the command line --------------------------------------------

    def from_the_line(self) -> None:
        folder = OUT / f"files_{self.key}"
        shutil.rmtree(folder, ignore_errors=True)
        folder.mkdir(parents=True)
        text = f"watermark={settings.by_name('watermark').written(SIGNED)},watermark-shows=both,file-author=A.%20B.,pdf-page=a4,picture-dpi=300"
        code = nation_by_key(self.key).codes[0]
        for extension in (*PICTURES, ".xlsx", ".csv"):
            for given in ("", text):
                target = folder / f"{'marked' if given else 'plain'}{extension}"
                with contextlib.redirect_stdout(io.StringIO()):
                    cli.main([*self.tokens, *([f"--settings:{given}"] if given else []), f"--save:{target}"])
                written = target if extension == ".xlsx" else Path(export.per_nation_path(str(target), code))
                self.check(f"--save:{target.name}: the same file, byte for byte, as made here", written.read_bytes() == self.file(extension, given))

        def asked(path: Path) -> tuple[str, int]:
            printed, ended = io.StringIO(), 0
            with contextlib.redirect_stdout(printed):
                try:
                    cli.main([f"--about-file:{path}"])
                except SystemExit as exit_:
                    ended = exit_.code
            return printed.getvalue(), ended

        picture = folder / f"marked_{code}.png"
        said, ended = asked(picture)
        shown = folder / f"marked_{code}_mark.png"
        self.check("--about-file: what the file says, its watermark, and where the faint words are shown", ended == 0 and "Author: A. B." in said and SIGNED in said
                   and "300 dots per inch" in said and f"found. They are shown in {shown}" in said and shown.exists(), said)
        black = np.asarray(Image.open(shown).convert("L")) == 0
        self.check("and they are, large and in black", black.mean() > 0.05, black.mean())
        said, _ended = asked(picture)
        self.check("asked again: the first picture of them kept, the next numbered", (folder / f"marked_{code}_mark_1.png").exists(), said)
        said, _ended = asked(folder / f"plain_{code}.png")
        self.check("a file without: none found, no picture written", "none found" in said and not (folder / f"plain_{code}_mark.png").exists(), said)
        for name, words in ((folder / "absent.png", "No such file"), (folder / f"plain_{code}.csv", "it is no PNG, JPG, PDF, SVG or XLSX")):
            said, ended = asked(name)
            self.check(f"{name.name}: refused in words", ended == 1 and words in said, said)
        broken = folder / "broken.png"
        broken.write_bytes(self.png[:200])
        (folder / "broken.pdf").write_bytes(b"%PDF-1.4\n1 0 obj\n<< /Info 9 0 R")
        said = [asked(broken), asked(folder / "broken.pdf")]
        self.check("a broken one: said, and no traceback", said[0][1] == 1 and "can't be read" in said[0][0] and said[1][1] == 0, said)


def png_bytes_of(config, key: str) -> bytes:
    with this_thread_output_to(None):
        return png_bytes(build_chart(next(chart for chart in CHARTS if chart.key == key), resolve_start(config)))


def check_saved_files(check) -> None:
    """The saved files' settings, each at its least and its most, or each of its words, on a chart; what a file says, on one with sources to name."""
    wide = SavedCheck(check, [PINNED_END, "--nations:us", "--debt", "--gdp", "--yield", "-s:2005"], "us")
    print("-- pictures")
    wide.pictures()
    print("-- a watermark seen")
    wide.seen()
    print("-- a watermark hidden")
    wide.hidden()
    print("-- an upright chart's page")
    upright = SavedCheck(check, [PINNED_END, "--nations:us", "--yield", "-s:2015", "--dimensions:900x1200"], "us")
    upright.pages(upright.file(".pdf"))
    print("-- what a file says about itself")
    named = SavedCheck(check, [PINNED_END, *CASES["in_rates"], "-s:2018"], "in")
    named.properties()
    print("-- the same from the command line")
    upright.from_the_line()
    for each in (wide, upright, named):
        check(f"no folder, computer's name or user's in any of {each.made} files", each.made and not each.leaks, each.leaks)
    source = Path(__file__).read_text(encoding="utf-8").replace("file-{name}=", "file-program= file-sources= file-line= file-link=")
    tried = {name for name in settings.SAVED_FILES if f"{name}=" in source}
    check("each of the saved files' settings is tried here", tried == settings.SAVED_FILES, settings.SAVED_FILES - tried)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--cases", help=f"comma-separated regression cases (default: {','.join(DEFAULT_CASES)})")
    parser.add_argument("--cache", type=Path, help="download cache folder (default out/download_cache, or out/synthetic_cache)")
    parser.add_argument(
        "--synthetic", action="store_true", help="made-up data in each source's format, no network (tools/synthetic_sources.py)"
    )
    parser.add_argument("--only-files", action="store_true", help="the saved files' settings alone (batch 55)")
    parser.add_argument("--no-files", action="store_true", help="all but them")
    args = parser.parse_args(argv)
    cases = () if args.only_files else tuple(args.cases.split(",")) if args.cases else DEFAULT_CASES
    unknown = [name for name in cases if name not in CASES]
    if unknown:
        parser.error(f"unknown case: {', '.join(unknown)}")
    if args.synthetic:
        print("[export] SYNTHETIC data (tools/synthetic_sources.py): proves code paths, not the data")
        synthetic_sources.install_synthetic_cache(http, (args.cache or ROOT / "out" / "synthetic_cache").resolve())
    else:
        install_disk_cache(http, (args.cache or ROOT / "out" / "download_cache").resolve())

    results: list[bool] = []

    def check(label: str, condition: bool, detail: object = "") -> None:
        results.append(bool(condition))
        shown = f"  [{detail}]" if not condition and detail != "" else ""
        print(f"{'ok  ' if condition else 'FAIL'} {label}{shown}", flush=True)

    if not args.cases and not args.only_files:
        print("-- a yield's last month, and its days after it")
        check_month_held(check)
    for name in cases:
        print(f"-- {name}: {' '.join(CASES[name]) or '(the defaults)'}")
        for key, figure, config in _drawn([PINNED_END, *CASES[name]]):
            check_chart(check, f"{name} {key}", figure, config, key)
    if not args.cases and not args.no_files:
        check_saved_files(check)
    for name in SAVE_CASES if not args.cases and not args.only_files else ():
        print(f"-- --save on {name}: {' '.join(CASES[name]) or '(the defaults)'}")
        check_save(check, name)
    if not args.cases and not args.only_files:
        print("-- the comparison's amounts under its own -r, -p and --constant")
        for name in COMPARED_UNITS:
            check_compared_units(check, name)
        for name in ("u_own_lv", "own_left_out"):
            check_own_revenue_units(check, name)
        print("-- the Reserve Bank of India, China's Ministry of Finance and Banco de México acknowledged where their figures are, and not elsewhere (decisions 264, 271 and 272, batch 14.3)")
        check_acknowledged(check)
        print("-- the version in the saved data")
        check_version_saved(check)
        check_version_alone(check)
    print(f"[export] {sum(results)} of {len(results)} checks passed")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
