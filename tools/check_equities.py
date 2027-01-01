#!/usr/bin/env python3
"""Check the nations' share-price indexes (batch 57, 12.0) without a network: the OECD's answer read, what is left out of it, an index in another currency, and the rules of their charts.

The downloads are stood in for; the baked files are the package's own. What a
drawing shows is checked by the regression set's ``shares`` cases, the
window's and the page's groups of that name; that no drawing asks the OECD, by
``tools/check_requests.py``; what it answers today, by ``tools/check_sources.py``.

Usage (from the project root)::

    python tools/check_equities.py
"""

from __future__ import annotations

import contextlib
import io
import sys
from dataclasses import replace
from pathlib import Path
from unittest import mock

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ratesplot import compare, equities, fx, options, plotting, redraw  # noqa: E402
from ratesplot.baked import read_series  # noqa: E402
from ratesplot.cli import sort_tokens  # noqa: E402
from ratesplot.config import COMPARE_COLOURS, EQUITIES, FX_COLOURS, NATION_SHARES_STYLE, NATIONS, SHARES_METADATA, TRUE_NATIONS, PlotConfig, nation_by_key  # noqa: E402

RESULTS: list[bool] = []
DAY = pd.Timestamp
# A dollar's worth of each currency, the same every day, so that no rate is asked for: what is checked is the arithmetic.
FLAT = {"USD": 1.0, "CAD": 1.25, "EUR": 0.8, "JPY": 100.0, "GBP": 0.5, "XAU": 0.001}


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


def config(line: str) -> PlotConfig:
    payloads, flags, unmatched, misspelled = sort_tokens(line.split())
    if unmatched or misspelled:
        raise ValueError("; ".join((*unmatched, *misspelled)))
    return options.config_from_choices(payloads, flags)


def answer(change=lambda rows: rows) -> str:
    """The OECD's answer in small: three months of each area, and one of an area not asked about; ``change`` alters its rows."""
    rows = [{"REF_AREA": area, "FREQ": "M", "MEASURE": "SHARE", "UNIT_MEASURE": "IX", "BASE_PER": "2015", "TIME_PERIOD": f"2026-{month:02d}", "OBS_VALUE": f"{100 + place + month / 10}"}
            for place, area in enumerate((*equities.AREAS.values(), "TUR")) for month in (3, 1, 2)]
    return pd.DataFrame(change(rows)).to_csv(index=False)


def check_reader() -> None:
    print("-- the OECD's answer")
    table = equities.parse_oecd_shares(answer())
    check("a column for each nation, by each month's first day, in order, and no other area", list(table) == list(equities.AREAS.values())
          and list(table.index) == [DAY("2026-01-01"), DAY("2026-02-01"), DAY("2026-03-01")] and table.loc["2026-02-01", "CAN"] == 100.2, table.shape)
    changed = {
        "on another base": lambda rows: [{**row, "BASE_PER": "2020"} for row in rows],
        "another measure": lambda rows: [{**row, "MEASURE": "IR3TIB"} for row in rows],
        "a month twice": lambda rows: [*rows, rows[0]],
        "a month missing": lambda rows: [row for row in rows if (row["REF_AREA"], row["TIME_PERIOD"]) != ("JPN", "2026-02")],
        "an area gone": lambda rows: [row for row in rows if row["REF_AREA"] != "ROU"],
    }
    wanted = {"on another base": "2015 = 100", "another measure": "monthly indexes", "a month twice": "twice", "a month missing": "JPN: a month is missing", "an area gone": "no ROU"}
    said = {name: raised(lambda change=change: equities.parse_oecd_shares(answer(change))) for name, change in changed.items()}
    for name, words in wanted.items():
        check(f"refused, {name}", words in said[name], said[name])


