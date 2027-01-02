#!/usr/bin/env python3
"""Check U.S. debt and interest at the prices each level of government pays (--constant:own, 58.2), with no network.

* the index by the month (``level_prices.by_month``) on made-up figures: each quarter's for its three months and each
  year's for its twelve; filled in, each at its middle with the straight line between; the years scaled to meet the
  quarters, so that one baked on another base makes no step;
* the files as baked: every series, its span, no gap, a year's quarters averaging to its yearly figure;
* the sum (``measures.in_constant_prices``) on a made-up chart: each level by its own index, the states' and the local
  governments' by the two together's, the aggregates by all government's, GDP by consumer prices, all at the middle month
  of the last quarter on or before the End; an End before the first index: consumer prices, with a warning;
* who has it: the United States' chart alone, debt or interest drawn; the comparison and the other nations drawn the same;
* the option: spelled, refused, written back, greyed with its reason; a saved file's sentence; no request made.

    python tools/check_level_prices.py

Exit status 0 only if every check passes.
"""
from __future__ import annotations

import contextlib
import io
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from ratesplot import baked, compare, export, frontend, http, level_prices, measures, redraw  # noqa: E402
from ratesplot.cli import parse_args  # noqa: E402
from ratesplot.config import CDN, DATE_COLUMN, GENERAL_LEVEL, US, component_column  # noqa: E402
from ratesplot.options import choices_from_config, command_line_tokens, own_prices_idle_reason  # noqa: E402

results: list[bool] = []
_EIGHTEEN_YEARS = {GENERAL_LEVEL: 12.444, "f": 12.466, "n": 11.673}  # 1929 to 1946 added up, over 1947
# The yearly indexes before the quarters begin, each year's over its 1947 (the same whatever the base): FRED's own files of 2027-01-02.
_BEFORE_1947 = {
    GENERAL_LEVEL: {1929: 0.6999, 1933: 0.6009, 1939: 0.6808, 1942: 0.7253, 1945: 0.7230, 1946: 0.9168},
    "f": {1929: 0.6632, 1933: 0.6027, 1939: 0.7100, 1942: 0.7230, 1945: 0.7098, 1946: 0.9293},
    "n": {1929: 0.6387, 1933: 0.5409, 1939: 0.5975, 1942: 0.7034, 1945: 0.8119, 1946: 0.8891},
}
DAY = pd.Timestamp


def check(name: str, ok: bool, detail: object = "") -> None:
    results.append(bool(ok))
    print(f"{'ok  ' if ok else 'FAIL'} {name}" + (f"  [{detail}]" if detail != "" and not ok else ""), flush=True)


def config_of(*tokens: str):
    return parse_args(["--no-gui", *tokens])


def quietly(call, *args, **kwargs):
    """``call``'s answer and what it said."""
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        found = call(*args, **kwargs)
    return found, said.getvalue()


def check_months() -> None:
    print("-- the index by the month")
    years = pd.Series([10.0, 20.0, 40.0], index=pd.DatetimeIndex(["1945-01-01", "1946-01-01", "1947-01-01"]))
    quarters = pd.Series([38.0, 39.0, 41.0, 42.0, 45.0], index=pd.date_range("1947-01-01", periods=5, freq="QS"))
    steps = level_prices.by_month(years, quarters, filled=False)
    check("each year's for its twelve months, each quarter's for its three, to the last one's third", len(steps) == 24 + 15 and set(steps["1946"]) == {20.0} and list(steps["1947-04":"1947-07"]) == [39.0, 39.0, 39.0, 41.0]
          and steps.index[-1] == DAY("1948-03-01"), steps.tail(4).to_dict())
    line = level_prices.by_month(years, quarters, filled=True)
    # By hand: a year's middle lies between June and July, so 1946-06 is half a month before it, on the line from 1945's.
    wanted = {"1945-01-01": 10.0, "1945-12-01": 10 + 10 * 5.5 / 12, "1946-06-01": 20 - 10 * 0.5 / 12, "1947-02-01": 38.0, "1947-03-01": 38 + 1 / 3, "1947-08-01": 41.0, "1948-02-01": 45.0}
    check("filled in: each at its middle, the straight line between, the first held before its own, to the last one's middle month",
          all(abs(line[DAY(day)] - value) < 1e-9 for day, value in wanted.items()) and line.index[-1] == DAY("1948-02-01"), {day: float(line[DAY(day)]) for day in wanted})
    between = line[DAY("1947-01-01")]
    check("... from the last year's middle to the first quarter's", 20 < line[DAY("1946-12-01")] < between < 38, (float(line[DAY("1946-12-01")]), float(between)))
    other = level_prices.by_month(years * 1.25, quarters, filled=False)
    check("years on another base: scaled to meet the quarters, the same index", np.allclose(other, steps), (float(other.iloc[0]), float(steps.iloc[0])))
    check("the middle months: June, and each quarter's second", list(level_prices._middles(years, quarters)) == [DAY(day) for day in ("1945-06-01", "1946-06-01", "1947-02-01", "1947-05-01", "1947-08-01", "1947-11-01", "1948-02-01")])


