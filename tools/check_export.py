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
equal, byte for byte, to the regression set's (``tools/verify_charts.run``),
and an XLSX read back with openpyxl, a sheet per chart named as its tab, the
dates as dates, each value the chart's; the XLSX saved again by a run of its
own written as ``rates_1.xlsx``, the first kept (batch 33).

The version (batch 37.2): each chart's second row its subtitle, then
"; v7.9, build: 1a2b3c4", or the subtitle alone under --no-ver, nothing else
in the file changed; ``--ver`` alone writes nothing, with ``--save`` it saves.

Usage (from the project root)::

    python tools/check_export.py                    # the cases below
    python tools/check_export.py --cases default,c_p
    python tools/check_export.py --synthetic        # made-up data, no network

Exit code 1 on any FAIL.
"""

from __future__ import annotations

import argparse
import contextlib
import csv
import io
import math
import shutil
import sys
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]

import verify_charts  # noqa: E402  (first: it sets the Agg backend before pyplot is imported)
import matplotlib.dates as mdates  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import synthetic_sources  # noqa: E402
from regress_charts import CASES, PINNED_END, install_disk_cache  # noqa: E402

from ratesplot import cli, export, http  # noqa: E402
from ratesplot.compare import CHART, CHARTS, build_chart  # noqa: E402
from ratesplot.config import COMPARE_KEY, COMPARE_TAB_TITLE, POPULATION_LABEL, PRICE_INDEX_ADJUSTED_LABEL, PRICE_INDEX_BASES, PRICE_INDEX_LABEL, nation_by_key  # noqa: E402
from ratesplot.console import this_thread_output_to  # noqa: E402
from ratesplot.plotting import resolve_start  # noqa: E402
from ratesplot.version import version_text  # noqa: E402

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
    # Batch 23: the balance of payments' pair, beside debt and GDP, with end labels; the UK's in U.S. dollars.
    "u_pay_mix", "uk_pay_master",
    # Germany's, a sum each month, in U.S. dollars beside the U.S.'s, fitted.
    "de_pay_master_reg",
    # Its TTM changes, the balance a third curve (54.46).
    "ttm_pay",
    "in_rates",  # the Reserve Bank of India's figures, acknowledged in the second row (decision 264)
    "cn_rates",  # China's Ministry of Finance's and the others', the same (decisions 271 and 272)
    "mx_rates",  # Banco de México's and the World Bank's, the same (batch 14.3)
    "cmp_cpi_nl",  # the price indexes compared, rebased where the Netherlands' begins, after Start
)
# The comparison chart under its own -r, -p and --constant (batch 51.2), and the unit its amounts are exported in.
COMPARED_UNITS = {
    "cmp_debt_own_r_reg": "% of TTM GDP",
    "cmp_gdp_eur_own_pc": "€ per person",
    "cmp_cur_own_pc_con": "US$ per person at 2026-09 prices",
    "cmp_debt_pc_own_total": "US$",  # the nations' charts per person, the comparison not
}
# --save is run from the command line on these: two nations, four with their own levels, then two and the comparison chart.
SAVE_CASES = ("default", "nat_levels", "cmp_cpi_nl")
OUT = ROOT / "out" / "check_export"
DIGITS = 15  # the significant digits a CSV's numbers are written to (export._text)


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
    subtitle += {  # their cases here hold the figures (decisions 264, 271 and 272)
        "in": "; with figures of the Reserve Bank of India, as it published them",
        "cn": "; with figures of China's Ministry of Finance, the World Bank, China's National Bureau of Statistics and the IMF",
        "mx": "; with figures of Banco de México (www.banxico.org.mx) and the World Bank",
    }.get(key, "")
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
    same = [path.exists() and path.read_bytes() == chart.read_bytes() for path, chart in zip(saved, regression)]
    check(f"{name}: each PNG the regression set's, byte for byte", len(saved) == len(regression) and all(same), same)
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
    check("the images unchanged by --no-ver", all((folder / f"with_{code}.png").read_bytes() == (folder / f"plain_{code}.png").read_bytes() for code in ("ca", "us")))
    said = saved("ver.csv", "--ver")
    check("--ver with --save: the version printed first, as --save does, and the files saved",
          said.startswith(f"RatesPlot {version_text()}\n") and (folder / "ver_ca.csv").read_bytes() == (folder / "with_ca.csv").read_bytes(), said[:200])
    before = sorted(path.name for path in folder.iterdir())
    printed = io.StringIO()
    with contextlib.redirect_stdout(printed):
        cli.main(["--ver"])
    check("--ver alone: the version printed, nothing else, nothing written",
          printed.getvalue() == f"RatesPlot {version_text()}\n" and sorted(path.name for path in folder.iterdir()) == before, printed.getvalue())


def check_compared_units(check, name: str) -> None:
    """The comparison chart of case ``name`` alone, its amounts' unit the one its own -r, -p and --constant give (``COMPARED_UNITS``)."""
    with this_thread_output_to(None):
        config = resolve_start(cli.parse_args(["--no-gui", PINNED_END, *CASES[name]]))
        figure = build_chart(CHART, config)
    data = export.chart_data(figure, config.for_nation(COMPARE_KEY), COMPARE_KEY)
    check(f"{name}: each of its {len(data.names)} curves in {COMPARED_UNITS[name]!r}", set(data.units) == {COMPARED_UNITS[name]}, data.units)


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
    # The peso's rate before FRED's first day is Banco de México's too, on any nation's chart.
    for start, wanted in (("1980", banxico), ("2000", "")):
        found = export._acknowledged([("MXN per USD", amounts), ("CAD per USD", amounts)], cli.parse_args(["--no-gui", "--na:us,mx", "--fx", f"-s:{start}"]), "us")
        check(f"us: the peso's rate from {start}: {'acknowledged' if wanted else 'nothing to say'}", found == wanted, found)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--cases", help=f"comma-separated regression cases (default: {','.join(DEFAULT_CASES)})")
    parser.add_argument("--cache", type=Path, help="download cache folder (default out/download_cache, or out/synthetic_cache)")
    parser.add_argument(
        "--synthetic", action="store_true", help="made-up data in each source's format, no network (tools/synthetic_sources.py)"
    )
    args = parser.parse_args(argv)
    cases = tuple(args.cases.split(",")) if args.cases else DEFAULT_CASES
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

    for name in cases:
        print(f"-- {name}: {' '.join(CASES[name]) or '(the defaults)'}")
        for key, figure, config in _drawn([PINNED_END, *CASES[name]]):
            check_chart(check, f"{name} {key}", figure, config, key)
    for name in SAVE_CASES if not args.cases else ():
        print(f"-- --save on {name}: {' '.join(CASES[name]) or '(the defaults)'}")
        check_save(check, name)
    if not args.cases:
        print("-- the comparison's amounts under its own -r, -p and --constant")
        for name in COMPARED_UNITS:
            check_compared_units(check, name)
        print("-- the Reserve Bank of India, China's Ministry of Finance and Banco de México acknowledged where their figures are, and not elsewhere (decisions 264, 271 and 272, batch 14.3)")
        check_acknowledged(check)
        print("-- the version in the saved data")
        check_version_saved(check)
    print(f"[export] {sum(results)} of {len(results)} checks passed")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
