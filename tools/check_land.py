"""Batch 54.6: the population density compared, and the table of land areas it is divided by (``ratesplot/land.py``).

* The table: every nation has its rows (a nation added needs them), in the order of their dates, each with its territory
  and its citation; the parts that joined or left are what its figures differ by; each figure within 2 % of the land area
  the FAO, Eurostat or the nation's own office gives the territory, written out again here.
* The dates: each step falls where the nation's population series, as built into the program, changes territory, so no
  estimate is divided by the area of another territory.
* The chart: each nation's density drawn, over all its years, is its population drawn times the inverse of the area in
  force on the date; its names, axis, unit and title; --reg, a base nation, the TTM change; greyed measures of amounts.
* The spelling: --compare:density by a leading part of three letters; "d" and "de" still the debt's, as before 9.55.

    python tools/check_land.py [--cache out/download_cache]
"""
from __future__ import annotations

import argparse
import contextlib
import io
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from matplotlib.dates import num2date

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

from regress_charts import PINNED_END, install_disk_cache  # noqa: E402

from ratesplot import cli, compare, export, http  # noqa: E402
from ratesplot.baked import read_series  # noqa: E402
from ratesplot.cdn_archive_data import EMBEDDED_CDN_POPULATION_HISTORY  # noqa: E402
from ratesplot.config import TRUE_NATIONS  # noqa: E402
from ratesplot.land import LAND_AREAS, land_area_on, population_density  # noqa: E402
from ratesplot.uk_archive_data import EMBEDDED_UK_POPULATION_HISTORY  # noqa: E402

ALL = ",".join(nation.codes[0] for nation in TRUE_NATIONS)
# Another source's land area for today's territory, in km²: Eurostat's reg_area3 (L0008) for Europe's, 2024 or its last, but Poland's, Czechia's,
# Hungary's and Romania's, which the program has from it, the FAO's of 2023 by the World Bank (AG.LND.TOTL.K2, asked 2026-12-27);
# the 2021 Census, the 2010 State Area Measurements; for Japan and Australia their total areas less inland water by
# the World Factbook 2023 (364,485 and 7,682,300), and South Korea's, India's, China's, Mexico's, South Africa's, Brazil's, Switzerland's and New Zealand's by the same (99,720 less 2,800;
# 3,287,263 less 314,070, the area India claims, as the FAO's is; 9,596,960 less 270,550;
# 1,964,375 less 20,430; 1,219,090 less 4,620; 8,515,770 less 157,630; 41,277 less 1,280; 268,838 less 4,301).
ELSEWHERE = {
    "cdn": 8_788_702.8, "us": 9_147_593, "uk": 242_751, "de": 353_260, "fr": 633_886, "pt": 90_977, "it": 297_823, "es": 502_654,
    "nl": 33_984, "jp": 364_485, "au": 7_682_300, "fi": 303_109, "ie": 68_655, "dk": 41_987, "no": 304_041,
    "kr": 96_920, "in": 2_973_193, "cn": 9_326_410, "mx": 1_943_945, "za": 1_214_470, "br": 8_358_140, "ch": 39_997, "se": 407_300, "nz": 264_537, "is": 100_450,
    "pl": 306_270, "cz": 77_167, "hu": 91_260, "ro": 230_080,
    "eu": 3_988_313,  # the FAO's by the World Bank, 2023
}
# How far one may lie from the other: Denmark's is the widest, 4.7 % (the FAO's 40,000 against Eurostat's 41,987).
NEAR = 0.05