def check_files() -> None:
    print("-- the files")
    for level, codes in level_prices.LEVEL_PRICE_SERIES.items():
        quarters, years = (baked.read_series("fred", code) for code in codes)
        whole = quarters is not None and years is not None and quarters.notna().all() and years.notna().all()
        check(f"{level}: every quarter from 1947 and every year from 1929, none blank", whole and list(quarters.index) == list(pd.date_range("1947-01-01", quarters.index[-1], freq="QS"))
              and list(years.index) == list(pd.date_range("1929-01-01", years.index[-1], freq="YS")))
        mean = quarters.groupby(quarters.index.year).agg(["mean", "count"])
        apart = (mean.loc[mean["count"] == 4, "mean"] / years.set_axis(years.index.year) - 1).dropna().abs()
        check(f"{level}: each year's four quarters average to its yearly figure within 0.05 %", len(apart) >= 78 and apart.max() < 5e-4, float(apart.max()))
    for level, shares in _BEFORE_1947.items():
        years = baked.read_series("fred", level_prices.LEVEL_PRICE_SERIES[level][1])
        found = {year: float(years[f"{year}-01-01"] / years["1947-01-01"]) for year in shares}
        total = float(years.loc[:"1946"].sum() / years["1947-01-01"])
        check(f"{level}: the years before 1947 as the Bureau gives them, beside its 1947, and the eighteen of them together", all(abs(found[year] / share - 1) < 0.01 for year, share in shares.items()) and abs(total / _EIGHTEEN_YEARS[level] - 1) < 0.002, (found, total))
    rise = {level: float(baked.read_series("fred", codes[0])["2026-07-01"] / baked.read_series("fred", codes[0])["1947-01-01"]) for level, codes in level_prices.LEVEL_PRICE_SERIES.items()}
    check("since 1947 state and local prices rose most, federal least, all government's between", rise["f"] < rise[GENERAL_LEVEL] < rise["n"], rise)


