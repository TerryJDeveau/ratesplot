#!/usr/bin/env python3
"""Check the exchange rates adjusted for inflation without a network (54.54, ``ratesplot.real_fx``): the sum on made-up and on known figures, the euro's prices, what the charts, the comparison and Export chart say of them.

The charts drawn end in 2022, more than a year before any source's recent
part, so they are the package's baked files alone and ask nothing
(``baked.chart_ending``). Each line drawn is worked out here a second way, by
a loop over its days from the rates and the indexes, and compared with it.
How close the rates come to published ones is no check of a run: measured
once, 2026-12-25 (the plan's 54.54; the page docs/help/exchange-rates.md).

Usage (from the project root)::

    python tools/check_real_fx.py
"""

from __future__ import annotations

import contextlib
import io
import sys
from dataclasses import replace
from pathlib import Path
from unittest import mock

import matplotlib.dates as mdates
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ratesplot import compare, export, http, prices, real_fx, redraw, wait  # noqa: E402
from ratesplot.baked import chart_ending, read_series  # noqa: E402
from ratesplot.cli import parse_args  # noqa: E402
from ratesplot.config import ASSET_CODES, COMPARE_KEY, CURRENCY_SYMBOLS, TRUE_NATIONS, compare_kind  # noqa: E402
from ratesplot.frontend import idle_control_reasons, greyed_reasons  # noqa: E402
from ratesplot.fx import MONTHLY_RATES, averages_on, rate as fx_rate, units_per_unit, units_per_usd, units_per_usd_history  # noqa: E402
from ratesplot.options import choices_from_config, command_line_tokens  # noqa: E402

RESULTS: list[bool] = []
DAY = pd.Timestamp
END = DAY("2022-12-30")


def check(label: str, condition: bool, detail: object = "") -> None:
    RESULTS.append(bool(condition))
    print(f"{'ok  ' if condition else 'FAIL'} {label}" + (f"  [{detail}]" if not condition or detail != "" else ""))


def silently(call):
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        result = call()
    return result, said.getvalue()


def months(first: str, values: list[float]) -> pd.Series:
    return pd.Series(values, index=pd.date_range(first, periods=len(values), freq="MS"), dtype=float)


def averaged(code: str) -> pd.DatetimeIndex:
    """The months of a currency's rate, or of a commodity's price, that hold one figure alone, on their 1st: months' averages, told from the figures themselves."""
    with chart_ending(END), contextlib.redirect_stdout(io.StringIO()):
        days = units_per_usd_history(code, END).loc[:END].index
    by_month = pd.Series(days, index=days.to_period("M")).groupby(level=0)
    return pd.DatetimeIndex([first for first, count in zip(by_month.first(), by_month.size()) if count == 1 and first.day == 1])


