#!/usr/bin/env python3
"""Check the four metals (platinum and palladium 56.2 (c)), the energy prices and the monthly ones (56.2) without a network (54.13 and 54.14, 10.0): their sources' answers read, joined and stood in for, and the rules of their charts.

The downloads are stood in for; the baked files are the package's own. What a
drawing shows is checked by the regression set's ``metals`` cases, the
window's and the page's groups of that name; what the sources answer today, by
``tools/check_sources.py``.

Usage (from the project root)::

    python tools/check_metals.py
"""

from __future__ import annotations

import contextlib
import hashlib
import io
import re
import sys
from dataclasses import replace
from pathlib import Path
from unittest import mock

import matplotlib.dates as mdates
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ratesplot import alberta_data, axes, commodities, compare, equities, export, fx, metal_quotes, metals, options, plotting, redraw, us_data  # noqa: E402
from ratesplot.baked import chart_ending  # noqa: E402
from ratesplot.baked import read_series as baked_series  # noqa: E402
from ratesplot.level_groups import level_groups  # noqa: E402
from ratesplot.config import HHG, FX_COLOURS, METAL_CODES, NATIONS, TRUE_NATIONS, PlotConfig, nation_by_key, rate_label  # noqa: E402
from ratesplot.prices import currency_prices  # noqa: E402
import check_sources  # noqa: E402 - beside this file

RESULTS: list[bool] = []
DAY = pd.Timestamp


def check(label: str, condition: bool, detail: object = "") -> None:
    RESULTS.append(bool(condition))
    print(f"{'ok  ' if condition else 'FAIL'} {label}" + (f"  [{detail}]" if not condition or detail != "" else ""))


def raised(call) -> str:
    """The message of the ValueError ``call`` raises, "" for none."""
    try:
        call()
    except ValueError as exc:
        return str(exc)
    return ""


def silently(call):
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        result = call()
    return result, said.getvalue()


def rows(metal: str, prices: dict[str, float]) -> list[dict]:
    return [{"date": day, "base": metal, "quote": "USD", "rate": price} for day, price in prices.items()]


def check_readers() -> None:
    print("-- the sources' answers")
    read = metals.parse_frankfurter(rows("XAU", {"2026-12-18": 3600.0, "2026-12-19": 3600.0, "2026-12-20": 3600.5, "2026-12-21": 3610.0}), "XAU")
    check("Frankfurter: its weekend days left out", list(read.index) == [DAY("2026-12-18"), DAY("2026-12-21")], list(read.index))
    dated = metals._as_dated(read)
    check("each value moved to the business day before, Monday's to Friday", list(dated.index) == [DAY("2026-12-17"), DAY("2026-12-18")], list(dated.index))
    check("another metal's answer refused", "expected" in raised(lambda: metals.parse_frankfurter(rows("XAG", {"2026-12-18": 40.0}), "XAU")))
    check("an empty answer refused", bool(raised(lambda: metals.parse_frankfurter([], "XAU"))))
    address = "https://thedocs.worldbank.org/en/doc/abc-0050012027/related/CMO-Historical-Data-Monthly.xlsx"
    check("the World Bank's workbook found on its page, whatever its edition", metals.world_bank_file_address(f'<a href="{address}">Monthly</a>') == address)
    check("a page without it refused", bool(raised(lambda: metals.world_bank_file_address("<html></html>"))))


def check_history() -> None:
    print("-- the price on every date, from the baked files")
    failing = mock.patch.object(metals, "metals_get", side_effect=ConnectionError("down"))
    with failing:
        prices, _said = silently(lambda: {metal: metals.prices(metal) for metal in METAL_CODES})
    for metal, values in prices.items():
        check(f"{metal}: in order, each date once, every price above 0", values.index.is_monotonic_increasing and values.index.is_unique and (values > 0).all())
    # Known prices: the London fixings of the 1980 peak and of 2011's, the laws, the World Bank's and the Survey's averages.
    for metal, day, known, within in (
        ("XAU", "1800-01-01", 19.39, 0.01), ("XAU", "1900-01-01", 20.67, 0.01), ("XAU", "1950-01-01", 35.0, 0.0),
        ("XAU", "1980-01-21", 850.0, 0.0), ("XAU", "2011-09-05", 1895.0, 0.01), ("XAU", "1864-07-15", 51.85, 0.01),
        ("XAG", "1800-01-01", 1.2929, 0.0001), ("XAG", "1935-06-01", 0.6407, 0.001), ("XAG", "1980-01-15", 38.9, 0.5),
    ):
        found = float(prices[metal].asof(DAY(day)))
        check(f"{metal} on {day}: {known}", abs(found - known) <= within, round(found, 4))
    gold = prices["XAU"]
    for before, after, most in (("1959-12-31", "1960-01-01", 0.01), ("1978-12-01", "1979-01-02", 0.10), ("2017-05-26", "2017-05-29", 0.01), ("1878-12-31", "1879-01-01", 0.01)):
        step = abs(float(gold.asof(DAY(after)) / gold.asof(DAY(before))) - 1)
        check(f"gold's sources meet at {after} within {most:.0%}", step <= most, f"{step:.2%}")
    ended = metals._joined([gold.loc[:"2020-01-31"]])
    with failing, mock.patch.object(metals, "_daily", return_value=ended.loc["2017-05-29":]):
        stopped, _said = silently(lambda: metals.prices("XAU"))
    check("a daily source that stops: the World Bank's months after it", stopped.index[-1] >= DAY("2026-09-01") and stopped.loc["2020-02-01":].index.day.max() == 1,
          stopped.index[-1])


def check_stand_ins() -> None:
    print("-- a source down")
    last = metals.read_series(metals.FRANKFURTER_BAKED_SOURCE, "XAU").index[-1]

    def answered(url: str, _params=None, **_kwargs):
        if "frankfurter" in url:
            raise ConnectionError("down")
        days = [f"{day:%Y-%m-%d}" for day in pd.bdate_range(last - pd.Timedelta(days=10), last + pd.Timedelta(days=8))]
        body = [{"data": day, "cena": 400.0} for day in days] if "cenyzlota" in url else {"rates": [{"effectiveDate": day, "mid": 4.0} for day in days]}
        return mock.Mock(json=lambda: body)

    with mock.patch.object(metals, "metals_get", side_effect=answered), mock.patch.object(metals, "warn_once", side_effect=print):
        gold, said = silently(lambda: metals.prices("XAU"))
        silver, _said = silently(lambda: metals.prices("XAG"))
    check("Frankfurter down: gold's last days from Poland's central bank, in dollars an ounce, and said", abs(gold.iloc[-1] - 400.0 * 31.1034768 / 4.0) < 1e-6
          and "Poland's central bank" in said, (round(float(gold.iloc[-1]), 2), said.strip()[:120]))
    baked = metals.read_series(metals.FRANKFURTER_BAKED_SOURCE, "XAG")
    check("both of silver's down: its line to the bake's last day", silver.index[-1] == baked.index[-1] - pd.offsets.BDay(1), silver.index[-1])


def check_quotes() -> None:
    print("-- the prices of the moment")
    when = "2026-12-23T17:07:00.000-0500"
    cnbc = {"FormattedQuoteResult": {"FormattedQuote": [{"symbol": "XAU=", "last": "3,620.81", "last_time": when}, {"symbol": "XAG=", "last": "42.32", "last_time": when},
                                                          {"symbol": "XPT=", "last": "1,364.45", "last_time": when}, {"symbol": "XPD=", "last": "928.84", "last_time": when}]}}
    second = {"XAU": 3625.79, "XAG": 42.10, "XPT": 1384.65, "XPD": 923.75}
    asked: list[str] = []

    def feed(first):
        def get(url: str, _params=None, **_kwargs):
            asked.append(url)
            if "cnbc" in url:
                if first is None:
                    raise ConnectionError("down")
                return mock.Mock(json=lambda: first)
            metal = url.rsplit("/", 1)[1]
            return mock.Mock(json=lambda: {"symbol": metal, "currency": "USD", "price": second[metal], "updatedAt": "2026-12-23T22:14:09Z"})
        return get

    def quotes(first) -> tuple[dict, list[str]]:
        asked.clear()
        with mock.patch.object(metal_quotes, "latest_get", side_effect=feed(first)):
            return silently(lambda: metal_quotes.quotes_of_the_moment(METAL_CODES))[0], list(asked)

    found, urls = quotes(cnbc)
    check("CNBC's, one request for the four, a comma in the price read", {metal: quote.price for metal, quote in found.items()} == {"XAU": 3620.81, "XAG": 42.32, "XPT": 1364.45, "XPD": 928.84} and len(urls) == 1, urls)
    check("drawn on Toronto's day", found["XAU"].day == DAY("2026-12-23"))
    found, urls = quotes(None)
    check("CNBC down: gold-api.com's", {metal: (quote.price, quote.source) for metal, quote in found.items()} == {metal: (price, "gold-api.com") for metal, price in second.items()}, urls)
    found, _urls = quotes({"FormattedQuoteResult": {"FormattedQuote": cnbc["FormattedQuoteResult"]["FormattedQuote"][0]}})
    check("CNBC without silver: silver's from gold-api.com, gold's CNBC's", (found["XAU"].source, found["XAG"].source) == ("CNBC", "gold-api.com"))
    with mock.patch.object(metals, "metals_get", side_effect=ConnectionError("down")):
        last = silently(lambda: metals.prices("XAU"))[0]
        moment = pd.Timestamp("2026-12-30 12:00", tz="America/Toronto")
        near = metal_quotes.MetalQuote(float(last.iloc[-1]) * 1.01, moment, "CNBC")
        far = metal_quotes.MetalQuote(float(last.iloc[-1]) * 10, moment, "CNBC")
        old = metal_quotes.MetalQuote(1.0, pd.Timestamp("2020-01-02 12:00", tz="America/Toronto"), "CNBC")
        with_near, with_far, with_old = (silently(lambda quote=quote: metals.prices("XAU", quote=quote)) for quote in (near, far, old))
        cut = silently(lambda: metals.prices("XAU", until=DAY("2026-12-29"), quote=near))[0]
    check("a quote after the last daily price drawn on its day", with_near[0].index[-1] == DAY("2026-12-30") and len(with_near[0]) == len(last) + 1)
    check("one ten times it left out, and said", len(with_far[0]) == len(last) and "far from the last daily one" in with_far[1], with_far[1].strip())
    check("one before it, or after the chart's End, left out", len(with_old[0]) == len(last) and cut.index[-1] <= DAY("2026-12-29"))


def check_rates() -> None:
    print("-- a metal as a currency")
    day = DAY("2011-09-05")
    with mock.patch.object(metals, "metals_get", side_effect=ConnectionError("down")):
        rate = silently(lambda: fx.rate("USD", "XAU", day))[0]
        ratio = silently(lambda: fx.units_per_unit("XAG", "XAU", until=day))[0]
        gold, silver = (silently(lambda metal=metal: metals.prices(metal))[0] for metal in ("XAU", "XAG"))
    check("a dollar in ounces: the price's inverse, its source named", rate is not None and abs(1 / rate.value - float(gold.asof(day))) < 1e-9 and "Bank of England" in rate.source, rate)
    check("silver per ounce of gold: the two prices' ratio", abs(float(ratio.iloc[-1]) - float(gold.asof(day) / silver.asof(day))) < 1e-9, float(ratio.iloc[-1]))
    check("its names", [rate_label("CAD", "XAU"), rate_label("XAG", "XAU"), rate_label("CAD", "USD")] == ["CAD per oz Gold", "oz Silver per oz Gold", "CAD per USD"])
    check("an amount in ounces: the unit after it, a loss's sign first", [axes.format_currency(1.07e10, "oz"), axes.format_currency(-5e6, "oz")] == ["10.7B oz", "-5M oz"])


def config(line: str) -> PlotConfig:
    from ratesplot.cli import sort_tokens

    payloads, flags, unmatched, misspelled = sort_tokens(line.split())
    assert not unmatched and not misspelled, (unmatched, misspelled)
    return options.config_from_choices(payloads, flags)