def check_sum() -> None:
    print("-- the sum")
    dates = pd.DatetimeIndex(["2019-03-31", "2019-06-30", "2019-09-30", "2019-12-31", "2020-02-10"])
    columns = {US.debt_column: 900.0, US.gdp_column: 800.0, US.interest_column: 50.0, **{component_column("debt", letter): value for letter, value in zip("fnpm", (600.0, 300.0, 100.0, 200.0))}, component_column("interest", "f"): 40.0}
    macro = pd.DataFrame({DATE_COLUMN: dates, **{column: value * np.arange(1, 6) for column, value in columns.items()}})
    consumers = pd.Series(np.linspace(100.0, 114.0, 15), index=pd.date_range("2019-01-01", periods=15, freq="MS"))
    paid = {"f": 50.0, "n": 20.0, GENERAL_LEVEL: 30.0}  # each rises by its own tenth a quarter from 2019 Q1
    quarter = lambda start: pd.Series([start * (1 + step / 10) for step in range(5)], index=pd.date_range("2019-01-01", periods=5, freq="QS"))  # noqa: E731
    year = lambda start: pd.Series([quarter(start).iloc[:4].mean()], index=pd.DatetimeIndex(["2019-01-01"]))  # noqa: E731
    by_level = {level: level_prices.by_month(year(start), quarter(start), filled=False) for level, start in paid.items()}
    of = {US.debt_column: GENERAL_LEVEL, US.interest_column: GENERAL_LEVEL, component_column("debt", "f"): "f", component_column("interest", "f"): "f", **{component_column("debt", letter): "n" for letter in "npm"}}
    own = level_prices.OwnPrices({column: by_level[level] for column, level in of.items()}, level_prices._middles(year(1.0), quarter(1.0)))
    end = DAY("2020-02-10")
    found, said = quietly(measures.in_constant_prices, macro, US, consumers, end, own=own)
    check("the month: the middle of the last quarter on or before the End", found.attrs[measures.PRICE_BASE_ATTR] == DAY("2020-02-01") and found.attrs[measures.OWN_PRICES_ATTR] and not said, (found.attrs, said))
    wrong = [column for column in of if not np.allclose(found[column], macro[column] * 1.4 / np.array([1.0, 1.1, 1.2, 1.3, 1.4]))]
    check("each level's debt and interest by its own index, the states and the local governments by theirs together, the aggregates by all government's", not wrong, wrong)
    at = consumers.reindex(pd.DatetimeIndex(["2019-03-01", "2019-06-01", "2019-09-01", "2019-12-01", "2020-02-01"])).to_numpy()
    check("GDP by consumer prices, at the same month's", np.allclose(found[US.gdp_column], macro[US.gdp_column] * consumers["2020-02-01"] / at), found[US.gdp_column].tolist())
    plain, _said = quietly(measures.in_constant_prices, macro, US, consumers, end)
    check("without it: every amount by consumer prices, at the newest month's, and said so", not plain.attrs[measures.OWN_PRICES_ATTR] and plain.attrs[measures.PRICE_BASE_ATTR] == DAY("2020-02-01")
          and np.allclose(plain[US.debt_column], macro[US.debt_column] * consumers["2020-02-01"] / at))
    early, _said = quietly(measures.in_constant_prices, macro.iloc[:4], US, consumers, DAY("2020-01-31"), own=own)
    check("an End in a quarter's first month: the quarter before's middle month, GDP's too", early.attrs[measures.PRICE_BASE_ATTR] == DAY("2019-11-01") and np.allclose(early[US.gdp_column], macro[US.gdp_column][:4] * consumers["2019-11-01"] / at[:4]))
    lag, _said = quietly(measures.in_constant_prices, macro, US, consumers.loc[:"2020-01-01"], end, own=own, published=DAY("2020-01-01"))
    check("consumer prices not out yet for a quarter's middle month: the quarter before's, for both", lag.attrs[measures.PRICE_BASE_ATTR] == DAY("2019-11-01") and np.allclose(lag[US.gdp_column].iloc[:4], macro[US.gdp_column][:4] * consumers["2019-11-01"] / at[:4]), lag.attrs)
    before, said = quietly(measures.in_constant_prices, macro.iloc[:1], US, consumers, DAY("2019-01-20"), own=level_prices.OwnPrices(own.by_column, pd.DatetimeIndex(["2019-02-01"])))
    check("an End before the first of them: consumer prices, with a warning", not before.attrs[measures.OWN_PRICES_ATTR] and "at consumer prices" in said, said)