def check_reviewed() -> None:
    print("-- what a review found before 12.0 (2026-12-29)")
    from ratesplot import export, plotting, prices, private_data, real_fx  # noqa: PLC0415

    span = slice(DAY("1971-01-01"), DAY("1998-12-01"))

    def grew(series: pd.Series) -> float:
        series = series.loc[span]
        return float(series.iloc[-1] / series.iloc[0])

    line = config("--nations:us --equities:it --fx:real -s:1971-01-01 -e:1998-12-31")
    italy = nation_by_key("eqit")
    curves = {curve.label: curve.values for _index, curve in plotting.share_curves([(italy, "EUR"), (italy, "USD")], line, adjusted=True, by_nation=False)}
    own = prices.consumer_prices("it")
    wanted = grew(equities.published("it")) / grew(own)
    check("Italy's index in its own currency goes by Italy's prices before 1999, not Germany's", abs(grew(curves["Italian shares in EUR, inf. adj."]) / wanted - 1) < 0.02, (grew(curves["Italian shares in EUR, inf. adj."]), wanted))
    in_usd, in_one = equities.in_currency("it", "USD"), equities.in_currency("it", "EUR", all_in_one=True)
    check("all in EUR, Italy's goes through the lira's rate to the mark", abs(grew(in_one) / grew(in_usd) - 1) < 1e-9 and grew(in_one) < 0.5 * grew(equities.published("it")), (grew(in_one), grew(equities.published("it"))))
    after = equities.published("it").loc[DAY("1999-01-01"):]
    check("from 1999 it is as published, and Germany's always is", (in_one.loc[after.index] / after - 1).abs().max() < 1e-12 and equities.in_currency("de", "EUR", all_in_one=True).equals(equities.share_index("de")))
    check("the euro area's all in EUR begins in 1999", equities.in_currency("eu", "EUR", all_in_one=True).index[0] == DAY("1999-01-01") and equities.in_currency("eu", "EUR").index[0] == DAY("1986-12-01"))
    months = pd.date_range("1987-01-01", "1988-12-01", freq="MS")
    rising = pd.Series(100 * 1.15 ** np.arange(len(months)), index=months)
    with mock.patch.object(real_fx, "currency_prices", lambda _currency: rising):
        done, _real = real_fx.adjusted_by_own_prices({"m": real_fx.Priced("MXN", rising, "", True)}, DAY("1988-12-31"))
    check("a month's average goes by its own month's prices: an index that rises as they do stands still", (done["m"] / done["m"].iloc[0] - 1).abs().max() < 1e-9 and list(done["m"].index) == list(months), done["m"].iloc[[0, 5, -1]].tolist())
    days = pd.date_range("2016-12-29", "2020-12-31", freq="B")
    monthly = equities.published("us")
    daily = pd.Series(monthly.reindex(days, method="ffill").to_numpy() * (1 + 0.1 * (days.day.to_numpy() / 31 - 0.5)), index=days)  # the same market, each month rising through its days
    private = private_data.PRIVATE_INDEXES[0]
    with mock.patch.object(private_data, "in_currency", lambda _index, _currency, _until=None: daily):
        beside = {index.key: curve.values for index, curve in plotting.share_curves([(nation_by_key("equs"), "USD"), (private, "USD")], config("--nations:us --compare:shares -s:2015-01-01 -e:2020-12-31"), adjusted=False, by_nation=True)}
    mean = beside[private.key].loc["2020-06"].mean() / beside["equs"].loc[DAY("2020-06-01")]
    check("a daily index beside monthly ones: at 100 on its first whole month's average, so the same market stands alike", abs(float(beside[private.key].loc["2017-01"].mean()) - 100) < 1e-9 and abs(beside["equs"].loc[DAY("2017-01-01")] - 100) < 1e-9 and abs(mean - 1) < 0.02, mean)
    peso, real = "Mexican shares in USD", "Canadian shares in CAD, inf. adj."
    early, late = config("--nations:mx,us -s:1980"), config("--nations:mx,us -s:2015")
    names = {(name, when): export._acknowledged([(name, "index")], chosen, "") for name in (peso, "Mexican shares in MXN", "U.S. shares in MXN", "Mexican shares in MXN, inf. adj.") for when, chosen in (("early", early), ("late", late))}
    bank = {each for each, words in names.items() if "Banco de" in words}
    check("Banco de México named where its peso rate or its prices are in a share line", bank == {(peso, "early"), ("U.S. shares in MXN", "early"), ("Mexican shares in MXN, inf. adj.", "early"), ("Mexican shares in MXN, inf. adj.", "late")}, bank)
    titles = {unit: compare._titles([], "rshares", late, in_one=unit)[0].partition(" compared")[0] for unit in ("XAU", "USD")}
    check("compared in gold nothing is adjusted, nor is it said; in dollars it is", titles == {"XAU": "Share Prices in Gold", "USD": "Inflation Adjusted Share Prices in USD"}, titles)
    check("a share line adjusted for inflation is said to be worked out, another not", "share prices adjusted" in export._said_worked_out([(real, "index")], late, "") and "share prices adjusted" in export._said_worked_out([("S&P 500 in USD, inf. adj.", "index")], late, "") and not export._said_worked_out([(peso, "index")], late, ""))