def check_rules() -> None:
    print("-- when each is drawn, converted and a base")
    check("the commodities after the nations, the four metals first", [nation.key for nation in NATIONS if nation.commodity] == ["xau", "xag", "xpt", "xpd", "cpr", "alu", "nkl", "znc", "led", "tin", "iro", "wti", "brt", "wcs", "gsl", "dsl", "hhg", "aec", "eug", "lng", "coa", "wht", "ric", "soy", "maz", "cof", "coc", "sug", "ctn", "bee"] and NATIONS[: len(TRUE_NATIONS)] == TRUE_NATIONS)
    drawn = {line: [nation.key for nation in config(line).nations_drawn] for line in (
        "--na:ca,xau --fx", "--na:ca,xau --debt", "--na:gold --fx", "--na:silver --debt")}
    check("drawn with --fx or without (56.1), alone too", list(drawn.values()) == [["cdn", "xau"], ["cdn", "xau"], ["xau"], ["xag"]], drawn)
    compared = {line: config(line) for line in ("--na:ca,us,xau --treat --com:fx", "--na:ca,us,xau --treat --com:fx --fx", "--na:ca,us,xau --com:debt", "--na:ca,us,xau --com:fx --no-com")}
    check("among the exchange rates compared, with --fx or without (54.38)",
          [list(compare._fx_currencies(each, "USD")) for each in list(compared.values())[:2]] == [["CAD", "XAU"]] * 2)
    check("its price of the moment asked for wherever its box is ticked", [bool(each.quoted_columns("xau")) for each in compared.values()] == [True] * 4)
    alone = "--no-yield --policy --na:ca"
    check("so an automatic refresh brings something new to it", config(alone + ",xau").refresh_brings_nothing is None and config(alone).refresh_brings_nothing is not None,
          (config(alone + ",xau").refresh_brings_nothing, config(alone).refresh_brings_nothing))
    check("one nation and a metal compared: a master currency named acts", config("--na:us,xau --com:fx --master:USD").master_in_effect == "USD")
    # 56.1: "Also treat as currency", and the commodities by name.
    lines = "--na:ca,us,xau,xag", "--na:ca,us,xau,xag --fx --com:fx", "--comm:gold,silver", "--na:ca,us,xau,xag --master:USD", "--na:ca,us,xau,xag --com:fx --base:gold"
    rates = {line: [(each.fx_reference("xau")[1], tuple(compare._fx_currencies(each, compare.compared_fx_reference(each)))) for each in (config(line + " --treat"), config(line))] for line in lines}
    check("off by default (11.3), as --no-treat says", not PlotConfig().commodities_as_currencies and all(config(line) == config(line + " --no-treat") for line in lines))
    check("without --treat: off the other metal's chart and off the rates compared, and off nothing else", rates == {
        lines[0]: [(("CAD", "USD", "XAG"), ("CAD", "XAU", "XAG")), (("CAD", "USD"), ("CAD",))], lines[1]: [(("CAD", "USD", "XAG"), ("CAD", "XAU", "XAG")), (("CAD", "USD"), ("CAD",))],
        lines[2]: [(("XAG",), ("XAU", "XAG")), (("USD",), ())], lines[3]: [(("USD",), ("CAD", "XAU", "XAG")), (("USD",), ("CAD",))],
        lines[4]: [(("CAD", "USD", "XAG"), ("CAD", "USD", "XAG")), (("CAD", "USD"), ("CAD", "USD"))]}, rates)
    check("gold still a master, of the amounts and of the rates compared", config("--na:ca,us,xau --debt --master:gold --no-treat").master_in_effect == "XAU"
          and compare.compared_fx_reference(config("--na:ca,xau --com:fx --master:gold --no-treat")) == "XAU")
    check("--commodities as --nations names them", all(config(one) == config(other) for one, other in (
        ("--comm:gold,silver", "--na:xag,xau"), ("--na:ca --commodities:xau", "--na:ca,gold"), ("--C --comm:silver --fx", "--na:ca,xag --fx"))))
    from ratesplot.cli import sort_tokens
    refused = {line: sort_tokens([line])[3] for line in ("--comm:barley", "--comm:ca", "--comm:", "--gold", "--commodities")}
    check("a wrong one refused in words", refused["--comm:barley"] == ["--commodities:barley: barley is not one of the commodities (gold, silver, platinum, palladium, copper, aluminium, nickel, zinc, lead, tin, ironore, wti, brent, wcs, gasoline, diesel, henryhub, aeco, europegas, japanlng, coal, wheat, rice, soybeans, maize, coffee, cocoa, sugar, cotton, beef)"]
          and "--nations:ca" in refused["--comm:ca"][0] and "--commodities:gold" in refused["--gold"][0] and all(refused.values()), refused)
    check("the exchange rates drawn or not, gold's chart made from the same", redraw.basis(config("--na:ca,xau"), "xau") == redraw.basis(config("--na:ca,xau --fx"), "xau"))
    both = [config("--na:ca,us,xau,xag --com:debt" + treated) for treated in (" --treat", "")]
    check("and “Also treat as currency” draws again the metals' charts alone, with debt compared", [key for key in ("cdn", "us", "xau", "xag", "compare")
          if redraw.basis(both[0], key) != redraw.basis(both[1], key)] == ["xau", "xag"])
    both = [config("--na:ca,us,xau --com:fx" + treated) for treated in (" --treat", "")]
    check("the comparison alone, with one metal and the exchange rates compared", [key for key in ("cdn", "us", "xau", "compare")
          if redraw.basis(both[0], key) != redraw.basis(both[1], key)] == ["compare"])
    quoted = {line: config(line).fx_reference("xau") for line in ("--na:ca,us,xau,xag --treat --fx", "--na:gold --fx", "--na:ca,us,xau --fx --master:USD", "--na:ca,us,xau --fx --master:gold")}
    check("gold's chart: every currency and silver; U.S. dollars alone; the master's alone; every currency as the master",
          list(quoted.values()) == [("XAU", ("CAD", "USD", "XAG")), ("XAU", ("USD",)), ("XAU", ("USD",)), ("XAU", ("CAD", "USD"))], quoted)
    check("a nation's chart without them; under gold as the master, in it", config("--na:ca,us,xau --fx").fx_reference("cdn") == ("CAD", ("USD",))
          and config("--na:ca,us,xau --fx --master:gold").fx_reference("cdn") == ("XAU", ("CAD",)))
    for line, effect in (("--na:ca,xau --debt --master:gold", "XAU"), ("--na:ca,us --debt --master:gold", None), ("--na:ca,us,xau --debt -r --master:gold", "XAU"),
                         ("--na:ca,us --debt -r --master:USD", None), ("--na:ca,us,xau --debt -r --master:USD", "USD")):  # under -r, for gold's own chart (56.1)
        check(f"{line}: the master {effect or 'not applied'}", config(line).master_in_effect == effect, config(line).master_brings_nothing)
    check("gold's own chart draws no amount and no yield", not config("--na:ca,xau --fx --debt --yield -r").for_nation("xau").has_macro_series
          and not config("--na:ca,xau --fx --yield").for_nation("xau").has_left_axis_series)
    check("a limit for every chart is the amounts', not the price's", config("--na:ca,xau --fx --debt --top:20t").for_nation("xau").macro_top is None)
    check("its own is a plain number, k or not", [config(f"--na:ca,xau --fx --xau:top:{text}").for_nation("xau").macro_top for text in ("5000", "5k", "3,500")] == [5000.0, 5000.0, 3500.0])
    for line in ("--na:ca,xau --fx --xau:max:5", "--na:ca,xau --fx --xau:top:USD5000", "--na:ca,xau --fx --xau:top:50%", "--na:ca,xau --fx --xau:top:10 --xau:bottom:20"):
        check(f"{line.split()[-1]} refused", bool(raised(lambda line=line: config(line))), raised(lambda line=line: config(line))[:100])
    base = config("--na:ca,us --com:fx --base:gold"), config("--na:ca,us --com:debt --base:gold")
    check("a base of the exchange rates compared alone", base[0].base_nation == "xau" and base[1].base_nation is None and base[1].commodity_base_idle)
    check("the names in italics on a chart, as they were for what reads it back", axes.in_italics("CAD per oz Gold (US$5)") == r"CAD per oz $\mathit{Gold}$ (US\$5)"
          and axes.as_plain(axes.in_italics("CAD per oz Gold (US$5)")) == "CAD per oz Gold (US$5)" and axes.in_italics("US$5") == "US$5")
    check("no nation's currency read as a metal's", nation_by_key("us").currency not in METAL_CODES)


def check_energy() -> None:
    print("-- the energy prices (56.2), from the baked files")
    with mock.patch.object(us_data, "fetch_fred_csv", side_effect=ConnectionError("down")):
        found = {code: silently(lambda code=code: commodities.prices(code))[0] for code in commodities.SPOT_SERIES}
        ounces, _said = silently(lambda: fx.units_per_usd_history("WTI", DAY("2020-04-22")))
        ratio, _said = silently(lambda: fx.units_per_unit("GSL", "WTI", DAY("2026-12-22")))
        out = {code: silently(lambda code=code: commodities.left_out(code, None, DAY("2026-12-22")))[0] for code in (*commodities.SPOT_SERIES, "XAU")}
        _curves, noted = silently(lambda: plotting.note_left_out(("WTI", "USD"), replace(config("--comm:wti"), start=DAY("2020-01-01"), end=DAY("2021-01-01"))))
        _curves, after = silently(lambda: plotting.note_left_out(("WTI", "USD"), replace(config("--comm:wti"), start=DAY("2020-04-21"), end=DAY("2021-01-01"))))
    check("each from its first day", [f"{values.index[0]:%Y-%m-%d}" for values in found.values()] == ["1946-01-01", "1987-05-20", "1986-06-02", "2006-06-14", "1922-01-01"])
    known = {"WTI": ("2008-07-03", 145.31), "BRT": ("2008-07-03", 143.95), "GSL": ("2022-06-03", 4.509), "DSL": ("2020-04-27", 0.602), "HHG": ("2026-01-23", 30.72)}
    check("known prices", all(float(found[code].loc[day]) == price for code, (day, price) in known.items()), {code: float(found[code].loc[day]) for code, (day, _price) in known.items()})
    check("WTI's day below zero left out, and no other of the five", all((values > 0).all() for values in found.values()) and DAY("2020-04-20") not in found["WTI"].index
          and {code: len(values) for code, values in out.items()} == {"WTI": 1, "BRT": 0, "GSL": 0, "DSL": 0, "HHG": 0, "XAU": 0}, {code: len(values) for code, values in out.items()})
    check("the log says so where the window holds the day, and not after it", "2020-04-20, -36.98 dollars, is left out" in noted and "left out" not in after, (noted, after))
    check("barrels a dollar buys, the price's inverse", abs(float(ounces.iloc[-1]) * float(found["WTI"].loc["2020-04-22"]) - 1) < 1e-12)
    check("gallons of gasoline a barrel buys", ratio.index[-1] == DAY("2026-12-22") and abs(float(ratio.iloc[-1]) - float(found["WTI"].loc["2026-12-22"]) / float(found["GSL"].loc["2026-12-22"])) < 1e-9, (ratio.index[-1], float(ratio.iloc[-1])))
    check("each in its unit", [rate_label("CAD", code) for code in found] == ["CAD per bbl WTI", "CAD per bbl Brent", "CAD per gal NYH gasoline", "CAD per gal NYH diesel", "CAD per MMBtu Henry Hub NG"])
    check("its amounts too, after the figure", [axes.format_currency(2e9, nation_by_key(key).currency_symbol) for key in ("wti", "gsl", "hhg")] == ["2B bbl", "2B gal", "2B MMBtu"])
    title = plotting.commodity_title(HHG, ["CAD", "WTI"])
    check("its title in full, names of several words in italics and back", title == "Henry Hub Natural Gas Price per MMBtu in CAD & WTI"
          and axes.in_italics(title, bold=True) == r"$\mathbfit{Henry\ Hub\ Natural\ Gas}$ Price per MMBtu in CAD & $\mathbfit{WTI}$" and axes.as_plain(axes.in_italics(title)) == title, axes.in_italics(title, bold=True))
    check("no price of the moment for one, so nothing for a refresh to bring", config("--comm:wti").quoted_columns("wti") == () and config("--comm:wti").refresh_brings_nothing is not None
          and config("--comm:wti,gold").refresh_brings_nothing is None)
    codes = [code for nation in NATIONS for code in nation.codes]
    check("no code names two", len(codes) == len(set(codes)))


