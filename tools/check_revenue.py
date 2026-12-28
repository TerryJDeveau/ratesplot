#!/usr/bin/env python3
"""Check each government's own revenue, what debt and interest are a percentage of under --own-revenue (batch 58.1), with no network.

* how ``revenue_sources`` works the twelve-month sums out, on made-up figures: four quarters dated by the last day of the
  fourth, none across a missing quarter; an older source before a newer one's first figure and in its gaps of over a year;
  the U.S. annual rates' mean; Canada's two tables; the UK's unit; a level that is two together less what each pays the
  other (Canada, Eurostat, Mexico, Brazil); Denmark's later years at the last common year's ratio; the fiscal years of
  Japan, Australia, New Zealand, South Africa and India, whose forecasts are left out;
* ``parse_oecd_revenue``: another unit, or a year given twice, refused;
* the data files as baked: one for each level each nation's boxes offer and for all its levels together, each figure above
  zero and dated by a month's end in order, no level's above all levels' together, and the levels' sum no less than that but
  where a social security fund stands apart from them;
* the percentages: each level's debt and interest by its own revenue and the aggregates by general government's, worked out
  here from the files on every nation's prepared frame's own columns; blank where there is no revenue, one without any
  named; taken at each observation and held;
* what is drawn: neither GDP nor the balance of payments; and no drawing asks a source for revenue.

    python tools/check_revenue.py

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

from ratesplot import baked, frontend, http, joins, kr_data, latest, measures, revenue, revenue_sources as sources  # noqa: E402
from ratesplot.cli import parse_args  # noqa: E402
from ratesplot.config import DATE_COLUMN, GENERAL_LEVEL, MX, TRUE_NATIONS, US, ZA, component_column, revenue_column  # noqa: E402
from ratesplot.options import choices_from_config  # noqa: E402

results: list[bool] = []
MILLION, BILLION = 1e6, 1e9
# Nations whose levels leave a social security fund out, by their sources: the levels' sum may be under general government's.
WITH_A_FUND_APART = {"de", "fr", "pt", "it", "es", "nl", "fi", "ie", "ch", "se", "pl", "hu", "ro", "eu", "kr", "jp"}


def check(name: str, ok: bool, detail: object = "") -> None:
    results.append(bool(ok))
    print(f"{'ok  ' if ok else 'FAIL'} {name}" + (f"  [{detail}]" if detail != "" else ""), flush=True)


def close(one: pd.Series, other: pd.Series) -> bool:
    """Whether the two have the same dates and, to rounding, the same figures."""
    return list(one.index) == list(other.index) and bool(np.allclose(one.to_numpy(dtype=float), other.to_numpy(dtype=float), rtol=1e-12, atol=0))


def refused(call, words: str) -> tuple[bool, str]:
    try:
        call()
    except ValueError as error:
        return words in str(error), str(error)
    return False, "not refused"


@contextlib.contextmanager
def stood_in(**answers):
    """``revenue_sources``' names replaced for a while, its kept answers forgotten before and after."""
    kept = {name: getattr(sources, name) for name in answers}
    sources.forget_answers()
    try:
        for name, answer in answers.items():
            setattr(sources, name, answer)
        yield
    finally:
        for name, own in kept.items():
            setattr(sources, name, own)
        sources.forget_answers()


def days(*texts: str) -> pd.DatetimeIndex:
    return pd.DatetimeIndex(texts)


def quarters(first: str, values: list[float]) -> pd.Series:
    """Made-up quarters from ``first``, dated by the first day of each, as FRED's and Statistics Canada's are."""
    return pd.Series(values, index=pd.date_range(first, periods=len(values), freq="QS"), dtype=float)


def years(first: int, values: list[float]) -> pd.Series:
    """Made-up years dated by the last day of each."""
    return pd.Series(values, index=pd.date_range(f"{first}-12-31", periods=len(values), freq="YE"), dtype=float)