def goes_by(day: pd.Timestamp, code: str, other: str) -> pd.Timestamp:
    """The day whose consumer prices a currency's rate against another goes by: the middle of the month for a month's average, its own, the other's where that is the U.S. dollar's only one, or a commodity's."""
    codes = {code if code != "USD" else other} | ({other} & set(ASSET_CODES))
    if code == "EUR" and day < DAY("1963-01-01"):  # the mark at its parity: any day's, so the other's average's month
        codes.add(other)
    if any(day.replace(day=1) in AVERAGED.setdefault(each, averaged(each)) for each in codes if each != "USD"):
        return day.replace(day=1) + pd.Timedelta(days=day.days_in_month // 2)
    return day


AVERAGED: dict[str, pd.DatetimeIndex] = {}


def by_hand(rate: float, day: pd.Timestamp, last: pd.Timestamp, own: pd.Series | None, reference: pd.Series | None, codes: tuple[str, str] | None = None) -> float:
    """A rate adjusted the long way: each index found between its two months' middles, on the day and on the line's last; ``codes``, the two currencies', where a day may be a month's average (``goes_by``)."""

    def at(index: pd.Series, when: pd.Timestamp) -> float:
        middles = [month + pd.Timedelta(days=month.days_in_month // 2) for month in index.index]
        if when <= middles[0]:
            return float(index.iloc[0])
        if when >= middles[-1]:
            return float(index.iloc[-1])
        after = next(place for place, middle in enumerate(middles) if middle > when)
        share = (when - middles[after - 1]) / (middles[after] - middles[after - 1])
        return float(index.iloc[after - 1] + share * (index.iloc[after] - index.iloc[after - 1]))

    for index, up in ((reference, True), (own, False)):
        if index is not None:
            on, end = (day, last) if codes is None else (goes_by(each, *(codes[::-1] if up else codes)) for each in (day, last))
            moved = at(index, on) / at(index, end)
            rate = rate * moved if up else rate / moved
    return rate


def check_sum() -> None:
    print("-- the sum, on made-up figures")
    days = pd.bdate_range("2020-01-01", "2021-12-31")
    own, reference = months("2020-01-01", [100 * 1.01 ** n for n in range(24)]), months("2020-01-01", [50 * 1.002 ** n for n in range(24)])

    def on(index: pd.Series) -> np.ndarray:
        return real_fx.index_on(pd.Series(days), index, filled=True).to_numpy()

    level = pd.Series(2.0 * on(own) / on(reference), index=days)
    real = real_fx.real_rate(level, own, reference)
    check("a rate that moves with the two price levels alone is flat, at its last value", np.allclose(real, level.iloc[-1], rtol=1e-12) and len(real) == len(level))
    held = pd.Series(3.0, index=days)
    real = real_fx.real_rate(held, own, reference)
    check("a rate held while its own prices rise faster falls to its last value, the rate quoted", real.iloc[0] > real.iloc[-1] == 3.0 and real.is_monotonic_decreasing,
          (round(real.iloc[0], 4), real.iloc[-1]))
    steps = np.abs(np.diff(np.log(real.to_numpy())))
    check("no step on the first of a month: no day moves it by more than four days' inflation", steps.max() < 4.2 * np.log(1.01 / 1.002) / 28, f"{steps.max():.6f}")
    both = real_fx.real_rate(level, own, reference) * real_fx.real_rate(1 / level, reference, own)
    check("a rate and its inverse adjusted are each other's inverse", np.allclose(both, 1.0, rtol=1e-12))
    metal = real_fx.real_rate(held, own, None)
    check("a metal: the other currency's prices alone", np.allclose(metal, [by_hand(3.0, day, days[-1], own, None) for day in days], rtol=1e-12))
    check("one metal in the other: as quoted", real_fx.real_rate(level, None, None).equals(level))
    late = real_fx.real_rate(held, own.loc["2020-06-01":], reference)
    check("a line begins with the later of the two indexes", late.index[0] == DAY("2020-06-01"), late.index[0])
    gap = real_fx.real_rate(held, own.drop(DAY("2020-10-01")), reference)
    check("a month without an index: the straight line across it", gap.notna().all() and len(gap) == len(days)
          and np.allclose(gap, [by_hand(3.0, day, days[-1], own.drop(DAY("2020-10-01")), reference) for day in days], rtol=1e-12))
    yearly = pd.Series([1.0, 1.0, 2.0], index=pd.DatetimeIndex(["2020-01-01", "2020-07-20", "2021-12-31"]))
    real = real_fx.real_rate(yearly, own, reference)
    check("a rate that stands for longer than a month: a value at each month's middle too, the rate held", len(real) == 3 + 7 + 17 and all(
        np.isclose(value, by_hand(float(yearly.asof(day)), day, days[-1], own, reference), rtol=1e-12) for day, value in real.items()), len(real))
    monthly = pd.Series(1.0, index=pd.date_range("2020-01-01", "2021-12-01", freq="MS"))
    check("a monthly average: no value more than its own", len(real_fx.real_rate(monthly, own, reference)) == 24)
    moving = pd.Series(2.0 * own / reference)
    both = lambda dates: (np.ones(len(dates), dtype=bool),) * 2  # noqa: E731
    check("months' averages that move with the two price levels alone: flat, by each month's own prices (56.9)", np.allclose(real_fx.real_rate(moving, own, reference, both), moving.iloc[-1], rtol=1e-12)
          and not np.allclose(real_fx.real_rate(moving, own, reference), moving.iloc[-1], rtol=1e-4))


def check_averages() -> None:
    print("-- which rates are months' averages (56.9), against the baked figures")
    with chart_ending(END), contextlib.redirect_stdout(io.StringIO()):
        zloty = units_per_usd_history("PLN", END)
    given = read_series("imf", "POL.XDC_USD.PA_RT.M")
    check("the zloty's month that is a misprint at the IMF drawn as the OECD has it, the bake left as the IMF gives it, the other months as they are", zloty[DAY("1998-11-01")] == 3.4462 and abs(float(given["1998-11"].iloc[0]) - 3.2191) < 5e-4
          and np.allclose(zloty.loc["1990":"1998-10"], given.loc["1990":"1998-10"]), (zloty[DAY("1998-11-01")], float(given["1998-11"].iloc[0])))
    # The mark was held within 1 % of 4 to the dollar to 1969-09, the Canadian dollar of 1.08108 from 1962-05 to 1970-05.
    with chart_ending(END), contextlib.redirect_stdout(io.StringIO()):
        mark, canadian, pound = (units_per_usd_history(code, END) for code in ("EUR", "CAD", "GBP"))
    held, pegged = mark.loc["1963":"1969-08"] * 1.95583 / 4.0, canadian.loc["1963":"1970-05"] / 1.08108
    check("every month of the mark and the Canadian dollar at a parity within what it was held to, 1965-08 and 1967-11 among them", len(held) == 80 and len(pegged) == 89 and held.between(0.985, 1.015).all() and pegged.between(0.985, 1.015).all(),
          (held.min(), held.max(), pegged.min(), pegged.max()))
    # Each month mended lies with the months beside it, in the mark's, the pound's and the Canadian dollar's rates to one another too.
    for pair in (("EUR", "USD"), ("CAD", "USD"), ("EUR", "CAD")):
        with chart_ending(END), contextlib.redirect_stdout(io.StringIO()):
            rates = units_per_unit(*pair, until=END)
        gaps = {month: max(abs(float(rates[DAY(month)]) / float(rates.asof(DAY(month) + pd.DateOffset(months=step, days=9))) - 1) for step in (-1, 1)) for month in ("1965-08-01", "1967-11-01", "1970-12-01")}
        check(f"{' per '.join(pair)}: the months mended within 1 % of those beside them", max(gaps.values()) < 0.01, gaps)
    with chart_ending(END), contextlib.redirect_stdout(io.StringIO()):
        sterling = [float(units_per_unit(code, "GBP", until=END)[DAY("1967-11-01")]) for code in ("CAD", "EUR")]
    check("1967-11 by the OECD's three: 2.8435 Canadian dollars and 5.3931 euros a pound", [round(each, 4) for each in sterling] == [2.8435, 5.3931], sterling)
    # Between one's last average and its first day, no month's of the other over it: the rate stands, and is the one asked for.
    for pair, last, first in ((("EUR", "GBP"), "1970-12-01", "1971-01-04"), (("ZAR", "GBP"), "1970-12-01", "1971-01-04"), (("ISK", "GBP"), "1970-12-01", "1971-01-04"), (("ZAR", "ISK"), "1979-12-01", "1980-01-02"), (("EUR", "ISK"), "1998-12-01", "1999-01-04")):
        with chart_ending(END), contextlib.redirect_stdout(io.StringIO()):
            line, asked = units_per_unit(*pair, until=END), fx_rate(pair[1], pair[0], DAY(first) - pd.Timedelta(days=1))
        check(f"{' per '.join(pair)}: no rate between {last} and {first}, and {asked.value:.5g} asked for the day before is its last", list(line.loc[last:first].index) == [DAY(last), DAY(first)] and abs(asked.value / line[DAY(last)] - 1) < 1e-12, line.loc[last:first].to_dict())
    check("the mark's 1970-12 as the OECD has it; the pound's 1857-10 left out, its neighbours there", mark[DAY("1970-12-01")] == 1.86351 and DAY("1857-10-01") not in pound.index and {DAY("1857-09-01"), DAY("1857-11-01")} <= set(pound.index))
    for code in (each for each in CURRENCY_SYMBOLS if each not in ASSET_CODES and each != "USD"):
        with chart_ending(END), contextlib.redirect_stdout(io.StringIO()):
            days = units_per_usd_history(code, END).loc[:END].index
        found = days[averages_on(code, "USD", days)[0]]
        wanted = averaged(code)
        check(f"{code}: the months it has one figure of, on the 1st, and no day besides", list(found) == list(wanted) and bool(len(found)) == (code in MONTHLY_RATES), (len(found), len(wanted)))
        # No average of the month the daily rates begin in, beside them; and a rate asked for before the first of them is the last average.
        begins, months_to = days[days.searchsorted(found[-1]) + 1] if len(found) and found[-1] < days[-1] else None, found[-1] if len(found) else None
        if begins is not None:  # none of them began on a month's 1st: a date there is the month's average, beside its own days
            on = begins - pd.Timedelta(days=1)
            with chart_ending(END), contextlib.redirect_stdout(io.StringIO()):
                asked = units_per_usd(code, on)
            check(f"{code}: its months end {months_to:%Y-%m}, its days begin {begins:%Y-%m-%d}, and {on:%Y-%m-%d} goes by the month's", begins.day > 1 and months_to == begins.replace(day=1) - pd.DateOffset(months=1)
                  and asked.dated == months_to, (str(asked),))
            quoted = pd.Series(1.0, index=days[days >= "1963-06"])
            check("... and adjusted for inflation it has no point between the two", not len(real_fx._with_months_middles(quoted).loc[months_to + pd.Timedelta(days=1) : on]))
    days = pd.DatetimeIndex(["1970-06-01", "1985-03-01", "2013-04-01"])
    old = pd.DatetimeIndex(["1955-03-01", "1961-03-06", "1970-06-01"])
    check("the mark at its parity: its month's beside the pound's average, its day's beside the dollar", all(each.all() for each in (*averages_on("EUR", "GBP", old), *averages_on("GBP", "EUR", old)))
          and [list(map(bool, each)) for each in averages_on("EUR", "USD", old)] == [[False, False, True]] * 2, [list(map(list, averages_on(*pair, old))) for pair in (("EUR", "GBP"), ("EUR", "USD"))])
    check("the U.S. dollar's with the other's; both with a commodity's by the month; the krona's beside a day's euro alone",
          [tuple(map(bool, each)) for each in averages_on("USD", "GBP", days)] == [(True, False, False)] * 2 and all(each.all() for each in averages_on("CAD", "CPR", days))
          and [tuple(map(bool, each)) for each in averages_on("ISK", "EUR", days[2:])] == [(True,), (False,)], [list(map(list, averages_on(*pair, days))) for pair in (("USD", "GBP"), ("CAD", "CPR"), ("ISK", "EUR"))])


def check_adjusting() -> None:
    print("-- several rates at once, and what the log says")
    days = pd.bdate_range("2020-01-01", "2020-12-31")
    indexes = {"USD": months("2019-01-01", [100.0 + n for n in range(24)]), "CAD": months("2019-01-01", [100.0 + 2 * n for n in range(23)]),
               "GBP": ValueError("down"), "JPY": months("2021-06-01", [1.0])}

    def read(currency: str) -> pd.Series:
        if isinstance(indexes[currency], Exception):
            raise indexes[currency]
        return indexes[currency]

    rates = {code: pd.Series(1.5, index=days) for code in ("CAD", "GBP", "JPY", "XAU")}
    with mock.patch.object(real_fx, "currency_prices", side_effect=read):
        real, said = silently(lambda: real_fx.adjusted_for_inflation(rates, "USD", DAY("2020-12-31")))
        check("a currency whose prices can't be read, or begin after the End, is left out, never drawn as quoted", list(real.values) == ["CAD", "XAU"]
              and "consumer prices for GBP unavailable (down)" in said and said.count("it is not drawn") == 2, (list(real.values), said))
        check("the month is the last of any index; the log names the currency whose prices end sooner", real.month == DAY("2020-12-01")
              and "at 2020-12 prices; the last published held for CAD to 2020-11." in said, (real.month, said))
        check("gold against a currency is adjusted, by that currency's prices", real.adjusted == {"CAD", "XAU"} and real.values["XAU"].iloc[0] < 1.5)
        metals, said = silently(lambda: real_fx.adjusted_for_inflation({"USD": rates["CAD"], "XAG": rates["CAD"]}, "XAU", DAY("2020-12-31")))
        check("on gold's chart silver is as quoted", metals.adjusted == {"USD"} and metals.values["XAG"].equals(rates["CAD"]))
        alone, said = silently(lambda: real_fx.adjusted_for_inflation({"XAG": rates["CAD"]}, "XAU", DAY("2020-12-31")))
        check("silver alone there: nothing adjusted, no month, nothing said", (alone.adjusted, alone.month, said) == (frozenset(), None, ""))
        early, _said = silently(lambda: real_fx.adjusted_for_inflation({"CAD": rates["CAD"]}, "USD", DAY("2020-06-10")))
        check("an earlier End: its month's prices, no later month read", early.month == DAY("2020-06-01") and early.values["CAD"].index[-1] == DAY("2020-06-10")
              and np.isclose(early.values["CAD"].iloc[0], by_hand(1.5, days[0], DAY("2020-06-10"), indexes["CAD"].loc[:"2020-06-01"], indexes["USD"].loc[:"2020-06-01"])))


def check_euro_prices() -> None:
    print("-- the euro's prices")
    with chart_ending(END):
        euro, _said = silently(prices.euro_area_prices)
    area = read_series("eurostat", "prc_hicp_minr.EA")
    ours = euro.loc["1999-01-01":]
    check("from 1999-01 Eurostat's index of the euro area, value for value", len(ours) == len(area.loc["1999-01-01":]) and np.array_equal(ours.to_numpy(), area.loc["1999-01-01":].to_numpy())
          and ours.index[0] == DAY("1999-01-01"))
    with chart_ending(END):
        german, _said = silently(lambda: prices.consumer_prices("de"))
    older = euro.loc[:"1998-12-01"]
    share = older / german.reindex(older.index)
    check("before it Germany's rises, from 1948-06, no month missing", older.index[0] == DAY("1948-06-01") and np.allclose(share, share.iloc[0], rtol=1e-12)
          and len(older) == len(pd.date_range("1948-06-01", "1998-12-01", freq="MS")))
    joined = euro.loc["1999-01-01"] / euro.loc["1998-12-01"] - german.loc["1999-01-01"] / german.loc["1998-12-01"]
    check("the two meet without a step: the join's rise is Germany's own", abs(joined) < 1e-12, joined)
    with chart_ending(END):
        first = {code: silently(lambda: prices.currency_prices(code))[0].index[0] for code in dict.fromkeys(nation.currency for nation in TRUE_NATIONS)}
    check("every currency drawn has prices", len(first) == 22 and first["USD"] == DAY("1913-01-01") and first["CNY"] == DAY("1986-01-01"),
          {code: f"{day:%Y-%m}" for code, day in first.items()})
    with mock.patch.object(prices, "newest_bake", return_value=None):
        try:
            prices.euro_area_prices()
            told = ""
        except ValueError as exc:
            told = str(exc)
    check("not in the program's history: said, not made up", "not in the program's history" in told, told)


ASKED: list[str] = []


def refuse(_session, _method, url, *_args, **_kwargs):
    ASKED.append(url)
    raise ConnectionError("nothing here may ask a source")


def drawn(key: str, *tokens: str):
    """Chart ``key`` of a command line, with its configuration, what the log said, and its curves by name."""
    config = parse_args([*tokens, f"--e:{END:%Y-%m-%d}"])
    chart = next(each for each in compare.CHARTS if each.key == key)
    figure, said = silently(lambda: compare.build_chart(chart, config))
    lines = {export.series_of(line)[0]: line for ax in figure.axes for line in ax.get_lines() if export.series_of(line)}
    return figure, config, said, lines


def points(line) -> pd.Series:
    x, y = np.asarray(line.get_xdata()), np.asarray(line.get_ydata(), dtype=float)
    return pd.Series(y, index=pd.DatetimeIndex(x) if np.issubdtype(x.dtype, np.datetime64) else pd.DatetimeIndex(mdates.num2date(x)).tz_localize(None))


def heading(figure) -> str:
    return " ".join(text.get_text() for text in figure.texts) + (figure._suptitle.get_text() if figure._suptitle is not None else "")


def check_charts() -> None:
    print("-- the charts, from the baked files alone")
    with chart_ending(END), contextlib.redirect_stdout(io.StringIO()):
        index = {code: prices.currency_prices(code).loc[:END] for code in ("USD", "CAD", "GBP", "EUR", "CNY", "MXN")}
        quoted = {pair: units_per_unit(*pair, until=END).loc[:END] for pair in (("CAD", "USD"), ("EUR", "USD"), ("CNY", "USD"), ("USD", "XAU"), ("GBP", "MXN"), ("PLN", "USD"), ("PLN", "ISK"), ("EUR", "GBP"))}
        index |= {code: prices.currency_prices(code).loc[:END] for code in ("PLN", "ISK")}

    def as_worked_out(line, own: str, reference: str) -> tuple[bool, object]:
        """Whether each point of ``line`` (every 97th, and the last) is the rate quoted, adjusted by hand."""
        found, rate = points(line), quoted[own, reference]
        some = [*found.index[::97], found.index[-1]]
        gaps = [abs(found[day] / by_hand(float(rate.asof(day)), day, rate.index[-1], index.get(own), index.get(reference), (own, reference)) - 1) for day in some]
        return max(gaps) < 1e-9, (len(some), max(gaps))

    figure, _config, said, lines = drawn("us", "--na:ca,us,de,cn", "--fx:real", "-s:1960", "-l")
    check("the U.S. chart: each rate named with its month's prices", list(lines) == [f"{code} per USD at 2022-12 prices" for code in ("CAD", "EUR", "CNY")], list(lines))
    for code in ("CAD", "EUR", "CNY"):
        check(f"{code} per USD: each point the rate quoted, adjusted by hand", *as_worked_out(lines[f"{code} per USD at 2022-12 prices"], code, "USD"))
        check(f"{code} per USD ends at the rate quoted", points(lines[f"{code} per USD at 2022-12 prices"]).iloc[-1] == quoted[code, "USD"].iloc[-1])
    labels = [ax.get_ylabel() for ax in figure.axes]
    check("the axis says so", "Inflation Adjusted Units of Each Currency per USD at 2022-12 Prices (Log Scale)" in labels, labels)
    check("the title too", "United States: Inflation Adjusted Exchange Rates at 2022-12 Prices" in heading(figure), heading(figure))
    shown = [text.get_text() for legend in (*(ax.get_legend() for ax in figure.axes), *figure.legends) if legend is not None for text in legend.get_texts()]
    check("and the legend", all(f"{code} per USD at 2022-12 prices" in shown for code in ("CAD", "EUR", "CNY")), shown)
    check("the log: a line that begins late, by its prices", "CNY per USD (--fx:real) begins 1986-01-02" in said, said[-600:])
    first, _config, _said, one = drawn("cdn", "--na:ca,us", "--fx:real", "-s:1950")
    check("one line: its own words", "Inflation Adjusted USD per CAD at 2022-12 Prices (Log Scale)" in [ax.get_ylabel() for ax in first.axes]
          and "Canada: Inflation Adjusted Exchange Rate at 2022-12 Prices" in heading(first), heading(first))
    inverse = points(one["USD per CAD at 2022-12 prices"])
    other = points(lines["CAD per USD at 2022-12 prices"]).reindex(inverse.index).dropna()
    check("Canada's line and the U.S.' are each other's inverse", len(other) > 10_000 and np.allclose(other * inverse.reindex(other.index), 1.0, rtol=1e-9), len(other))

    figure, config, _said, lines = drawn("us", "--na:us,mx", "--fx:real", "-s:2015")
    data = export.chart_data(figure, config, "us")
    _figure, _config, _said, lines = drawn("uk", "--na:gb,de", "--fx:real", "-s:1950")
    line = lines["EUR per GBP at 2022-12 prices"]
    worst = max(abs(value / by_hand(float(quoted["EUR", "GBP"].asof(day)), day, quoted["EUR", "GBP"].index[-1], index["EUR"], index["GBP"], ("EUR", "GBP")) - 1) for day, value in points(line).loc[:"1963-01"].items())
    check("EUR per GBP: every month of the mark's parity by both nations' prices of that month", worst < 1e-9 and len(points(line).loc[:"1962"]) > 150, (len(points(line).loc[:"1962"]), worst))
    for key, code, reference in (("us", "PLN", "USD"), ("is", "PLN", "ISK")):
        _figure, _config, _said, lines = drawn(key, "--na:us,pl,is", "--fx:real", "-s:1989")
        line = lines[f"{code} per {reference} at 2022-12 prices"]
        rate, day, last = quoted[code, reference], DAY("1990-01-01"), quoted[code, reference].index[-1]
        alone = by_hand(float(rate.asof(day)), day, last, index[code], index[reference])  # by the prices of the 1st
        check(f"{code} per {reference}: its months of the 1990s by each month's own prices, 1990-01 a fifth from those of its 1st (56.9)", as_worked_out(line, code, reference)[0]
              and 0.75 < float(points(line)[day]) / alone < 0.82, (as_worked_out(line, code, reference), float(points(line)[day]) / alone))
    check("Export chart: the column's name and unit", "MXN per USD at 2022-12 prices" in str(data.names) and "MXN per USD at 2022-12 prices" in str(data.units), (data.names, data.units))
    told = export._said_worked_out(export._pieces(figure), config, "us")
    check("… says the rates are worked out, and from what", "worked out from the rates quoted and each currency's consumer prices" in told, told)
    check("… and names Banco de México, whose prices they hold", "Banco de México" in export._acknowledged(export._pieces(figure), config, "us"))
    figure, config, _said, lines = drawn("us", "--na:us,mx", "--fx", "-s:2015")
    check("as quoted, neither is said, and the name is the rate's", list(lines) == ["MXN per USD"] and not export._said_worked_out(export._pieces(figure), config, "us")
          and "Banco" not in export._acknowledged(export._pieces(figure), config, "us"), list(lines))

    figure, _config, _said, lines = drawn("xau", "--na:us,xau,xag", "--treat", "--fx:real", "-s:1950")
    check("gold: its price at the End's prices, silver as quoted", list(lines) == ["USD per oz Gold at 2022-12 prices", "oz Silver per oz Gold"], list(lines))
    check("… each point by hand, the legal price's years among them", *as_worked_out(lines["USD per oz Gold at 2022-12 prices"], "USD", "XAU"))
    fifties = points(lines["USD per oz Gold at 2022-12 prices"]).loc["1950":"1959"]
    check("… which falls while $35 stands and prices rise", fifties.iloc[0] > 1.2 * fifties.iloc[-1] and len(fifties) >= 119, (round(fifties.iloc[0]), round(fifties.iloc[-1]), len(fifties)))
    check("… its title", "Inflation Adjusted" in heading(figure) and "at 2022-12 Prices" in heading(figure), heading(figure))
    _figure, _config, _said, lines = drawn("uk", "--na:gb,mx", "--fx:real", "--master:MXN", "-s:1980")
    check("a master currency: the one line against it, by hand", list(lines) == ["GBP per MXN at 2022-12 prices"] and as_worked_out(lines["GBP per MXN at 2022-12 prices"], "GBP", "MXN")[0], list(lines))
    figure, config, _said, lines = drawn("us", "--na:ca,us", "--fx:real", "--ttm", "-s:2015")
    check("TTM % change: Export chart still says the rate is worked out", bool(export._said_worked_out(export._pieces(figure), config, "us")), list(lines))
    change = points(next(iter(lines.values())))
    day = DAY("2020-03-18")
    before = by_hand(float(quoted["CAD", "USD"].asof(DAY("2019-03-18"))), DAY("2019-03-18"), quoted["CAD", "USD"].index[-1], index["CAD"], index["USD"])
    now = by_hand(float(quoted["CAD", "USD"].asof(day)), day, quoted["CAD", "USD"].index[-1], index["CAD"], index["USD"])
    check("TTM % change: the adjusted rate's own", abs(change[day] - (now / before - 1) * 100) < 1e-6, (round(change[day], 4), round((now / before - 1) * 100, 4)))
    figure, _config, said, _lines = drawn("us", "--na:ca,us", "--fx:real", "--reg", "-s:1990")
    check("the regression segments fit it", "Regression segments: CAD per USD at 2022-12 prices" in said, said[-300:])
    _figure, _config, _said, both = drawn("us", "--na:ca,us", "--debt", "--constant", "--fx", "-s:2015")
    check("the Measure block's Inflation adjusted leaves the rates as quoted", "CAD per USD" in both, list(both))

    print("-- the comparison")
    figure, config, _said, lines = drawn(COMPARE_KEY, "--na:ca,us,de,cn", "--com:rfx", "-s:1980")
    check("each line named as adjusted, none with a month", list(lines) == [f"{code} per USD, inf. adj." for code in ("CAD", "EUR", "CNY")], list(lines))
    check("each at 100 on its first date", all(points(line).iloc[0] == 100.0 for line in lines.values()))
    whole = {code: points(lines[f"{code} per USD, inf. adj."]) for code in ("CAD", "EUR", "CNY")}
    for code, line in whole.items():
        rate, at = quoted[code, "USD"], line.index[0]
        end, start = by_hand(float(rate.iloc[-1]), rate.index[-1], rate.index[-1], index[code], index["USD"]), by_hand(float(rate.asof(at)), at, rate.index[-1], index[code], index["USD"], (code, "USD"))
        check(f"{code}: its last against its first, by hand", abs(line.iloc[-1] - end / start * 100) < 1e-6, (round(line.iloc[-1], 4), round(end / start * 100, 4)))
    check("the title and the axis", "CAD, EUR & CNY Inflation Adjusted Exchange Rates against USD" in heading(figure)
          and "Inflation Adjusted Exchange Rates (First Date = 100, Log Scale)" in [ax.get_ylabel() for ax in figure.axes], (heading(figure), [ax.get_ylabel() for ax in figure.axes]))
    check("Export chart says they are worked out", bool(export._said_worked_out(export._pieces(figure), config, COMPARE_KEY)))
    figure, _config, _said, lines = drawn(COMPARE_KEY, "--na:ca,us,xag", "--treat", "--com:rfx", "--base:gold", "-s:1980")
    check("gold the base: the currencies adjusted, silver not", list(lines) == ["CAD per oz Gold, inf. adj.", "USD per oz Gold, inf. adj.", "oz Silver per oz Gold"], list(lines))
    check("… the title says adjusted", export.title_of(figure) == "CAD, USD & Silver per Troy Ounce of Gold, Inflation Adjusted", export.title_of(figure))
    figure, _config, _said, lines = drawn(COMPARE_KEY, "--na:xag", "--treat", "--fx", "--com:rfx", "--base:gold", "-s:1980")
    check("… silver alone, nothing adjusted: neither the title nor the axis says so", list(lines) == ["oz Silver per oz Gold"]
          and export.title_of(figure) == "Silver per Troy Ounce of Gold" and not any("Inflation" in ax.get_ylabel() for ax in figure.axes),
          (list(lines), export.title_of(figure), [ax.get_ylabel() for ax in figure.axes]))


def check_choices() -> None:
    print("-- the choices")
    for tokens, wanted in ((["--fx:real"], ["--fx:real"]), (["--com:rfx"], ["--compare:rfx"]), (["--fx:real", "--no-fx"], []), (["--com:rf"], ["--compare:rfx"]), (["--com:rs"], ["--compare:rshares"])):  # "r" alone is either since batch 57
        config = parse_args(tokens)
        written = command_line_tokens(*choices_from_config(config))
        check(f"{' '.join(tokens)} is written {' '.join(wanted) or 'as nothing'}, and read back the same", written == wanted and parse_args(written) == config, written)
    check("both are exchange rates by kind", compare_kind("rfx") == compare_kind("fx") == "fx")
    payloads, flags = choices_from_config(parse_args(["--yield"]))
    check("the box is greyed while Exchange rates is unticked, and live once it is", "fx-adjustment" in greyed_reasons(("fx-adjustment",), payloads, flags)
          and "fx-adjustment" not in greyed_reasons(("fx-adjustment",), payloads, {**flags, "fx": True}), greyed_reasons(("fx-adjustment",), payloads, flags))
    compared = choices_from_config(parse_args(["--com:rfx", "--na:ca,us,xau"]))
    check("the metals' boxes are live while the adjusted rates are compared", not {"gold", "silver"} & set(idle_control_reasons(compared[1], compared[0])))
    plain, real = (replace(parse_args(["--fx", "--com:debt", "--na:ca,us"]), fx_adjusted=adjusted, start=DAY("2015-01-01"), end=END) for adjusted in (False, True))
    check("ticking it draws the nations' charts again, and not the comparison", redraw.basis(plain, "cdn") != redraw.basis(real, "cdn")
          and redraw.basis(plain, COMPARE_KEY) == redraw.basis(real, COMPARE_KEY))
    check("the wait line keeps the requests it adds apart", wait.options_of(real) - wait.options_of(plain) == {"real-rates"})


def main() -> int:
    http.requests.Session.request = refuse  # nothing here may ask a source
    for part in (check_sum, check_averages, check_adjusting, check_euro_prices, check_charts, check_choices):
        part()
    check("no source was asked anything", not ASKED, ASKED[:5])
    failed = RESULTS.count(False)
    print(f"\n{len(RESULTS) - failed} of {len(RESULTS)} checks passed" + (f", {failed} FAILED" if failed else ""))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