def check_older_energy() -> None:
    print("-- WTI and U.S. gas before their daily spot prices (56.5), from the baked files")
    with mock.patch.object(us_data, "fetch_fred_csv", side_effect=ConnectionError("down")):
        wti, gas = (silently(lambda code=code: commodities.prices(code))[0] for code in ("WTI", "HHG"))
        dollars, _said = silently(lambda: fx.units_per_usd_history("CAD", DAY("2026-09-30")))
        oil, _said = silently(lambda: fx.units_per_unit("CAD", "WTI", DAY("2026-09-30")))
        inverse, _said = silently(lambda: fx.units_per_unit("WTI", "CAD", DAY("2026-09-30")))
        both, _said = silently(lambda: fx.units_per_unit("HHG", "WTI", DAY("2026-09-30")))
        limits = [silently(lambda day=day: fx.rate("WTI", "CAD", DAY(day)))[0] for day in ("1975-05-15", "1984-05-15")]
        notes = {(code, start): silently(lambda code=code, start=start: plotting.note_prices((code, "USD"), replace(config("--comm:wti,henryhub"), start=DAY(start), end=DAY("2000-01-01"))))[1]
                 for code, start in (("WTI", "1980-01-01"), ("WTI", "1986-01-02"), ("HHG", "1950-01-01"), ("HHG", "1980-01-01"), ("HHG", "1990-01-01"), ("HHG", "1997-01-07"))}
    check("a price a month, then a price a day, in order and none twice", all(values.index.is_monotonic_increasing and values.index.is_unique and (values > 0).all() for values in (wti, gas))
          and wti.loc[:"1983-04-03"].index.equals(pd.date_range("1946-01-01", "1983-03-01", freq="MS")) and gas.loc[:"1997-01-06"].index.equals(pd.date_range("1922-01-01", "1996-12-01", freq="MS")))
    known = {"1946-01-01": 1.17, "1979-12-01": 32.5, "1983-04-04": 29.44, "1985-12-31": 26.3, "1986-01-02": 25.56}
    check("WTI's known prices, the future's and the spot price's first days beside each other", {day: float(wti.loc[day]) for day in known} == known, {day: float(wti.loc[day]) for day in known})
    known = {"1922-01-01": 0.11 / 1.03, "1922-12-01": 0.11 / 1.03, "1923-01-01": 0.1 / 1.03, "1959-12-01": 0.13 / 1.03, "1960-01-01": 0.14 / 1.03, "1990-04-01": 1.49, "1996-12-01": 3.82, "1997-01-07": 3.82}
    check("gas's, a wellhead price over 1.03, each year's for its twelve months", all(abs(float(gas.loc[day]) - value) < 0.005 for day, value in known.items() if day > "1989") and all(abs(float(gas.loc[day]) - value) < 1e-4 for day, value in known.items() if day < "1989"), {day: float(gas.loc[day]) for day in known})
    given = commodities._by_the_month("HHG")
    check("... divided to 1988-12 and no later", bool(((gas.loc["1960":"1988"] * 1.03 / given.loc["1960":"1988"] - 1).abs() < 1e-12).all()) and gas.loc["1989":"1996"].tolist() == given.loc["1989":"1996"].tolist())
    lines = "year,usd_per_mcf\n1957,0.11\n1958,0.12\n1959,0.13\n1960,0.14\n"
    check("the saved years read, to 1959; one missing refused", commodities.parse_wellhead_years(lines).tolist() == [0.11, 0.12, 0.13] and "one after another" in raised(lambda: commodities.parse_wellhead_years(lines.replace("1958,0.12\n", ""))))
    check("whose price it is, for the log", [commodities.price_source(code, DAY(day)) for code, day in (("WTI", "1970-01-01"), ("WTI", "1984-01-03"), ("WTI", "1986-01-02"), ("HHG", "1950-06-01"), ("HHG", "1988-12-01"), ("HHG", "1989-01-01"), ("HHG", "1997-01-07"))]
          == ["FRED WTISPLC, the month's average", "New York Mercantile Exchange's nearest future, EIA RCLC1", "EIA, FRED DCOILWTICO", "EIA N9190US3, the year's average U.S. wellhead price, over 1.03", "World Bank, the month's average U.S. wellhead price, over 1.03", "World Bank, the month's average", "EIA, FRED DHHNGSP"])
    may = float(dollars.loc["1975-05"].mean())
    check("in Canadian dollars, a month's price at the month's average rate", abs(float(oil.loc["1975-05-01"]) / (float(wti.loc["1975-05-01"]) * may) - 1) < 1e-12 and len(oil.loc["1975"]) == 12, float(oil.loc["1975-05-01"]))
    check("... from its first day priced so, a day's at the day's", abs(float(oil.loc["1984-05-15"]) / (float(wti.loc["1984-05-15"]) * float(dollars.loc["1984-05-15"])) - 1) < 1e-12)
    check("... nothing between the last month and the first day", not len(oil.loc["1983-03-02":"1983-04-03"]) and oil.index.is_monotonic_increasing and oil.index.is_unique)
    check("... and its inverse the other way", bool(((oil * inverse - 1).abs() < 1e-12).all()))
    check("a limit's rate the one drawn, by the month and by the day", [round(limit.value, 9) for limit in limits] == [round(float(oil.loc[day]), 9) for day in ("1975-05-01", "1984-05-15")]
          and [f"{limit.dated:%Y-%m-%d}" for limit in limits] == ["1975-05-01", "1984-05-15"], limits)
    check("oil in gas: by the month while either is, from the later one's first", f"{both.index[0]:%Y-%m-%d}" == "1946-01-01" and len(both.loc["1990"]) == 12 and len(both.loc["1998"]) > 200
          and abs(float(both.loc["1990-04-01"]) - float(wti.loc["1990-04"].mean()) / 1.49) < 1e-9, len(both.loc["1990"]))
    check("the log says so where the window holds them, and not after", "nearest future" in notes["WTI", "1980-01-01"] and "Note" not in notes["WTI", "1986-01-02"] and "wellhead" in notes["HHG", "1980-01-01"]
          and "by the year to 1959" in notes["HHG", "1950-01-01"] and "by the year" not in notes["HHG", "1980-01-01"]
          and "wellhead" not in notes["HHG", "1990-01-01"] and "to 1996-12" in notes["HHG", "1990-01-01"] and "Note" not in notes["HHG", "1997-01-07"], notes)
    words = [commodities.older_price_words("HHG", DAY(start), DAY(end)) for start, end in (("1970-01-01", "2026-01-01"), ("1970-01-01", "1988-12-31"), ("1989-01-01", "2026-01-01"))]
    check("the wellhead price named on the chart", words == ["U.S. Wellhead Price before 1989", "U.S. Wellhead Price", ""], words)
    older = replace(config("--comm:wti,henryhub"), start=DAY("1970-01-01"), end=DAY("2026-01-01"))
    title = plotting.commodity_title(HHG, ["CAD", "WTI"], None, words[0])
    check("... in its own title, and in its line's name on another's chart, no other's", title == "Henry Hub Natural Gas Price per MMBtu in CAD & WTI (U.S. Wellhead Price before 1989)" and axes.as_plain(axes.in_italics(title, bold=True)) == title
          and plotting.named_for_older_price("MMBtu Henry Hub NG per bbl WTI", ("HHG", "WTI"), gas, older) == "MMBtu Henry Hub NG per bbl WTI (U.S. Wellhead Price before 1989)"
          and plotting.named_for_older_price("CAD per bbl WTI", ("CAD", "WTI"), gas, older) == "CAD per bbl WTI", title)
    # By the prices drawn, not by Start (the review of 2026-12-28): gas on either side of a rate, a line that begins after 1988, a change from the year before.
    in_gas = plotting.named_for_older_price("CAD per MMBtu Henry Hub NG", ("CAD", "HHG"), gas, older)
    later = plotting.named_for_older_price("MMBtu Henry Hub NG per gal NYH diesel", ("HHG", "DSL"), gas.loc["2006-06-14":], older)
    changes = [plotting.older_price_drawn("HHG", gas, plotting.from_a_year_before(config(line))) for line in ("--comm:henryhub --ttm -s:1989-06", "--comm:henryhub --ttm -s:1990-01-01", "--comm:henryhub -s:1989-06")]
    check("... on a line in gas too, not on one that begins after 1988, and on changes from 1988's prices", in_gas == "CAD per MMBtu Henry Hub NG (U.S. Wellhead Price before 1989)" and later == "MMBtu Henry Hub NG per gal NYH diesel"
          and changes == ["U.S. Wellhead Price before 1989", "", ""], (in_gas, later, changes))


def workbook(change=None) -> bytes:
    """The World Bank's workbook as far as it is read: a title, the headings, the units, two months of 1.0, 2.0 ...; ``change`` alters its rows first."""
    import io
    from openpyxl import Workbook
    columns = [("Crude oil, average", "($/bbl)"), *metals.WORLD_BANK_COLUMNS.values()]
    rows = [["World Bank Commodity Price Data (The Pink Sheet)"], [None, *(f"{name} " for name, _unit in columns)], [None, *(unit for _name, unit in columns)],
            ["2026M10", *(float(place) for place in range(len(columns)))], ["2026M11", *(place + 0.5 for place in range(len(columns) - 1)), "…"], ["Notes", "x"]]
    if change is not None:
        change(rows)
    book, held = Workbook(), io.BytesIO()
    book.active.title = "Monthly Prices"
    for row in rows:
        book.active.append(row)
    book.save(held)
    return held.getvalue()


def check_level_groups() -> None:
    print("-- prices at or below zero drawn at a group's average (56.10, Terry's rule)")

    def grouped(*prices: float, every: str = "MS", floor: float = 1.0) -> tuple[list[float], list[list[float]]]:
        level, groups = level_groups(pd.Series(prices, index=pd.date_range("2030-01-01", periods=len(prices), freq=every), dtype=float), floor)
        return level.round(6).tolist(), [group.tolist() for group in groups]

    check("none at or below zero: every price its own, a low one too", grouped(2, 0.4, 3) == ([2, 0.4, 3], []))
    check("the fewest that hold it and average above the floor: the next month where the one before is too low", grouped(2, 3, -1, 4, 5) == ([2, 3, 1.5, 1.5, 5], [[-1, 4]]), grouped(2, 3, -1, 4, 5))
    check("... an average of the floor itself not enough", grouped(3, -1, 2.5) == ([1.5] * 3, [[3, -1, 2.5]]), grouped(3, -1, 2.5))
    check("of two as short, the one that ends sooner", grouped(2, 4, -1, 9, 5) == ([2, 1.5, 1.5, 9, 5], [[4, -1]]))
    check("at least as many above zero as not, a zero counting with the negatives", grouped(9, 30, 0, -1, 9) == ([9.5] * 4 + [9], [[9, 30, 0, -1]]), grouped(9, 30, 0, -1, 9))
    check("the newest month's with those before it", grouped(3, 3, 4, -2) == ([3, 1.666667, 1.666667, 1.666667], [[3, 4, -2]]), grouped(3, 3, 4, -2))
    check("groups that touch are one", grouped(5, 10, -5, 10, -6, 9, 2) == ([5] + [2.25] * 4 + [9, 2], [[10, -5, 10, -6]]))
    check("... and two that share the price which lifted them widened until the whole keeps the rule", grouped(1.2, -5, 12, -6, 2, 9) == ([1.2] + [2.4] * 5, [[-5, 12, -6, 2, 9]]), grouped(1.2, -5, 12, -6, 2, 9))
    check("none there is to lift them: as they were", grouped(0.5, -0.1, 0.5) == ([0.5, -0.1, 0.5], []) and grouped(-1, -1) == ([-1, -1], []) and grouped(-0.5) == ([-0.5], []))
    check("by the day as by the month", grouped(2, 3, -1, 4, 5, every="B") == grouped(2, 3, -1, 4, 5))
    random, broken = np.random.default_rng(56), []
    for _each in range(1500):
        values = np.round(random.normal(2.0, 2.2, int(random.integers(1, 30))), 1)
        prices = pd.Series(values, index=pd.date_range("2030-01-01", periods=len(values), freq="D"))
        level, groups = level_groups(prices, 1.0)
        inside = prices.index.isin(pd.DatetimeIndex([day for group in groups for day in group.index]))
        kept = all(group.mean() > 1.0 and 2 * int((group > 0).sum()) >= len(group) and np.allclose(level[group.index], group.mean()) for group in groups)
        if not kept or not level[~inside].equals(prices[~inside]) or (groups and not (level > 0).all()) or abs(level.sum() - prices.sum()) > 1e-9:
            broken.append(values.tolist())
    check("1,500 made-up series: every group by the rule, every other price its own, the sum the same", not broken, broken[:2])


# The commodities priced by the month alone by the World Bank.
WORLD_BANK_MONTHLY = tuple(code for code in commodities.MONTHLY_CODES if code not in commodities.ALBERTA_CODES)



# Alberta's five files to 2026-10, each month held against its source on 2027-01-02 (an independent reader's every figure too): how many months, and a sum of them.
_ALBERTA_SUMS = {"WCS": (262, "58e82234d2537abd"), "AECO": (190, "03ef92d3fdc923bb"), "AVG": (181, "7f618452f0cec70e"), "AVGW": (23, "e7b469d4b2811167"), "MKT": (72, "9d8b18353cd99d64")}


def _sum_of(values: pd.Series) -> tuple[int, str]:
    """How many months to 2026-10 ``values`` has, and a sum of them, in which any figure changed shows."""
    months = values.dropna().loc[:"2026-10-31"]
    return len(months), hashlib.sha256("".join(f"{month:%Y-%m},{value!r}\n" for month, value in months.items()).encode()).hexdigest()[:16]