def check_sums() -> None:
    print("-- twelve-month sums, and two sources joined")
    found = sources.over_twelve_months(quarters("2020-01-01", [1, 2, 3, 4, 5, 6]))
    check("four quarters added, dated by the last day of the fourth", close(found, pd.Series([10.0, 14.0, 18.0], index=days("2020-12-31", "2021-03-31", "2021-06-30"))), dict(found))
    ends = quarters("2020-01-01", [1, 2, 3, 4, 5, 6]).set_axis(pd.date_range("2020-03-31", periods=6, freq="QE"))
    check("quarters dated by their last day give the same", close(sources.over_twelve_months(ends), found))
    gap = quarters("2020-01-01", [1, 2, 3, 4, np.nan, 6, 7, 8, 9])
    check("a missing quarter: no sum of the four that would hold it", list(sources.over_twelve_months(gap).index) == list(days("2020-12-31", "2022-03-31")), list(sources.over_twelve_months(gap).index))
    check("... nor where its row is absent", close(sources.over_twelve_months(gap.dropna()), sources.over_twelve_months(gap)))
    older = years(2000, [1, 2, 3, 4, 5, 6, 7, 8, 9])  # 2000 to 2008
    newer = pd.Series([30.0, 31.0, 60.0, 61.0], index=days("2002-12-31", "2003-12-31", "2006-12-31", "2007-06-30"))
    both = sources.joined(older, newer)
    check("the older before the newer's first figure and in its gap of three years, none after its last, the newer's own kept",
          close(both, pd.Series([1.0, 2.0, 30.0, 31.0, 5.0, 6.0, 60.0, 61.0], index=days("2000-12-31", "2001-12-31", "2002-12-31", "2003-12-31", "2004-12-31", "2005-12-31", "2006-12-31", "2007-06-30"))), dict(both))
    yearly = pd.Series([1.0, 2.0], index=days("2001-12-31", "2002-12-31"))
    mid = pd.Series([9.0], index=days("2002-06-30"))
    check("a year between two of the newer's figures is no gap", close(sources.joined(mid, yearly), yearly))