def check_who() -> None:
    print("-- who has it")
    asked: list[object] = []

    def refuse(*args, **_kwargs):
        asked.append(args)
        raise AssertionError("asked")

    kept = http._cached, http.requests.Session.get
    http._cached, http.requests.Session.get = refuse, refuse
    try:
        with baked.chart_ending(DAY("2020-12-31")):  # as a chart is drawn: GitHub isn't asked for a quarter after its End
            line = ("--na:ca,us", "--debt:fpmn", "--interest", "--gdp", "--constant:own", "-s:1990", "--e:2020-12-31")
            own = {key: quietly(level_prices.own_prices, config_of(*line).for_nation(key), key)[0] for key in ("us", "cdn")}
            check("the United States alone; the levels chosen, federal and state and local", own["cdn"] is None and {id(series) for series in own["us"].by_column.values()} == {id(own["us"].by_column[component_column("debt", letter)]) for letter in "fn"}, sorted(own["us"].by_column))
            check("... state and local apart by the two together's", all(own["us"].by_column[component_column(kind, letter)] is own["us"].by_column[component_column("debt", "n")] for kind in ("debt", "interest") for letter in "pm"))
            aggregates = quietly(level_prices.own_prices, config_of("--na:us", "--debt", "--interest", "--constant:own", "--e:2020-12-31").for_nation("us"), "us")[0]
            check("the aggregates by all government's, debt at market value too", {US.debt_column, US.market_debt_column, US.interest_column} <= set(aggregates.by_column) and component_column("debt", "f") not in aggregates.by_column, sorted(aggregates.by_column))
            check("not without the box", level_prices.own_prices(config_of("--na:us", "--debt", "--constant").for_nation("us"), "us") is None)
            check("no request made", not asked, asked[:2])
            real = level_prices.read_series, level_prices.newest_bake
            for missing in ("B829RG3Q086SBEA", "B829RG3A086NBEA"):
                level_prices.read_series = lambda source, code, gone=missing: None if code == gone else baked.read_series(source, code)
                level_prices.newest_bake = lambda source, code, *_args, gone=missing, **_kwargs: None if code == gone else baked.read_series(source, code)
                try:
                    found, said = quietly(level_prices.own_prices, config_of(*line).for_nation("us"), "us")
                finally:
                    level_prices.read_series, level_prices.newest_bake = real
                check(f"{missing} not there: every level's debt and interest at consumer prices, since the names say one thing of all, with a warning", found is None and "what state and local governments buy is not in the program's history; the chart's debt and interest are at consumer prices" in said, said)
    finally:
        http._cached, http.requests.Session.get = kept
    today = replace(config_of("--na:us", "--debt:fn", "--constant:own", "-s:2000"), end=pd.Timestamp.now().normalize())
    newest = baked.read_series("fred", "B829RG3Q086SBEA").index[-1]
    real, level_prices.newest_bake = level_prices.newest_bake, lambda source, code, *_args, **_kwargs: baked.read_series(source, code)
    try:
        carried, said = quietly(level_prices.own_prices, today, "us")
    finally:
        level_prices.newest_bake = real
    series = carried.by_column[component_column("debt", "n")]
    year = 1 - float(series[newest - pd.DateOffset(months=11)] / series[newest + pd.DateOffset(months=1)])  # of the last figure, as the log gives a pace
    check("on a chart reaching today carried on at the year's pace, each index said by its name, the prices' month the last published", "Projecting the price index of what state and local governments buy" in said and "what the federal government buys" in said
          and series.index[-1] > today.end and carried.middles[-1] == newest + pd.DateOffset(months=1) and f"{year:+.1%} a year" in said, said)
    asked_of: list[str] = []
    kept_published, baked.newer_published = baked.newer_published, lambda _source, code, _label, held, *_rest: (asked_of.append(code), held)[1]
    kept_now, real_chart = pd.Timestamp.now, baked.chart_ending
    try:
        for months, wanted in ((3, []), (8, ["B823RG3Q086SBEA", "B829RG3Q086SBEA"])):
            asked_of.clear()
            pd.Timestamp.now = classmethod(lambda _cls, tz=None, months=months: (newest + pd.DateOffset(months=months)).tz_localize(tz))
            with real_chart(newest + pd.DateOffset(months=months)):
                quietly(level_prices.own_prices, replace(today, end=newest + pd.DateOffset(months=months)), "us")
            check(f"{months} months after the newest quarter's first day: GitHub's newer copy of the quarters {'asked for' if wanted else 'not asked for'}", sorted(asked_of) == wanted, asked_of)
    finally:
        baked.newer_published, pd.Timestamp.now = kept_published, kept_now
    with_it, without = (config_of("--na:ca,us", "--com:debt", "--compare-con", "--debt", tokens) for tokens in ("--constant:own", "--constant"))
    dated = [replace(config, start=DAY("1990-01-01"), end=DAY("2020-12-31")) for config in (with_it, without)]
    check("the comparison is drawn from the same, and so are the other nations; the United States' chart is not",
          [redraw.basis(dated[0], key) == redraw.basis(dated[1], key) for key in ("compare", "cdn", "us")] == [True, True, False])
    check("... its own settings without it", not compare.solo_config(dated[0]).own_prices and dated[0].own_prices)