def check_alberta() -> None:
    print("-- Alberta's oil and gas by the month (56.10): the baked files, and what is drawn of them")
    as_baked = mock.patch.object(commodities, "newest_bake", side_effect=lambda source, code, *_said, **_when: baked_series(source, code))  # whatever day it is
    until = DAY("2026-12-31")
    given = {code: baked_series("alberta", code).dropna() for code in commodities.ALBERTA_SERIES_READ}
    with as_baked, mock.patch.object(us_data, "fetch_fred_csv", side_effect=ConnectionError("down")):
        oil, gas = commodities.prices("WCS"), commodities.prices("AEC")
        dollar, _said = silently(lambda: fx.units_per_usd_history("CAD", until))
        canadian, american, oil_in_canada = (silently(lambda pair=pair: fx.units_per_unit(*pair, until))[0] for pair in (("CAD", "AEC"), ("USD", "AEC"), ("CAD", "WCS")))
        in_the_month, _said = silently(lambda: fx.rate("AEC", "CAD", DAY("2024-09-20")))
        cut, _said = silently(lambda: fx.units_per_unit("USD", "AEC", DAY("2024-09-10")))
    changed = {code: _sum_of(given[code]) for code, wanted in _ALBERTA_SUMS.items() if _sum_of(given[code]) != wanted}
    check("the five files as they were read, every month to 2026-10", not changed, f"{changed}: not the figures held against Alberta's files on 2027-01-02. If the daily job's pull request says that Alberta revised a month, read the month's own file "
          "(alberta_data names the pages); if it has the new figure, put the sum here in _ALBERTA_SUMS, and if not, the file in ratesplot/data/alberta is wrong")
    check("... a figure changed shows in its sum, a month added after 2026-10 doesn't", _sum_of(given["AVG"].where(given["AVG"].index != DAY("1997-03-01"), 3.245)) != _ALBERTA_SUMS["AVG"]
          and _sum_of(pd.concat([given["AECO"].loc[:"2026-10"], pd.Series([2.0], index=[DAY("2026-11-01")])])) == _ALBERTA_SUMS["AECO"])
    with mock.patch.multiple(alberta_data, Asker=lambda: lambda _address: b"", files_listed=lambda _page: {"WCS 2026": ""}, pdf_lines=lambda _file: [], parse_components=lambda _lines, year: given["WCS"].loc[str(year)]):
        said = {}
        for what, there in (("as baked", given["WCS"]), ("another price in 2012-03", given["WCS"].where(given["WCS"].index != DAY("2012-03-01"), 71.0))):
            with mock.patch.object(alberta_data, "parse_table", return_value=there):
                said[what] = raised(lambda: check_sources._alberta_oil(config("--na:ca")))
    check("the live check of the sources fails where a month of the barrel's is another at Alberta than baked, naming it", said["as baked"] == "" and "not the same in 2012-03" in said["another price in 2012-03"], said)
    quoted = pd.concat([given["MKT"], given["AVG"], given["AVGW"], given["AECO"]]).sort_index()
    check("each from its first month, one a month, none missing", all(values.index.equals(pd.date_range(first, values.index[-1], freq="MS")) for values, first in ((oil, "2005-01-01"), (gas, "1988-01-01"), (given["AECO"], "2011-01-01")))
          and oil.index[-1] >= DAY("2026-11-01") and gas.index[-1] >= DAY("2026-10-01"), {"WCS": str(oil.index[-1]), "AEC": str(gas.index[-1])})
    known = {"2005-01": 29.42, "2008-07": 114.95, "2008-12": 23.18, "2009-01": 29.97, "2018-12": 5.97, "2020-04": 3.5, "2026-11": 61.62}
    check("the barrel's known prices, over the join of 2009", {month: float(oil.loc[f"{month}-01"]) for month in known} == known, {month: float(oil.loc[f"{month}-01"]) for month in known})
    mended = {DAY("1999-11-01"): 3.371}
    wrong = {month: float(given["AVG"][month]) for month in mended}
    check("the gas as published or worked out, but the misprints, each by the month's own sum", all(right != wrong[month] for month, right in mended.items())
          and bool(np.allclose(gas / 1.055056, quoted.where(~quoted.index.isin(list(mended)), quoted.index.map(mended)), rtol=1e-12, atol=0)), {f"{month:%Y-%m}": float(gas[month]) / 1.055056 for month in mended})
    first = next(iter(mended))
    with mock.patch.object(commodities, "read_series", side_effect=lambda source, code: baked_series(source, code).where(lambda values: values != wrong[first], 3.372)), as_baked:
        check("... while the source gives them: a figure it puts right stays as it gives it", abs(float(commodities.prices("AEC")[first]) / 1.055056 - 3.372) < 1e-12)
    check("23 months worked out, in a file of their own, none among the published ones, and named in runs", len(given["AVGW"]) == 23 and not set(given["AVGW"].index) & set(given["AVG"].index)
          and commodities.worked_out_months(pd.date_range("1988-01-01", until)) == "1995-01 to 1995-12, 1996-11, 2002-01 to 2002-09, 2010-09" and commodities.worked_out_months(pd.date_range("1996-01-01", "2002-03-31")) == "1996-11, 2002-01 to 2002-03"
          and commodities.worked_out_months(pd.date_range("2003-01-01", "2009-12-31")) == "" and commodities.worked_out_months(pd.DatetimeIndex(["2002-03-31", "2002-06-30"])) == "2002-03, 2002-06", commodities.worked_out_months(pd.date_range("1988-01-01", until)))

    def published_since(source: str, code: str) -> pd.Series:
        """As baked, with a figure published for 1995-03 after all."""
        values = baked_series(source, code)
        return pd.concat([values, pd.Series([1.111], index=[DAY("1995-03-01")])]).sort_index() if code == "AVG" else values

    with mock.patch.object(commodities, "read_series", side_effect=published_since), as_baked:
        check("... a figure published for one of them takes its place by itself", abs(float(commodities.prices("AEC")["1995-03-01"]) / 1.055056 - 1.111) < 1e-12 and len(commodities.prices("AEC")) == len(gas)
              and commodities.worked_out_months(pd.date_range("1995-01-01", "1995-12-31")) == "1995-01 to 1995-02, 1995-04 to 1995-12")
    earlier = {2002: 3.95, 2003: 6.16, 2004: 6.31, 2005: 8.23, 2006: 6.43, 2007: 6.19, 2008: 7.80, 2009: 4.01, 2010: 3.90}
    yearly = (gas / 1.055056).groupby(gas.index.year).mean()
    apart = pd.Series({year: float(yearly[year]) - price for year, price in earlier.items()})
    check("the average price by the year the Regulator's AECO-C of 2002 to 2010, nine years: within 0.05 Canadian dollars RMS, 0.12 at worst", float((apart ** 2).mean()) ** 0.5 < 0.05 and float(apart.abs().max()) < 0.12, apart.round(3).to_dict())
    check("in Canadian dollars the published price again, a million Btu being 1.055056 GJ", canadian.index.equals(gas.index) and bool(np.allclose(canadian, gas, rtol=1e-12, atol=0)), float((canadian / gas - 1).abs().max()))
    september = float(dollar.loc["2024-09"].mean())
    check("in U.S. dollars at the month's average rate, the whole month's where the End falls within it; a limit's rate the one drawn",
          abs(float(american["2024-09-01"]) * september / (0.695 * 1.055056) - 1) < 1e-12 and abs(float(cut.iloc[-1]) / float(american["2024-09-01"]) - 1) < 1e-12 and cut.index[-1] == DAY("2024-09-01")
          and abs(in_the_month.value / float(canadian["2024-09-01"]) - 1) < 1e-12 and in_the_month.dated == DAY("2024-09-01"), (float(american["2024-09-01"]), in_the_month))
    check("a barrel in Canadian dollars at the month's average rate", abs(float(oil_in_canada["2020-04-01"]) / (3.5 * float(dollar.loc["2020-04"].mean())) - 1) < 1e-12)
    regulator = {2011: 3.47, 2012: 2.31, 2013: 3.03, 2014: 4.23, 2015: 2.63, 2016: 2.05, 2017: 2.25, 2018: 1.48, 2019: 1.60, 2020: 2.10, 2021: 3.37, 2022: 5.10, 2023: 2.74, 2024: 1.45, 2025: 1.74}
    years = given["AECO"].groupby(given["AECO"].index.year).mean()
    check("AECO's yearly means the Alberta Energy Regulator's own (ST98's AECO-C, read 2027-01-02), to 0.015 Canadian dollars", all(abs(years[year] - price) < 0.015 for year, price in regulator.items()), {year: round(years[year] - price, 3) for year, price in regulator.items()})
    check("each in its unit", (rate_label("CAD", "WCS"), rate_label("USD", "AEC")) == ("CAD per bbl WCS", "USD per MMBtu AECO NG"))
    check("whose price it is, for the log", [commodities.price_source(code, DAY(day)) for code, day in (("WCS", "2020-04-01"), ("AEC", "1990-01-01"), ("AEC", "2010-12-01"), ("AEC", "1995-06-01"), ("AEC", "2011-01-01"))] == [
        "Government of Alberta, the month's settlement price", "Government of Alberta, average market price of gas, the month's average",
        "Government of Alberta, average price of all Alberta's gas, the month's average", "the month's average price of Alberta's gas, worked out from the Government of Alberta's reference price",
        "Government of Alberta, AECO (AB-NIT), the month's average"])
    chart, beside = (plotting.resolve_start(config(line)) for line in ("--na:ca --comm:aeco -s:1990 --e:2026-09-30", "--na:ca --comm:henryhub,aeco --com:commodities -s:2000 --e:2026-09-30"))
    with as_baked, mock.patch.object(us_data, "fetch_fred_csv", side_effect=ConnectionError("down")):
        drawn, said = silently(lambda: plotting.build_figure(next(each for each in compare.CHARTS if each.key == "aec"), chart))
        compared, _said = silently(lambda: compare.build_figure(beside))
        _none, later = silently(lambda: plotting.note_prices(("AEC",), replace(chart, start=DAY("2011-01-01"))))
    check("its older price said in its title, in its line's name beside the Henry Hub's, and in the log, and not from 2011 on", export.title_of(drawn) == "AECO Natural Gas Price per MMBtu in CAD (Alberta Average Price before 2011, in part worked out)"
          and "AECO NG (Alberta Average Price before 2011, in part worked out)" in [axes.as_plain(text.get_text()) for legend in (*compared.legends, *(ax.get_legend() for ax in compared.axes)) if legend for text in legend.get_texts()]
          and "Note: AECO NG's price is the average market price of Alberta's gas to 1993-12, the average price of all Alberta's gas, by volume, before 2011" in said
          and "AECO NG's price of 1995-01 to 1995-12, 1996-11, 2002-01 to 2002-09, 2010-09 is worked out" in said and later == "", (export.title_of(drawn), said[-500:], later))
    check("the province and its licence named in a saved file", "with figures of the Government of Alberta (Open Government Licence - Alberta)" in export.chart_data(drawn, chart, "aec").subtitle
          and "the Government of Alberta (Open Government Licence - Alberta)" in export.chart_data(compared, beside, "compare").subtitle, export.chart_data(drawn, chart, "aec").subtitle)

    saved = [export.chart_data(drawn, chart, "aec").subtitle, export.chart_data(compared, beside, "compare").subtitle]
    check("... and the months worked out, how, and within what, those of the window alone", "AECO NG's price of 1995-01 to 1995-12, 1996-11, 2002-01 to 2002-09, 2010-09 worked out from Alberta's reference price" in saved[0] and "AECO NG's price of 2002-01 to 2002-09, 2010-09 worked out" in saved[1]
          and "within C$0.06 a gigajoule (RMS), C$0.20 at worst" in saved[0] and "within C$0.06 a gigajoule (RMS), C$0.20 at worst" in said, saved)
    baked_with = (ROOT / "ratesplot/data/alberta/AVGW.csv").read_text(encoding="utf-8")
    help_says = (ROOT / "docs/help/monthly-prices.md").read_text(encoding="utf-8")
    check("the error stated of them is the one the trials gave, in the program, in the header their file was baked with, and in the help", commodities.WORKED_OUT_WITHIN == (0.057, 0.204) and "RMS C$0.057, worst C$0.204 a gigajoule" in baked_with
          and "off by 0.06 Canadian dollars per GJ as a root mean square, 0.20 at worst" in help_says, commodities.WORKED_OUT_WITHIN)

    windows = {("1988-01-01", "2026-12-31"): "Alberta Average Price before 2011, in part worked out", ("1995-01-01", "1995-12-31"): "Alberta Average Price, worked out", ("1994-06-01", "1996-06-01"): "Alberta Average Price, in part worked out",
               ("2003-01-01", "2009-12-31"): "Alberta Average Price", ("2003-01-01", "2010-08-31"): "Alberta Average Price", ("2011-01-01", "2026-12-31"): ""}
    words = {window: commodities.older_price_words("AEC", *map(DAY, window)) for window in windows}
    check("what the title and a line's name say: that months are worked out where the window holds some, and where it holds no other", words == windows, words)
    check("a picture's Sources say it too", "AECO NG's price of 1995-01 to 1995-12, 1996-11, 2002-01 to 2002-09, 2010-09 worked out" in export.sources_of(drawn, chart, "aec"), export.sources_of(drawn, chart, "aec"))
    for end, months in (("1995-06-30", "1995-06"), ("1995-06-01", "1995-06"), ("2002-05-20", "2002-05"), ("2003-05-20", "")):
        line = plotting.resolve_start(config(f"--na:ca --comm:aeco --master:aeco --debt --no-yield -s:1994 --e:{end}"))
        with as_baked, mock.patch.object(us_data, "fetch_fred_csv", side_effect=ConnectionError("down")):
            debt, _said = silently(lambda: plotting.build_figure(next(each for each in compare.CHARTS if each.key == "cdn"), line))
        found = export.chart_data(debt, line.for_nation("cdn"), "cdn").subtitle
        check(f"amounts in units of AECO's gas to {end}: {'the worked-out price named' if months else 'nothing said'}, on any day of its month", (f"AECO NG's price of {months} worked out" in found) if months else "worked out from Alberta" not in found, found)
    # The months named are those whose price the figures drawn are at, on any chart, in the log, a data file and the Sources field alike. Each was found
    # by changing one month's price at a time and drawing again (2027-01-02, some sixty charts): a price begins with the first month that begins in the window,
    # an amount or a company's value is at the price of its own date, and a change in per cent between two amounts at the End's rate holds no price.
    in_gas = "--comm:aeco --master:aeco --no-yield"
    for what, tokens, key, months in (("a price, Start in mid-month", "--na:ca --comm:aeco -s:1995-12-10 --e:1996-06-15", "aec", ""), ("... with nothing in the window", "--na:ca --comm:aeco -s:1996-11-05 --e:1996-11-25", "aec", ""),
                                      ("debt at each date's rate, Start in mid-month", f"--na:ca {in_gas} --debt --no-end-rates -s:1995-12-10 --e:1996-06-15", "cdn", "1995-12"),
                                      ("... its changes, from the year before too", f"--na:ca {in_gas} --debt --no-end-rates --ttm -s:1996-02-10 --e:1996-06-15", "cdn", "1995-02 to 1995-06"),
                                      ("... at the End's rate, which a change in per cent hasn't", f"--na:ca {in_gas} --debt --ttm -s:1995-02-10 --e:1995-06-15", "cdn", ""),
                                      ("the balance of payments' changes, in gas at the End's rate, a published month's", f"--na:ca {in_gas} --pay --ttm -s:1995-12-10 --e:1996-06-15", "cdn", ""), ("... a worked-out month's", f"--na:ca {in_gas} --pay --ttm -s:1995-12-10 --e:1996-11-15", "cdn", "1996-11"),
                                      ("a company's value, Start in mid-month", f"--na:us {in_gas} --companies:msft -s:1995-12-10 --e:1996-06-15", "msft", "1995-12"), ("... at the quarters' ends alone", f"--na:us {in_gas} --companies:msft -s:2002-03-15 --e:2002-08-20", "msft", "2002-03, 2002-06"),
                                      ("debts compared, each at its date's rate", f"--na:ca,us {in_gas} --com:debt --no-end-rates -s:1995-12-10 --e:1996-06-15", "compare", "1995-12"), ("... less a base nation's in per cent, where the rate cancels", f"--na:ca,us {in_gas} --com:debt --base:us --no-end-rates -s:1995-12-10 --e:1996-06-15", "compare", ""),
                                      ("... but not where the one's points are in the month after the other's", f"--na:ca,us {in_gas} --com:debt --base:us --no-end-rates -s:2002-07-20 --e:2003-02-10", "compare", "2002-07 to 2002-09"),
                                      ("at constant prices, the months' averages filled in between", f"--na:ca {in_gas} --debt --constant --no-end-rates -s:1995-12-10 --e:1996-06-15", "cdn", "1995-11 to 1995-12"),
                                      ("changes read off a straight line from one month's point to the next", f"--na:us {in_gas} --pay --ttm --no-end-rates -s:2002-07-20 --e:2003-02-10", "us", "2002-01 to 2002-03, 2002-07 to 2002-09")):
        line = plotting.resolve_start(config(tokens))
        with as_baked, mock.patch.object(us_data, "fetch_fred_csv", side_effect=ConnectionError("down")):
            figure, log = silently(lambda: compare.build_figure(line) if key == "compare" else plotting.build_figure(next(each for each in compare.CHARTS if each.key == key), line))
        own = line if key == "compare" else line.for_nation(key)
        told = [found.group(1) if (found := re.search(r"AECO NG's price of ([0-9, to-]+?) (?:is )?worked out", text)) else "" for text in (log, export.chart_data(figure, own, key).subtitle, export.sources_of(figure, own, key))]
        check(f"{what}: {months or 'nothing'} said to be worked out, in the log, a data file and the Sources field", told == [months] * 3, told)

    def below_zero(source: str, code: str, *_said: object, **_when: object) -> pd.Series:
        values = baked_series(source, code)
        return values.mask(values.index == DAY("2024-09-01"), -0.35) if code == "AECO" else values.mask(values.index == DAY("2015-01-01"), -2.0) if code == "WCS" else values

    with mock.patch.object(commodities, "newest_bake", side_effect=below_zero):
        level = commodities.prices("AEC") / 1.055056
        group = commodities.grouped("AEC")
        _none, said = silently(lambda: plotting.note_prices(("AEC", "WCS"), replace(chart, start=DAY("2012-01-01"))))
        _none, earlier = silently(lambda: plotting.note_prices(("AEC",), replace(chart, start=DAY("2012-01-01"), end=DAY("2023-12-31"))))
        oil = commodities.prices("WCS")
    together = pd.date_range("2024-09-01", "2024-12-01", freq="MS")
    others = ~level.index.isin(together)
    check("a month below zero, were there one: it and the three after it at their average, 1.028 Canadian dollars a gigajoule, the fewest over 1.00; every other month its own", len(group) == 1 and group[0].index.equals(together)
          and bool(np.allclose(level[together], (-0.35 + 0.928 + 1.619 + 1.915) / 4, rtol=1e-12)) and bool(np.allclose(level[others], (gas / 1.055056)[others], rtol=1e-12)), (group, level[together].tolist()))
    check("... said in the log, each month with its price, where the window holds them", "AECO NG's prices of 2024-09 to 2024-12 are drawn at their average, C$1.028 a gigajoule" in said and "2024-09 -0.350, 2024-10 0.928" in said and "drawn at their average" not in earlier, said)
    check("a barrel's month at or below zero left out, and said", DAY("2015-01-01") not in oil.index and "WCS crude oil's price of 2015-01, -2.00 dollars, is left out" in said, said)
    with mock.patch.object(commodities, "newest_bake", return_value=None):
        check("a copy that is missing said in words", "Alberta's prices (AECO) are not in the program's history" in raised(lambda: commodities.prices("AEC")))