def check_nations() -> None:
    print("-- each nation's own source, on made-up figures")
    rates = {"W077RC1Q027SBEA": quarters("1947-01-01", [40, 44, 48, 52, 56]) * BILLION, "W077RC1A027NBEA": pd.Series([9.0, 10.0, 46.0], index=days("1945-01-01", "1946-01-01", "1947-01-01")) * BILLION,
             "W762RC1A027NBEA": pd.Series([7.0, 8.0], index=days("1959-01-01", "1960-01-01")) * BILLION}
    with stood_in(_fred=rates.__getitem__):
        together, states = sources._united_states("n"), sources._united_states("p")
    check("the U.S.: the mean of four annual rates, the years before 1947-12-31", close(together, pd.Series([9.0, 10.0, 46.0, 50.0], index=days("1945-12-31", "1946-12-31", "1947-12-31", "1948-03-31")) * BILLION), dict(together))
    check("the states' by the year alone", close(states, pd.Series([7.0, 8.0], index=days("1959-12-31", "1960-12-31")) * BILLION))

    when = pd.date_range("1989-01-01", periods=12, freq="QS")
    table = pd.DataFrame({vector: float(number) for number, vector in enumerate([*sources.CDN_QUARTERS.values(), *sources.CDN_OLDER_QUARTERS.values(), *sources.CDN_PAID_TO_EACH_OTHER], 1)}, index=when)
    table.loc[when < "1990-01-01", list(sources.CDN_QUARTERS.values())] = np.nan
    with stood_in(statcan_wds_vectors=lambda vectors, latest_n: table[vectors]):
        federal, apart = sources._canada("f"), sources._canada("n")
    own, before = table[sources.CDN_QUARTERS["f"]].iloc[-1], table[sources.CDN_OLDER_QUARTERS["f"]].iloc[0]
    check("Canada: 36-10-0477's until 10-10-0015 has four quarters, then 10-10-0015's", federal[:"1990-09-30"].eq(before * 4 * MILLION).all() and federal["1990-12-31":].eq(own * 4 * MILLION).all() and len(federal) == 9, dict(federal))
    paid = float(table[list(sources.CDN_PAID_TO_EACH_OTHER)].iloc[0].sum())
    alone = float(table[sources.CDN_OLDER_QUARTERS["p"]].iloc[0] + table[sources.CDN_OLDER_QUARTERS["m"]].iloc[0])
    check("... non-federal: the two added, less the four flows between them", bool(np.allclose(apart, (alone - paid) * 4 * MILLION)) and len(apart) == 9, f"{alone:g} less {paid:g} a quarter")
    with stood_in(statcan_wds_vectors=lambda vectors, latest_n: table[vectors[1:]]):
        check("... a vector not answered is refused, by its name", *refused(lambda: sources._canada("f"), sources.CDN_QUARTERS[GENERAL_LEVEL]))

    class Answer:
        def __init__(self, unit: str):
            self.unit = unit

        def json(self):
            rows = [{"date": f"2020 Q{number}", "value": str(number)} for number in range(1, 5)] + [{"date": "2021 Q1", "value": " "}]
            return {"description": {"unit": self.unit}, "quarters": rows}

    with stood_in(uk_get=lambda _url: Answer("m")):
        check("the UK: £ million by the quarter, a blank left out", close(sources._united_kingdom("f"), pd.Series([10.0 * MILLION], index=days("2020-12-31"))))
    with stood_in(uk_get=lambda _url: Answer("%")):
        check("... another unit refused", *refused(lambda: sources._united_kingdom("f"), "expected the unit 'm'"))

    # Eurostat: a table of (dataset, level, item).
    european = {("gov_10a_main", "p", "TR"): years(2010, [100, 110]), ("gov_10a_main", "m", "TR"): years(2010, [60, 70]),
                ("gov_10a_main", "p", "D7PAY_S1313"): years(2010, [20, 25]), ("gov_10a_main", "p", "D9PAY_S1313"): years(2010, [5, 5]),
                ("gov_10a_main", "m", "D7PAY_S1312"): years(2011, [3]),
                ("gov_10a_main", "f", "TR"): years(2010, [200, 210, 220]), ("gov_10q_ggnfa", "f", "TR"): quarters("2011-01-01", [50] * 8)}
    nothing = pd.Series(dtype=float, index=pd.DatetimeIndex([], name=DATE_COLUMN))
    imf = years(2011, [420, 462, 504])
    longer = years(2011, [420, 462])
    with stood_in(_eurostat_values=lambda dataset, _geo, letter, item="TR": european.get((dataset, letter, item), nothing), _gfs=lambda _nation, _sector: imf):
        two, one, danish = (sources._european(key, letter) for key, letter in (("de", "n"), ("de", "f"), ("dk", "f")))
        european["gov_10q_ggnfa", "f", "TR"] = quarters("2011-01-01", [50] * 7)
        few = sources._european("de", "f")
        european["gov_10q_ggnfa", "f", "TR"] = quarters("2011-01-01", [50] * 8)
        with stood_in(_gfs=lambda _nation, _sector: longer):
            not_later = sources._european("dk", "f")
    check("Eurostat, two levels together: their sum less the current and capital transfers each pays the other, one not given counted as none",
          close(two, pd.Series([160.0 - 25.0, 180.0 - 33.0], index=years(2010, [0, 0]).index)), dict(two))
    check("... a level's years, then its quarters' sums", close(one.iloc[:2], pd.Series([200.0, 200.0], index=days("2010-12-31", "2011-12-31"))) and one.index[-1] == pd.Timestamp("2012-12-31") and len(one) == 6, dict(one))
    check("... of fewer than eight quarters, the years alone", close(few, years(2010, [200, 210, 220])))
    check("... Denmark after its last: the IMF's, at the ratio of the last year both have", bool(np.isclose(danish["2013-12-31"], 504 * 200 / 462)) and danish.index[-1] == pd.Timestamp("2013-12-31"), dict(danish.iloc[-2:]))
    check("... and then by the year throughout, so that it is carried on as a yearly series; by the quarter where the IMF has nothing later",
          list(danish.index) == list(days("2010-12-31", "2011-12-31", "2012-12-31", "2013-12-31")) and close(not_later, one), (list(danish.index), len(not_later)))

    oecd = {(nation, sector): years(2005, [10, 20, 30]) * scale for nation in ("JPN", "KOR", "AUS", "MEX", "NZL") for scale, sector in enumerate(("S13", "S1311", "S1312", "S1313"), 1)}
    grants = pd.DataFrame({"a": years(2005, [1, 2]), "b": years(2005, [0.5, np.nan])})
    older = years(1995, list(range(1, 12)))
    outlook = pd.DataFrame({"IND.GGR.A": years(pd.Timestamp.today().year - 3, [1, 2, 3, 4, 5, 6])})
    centre = pd.concat([years(2016, [1, 2, 3]), years(2022, [2.5])])
    with stood_in(_oecd=lambda: oecd, _gfs=lambda _nation, _sector: older, imf_download=lambda _flow, keys: outlook if keys == ["IND.GGR.A"] else grants.set_axis(keys, axis=1)):
        japan, japan_local, korea, australia, states = (sources._oecd_nation(key, letter) for key, letter in (("jp", GENERAL_LEVEL), ("jp", "m"), ("kr", "f"), ("au", "n"), ("mx", "p")))
        zealand, africa, china, india = (sources._imf_nation(key, letter) for key, letter in (("nz", "f"), ("za", GENERAL_LEVEL), ("cn", "f"), ("in", GENERAL_LEVEL)))
        brazil = sources._imf_nation("br", "p")
    with stood_in(_gfs=lambda nation, sector: centre if (nation, sector) == ("IND", "S1311B") else older):
        india_centre, india_states = sources._imf_nation("in", "f"), sources._imf_nation("in", "p")
    check("Japan: all levels together by the calendar year, the IMF's before 2005", close(japan, pd.concat([older[:"2004-12-31"], oecd["JPN", "S13"]])), f"{japan.index[0]:%Y-%m-%d} to {japan.index[-1]:%Y-%m-%d}")
    check("... its local governments' by the fiscal year that ends on 31 March after", list(japan_local.index[-3:]) == list(days("2006-03-31", "2007-03-31", "2008-03-31")), list(japan_local.index[-3:]))
    check("South Korea's central government: the IMF's, of the sector its debt and interest are of", close(korea, older) and sources._GFS_SECTORS["KOR"] == (kr_data.KR_LEVEL_SECTORS["f"],) == ("S1321",))
    check("Australia: the year from 1 July, its S1312 state and local governments together", close(australia, oecd["AUS", "S1312"].set_axis(days("2006-06-30", "2007-06-30", "2008-06-30"))), dict(australia))
    check("Mexico: states and municipalities less what they pay each other, a year the IMF hasn't at the year before's",
          close(states, (oecd["MEX", "S1312"] + oecd["MEX", "S1313"]) - pd.Series([1.5, 2.0, 2.0], index=years(2005, [0, 0, 0]).index)), dict(states))
    both = older * 2
    given = both.loc["2005-12-31":"2005-12-31"] - 1.5
    check("Brazil: the same, of the IMF's", close(brazil.loc["2005-12-31":"2005-12-31"], given), dict(brazil))
    check("New Zealand: a fiscal year each", zealand.index.is_monotonic_increasing and zealand.index.is_unique and set(zealand.index.month) <= {3, 6}, f"{zealand.index[0]:%Y-%m-%d} to {zealand.index[-1]:%Y-%m-%d}")
    check("South Africa: the fiscal year that ends on 31 March after; China: the calendar year", set(africa.index.month) == {3} and africa.index[0] == pd.Timestamp("1996-03-31") and close(china, older))
    check("India's centre: not past 2018-19, the last on one basis; its states' as given", list(india_centre.index) == list(days("2017-03-31", "2018-03-31", "2019-03-31")) and len(india_states) == len(older), dict(india_centre))
    check("India: the fiscal year from April, no forecast: the last ended seven months ago or more",
          set(india.index.month) == {3} and india.index[-1] < pd.Timestamp.today() - pd.DateOffset(months=7) and 2 <= len(india) <= 3, f"to {india.index[-1]:%Y-%m-%d} of {len(outlook)} given")