def check_figures() -> None:
    print("-- the indexes, from the baked files")
    given = {key: equities.published(key) for key in equities.AREAS}
    drawn = {key: equities.share_index(key) for key in equities.AREAS}
    check("an index of every nation, the euro area's in the European Union's place", list(equities.AREAS) == [nation.key for nation in TRUE_NATIONS] and equities.AREAS["eu"] == "EA20")
    check("each above zero, by months, in order", all(series.index.is_monotonic_increasing and series.index.is_unique and (series > 0).all() and (series.index.day == 1).all() for series in drawn.values()))
    firsts = {"cdn": "1956-01", "us": "1957-01", "uk": "1957-12", "de": "1960-01", "fr": "1955-01", "jp": "1959-01", "se": "1950-01", "eu": "1986-12", "ro": "1997-09", "cn": "1999-01"}
    check("known first months", all(f"{drawn[key].index[0]:%Y-%m}" == month for key, month in firsts.items()), {key: f"{drawn[key].index[0]:%Y-%m}" for key in firsts})
    check("Brazil's from 1993-01, India's from 1973-04, the scale lost before them", f"{drawn['br'].index[0]:%Y-%m}" == "1993-01" and f"{drawn['in'].index[0]:%Y-%m}" == "1973-04"
          and given["br"].loc["1993-01-01"] > 60 * given["br"].loc["1992-12-01"] and given["in"].loc["1973-04-01"] < 0.52 * given["in"].loc["1973-03-01"])
    check("South Africa's without 1965-09 alone", list(given["za"].index.difference(drawn["za"].index)) == [DAY("1965-09-01")])
    check("the others' whole", all(len(given[key]) == len(drawn[key]) for key in drawn if key not in ("br", "in", "za")))
    moves = {key: float((series / series.shift()).dropna().pipe(lambda ratio: ratio.where(ratio > 1, 1 / ratio)).max()) for key, series in drawn.items()}
    check("no other month moves by three times or more", max(moves.values()) < 3.0, {key: round(moves[key], 2) for key in sorted(moves, key=moves.get)[-3:]})
    check("the End: nothing after it", equities.share_index("us", DAY("1999-06-15")).index[-1] == DAY("1999-06-01"))
    said = [equities.left_out(key, DAY(start), DAY(end)) for key, start, end in (
        ("br", "1985-01-01", "2020-01-01"), ("br", "1993-01-01", "2020-01-01"), ("br", "1970-01-01", "1975-01-01"), ("in", "1960-01-01", "2020-01-01"),
        ("za", "1960-01-01", "2020-01-01"), ("za", "1966-01-01", "2020-01-01"), ("us", "1950-01-01", "2020-01-01"))]
    check("the log's words where the window holds what is left out, and nothing else", "1992-12, which stand on another scale" in said[0] and "1973-03" in said[3] and said[4] == "of 1965-09, a misprint of the source's"
          and [bool(words) for words in said] == [True, False, False, True, True, False, False], said)
    with mock.patch.object(equities, "read_series", return_value=None):
        gone = raised(lambda: equities.published("us"))
    check("one not in the program's history: said in words", "not in the program's history" in gone, gone)


def flat_months(currency: str, months: pd.DatetimeIndex, _until=None) -> pd.Series:
    """One rate in every month; a euro nation's money (``fx.money_of``) before 1999 at its own currency's published months."""
    code, _colon, key = currency.partition(":")
    flat = pd.Series(FLAT[code], index=months)
    return flat.where(flat.index >= fx.EURO_FROM, fx.own_before_euro(key).values.reindex(months)) if key else flat