def check_monthly() -> None:
    print("-- the World Bank's monthly prices (56.2 (b)): its workbook, then the baked files")
    read = metals.parse_world_bank(workbook())
    check("a column for each code, by its heading, each month dated by its first day", list(read.columns) == list(metals.WORLD_BANK_COLUMNS) and list(read.index) == [DAY("2026-10-01"), DAY("2026-11-01")]
          and [read[code].iloc[0] for code in ("XAU", "XPT", "CPR")] == [1.0, 3.0, 4.0], read.to_dict())
    check("a month without a price left blank", pd.isna(read["BEE"].iloc[1]) and read["EUG"].iloc[1] == 9.5 and read["LNG"].iloc[1] == 10.5)
    gone, other = (raised(lambda change=change: metals.parse_world_bank(workbook(change))) for change in (
        lambda rows: rows[1].__setitem__(6, "Wheat, HRW"), lambda rows: rows[2].__setitem__(5, "($/lb)")))
    check("a heading gone, or a unit changed, refused by its name", "no column Wheat, US HRW" in gone and "Copper in ($/lb), not ($/mt)" in other, (gone, other))
    with mock.patch.object(us_data, "fetch_fred_csv", side_effect=ConnectionError("down")), mock.patch.object(metals, "metals_get", side_effect=AssertionError("asked")):
        found = {code: commodities.prices(code) for code in WORLD_BANK_MONTHLY}
        dollars, _said = silently(lambda: fx.units_per_usd_history("CAD", DAY("2026-09-30")))
        canadian, _said = silently(lambda: fx.units_per_unit("CAD", "CPR", DAY("2026-09-30")))
        inverse, _said = silently(lambda: fx.units_per_unit("CPR", "CAD", DAY("2026-09-30")))
        barrels, _said = silently(lambda: fx.units_per_unit("BRT", "CPR", DAY("2026-09-30")))
        both, _said = silently(lambda: fx.units_per_unit("LNG", "EUG", DAY("2026-09-30")))
        old, _said = silently(lambda: fx.units_per_unit("CAD", "WHT", DAY("1965-06-30")))
        one, _said = silently(lambda: fx.rate("CPR", "CAD", DAY("2020-04-15")))
        brent, _said = silently(lambda: commodities.prices("BRT"))
        early = fx.rate("LNG", "USD", DAY("1976-12-31"))
        # The metals' old months, one point a month too (14.12): gold's of 1971 to 1978, silver's to 2004, and both against each other.
        gold, _said = silently(lambda: fx.units_per_unit("CAD", "XAU", DAY("2026-09-30")))
        gold_dollars, _said = silently(lambda: commodities.prices("XAU"))
        june, _said = silently(lambda: fx.rate("XAU", "CAD", DAY("1975-06-20")))
        ounces, _said = silently(lambda: fx.units_per_unit("XAG", "XAU", DAY("2026-09-30")))
    check("each from its first month, one a month, none missing but the one misprint", all(list(pd.date_range(values.index[0], values.index[-1], freq="MS").difference(values.index)) == ([DAY("1965-05-01")] if code == "IRO" else [])
                                                                                          and (values > 0).all() for code, values in found.items())
          and {code: f"{values.index[0]:%Y-%m}" for code, values in found.items()} == {**dict.fromkeys(found, "1960-01"), "LNG": "1977-01", "COA": "1970-01"})
    # The last twelve (14.12) held against the IMF's own (IMF.RES,PCPS, 2009 to 2026-10, asked 2027-01-01): the median month within 0.5 %, but sugar's (2 %, London's
    # contract and New York's), beef's (3 %) and coal's (6 %, another grade). The IMF's of the months here: 1481.1, 33924.2, 3962.2, 1646.2, 43949.7, 179.26, 353.44, 6.62, 2.95, 0.42, 3.11, 6.07.
    known = {"ALU": ("2016-01", 1481.0), "NKL": ("2022-03", 33924.0), "ZNC": ("2022-03", 3962.0), "LED": ("2016-01", 1646.0), "TIN": ("2022-03", 43950.0), "IRO": ("2011-04", 179.3),
             "COA": ("2022-03", 314.0), "COF": ("2011-04", 6.62), "COC": ("2016-01", 2.95), "SUG": ("2022-03", 0.42), "CTN": ("2022-03", 3.11), "BEE": ("2022-03", 6.07),
             "CPR": ("2020-04", 5058.0), "WHT": ("1973-08", 192.5), "RIC": ("2008-04", 907.0), "SOY": ("2012-08", 684.0), "MAZ": ("2012-07", 333.1), "EUG": ("2022-08", 70.04), "LNG": ("2022-09", 23.73)}
    said = {code: round(float(found[code].loc[f"{month}-01"]), 2) for code, (month, _price) in known.items()}
    check("known prices", said == {code: price for code, (_month, price) in known.items()}, said)
    april = float(dollars.loc["2020-04"].mean())
    check("in Canadian dollars, the month's price at the month's average rate, a point a month", abs(float(canadian.loc["2020-04-01"]) / (5058.0 * april) - 1) < 1e-12
          and canadian.index.equals(found["CPR"].loc[:"2026-09-30"].index), (float(canadian.loc["2020-04-01"]), april))
    wanted = float(gold_dollars.loc["1975-06-01"]) * float(dollars.loc["1975-06"].mean())
    check("gold's old months: one point a month to 1978-12, at the month's average rate, each day's from 1979-01-02", gold.loc["1971":"1978"].index.equals(pd.date_range("1971-01-01", "1978-12-01", freq="MS"))
          and abs(float(gold.loc["1975-06-01"]) / wanted - 1) < 1e-12 and len(gold.loc["1979"]) > 200, (float(gold.loc["1975-06-01"]), wanted, len(gold.loc["1971":"1978"]), len(gold.loc["1979"])))
    check("... a limit's rate the one drawn", abs(june.value / wanted - 1) < 1e-12 and june.dated == DAY("1975-06-01"), june)
    check("... silver per ounce of gold by the month to 2004-12, by the day after", ounces.loc["1980":"2004"].index.equals(pd.date_range("1980-01-01", "2004-12-01", freq="MS")) and len(ounces.loc["2006"]) > 200, (len(ounces.loc["1980":"2004"]), len(ounces.loc["2006"])))
    check("... and its inverse the other way", bool(((canadian * inverse - 1).abs() < 1e-12).all()))
    check("a limit's rate the one drawn, and none before the first month", abs(one.value - float(canadian.loc["2020-04-01"])) < 1e-9 and one.dated == DAY("2020-04-01") and early is None, one)
    check("in another commodity by the day, that one's average price of the month", abs(float(barrels.loc["2020-04-01"]) - 5058.0 / float(brent.loc["2020-04"].mean())) < 1e-9)
    check("two by the month: from the later one's first", both.index[0] == DAY("1977-01-01") and abs(float(both.iloc[-1]) - float(found["EUG"].loc[both.index[-1]] / found["LNG"].loc[both.index[-1]])) < 1e-12)
    check("before the daily exchange rates, at the older ones", len(old) == 66 and bool((old / found["WHT"].loc[:"1965-06-30"]).between(0.95, 1.1).all()), (len(old), float((old / found["WHT"].loc[:"1965-06-30"]).iloc[-1])))
    check("each in its unit", [rate_label("CAD", code) for code in found] == ["CAD per tonne Copper", "CAD per tonne Wheat", "CAD per tonne Rice", "CAD per tonne Soybeans", "CAD per tonne Maize",
                                                                               "CAD per MMBtu Europe NG", "CAD per MMBtu Japan LNG",
                                                                               "CAD per tonne Aluminium", "CAD per tonne Nickel", "CAD per tonne Zinc", "CAD per tonne Lead", "CAD per tonne Tin", "CAD per tonne Iron ore", "CAD per tonne Coal", "CAD per kg Coffee", "CAD per kg Cocoa", "CAD per kg Sugar", "CAD per kg Cotton", "CAD per kg Beef"])
    title = plotting.commodity_title(next(each for each in plotting.COMMODITY_METADATA if each.key == "maz"), ["CAD", "CPR"])
    check("a title with a period in italics and back", title == "U.S. Maize Price per Tonne in CAD & Copper" and axes.as_plain(axes.in_italics(title, bold=True)) == title, axes.in_italics(title, bold=True))
    check("whose price it is, for the log", commodities.price_source("RIC", DAY("2020-04-01")) == "World Bank, the month's average")
    check("no price of the moment for one", config("--comm:wheat").quoted_columns("wht") == () and config("--comm:wheat").refresh_brings_nothing is not None)
    left = {code: commodities.left_out(code, None, DAY("2026-12-31")) for code in WORLD_BANK_MONTHLY}
    check("iron ore's misprint of 1965-05 left out, 15.3 cents per 1 % of iron between months of 10.2, and no other month", [code for code, each in left.items() if len(each)] == ["IRO"] and list(left["IRO"].index) == [DAY("1965-05-01")]
          and abs(float(left["IRO"].iloc[0]) - 15.3 * 0.635) < 1e-9 and abs(float(found["IRO"].loc["1965-04-01"]) - 10.2 * 0.635) < 1e-9 and float(found["IRO"].loc["1965-04-01"]) == float(found["IRO"].loc["1965-06-01"]), left["IRO"].to_dict())
    given = baked_series("worldbank", "IRO").dropna()
    check("... its contract years, in cents per 1 % of iron, for a tonne of 63.5 % ore, 2005's 65 as 41.275 dollars; the spot price from 2006 as given", abs(float(found["IRO"].loc["2005-12-01"]) - 41.275) < 1e-9
          and bool(((found["IRO"].loc[:"2005"] / given.drop(DAY("1965-05-01")).loc[:"2005"] - 0.635).abs() < 1e-12).all()) and found["IRO"].loc["2006":].tolist() == given.loc["2006":].tolist() and float(found["IRO"].loc["2006-01-01"]) == 67.2)
    ore = plotting.resolve_start(config("--comm:iro,copper --com:commodities -s:2000 --e:2026-09-30"))
    with mock.patch.object(us_data, "fetch_fred_csv", side_effect=ConnectionError("down")):
        own_chart, said = silently(lambda: plotting.build_figure(next(each for each in compare.CHARTS if each.key == "iro"), ore))
        beside, _said = silently(lambda: compare.build_figure(ore))
    check("... said on its chart, in its line's name beside another's, in the log and in a saved file, and not after 2005", export.title_of(own_chart) == "Iron Ore Price per Tonne in USD (Brazilian Contract Price before 2006)" and "contract price of Brazilian ore" in said
          and "Iron ore (Brazilian Contract Price before 2006)" in [axes.as_plain(text.get_text()) for legend in (*beside.legends, *(ax.get_legend() for ax in beside.axes)) if legend for text in legend.get_texts()]
          and "iron ore's price before 2006 worked out for a tonne of ore 63.5 % iron" in export.chart_data(beside, ore, "compare").subtitle and commodities.older_price_words("IRO", DAY("2006-01-01"), DAY("2026-01-01")) == ""
          and commodities.price_source("IRO", DAY("2005-12-01")).startswith("World Bank, the year's contract price") and commodities.price_source("IRO", DAY("2006-01-01")) == "World Bank, the month's average", (export.title_of(own_chart), said[-400:]))
    check("... each of the twelve under its own heading in the workbook", {code: metals.WORLD_BANK_COLUMNS[code][0].split(",")[0].split(" *")[0].strip().lower() for code in ("ALU", "NKL", "ZNC", "LED", "TIN", "IRO", "COA", "COF", "COC", "SUG", "CTN", "BEE")}
          == {"ALU": "aluminum", "NKL": "nickel", "ZNC": "zinc", "LED": "lead", "TIN": "tin", "IRO": "iron ore", "COA": "coal", "COF": "coffee", "COC": "cocoa", "SUG": "sugar", "CTN": "cotton", "BEE": "beef"}, metals.WORLD_BANK_COLUMNS)
    _curves, noted = silently(lambda: plotting.note_left_out(("IRO", "USD"), replace(config("--comm:iro"), start=DAY("1960-01-01"), end=DAY("1970-01-01"))))
    _curves, after = silently(lambda: plotting.note_left_out(("IRO", "USD"), replace(config("--comm:iro"), start=DAY("1965-06-01"), end=DAY("1970-01-01"))))
    check("the log says so, by its month, where the window holds it", noted.strip().split("\n")[0] == "Note: Iron ore's price of 1965-05, 9.72 dollars, is left out: a misprint of its source's, far from the months before and after it." and after == "", (noted, after))
    with mock.patch.object(commodities, "read_series", return_value=None):
        check("a copy that is missing said in words", "Wheat's prices are not in the program's history" in raised(lambda: commodities.prices("WHT")))
    check("corn is maize", config("--comm:corn") == config("--comm:maize") == config("--comm:maz"))