def check_parser() -> None:
    print("-- the OECD's answer")
    head = "REF_AREA,SECTOR,TRANSACTION,PRICE_BASE,UNIT_MEASURE,UNIT_MULT,TIME_PERIOD,OBS_VALUE\n"
    good = head + "JPN,S13,OTR,V,XDC,6,2006,2\nJPN,S13,OTR,V,XDC,6,2005,1\nJPN,S13,OTR,V,XDC,6,2007,\nJPN,S13,OTE,V,XDC,6,2005,9\nKOR,S1311,OTR,V,XDC,6,2005,5\n"
    found = sources.parse_oecd_revenue(good)
    check("each nation's sector in the currency, by the year's end, a blank and another item left out",
          set(found) == {("JPN", "S13"), ("KOR", "S1311")} and close(found["JPN", "S13"], years(2005, [1, 2]) * MILLION), {key: dict(values) for key, values in found.items()})
    check("another unit refused", *refused(lambda: sources.parse_oecd_revenue(good.replace("KOR,S1311,OTR,V,XDC,6", "KOR,S1311,OTR,V,PT_B1GQ,0")), "expected millions of national currency"))
    check("a year given twice refused", *refused(lambda: sources.parse_oecd_revenue(good + "JPN,S13,OTR,V,XDC,6,2006,3\n"), "appears twice"))


