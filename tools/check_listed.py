#!/usr/bin/env python3
"""Check the value of each nation's listed companies (--listed, 25.1), with no network.

* how ``listed_sources`` reads each source, on made-up answers: the OECD's quarters and years, each dated by its period's last
  day, another unit, sector or instrument and a period given twice refused; the years before the quarters, and what is left
  out of Ireland's, Poland's and Romania's; the U.S. total less the funds' shares, none before a fund's first figure, and cut
  where a fund's shares end before the total; Japan's Marches before its quarters; the World Bank's dollars at each year's
  last rate, this year's December no year's end, and the years left out of India's, Australia's and South Africa's;
* the data files as baked: one for every nation but Iceland, every figure above zero, in order, at a quarter's end; the
  figures of the end of 2025 (2024, India's) as surveyed on 2026-12-29, within what a revision moves them; and each move against the nation's
  share prices', the known exceptions named;
* the value carried on by share prices: worked out here a second way; level with no index; and stood at each published figure
  since 2000, how far the next one is missed, nation by nation;
* what a chart reads and says: nothing of any source, nothing where it is not drawn, a warning for Iceland; the measures; the
  legend's words; the option's spelling; what is greyed; the comparison; the sources a saved file names.

    python tools/check_listed.py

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

from ratesplot import compare, equities, export, frontend, http, latest, listed, listed_sources as sources, measures, plotting  # noqa: E402
from ratesplot.cli import parse_args  # noqa: E402
from ratesplot.config import (  # noqa: E402
    DATE_COLUMN, GDP_COLUMN, LISTED_BY_LISTING, LISTED_COLUMN, LISTED_NONE, PAYMENTS_COLUMNS, SERIES_KINDS, TRUE_NATIONS, US, listed_label, macro_column_kind,
    nation_by_key, projection_label,
)
from ratesplot.options import choices_from_config, command_line_tokens  # noqa: E402

results: list[bool] = []
MILLION, TRILLION = 1e6, 1e12
# The value at the end of 2025 (India's: 2024), in trillions of the nation's currency, as each source gave it on 2026-12-29: a file on another
# scale, in another currency or of another thing is far from it, a source's revision is not.
SURVEYED = {
    "us": 69.52, "jp": 1186.0, "mx": 14.61, "eu": 13.35, "au": 3.07, "kr": 3982.0, "in": 439.0, "cn": 108.5, "za": 23.1, "br": 4.77, "ch": 2.00, "nz": 0.179,
}
# Moves over a quarter that part from the share prices' by more than 30 % either way, each looked at in the survey: big listings (Norway's Statoil,
# Romania's Hidroelectrica), Sweden's low figure at the March 2000 peak, Romania's value lagging the index through the crash of 2008.
KNOWN_MOVES = {"no": {"2001-06"}, "se": {"2000-03"}, "ro": {"2008-09", "2009-03", "2009-06", "2023-09"}}
# The root-mean-square miss of the next quarter's figure, in %, measured 2026-12-29: at most this, and for these two at most that.
MISS, MISS_OF = 6.5, {"ie": 8.5, "ro": 12.0}


def check(name: str, ok: bool, detail: object = "") -> None:
    results.append(bool(ok))
    print(f"{'ok  ' if ok else 'FAIL'} {name}" + (f"  [{detail}]" if detail != "" else ""), flush=True)


def refused(call, words: str) -> tuple[bool, str]:
    try:
        call()
    except ValueError as error:
        return words in str(error), str(error)
    return False, "not refused"


@contextlib.contextmanager
def stood_in(module, **answers):
    """``module``'s names replaced for a while, the sources' kept answers forgotten before and after."""
    kept = {name: getattr(module, name) for name in answers}
    sources.forget_answers()
    try:
        for name, answer in answers.items():
            setattr(module, name, answer)
        yield
    finally:
        for name, own in kept.items():
            setattr(module, name, own)
        sources.forget_answers()


def config_of(*tokens: str):
    with contextlib.redirect_stdout(io.StringIO()):
        return parse_args(["--no-gui", *tokens])


def until_today(tokens: tuple[str, ...]) -> bool:
    """Whether a chart of these choices is carried on to today."""
    return not any(token.startswith(("--no-proj", "--e:")) for token in tokens)


def said_by(call) -> tuple[object, str]:
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        found = call()
    return found, said.getvalue()


# ---------------------------------------------------------------------------
# The sources, on made-up answers
# ---------------------------------------------------------------------------

_COLUMNS = "REF_AREA,SECTOR,ACCOUNTING_ENTRY,TRANSACTION,INSTR_ASSET,UNIT_MEASURE,UNIT_MULT,TIME_PERIOD,OBS_VALUE"


def _oecd_text(rows: list[tuple[str, str, object]], **other: str) -> str:
    fixed = {"SECTOR": "S1", "ACCOUNTING_ENTRY": "L", "TRANSACTION": "LE", "INSTR_ASSET": "F511", "UNIT_MEASURE": "XDC", "UNIT_MULT": "6"} | other
    return "\n".join([_COLUMNS, *(",".join([area, *fixed.values(), when, str(value)]) for area, when, value in rows)])


def check_oecd() -> None:
    print("-- the OECD's balance sheets")
    rows = [("CAN", "2025-Q4", 20), ("CAN", "2025-Q3", 10), ("CAN", "2026-Q1", ""), ("GBR", "2025-Q4", 7)]
    found = sources.parse_oecd_listed(_oecd_text(rows))
    check("quarters in order, at their last days, in units, one with no figure left out",
          list(found["CAN"].items()) == [(pd.Timestamp("2025-09-30"), 10 * MILLION), (pd.Timestamp("2025-12-31"), 20 * MILLION)] and len(found["GBR"]) == 1, found["CAN"].to_dict())
    years = sources.parse_oecd_listed(_oecd_text([("CAN", "1995", 3), ("CAN", "1996", 4)]))["CAN"]
    check("years at theirs", list(years.index) == [pd.Timestamp("1995-12-31"), pd.Timestamp("1996-12-31")])
    for name, other in (("in dollars", {"UNIT_MEASURE": "USD"}), ("of financial companies", {"SECTOR": "S12"}), ("of unlisted shares", {"INSTR_ASSET": "F512"}),
                        ("held, not issued", {"ACCOUNTING_ENTRY": "A"}), ("in billions", {"UNIT_MULT": "9"})):
        ok, why = refused(lambda: sources.parse_oecd_listed(_oecd_text(rows, **other)), "expected the listed shares of the whole economy")
        check(f"an answer {name}: refused", ok, why)
    ok, why = refused(lambda: sources.parse_oecd_listed(_oecd_text([*rows, ("CAN", "2025-Q4", 21)])), "twice")
    check("a quarter given twice: refused", ok, why)

    def answer(key: str, *, url: str):
        quarterly = "T720R_Q" in url
        whens = [str(p).replace("Q", "-Q") for p in pd.period_range("2005Q1", "2014Q4", freq="Q")] if quarterly else [str(year) for year in range(1995, 2015)]
        text = _oecd_text([(area, when, 100 + place) for area in sources.OECD_NATIONS_READ.values() for place, when in enumerate(whens)])
        return type("Answer", (), {"text": text})()

    with stood_in(sources, oecd_get=answer):
        made = {key: sources.LISTED_READERS[key][0]() for key in ("de", "ie", "pl", "ro", "cz")}
    check("the years before the quarters, then the quarters", list(made["de"].index[:11].year) == list(range(1995, 2005)) + [2005] and made["de"].index[10] == pd.Timestamp("2005-03-31"), made["de"].index[:12].strftime("%Y-%m").tolist())
    check("Ireland by the year to 2012, by the quarter from 2013", list(made["ie"].index[-9:].strftime("%Y-%m")) == ["2012-12"] + [f"{y}-{m}" for y in (2013, 2014) for m in ("03", "06", "09", "12")], made["ie"].index[-10:].strftime("%Y-%m").tolist())
    check("Poland's years from 1998", made["pl"].index[0] == pd.Timestamp("1998-12-31"), made["pl"].index[0])
    check("... its first quarter, a copy of the year's end, left out of Czechia's", pd.Timestamp("2005-03-31") in made["cz"].index and sources.OECD_QUARTERS_FROM["cz"] == pd.Timestamp("2004-06-30"))
    check("Romania's quarters from 2007, no year before them", made["ro"].index[0] == pd.Timestamp("2007-03-31"), made["ro"].index[0])


def check_other_sources() -> None:
    print("-- the Federal Reserve, the Bank of Japan, the World Bank")
    quarters = pd.date_range("2025-01-01", periods=5, freq="QS")

    def fred(code: str) -> pd.DataFrame:
        values = {sources.US_TRADED: [100.0, 110, 120, 130, 140], sources.US_FUNDS[0]: [np.nan, 10, 20, 30, 40], sources.US_FUNDS[1]: [1.0, 1, 1, 1, np.nan]}[code]
        return pd.DataFrame({DATE_COLUMN: quarters, code: values})

    with stood_in(sources, fetch_fred_csv=fred):
        us, said = said_by(sources.LISTED_READERS["us"][0])
    check("the U.S. total less both funds' shares, none before a fund's first figure, at the quarter's last day",
          list(us.items()) == [(pd.Timestamp("2025-03-31"), 99 * MILLION), (pd.Timestamp("2025-06-30"), 99 * MILLION), (pd.Timestamp("2025-09-30"), 99 * MILLION), (pd.Timestamp("2025-12-31"), 99 * MILLION)], us.to_dict())
    check("... and cut where a fund's shares end before the total, the log saying so", us.index[-1] == pd.Timestamp("2025-12-31") and "ends at 2025-12-31" in said, said.strip())

    def boj(database: str, codes: list[str]) -> dict[str, pd.Series]:
        code, = codes
        index = pd.to_datetime(["1996-03-31", "1997-03-31", "1998-03-31"]) if code == sources.JP_MARCHES else pd.to_datetime(["1997-12-31", "1998-03-31"])
        return {code: pd.Series(np.arange(1.0, len(index) + 1), index=index)}

    with stood_in(sources, boj_download=boj):
        japan = sources.LISTED_READERS["jp"][0]()
    check("Japan's Marches before its quarters, in yen", list(japan.items()) == [(pd.Timestamp("1996-03-31"), 1e8), (pd.Timestamp("1997-03-31"), 2e8), (pd.Timestamp("1997-12-31"), 1e8), (pd.Timestamp("1998-03-31"), 2e8)], japan.to_dict())

    def bank(url: str):
        rows = [{"indicator": {"id": sources.WORLD_BANK_INDICATOR}, "countryiso3code": code, "date": str(year), "value": None if year == 2010 else float(year)}
                for code, _rate, _inverted in sources.WORLD_BANK_NATIONS_READ.values() for year in range(2026, 1979, -1)]
        return type("Answer", (), {"json": lambda _self: [{"pages": 1}, rows]})()

    this_year = pd.Timestamp.today().year
    days = pd.date_range("1979-06-01", f"{this_year}-12-15", freq="D")
    rate = pd.Series(np.where(days.month == 12, 2.0 + days.day / 100, 9.0), index=days)
    with stood_in(sources, qpsd_get=bank, read_series=lambda _source, _code: rate):
        made = {key: sources.LISTED_READERS[key][0]() for key in ("au", "in", "za", "ch")}
    check("dollars at the last rate of the year, times it or over it", made["ch"][pd.Timestamp("2009-12-31")] == 2009 * 2.31 and np.isclose(made["au"][pd.Timestamp("2009-12-31")], 2009 / 2.31), (made["ch"].iloc[-1], made["au"].iloc[-1]))
    check("a year with no figure left out, and this year's December no year's end", pd.Timestamp("2010-12-31") not in made["ch"].index and made["ch"].index[-1].year == min(2026, this_year - 1), made["ch"].index[-1])
    check("India without 2018 and 2025, Australia from 1989, South Africa from 1981", not {2018, 2025} & set(made["in"].index.year) and made["au"].index[0].year == 1989 and made["za"].index[0].year == 1981 and made["ch"].index[0].year == 1980,
          (made["in"].index[-1], made["au"].index[0], made["za"].index[0]))
    ends = pd.to_datetime(["2024-12-31", "2026-12-31"])
    prices = pd.Series([100.0, 110.0, 120.0], index=pd.to_datetime(["2024-12-01", "2025-12-01", "2026-12-01"]))
    held = pd.Series([50.0], index=ends[:1])
    with stood_in(sources, share_index=lambda _key: prices):
        found = {name: sources.doubted_year(key, pd.Series(values, index=ends), held) for name, key, values in (
            ("doubled", "in", [50.0, 125.0]), ("halved", "za", [50.0, 30.0]), ("as its share prices", "in", [50.0, 62.0]), ("no yearly nation", "de", [50.0, 500.0]))}
    with stood_in(sources, share_index=lambda _key: prices.iloc[:2]):
        found["share prices not out"] = sources.doubted_year("in", pd.Series([50.0, 62.0], index=ends), held)
    check("a new year that parts from the share prices stops the bake, as India's doubled ones would; one like them doesn't",
          "2.08 times as far" in found["doubled"] and found["halved"] and "not known yet" in found["share prices not out"] and not found["as its share prices"] and not found["no yearly nation"], found)
    for name, answer in (("an error's", [{"message": [{"id": "120"}]}]), ("another indicator's", [{"pages": 1}, [{"indicator": {"id": "X"}, "value": 1, "countryiso3code": "CHE", "date": "2000"}]]),
                         ("one of several pages", [{"pages": 2}, [{"indicator": {"id": sources.WORLD_BANK_INDICATOR}, "value": 1, "countryiso3code": "CHE", "date": "2000"}]])):
        ok, why = refused(lambda: sources.parse_world_bank(answer), "the World Bank")
        check(f"the World Bank's answer, {name}: refused", ok, why)


# ---------------------------------------------------------------------------
# The files
# ---------------------------------------------------------------------------


def check_files() -> dict[str, pd.Series]:
    print("-- the files as baked")
    held = {nation.key: listed.listed_value(nation.key) for nation in TRUE_NATIONS}
    check("one for every nation but Iceland, and a reader for each", {key for key, values in held.items() if values is None} == set(LISTED_NONE) and set(sources.LISTED_READERS) == {key for key, values in held.items() if values is not None})
    held = {key: values for key, values in held.items() if values is not None}
    odd = [key for key, values in held.items() if not (values > 0).all() or not values.index.is_monotonic_increasing or values.index.has_duplicates or not values.index.is_quarter_end.all()]
    check("every figure above zero, in order, once, at a quarter's end", not odd, odd)
    far = {}
    for key, trillions in SURVEYED.items():
        now = held[key].get(pd.Timestamp("2024-12-31" if key == "in" else "2025-12-31"), np.nan) / TRILLION
        if not abs(now / trillions - 1) < 0.05:
            far[key] = (round(float(now), 3), trillions)
    check("the figures of 2025 as surveyed, within 5 %", not far, far)
    by_year = [key for key in LISTED_BY_LISTING if held[key].index.to_series().diff().dt.days.min() < 360]
    copies = {key: values.index[values.diff() == 0].strftime("%Y-%m").tolist() for key, values in held.items() if (values.diff() == 0).any()}
    check("no figure a copy of the one before it", not copies, copies)
    yearly = {}
    for key in LISTED_BY_LISTING:
        own, prices = held[key].set_axis(held[key].index.year), equities.share_index(key).loc[lambda index: index.index.month == 12].pipe(lambda index: index.set_axis(index.index.year))
        moves = (own / own.shift()) / (prices.reindex(own.index) / prices.reindex(own.index).shift())
        if beyond := {int(year): round(float(move), 2) for year, move in moves.items() if not np.isnan(move) and not 1 / 1.6 < move < 1.6}:
            yearly[key] = beyond
    check("no year of the eight parts from its share prices by 1.6 times, but China's 2007 (its big banks listed)", yearly == {"cn": {2007: yearly.get("cn", {}).get(2007)}}, yearly)
    check("the eight by place of listing by the year alone", not by_year, by_year)
    unlike = {}
    for key, values in held.items():
        quarters = values.loc[values.index.to_series().diff().dt.days < 100]
        index = middles(key)
        moves = (values / values.shift()) / pd.Series(np.interp(days(values.index), *index, left=np.nan), values.index).pipe(lambda prices: prices / prices.shift())
        beyond = moves.reindex(quarters.index).loc[lambda move: (move > 1.3) | (move < 1 / 1.3)]
        if new := set(beyond.index.strftime("%Y-%m")) - KNOWN_MOVES.get(key, set()):
            unlike[key] = sorted(new)
    check("no quarter moves 30 % otherwise than the nation's share prices, but those known", not unlike, unlike)
    return held


def days(index) -> np.ndarray:
    return (pd.DatetimeIndex(index) - pd.Timestamp("1900-01-01")).days.to_numpy(dtype=float)


def middles(key: str) -> tuple[np.ndarray, np.ndarray]:
    """The share-price index of nation ``key`` as points: the middle of each month, as ``frames.at_middle_of_month`` puts it, and its average."""
    index = equities.share_index(key)
    half = index.index.days_in_month // 2
    return days(index.index) + half, index.to_numpy()


# ---------------------------------------------------------------------------
# Carried on by share prices
# ---------------------------------------------------------------------------


def check_carried(held: dict[str, pd.Series]) -> None:
    print("-- carried on by share prices")
    months = pd.date_range("2026-01-01", "2026-11-01", freq="MS")
    index = pd.Series(np.linspace(100.0, 200.0, len(months)), index=months)
    start, dates = pd.Timestamp("2026-06-30"), pd.Series(pd.date_range("2026-07-01", "2026-12-29", freq="D"))
    values, words = latest._share_price_steered(dates, start, 50.0, index)
    at = days(months) + np.asarray(months.days_in_month) // 2
    here = 50.0 * np.interp(days(dates), at, index) / np.interp(days([start]), at, index)
    check("the last figure times the index's move since, each month's average at its middle", np.allclose(values, here, rtol=1e-3) and abs(values[0] / 50.0 - 1) < 0.01, (values[0], values[-1]))
    check("... level after the last month's middle, the log saying to when", len(set(np.round(values[dates.to_numpy() >= np.datetime64("2026-11-17")], 9))) == 1 and "to 2026-11" in words, words)
    for name, known in (("no index", None), ("an index that ends before the figure", index.loc[:"2026-05-01"]), ("one that begins after it", index.loc["2026-08-01":])):
        check(f"{name}: nothing to carry it on by", latest._share_price_steered(dates, start, 50.0, known) is None)
    kind = SERIES_KINDS["listed"]
    check("its kind: filled in and carried on, but no debt", kind.filled_in and kind.projected and kind.in_steps and not kind.is_debt and macro_column_kind(LISTED_COLUMN) is kind)
    missed = {}
    for key, figures in held.items():
        known = figures.loc["1999-12-31":]
        steps = [(one, two) for one, two in zip(known.index, known.index[1:]) if (two - one).days < 100]
        if len(steps) < 40:
            continue
        prices = equities.share_index(key)
        errors = [latest._share_price_steered(pd.Series([two]), one, known[one], prices)[0][0] / known[two] - 1 for one, two in steps]
        missed[key] = round(100 * float(np.sqrt(np.mean(np.square(errors)))), 1)
    over = {key: miss for key, miss in missed.items() if miss > MISS_OF.get(key, MISS)}
    check(f"stood at each figure since 2000, the next quarter's met within {MISS} % (root mean square) for all but Ireland and Romania", len(missed) == 20 and not over, missed)


# ---------------------------------------------------------------------------
# What a chart reads, says and offers
# ---------------------------------------------------------------------------


def check_drawing(held: dict[str, pd.Series]) -> None:
    print("-- what a chart reads and says")
    asked: list[str] = []

    def no_network(*args, **_kwargs):
        asked.append(str(args[:2]))
        raise ConnectionError("no network in this check")

    everything = "--na:" + ",".join(nation.codes[0] for nation in TRUE_NATIONS)
    config, without = config_of(everything, "--listed"), config_of(everything, "--gdp")
    own = config_of(everything, "--listed", "--debt", "--own")
    kept = http._cached, http.requests.Session.get
    http._cached, http.requests.Session.get = no_network, no_network
    try:
        frames, said = said_by(lambda: {nation.key: listed.fetch_listed(nation.key, config.for_nation(nation.key)) for nation in TRUE_NATIONS})
        prices = {nation.key: listed.share_prices(nation.key, config.for_nation(nation.key)) for nation in TRUE_NATIONS}
        nothing = [listed.fetch_listed(nation.key, chart.for_nation(nation.key)) for chart in (without, own) for nation in TRUE_NATIONS]
    finally:
        http._cached, http.requests.Session.get = kept
    check("every nation's value and share prices read, and nothing asked of any source", not asked and all(frames[key] is not None and prices[key] is not None for key in held), asked[:3])
    check("Iceland's not drawn, and the log says why", frames["is"] is None and prices["is"] is None and "Iceland's listed companies is not drawn: no source that a program may read publishes it" in said)
    check("not ticked, or under % of own revenue: nothing read", all(frame is None for frame in nothing) and own.own_revenue and not own.draws_listed)
    check("a chart of it alone has a right axis, and needs GDP under -r alone", config.has_macro_series and not config.needs_gdp and config_of("--listed", "-r").needs_gdp)
    check("no share index's or commodity's chart draws it", not any(config.for_nation(nation.key).draws_listed for nation in (nation_by_key("eqca"), nation_by_key("xau"))))

    print("-- each nation's chart prepared, nothing answering")
    for name, tokens in (("to today", ()), ("in steps, to today", ("--no-daily",)), ("with no projection", ("--no-projections",)), ("in steps, with none", ("--no-daily", "--no-projections")), ("to a past End", ("--e:2026-03-20",))):
        wrong, chart = {}, config_of(everything, "--listed", "-s:2015", *tokens)
        http._cached, http.requests.Session.get = no_network, no_network
        try:
            for country in plotting.COUNTRIES:
                if country.key not in held:
                    continue
                macro, _said = said_by(lambda: country.prepare(plotting.chart_config(chart, country.key))[1])
                own = macro.set_index(DATE_COLUMN)[LISTED_COLUMN].dropna()
                last = held[country.key].index[-1]
                until = chart.end if until_today(tokens) else min(chart.end, last)
                drawn = own.loc[own.index >= pd.Timestamp("2015-01-01")]
                figures = held[country.key].loc["2015-01-01":min(until, last)]
                met = drawn.reindex(figures.index).dropna()
                if drawn.index[-1] > until or (until - drawn.index[-1]).days > (0 if until == last else 6):
                    wrong[country.key] = f"runs to {drawn.index[-1]:%Y-%m-%d}, not {until:%Y-%m-%d}"
                elif len(met) < len(figures) * 0.6 or not np.allclose(met, figures[met.index]):
                    wrong[country.key] = f"{len(met)} of {len(figures)} figures met"
                elif until > last:
                    at, prices = middles(country.key)
                    beyond = drawn.loc[drawn.index > last]
                    here = held[country.key].iloc[-1] * np.interp(days(beyond.index), at, prices) / np.interp(days([last]), at, prices)
                    if not np.allclose(beyond, here, rtol=2e-3):
                        wrong[country.key] = f"carried on to {beyond.iloc[-1]:.5g}, here {here[-1]:.5g}"
        finally:
            http._cached, http.requests.Session.get = kept
        check(f"{name}: all twenty-nine through their figures, and " + ("on by their share prices" if until_today(tokens) else "ending at the last, or at the End"), not wrong, wrong)
    http._cached, http.requests.Session.get = no_network, no_network
    kept_prices = equities.share_index
    try:
        steps = {}
        for key, first in (("in", 2016), ("nz", 2008)):
            chart = config_of(everything, "--listed", f"-s:{first}", "--no-daily", "--e:2026-06-30")
            country = next(country for country in plotting.COUNTRIES if country.key == key)
            macro, _said = said_by(lambda: country.prepare(plotting.chart_config(chart, key))[1])
            steps[key] = macro.set_index(DATE_COLUMN)[LISTED_COLUMN]
        listed_prices, listed.share_index = listed.share_index, lambda key: kept_prices(key).loc[:"2026-05-01"]
        try:
            chart = config_of("--na:de", "--listed", "-s:2020")
            country = next(country for country in plotting.COUNTRIES if country.key == "de")
            ended, said = said_by(lambda: country.prepare(plotting.chart_config(chart, "de"))[1])
        finally:
            listed.share_index = listed_prices
    finally:
        http._cached, http.requests.Session.get = kept
    blank = {"in": ("2018-12-31", "2019-12-30", "2019-12-31"), "nz": ("2010-12-31", "2012-12-30", "2012-12-31")}
    check("in steps, a year with no figure is blank, not the year before's held on",
          all(steps[key].loc[first:last].isna().all() and steps[key].loc[:first].iloc[-2] > 0 and steps[key][after] == held[key][pd.Timestamp(after)] for key, (first, last, after) in blank.items()))
    check("an index that stops before the last figure: the value ends there, no projection, and the log says so",
          ended.set_index(DATE_COLUMN)[LISTED_COLUMN].last_valid_index() == held["de"].index[-1] and LISTED_COLUMN not in latest.projections_drawn(ended) and "no share prices are known after it" in said, said.strip()[-160:])
    _none, said = said_by(lambda: listed.fetch_listed("in", replace(config_of("--na:in", "--listed", "-s:2026"), end=held["in"].index[-1] + pd.Timedelta(days=930)).for_nation("in")))
    check("a figure too old to be carried on: not drawn, and said", "too old to be carried on" in said, said.strip())
    late, said = said_by(lambda: listed.fetch_listed("ch", config_of("--na:ch", "--listed", "-s:2026-02", "--e:2026-08-01").for_nation("ch")))
    check("a window after the last figure, nothing carrying it on: not drawn, and said", late is None and "before Start" in said, said.strip())

    when = pd.date_range("2025-03-31", periods=3, freq="QE")
    frame = pd.DataFrame({DATE_COLUMN: when, LISTED_COLUMN: [200.0, 220, 210], GDP_COLUMN: [100.0, 100, 105]})
    share = measures.as_percent_of_gdp(frame, US)[LISTED_COLUMN]
    check("as % of GDP", np.allclose(share, [200, 220, 200]), list(share))
    level = pd.DataFrame({DATE_COLUMN: when, LISTED_COLUMN: [200.0, 220, 220], GDP_COLUMN: [100.0, 100, 110]})
    level.attrs[latest.PROJECTION_ATTR] = {LISTED_COLUMN: when[0]}
    check("... on each day after its last figure, though it stands still there", np.allclose(measures.as_percent_of_gdp(level, US)[LISTED_COLUMN], [200, 220, 200]), list(measures.as_percent_of_gdp(level, US)[LISTED_COLUMN]))
    people = pd.Series([10.0, 10.0], index=pd.to_datetime(["2020-07-01", "2030-07-01"]))
    check("per person", np.allclose(measures.per_person(frame, US, people)[LISTED_COLUMN], [20, 22, 21]))

    print("-- the words")
    check("the legend: by place of listing for the eight, Ireland's multinationals, no bracket else",
          [listed_label(key) for key in ("us", "ch", "ie")] == ["Listed Companies' Value", "Listed Companies' Value (by place of listing)", "Listed Companies' Value (with multinationals seated there)"]
          and set(LISTED_BY_LISTING) == set(sources.WORLD_BANK_NATIONS_READ))
    ours, debt, trade = {LISTED_COLUMN}, {"Total Canadian Debt ($)"}, set(PAYMENTS_COLUMNS)
    check("the grey entry's words, alone and beside the others'",
          [projection_label(ours, alone=True), projection_label(ours), projection_label(ours | debt), projection_label(ours | trade, level=True), projection_label(set()), projection_label(ours | debt, alone=True), projection_label(ours | trade, alone=True)] == [
              "Projected; companies' value follows share prices", "Projected at the recent pace; companies' value follows share prices",
              "Projected; debt follows market debt; companies' value follows share prices",
              "Projected; credits and debits follow trade, or held level; companies' value follows share prices", "Projected at the recent pace",
              "Projected; debt follows market debt; companies' value follows share prices", "Projected; credits and debits follow trade; companies' value follows share prices"])
    title = plotting.US.title_for(yields_drawn=False, macro_keys_drawn=("gdp", "listed"), config=config_of("-u", "--gdp", "--listed"))
    both = plotting.US.title_for(yields_drawn=False, macro_keys_drawn=("debt_f", "interest_f", "listed"), config=config_of("-u", "--debt:f", "--interest:f", "--listed"))
    check("the title names it, beside a level's debt and interest too", title == "United States: TTM GDP & Listed Companies' Value" and "Listed Companies' Value" in both, (title, both))

    print("-- the option")
    check("spelled by a leading part of its name, at least --lis", all(config_of("-u", token).include_listed for token in ("--listed", "--lis")) and not config_of("-u", "--listed", "--no-listed").include_listed)
    payloads, flags = choices_from_config(config_of("--na:us", "--listed", "-r", "--top:300%"))
    line = command_line_tokens(payloads, flags)
    check("written back: its switch, its measure and its limit", "--listed" in line and "--relative" in line and any("300%" in token for token in line), line)
    greyed = {name: frontend.greyed_reason("listed", *choices_from_config(config_of(*tokens))) for name, tokens in (
        ("Iceland alone", ("--na:is", "--listed")), ("Iceland and Canada", ("--na:is,ca", "--listed")), ("own revenue", ("-u", "--listed", "--debt", "--own")))}
    check("greyed where Iceland is the only nation ticked, and under % of own revenue", "Iceland is the only nation ticked" in (greyed["Iceland alone"] or "") and not greyed["Iceland and Canada"] and "no government's" in (greyed["own revenue"] or ""), greyed)
    reasons = frontend.idle_control_reasons(choices_from_config(config_of("-u", "--listed"))[1])
    check("the measures, the limits, the segments, Daily values and the projections live with it alone", not {"relative", "per-capita", "constant", "top", "bottom", "regression", "daily", "projections"} & set(reasons), sorted(reasons))

    print("-- compared")
    compared = config_of("--na:us,ch,is", "--compare:listed", "--compare-r")
    solo = compare.solo_config(compared)
    check("its curve the only one on, under the comparison's own measure", solo.include_listed and not (solo.include_debt or solo.include_gdp or solo.include_interest or solo.include_yield) and compared.compare_measure == "listed")
    check("shares of the nations' total: it adds up", config_of("--na:us,ch", "--compare:listed", "--base-total").base_total)
    named = {nation.key: export._acknowledged([(listed_label(nation.key), export.MACRO_AXIS)], config.for_nation(nation.key), nation.key) for nation in TRUE_NATIONS if nation.key in held}
    check("a saved file names whose figures each nation's are", all(named.values()) and "the World Bank" in named["ch"] and "the OECD" in named["cdn"] and "Federal Reserve" in named["us"] and "Bank of Japan" in named["jp"] and "Eurostat" in named["eu"], {key: words for key, words in named.items() if not words})
    with_india = config_of("--na:us,in", "--compare:listed", "--base:in")
    last = held["in"].index[-1]
    rests, said = said_by(lambda: compare._rests_on(["in", "us"], with_india, "the shares end"))
    past, said_past = said_by(lambda: compare._rests_on(["in", "us"], replace(with_india, end=pd.Timestamp("2026-06-30")), "the shares end"))
    check("against India, or in a total with it, worked out from India's last figure on; with an End in the past, the log says it ends them",
          rests == last and not said and past is None and f"the shares end at {last:%Y-%m-%d}, India's last figure" in said_past, (rests, said_past.strip()))
    here = [(listed_label("us"), export.MACRO_AXIS)]
    past = replace(config, end=pd.Timestamp("2020-12-31"))
    check("... and that its last stretch is worked out, on a chart that has one", "worked out from each nation's share prices" in export._said_worked_out(here, config, "us") and not export._said_worked_out(here, past, "us"))


def main() -> int:
    check_oecd()
    check_other_sources()
    held = check_files()
    check_carried(held)
    check_drawing(held)
    print(f"\n{results.count(True)} of {len(results)} checks passed")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