def check_currencies() -> None:
    print("-- an index in another currency")
    with mock.patch.object(equities, "monthly_per_usd", side_effect=flat_months):
        own, canadian, golden, franc, euro, punt = (equities.in_currency(key, currency) for key, currency in (("us", "USD"), ("us", "CAD"), ("cdn", "XAU"), ("fr", "USD"), ("eu", "USD"), ("ie", "USD")))
        mark = equities.in_currency("de", "USD")
        shown = equities.in_currency("fr", "EUR")
    given = {key: equities.share_index(key) for key in ("us", "cdn", "fr", "eu", "ie", "de")}
    check("in its own currency, as published", own.equals(given["us"]) and shown.equals(given["fr"]))
    check("in another, times the month's rate", ((canadian / given["us"] - 1.25).abs() < 1e-12).all() and len(canadian) == len(given["us"]))
    check("in gold, ounces", ((golden / given["cdn"] - 0.001 / 1.25).abs() < 1e-12).all())
    frank, irish = read_series(fx.G5_BAKED_SOURCE, "EXFRUS"), read_series(fx.G5_BAKED_SOURCE, "EXUSIR")
    day = DAY("1980-06-01")
    check("France's before 1999 by the franc, over its fixed factor", abs(float(franc.loc[day]) - float(given["fr"].loc[day]) / (float(frank.loc[day]) / 6.55957)) < 1e-9, float(frank.loc[day]))
    check("... from the franc's first month, 1971, and by the euro from 1999", franc.index[0] == DAY("1971-01-01") and abs(float(franc.loc["1999-01-01"]) - float(given["fr"].loc["1999-01-01"]) / 0.8) < 1e-9)
    check("Ireland's by the pound, dollars a unit", abs(float(punt.loc[day]) - float(given["ie"].loc[day]) * float(irish.loc[day]) * 0.787564) < 1e-9, float(irish.loc[day]))
    check("Germany's by the program's own euro of those years, its mark", len(mark) == len(given["de"]))
    check("the euro area's in another currency from 1999 alone", euro.index[0] == equities.EURO_FROM and given["eu"].index[0] < equities.EURO_FROM)
    last = {key: (1 / float(read_series(fx.G5_BAKED_SOURCE, series).iloc[-1]) if inverted else float(read_series(fx.G5_BAKED_SOURCE, series).iloc[-1])) / factor
            for key, (series, inverted, factor) in equities.OWN_CURRENCY.items()}
    check("every one of the eight at the euro's own rate at its end, 1998-12, within 0.1 %", max(last.values()) / min(last.values()) < 1.001
          and all(read_series(fx.G5_BAKED_SOURCE, series).index[-1] == DAY("1998-12-01") for series, _inverted, _factor in equities.OWN_CURRENCY.values()), {key: round(1 / value, 4) for key, value in last.items()})
    check("a euro nation without a currency of its own in the list: Germany alone", {nation.key for nation in TRUE_NATIONS if nation.currency == "EUR"} - set(equities.OWN_CURRENCY) == {"de"})
    days = pd.Series([1.0, 3.0, 5.0], index=pd.to_datetime(["2020-01-10", "2020-01-20", "2020-02-03"]))
    with mock.patch.object(fx, "units_per_usd_history", return_value=days):
        rate = fx.monthly_per_usd("CAD", pd.DatetimeIndex(["2020-01-01", "2020-02-01"]))
    check("a month's rate is the average of its days", rate.tolist() == [2.0, 5.0], rate.tolist())


def curves(line: str, by_nation: bool = False, adjusted: bool = False) -> tuple[list, str]:
    """``share_curves`` of every index ``line`` ticks, in the currencies its chart shows it in, at the flat rates."""
    drawn = config(line)
    drawn = replace(drawn, start=drawn.start or DAY("2000-01-01"), end=drawn.end if "--e:" in line else DAY("2026-09-30"))
    wanted = [(index, currency) for index in EQUITIES if getattr(drawn, index.show_field) for currency in ((index.currency,) if by_nation else drawn.fx_reference(index.key)[1])]
    with mock.patch.object(equities, "monthly_per_usd", side_effect=flat_months), mock.patch.object(plotting, "fred_ahead_for"):
        return silently(lambda: [curve for _index, curve in plotting.share_curves(wanted, drawn, adjusted=adjusted, by_nation=by_nation)])


def check_lines() -> None:
    print("-- the lines of a chart")
    (one,), _said = curves("--eq:ca -s:2000")
    check("one line, at 100 on the window's first month, in its nation's colour", one.values.loc["2000-01-01"] == 100.0 and one.style["color"] == COMPARE_COLOURS["cdn"]
          and one.label == "Canadian shares in CAD" and one.axis_label == "Share Prices (2000-01-01 = 100, Log Scale)", (one.label, one.axis_label))
    two, _said = curves("--na:ca,us --eq:ca -s:2000-02-15")
    check("two currencies: two lines in their colours, at 100 on one date, the first month after Start", [curve.style["color"] for curve in two] == [FX_COLOURS["CAD"], FX_COLOURS["USD"]]
          and all(abs(float(curve.values.loc["2000-03-01"]) - 100) < 1e-9 for curve in two) and [curve.label for curve in two] == ["Canadian shares in CAD", "Canadian shares in USD"], [curve.label for curve in two])
    late, _said = curves("--na:us --eq:ea -s:1990")
    check("one beginning later: both at 100 on the first date both have", late[0].values.index[0] == DAY("1986-12-01") and all(abs(float(curve.values.loc["1999-01-01"]) - 100) < 1e-9 for curve in late)
          and "1999-01-01 = 100" in late[0].axis_label, late[0].axis_label)
    several, said = curves("--eq:br,ro,za -s:1960", by_nation=True)
    check("several nations: each its nation's colour, at 100 on the last one's first month; the log says what is left out", [curve.style["color"] for curve in several] == [COMPARE_COLOURS[key] for key in ("za", "br", "ro")]
          and all(abs(float(curve.values.loc["1997-09-01"]) - 100) < 1e-9 for curve in several) and said.count("are left out") == 2, said)
    (master,), _said = curves("--na:ca,us,jp --eq:jp --master:USD -s:2000")
    check("under a master, in it alone, the axis naming it", master.label == "Japanese shares in USD" and master.axis_label.startswith("Share Prices in "), master.axis_label)
    gone, said = curves("--eq:ro -s:1980 --e:1990")
    check("nothing by the End: a warning, no line", not gone and "no figure of Romanian shares in RON by the End; it is not drawn" in said, said)


