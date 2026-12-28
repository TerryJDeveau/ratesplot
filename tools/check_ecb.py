#!/usr/bin/env python3
"""Batch 54.33: how the ECB is asked: many series in one request, nothing a drawing does not need, and the daily job on a day it does not answer.

Offline, some seconds: the ECB's answers are ``tools/synthetic_sources.py``'s, its silences made here, each request counted.

* The joined key, and an answer of many series cut into each one's own: every series equal to itself asked alone.
* When a month's mortgage rates may be out: never after the day the ECB's calendar gives.
* A drawing: the yearly debt asks nothing; the mortgages nothing while no newer month can be out, then
  one request for every nation's, none again while it is kept.
* The bake: a request a flow; one not answered made again after the others, until a pass's time is spent, and
  the pass over within a wait of it; a refusal of the request itself not made again.
* The stand-ins: only values after the bake's last date; one unlike the bake refused; a rate on the days it changed.
* The job's second pass: the ECB's own answer first, then the stand-ins; failed only when both are.

Usage (from the project root)::

    python tools/check_ecb.py
"""

from __future__ import annotations

import sys
import time
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]

import pandas as pd  # noqa: E402
import requests  # noqa: E402

import rebake  # noqa: E402
import synthetic_sources  # noqa: E402
from ratesplot import bake, baked, de_data, ecb_stand_ins, euro_data, fx, http, rates  # noqa: E402
from ratesplot.config import ECB_HOST  # noqa: E402

passed = failed = 0
asked: Counter = Counter()  # flow -> requests to the ECB
silences: list[object] = []  # what the ECB's next requests do in place of answering: an exception, or a status

# The ECB's calendar, "Euro area bank interest rate statistics" (read 2026-12-22): the month told of, and the day it is out.
CALENDAR = {"2026-02": "2026-04-01", "2026-10": "2026-12-02", "2026-11": "2027-01-06", "2026-12": "2027-02-04", "2027-01": "2027-03-03",
            "2027-02": "2027-04-02"}


def check(label: str, condition: bool, detail: object = "") -> None:
    global passed, failed
    passed, failed = passed + bool(condition), failed + (not condition)
    print(f"  {'ok  ' if condition else 'FAIL'} {label}" + (f": {detail}" if not condition and detail != "" else ""))


def ecb_get(url: str, params: dict | None = None, **_named) -> requests.Response:
    """``DE_SESSION.get`` answering for the ECB alone."""
    parts = urlsplit(url)
    if parts.netloc != ECB_HOST:
        raise requests.ConnectionError(f"no other host is asked here: {parts.netloc}")
    asked[parts.path.split("/service/data/")[1].split("/")[0]] += 1
    response = requests.Response()
    response.url, response.status_code = url, 200
    silence = silences.pop(0) if silences else None
    if isinstance(silence, Exception):
        raise silence
    if isinstance(silence, int):
        response.status_code = silence
    response._content = synthetic_sources.ecb_together(url)
    response.encoding = "utf-8"
    return response


def silent() -> requests.ReadTimeout:
    return requests.ReadTimeout("made here: read timed out")


def check_joined() -> None:
    print("Many series in one request")
    for flow in ("MIR", "GFS", "EXR"):
        units = {key: unit for each, key, unit in bake.ecb_baked_series().values() if each == flow}
        keys, unit = list(units), units if flow == "EXR" else next(iter(units.values()))  # the exchange rates each in its own (14.3)
        asked.clear()
        found = de_data.ecb_download_together(flow, keys, unit)
        check(f"{flow}: {len(keys)} series, one request", asked[flow] == 1 and sorted(found) == sorted(keys), (dict(asked), len(found)))
        alone = {key: de_data.ecb_download(flow, key, units[key]) for key in keys}
        check(f"{flow}: each equal to itself asked alone", all(found[key].equals(alone[key]) for key in keys))
    try:
        de_data.ecb_download_together("EXR", keys, units | {keys[0]: units[keys[1]]})
        refused = False
    except ValueError:
        refused = True
    check("an exchange rate in another currency's unit refused", refused)
    check("a dimension's codes joined, each once", de_data.ecb_joined_key(["M.DE.F.EUR", "M.DK.F.DKK", "M.DE.I.EUR"]) == "M.DE+DK.F+I.DKK+EUR")
    try:
        de_data.ecb_joined_key(["M.DE", "M.DE.F"])
        refused = False
    except ValueError:
        refused = True
    check("keys of different lengths refused", refused)


def check_calendar() -> None:
    print("When a month may be out")
    for month, day in CALENDAR.items():
        before = pd.Timestamp(month) - pd.Timedelta(days=1)  # the bake's last date, the month before
        check(f"{month}, out {day}: asked for by then", de_data._newer_month_possible(before, pd.Timestamp(day)))
        check(f"{month}: not in its own month", not de_data._newer_month_possible(before, pd.Timestamp(month) + pd.offsets.MonthEnd(0)))