def check_option() -> None:
    print("-- the option, its box and what is said")
    check("--constant:own turns --constant on; any spelling of it from con", all((found := config_of(token, "--debt")).constant_prices and found.own_prices for token in ("--constant:own", "--con:own", "--con:OWN", "--cons:own")))
    for token in ("--constant:", "--constant:cpi", "--constant:1", "--no-constant:own", "--us:constant:own"):
        try:
            with contextlib.redirect_stderr(io.StringIO()):
                config_of(token, "--debt")
            refused = False
        except SystemExit:
            refused = True
        check(f"{token}: refused", refused)
    cleared = [not config_of(*tokens).own_prices for tokens in (("--constant:own", "--no-constant", "--debt"), ("--constant:own", "--na:ca", "--debt"), ("--constant:own", "--no-debt", "--no-interest", "--gdp"))]
    check("with Inflation adjusted off, no U.S. chart, or neither debt nor interest: cleared", all(cleared), cleared)
    payloads, flags = choices_from_config(config_of("--na:ca,us", "--debt", "--gdp", "--constant:own"))
    check("its box is ticked in the choices, and written back as one option", payloads["constant-own"] == "own" and flags["constant"] and [token for token in command_line_tokens(payloads, flags) if "con" in token] == ["--constant:own"], command_line_tokens(payloads, flags))
    for what, changed, words in (("live", {}, None), ("Inflation adjusted unticked", {"constant": False}, "“Inflation adjusted” is unticked"), ("the United States unticked", {"us": False}, "the United States' chart alone"),
                                 ("neither debt nor interest", {"debt": False, "interest": False}, "neither is ticked")):
        now = {**flags, **changed}
        reason, shown = own_prices_idle_reason(now), frontend.greyed_reasons(("constant-own",), payloads, now).get("constant-own", "")
        written = any("own" in token for token in command_line_tokens(payloads, now))
        check(f"{what}: {'live and written' if words is None else 'greyed, saying why, and not written'}", (reason is None and shown == "" and written) if words is None else (words in (reason or "") and shown == reason and not written), (reason, shown, written))
    drawn = replace(config_of("--na:us", "--debt:fn", "--interest", "--gdp", "-p", "--constant:own"), price_base=DAY("2026-08-01"))
    names = [label for _key, enabled, _column, label in US.macro_specs(drawn) if enabled]
    check("the names: debt and interest at own prices, GDP not", names == ["Federal US Public Debt per Capita at Own Prices", "State & Local US Public Debt per Capita at Own Prices", "TTM GDP per Capita",
                                                                        "Federal TTM Interest Payable per Capita at Own Prices", "State & Local TTM Interest Payable per Capita at Own Prices"], names)
    face = [label for _key, enabled, _column, label in US.macro_specs(replace(drawn, components="", per_capita=False, debt_aggregates=("market",))) if enabled]
    check("... before a closing parenthesis", "Aggregate US Public Debt at Own Prices (market value; state & local at face value)" in face, face)
    check("... and none at consumer prices, nor on Canada's", not any("Own" in label for config, metadata in ((replace(drawn, own_prices=False), US), (replace(drawn, own_prices=False), CDN)) for *_rest, label in metadata.macro_specs(config)))
    said = [export._said_worked_out([(name, "amounts") for name in chosen], drawn, "us") for chosen in (names, ["TTM GDP"])]
    check("a saved file says by what its debt and interest are adjusted", "the U.S. Bureau of Economic Analysis' price index of what that level of government buys" in said[0] and said[1] == "", said)


def main() -> int:
    check_months()
    check_files()
    check_sum()
    check_who()
    check_option()
    print(f"\n{results.count(True)} of {len(results)} checks passed")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