def check_rules() -> None:
    print("-- when each is drawn, and what it is not")
    check("thirty, after the commodities, in the nations' order", [index.shares_of for index in EQUITIES] == [nation.key for nation in TRUE_NATIONS] and tuple(nation for nation in NATIONS if not nation.company)[-len(EQUITIES):] == EQUITIES and len(EQUITIES) == 30)
    codes = [code for nation in NATIONS for code in nation.codes]
    check("no code names two", len(codes) == len(set(codes)))
    check("off by default", not any(getattr(PlotConfig(), index.show_field) for index in EQUITIES))
    check("by a nation's codes, as --nations takes them, and by its own", all(config(line).nations_drawn == config("--eq:ca,us,ea").nations_drawn for line in ("--equities:can,usa,eu", "--eq:eqca,equs,eqea", "--eq:US,EA,CDN", "--equi:ea,us,ca"))
          and [nation.key for nation in config("--eq:ca,us,ea").nations_drawn] == ["eqca", "equs", "eqea"])
    check("with the nations and the commodities named", [nation.key for nation in config("--na:ca --comm:gold --eq:de").nations_drawn] == ["cdn", "xau", "eqde"])
    refused = {
        "--eq:xx": "xx is not the code of a nation with a share-price index", "--eq:gold": "gold is not the code", "--eq:": "empty --equities list", "--equities": "needs a value", "--eqca": "--equities:ca",
        "--eqca:max:5": "--eqca:top and --eqca:bottom set it", "--eqca:top:USD500": "a number as its axis writes it", "--eqca:top:50%": "a number as its axis writes it", "--eqca:top:10 --eqca:bottom:20": "bottom must be less than top",
        "--master:eqca": "names no currency", "--comm:eqca": "not one of the commodities", "--na:ca,us --com:fx --base:eqca": "is no base", "--na:ca,us --com:shares --base:eqca": "is no base; name the nation (ca)",
    }
    said = {line: raised(lambda line=line: config(line)) for line in refused}
    for line, words in refused.items():
        check(f"{line} refused", words in said[line], said[line][:110])
    check("its own limits, plain numbers; every chart's are the amounts'", (config("--eq:ca --eqca:top:500 --eqca:bottom:50").for_nation("eqca").macro_top, config("--eq:ca --eqca:bottom:1,000").for_nation("eqca").macro_bottom) == (500.0, 1000.0)
          and config("--na:ca --eq:ca --debt --top:20t").for_nation("eqca").macro_top is None)
    whole = config("--na:ca,us,jp --eq:ca --debt --gdp --interest --yield --policy --cpi -r").for_nation("eqca")
    check("its chart draws no amount, no yield and no other curve", not whole.has_macro_series and not whole.has_left_axis_series and not whole.price_index)
    quoted = {line: config(line).fx_reference("eqca")[1] for line in ("--eq:ca", "--na:ca,us --eq:ca", "--na:us,jp --eq:ca", "--na:us --eq:ca --comm:gold", "--na:us --eq:ca --comm:gold --treat", "--na:ca,us --eq:ca --master:USD", "--na:de,fr --eq:ca,us")}
    check("its own currency first, then each nation's ticked; a commodity under --treat alone; the master alone",
          list(quoted.values()) == [("CAD",), ("CAD", "USD"), ("CAD", "USD", "JPY"), ("CAD", "USD"), ("CAD", "USD", "XAU"), ("USD",), ("CAD", "EUR")], quoted)
    check("an index is no currency: off the others' charts, the rates compared and the commodities'", config("--na:ca,us --eq:jp --fx").fx_reference("cdn") == ("CAD", ("USD",))
          and [nation.key for nation in config("--na:ca,us --eq:jp --comm:gold --treat").as_currencies] == ["cdn", "us", "xau"] and list(compare._fx_currencies(config("--na:ca,us --eq:jp --com:fx"), "USD")) == ["CAD"],
          (config("--na:ca,us --eq:jp --fx").fx_reference("cdn"), compare._fx_currencies(config("--na:ca,us --eq:jp --com:fx"), "USD")))
    check("“Also treat as currency” acts on it with one commodity ticked", config("--eq:ca --comm:gold").as_currency_brings_nothing is None and config("--comm:gold").as_currency_brings_nothing is not None)
    check("no price of the moment, so nothing for a refresh to bring", config("--eq:ca").quoted_columns("eqca") == () and config("--eq:ca").refresh_brings_nothing is not None)
    titles = {(currencies, adjusted): plotting.shares_title(SHARES_METADATA[key], currencies, adjusted) for key, currencies, adjusted in (
        ("eqca", ("CAD",), False), ("eqgb", ("GBP", "CAD", "XAU"), False), ("eqea", ("EUR",), True), ("eqca", (), False))}
    check("the titles", list(titles.values()) == ["Canadian Share Price Index in CAD", "UK Share Price Index in GBP, CAD & Gold", "Inflation Adjusted Euro Area Share Price Index in EUR", "Canadian Share Price Index: no figure in the window"], list(titles.values()))
    basis = {line: redraw.basis(config(line), "eqca") for line in ("--na:ca,us --eq:ca", "--na:ca,us --eq:ca --com:debt", "--na:ca,us --eq:ca --us:top:20t", "--na:ca,us --eq:ca --eqca:top:500", "--na:ca,us,jp --eq:ca")}
    same, compared, elsewhere, limited, more = basis.values()
    check("drawn again for its own limit and another currency, not for the comparison's or another nation's choice", same == compared == elsewhere and limited != same and more != same)