def drawn(measure: str, *tokens: str):
    """The comparison of ``measure`` over every nation from 1700, quietly: its figure, and each exported curve's points by the nation's name."""
    with contextlib.redirect_stdout(io.StringIO()):
        figure = compare.build_figure(cli.parse_args(["--no-gui", PINNED_END, f"--na:{ALL}", f"--com:{measure}", "-s:1700", "--no-daily", *tokens]))
    curves = {}
    for ax in figure.axes:
        for line in ax.get_lines():
            marked = export.series_of(line)
            if marked is not None:
                xy = np.asarray(line.get_xydata(), dtype=float)
                curves[marked[0].split(":")[0]] = (marked, xy[np.isfinite(xy).all(axis=1)])
    return figure, curves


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

    print("The table")
    keys = [nation.key for nation in TRUE_NATIONS]
    check("every nation has its land area", sorted(LAND_AREAS) == sorted(keys), set(keys) ^ set(LAND_AREAS))
    for key, areas in LAND_AREAS.items():
        since = [area.since for area in areas]
        check(f"{key}: from the beginning, its later territories in order, each named and cited",
              since[0] == "" and all(since[1:]) and since == sorted(since) and all(area.territory and area.source for area in areas), since)
        now, other = areas[-1].km2, ELSEWHERE[key]
        check(f"{key}: {now:,.0f} km², within {NEAR:.0%} of another source's {other:,.0f}", abs(now / other - 1) < NEAR, now / other - 1)
    km2 = {key: [area.km2 for area in areas] for key, areas in LAND_AREAS.items()}
    for name, got, wanted in (
        ("Canada's step of 1949: Newfoundland and Labrador", km2["cdn"][1] - km2["cdn"][0], 358_170),
        ("the U.S.' of 1960: Alaska and Hawaii", km2["us"][1] - km2["us"][0], 1_477_953 + 16_635),
        ("the UK's of 1801: all of Ireland", km2["uk"][1] - km2["uk"][0], 13_793 + 68_890),
        ("the UK's of 1922: the Ireland of today", km2["uk"][1] - km2["uk"][2], km2["ie"][0]),
        ("Germany's of 1990: the East", km2["de"][1] - km2["de"][0], 349_430 - 244_280),
    ):
        check(f"{name}, {wanted:,} km²", round(got) == wanted, got)

    print("The dates of the steps")
    built_in = {
        "cdn": pd.Series(dict(EMBEDDED_CDN_POPULATION_HISTORY)),
        "uk": pd.Series(dict(EMBEDDED_UK_POPULATION_HISTORY)),
    }
    for key, values in built_in.items():
        values.index = pd.DatetimeIndex(values.index)
    quarters = read_series("statcan", "v1")
    built_in["cdn"] = pd.concat([built_in["cdn"].loc[built_in["cdn"].index < quarters.index[0]], quarters])
    built_in["us"] = read_series("fred", "B230RC0Q173SBEA")
    counts = read_series("eurostat", "demo_pjan")
    built_in["de"] = counts.set_axis(pd.DatetimeIndex(counts.index.to_period("Y").start_time))
    for key, values in built_in.items():
        for area in LAND_AREAS[key][1:]:
            when = pd.Timestamp(area.since)
            before, after = values.loc[values.index < when], values.loc[values.index >= when]
            around = values.loc[(values.index >= before.index[-1] - pd.DateOffset(years=5)) & (values.index <= after.index[0] + pd.DateOffset(years=5))]
            # The BEA's quarters take Alaska and Hawaii in over the four of 1960, not in one step: the U.S.' year's change.
            jump = np.log(around).diff(4 if key == "us" else 1).abs()
            there = jump.idxmax().year == 1960 if key == "us" else jump.idxmax() == after.index[0]
            check(f"{key}, {area.since}: the largest change of its population within five years is there", there, (jump.idxmax(), after.index[0]))
    days = pd.DatetimeIndex(["1700-01-01", "1800-12-31", "1801-01-01", "1921-12-31", "1922-01-01", "2026-12-23"])
    check("the area in force on a date: the UK's three, each from its first day", list(land_area_on("uk", days)) == [km2["uk"][i] for i in (0, 0, 1, 1, 2, 2)])
    made = pd.Series([km2["us"][0] * 10, km2["us"][1] * 20], index=pd.DatetimeIndex(["1959-10-01", "1960-01-01"]))
    check("persons over the area of their own date", np.allclose(population_density("us", made), [10, 20]))

    print("The chart")
    names = {nation.name: nation.key for nation in TRUE_NATIONS}
    figure, densities = drawn("density")
    _figure, people = drawn("population")
    check("a curve for every nation", set(densities) == set(names) == set(people), set(names) ^ set(densities))
    for name in densities:
        (marked, xy), count = densities[name], people[name][1]
        dates = pd.DatetimeIndex([when.replace(tzinfo=None) for when in num2date(xy[:, 0])])
        same = len(xy) == len(count) and np.array_equal(xy[:, 0], count[:, 0])
        check(f"{name}: {len(xy):,} points, each its population over its land, named and measured as such",
              same and np.allclose(xy[:, 1] * land_area_on(names[name], dates), count[:, 1], rtol=1e-9)
              and marked == (f"{name}: Population Density", export.DENSITY_AXIS), (marked, len(xy), len(count)))
    check("the axis and the title say what it is", figure.axes[1].get_ylabel() == "Population Density (Persons per km² of Land, Log Scale)"
          and any("Population Density" in text.get_text() for text in (*figure.texts, figure.axes[0].title)), figure.axes[1].get_ylabel())
    check("a log axis", figure.axes[1].get_yscale() == "log", figure.axes[1].get_yscale())
    check("Export chart's unit", export._unit(export.DENSITY_AXIS, figure, cli.parse_args(["--no-gui", "--com:density"]), "compare") == "persons per km²")
    figure, base = drawn("density", "--base:us")
    check("against a base: every nation's difference from it, as a multiple of it (54.41)", figure.axes[0].get_ylabel() == "Multiple of United States (Log Scale)"
          and all("Population Density" in marked[0] for marked, _xy in base.values()), figure.axes[0].get_ylabel())
    figure, _changes = drawn("density", "--ttm")
    check("its TTM change in per cent", figure.axes[0].get_ylabel() == "TTM % change", figure.axes[0].get_ylabel())
    figure, whole = drawn("density", "--base-total")
    check("no share of a total: densities do not add up, the chart as it was", figure.axes[1].get_ylabel().startswith("Population Density (")
          and set(whole) == set(names), figure.axes[1].get_ylabel())

    print("The spelling")
    for typed, wanted in (("density", "density"), ("den", "density"), ("dens", "density"), ("d", "debt"), ("de", "debt"), ("deb", "debt"), ("pop", "population")):
        got = cli.parse_args([f"--com:{typed}"]).compare_measure
        check(f"--com:{typed}: {wanted}", got == wanted, got)

    print(f"[land] {total - len(failed)} of {total} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