def check_drawing() -> None:
    print("A drawing")
    real = de_data._newer_month_possible
    try:
        for possible, expected in ((False, 0), (True, 1)):
            de_data._newer_month_possible = lambda _last, possible=possible: possible
            asked.clear()
            with http.drawing_downloads():
                drawn = [rates._de_mortgage(term) for term in rates.DE_MORTGAGE_SERIES]
                drawn += [rates._euro_mortgage(nation, term) for nation, bands in rates.EURO_MORTGAGE_SERIES.items() for term in bands]
            check(f"every nation's {len(drawn)} mortgage rates, a newer month {'perhaps' if possible else 'not yet'} out: {expected} request(s)",
                  sum(asked.values()) == expected and all(len(each) for each in drawn), dict(asked))
    finally:
        de_data._newer_month_possible = real
    asked.clear()
    debts = [de_data.ecb_history(*de_data.ECB_ANNUAL_DEBT)]
    debts += [de_data.ecb_history(*nation.ecb_annual_debt) for nation in euro_data.EUROSTAT_NATIONS.values() if nation.ecb_annual_debt is not None]
    check(f"the yearly debt of {len(debts)} nations: no request, each from before 2000",
          not asked and all(each.index[0].year < 2000 for each in debts), dict(asked))
    asked.clear()
    with http.drawing_downloads():
        histories = {currency: fx.units_per_usd_history(currency) for currency in fx.ECB_CURRENCIES}
    day = pd.Timestamp("2020-06-30")
    per_euro = {currency: baked.read_series(de_data.ECB_BAKED_SOURCE, f"EXR.D.{currency}.EUR.SP00.A")[day] for currency in (*histories, "USD")}
    check(f"the exchange rates of {', '.join(histories)} (14.3): one request for them and the dollar's, a day's the one over the other", dict(asked) == {"EXR": 1}
          and all(abs(drawn[day] - per_euro[currency] / per_euro["USD"]) < 1e-12 for currency, drawn in histories.items()), (dict(asked), {currency: drawn[day] for currency, drawn in histories.items()}))