def check_files() -> dict[tuple[str, str], pd.Series]:
    print("-- the data files")
    held = {(key, letter): baked.read_series(revenue.REVENUE_BAKED_SOURCE, revenue.revenue_code(key, letter)) for key, letter in sources.REVENUE_READERS}
    check("a file for each nation and level read", all(values is not None and len(values) for values in held.values()), f"{len(held)} files")
    there = {path.stem for path in (ROOT / "ratesplot" / "data" / "revenue").glob("*.csv")}
    check("... and no other", there == {revenue.revenue_code(key, letter) for key, letter in held}, sorted(there ^ {revenue.revenue_code(key, letter) for key, letter in held}))
    offered = {(nation.key, letter) for nation in TRUE_NATIONS for letter in (GENERAL_LEVEL, *(box[0] for box in nation.level_boxes))}
    check("every level each nation's boxes offer, and all together, of all thirty nations", offered <= set(held) and len(TRUE_NATIONS) == 30, sorted(offered - set(held)))
    wrong = [f"{key}_{letter}" for (key, letter), values in held.items()
             if not (values > 0).all() or not values.index.is_monotonic_increasing or not values.index.is_unique or not values.index.is_month_end.all()]
    check("each figure above zero, dated by a month's last day, in order", not wrong, wrong)
    above = [f"{key}_{letter} {float((values / held[key, GENERAL_LEVEL]).max()):.3f}" for (key, letter), values in held.items() if (values / held[key, GENERAL_LEVEL]).max() > 1.0001]
    check("no level's revenue above all levels' together", not above, above)
    short = []
    for nation in TRUE_NATIONS:
        letters = [letter for letter in ("f", "p", "m") if (nation.key, letter) in held] if (nation.key, "p") in held else [letter for letter in ("f", "n", "m") if (nation.key, letter) in held]
        summed = sum(held[nation.key, letter] for letter in letters) / held[nation.key, GENERAL_LEVEL] if letters else pd.Series(dtype=float)
        if nation.key not in WITH_A_FUND_APART and nation.key != "za" and summed.min() < 0.94:
            short.append(f"{nation.key} {summed.min():.3f}")
    check("the levels' sum no less than all together's, what governments pay each other counted in it, but where a social security fund stands apart", not short, short)
    pairs = [key for key, letter in held if letter == "n" and (key, "p") in held]
    over = [key for key in pairs if (held[key, "n"] / (held[key, "p"] + held[key, "m"])).max() > 1.005]
    check("two levels together: no more than the two added", not over, f"{', '.join(pairs)}; over: {over}")
    return held