def russian(records: dict[str, tuple[float, float, float]], dollar: float) -> object:
    """Russia's central bank's two answers: rubles a gram of silver, platinum and palladium by its dates, a comma the decimal mark, and one dollar rate; asked by the address."""
    comma = lambda value: f"{value:,.2f}".replace(",", " ").replace(".", ",")  # noqa: E731
    metal = "".join(f'<Record Date="{day}" Code="{code}"><Buy>{comma(price)}</Buy><Sell>1</Sell></Record>' for day, both in records.items() for code, price in zip(("2", "3", "4"), both))
    rate = "".join(f'<Record Date="{day}" Id="R01235"><Nominal>1</Nominal><Value>1</Value><VunitRate>{comma(dollar)}</VunitRate></Record>' for day in records)

    def answered(url: str, _params=None, **_kwargs):
        if "cbr.ru" not in url:
            raise ConnectionError("down")
        body = f"<Metall>{metal}</Metall>" if "metall" in url else f"<ValCurs>{rate}</ValCurs>"
        return mock.Mock(content=('<?xml version="1.0" encoding="windows-1251"?>' + body).encode("cp1251"))
    return answered


def check_platinum() -> None:
    print("-- platinum and palladium (56.2 (c)): the months, the days, the misprint, the second source")
    with mock.patch.object(metals, "metals_get", side_effect=ConnectionError("down")):
        found = {code: silently(lambda code=code: metals.prices(code))[0] for code in ("XPT", "XPD")}
    months = {code: values.loc[:"2008-06-30"] for code, values in found.items()}
    check("by the month from 1960 and 1992, none missing, each dated by its first day", all(values.index.equals(pd.date_range(first, "2008-06-01", freq="MS")) for values, first in zip(months.values(), ("1960-01-01", "1992-01-01"))))
    check("by the day from 2008-07-01, no gap of a week", all(values.loc["2008-06-02":].index[0] == DAY("2008-07-01") and values.loc["2008-07-01":].index.to_series().diff().dt.days.max() < 7 for values in found.values()))
    steps = {code: round(abs(float(values.loc["2008-07-01"] / values.loc["2008-06-01"]) - 1), 3) for code, values in found.items()}
    check("the two meet within 5 %", max(steps.values()) < 0.05, steps)
    # The IMF's averages of those months (its database, read 2026-12-28), which no daily price drawn comes from.
    known = {("XPT", "2008-11"): 840.30, ("XPT", "2011-08"): 1804.70, ("XPT", "2026-01"): 2414.36, ("XPD", "2008-11"): 207.43, ("XPD", "2020-02"): 2524.70, ("XPD", "2022-04"): 2330.67}
    said = {(code, month): round(float(found[code].loc[month].mean()), 2) for code, month in known}
    check("the days' mean of six months within 0.5 % of the IMF's average", all(abs(said[each] / price - 1) < 0.005 for each, price in known.items()), said)
    check("January 1980's, the World Bank's", float(found["XPT"].loc["1980-01-01"]) == 807.0)
    left = {code: metals.misprints(code) for code in METAL_CODES}
    check("both misprints of 2009-04-09 left out, none of gold's or silver's", {code: list(values.index) for code, values in left.items()} == {"XAU": [], "XAG": [], "XPT": [DAY("2009-04-09")], "XPD": [DAY("2009-04-09")]}
          and all(DAY("2009-04-09") not in values.index and DAY("2009-04-08") in values.index for values in found.values()), {code: values.to_dict() for code, values in left.items()})
    path = pd.Series([100.0, 100.0, 130.0, 131.0, 70.0, 100.0, 130.0], index=pd.bdate_range("2020-01-06", periods=7))
    check("a rise that lasts is none, nor the newest day", list(metals._misprinted(path)) == [False, False, False, False, True, False, False], list(metals._misprinted(path)))
    _curves, noted = silently(lambda: plotting.note_left_out(("XPT", "USD"), replace(config("--comm:platinum"), start=DAY("2009-01-01"), end=DAY("2010-01-01"))))
    _curves, after = silently(lambda: plotting.note_left_out(("XPT", "USD"), replace(config("--comm:platinum"), start=DAY("2009-05-01"), end=DAY("2010-01-01"))))
    check("the log says so where the window holds the day", "2009-04-09, 36.16 dollars, is left out: a misprint" in noted and after == "", (noted, after))
    last = metals.read_series(metals.FRANKFURTER_BAKED_SOURCE, "XPT").index[-1]
    days = [last + pd.Timedelta(days=count) for count in range(-8, 9)]
    records = {f"{day:%d.%m.%Y}": (108.61, 3450.75, 2400.5) for day in days if day.weekday() not in (6, 0)}  # its week: Tuesday to Saturday
    with mock.patch.object(metals, "metals_get", side_effect=russian(records, 82.5)), mock.patch.object(metals, "warn_once", side_effect=print):
        second = {code: silently(lambda code=code: metals.prices(code)) for code in metals.BANK_OF_RUSSIA_CODES}
    check("Frankfurter down: their last days from Russia's central bank, in dollars an ounce, and said", all(abs(float(values.iloc[-1]) - rubles * 31.1034768 / 82.5) < 1e-6 and "Russia's central bank's since the last bake" in told
          for (values, told), rubles in zip(second.values(), (108.61, 3450.75, 2400.5))), {code: (round(float(values.iloc[-1]), 2), told.strip()[:140]) for code, (values, told) in second.items()})
    given = max(pd.to_datetime(day, format="%d.%m.%Y") for day in records) + pd.offsets.BDay(0)
    check("each price two weekdays before the date it is given under (a Saturday's the Monday after)", {code: values.index[-1] for code, (values, _told) in second.items()} == dict.fromkeys(second, given - 2 * pd.offsets.BDay(1)), (given, second["XAG"][0].index[-1]))
    newest = second["XPT"][0].loc[last:]
    check("each weekday once", newest.index.is_unique and set(newest.index.weekday) <= set(range(5)) and any(day.weekday() == 4 for day in newest.index), list(newest.index))
    check("an answer with no record refused", bool(raised(lambda: metals.parse_bank_of_russia(b"<Metall></Metall>", "Buy", "3"))))
    check("whose price it is, for the log", [metals.price_source(code, DAY(day)) for code, day in (("XPT", "1970-01-01"), ("XPD", "2000-01-01"), ("XPD", "2008-07-01"))] == ["World Bank, the month's average", "IMF, the month's average", "Frankfurter XPD"])
    check("a price of the moment for each", config("--comm:platinum").quoted_columns("xpt") == config("--comm:palladium").quoted_columns("xpd") == ("Price",) and config("--comm:palladium").refresh_brings_nothing is None)