class Clock:
    """The bake's ``time``: a pause, and a request that hangs, take no time here but are counted."""

    def __init__(self) -> None:
        self.now = 0.0

    def monotonic(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.now += seconds


def by_flow(*what: object, seconds: float = bake.ECB_BAKE_PASS_SECONDS) -> tuple[dict, dict, float]:
    """The bake's answers with the ECB's next requests met by ``what`` (None: answered), how often each flow was asked, and the seconds taken."""
    silences[:] = what
    asked.clear()
    bake.time = clock = Clock()
    real_get = http.DE_SESSION.get

    def get(url: str, params: dict | None = None, *, timeout: float = 0, **named) -> requests.Response:
        try:
            return real_get(url, params, **named)
        except requests.ReadTimeout:
            clock.now += timeout
            raise

    http.DE_SESSION.get = get
    try:
        with http.drawing_downloads():
            found = bake._ecb_by_flow(bake.ecb_baked_series(), seconds)
    finally:
        http.DE_SESSION.get, bake.time = real_get, time
        silences.clear()
    return found, dict(asked), clock.now


def lost_flows(found: dict) -> set[str]:
    return {code.split(".")[0] for code, each in found.items() if isinstance(each, Exception)}


def check_bake() -> None:
    print("The bake")
    http._download_cache = None  # the bake keeps no download: each is asked for
    every = len(bake.ecb_baked_series())
    found, made, _took = by_flow()
    check(f"{every} series in six requests, one a flow", made == {"EST": 1, "FM": 1, "EXR": 1, "MIR": 1, "GFS": 1, "EON": 1}, made)
    check("all had", len(found) == every and not lost_flows(found))
    found, made, took = by_flow(None, silent())
    check("one silence: the others asked, then that flow again, all had", made["FM"] == 2 and sum(made.values()) == 7 and not lost_flows(found), made)
    check("   a wait and a pause", took == bake.ECB_BAKE_TIMEOUT_SECONDS + bake.ECB_BAKE_PAUSE_SECONDS, took)
    found, made, _took = by_flow(*(silent() for _ in range(6)))
    check("six silences: all had in the end", sum(made.values()) == 12 and not lost_flows(found), made)
    for seconds in (bake.ECB_BAKE_PASS_SECONDS, bake.ECB_BAKE_SECOND_PASS_SECONDS):
        found, made, took = by_flow(*(silent() for _ in range(99)), seconds=seconds)
        check(f"silent throughout: every flow asked, all lost, over within a wait and a pause of {seconds} s",
              len(made) == 6 and len(lost_flows(found)) == 6 and seconds <= took <= seconds + bake.ECB_BAKE_TIMEOUT_SECONDS + bake.ECB_BAKE_PAUSE_SECONDS,
              (made, took))
    found, made, _took = by_flow(404)
    check("a refusal: not asked again, the other flows asked", made["EST"] == 1 and sum(made.values()) == 6 and lost_flows(found) == {"EST"}, made)


def raised(function, *arguments) -> bool:
    try:
        function(*arguments)
    except ValueError:
        return True
    return False


def check_stand_ins() -> None:
    print("The stand-ins")
    held = pd.Series(range(1, 41), index=pd.date_range("2023-07-31", periods=40, freq="ME"), dtype=float)
    copy = pd.concat([held, pd.Series([50.0], index=[pd.Timestamp("2026-11-30")])])
    check("a value after the bake's last added", ecb_stand_ins._extended("X", held, copy).equals(copy))
    revised = copy.copy()
    revised.iloc[39] = 40.02
    check("the last month revised with the next: the next taken, the bake's kept", ecb_stand_ins._extended("X", held, revised).equals(copy))
    check("a copy behind the bake: the bake", ecb_stand_ins._extended("X", held, held.iloc[:-2]).equals(held))
    check("a copy unlike the bake refused", raised(ecb_stand_ins._extended, "X", held, copy * 1000))
    check("a copy with nothing in common refused", raised(ecb_stand_ins._extended, "X", held, copy.iloc[-1:]))
    changes = pd.Series([2.0, 2.4], index=pd.to_datetime(["2026-06-17", "2026-09-16"]))
    days = pd.date_range("2026-08-01", "2026-12-24")
    daily = pd.Series([2.0 if day < pd.Timestamp("2026-09-16") else 2.4 if day < pd.Timestamp("2026-12-23") else 2.9 for day in days], index=days)
    extended = ecb_stand_ins._changes_extended("X", changes, daily)
    check("a daily rate: the day it changed added", extended.to_dict() == {**changes.to_dict(), pd.Timestamp("2026-12-23"): 2.9}, extended.to_dict())
    none = ecb_stand_ins.stand_ins(["EXR.D.PLN.EUR.SP00.A"])["EXR.D.PLN.EUR.SP00.A"]
    check("an exchange rate: no copy known, said, so that its series keeps its bake (14.3)", isinstance(none, ValueError) and "no copy of EXR.D.PLN.EUR.SP00.A is known" in str(none), none)
    check("a daily rate unlike the bake refused", raised(ecb_stand_ins._changes_extended, "X", changes, daily + 0.1))


def check_second_pass() -> None:
    print("The job's second pass")
    source = de_data.ECB_BAKED_SOURCE
    codes = list(bake.ecb_baked_series())
    first = [("ECB", bake.SeriesBake(source, code, baked.data_file(source, code), error="made here" if code[:3] in ("MIR", "GFS") else None)) for code in codes]
    missing = [code for code in codes if code[:3] in ("MIR", "GFS")]
    real_bake, real_copies = rebake.bake_ecb_history, bake.stand_ins
    written: list[str] = []
    real_write = baked.write_series
    baked.write_series = lambda path, _series, _comment: written.append(path.name)  # nothing written over the bake
    bake.time = Clock()  # its pauses take no time here
    bake.ECB_BAKE_SECOND_PASS_SECONDS = 60  # six pauses' worth: the silences themselves are not timed here
    try:
        bake.stand_ins = lambda wanted: {code: (baked.read_series(source, code), "a copy") if code[:3] == "MIR" else ValueError("none") for code in wanted}
        for silence, expected in (([], {"had": 64, "copied": 0, "failed": 0}), ([silent() for _ in range(99)], {"had": 0, "copied": 50, "failed": 14})):
            silences[:] = silence
            written.clear()
            with http.drawing_downloads():
                results, line = rebake.ecb_second_pass(first)
            again = [result for _name, result in results if result.code in missing]
            found = {"had": sum(result.error is None and result.stand_in is None for result in again),
                     "copied": sum(result.stand_in is not None for result in again), "failed": sum(result.error is not None for result in again)}
            check(f"{'the ECB silent' if silence else 'the ECB answering'}: {expected}", found == expected and len(results) == len(codes), found)
            check("   the report says so", line is not None and "64 series" in line, line)
        check("nothing failed: nothing asked", rebake.ecb_second_pass([each for each in first if each[1].error is None])[1] is None)
    finally:
        rebake.bake_ecb_history, bake.stand_ins, baked.write_series, bake.time = real_bake, real_copies, real_write, time
        silences.clear()


def main() -> int:
    http.DE_SESSION.get = ecb_get
    http.enable_download_cache()
    http._copies_folder = None  # no last good copy: this machine's own answers are not these checks'
    check_joined()
    check_calendar()
    check_drawing()
    check_bake()
    check_stand_ins()
    check_second_pass()
    print(f"\n{passed} of {passed + failed} checks passed")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