def check_percentages(held: dict[tuple[str, str], pd.Series]) -> None:
    print("-- the percentages")
    dates = pd.date_range("2015-03-31", "2019-12-31", freq="QE")
    wrong, compared = [], 0
    for nation in TRUE_NATIONS:
        metadata = frontend_metadata(nation.key)
        levels = revenue.levels_of(metadata)
        rows = {column: pd.Series(100.0 * 1.01 ** np.arange(len(dates)) + number, index=dates) * BILLION for number, column in enumerate(levels)}
        letters = {letter for key, letter in held if key == nation.key}
        for letter in letters:
            rows[revenue_column(letter)] = held[nation.key, letter].reindex(held[nation.key, letter].index.union(dates)).ffill().reindex(dates)
        frame = pd.DataFrame(rows).rename_axis(DATE_COLUMN).reset_index()
        with contextlib.redirect_stdout(io.StringIO()):
            made = measures.as_percent_of_own_revenue(frame, metadata)
        for column, letter in levels.items():
            if letter not in letters or column not in made:
                continue
            want = frame[column] / frame[revenue_column(letter)] * 100
            compared += 1
            if not np.allclose(made[column], want, rtol=1e-12, equal_nan=True):
                wrong.append(f"{nation.key} {column}")
    check("each curve of every nation by its own government's revenue", not wrong and compared > 150, wrong or f"{compared} curves")
    check("South Africa's debt and interest by its national government's, Mexico's interest by its federal government's",
          revenue.levels_of(ZA)[ZA.debt_column] == "f" == revenue.levels_of(ZA)[ZA.interest_column] and revenue.levels_of(MX)[MX.interest_column] == "f" and revenue.levels_of(MX)[MX.debt_column] == GENERAL_LEVEL)
    check("Mexico's public sector debt by none", MX.second_debt_column not in revenue.levels_of(MX))
    check("the U.S. aggregate by general government's, each level by its own", revenue.levels_of(US)[US.debt_column] == GENERAL_LEVEL and all(revenue.levels_of(US)[component_column("debt", letter)] == letter for letter in "fpmn"))
    # Three debts: one with revenue from the third row, one whose revenue is missing, and one seen in the first and fourth rows alone.
    when = pd.date_range("2020-03-31", periods=6, freq="QE")
    frame = pd.DataFrame({DATE_COLUMN: when, US.debt_column: [10.0, 11, 12, 13, 14, 15], component_column("debt", "f"): [6.0] * 3 + [9.0] * 3, component_column("debt", "m"): [1.0] * 6,
                          revenue_column(GENERAL_LEVEL): [np.nan, np.nan, 4, 5, 0, 5], revenue_column("f"): [2.0, 3, 4, 3, 4, 5]})
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        made = measures.as_percent_of_own_revenue(frame, US)
    check("blank before its revenue's first figure and where revenue is not above zero", list(made[US.debt_column].isna()) == [True, True, False, False, True, False], list(made[US.debt_column]))
    check("taken where the debt is observed and held to the next, whatever revenue does between", list(made[component_column("debt", "f")]) == [300.0] * 3 + [300.0] * 3, list(made[component_column("debt", "f")]))
    check("a level with no revenue: blank, and named", made[component_column("debt", "m")].isna().all() and said.getvalue().count("no revenue of the government that owes it") == 1 and "Local US Public Debt" in said.getvalue(), said.getvalue().strip())
    # A revenue that ends before the debt does (the review of 2026-12-28): the curve ends with it, held only to the debt's next figure; none in the window; the share of GDP as it was.
    frame = pd.DataFrame({DATE_COLUMN: when, component_column("debt", "p"): [10.0, 10, 12, 12, 14, 15], revenue_column("p"): [5.0, 5, 5, np.nan, np.nan, np.nan],
                          component_column("debt", "f"): [6.0] * 6, revenue_column("f"): [np.nan] * 6})
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        made = measures.as_percent_of_own_revenue(frame, US)
    ended = made[component_column("debt", "p")]
    check("a curve ends with its revenue, and the log says when", list(ended[:4]) == [200.0, 200.0, 240.0, 240.0] and ended[4:].isna().all() and f"ends at {when[3]:%Y-%m-%d}" in said.getvalue(), (list(ended), said.getvalue().strip()))
    check("... and says of one with none in the window that it is not known there", made[component_column("debt", "f")].isna().all() and "not known in the window" in said.getvalue() and "is published" not in said.getvalue())
    ends = {component_column("debt", "p"): when[4], component_column("debt", "f"): when[4], US.debt_column: when[0]}
    frame = frame.assign(**{US.debt_column: 1.0})
    made[US.debt_column] = 1.0
    made.attrs[latest.PROJECTION_ATTR] = frame.attrs[latest.PROJECTION_ATTR] = ends
    check("... and it is no projection: none named where nothing is drawn past the debt's last figure", latest.projections_drawn(made) == {US.debt_column: when[0]} and len(latest.projections_drawn(frame)) == 3, latest.projections_drawn(made))
    owed, gdp = pd.Series([10.0, 12, 14]), pd.Series([5.0, np.nan, np.nan])
    check("... a share of GDP held as before", list(measures.ratio_at_observations(owed, gdp)) == [2.0, 2.0, 2.0])


def frontend_metadata(key: str):
    """The curves' columns of nation ``key``'s chart."""
    from ratesplot import plotting

    return next(country.metadata for country in plotting.COUNTRIES if country.key == key)