def check_compared() -> None:
    """The commodities' prices compared (56.3), each figure worked out here from the prices, the rates and the consumer prices by themselves."""
    print("-- the commodities' prices compared (56.3), from the baked files")
    end = DAY("2026-09-30")

    def silver_free(values: pd.Series, month: str) -> float:
        """Copper's price of a month in pesos, at the month's average rate."""
        return float(values.loc[f"{month}-01"]) * float(per_dollar.loc[month].mean())

    def drawn(line: str, until: str = "2026-09-30"):
        """The comparison of a command line, its configuration, the log, its curves by their names in a saved file, and the legend's words."""
        settings = plotting.resolve_start(config(f"{line} --e:{until}"))
        figure, said = silently(lambda: compare.build_figure(settings))
        lines = {export.series_of(each)[0]: each for ax in figure.axes for each in ax.get_lines() if export.series_of(each)}
        data = {name: pd.Series(np.asarray(each.get_xydata(), dtype=float)[:, 1], index=pd.DatetimeIndex(mdates.num2date(np.asarray(each.get_xydata(), dtype=float)[:, 0])).tz_localize(None).normalize()) for name, each in lines.items()}
        return figure, settings, said, data, [axes.as_plain(each.get_label()) for each in lines.values()]

    with mock.patch.object(us_data, "fetch_fred_csv", side_effect=ConnectionError("down")), mock.patch.object(metals, "metals_get", side_effect=ConnectionError("down")), mock.patch.object(fx, "valet_group_download", side_effect=ConnectionError("down")), chart_ending(end):
        price, _said = silently(lambda: {code: commodities.prices(code).loc[:end] for code in ("XAU", "XAG", "WTI", "CPR", "WHT")})
        rate, _said = silently(lambda: fx.units_per_usd_history("CAD", end).loc[:end])
        consumer, _said = silently(lambda: currency_prices("CAD").loc[:end])
        per_dollar, _said = silently(lambda: fx.units_per_usd_history("MXN", DAY("1990-12-31")))
        plain, base, gold, real, both, join, ttm, none = (drawn(line) for line in (
            "--na:us --comm:gold,copper,wti --com:commodities -s:1990", "--na:ca,us --comm:copper,wheat --com:commodities --base:ca -s:1985", "--na:us --comm:gold,silver,copper --com:commodities --base:gold -s:2010",
            "--na:ca,us --comm:copper,gold --com:rcommodities --master:CAD -s:2000", "--na:us --comm:gold,wti --com:commodities -s:2000", "--na:us --comm:wti,copper --com:commodities -s:1983-04-01",
            "--na:us --comm:copper,gold --com:commodities --ttm -s:2015", "--na:ca,us --com:commodities -s:2015"))

    def same(found: pd.Series, wanted: pd.Series) -> bool:
        """Whether a curve's points are ``wanted``'s on their dates, and it has some."""
        return len(found) > 20 and bool(((found / wanted.reindex(found.index)) - 1).abs().max() < 1e-9)

    check("in U.S. dollars with no base: each by its name, \"USD per oz Gold\" in a saved file", list(plain[3]) == ["USD per oz Gold", "USD per tonne Copper", "USD per bbl WTI"] and plain[4] == ["Gold", "Copper", "WTI crude oil"], (list(plain[3]), plain[4]))
    january = lambda code: float(price[code].loc["1990-01"].mean())  # noqa: E731
    check("... copper, by the month, at 100 on 1990-01; gold and oil, by the day, on their average of that month", same(plain[3]["USD per tonne Copper"], price["CPR"] / float(price["CPR"].loc["1990-01-01"]) * 100.0)
          and all(same(plain[3][name], price[code] / january(code) * 100.0) for name, code in (("USD per oz Gold", "XAU"), ("USD per bbl WTI", "WTI"))), {name: round(float(values.iloc[-1]), 2) for name, values in plain[3].items()})
    check("... its title and its axis", export.title_of(plain[0]) == "Gold, Copper & WTI Crude Oil Prices in USD" and {axes.as_plain(ax.get_ylabel()) for ax in plain[0].axes} == {"Commodity Prices in USD (1990-01-01 = 100, Log Scale)"},
          (export.title_of(plain[0]), [ax.get_ylabel() for ax in plain[0].axes]))
    monthly = rate.groupby(rate.index.to_period("M")).mean()
    canadian = {code: price[code] * monthly.reindex(price[code].index.to_period("M")).to_numpy() for code in ("CPR", "WHT")}
    check("with Canada the base: in its dollars, at each month's average rate", all(same(base[3][f"CAD per tonne {name}"], canadian[code] / float(canadian[code].loc["1985-01-01"]) * 100.0) for name, code in (("Copper", "CPR"), ("Wheat", "WHT"))) and export.title_of(base[0]).endswith("Prices in CAD"), export.title_of(base[0]))
    months = price["XAU"].groupby(price["XAU"].index.to_period("M")).mean()
    ounces = price["CPR"] / months.reindex(price["CPR"].index.to_period("M")).to_numpy()
    check("with gold the base: in ounces of it, and it has no line", list(gold[3]) == ["oz Gold per oz Silver", "oz Gold per tonne Copper"] and same(gold[3]["oz Gold per tonne Copper"], ounces / float(ounces.loc["2010-01-01"]) * 100.0)
          and "Gold is what the prices compared are in; it has no line." in gold[2] and export.title_of(gold[0]) == "Silver & Copper Prices in Gold", (list(gold[3]), export.title_of(gold[0])))
    dated = price["CPR"].loc["2000":] * monthly.reindex(price["CPR"].loc["2000":].index.to_period("M")).to_numpy()
    deflated = dated / consumer.reindex(dated.index).ffill()  # a month's average over that month's own prices
    found = real[3]["CAD per tonne Copper, inf. adj."]
    gap = float((found / (deflated / float(deflated.iloc[0]) * 100.0).reindex(found.index) - 1).abs().max())
    check("adjusted for inflation under Canada's dollar as the master: each month's average over that month's consumer prices", gap < 1e-9 and export.title_of(real[0]) == "Inflation Adjusted Gold & Copper Prices in CAD" and real[4] == ["Gold, inf. adj.", "Copper, inf. adj."], (gap, export.title_of(real[0]), real[4]))
    said = export.chart_data(real[0], real[1], "compare").subtitle
    check("... a saved file says how, and names the World Bank", "the commodities' prices adjusted for inflation worked out from the prices quoted and the currency's consumer prices" in said and "exchange rates adjusted" not in said and "World Bank" in said, said)
    first = max(price[code].loc["2000":].index[0] for code in ("XAU", "WTI"))
    check("both by the day: at 100 on the later one's first day", all(abs(float(values.asof(first)) - 100.0) < 1e-9 for values in both[3].values()) and f"({first:%Y-%m-%d} = 100" in both[0].axes[0].get_ylabel() + both[0].axes[1].get_ylabel(), (first, {name: float(values.asof(first)) for name, values in both[3].items()}))
    april = float(price["WTI"].loc["1983-04-04":"1983-04-30"].mean())
    check("oil in the month its daily prices begin: on the average of that month's days", same(join[3]["USD per bbl WTI"].loc["1983-04-04":], price["WTI"] / april * 100.0), (april, float(join[3]["USD per bbl WTI"].iloc[0])))
    wanted = price["CPR"].loc["2026-08-01"] / price["CPR"].loc["2025-08-01"]
    changes = next((values for name, values in ttm[3].items() if "Copper" in name), pd.Series(dtype=float))
    change = float(changes.loc[:"2026-08-20"].iloc[-1]) if len(changes) else float("nan")
    check("as changes over twelve months: copper's of 2026-08, whether in % or as a multiple", any(abs(change - each) < 1e-6 for each in (wanted, (wanted - 1) * 100.0)) and export.title_of(ttm[0]).endswith(", TTM % Change"), (change, wanted, list(ttm[3]), export.title_of(ttm[0])))
    # The independent reader's (2027-01-01), each of which the checks had let pass.
    with mock.patch.object(us_data, "fetch_fred_csv", side_effect=ConnectionError("down")), mock.patch.object(metals, "metals_get", side_effect=ConnectionError("down")), mock.patch.object(fx, "valet_group_download", side_effect=ConnectionError("down")), chart_ending(end):
        few, late, held, mixed, middle = (drawn(line, until) for line, until in (
            ("--na:us --comm:gold,copper --com:commodities -s:2020-04-10", "2020-04-28"), ("--na:us --comm:copper,coal,japanlng,diesel --com:commodities -s:1965", "2026-09-30"), ("--na:us --comm:gold,wti,henryhub --com:commodities -s:1925", "1958-06-15"),
            ("--na:us,mx --comm:copper,gold --com:rcommodities --base:mx -s:1987-12-01", "1990-12-31"), ("--na:us --comm:copper,gold --com:commodities --base:silver -s:2013-03-06", "2013-06-12")))
        gold, _said = silently(lambda: {code: commodities.prices(code) for code in ("XAU", "XAG", "CPR", "DSL", "COA", "LNG")})
        pesos, _said = silently(lambda: fx.units_per_unit("MXN", "XAU", DAY("1990-12-31")))
    label = lambda each: axes.as_plain(each[0].axes[1].get_ylabel() or each[0].axes[0].get_ylabel())  # noqa: E731
    check("a monthly price with no 1st in the window sets no date: gold at 100 on its own first day", "(2020-04-10 = 100" in label(few) and abs(float(few[3]["USD per oz Gold"].iloc[0]) - 100.0) < 1e-9 and "Copper has no figure in the window" in few[2], label(few))
    june = {"USD per tonne Copper": gold["CPR"].loc["2006-07-01"], "USD per tonne Coal": gold["COA"].loc["2006-07-01"], "USD per MMBtu Japan LNG": gold["LNG"].loc["2006-07-01"], "USD per gal NYH diesel": gold["DSL"].loc["2006-07"].mean()}
    codes = {"USD per tonne Copper": "CPR", "USD per tonne Coal": "COA", "USD per MMBtu Japan LNG": "LNG", "USD per gal NYH diesel": "DSL"}
    check("four that begin on different dates: all at 100 in the first whole month of the last, diesel's 2006-07, and drawn from their own first", "(2006-07-01 = 100" in label(late) and all(same(late[3][name], gold[codes[name]] / float(value) * 100.0) for name, value in june.items())
          and [f"{late[3][name].index[0]:%Y-%m}" for name in june] == ["1965-01", "1970-01", "1977-01", "2006-06"], label(late))
    check("gold's legal price, which stood from 1934 to 1959, in the window all the while", "(1946-01-01 = 100" in label(held) and [f"{held[3]['USD per oz Gold'].index[0]:%Y-%m-%d}", f"{held[3]['USD per oz Gold'].index[-1]:%Y-%m-%d}"] == ["1925-01-01", "1958-06-15"]
          and abs(float(held[3]["USD per oz Gold"].iloc[0]) - 20.67 / 35.0 * 100.0) < 0.02 and abs(float(held[3]["USD per oz Gold"].iloc[-1]) - 100.0) < 1e-9, (label(held), held[3]["USD per oz Gold"].to_dict()))
    both_ways = mixed[3]["MXN per oz Gold, inf. adj."].loc["1990-12"].mean() / mixed[3]["MXN per tonne Copper, inf. adj."].loc["1990-12-01"]
    quoted = (pesos.loc["1990-12"].mean() / pesos.loc["1987-12"].mean()) / (silver_free(gold["CPR"], "1990-12") / silver_free(gold["CPR"], "1987-12"))
    check("in pesos adjusted for inflation, gold stands to copper as it does unadjusted, within 1 %", abs(both_ways / quoted - 1) < 0.01, (both_ways, quoted))
    silver = lambda month: float(gold["XAG"].loc[month].mean())  # noqa: E731
    wanted = (gold["CPR"].loc["2013-06-01"] / silver("2013-06")) / (gold["CPR"].loc["2013-04-01"] / silver("2013-04")) * 100.0
    check("a Start and an End in mid-month, one commodity in another: each month's average whole, at 100 on the first whole month", "(2013-04-01 = 100" in label(middle) and abs(float(middle[3]["oz Silver per tonne Copper"].loc["2013-06-01"]) - wanted) < 1e-6, (label(middle), float(middle[3]["oz Silver per tonne Copper"].iloc[-1]), wanted))
    # The second reader's: the mends themselves, and what no case had looked at.
    def named(line: str, key: str) -> tuple[str, list[str]]:
        """A chart's title and the legend's words, of a command line."""
        settings = plotting.resolve_start(config(f"{line} --e:2026-09-30"))
        figure, _said = silently(lambda: compare.build_chart(next(each for each in compare.CHARTS if each.key == key), settings))
        return export.title_of(figure), [axes.as_plain(text.get_text()) for legend in (*figure.legends, *(ax.get_legend() for ax in figure.axes)) if legend for text in legend.get_texts()]

    with mock.patch.object(us_data, "fetch_fred_csv", side_effect=ConnectionError("down")), mock.patch.object(metals, "metals_get", side_effect=ConnectionError("down")), mock.patch.object(fx, "valet_group_download", side_effect=ConnectionError("down")), chart_ending(end):
        early, short, years, old, changed, in_ore = (drawn(line, until) for line, until in (
            ("--na:us --comm:copper,diesel --com:commodities -s:2000", "2006-06-30"), ("--na:us --comm:gold,silver --com:commodities -s:1950-01-10", "1950-01-30"), ("--na:us --comm:gold,silver --com:commodities -s:1950-06-15", "1958-06-15"),
            ("--na:us --comm:gold,copper --com:rcommodities -s:1950", "1978-12-31"), ("--na:us --comm:ironore,copper --com:commodities --ttm -s:2006-06", "2008-12-31"), ("--na:us --comm:gold,copper --com:commodities --base:ironore -s:2000", "2026-09-30")))
        dollar, _said = silently(lambda: currency_prices("USD").loc[:"1978-12-31"])
        gas, both_gas, both_ore, rates = (named(line, key) for line, key in (("--na:ca,us --fx --comm:henryhub --master:henryhub -s:1970", "us"), ("--na:us --comm:ironore,henryhub --treat -s:1980", "hhg"), ("--na:us --comm:ironore,henryhub --treat -s:1980", "iro"),
                                                         ("--na:ca,us --com:fx --base:ironore -s:1980", "compare")))
        silver_then, _said = silently(lambda: commodities.prices("XAG").loc[:"1960"])
    check("the date of 100 never after the End: diesel's own first day, with no whole month of it drawn", "(2006-06-14 = 100" in label(early) and abs(float(early[3]["USD per tonne Copper"].iloc[-1]) - 100.0) < 1e-9 and abs(float(early[3]["USD per gal NYH diesel"].iloc[0]) - 100.0) < 1e-9, label(early))
    check("a window of some days before 1960: both metals from its Start to its End", all([f"{day:%Y-%m-%d}" for day in (values.index[0], values.index[-1])] == ["1950-01-10", "1950-01-30"] for values in short[3].values()) and len(short[3]) == 2, {name: list(values.index) for name, values in short[3].items()})
    check("silver's price of the year, standing at a Start in mid-year", abs(float(years[3]["USD per oz Silver"].iloc[-1] / years[3]["USD per oz Silver"].iloc[0]) - float(silver_then.asof(DAY("1958-06-15")) / silver_then.asof(DAY("1950-06-15")))) < 1e-9
          and f"{years[3]['USD per oz Silver'].index[0]:%Y-%m-%d}" == "1950-06-15", years[3]["USD per oz Silver"].to_dict())
    ounce = old[3]["USD per oz Gold, inf. adj."]
    wanted = price["XAU"].loc["1971-01-01":"1978-12-01"] / dollar.reindex(price["XAU"].loc["1971-01-01":"1978-12-01"].index)
    check("gold's months of 1971 to 1978 over each month's own consumer prices, and its legal price falling month by month with them", float(((ounce.reindex(wanted.index) / ounce.loc["1971-01-01"]) / (wanted / wanted.iloc[0]) - 1).abs().max()) < 1e-9
          and len(ounce.loc["1951"]) == 12 and float(ounce.loc["1951"].iloc[-1]) < float(ounce.loc["1951"].iloc[0]), len(ounce.loc["1951"]))
    wellhead, contract = "(U.S. Wellhead Price before 1989)", "(Brazilian Contract Price before 2006)"
    check("an older price named wherever the title doesn't: gas as the master on a nation's chart; ore on gas's chart, gas on ore's, neither its own twice", any(wellhead in word for word in gas[1]) and wellhead in both_gas[0] and [word for word in both_gas[1] if "Iron ore" in word] and all(contract in word and wellhead not in word for word in both_gas[1] if "Iron ore" in word)
          and contract in both_ore[0] and all(wellhead in word and contract not in word for word in both_ore[1] if "Henry Hub" in word) and any("Henry Hub" in word for word in both_ore[1]), (gas, both_gas, both_ore))
    check("... and the one the comparison is in, by its title, for the prices and for the exchange rates", export.title_of(in_ore[0]) == f"Gold & Copper Prices in Iron ore {contract}" and contract in rates[0], (export.title_of(in_ore[0]), rates[0]))
    check("a saved file says so for changes from the contract's years, and not where no line reaches them", "worked out for a tonne of ore" in export.chart_data(changed[0], changed[1], "compare").subtitle and "worked out for a tonne of ore" not in export.chart_data(plain[0], plain[1], "compare").subtitle)
    check("no commodity ticked: said, and nothing drawn", "no commodity is ticked" in none[2] and not none[3] and "none of the commodities ticked" in export.title_of(none[0]), export.title_of(none[0]))
    many = ",".join(options.commodity_word(nation) for nation in NATIONS if nation.commodity)
    figure = drawn(f"--na:us --comm:{many} --com:commodities -s:2015")
    check("every one at once: counted in the title, each in the legend once, none alike in its colour", export.title_of(figure[0]) == f"Prices of {len(figure[3])} Commodities in USD" and len(set(figure[4])) == len(figure[3]) == many.count(",") + 1
          and len({line.get_color() for ax in figure[0].axes for line in ax.get_lines() if export.series_of(line)}) == len(figure[3]), (export.title_of(figure[0]), len(figure[3])))
    # The choices.
    check("its two words, and the companies' shorter ones as before", [config(f"--com:{word}").compare_measure for word in ("comm", "commodities", "rcomm", "com", "co", "rcom", "rc")]
          == ["commodities", "commodities", "rcommodities", "companies", "companies", "rcompanies", "rcompanies"])
    based = config("--na:ca,us --comm:gold,wti --com:commodities --base:gold")
    check("a commodity its base, the rates' and no other's", based.base_nation == "xau" and not based.commodity_base_idle and config("--com:shares --base:gold").commodity_base_idle
          and options.base_items_idle_reasons({"compare-measure": "commodities"}, {"compare": True}) == {} and len(options.base_items_idle_reasons({"compare-measure": "shares"}, {"compare": True})) == many.count(",") + 1)
    check("a master acts on it, but the U.S. dollar, which it is in already, and not under a base", [config(f"--na:ca,us --comm:wti --com:commodities {more}").compared_in_master for more in ("--master:CAD", "--master:USD", "--master:CAD --base:us", "--master:WTI")] == [True, False, False, False]
          and config("--na:us --comm:gold,wti --com:commodities --master:gold").compared_in_master)
    check("segments are fitted to it, but for changes", config("--comm:wti --com:commodities").compared_segments_refusal is None and config("--comm:wti --com:commodities --ttm").compared_segments_refusal is not None)
    one, other = (config(f"--na:ca,us --comm:gold,wti --com:commodities {more}") for more in ("--treat", "--no-treat"))
    check("“Also treat as currency” doesn't draw it again", redraw.basis(one, "compare") == redraw.basis(other, "compare"))