def check_comparison() -> None:
    print("-- the share prices compared")

    def of(line: str) -> tuple[list[str], str]:
        import matplotlib
        matplotlib.use("Agg")
        from matplotlib.figure import Figure
        own = replace(config(line), start=DAY("2000-01-01"), end=DAY("2026-09-30"))
        with mock.patch.object(equities, "monthly_per_usd", side_effect=flat_months), mock.patch.object(plotting, "fred_ahead_for"):
            (drawn, _axis, one), _said = silently(lambda: compare._draw_shares(Figure().add_subplot(), own, own))
        return [each.handles[0].get_label() for each in drawn], one

    found = {line: of(line) for line in ("--na:ca,us --com:shares", "--na:ca,us --eq:jp --com:shares", "--eq:ca,ea --com:shares", "--na:eu --com:shares", "--na:ca,us --com:shares --base:us", "--na:ca,us,jp --com:shares --master:CAD", "--na:ca,us --eq:ca --com:shares")}
    own = [([f"{name} shares in {unit}" for name, unit in each], one) for each, one in (
        ((("Canadian", "CAD"), ("U.S.", "USD")), ""), ((("Canadian", "CAD"), ("U.S.", "USD"), ("Japanese", "JPY")), ""), ((("Canadian", "CAD"), ("Euro area", "EUR")), ""), ((("Euro area", "EUR"),), ""),
        ((("Canadian", "USD"), ("U.S.", "USD")), "USD"), ((("Canadian", "CAD"), ("U.S.", "CAD"), ("Japanese", "CAD")), "CAD"), ((("Canadian", "CAD"), ("U.S.", "USD")), ""))]
    for (line, drawn), wanted in zip(found.items(), own):
        check(f"{line}: {', '.join(wanted[0])}", drawn == wanted, "" if drawn == wanted else drawn)
    acts = {line: config(line).compared_in_master for line in ("--na:ca,us --com:shares --master:USD", "--na:de,fr --com:shares", "--na:ca,us --com:shares --base:us", "--na:ca --eq:us --com:rshares")}
    check("a master acts where two currencies are compared and no base is chosen", list(acts.values()) == [True, False, False, True], acts)


def on_nation(line: str, key: str) -> tuple[tuple, str]:
    """The share curve of nation ``key``'s own chart (--stocks, batch 25) under ``line``, at the flat rates; and the log."""
    drawn = config(line)
    drawn = replace(drawn, start=drawn.start or DAY("2000-01-01"), end=DAY("2026-09-30")).for_nation(key)
    with mock.patch.object(equities, "monthly_per_usd", side_effect=flat_months), mock.patch.object(plotting, "fred_ahead_for"):
        return silently(lambda: plotting._nation_shares(key, drawn))