def check_drawing(held: dict[tuple[str, str], pd.Series]) -> None:
    print("-- what a drawing reads")
    # The debt's years end before the revenue's and begin after them, both with their frequency set (pandas 3.0.6 loses the last).
    debt, taken = (pd.DataFrame({column: np.arange(1.0, count + 1)}, index=pd.date_range(first, periods=count, freq="YE", name=DATE_COLUMN)) for column, first, count in ((component_column("debt", "m"), "2007-12-31", 18), (revenue_column("m"), "1970-12-31", 56)))
    with contextlib.redirect_stdout(io.StringIO()):
        daily = replace(parse_args(["--no-gui", "--own"]), start=pd.Timestamp("2020-01-01"), end=pd.Timestamp("2026-06-30"))
    aligned = joins.align_macro(pd.DataFrame(), [debt, taken], daily).set_index(DATE_COLUMN)[revenue_column("m")]
    check("a year's revenue published before its debt is in the frame", aligned["2025-12-31"] == 56 and 55 < aligned["2025-06-30"] < 56, (aligned["2025-06-30"], aligned["2025-12-31"]))
    everything = "--na:" + ",".join(nation.codes[0] for nation in TRUE_NATIONS)

    def config_of(*tokens: str):
        with contextlib.redirect_stdout(io.StringIO()):
            return parse_args(["--no-gui", "-s:2010", "--e:2026-09-01", everything, *tokens])

    own, plain = config_of("--own", "--debt", "--interest", "--gdp", "--payments"), config_of("--debt", "--interest", "--gdp", "--payments")
    check("GDP and the balance of payments not drawn under it, drawn without it", not own.draws_gdp and not own.draws_payments and plain.draws_gdp and plain.draws_payments)
    check("... GDP not asked for", not own.needs_gdp)
    check("neither debt nor interest ticked: no measure", not config_of("--own", "--gdp", "--no-debt", "--no-interest").own_revenue)
    payloads, flags = choices_from_config(own)
    reason = frontend.greyed_reason("master", payloads, flags)
    check("the master currency's boxes greyed under it: a share of revenue is in no currency", "share of revenue is in no currency" in reason, reason)
    asked: list[str] = []

    def no_network(*args, **_kwargs):
        asked.append(str(args[:2]))
        raise ConnectionError("no network in this check")

    kept = http._cached, http.requests.Session.get
    http._cached, http.requests.Session.get = no_network, no_network
    try:
        frames = {nation.key: revenue.fetch_own_revenue(nation.key, own.for_nation(nation.key)) for nation in TRUE_NATIONS}
        levels = config_of("--own", "--debt:fpmn", "--no-interest")
        by_level = {nation.key: revenue.fetch_own_revenue(nation.key, levels.for_nation(nation.key)) for nation in TRUE_NATIONS}
    finally:
        http._cached, http.requests.Session.get = kept
    check("the revenue of all thirty nations read, by level too, and nothing asked of any source", not asked and all(frame is not None and len(frame) for frame in (*frames.values(), *by_level.values())), asked[:3])
    lacking = [nation.key for nation in TRUE_NATIONS
               if {revenue_column(letter) for letter in (nation.view("components", levels.for_nation(nation.key).components) or ())} - set(by_level[nation.key].columns)]
    check("every level chosen has its revenue in the frame", not lacking, lacking)
    check("not under it: nothing read", all(revenue.fetch_own_revenue(nation.key, plain.for_nation(nation.key)) is None for nation in TRUE_NATIONS))
    first = {nation.key: revenue.revenue_earliest(nation.key, own.for_nation(nation.key)) for nation in TRUE_NATIONS}
    check("the coverage warning is given its first figure", first["us"] == {"Government revenue (--own-revenue)": pd.Timestamp("1929-12-31")} and all(first.values()), first["us"])
    local = config_of("--own", "--debt:m", "--no-interest")
    by_name = {key: revenue.revenue_earliest(key, local.for_nation(key)) for key in ("uk", "us")}
    check("... of the levels drawn alone, each by its name", [list(found.values())[0].year for found in by_name.values()] == [1998, 1959] and all(len(found) == 1 and "Government revenue, " in list(found)[0] for found in by_name.values()), by_name)
    check("the other end of the axis with one limit set: past every nation's share", own.default_macro_ylim() == (0.1, 10_000.0) and replace(own, own_revenue=False, relative=True).default_macro_ylim() == (0.1, 1_000.0))


def main() -> int:
    check_sums()
    check_nations()
    check_parser()
    held = check_files()
    check_percentages(held)
    check_drawing(held)
    print(f"\n{results.count(True)} of {len(results)} checks passed")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
