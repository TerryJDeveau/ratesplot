#!/usr/bin/env python3
"""Check when a right-axis amount's ratio is taken: at each of its observations, those equal to the one before among them (batch 54.52).

A share of GDP, an amount per person and one at constant prices are taken where the amount is observed and held until
the next observation (``measures.ratio_at_observations``). Until 10.19 an observation was told by a change of value
alone, so the second of two equal ones in a row went unseen: South Africa's debt was the same at the ends of 1960 and
of March 1961, and its share of GDP stood still to April, then jumped. With no network, on made-up quarters laid on
business days, each expected value worked out here from the quarters themselves:

* each value held to the next (Daily values off) and filled in (on): the share, per person, at constant prices, and per
  person at constant prices, over two equal observations and over three, and in a window beginning between two;
* a figure its source carries on (``joins.CARRIED_ATTR``: the UK's local government debt, March's figure given for the
  three quarters after it) is no observation: its ratio stays March's;
* a debt projected level (``latest.project_to_now``) is no observation either: its share stays its last figure's,
  whatever GDP does after it;
* the U.S. frame, laid out by ``us_data`` itself: the aggregate debt observed where either of its parts is.

    python tools/check_ratios.py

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

from ratesplot import joins, latest, measures, us_data  # noqa: E402
from ratesplot.cli import parse_args  # noqa: E402
from ratesplot.config import GDP_COLUMN, UK, US, US_DEBT_COLUMN, ZA, component_column  # noqa: E402

results: list[bool] = []


def check(name: str, ok: bool, detail: object = "") -> None:
    results.append(bool(ok))
    print(f"{'ok  ' if ok else 'FAIL'} {name}" + (f"  [{detail}]" if detail != "" else ""))


def line(known: pd.Series, dates: pd.DatetimeIndex) -> np.ndarray:
    """``known`` on ``dates``, on the straight line between its figures, its last held after it."""
    return np.interp(dates.as_unit("s").asi8, known.index.as_unit("s").asi8, known.to_numpy(dtype=float))


def same(name: str, got: pd.Series, want: pd.Series) -> None:
    got = got.reindex(want.index).astype(float)
    off = (got / want - 1.0).abs()
    worst = off.idxmax() if off.notna().any() else None
    check(name, bool(off.notna().all() and off.max() < 1e-12), "" if worst is None else f"{len(want):,} rows, farthest off {worst:%Y-%m-%d}: {got[worst]:.6g}, worked out {want[worst]:.6g}")


def config_of(*tokens: str):
    with contextlib.redirect_stdout(io.StringIO()):
        return parse_args(["-s:1960-01-01", "--e:1962-12-31", "--no-yield", *tokens])


QUARTERS = pd.date_range("1959-12-31", "1962-12-31", freq="QE")
#                              1959   1960                1961                1962
DEBT = pd.Series([90.0, 92.0, 95.0, 97.0, 100.0, 100.0, 103.0, 104.0, 107.0, 107.0, 107.0, 109.0, 111.0], index=QUARTERS) * 1e9
GDP = pd.Series(200e9 * 1.015 ** np.arange(len(QUARTERS)), index=QUARTERS)
PEOPLE = pd.Series([16e6, 16.5e6, 17e6, 17.6e6], index=pd.to_datetime(["1959-06-30", "1960-06-30", "1961-06-30", "1963-06-30"]))
MONTHS = pd.date_range("1959-01-01", "1962-12-01", freq="MS")
PRICES = pd.Series(100.0 * 1.004 ** np.arange(len(MONTHS)), index=MONTHS)
MIDDLES = PRICES.set_axis(MONTHS + pd.to_timedelta(MONTHS.days_in_month // 2, unit="D"))


def expected(days: pd.DatetimeIndex, daily: bool, amount: pd.Series, divide_by) -> pd.Series:
    """``amount`` over ``divide_by(dates)``, taken on each day while it is filled in, or on the day each figure first shows (its own, or the next business day) and held."""
    if daily:
        when = days.where(days <= amount.index[-1], amount.index[-1])
        return pd.Series(line(amount, when) / divide_by(when), index=days)
    at = np.maximum(amount.index.searchsorted(days, side="right") - 1, 0)  # the figure in force on each day
    shown = pd.DatetimeIndex([days[min(days.searchsorted(when), len(days) - 1)] for when in amount.index])  # where each first shows
    return pd.Series(amount.to_numpy()[at] / divide_by(shown[at]), index=days)


def gdp_on(daily: bool):
    return lambda dates: line(GDP, dates) if daily else GDP.to_numpy()[GDP.index.searchsorted(dates, side="right") - 1]


def people_on(dates) -> np.ndarray:
    return np.exp(line(np.log(PEOPLE), dates))


def prices_on(daily: bool):
    base = float(PRICES.iloc[-1])
    return lambda dates: (line(MIDDLES, dates) if daily else PRICES.reindex(dates.to_period("M").to_timestamp()).to_numpy()) / base


for daily in (True, False):
    words = "filled in" if daily else "each value held"
    for start, kind in (("1960-01-01", "whole"), ("1961-02-15", "a window beginning between two equal figures")):
        # Business days, as a yield's dates: a quarter's last day may be a weekend's (31 December 1960 was a Saturday).
        days = pd.bdate_range(start, "1962-12-31")
        yields = pd.DataFrame({"y": 1.0}, index=days)
        config = replace(config_of(*([] if daily else ["--no-daily"])), start=pd.Timestamp(start))
        parts = [DEBT.rename(ZA.debt_column).to_frame(), GDP.rename(GDP_COLUMN).to_frame()]
        frame = joins.align_macro(yields, parts, config)
        rows = pd.DatetimeIndex(frame["DATE"])
        for measure, tokens, divide_by, times in (
            ("share of GDP", {"relative": True}, gdp_on(daily), 100.0),
            ("per person", {"per_capita": True}, people_on, 1.0),
            ("constant prices", {"constant_prices": True}, prices_on(daily), 1.0),
            ("per person at constant prices", {"per_capita": True, "constant_prices": True},
             lambda dates: people_on(dates) * prices_on(daily)(dates), 1.0),
        ):
            made = measures.express(frame, replace(config, **tokens), ZA, PEOPLE, PRICES).set_index("DATE")[ZA.debt_column]
            same(f"{measure}, {words}, {kind}", made, expected(rows, daily, DEBT, divide_by) * times)
        if kind == "whole":
            share = measures.express(frame, replace(config, relative=True), ZA).set_index("DATE")[ZA.debt_column]
            print("     the share at 1960-12-30, 1961-01-31, 1961-03-31, 1961-04-03: "
                  + ", ".join(f"{share.asof(pd.Timestamp(when)):.2f}" for when in ("1960-12-30", "1961-01-31", "1961-03-31", "1961-04-03")))

# A figure its source carries on: March's, given for June, September and December too.
local = pd.Series([80.0, 80.0, 80.0, 80.0, 88.0, 88.0, 88.0, 88.0, 91.0], index=pd.date_range("1960-03-31", "1962-03-31", freq="QE")) * 1e9
column = component_column("debt", "m")
for daily in (True, False):
    config = replace(config_of(*([] if daily else ["--no-daily"])), start=pd.Timestamp("1960-03-31"))
    part = local.rename(column).to_frame()
    part.attrs[getattr(joins, "CARRIED_ATTR", "carried_by_source")] = {column: (pd.Timestamp("1960-06-30"), pd.Timestamp("1961-12-31"))}
    frame = joins.align_macro(pd.DataFrame({"y": 1.0}, index=pd.bdate_range("1960-03-31", "1962-03-31")), [part, GDP.rename(GDP_COLUMN).to_frame()], config)
    share = measures.express(frame, replace(config, relative=True), UK).set_index("DATE")[column]
    held = share.loc["1961-03-31":"1961-12-31"]
    check(f"carried on by its source, {'filled in' if daily else 'each value held'}: March's share to December",
          bool((held == held.iloc[0]).all()) and abs(held.iloc[0] - 88.0 / GDP["1961-03-31"] * 1e11) < 1e-9, f"{held.nunique()} value(s), {held.iloc[0]:.3f} %")

# A debt that jumps about, projected level: over each day's own GDP, which goes on growing, as every other projected debt is (13.1).
today = pd.Timestamp.now().normalize()
quarters = pd.date_range(end=today - pd.Timedelta(days=100), periods=24, freq="QE")
jumping = pd.Series(100e9 * np.where(np.arange(24) % 2, 1.12, 1.0), index=quarters)
jumping.iloc[-2] = jumping.iloc[-3]  # and two equal figures before the last
growing = pd.Series(200e9 * 1.015 ** np.arange(24), index=quarters)
for daily in (True, False):
    config = replace(config_of(*([] if daily else ["--no-daily"])), relative=True, start=quarters[4], end=today)
    history = pd.DataFrame({ZA.debt_column: jumping, GDP_COLUMN: growing})
    days = pd.bdate_range(quarters[4], today)
    frame = joins.align_macro(pd.DataFrame({"y": 1.0}, index=days), [history[[ZA.debt_column]], history[[GDP_COLUMN]]], config)
    with contextlib.redirect_stdout(io.StringIO()):
        frame = latest.project_to_now(frame, {name: quarters[-1] for name in history}, config, history)
    levelled = ZA.debt_column in frame.attrs.get(latest.LEVEL_ATTR, [])
    grew = frame[GDP_COLUMN].iloc[-1] > growing.iloc[-1] * 1.005
    share = measures.express(frame, config, ZA).set_index("DATE")[ZA.debt_column]
    after, gdp = share.loc[quarters[-1]:], frame.set_index("DATE")[GDP_COLUMN].loc[quarters[-1]:]
    check(f"projected level, {'filled in' if daily else 'each value held'}: the last figure over each day's GDP to today",
          levelled and grew and bool(((after - jumping.iloc[-1] / gdp * 100).abs() < 1e-9).all()) and after.iloc[-1] < after.iloc[0], f"{after.iloc[0]:.4f} to {after.iloc[-1]:.4f} over {len(after)} rows")
    people = pd.Series([10e6, 11e6], index=pd.to_datetime([quarters[0], today + pd.Timedelta(days=30)]))
    each = measures.per_person(frame, ZA, people).set_index("DATE")[ZA.debt_column].loc[quarters[-1]:]
    check(f"projected level, {'filled in' if daily else 'each value held'}: ... and over each day's people",
          bool(((each - jumping.iloc[-1] / measures.population_on(pd.Series(each.index), people).to_numpy()).abs() < 1e-6).all()) and each.iloc[-1] < each.iloc[0], f"{each.iloc[0]:.2f} to {each.iloc[-1]:.2f}")
    second = share.loc[:quarters[-2]].iloc[-1] if daily else share.asof(quarters[-2] + pd.Timedelta(days=5))
    check(f"projected level, {'filled in' if daily else 'each value held'}: the equal figure before it still seen",
          abs(second - jumping.iloc[-2] / growing.iloc[-2] * 100) < 1e-9, f"{second:.4f}, worked out {jumping.iloc[-2] / growing.iloc[-2] * 100:.4f}")

# The U.S. frame is laid out by us_data itself: its three series made up, the federal debt and the states' each the same twice.
federal = pd.Series([50.0, 50.0, 53.0, 54.0, 56.0], index=pd.date_range("1960-03-31", "1961-03-31", freq="QE")) * 1e9
states = pd.Series([10.0, 10.0, 10.0, 11.0, 11.0], index=federal.index) * 1e9
annual = pd.Series(100e9 * 1.02 ** np.arange(8), index=pd.date_range("1959-06-30", "1961-03-31", freq="QE"))
MADE = {us_data.US_DEBT_SERIES_ID: federal, us_data.US_STATE_LOCAL_DEBT_SERIES_ID: states, us_data.US_GDP_SERIES_ID: annual}
kept = us_data._fetch_fred_quarterly, us_data.fred_ahead
us_data._fetch_fred_quarterly = lambda series, column, _scale: pd.DataFrame({"DATE": MADE[series].index, column: MADE[series].to_numpy()})
us_data.fred_ahead = lambda *_series: None
try:
    for daily in (True, False):
        config = replace(config_of("-u", "-r", "--debt", "--gdp", "--no-interest", "--no-cur", *([] if daily else ["--no-daily"])),
                         start=pd.Timestamp("1960-03-31"), end=pd.Timestamp("1961-03-31"))
        with contextlib.redirect_stdout(io.StringIO()):
            frame = us_data.fetch_us_macro(config, pd.Timestamp("1961-03-31"))
        share = measures.express(frame, config, US).set_index("DATE")[US_DEBT_COLUMN]
        want = (federal + states) / annual.rolling(4).mean().reindex(federal.index) * 100
        same(f"the U.S. aggregate debt's share, {'filled in' if daily else 'each value held'}, at each quarter's end", share, want)
finally:
    us_data._fetch_fred_quarterly, us_data.fred_ahead = kept

failed = results.count(False)
print(f"\n{len(results) - failed} of {len(results)} checks passed")
sys.exit(1 if failed else 0)