def check_whole_months() -> None:
    """A commodity's own chart and the exchange rates compared by the comparison's rules (56.9): the End's month whole, each month by its own prices, a price that stood for years, and no month beside its days."""
    print("-- a commodity's own chart by whole months (56.9)")

    def drawn(line: str, key: str, until: str) -> dict[str, pd.Series]:
        """One chart's lines of a command line, by their names in a saved file."""
        settings = plotting.resolve_start(config(f"{line} --e:{until}"))
        figure, _said = silently(lambda: compare.build_chart(next(each for each in compare.CHARTS if each.key == key), settings))
        found = {}
        for each in (each for ax in figure.axes for each in ax.get_lines() if export.series_of(each)):
            xy = np.asarray(each.get_xydata(), dtype=float)
            found[export.series_of(each)[0]] = pd.Series(xy[:, 1], index=pd.DatetimeIndex(mdates.num2date(xy[:, 0])).tz_localize(None).normalize())
        return found

    with mock.patch.object(us_data, "fetch_fred_csv", side_effect=ConnectionError("down")), mock.patch.object(metals, "metals_get", side_effect=ConnectionError("down")), mock.patch.object(fx, "valet_group_download", side_effect=ConnectionError("down")), chart_ending(DAY("2026-09-01")):
        gold, silver, copper, index = (silently(call)[0] for call in (lambda: commodities.prices("XAU"), lambda: commodities.prices("XAG"), lambda: commodities.prices("CPR"), lambda: equities.share_index("us")))
        pesos, dollars = (silently(lambda code=code: currency_prices(code))[0] for code in ("MXN", "USD"))
        peso = silently(lambda: fx.units_per_usd_history("MXN", DAY("1990-12-31")))[0]
        short = drawn("--na:us --comm:copper,gold --treat -s:2010", "cpr", "2013-04-15")["oz Gold per tonne Copper"]
        real = drawn("--na:us,mx --comm:copper --fx:real -s:1987-12-01", "cpr", "1990-12-31")
        law = [drawn(f"--na:us --comm:gold,silver --treat -s:{start}", key, until) for start, key, until in (("1936", "xau", "1950-06-15"), ("1950-06-15", "xag", "1958-06-15"), ("1950", "xau", "1965"))]
        stood = drawn("--na:ca,us,de --com:fx -s:1950-02-01", "compare", "1960-06-01")
        days = [drawn("--na:us,pl --com:fx -s:1999", "compare", "1999-06-30"), drawn("--na:us --comm:wti --fx -s:1983-04-01", "wti", "1983-12-31")]
        shares = silently(lambda: equities.in_currency("us", "XAU", DAY("2013-04-15")))[0]
        rate = silently(lambda: fx.rate("CPR", "XAU", DAY("2013-04-15")))[0]
    april = float(copper["2013-04-01"] / gold.loc["2013-04"].mean())
    check("copper in gold, an End in mid-month: the month's average is the whole month's, and the line ends with it", abs(short.iloc[-1] / april - 1) < 1e-12 and short.index[-1] == DAY("2013-04-01") and round(april, 3) == 4.871, (short.iloc[-1], april))
    check("... an amount is converted at the rate drawn; U.S. shares in gold by the whole month too", abs(rate.value / april - 1) < 1e-12 and abs(float(shares.iloc[-1]) / float(index["2013-04-01"] / gold.loc["2013-04"].mean()) - 1) < 1e-12, (rate.value, float(shares.iloc[-1])))
    for name, values, per_usd in (("MXN", pesos, peso.groupby(peso.index.to_period("M")).mean()), ("USD", dollars, None)):
        line = real[f"{name} per tonne Copper at 1990-12 prices"]
        months = line.index.to_period("M")
        wanted = copper.reindex(line.index).to_numpy() * (1.0 if per_usd is None else per_usd.reindex(months).to_numpy()) * float(values["1990-12-01"]) / values.reindex(line.index).to_numpy()
        check(f"copper in {name} adjusted for inflation: each month over its own consumer prices", len(line) == 37 and np.allclose(line, wanted, rtol=1e-12), float(np.abs(line / wanted - 1).max()))
    ends = lambda values: [(f"{day:%Y-%m-%d}", round(float(value), 4)) for day, value in (*values.iloc[:1].items(), *values.iloc[-1:].items())]  # noqa: E731
    check("gold by law: drawn from Start to End where no change of it falls within", ends(law[0]["USD per oz Gold"]) == [("1936-01-01", 35.0), ("1950-06-15", 35.0)], ends(law[0]["USD per oz Gold"]))
    check("silver's years, in dollars and in gold: held at both ends", all(len(line) == 10 and [f"{line.index[0]:%Y-%m-%d}", f"{line.index[-1]:%Y-%m-%d}"] == ["1950-06-15", "1958-06-15"] and line.iloc[0] == line.loc[:"1951-01-01"].iloc[0] for line in law[1].values()) and len(law[1]) == 2
          and abs(float(law[1]["USD per oz Silver"].iloc[0]) - float(silver.asof(DAY("1950-06-15")))) < 1e-9, {name: ends(line) for name, line in law[1].items()})
    check("... and its legal price to the day before its months begin", float(law[2]["USD per oz Gold"]["1959-12-31"]) == 35.0 and DAY("1960-01-01") in law[2]["USD per oz Gold"].index)
    check("the mark's parity, which stood from 1949 to 1961, and the Canadian dollar's year: at 100 on Start", ends(stood["EUR per USD"]) == [("1950-02-01", 100.0), ("1960-06-01", 100.0)] and stood["CAD per USD"].index[0] == DAY("1950-02-01"), ends(stood["EUR per USD"]))
    check("a month's average before a day's price isn't held: each line from its own first date", days[0]["PLN per USD"].index[0] == DAY("1999-01-04") and days[1]["USD per bbl WTI"].index[0] == DAY("1983-04-04"), [days[0]["PLN per USD"].index[0], days[1]["USD per bbl WTI"].index[0]])
    check("no month's average beside its own days: gold's of 1979-01, silver's of 2005-01", all(DAY(day) not in values.index and values.index[values.index.searchsorted(DAY(day))].month == DAY(day).month and DAY(before) in values.index
          for values, day, before in ((gold, "1979-01-01", "1978-12-01"), (silver, "2005-01-01", "2004-12-01"))))


def check_colours() -> None:
    print("-- the colours of a metal's own chart (54.44)")

    def colours(line: str, key: str) -> list[str]:
        """The codes whose colours the lines of ``key``'s chart have, its rates stood in for."""
        code_of = {colour: code for code, colour in FX_COLOURS.items()}
        days = pd.date_range("2020-01-01", "2026-08-31", freq="D")
        drawn = replace(config(line), start=pd.Timestamp("2020-01-01"), end=pd.Timestamp("2026-08-31"))
        with (mock.patch.object(plotting, "units_per_unit", lambda *_a, **_k: pd.Series(1.0, index=days)),
              mock.patch.object(plotting, "fred_ahead_for", lambda *_a: None), contextlib.redirect_stdout(io.StringIO())):
            return [code_of[curve.style["color"]] for curve in plotting._fx_curves(key, drawn, {})]

    for key, code in (("xau", "XAU"), ("xag", "XAG"), ("xpt", "XPT"), ("xpd", "XPD")):
        for line in (f"--na:ca,us,gb,{key} --fx --master:USD", f"--na:{key} --fx", f"--na:ca,{key} --fx"):
            check(f"{line}: one line, in the metal's colour", colours(line, key) == [code], colours(line, key))
    check("several lines: each currency's own", colours("--na:ca,us,xau,xag --treat --fx", "xau") == ["CAD", "USD", "XAG"], colours("--na:ca,us,xau,xag --treat --fx", "xau"))
    check("a nation's one line: the other currency's, as before", colours("--na:ca,us --fx", "cdn") == ["USD"], colours("--na:ca,us --fx", "cdn"))


def main() -> int:
    for part in (check_readers, check_history, check_stand_ins, check_quotes, check_rates, check_rules, check_energy, check_older_energy, check_level_groups, check_alberta, check_monthly, check_platinum, check_compared, check_whole_months, check_colours):
        part()
    print(f"[metals] {sum(RESULTS)} of {len(RESULTS)} checks passed")
    return 0 if all(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