def check_on_nations() -> None:
    print("-- on a nation's own chart (batch 25)")
    check("off by default; at least --sto; --share is a company's", not PlotConfig().share_prices and all(config(line).share_prices for line in ("--stocks", "--stock", "--sto"))
          and not config("--share").share_prices and config("--share").company_price and "needs a value" in raised(lambda: config("--st")), raised(lambda: config("--st"))[:90])
    alone = config("--na:ca,us --stocks")
    check("a series: named alone, drawn alone, and a chart of something", not alone.has_left_axis_series and not alone.has_macro_series and alone.draws_a_curve)
    for key, line, label in (("cdn", "--na:ca,us --stocks -s:2000", "Canadian shares in CAD"), ("fr", "--na:fr --stocks -s:1980", "French shares in EUR"), ("eu", "--na:eu --stocks -s:1990", "Euro area shares in EUR")):
        (one,), _said = on_nation(line, key)
        index = next(index for index in EQUITIES if index.shares_of == key)
        (own,), _said = curves(f"--eq:{index.codes[0]} {line.split()[-1]}")
        check(f"{label}: the line its own chart draws, at 100 on the window's first month, in the curve's own colour", one.label == label and one.values.equals(own.values)
              and one.values.loc[one.values.index >= config(line).start].iloc[0] == 100.0 and one.style == own.style | NATION_SHARES_STYLE, (one.label, one.style))
        check("... titled", one.title == ("Euro Area Share Price Index" if key == "eu" else "Share Price Index"), one.title)
    check("none without it, nor on a share index's or a commodity's chart", on_nation("--na:ca --debt", "cdn")[0] == () and config("--na:ca --eq:ca --comm:gold --stocks").shares_currency("eqca") == ""
          and config("--na:ca --eq:ca --comm:gold --stocks").shares_currency("xau") == "")
    published = on_nation("--na:ca,us --stocks -s:2000", "cdn")[0][0].values
    (master,), _said = on_nation("--na:ca,us --stocks --master:USD -s:2000", "cdn")
    check("a master currency with the share prices alone: Canada's in it, the U.S.' as published", master.label == "Canadian shares in USD" and master.axis_label.startswith("Share Prices in ")
          and on_nation("--na:ca,us --stocks --master:USD -s:2000", "us")[0][0].label == "U.S. shares in USD", master.axis_label)
    check("... under % of GDP too, where it acts on them alone", on_nation("--na:ca,us --stocks --debt -r --master:USD -s:2000", "cdn")[0][0].label == "Canadian shares in USD"
          and config("--na:ca,us --stocks --debt -r --master:USD").master_for("cdn") is None)
    acts = {line: config(line).master_brings_nothing for line in ("--na:ca,us --stocks", "--na:ca --stocks", "--na:de,fr --stocks", "--na:ca,us --yield")}
    check("... and brings nothing for one nation, for one currency, or with none drawn", [why is None for why in acts.values()] == [True, False, False, False] and "share prices" in acts["--na:ca,us --yield"], acts)
    check("... with a master no chart drawn is in, its own", config("--na:ca,us --stocks --master:JPY").shares_currency("cdn") == "CAD")
    for line in ("--na:ca --stocks --debt -r -s:2000", "--na:ca --stocks --debt -p -s:2000", "--na:ca --stocks --debt --own -s:2000"):
        check(f"{line}: as published", on_nation(line, "cdn")[0][0].values.equals(published))
    flat = pd.Series(1.0, index=pd.date_range("1950-01-01", "2026-09-01", freq="MS"))
    double = pd.Series([1.0 if month < DAY("2010-01-01") else 2.0 for month in flat.index], index=flat.index)
    with mock.patch("ratesplot.real_fx.consumer_prices", side_effect=lambda key, **_kind: double if key == "cdn" else flat):
        (real,), _said = on_nation("--na:ca --stocks --constant -s:2000", "cdn")
    check("Inflation adjusted with the share prices alone: over the nation's consumer prices, so named", real.label == "Canadian shares in CAD, inf. adj." and real.title == "Inflation Adjusted Share Price Index"
          and abs(float(real.values.loc["2020-01-01"]) / float(published.loc["2020-01-01"]) - 0.5) < 1e-9 and real.values.loc["2000-01-01"] == 100.0, (real.label, real.title))
    with mock.patch("ratesplot.real_fx.consumer_prices", side_effect=lambda key, **_kind: double if key == "cdn" else flat), \
         mock.patch("ratesplot.real_fx.currency_prices", side_effect=lambda code, **_kind: double * double if code == "USD" else flat):
        (converted,), _said = on_nation("--na:ca,us --stocks --master:USD --constant -s:2000", "cdn")
    check("... in a master currency, over that currency's consumer prices, not its nation's", converted.label == "Canadian shares in USD, inf. adj."
          and abs(float(converted.values.loc["2020-01-01"]) / float(master.values.loc["2020-01-01"]) - 0.25) < 1e-9, float(converted.values.loc["2020-01-01"]) / float(master.values.loc["2020-01-01"]))
    (in_gold,), said = on_nation("--na:ca --stocks --comm:gold --master:XAU --constant -s:2000", "cdn")
    check("... in gold, which has none: as it is, and the log says so", in_gold.label == "Canadian shares in oz Gold" and "has no consumer prices" in said
          and in_gold.values.equals(on_nation("--na:ca --stocks --comm:gold --master:XAU -s:2000", "cdn")[0][0].values), said)
    with mock.patch.object(plotting, "consumer_prices", return_value=flat) as read:
        alone = plotting._consumer_prices("cdn", replace(config("--na:ca --stocks --constant -s:2000"), end=DAY("2026-09-30")))
        check("... and no index read for the amounts where none is drawn, nor a word of them", alone == (None, None) and not read.called)
        beside = silently(lambda: plotting._consumer_prices("cdn", replace(config("--na:ca --stocks --debt --constant -s:2000"), end=DAY("2026-09-30"))))[0]
        check("... read beside an amount", beside[0] is not None and read.call_count == 1, read.call_count)
    short = replace(config("--na:ca --stocks -s:2026-12-05"), end=DAY("2026-12-20")).for_nation("cdn")
    (none,), said = silently(lambda: plotting._nation_shares("cdn", short))
    titled = lambda chosen: plotting.CDN.title_for(yields_drawn=False, macro_keys_drawn=(), config=chosen)  # noqa: E731
    check("a window with no month in it: the log says so, and the title doesn't say that nothing is ticked", "no figure in the window; not drawn" in said
          and titled(short) == "Canada: no figure in the window" and titled(config("--na:ca --no-yields --no-debt")) == "Canada: no series selected", (said, titled(short)))
    check("... the exchange rates' own box leaves it as published", on_nation("--na:ca,us --stocks --fx:real -s:2000", "cdn")[0][0].values.equals(published))
    idle = {line: set(options.idle_options(False, False, False, shares=shares)) for line, shares in (("none", False), ("shares", True))}
    check("with it alone: inflation adjusted and the segments live, the other measures, the limits, daily values and projections greyed",
          idle["none"] - idle["shares"] == {"constant", "regression", "regression-tolerance"} and {"per-capita", "relative", "top", "bottom", "daily", "projections"} <= idle["shares"], idle["none"] - idle["shares"])
    beside = "beside debt, GDP, interest, --listed or --payments"
    refused = {"--stocks --cpi --debt": f"--cpi and --stocks cannot both be drawn {beside}", "--stocks --fx --pop": "--population, --stocks and --fx cannot all be drawn", "--stocks --fx --gdp": f"--stocks and --fx cannot both be drawn {beside}",
               "--stocks --fx --pop --cpi": "leave two out", "--stocks --fx --pop --cpi --debt": "leave three out"}
    said = {line: raised(lambda line=line: config(line)) for line in refused}
    for line, words in refused.items():
        check(f"{line}: refused, two kinds of unit at most", words in said[line], said[line][:160])
    check("two kinds drawn, the share prices the inner or the outer", all(config(line).share_prices for line in ("--stocks --cpi", "--stocks --pop", "--stocks --fx", "--stocks --debt --gdp --listed")))
    ticked = dict.fromkeys(("debt", "cpi", "population", "stocks", "fx"), True)
    unticked = {(name, *off): options.excluded_curves(name, ticked | dict.fromkeys(off, False)) for name, *off in (
        ("stocks", "cpi", "population"), ("stocks", "cpi", "fx"), ("fx", "cpi", "population"), ("debt", "cpi", "population"), ("population", "debt", "cpi"), ("cpi",))}
    check("a third kind ticked unticks the outermost of the others: the rates, then the share prices, then the population", list(unticked.values()) == [("fx",), ("population",), ("stocks",), ("fx",), ("fx",), ("fx", "stocks", "population")], unticked)
    dated = lambda line: replace(config(line), start=DAY("2000-01-01"), end=DAY("2026-09-30"))  # noqa: E731
    bases = {line: [redraw.basis(dated(line), key) for key in ("cdn", "us", "eqca", "compare")] for line in (
        "--na:ca,us --eq:ca --com:debt --debt -r", "--na:ca,us --eq:ca --com:debt --debt -r --stocks", "--na:ca,us,jp --eq:ca --com:debt --debt -r --stocks --master:USD")}
    without, drawn_too, in_usd = bases.values()
    check("ticked, the nations' charts drawn again and no other; a master, Canada's and not the U.S.'", [a == b for a, b in zip(without, drawn_too)] == [False, False, True, True]
          and drawn_too[0] != in_usd[0] and drawn_too[1] == in_usd[1], [a == b for a, b in zip(without, drawn_too)])


def main() -> int:
    for part in (check_reader, check_figures, check_currencies, check_lines, check_rules, check_comparison, check_on_nations):
        part()
    with mock.patch.object(equities, "monthly_per_usd", side_effect=flat_months), mock.patch.object(plotting, "fred_ahead_for"):
        check_reviewed()
    print(f"[equities] {sum(RESULTS)} of {len(RESULTS)} checks passed")
    return 0 if all(RESULTS) else 1


if __name__ == "__main__":
    raise SystemExit(main())
