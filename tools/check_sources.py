#!/usr/bin/env python3
"""Check every live source the program reads: does it answer, in the form the program expects, and how fresh is it?

Each check runs the program's own fetch code, not a copy of it, so a source
that has changed its form fails here as it would in a chart, with the same
warning. For each source the newest date it has and its age in days are
printed, and the source is marked:

* OK      it answered and the program read it;
* STALE   it answered, but its newest value is older than that source
          normally is (it may have stopped updating); does not fail the run;
* WARN    the program printed a ``Warning:`` (it fell back to another source
          or left something out); fails the run;
* FAIL    the fetch raised; fails the run.

Two checks are of a different kind:

* CNBC's quote feed is unofficial and undocumented. Every symbol must still
  give a yield, a time and the day's change in the form
  ``latest.intraday_yields_after`` reads; if not, fix that function (the
  symbols and fields are in the us-cdn-rates-plot skill, section 3).
* ``uk_joins`` measures where the UK's baked history meets its live series
  (the 10- and 20-year yields, debt in 1975, GDP 1955-1994), for the
  judgement calls of batch 3; a note, never a failure. ``de_joins`` does the
  same for Germany (batch 4), and ``de_fred`` tries the FRED German series
  the laptop could not fetch on 2026-10-06 (a note: which answer, and from
  when). ``policy_joins`` measures what the policy curves' joins rest on
  (batch 9.1); a WARN if Canada's weekly Bank Rate less a quarter point no
  longer equals its daily overnight target, which the target before 2001
  is taken from.
* The Census publishes each fiscal year of state and local government
  finances about a year and a half after it ends. When a year newer than the
  one baked into ``us_archive_data`` is listed, the line says so: the daily
  job (``tools/rebake.py``, plan item 23.3) then bakes it and opens a pull
  request; by hand, ``python tools/bake_archives.py --only us``, check the
  charts, commit.

Usage (from the project root)::

    python tools/check_sources.py              # every source (a minute or two; the StatCan tables are large)
    python tools/check_sources.py --only cnbc,census
    python tools/check_sources.py --list

Exit code 1 if any source is WARN or FAIL.
"""

from __future__ import annotations

import argparse
import contextlib
import io
import sys
import traceback
from dataclasses import dataclass, replace
from functools import partial
from pathlib import Path
from typing import Callable

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ratesplot import alberta_data, announced, au_data, bake, banxico_data, baked, bcb_data, bis_data, br_data, cdn_data, ce_data, ch_data, cli, cn_data, commodities, companies, companies_abroad, companies_sources, de_archive_data, de_data, dk_data, equities, euro_data, fx, http, imf_data, in_data, is_data, jp_data, listed, listed_sources, kr_data, latest, market_value, metal_quotes, metals, mx_data, no_data, nz_data, payments, plotting, prices, qpsd_data, rates, revenue, revenue_sources, se_data, snb_data, tesouro_data, uk_archive_data, uk_curves, uk_data, us_data, za_data  # noqa: E402
from ratesplot.cli import parse_args  # noqa: E402
from ratesplot.config import (  # noqa: E402
    COMMODITY_NAMES,
    COMMODITY_UNITS,
    METAL_CODES,
    GENERAL_LEVEL,
    CDN_DEBT_COLUMN,
    CDN_MARKET_DEBT_COLUMN,
    CDN_INTEREST_COLUMN,
    DEFAULT_DEBT_AGGREGATES,
    DEFAULT_TRACKER_MARGIN,
    GDP_COLUMN,
    MARKET_TIMEZONE,
    QUOTE_SYMBOLS,
    REAL_YIELD_TERMS,
    STATCAN_CDN_MONTHLY_TRADE_VECTORS,
    STATCAN_CDN_PAYMENTS_TABLE,
    STATCAN_CDN_PAYMENTS_VECTORS,
    UK_DEBT_COLUMN,
    UK_INTEREST_COLUMN,
    UK_NET_DEBT_COLUMN,
    DE_DEBT_COLUMN,
    DE_INTEREST_COLUMN,
    AU,
    JP,
    CN,
    IN,
    MX,
    KR,
    ZA,
    BR,
    CH,
    NZ,
    IS,
    YIELD_COLUMNS,
    YIELD_TERMS,
    PlotConfig,
    component_column,
    nation_by_key,
)
from ratesplot.frames import at_quarter_end  # noqa: E402
from ratesplot.http import fetch_fred_csv  # noqa: E402
from ratesplot.us_archive_data import EMBEDDED_US_DEBT_BY_LEVEL  # noqa: E402

TODAY = pd.Timestamp.now(tz=MARKET_TIMEZONE).tz_localize(None).normalize()
# How far back the daily sources are asked for: enough to hold a few business days.
RECENT = TODAY - pd.Timedelta(days=21)

# Usual age limits (days since the date the newest value describes).
DAILY = 7  # business days, a long weekend, a day's publication lag
# Valet's prime rate: a Wednesday's value comes the next day (2026-10-21's
# between 14:34 and 16:32 UTC on the 22nd, a day after the posted mortgage
# rates; measured 2026-10-28), so it is eight days old on a Thursday morning,
# nine if that Thursday is a holiday.
WEEKLY_NEXT_DAY = 9
QUOTES = 4  # Friday's last quotes on the Tuesday after a long weekend
# BPstat's daily yields (9.13): a week's days posted together, the week to a Friday on the Monday after (measured
# 2026-11-16 and 23, 17:00 UTC), so its last day is ten days old the Monday before the next posting, twelve after a
# holiday.
BPSTAT_WEEKLY = 12
# Each nation's daily 10-year (``euro_data.EuroNation.daily_yields``): how far its monthly averages may stand from the
# OECD's monthly 10-year on FRED before a warning (measured 2026-11-23 and 24): Portugal's equal to 0.006 in 399 of 400
# months; France's (Webstat's, 9.14) interpolated at ten years between two OATs, the OECD's a benchmark bond, up to 0.12
# apart (2017-11) from 2008 to 2023, within 0.005 from 2025; Spain's (the Banco de España's, 9.25) equal to 0.0006 in all
# 421 months (measured 2026-12-02); Sweden's (the Riksbank's, 14.3) 0.02 apart on average and 0.25 at most (1994-07), 28 of 479
# months over 0.05 (measured 2026-12-26). Hungary's (the ÁKK's, 14.3) and Romania's (its central bank's fixing, against Eurostat's months, the OECD
# having none) are set from the survey of 2026-12-27, within 0.016 and 1.08 (2025-03) of Eurostat's: ⚠ not yet measured by this check.
DAILY_AGAINST_OECD = {"pt": 0.02, "fr": 0.15, "es": 0.02, "se": 0.3, "hu": 0.1, "ro": 1.2}
# A quarter's figures come out one to three months after it ends and stay the
# newest until the next quarter's do: up to about half a year.
QUARTERLY = 200
# The policy announcements (batch 32): eight a year from each bank, at most
# eight weeks apart (Canada's of 2026-09-02 and 2026-10-28).
ANNOUNCED = 70
# Since this Wednesday Canada's prime rate has stood 2.20 above the target on
# every one (measured 2026-10-28; rates.CDN_PRIME_ABOVE_TARGET).
PRIME_ABOVE_FROM = pd.Timestamp("2020-03-11")
# The spread cross-checks fail when more than this share of days disagree.
_SPREAD_MISMATCH_LIMIT = 0.001
# The Bank of England's monthly quoted mortgage rates, dated here by the
# month's first day: a month is published early in the month after next.
MONTHLY = 100
# Alberta's gas (56.10): a month, by its first day, out on the 15th of the second month after it and the newest until the next one's 15th: 107 days, and a
# weekend.
ALBERTA_GAS = 112
# The consumer prices (batch 13.1), each month's rise dated by its first day:
# a month's figures come two or three weeks after it ends (measured
# 2026-11-03), so the newest is about 50 days old when it comes and 80 when
# the next does; more for the U.S. until its November figures (about
# 2026-12-10), since without an index for 2025-10 it has no rise for 2026-10.
PRICES = 105
# The Reserve Bank of Australia's table F2 (batch 14.3): updated about once a week (2026-11-27's to 2026-11-25), so
# its last day is up to about nine days old, eleven after a holiday.
RBA_WEEKLY = 12
# The ABS's estimated resident population: a quarter's comes out about five and a half months after it ends (2026-Q1
# in September), and stays the newest for another quarter: up to about nine months.
ABS_POPULATION = 290
# The BIS's credit to general government (batch 54.37): a quarter's comes out about five months after it ends (2026-Q2 on
# 2026-12-07), and stays the newest until the next quarter's: up to about eight and a half months.
BIS_CREDIT = 260
# The BIS's daily policy rate of South Korea (decision 260): its file of 2026-12-22 ended on 2026-12-07, Norway's on 12-16,
# so each nation's days come in their own time.
BIS_KOREA = 60
# India's policy rate (decision 264): the Reserve Bank of India's weeks after the BIS's days, read by the daily bake the day
# after a Friday's supplement, each a week old by then.
RBI_WEEKLY = 21
# The Reserve Bank's other figures, as the bake holds them: the Handbook's months, to June or July, until the next edition a
# year later; its fiscal years, the newest 16 months old when an edition comes out; the housing loans' months, two months late.
RBI_HANDBOOK_MONTHS, RBI_HANDBOOK_YEARS, RBI_MONTHLY = 470, 900, 110
# China's (decisions 271 and 272), as the daily bake holds them: its yields, whose longest holiday between two days was 11 days;
# local governments' debt, a quarter's out up to six weeks after it ends; the official debt, its central part the World Bank's,
# some seven and a half months after; the interest on special debt, a year's out in the July after. The interest whole waits
# for a year of the statistical yearbook, typed by hand each autumn: past ``ANNUAL`` its new table is to be typed
# (``cn_data.BUDGET_INTEREST_TYPED``).
MOFCN_YIELDS, MOFCN_LOCAL_DEBT, CN_OFFICIAL_DEBT, MOFCN_SPECIAL_INTEREST = 16, 150, 340, 600
# Mexico's (batch 14.3): Banco de México's mean mortgage rate, dated by its month's first day, out some two months after that
# month begins; its federal interest, dated by the month's end, about a month after; the World Bank's debts, some eight months
# after a quarter; the states' and municipalities' interest, the IMF's, a year's nearly two years after.
MX_MORTGAGES, MX_INTEREST, MX_DEBTS, MX_STATES_INTEREST = 130, 100, 340, 1100
# The IMF's yearly government finance statistics of South Korea: 2024's were the newest at the end of 2026.
IMF_YEARLY = 1100
# The IMF's quarters of Brazil's debt and interest (batch 14.3): 2026-Q2's were the newest on 2026-12-25, 178 days old, and stay so
# until the next quarter's; its months of the federal interest the same day 2026-08's.
IMF_BRAZIL = 300
# The Swiss National Bank's (batch 14.3), as the daily job bakes them: its yields a month at a time, on the month's first working
# day; its mortgage rates, a month dated by its first day, out on the first working day two months after it ends.
SNB_YIELDS, SNB_MORTGAGES = 45, 105
# The IMF's monthly rates of South Africa and New Zealand (batch 14.3), each month dated by its first day: 2026-10's and 2026-11's were the newest on 2026-12-24 and 26.
IMF_RATES = 130
# The National Treasury's months of South Africa's interest, added by hand from its statements (2026-08's the last on 2026-12-25):
# past this, a later statement is to be found and added (``tools/add_south_african_interest.py``).
ZA_STATEMENTS = 250
# BEA's annual state and local interest: a calendar year is published the
# following autumn and stays the newest for another year.
ANNUAL = 700


@dataclass(frozen=True)
class Check:
    name: str
    what: str
    max_age_days: int | None  # None: no age limit (the result is a note, not a date)
    run: Callable[[PlotConfig], tuple[pd.Timestamp | None, str]]  # newest date, and a note


def _last(series: pd.Series | pd.DataFrame | None) -> pd.Timestamp | None:
    """The newest date with a value; for a frame, the oldest of its columns' newest dates (the stalest column)."""
    if series is None or series.empty:
        return None
    if isinstance(series, pd.DataFrame):
        lasts = [series[column].last_valid_index() for column in series.columns]
        if any(last is None for last in lasts):
            return None
        return min(pd.Timestamp(last) for last in lasts)
    last = series.last_valid_index()
    return None if last is None else pd.Timestamp(last)


def _fred(series_id: str, *, quarterly: bool) -> Callable[[PlotConfig], tuple[pd.Timestamp | None, str]]:
    def run(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
        # As the program reads it (batch 19.2): its bake and recent part, a WARN if FRED fails.
        frame = us_data.fred_series(series_id, revised=True).set_index("DATE")[series_id]
        last = _last(frame)
        if last is None:
            return None, "no values"
        # FRED dates a period by its first day; the age runs from its last.
        return (at_quarter_end(last) if quarterly else last + pd.offsets.YearEnd(0)), f"FRED dates it {last:%Y-%m-%d}"

    return run


def _fred_month(series_id: str) -> Callable[[PlotConfig], tuple[pd.Timestamp | None, str]]:
    """One monthly FRED series of month ends (batch 54.55), as the program reads it: its age runs from the month's last day."""

    def run(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
        last = _last(us_data.fred_series(series_id, revised=True).set_index("DATE")[series_id])
        return (None, "no values") if last is None else (last + pd.offsets.MonthEnd(0), f"FRED dates it {last:%Y-%m-%d}")

    return run


def _market_value_joins(config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    """The BIS's face value over the debt each of the thirteen charts draws, at the last quarter both have (within 0.03 % at 2026-Q2 but where said); the UK's quarters whose market value only repeats the face value, and those of the others that do (batch 54.55): a note, not a pass or fail."""
    notes = []
    for key, (face_code, market_code) in market_value.BIS_FACE_AND_MARKET.items():
        face, market = (us_data.fred_quarter_ends(code, 1e9) for code in (face_code, market_code))
        same = [day for day in market.index.intersection(face.index) if abs(market[day] / face[day] - 1.0) <= 2e-5]
        if len(same) > 1:
            notes.append(f"{key}: the market value is the face value in {len(same)} quarters, {same[0]:%Y-%m} to {same[-1]:%Y-%m}")
        if key == "uk":
            own = uk_data.fetch_uk_debt(config)
        elif key == "de":
            own = de_data.fetch_de_debt(config)
        elif key in euro_data.EUROSTAT_NATIONS:
            own = euro_data.fetch_debt(euro_data.EUROSTAT_NATIONS[key], config)
        else:
            continue
        line = own.iloc[:, 0].dropna()
        both = face.index.intersection(line.index)
        notes.append(f"{key}: the BIS's face value over the chart's {face[both[-1]] / line[both[-1]]:.5f} at {both[-1]:%Y-%m}, largest gap from 2000 "
                     f"{(face[both] / line[both] - 1).loc['2000':].abs().max():.2%}")
    return None, "; ".join(notes)


# The terms outside the default five (--yields:LIST): the U.S.' (with the
# 3-year since batch 13.6), and Canada's (batch 9.3), of which CNBC quotes all but the 7-year.
# The real yields (batch 13.3), which it quotes none of, have checks of their own.
REAL_COLUMNS = tuple(YIELD_TERMS[term] for term in REAL_YIELD_TERMS)
EXTRA_US_COLUMNS = tuple(column for column in us_data.US_YIELD_SERIES if column not in YIELD_COLUMNS and column not in REAL_COLUMNS)
EXTRA_CDN_COLUMNS = tuple(column for column in cdn_data.CDN_YIELD_COLUMNS if column not in YIELD_COLUMNS and column not in REAL_COLUMNS)
EXTRA_CDN_QUOTED = tuple(column for column in EXTRA_CDN_COLUMNS if column in QUOTE_SYMBOLS["cdn"])


def _all_yields(frame: pd.DataFrame, columns: tuple[str, ...] = YIELD_COLUMNS) -> pd.DataFrame:
    """``frame`` if it has every yield column; raises otherwise (a tenor lost is a curve missing from the chart)."""
    missing = [column for column in columns if column not in frame.columns]
    if missing:
        raise ValueError(f"no {', '.join(missing)} column")
    return frame[list(columns)]


def _cdn_yields(config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    return _last(_all_yields(cdn_data.fetch_cdn_yields(config))), ""


def _cdn_extra_yields(config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    every = replace(config, yield_terms=tuple(term for term, column in YIELD_TERMS.items() if column in EXTRA_CDN_COLUMNS))
    frame = _all_yields(cdn_data.fetch_cdn_yields(every), EXTRA_CDN_COLUMNS)
    return _last(frame), ", ".join(f"{column} {frame[column].dropna().iloc[-1]:.2f}" for column in EXTRA_CDN_COLUMNS)


def _cdn_column(fetch: Callable[[PlotConfig], pd.DataFrame | None], column: str) -> Callable[[PlotConfig], tuple[pd.Timestamp | None, str]]:
    def run(config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
        frame = fetch(config)
        return _last(None if frame is None else frame[column]), ""

    return run


def _cdn_levels(config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    frame = cdn_data.fetch_cdn_components(config)
    return _last(frame), f"columns: {len(frame.columns) if frame is not None else 0}"


def _cdn_population(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    # A quarter's population is its first day's estimate, dated then.
    return _last(cdn_data.fetch_cdn_population()), "dated by the quarter's first day, as estimated"


def _market_debt(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    market = latest.cdn_market_debt(TODAY - pd.Timedelta(days=400))
    return _last(market), f"C${market.iloc[-1] / 1e12:.3f} trillion, from {market.index[0]:%Y-%m-%d}"


def _fx_after_fred(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    """Batch 51.1: each currency's newest day from Valet's daily rates after FRED's last (``fx._valet_after``), FRED's last beside it; the stalest of the five."""
    lasts, notes = [], []
    for currency in fx.VALET_FX_COLUMNS:
        fred_last = fx._fred_last(currency)
        newer = fx._valet_after(currency, fred_last)
        newest = newer.index[-1] if not newer.empty else fred_last
        lasts.append(newest)
        notes.append(f"{currency} FRED to {fred_last:%Y-%m-%d}, Valet to {newest:%Y-%m-%d}")
    return min(lasts), "; ".join(notes)


def _ons_sooner(cdids: tuple[str, ...]) -> Callable[[PlotConfig], tuple[pd.Timestamp | None, str]]:
    """Batch 43.3: an ONS series in the dataset that publishes it sooner (``uk_data.ONS_SOONER``), its newest quarter, and how many quarters it shares with the main dataset differ (none until a revision there)."""

    def run(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
        notes, lasts = [], []
        for cdid in cdids:
            sooner = uk_data.parse_ons_series(uk_data.uk_get(uk_data.ONS_TIMESERIES_URL.format(path=uk_data.ONS_SOONER[cdid])).json(), cdid, "quarters")
            main = uk_data.ons_download(cdid, "quarters")
            both = pd.concat([main.rename("main"), sooner.rename("sooner")], axis=1).dropna()
            lasts.append(sooner.index[-1])
            notes.append(f"{cdid} to {sooner.index[-1]:%Y-%m-%d} (main {main.index[-1]:%Y-%m-%d}), {int((both['main'] != both['sooner']).sum())} of {len(both)} shared quarters differ")
        return min(lasts), "; ".join(notes)

    return run


def _fred_monthly_trade(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    """Batch 43.3: FRED's monthly trade (``payments.US_MONTHLY_TRADE_SERIES``), its newest month, and how far its quarters' sums stand from the quarterly series they extend."""
    notes, lasts = [], []
    for monthly_id, quarterly_id in zip(payments.US_MONTHLY_TRADE_SERIES, payments.US_PAYMENTS_SERIES["trade"]):
        months = fetch_fred_csv(monthly_id).set_index("DATE")[monthly_id].dropna()
        quarters = fetch_fred_csv(quarterly_id).set_index("DATE")[quarterly_id].dropna()
        whole = months.resample("QS").agg(["sum", "count"])
        gap = (whole.loc[whole["count"] == 3, "sum"] - quarters).dropna().abs()
        lasts.append(months.index[-1])
        notes.append(f"{monthly_id} to {months.index[-1]:%Y-%m} ({quarterly_id} to {quarters.index[-1]:%Y-%m-%d}), quarters' sums within {gap.max():.0f} million of it over {len(gap)}")
    return min(lasts), "; ".join(notes)


def _statcan_monthly_trade(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    """Batch 43.3c: Canada's monthly trade (``config.STATCAN_CDN_MONTHLY_TRADE_VECTORS``), its newest month, and how far its quarters' sums of goods and services stand from the quarterly "Goods and services" they extend."""
    vectors = [vector for pair in STATCAN_CDN_MONTHLY_TRADE_VECTORS for vector in pair]
    months = cdn_data.statcan_wds_range_of(vectors, pd.Timestamp("2007-01-01"), 6, "Canada's monthly trade", "Statistics Canada's monthly trade")
    quarterly = cdn_data.statcan_table(STATCAN_CDN_PAYMENTS_TABLE)
    notes, lasts = [], []
    for side, (goods, services), quarterly_id in zip(("exports", "imports"), STATCAN_CDN_MONTHLY_TRADE_VECTORS, STATCAN_CDN_PAYMENTS_VECTORS["trade"]):
        both = (months[goods] + months[services]).dropna()
        quarters = quarterly[quarterly_id].dropna()
        whole = both.resample("QS").agg(["sum", "count"])
        gap = ((whole.loc[whole["count"] == 3, "sum"] - quarters) / quarters).dropna().abs() * 100
        lasts.append(both.index[-1])
        notes.append(f"{side} to {both.index[-1]:%Y-%m} ({quarterly_id} to {quarters.index[-1]:%Y-%m-%d}), quarters' sums within {gap.max():.2f} % of it over {len(gap)}")
    return min(lasts), "; ".join(notes)


def _statcan_stand_ins(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    """Batch 49: each stand-in for a Statistics Canada vector (``cdn_data.STATCAN_STAND_INS``) against the vector as the program reads it.

    Taken because each equalled the bake wherever both had a value (2026-11-18;
    the IMF's interest 2026-11-19, but for the last quarter, which Statistics
    Canada had revised since); a stand-in that no longer does is a failure
    here, before a day it is drawn. A stand-in's latest periods that may not
    yet hold Statistics Canada's revisions (``StandIn.behind_revisions``) are
    reported, not held to it.
    """
    table_of = {vector: table for table, read in cdn_data.STATCAN_SERIES_READ.items() for vector in read.vectors}
    notes = []
    for vector, stand_in in cdn_data.STATCAN_STAND_INS.items():
        own = cdn_data.statcan_table(table_of[vector])[vector].dropna()
        theirs = stand_in.fetch(pd.Timestamp("1900-01-01")).dropna()
        both = pd.concat([own.rename("own"), theirs.rename("theirs")], axis=1).dropna()
        differs = (both["theirs"] - both["own"]).abs() > 1e-9 * both["own"].abs()
        held = len(both) - stand_in.behind_revisions
        apart = differs.iloc[:held].sum()
        if held <= 0 or apart:
            raise ValueError(f"{stand_in.name} differs from {vector} in {apart} of {max(held, 0)} periods")
        note = f"{stand_in.series} ({vector}): {stand_in.name} equal in {held} periods to {both.index[held - 1]:%Y-%m}"
        if stand_in.behind_revisions:
            recent = both.iloc[held:]
            gap = ((recent["theirs"] - recent["own"]) / recent["own"]).abs().max() * 100
            note += f", {differs.iloc[held:].sum()} of its last {len(recent)} apart (at most {gap:.2f} %)"
        notes.append(f"{note}, its last {theirs.index[-1]:%Y-%m}, Statistics Canada's {own.index[-1]:%Y-%m}")
    return None, "; ".join(notes)


def _us_yields(config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    return _last(_all_yields(us_data.fetch_us_yields(config).set_index("DATE"))), ""


def _us_extra_yields(config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    every = replace(config, yield_terms=tuple(term for term, column in YIELD_TERMS.items() if column in us_data.US_YIELD_SERIES and column not in REAL_COLUMNS))
    return _last(_all_yields(us_data.fetch_us_yields(every).set_index("DATE"), EXTRA_US_COLUMNS)), ""


def _real_yields(fetch: Callable[[PlotConfig], pd.DataFrame], terms: tuple[str, ...]) -> Callable[[PlotConfig], tuple[pd.Timestamp | None, str]]:
    """One nation's real yields (batch 13.3), through its own fetcher; the note gives each one's newest value."""

    def run(config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
        frame = fetch(replace(config, yield_terms=terms))
        frame = frame.set_index("DATE") if "DATE" in frame.columns else frame
        columns = tuple(YIELD_TERMS[term] for term in terms)
        return _last(_all_yields(frame, columns)), ", ".join(f"{column} {frame[column].dropna().iloc[-1]:.2f}" for column in columns)

    return run


def _treasury_yields(config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    columns = tuple(column for column in us_data.US_YIELD_SERIES if column not in REAL_COLUMNS)
    return _last(_all_yields(latest.treasury_yields_after(RECENT, config, columns).set_index("DATE"), columns)), ""


def _treasury_real_yields(config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    return _last(_all_yields(latest.treasury_yields_after(RECENT, config, REAL_COLUMNS).set_index("DATE"), REAL_COLUMNS)), ""


def _debt_to_penny(config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    debt = latest.treasury_debt_from(RECENT, config)
    return _last(debt), f"US${debt.iloc[-1] / 1e12:.3f} trillion" if len(debt) else ""


def _quotes(country: str, columns: tuple[str, ...] | None = None) -> Callable[[PlotConfig], tuple[pd.Timestamp | None, str]]:
    def run(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
        quotes = latest.fetch_quotes(country, columns)
        low, high = latest._PLAUSIBLE_YIELD  # the program's own rules for a usable quote
        problems, newest = [], None
        for column, quote in quotes.items():
            try:
                value = latest._percent(quote["last"])
                when = pd.Timestamp(quote["last_time"]).tz_convert(MARKET_TIMEZONE)
                latest._day_change(quote)
                if not low <= value <= high:
                    raise ValueError(f"{value} is not a plausible yield")
            except (TypeError, KeyError, ValueError) as exc:
                problems.append(f"{column}: {exc!r}")
                continue
            newest = when if newest is None else max(newest, when)
        if problems:
            raise ValueError("unusable quotes: " + "; ".join(problems))
        return (None if newest is None else newest.tz_localize(None)), f"all {len(quotes)} symbols read; newest {newest:%Y-%m-%d %H:%M %Z}"

    return run


def _rate(fetch: Callable[[], rates.RateCurve | None]) -> Callable[[PlotConfig], tuple[pd.Timestamp | None, str]]:
    """A curve of ``ratesplot.rates``, through its own fetcher; its label is the note (it names a join)."""

    def run(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
        curve = fetch()
        if curve is None:
            return None, "not fetched"
        return _last(curve.values), f"{curve.label}, from {curve.first:%Y-%m-%d}"

    return run


def _policy_joins(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    """What the policy curves' joins rest on (batch 9.1), measured: a note, and a Warning if Canada's no longer holds.

    Canada's target before 2001 is the weekly Bank Rate less a quarter point
    (``rates.CDN_TARGET_FROM``), checked here on every Wednesday the daily
    target has; Canada's prime rate 2.20 above the target, on which a change
    of the target is carried to it (batch 32.5); the U.S. range's width;
    EONIA less €STR while both were published (the German market rate's step
    at the join).
    """
    notes = []
    weekly, daily = rates._valet(rates.CDN_WEEKLY_BANK_RATE_SERIES), rates._valet(rates.CDN_TARGET_SERIES)
    both = pd.concat([weekly - rates.CDN_BANK_RATE_ABOVE_TARGET, daily], axis=1, join="inner").dropna()
    differ = (both.iloc[:, 0] - both.iloc[:, 1]).abs() > 1e-9
    notes.append(f"Canada: the weekly Bank Rate less {rates.CDN_BANK_RATE_ABOVE_TARGET} equals the daily target on "
                 f"{int((~differ).sum()):,} of {len(both):,} Wednesdays from {both.index[0]:%Y-%m-%d}")
    if differ.any():
        print(f"  Warning: the weekly Bank Rate less {rates.CDN_BANK_RATE_ABOVE_TARGET} differs from the daily target on "
              f"{int(differ.sum())} Wednesdays, the first {both.index[differ.to_numpy()][0]:%Y-%m-%d}; "
              f"the Canadian target before {daily.index[0]:%Y-%m-%d} is drawn from it (rates.CDN_TARGET_FROM)")
    # Batch 32.5: the prime rate carries the target's change while it stands
    # this far above it on its last Wednesday (rates.with_followed).
    prime = rates._valet(rates.CDN_MORTGAGE_SERIES["prime"])
    in_force = daily.reindex(daily.index.union(prime.index)).ffill().reindex(prime.index).dropna()
    above = (prime.loc[in_force.index] - in_force).round(4)
    since = above.loc[above.index >= PRIME_ABOVE_FROM]
    held = (since - rates.CDN_PRIME_ABOVE_TARGET).abs() < 1e-9
    notes.append(f"Canada: the prime rate stands {rates.CDN_PRIME_ABOVE_TARGET:.2f} above the target on {int(held.sum()):,} "
                 f"of {len(since):,} Wednesdays from {PRIME_ABOVE_FROM:%Y-%m-%d}, {above.iloc[-1]:.2f} on "
                 f"{above.index[-1]:%Y-%m-%d}")
    if not held.iloc[-1]:
        print(f"  Warning: the prime rate stands {above.iloc[-1]:.2f} above the target on {above.index[-1]:%Y-%m-%d}, not "
              f"{rates.CDN_PRIME_ABOVE_TARGET:.2f}; a change of the target is not carried to it (rates.CDN_PRIME_ABOVE_TARGET)")
    low, high = (rates._fred(code) for code in rates.US_TARGET_RANGE_SERIES)
    widths = (high - low).dropna().round(4).value_counts()
    notes.append("U.S. target range: " + ", ".join(f"{width:g} points wide on {count:,} days" for width, count in widths.items()))
    # As the program reads them (batch 19.2): their bake and recent part.
    eonia = rates._clean(de_data.ecb_series(*rates.DE_EONIA, revised=False))
    estr = rates._clean(de_data.ecb_series(*rates.DE_ESTR, revised=False))
    gaps = (eonia - estr).dropna().round(4).value_counts()
    notes.append("EONIA less €STR: " + ", ".join(f"{gap:+g} on {count:,} days" for gap, count in gaps.items()))
    return None, "; ".join(notes)


def _announced(fetch: Callable[[], announced.Releases], target: Callable[[], rates.RateCurve | None], series: str) -> Callable[[PlotConfig], tuple[pd.Timestamp | None, str]]:
    """A bank's announcements (batch 32) through the program's own reader, joined to its series as a chart would join them.

    The newest announcement read is the date; every one the feed holds is
    compared with the series where it has the day (a ``Warning:`` if they
    differ), and a release about the rate that cannot be read is a warning.
    """

    def run(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
        found = fetch()
        curve = target()
        if curve is None:
            return None, "its series not fetched"
        announced.joined(curve.values, found, series, TODAY)  # its warnings are the check
        if not found.found:
            return None, f"none read, {len(found.unread)} about the rate not readable"
        last = max(found.found, key=lambda announcement: announcement.announced)
        return last.announced, (f"{len(found.found)} read, {len(found.unread)} not; the newest {last.rate:.2f}% "
                                f"from {last.effective:%Y-%m-%d}: “{last.words}”")

    return run


def _fed_announced(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    """The Federal Reserve's newest decision (32.7) through the program's own readers: its feed, then that statement and note, joined to FRED's range as a chart would join them (a ``Warning:`` where they differ)."""
    decisions = announced.read_fed_feed(announced.fed_get(announced.FED_MONETARY_FEED).content)
    if not decisions.statements:
        return None, f"no FOMC statement in the feed, {len(decisions.unread)} not readable"
    newest = max(day for day, _link in decisions.statements)
    found = announced.fed_releases(newest)  # asks the newest statement and its note
    curve = rates.us_policy_target()
    if curve is None:
        return None, "FRED's range not fetched"
    announced.joined_range(curve.values, curve.upper, found, f"FRED's {' and '.join(rates.US_TARGET_RANGE_SERIES)}", TODAY)
    if not found.found:
        return newest, f"the statement of {newest:%Y-%m-%d} not readable ({len(found.unread)} unread)"
    last = found.found[0]
    return last.announced, f"{announced.rate_text(last)} from {last.effective:%Y-%m-%d}: “{last.words}”"


def _spread_crosscheck(series_id: str, pair: tuple[str, str]) -> Callable[[PlotConfig], tuple[pd.Timestamp | None, str]]:
    """The program's spread (``rates.yield_spreads``, from the DGS yields) against FRED's own series of it.

    FRED's T10Y2Y and T10Y3M are the same two DGS series subtracted, and agree
    with the program's to rounding (0.005) on all but a handful of days.
    On those few FRED's spread is not the difference of the two yields it
    publishes for that day (Terry's run, 2026-10-06: 3 of 12,582 days, up to
    0.02 points, and 2 of 11,191, up to 0.10, even on days both yields have
    their own value). The program's spread is the difference of the yields
    it draws, so those days are named in the note, not failed. Many such
    days (more than ``_SPREAD_MISMATCH_LIMIT`` of them) mean the two are
    misaligned, which fails.
    """

    def run(config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
        chosen = replace(config, start=pd.Timestamp("1900-01-01"), spreads=True, spread_pairs=(pair,))
        (curve,) = rates.yield_spreads("us", us_data.fetch_us_yields(chosen), chosen)
        fred = fetch_fred_csv(series_id).set_index("DATE")[series_id].dropna()
        common = fred.index.intersection(curve.values.index)
        if common.empty:
            raise ValueError("no day in common")
        gap = (curve.values.loc[common] - fred.loc[common]).abs()
        off = gap[gap > 0.005]
        if len(off) > max(_SPREAD_MISMATCH_LIMIT * len(common), 5):
            raise ValueError(f"differs from {series_id} by up to {gap.max():.3f} points ({len(off)} of {len(common)} days)")
        note = f"{len(common) - len(off)} of {len(common)} days agree with {series_id}; from {fred.index[0]:%Y-%m-%d}"
        if len(off):
            days = ", ".join(f"{day:%Y-%m-%d} ({curve.values[day]:+.2f} vs {fred[day]:+.2f})" for day in off.index)
            note += f"; FRED's spread is not its yields' difference on {days}"
        return _last(fred), note

    return run


def _cmhc_history(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    # Used only before the weekly posted rate begins (1975), so its age does not matter.
    # The table whole: the drawing reads its bake alone, with no request (batch 19.2).
    history = cdn_data.statcan_download(rates.CDN_MORTGAGE_HISTORY_TABLE)[rates.CDN_MORTGAGE_HISTORY_VECTOR]
    return None, f"{len(history)} months, {history.index[0]:%Y-%m} to {history.index[-1]:%Y-%m}"


# ---------------------------------------------------------------------------
# The UK (batch 3)
# ---------------------------------------------------------------------------


# The par yields the Bank of England publishes, drawn until 50.6: the check of those worked out from its curve.
UK_PUBLISHED_PAR = {"5-Year": "IUDSNPY", "10-Year": "IUDMNPY", "20-Year": "IUDLNPY"}


def _uk_yields(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    """The par yields the Bank publishes, which no chart draws since 50.6, and how far those worked out from its curve and baked stand from them over the last year; raises where a day's are 0.4 points apart."""
    notes, last = [], []
    for column, code in UK_PUBLISHED_PAR.items():
        published = uk_data.iadb_download(code, uk_data.iadb_date(pd.Timestamp.now().normalize() - pd.DateOffset(years=1))).dropna()
        gap = (baked.read_series(uk_data.BOE_BAKED_SOURCE, uk_curves.curve_code(column)) - published).dropna()
        if not gap.empty and gap.abs().max() > 0.4:
            raise ValueError(f"the {column} par yield worked out is {gap.abs().max():.2f} points from the published on {gap.abs().idxmax():%Y-%m-%d}")
        last.append(_last(published))
        notes.append(f"{column} {published.iloc[-1]:.4f}, worked out less published {gap.median():+.3f}" if not gap.empty else f"{column}: no day of both")
    return min(last), "; ".join(notes)


def _uk_curves(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    """The Bank's current month's file (50.4): the nominal curve's terms, worked out, and the swaps'."""
    both = pd.concat([uk_curves.curve_latest(uk_curves.NOMINAL), uk_curves.curve_latest(uk_curves.SWAPS)], axis=1)
    return _last(_all_yields(both, tuple(both.columns))), "; ".join([", ".join(f"{column} {both[column].dropna().iloc[-1]:.2f}" for column in both)])


def _uk_ons(fetch: Callable[[PlotConfig], pd.DataFrame | None], column: str, *, components: str = "") -> Callable[[PlotConfig], tuple[pd.Timestamp | None, str]]:
    """One of the UK's ONS-based curves, through its own fetcher; the note gives its newest value."""

    def run(config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
        frame = fetch(replace(config, components=components) if components else config)
        series = None if frame is None or column not in frame.columns else frame[column].dropna()
        if series is None or series.empty:
            return None, "no values"
        return _last(series), f"£{series.iloc[-1] / 1e9:,.1f} billion, from {series.index[0]:%Y-%m-%d}"

    return run


def _uk_population(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    people = uk_data.fetch_uk_population()
    return _last(people), f"{people.iloc[-1] / 1e6:.2f} million; a quarter dated by its middle"


def _de_discount(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    """The baked discount rate's change days (batch 9.6) against the Bundesbank's end-of-month values; raises if any month differs.

    Terminated in 1998, so a difference would be a revision at the source,
    or a bake gone wrong: re-bake (``tools/bake_archives.py --only de``).
    """
    flow, key = bake.DE_DISCOUNT_RATE_SERIES
    month_end = de_data.bundesbank_download(flow, key)  # the Bundesbank's whole series (not baked)
    changes = pd.Series({pd.Timestamp(date): value for date, value in de_archive_data.EMBEDDED_DE_DISCOUNT_RATE_CHANGES})
    in_effect = changes.reindex(month_end.index, method="ffill")
    differ = month_end[in_effect.to_numpy() != month_end.to_numpy()]
    if not differ.empty:
        raise ValueError(f"{len(differ)} months differ from the baked changes, the first {differ.index[0]:%Y-%m} ({differ.iloc[0]})")
    return None, f"the {len(changes)} baked changes give all {len(month_end)} end-of-month values, {month_end.index[0]:%Y-%m} to {month_end.index[-1]:%Y-%m}"


def _uk_joins(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    """Where the baked UK history meets the live series: measured, for the PR's open questions (batch 3).

    The 10- and 20-year: the baked monthly averages against the monthly
    averages of the daily par yields drawn over the months both have. Debt: the
    national debt and general government debt at 31 March 1975. GDP: the
    ratio of ONS's four-quarter sums to the annual history at each year end
    1955-1994 (what joins.chain scales the history by). A note, not a pass
    or fail: the numbers decide whether the joins are good enough.
    """
    notes = []
    for column, rows in (("10-Year", uk_archive_data.EMBEDDED_UK_10Y_HISTORY), ("20-Year", uk_archive_data.EMBEDDED_UK_20Y_HISTORY)):
        baked = pd.Series({pd.Timestamp(date): value for date, value in rows})
        daily = uk_curves.curve_series(column).loc[uk_curves.UK_CURVE_EARLIEST[column] :]
        monthly = daily.groupby(daily.index.to_period("M")).mean()
        monthly.index = monthly.index.start_time
        gap = (baked - monthly).dropna()
        notes.append(f"{column} baked less par: mean {gap.mean():+.3f}, largest {gap.abs().max():.3f} over {len(gap)} months")
    national = dict(uk_archive_data.EMBEDDED_UK_DEBT_HISTORY).get("1975-03-31")
    gross = uk_data.ons_series(uk_data.UK_DEBT_SERIES).get(pd.Timestamp("1975-03-31"))
    if national and gross:
        notes.append(f"debt 1975-03-31: general government {gross / 1e9:.1f} bn, national {national / 1e9:.1f} bn (x{gross / national:.3f})")
    history = pd.Series({pd.Timestamp(date): value for date, value in uk_archive_data.EMBEDDED_UK_GDP_HISTORY})
    live = uk_data.ttm_sum(uk_data.ons_series(uk_data.UK_GDP_SERIES))
    ratio = (live / history).dropna()
    ratio = ratio.loc[ratio.index.year <= 1994]
    notes.append(f"GDP ONS / history 1955-1994: median {ratio.median():.4f}, {ratio.min():.4f} to {ratio.max():.4f}")
    return None, "; ".join(notes)


# ---------------------------------------------------------------------------
# Germany (batch 4)
# ---------------------------------------------------------------------------


def _de_yields(config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    chosen = replace(config, yield_terms=de_data.DE_YIELD_TERMS)
    frame = de_data.fetch_de_yields(chosen)
    columns = tuple(de_data.DE_YIELD_SERIES)
    return _last(_all_yields(frame, columns)), ", ".join(f"{column} {frame[column].dropna().iloc[-1]:.2f}" for column in columns)


def _de_column(fetch: Callable[[PlotConfig], pd.DataFrame | None], column: str, *, components: str = "") -> Callable[[PlotConfig], tuple[pd.Timestamp | None, str]]:
    """One of Germany's macro curves, through its own fetcher; the note gives its newest value."""

    def run(config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
        frame = fetch(replace(config, components=components) if components else config)
        series = None if frame is None or column not in frame.columns else frame[column].dropna()
        if series is None or series.empty:
            return None, "no values"
        return _last(series), f"€{series.iloc[-1] / 1e9:,.1f} billion, from {series.index[0]:%Y-%m-%d}"

    return run


def _de_annual_debt(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    # Used only before Eurostat's quarters begin (2000), so its age does not matter. As the program
    # reads it (batch 19.2): its bake and recent part, a WARN if the ECB fails.
    annual = de_data.ecb_series(*de_data.ECB_ANNUAL_DEBT, revised=True)
    return None, f"{len(annual)} year-ends, {annual.index[0]:%Y} to {annual.index[-1]:%Y}"


def _de_population(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    people = de_data.fetch_de_population()
    return _last(people), f"{people.iloc[-1] / 1e6:.2f} million, from {people.index[0]:%Y-%m-%d}; a quarter dated by its middle"


def _de_joins(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    """Where Germany's history meets its live series, and its quotes the fitted curve: measured, for the PR's calls (batch 4).

    The baked public debt yield against the fitted end-of-month 10-year
    (at the join, 1972-09, and over all 1972-2020); the ECB's year-ends
    against Eurostat's fourth quarters; the annual interest against the
    four-quarter sums; the population at unification; CNBC's quotes against
    the latest daily fitted yields. A note, not a pass or fail.
    """
    notes = []
    baked = pd.Series({pd.Timestamp(date): value for date, value in de_archive_data.EMBEDDED_DE_PUBLIC_DEBT_YIELD_HISTORY})
    fitted = de_data._term_structure("10-Year", "M")
    fitted.index = fitted.index.to_period("M").start_time
    gap = (fitted - baked).dropna()
    notes.append(f"10-year fitted less public debt yield: {gap.iloc[0]:+.2f} at {gap.index[0]:%Y-%m}, "
                 f"mean {gap.iloc[:12].mean():+.2f} over its first year, {gap.mean():+.2f} over {len(gap)} months")
    annual = de_data.ecb_series(*de_data.ECB_ANNUAL_DEBT, revised=True)
    quarters = de_data.eurostat_series("gov_10q_ggdebt", sector=de_data.GENERAL_GOVERNMENT)
    common = annual.index.intersection(quarters.index)
    notes.append(f"debt: ECB year-ends against Eurostat's fourth quarters, largest gap {(annual[common] / quarters[common] - 1).abs().max():.1e} over {len(common)} years")
    yearly = de_data.eurostat_series("gov_10dd_edpt1", sector=de_data.GENERAL_GOVERNMENT, na_item="D41PAY")
    sums = de_data.ttm_sum(de_data.eurostat_series("gov_10q_ggnfa", sector=de_data.GENERAL_GOVERNMENT))
    both = yearly.index.intersection(sums.index)
    notes.append(f"interest: annual against four-quarter sums, largest gap {(yearly[both] / sums[both] - 1).abs().max():.1e} over {len(both)} years")
    people = de_data.eurostat_series("demo_pjan")
    notes.append(f"population 1 January 1990 {people.loc['1990-12-31'] / 1e6:.2f} million (West Germany), 1991 {people.loc['1991-12-31'] / 1e6:.2f} million")
    quotes = latest.fetch_quotes("de", tuple(de_data.DE_YIELD_SERIES))
    daily = {column: de_data._term_structure(column, "D") for column in ("2-Year", "10-Year", "30-Year")}
    gaps = [f"{column} {latest._percent(quotes[column]['last']) - values.iloc[-1]:+.2f}" for column, values in daily.items() if quotes.get(column)]
    notes.append("CNBC quote less the last fitted yield: " + ", ".join(gaps))
    return None, "; ".join(notes)


def _euro_yields(nation: euro_data.EuroNation, config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    # Its whole span: a monthly average is dated by its month's first day, before the check's own window.
    frame = euro_data.fetch_yields(nation, replace(config, yield_terms=("10y",), start=nation.yield_earliest["10-Year"]))
    values = frame["10-Year"].dropna()
    return _last(values), f"10-Year {values.iloc[-1]:.2f} (monthly average of {values.index[-1]:%Y-%m}), from {values.index[0]:%Y-%m}"


def _daily_yields(nation: euro_data.EuroNation, config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    """Each of the nation's daily terms (BPstat's, 9.13; Webstat's, 9.14; the Banco de España's, 9.25): its last day and value, as drawn; the age the 10-year's."""
    terms = tuple(term for term, column in YIELD_TERMS.items() if column in nation.daily_yields)
    frame = euro_data.fetch_yields(nation, replace(config, yield_terms=terms, start=min(nation.yield_earliest.values())))
    missing = [column for column in nation.daily_yields if column not in frame.columns]
    if missing:
        raise RuntimeError(f"{euro_data.daily_source_name(nation)} terms not drawn: {', '.join(missing)}")
    parts = []
    for column in nation.daily_yields:
        values = frame[column].dropna()
        parts.append(f"{column} {values.iloc[-1]:.2f} ({values.index[-1]:%Y-%m-%d})")
    return _last(frame["10-Year"].dropna()), "; ".join(parts)


def _euro_annual_debt(nation: euro_data.EuroNation, _config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    # Used only before Eurostat's quarters begin (2000), so its age does not matter; a WARN if the ECB fails.
    annual = de_data.ecb_series(*nation.ecb_annual_debt, revised=True)
    return None, f"{len(annual)} year-ends, {annual.index[0]:%Y} to {annual.index[-1]:%Y}"


def _euro_cpi_history(nation: euro_data.EuroNation, _config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    """Batch 14.3's third stage: FRED's copy of the nation's national price index, stopped and baked, asked here alone.

    Its age does not matter (used only before the harmonised index begins, in
    1996). Says whether FRED's answer still ends on the declared date and
    equals the bake, and how the two indexes' 12-month rises stand where both
    have one (a measurement: the drawn line joins them at 1996-01).
    """
    code = nation.cpi_history_series
    live = pd.to_numeric(fetch_fred_csv(code).set_index("DATE")[code], errors="coerce").dropna()
    live.index = pd.DatetimeIndex(live.index)
    bake = baked.read_series(us_data.FRED_BAKED_SOURCE, code).dropna()
    same = len(live) == len(bake) and bool((live.index == bake.index).all()) and bool(((live - bake).abs() < 1e-9).all())
    ended = live.index[-1] == nation.cpi_history_stopped
    harmonised = de_data.eurostat_series("prc_hicp_minr", geo=nation.geo)
    harmonised.index = pd.DatetimeIndex(harmonised.index).to_period("M").to_timestamp()
    rises = pd.concat({"national": prices.twelve_month_rise(live), "harmonised": prices.twelve_month_rise(harmonised)}, axis=1).dropna()
    gap = rises.harmonised - rises.national
    note = (f"{len(live)} months, {live.index[0]:%Y-%m} to {live.index[-1]:%Y-%m}"
            f" ({'the declared stop' if ended else 'NOT the declared stop ' + format(nation.cpi_history_stopped, '%Y-%m') + ': look at the declaration'}),"
            f" {'the same as' if same else 'DIFFERENT from'} the bake; the harmonised index's 12-month rise less the national one's,"
            f" {len(gap)} months {gap.index[0]:%Y-%m} to {gap.index[-1]:%Y-%m}: mean {gap.mean():+.2f}, largest {gap.abs().max():.2f} ({gap.abs().idxmax():%Y-%m})")
    return None, note


def _euro_population(nation: euro_data.EuroNation, _config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    people = euro_data.fetch_population(nation)
    return _last(people), f"{people.iloc[-1] / 1e6:.2f} million, from {people.index[0]:%Y-%m-%d}; a quarter dated by its middle"


def _in_its_currency(nation: euro_data.EuroNation, run: Callable[[PlotConfig], tuple[pd.Timestamp | None, str]]) -> Callable[[PlotConfig], tuple[pd.Timestamp | None, str]]:
    """``run``, its note's amounts marked with the nation's currency where it is not the euro (Denmark's, decision 212)."""
    symbol = nation_by_key(nation.key).currency_symbol

    def marked(config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
        last, note = run(config)
        return last, note.replace("€", symbol)

    return run if symbol == "€" else marked


def _euro_payments(nation: euro_data.EuroNation, _config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    """Batch 14.3's second stage: the nation's current account as the program reads it (``payments.fetch_payments``), its newest four-quarter sums."""
    frame = payments.fetch_payments(nation.key, "current").set_index("DATE")
    credits, debits = frame.iloc[:, 0], frame.iloc[:, 1]
    return _last(frame), (f"credits €{credits.iloc[-1] / 1e9:,.1f} billion, debits €{debits.iloc[-1] / 1e9:,.1f} billion "
                          f"over the year to {frame.index[-1]:%Y-%m-%d}, from {frame.index[0]:%Y-%m-%d}")


def _euro_payments_months(nation: euro_data.EuroNation, _config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    """Batch 14.3's second stage: Eurostat's balance of payments of the nation each month (``payments._with_eurostat_months``), its newest month, and how far its quarters' sums stand from the quarters they extend.

    A pair whose months hold no figure (``de_data.EURO_MONTHS_MISSING``: Spain's trade, the Netherlands' and Ireland's
    both) is never read by the program: here it must be empty still, so a month Eurostat begins to publish shows.
    Sweden's hold figures, but not its quarters' (14.3): how far apart they stand is the note.
    """
    notes, lasts = [], []
    missing = de_data.EURO_MONTHS_MISSING.get(nation.geo, ())
    if nation is euro_data.EUROPEAN_UNION:  # its months in a table of their own, not its quarters' either (14.3)
        for code in payments.EURO_PAYMENTS_ITEMS.values():
            for flow in payments.EURO_PAYMENTS_FLOWS:
                found = _eurostat_flat("bop_eu6_m", {"geo": nation.geo, "freq": "M", "currency": "MIO_EUR", "bop_item": code, "stk_flow": flow,
                                                     "partner": "EXT_EU27_2020", "sector10": "S1", "sectpart": "S1", "s_adj": "NSA"})
                months = found.set_axis(pd.PeriodIndex(found.index, freq="M"))
                whole = months.groupby(months.index.asfreq("Q")).agg(["sum", "count"])
                quarters = de_data.eurostat_series(nation.payments_dataset, geo=nation.geo, bop_item=code, stk_flow=flow)
                apart = (whole.loc[whole["count"] == 3, "sum"] * 1e6 - quarters.set_axis(quarters.index.to_period("Q"))).dropna().abs()
                notes.append(f"{code} {flow}: not read, its months' sums up to {apart.max() / 1e9:.0f} billion from the quarters over {len(apart)}")
        return None, "; ".join(notes)
    for code in payments.EURO_PAYMENTS_ITEMS.values():
        for flow in payments.EURO_PAYMENTS_FLOWS:
            if code in missing:
                found = _eurostat_flat("bop_c6_m", {"geo": nation.geo, "currency": "MIO_NAC", "bop_item": code, "stk_flow": flow,
                                                    "partner": "WRL_REST", "sector10": "S1", "sectpart": "S1"})
                if nation is euro_data.SWEDEN:
                    months = found.set_axis(pd.PeriodIndex(found.index, freq="M"))
                    whole = months.groupby(months.index.asfreq("Q")).agg(["sum", "count"])
                    quarters = de_data.eurostat_series("bop_c6_q", geo=nation.geo, bop_item=code, stk_flow=flow)
                    apart = (whole.loc[whole["count"] == 3, "sum"] * 1e6 / quarters.set_axis(quarters.index.to_period("Q")) - 1).dropna().abs()
                    notes.append(f"{code} {flow}: not read, its months' sums {apart.mean():.2%} from the quarters on average, {apart.max():.2%} at most over {len(apart)}, {apart.iloc[-1]:.2%} in {apart.index[-1]}")
                    continue
                if len(found):
                    raise ValueError(f"{code} {flow} has {len(found)} months now ({found.index[0]} to {found.index[-1]}): de_data.EURO_MONTHS_MISSING says none")
                notes.append(f"{code} {flow}: no month published, as declared")
                continue
            months = de_data.eurostat_series("bop_c6_m", geo=nation.geo, bop_item=code, stk_flow=flow)
            quarters = de_data.eurostat_series("bop_c6_q", geo=nation.geo, bop_item=code, stk_flow=flow)
            whole = months.resample("QE").agg(["sum", "count"])
            gap = (whole.loc[whole["count"] == 3, "sum"] - quarters).dropna().abs()
            lasts.append(months.index[-1])
            notes.append(f"{code} {flow} to {months.index[-1]:%Y-%m} (quarters to {quarters.index[-1]:%Y-%m}), "
                         f"quarters' sums within {gap.max() / 1e6:.0f} million of them over {len(gap)}")
    return min(lasts, default=None), "; ".join(notes)


def _eurostat_flat(dataset: str, params: dict[str, str]) -> pd.Series:
    """A Eurostat dataset of one series (every dimension but time a single category), by period: for a measurement only."""
    data = de_data.de_get(de_data.EUROSTAT_DATASET_URL.format(dataset=dataset), params).json()
    order = data["dimension"]["time"]["category"]["index"]
    times = sorted(order, key=order.get)
    # A series Eurostat holds nothing of may come with a dimension of no categories (Norway's months, decision 215): empty.
    assert all(size <= 1 for dim, size in zip(data["id"], data["size"]) if dim != "time"), data["size"]
    return pd.Series({time: data["value"][str(i)] for i, time in enumerate(times) if str(i) in data["value"]}, dtype=float)


def _euro_joins(nation: euro_data.EuroNation, _config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    """The nation's series against another source of the same figures (batch 14.3): a note, not a pass or fail.

    FRED's 10-year (the OECD's) against Eurostat's convergence-criterion
    yield (``irt_lt_mcby_m``); the ECB's year-ends against Eurostat's fourth
    quarters; the yearly interest of S13 against the four-quarter sums; the
    levels' yearly interest against the total's.
    """
    notes = []
    # The OECD's 10-year on FRED: drawn for each nation but Finland and Denmark, whose 10-year is Eurostat's (decisions 210, 212; measured
    # against the OECD's below, as every nation's), and Portugal, whose daily 10-year (BPstat, 9.13) is measured
    # against it instead, month by month, as France's (9.14) and Spain's (9.25) are after their daily ones begin.
    # Romania has no 10-year of the OECD's: its days are measured against Eurostat's months, as they are drawn before them (14.3).
    code = nation.yield_series.get("10-Year", f"IRLTLT01{nation.geo}M156N")
    if nation is euro_data.EUROPEAN_UNION:  # the OECD has none of the Union: its members' average against Germany's, how far one member stands from it (14.3)
        code = "IRLTLT01DEM156N"
    if nation is euro_data.ROMANIA:
        oecd = _eurostat_flat("irt_lt_mcby_m", {"geo": nation.geo})
    else:
        oecd = fetch_fred_csv(code).set_index("DATE")[code].dropna()
        oecd.index = pd.DatetimeIndex(oecd.index).strftime("%Y-%m")
    whose = "Eurostat's convergence yield" if nation is euro_data.ROMANIA else f"FRED {code} (the OECD's)"
    if "10-Year" in nation.daily_yields:
        daily = euro_data.daily_series(nation, "10-Year").dropna()
        source = euro_data.daily_source_name(nation)
        months = daily.groupby(daily.index.strftime("%Y-%m")).mean()
        months = months.iloc[:-1]  # the month under way is not yet the OECD's whole month
        both = oecd.index.intersection(months.index)
        gap = (oecd[both] - months[both]).abs()
        notes.append(f"10-year: the {source}'s daily, each month's average, less {whose}, largest {gap.max():.3f} "
                     f"({gap.idxmax()}), {int((gap > 0.006).sum())} of {len(both)} months over 0.006, {both[0]} to {both[-1]}")
        if gap.max() > DAILY_AGAINST_OECD[nation.key]:
            print(f"  Warning: {nation.adjective} 10-year: the {source}'s monthly average is {gap.max():.3f} from {whose} in "
                  f"{gap.idxmax()}.")
    # Norway has no convergence yield in Eurostat's table, and no year-ends in the ECB's (decision 215).
    if nation is euro_data.NORWAY:
        notes.append("10-year: Eurostat has no convergence yield; debt: the ECB has no year-ends")
    elif nation in (euro_data.HUNGARY, euro_data.ROMANIA):  # the first draws no year-ends, the second is measured in ``_ce_joins`` (14.3)
        notes.append("debt: joined and measured in the nation's own check")
    else:
        eurostat = _eurostat_flat("irt_lt_mcby_m", {"geo": nation.geo})
        both = oecd.index.intersection(eurostat.index)
        gap = (oecd[both] - eurostat[both]).abs()
        notes.append(f"10-year: FRED{'(Germany)' if nation is euro_data.EUROPEAN_UNION else ''} less Eurostat's convergence yield, largest {gap.max():.2f} ({gap.idxmax()}), "
                     f"{int((gap > 0.005).sum())} of {len(both)} months apart, {both[0]} to {both[-1]} (Eurostat's from {eurostat.index[0]})")
        annual = de_data.ecb_series(*nation.ecb_annual_debt, revised=True)
        quarters = de_data.eurostat_series("gov_10q_ggdebt", geo=nation.geo, sector=de_data.GENERAL_GOVERNMENT)
        common = annual.index.intersection(quarters.index)
        notes.append(f"debt: ECB year-ends against Eurostat's fourth quarters, largest gap {(annual[common] / quarters[common] - 1).abs().max():.1e} over {len(common)} years")
    yearly = de_data.eurostat_series("gov_10a_main", geo=nation.geo, sector=de_data.GENERAL_GOVERNMENT)
    sums = de_data.ttm_sum(de_data.eurostat_series("gov_10q_ggnfa", geo=nation.geo, sector=de_data.GENERAL_GOVERNMENT))
    both = yearly.index.intersection(sums.index)
    notes.append(f"interest: yearly against four-quarter sums, largest gap {(yearly[both] / sums[both] - 1).abs().max():.1e} over {len(both)} years")
    # Norway has no social security funds in Eurostat's tables (decision 215 (7)).
    sectors = {"S1311": "central", **({"S1312": "state"} if nation is euro_data.EUROPEAN_UNION else {}), "S1313": "local", **({} if nation is euro_data.NORWAY else {"S1314": "social security funds"})}
    levels = sum(de_data.eurostat_series("gov_10a_main", geo=nation.geo, sector=sector) for sector in sectors)
    share = (levels / yearly - 1).dropna()
    words = ", ".join(list(sectors.values())[:-1]) + " and " + list(sectors.values())[-1]
    notes.append(f"interest: {words} unconsolidated over the total, {share.min():+.1%} to {share.max():+.1%}")
    return None, "; ".join(notes)


# Each euro-area mortgage band (``rates.EURO_MORTGAGE_SERIES``): its check's name and its words.
_EURO_BAND_NAMES = {
    "1-5": ("1_5", "fixed over 1 to 5 years"), "5-10": ("5_10", "fixed over 5 to 10 years"), "over10": ("10", "fixed over 10 years"),
    "var": ("_var", "variable or fixed up to 1 year"),
}


def _dk_rates_note(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    """Statistics Denmark's four series as drawn, each with its days (``dk_data``, decision 212): the newest the certificates' rate's."""
    discount, certificates = dk_data.policy_rates()
    trial, destr = dk_data.overnight_rates()
    return _last(certificates), "; ".join(
        f"{name} {values.index[0]:%Y-%m-%d} to {values.index[-1]:%Y-%m-%d}, {len(values)} days, last {values.iloc[-1]:g}"
        for name, values in (("certificates of deposit", certificates), ("discount rate before them", discount), ("DESTR", destr), ("pre-DESTR", trial)))


def _dk_checks() -> tuple[Check, ...]:
    """Denmark's checks (batch 14.3, decision 212): the euro nations' (``euro_data``), and its own policy and overnight rates (``dk_data``)."""
    nation = euro_data.DENMARK
    return (
        *(replace(check, run=_in_its_currency(nation, check.run)) for check in _euro_checks(nation)),
        Check("dst_dk_policy", "Statistics Denmark DNRENTD, Danmarks Nationalbank's policy rate (daily)", DAILY, _rate(rates.dk_policy_target)),
        Check("dst_dk_overnight", "Statistics Denmark DNRENTD, DESTR and its forerunner (daily; the market's)", DAILY, _rate(rates.dk_policy_market)),
        Check("dst_dk_series", "Statistics Denmark DNRENTD, each series' own days", DAILY, _dk_rates_note),
    )


def _no_rates_note(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    """The BIS's two parts of Norway's policy rate as drawn, each with its days (``no_data``, decision 215): the newest the deposit rate's."""
    credit, deposit = no_data.policy_rates()
    return _last(deposit), "; ".join(
        f"{name} {values.index[0]:%Y-%m-%d} to {values.index[-1]:%Y-%m-%d}, {len(values)} days, last {values.iloc[-1]:g}"
        for name, values in (("sight deposit rate", deposit), ("credit facility rate before it", credit)))


# Norway's mortgage bands (``no_data.SSB_MORTGAGE_BANDS``): each check's name and its words.
_NO_BAND_NAMES = {
    "var": ("_var", "floating (fixed up to 3 months)"), "1-3": ("1_3", "fixed 1 to 3 years"), "3-5": ("3_5", "fixed 3 to 5 years"),
    "over5": ("5", "fixed over 5 years"),
}


def _metal_days(metal: str, _config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    """Frankfurter's last two weeks of a metal, beside the bake's last value."""
    found = metals.frankfurter_download(metal, pd.Timestamp.today().normalize() - pd.Timedelta(days=14))
    held = baked.read_series(metals.FRANKFURTER_BAKED_SOURCE, metal)
    return found.index[-1], f"{found.iloc[-1]:,.2f}; baked to {held.index[-1]:%Y-%m-%d}, {held.iloc[-1]:,.2f}"


def _energy_days(code: str, _config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    """An energy price as drawn, its last day, and the days left out as not above zero."""
    found, out = commodities.prices(code), commodities.left_out(code, None, pd.Timestamp.today())
    return found.index[-1], f"{found.iloc[-1]:,.2f}; {len(found):,} days from {found.index[0]:%Y-%m-%d}; {len(out)} left out"


def _second_gold(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    """Poland's central bank's gold against Frankfurter's on the days both have."""
    start = pd.Timestamp.today().normalize() - pd.Timedelta(days=28)
    found = metals._nbp_gold(start)
    apart = (found / metals.frankfurter_download("XAU", start) - 1).abs().dropna() * 100
    return found.index[-1], f"{found.iloc[-1]:,.2f}; {apart.median():.2f} % from Frankfurter's, the median of {len(apart)} days"


def _second_metal(metal: str, _config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    """Russia's central bank's silver, platinum or palladium against Frankfurter's on the days both have."""
    start = pd.Timestamp.today().normalize() - pd.Timedelta(days=28)
    found = metals._russian(metal, start)
    apart = (found / metals.frankfurter_download(metal, start) - 1).abs().dropna() * 100
    return found.index[-1], f"{found.iloc[-1]:,.2f}; {apart.median():.2f} % from Frankfurter's, the median of {len(apart)} days"


def _imf_metal(metal: str, _config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    """The IMF's months of the metal the World Bank has none of, beside Frankfurter's own mean of the last one."""
    key = metals.IMF_MONTHS[metal]
    found = imf_data.imf_download(imf_data.IMF_COMMODITY_FLOW, [key], pd.Timestamp.today() - pd.Timedelta(days=400))[key].dropna()
    days = metals._daily(metal)
    mean = days.loc[days.index.to_period("M") == found.index[-1].to_period("M")].mean()
    return _last(found), f"{found.iloc[-1]:,.2f}; Frankfurter's days of that month {mean:,.2f}"


def _oecd_revenue(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    """The OECD's yearly revenue of the nations read from it (batch 58.1), asked as the daily job asks it: the stalest nation's newest year, and each one's."""
    answer = revenue_sources.parse_oecd_revenue(http.oecd_get(revenue_sources.OECD_KEY).text)
    lasts = {nation: answer[nation, "S13"].index[-1] for nation, *_levels in revenue_sources.OECD_NATIONS_READ.values()}
    return min(lasts.values()), "; ".join(f"{nation} to {last:%Y}" for nation, last in lasts.items())


def _revenue_files(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    """Every nation's revenue, all levels together, as baked: the stalest nation's newest figure."""
    lasts = {key: baked.read_series(revenue.REVENUE_BAKED_SOURCE, revenue.revenue_code(key, letter)).index[-1] for key, letter in revenue_sources.REVENUE_READERS if letter == GENERAL_LEVEL}
    stale = sorted(lasts, key=lasts.get)[:4]
    return min(lasts.values()), f"{len(lasts)} nations, the oldest " + ", ".join(f"{key} {lasts[key]:%Y-%m}" for key in stale)


def _listed_oecd(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    """The listed companies' value of the nations read from the OECD (25.1), asked as the daily job asks it: the stalest nation's newest quarter, which stand behind, and how many figures have been revised since the bake."""
    answer = listed_sources._oecd("Q")
    lasts = {key: answer[code].index[-1] for key, code in listed_sources.OECD_NATIONS_READ.items()}
    behind = {key: f"{last:%Y-%m}" for key, last in lasts.items() if last < max(lasts.values())}
    changed = 0
    for key, code in listed_sources.OECD_NATIONS_READ.items():
        held = baked.read_series(listed.LISTED_BAKED_SOURCE, key)
        both = held.index.intersection(answer[code].index)
        changed += int(((held[both] - answer[code][both]).abs() > 1e-6 * held[both]).sum())
    return min(lasts.values()), f"{len(lasts)} nations to {max(lasts.values()):%Y-%m}, behind: {behind}; {changed} figures not as baked"


def _listed_world_bank(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    """The World Bank's market value of the companies on eight nations' exchanges (25.1), asked as the daily job asks it: the stalest nation's newest year, India's 2025 (left out, both its exchanges added) aside."""
    answer = listed_sources._world_bank()
    lasts = {key: listed_sources._from_world_bank(key).index[-1] for key in listed_sources.WORLD_BANK_NATIONS_READ}
    return min(last for key, last in lasts.items() if key != "in"), "; ".join(f"{key} to {last:%Y}" for key, last in lasts.items()) + f" (India's own last {answer['IND'].index[-1]})"


def _listed_others(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    """The same of the Federal Reserve's, less the funds' shares, the Bank of Japan's and Eurostat's 27 (25.1)."""
    found = {key: listed_sources.LISTED_READERS[key][0]() for key in ("us", "jp", "eu")}
    return min(found[key].index[-1] for key in ("us", "jp")), "; ".join(f"{key} {values.iloc[-1] / 1e12:,.2f} trillion at {values.index[-1]:%Y-%m-%d}" for key, values in found.items())


def _companies(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    """The companies' newest quarter worked out afresh from the SEC's filings (14.0), as the daily job works it out: the quarter, and how far each stands from the file; one of each way of counting shares."""
    companies_sources.forget_answers()
    last = companies.market_value("AAPL").index[-1]
    found = {code: companies_sources.value_at(code, last)[0] / float(companies.market_value(code).loc[last]) - 1.0 for code in ("AAPL", "GOOG", "META", "BRK", "TSM")}
    # 14.1: a share's newest earnings and revenue the same way, one company of each way its results are read.
    for code in ("AAPL", *companies_sources.READERS):
        stated = companies_sources._stated(code, pd.Timestamp.now().normalize(), companies.per_share(code, companies.EARNINGS).index[-2])
        for measure in (companies.EARNINGS, companies.REVENUE):
            held = baked.read_series(companies.COMPANIES_BAKED_SOURCE, companies.share_code(code, measure))
            again = companies_sources.a_share_over_twelve_months(code, stated, measure)
            found[f"{code} {measure}"] = float(again.loc[held.index[-1]]) / float(held.iloc[-1]) - 1.0
    return last, "against the files: " + ", ".join(f"{code} {gap:+.2%}" for code, gap in found.items())


def _companies_abroad(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    """The newest price of each class of share of the companies not listed in New York, read afresh from the index funds' reports as the daily job reads them, and how far each stands from the file."""
    companies_abroad.forget_answers()
    last, found = companies.market_value("TENCENT").index[-1], {}
    for code, each in companies_abroad.ABROAD.items():
        for share in each.shares:
            held = baked.read_series(companies.COMPANIES_BAKED_SOURCE, companies.share_code(code, companies.PRICE if share == companies_abroad.COMMON else share))
            found[f"{code} {share}"] = companies_abroad.price_abroad(code, share, last) / float(held.loc[last]) - 1.0
    return last, "against the files: " + ", ".join(f"{code} {gap:+.2%}" for code, gap in found.items())


def _oecd_shares(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    """The OECD's share-price indexes (batch 57), asked as the daily job asks them: the stalest nation's newest month, which nations stand behind the others, and how many figures have been revised since the bake."""
    answer = equities.shares_download()
    lasts = {area: answer[area].dropna().index[-1] for area in answer}
    behind = {area: f"{last:%Y-%m}" for area, last in lasts.items() if last < max(lasts.values())}
    changed = 0
    for area in answer:
        held = baked.read_series(equities.OECD_BAKED_SOURCE, area).dropna()
        both = held.index.intersection(answer[area].dropna().index)
        changed += int(((held[both] - answer[area][both]).abs() > 1e-6 * held[both]).sum())
    return min(lasts.values()), f"{len(lasts)} indexes to {max(lasts.values()):%Y-%m}" + (f", behind: {behind}" if behind else "") + f"; {changed} figures not as baked"


def _world_bank_metals(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    found = metals.world_bank_download()
    return _last(found), "; ".join(f"{metals.WORLD_BANK_COLUMNS[metal][0]} {found[metal].dropna().iloc[-1]:,.2f}" for metal in found)


def _alberta_oil(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    """Alberta's yearly file of oil prices as the daily job reads it, beside what is baked; and its dashboard's, which the bake has to 2008, held against the whole of it."""
    ask, held = alberta_data.Asker(), baked.read_series(commodities.ALBERTA_BAKED_SOURCE, commodities.WCS_SERIES)
    year, address = max((title, address) for title, address in alberta_data.files_listed(ask(alberta_data.COMPONENTS_PAGE)).items())
    found = alberta_data.parse_components(alberta_data.pdf_lines(ask(address)), int(year[-4:]))
    there = alberta_data.parse_table(ask(alberta_data.dashboard_address(commodities.WCS_SERIES)), commodities.WCS_SERIES)
    apart = pd.concat([held, found.rename("file"), there.rename("dashboard")], axis=1, sort=True)
    other = [f"{month:%Y-%m}" for month, row in apart.iterrows() if row.dropna().nunique() > 1]
    if other:
        raise ValueError(f"the baked price, the yearly file's and the dashboard's are not the same in {', '.join(other)}")
    return found.index[-1], f"{found.iloc[-1]:,.2f}; baked to {held.index[-1]:%Y-%m}; the dashboard's {len(there)} months, to {there.index[-1]:%Y-%m}; all the same"


def _alberta_gas(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    """Alberta's newest calculation of its gas price as the daily job reads it, beside what is baked and the dashboard's reference price of the month; and the market price baked, to 1993, against the dashboard's."""
    ask, held = alberta_data.Asker(), baked.read_series(commodities.ALBERTA_BAKED_SOURCE, commodities.AECO_SERIES)
    month = held.index[-1]
    address = alberta_data.files_listed(ask(alberta_data.CALCULATIONS_PAGE.format(year=month.year)))[alberta_data.month_title(month)]
    found = alberta_data.parse_calculation(alberta_data.pdf_lines(ask(address)), month)
    there = alberta_data.parse_table(ask(alberta_data.dashboard_address(commodities.ALBERTA_MARKET_SERIES)), commodities.ALBERTA_MARKET_SERIES)  # its reference price from 1994 on
    older = baked.read_series(commodities.ALBERTA_BAKED_SOURCE, commodities.ALBERTA_MARKET_SERIES)
    changed = int((older != there.reindex(older.index)).sum())
    if found.market != held.iloc[-1] or changed:
        raise ValueError(f"{month:%Y-%m} is {found.market}, baked {held.iloc[-1]}; {changed} months of the market price not as baked")
    return month, f"{found.market:.3f}, as baked; the reference price {found.reference:.2f}, the dashboard's {there.get(month, float('nan')):.2f}; its market price to 1993 as baked"


def _metal_quotes(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    """CNBC's prices of the metals, and gold-api.com's beside them."""
    first = metal_quotes._cnbc_quotes(METAL_CODES)
    if set(first) != set(METAL_CODES):
        raise ValueError(f"unusable quotes: CNBC gave only {sorted(first)}")
    second = {metal: metal_quotes._gold_api_quote(metal) for metal in first}
    said = "; ".join(f"{metal} {first[metal].price:,.2f}, gold-api.com's {second[metal].price:,.2f}" for metal in first)
    return max(quote.when for quote in first.values()).tz_localize(None), said


def _no_checks() -> tuple[Check, ...]:
    """Norway's checks (batch 14.3, decision 215): the euro nations' (``euro_data``) in kroner, its policy rate (the BIS's) and its mortgage rates (Statistics Norway's, ``no_data``)."""
    nation = euro_data.NORWAY
    return (
        *(replace(check, run=_in_its_currency(nation, check.run)) for check in _euro_checks(nation)),
        Check("bis_no_policy", "BIS WS_CBPOL D.NO, Norges Bank's policy rate (daily)", DAILY, _rate(rates.no_policy_target)),
        Check("bis_no_parts", "BIS WS_CBPOL D.NO, its two parts' own days", DAILY, _no_rates_note),
        *(Check(f"ssb_no_mortgage{_NO_BAND_NAMES[term][0]}", f"Statistics Norway 10748 Norwegian new housing loans, {_NO_BAND_NAMES[term][1]}",
                MONTHLY, _rate(partial(rates.mortgage_rate, term, "no"))) for term in no_data.SSB_MORTGAGE_BANDS),
    )


def _se_services(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    """The Riksbank's two services as the daily job asks them, a request each, thirteen seconds apart: the last two weeks of its policy rate and of SWESTR, beside what is baked."""
    notes, last = [], []
    for code, name in ((se_data.POLICY_RATE, "policy rate"), (se_data.OVERNIGHT_RATE, "SWESTR")):
        held = baked.read_series(se_data.RIKSBANK_BAKED_SOURCE, code)
        days = se_data.riksbank_download(code, held.index[-1] - se_data.ASKED_AGAIN)
        changed = (days.reindex(held.index).dropna() != held.reindex(days.index).dropna()).sum()
        last.append(days.index[-1])
        notes.append(f"{name} {days.iloc[-1]:g} on {days.index[-1]:%Y-%m-%d} (baked to {held.index[-1]:%Y-%m-%d}, {changed} of its days changed)")
    return min(last), "; ".join(notes)


def _se_joins(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    """Sweden's GDP where the IMF's years give way to Eurostat's quarters, and its levels against the whole (batch 14.3): a note, but for a step at the join, which fails."""
    key, last = euro_data.SWEDEN.older_gdp
    yearly = imf_data.imf_download(imf_data.IMF_OUTLOOK_FLOW, [key])[key]
    sums = de_data.ttm_sum(de_data.eurostat_series("namq_10_gdp", geo="SE"))
    ratio = (yearly / sums).dropna().loc[: pd.Timestamp(TODAY.year - 2, 12, 31)]
    notes = [f"GDP: the IMF's year over Eurostat's four quarters {ratio.iloc[0]:.5f} at {ratio.index[0]:%Y}, {ratio.min():.4f} to {ratio.max():.4f} since; the IMF's drawn to {last:%Y}"]
    for name, dataset in (("debt", "gov_10q_ggdebt"), ("interest", "gov_10q_ggnfa")):
        whole, *levels = (de_data.eurostat_series(dataset, geo="SE", sector=sector) for sector in ("S13", "S1311", "S1313"))
        share = (sum(levels) / whole).dropna()
        notes.append(f"{name}: the two levels' over the whole {share.min():.3f} to {share.max():.3f}, {share.iloc[-1]:.3f} at {share.index[-1]:%Y-%m}")
    if abs(ratio.iloc[0] - 1) > 0.005:
        raise AssertionError(f"GDP's two series are {abs(ratio.iloc[0] - 1):.2%} apart in {ratio.index[0]:%Y}; {'; '.join(notes)}")
    return None, "; ".join(notes)


def _se_checks() -> tuple[Check, ...]:
    """Sweden's checks (batch 14.3): the euro nations' (``euro_data``) in kronor, its yields among them as the daily job last baked them; the Riksbank's two services, its policy rate and SWESTR (``se_data``); where its GDP's two series are joined."""
    nation = euro_data.SWEDEN
    return (
        *(replace(check, run=_in_its_currency(nation, check.run)) for check in _euro_checks(nation)),
        Check("riksbank_se_services", "The Riksbank's interest rates and SWESTR, the last two weeks of each (daily)", DAILY, _se_services),
        Check("riksbank_se_policy", "The Riksbank's policy rate (daily), as baked", DAILY, _rate(rates.se_policy_target)),
        Check("riksbank_se_swestr", "The Riksbank's SWESTR (daily), as baked", DAILY, _rate(rates.se_policy_market)),
        Check("se_joins_gdp", "Swedish GDP where its two series are joined, and its levels against the whole (a measurement)", None, _se_joins),
    )


# Poland's, Czechia's, Hungary's and Romania's (batch 14.3): each office's one file asked here, by its check's name: what it is, its folder, and its series as
# the daily job asks for them.
_CE_OFFICES = {
    "pl": (("nbp_polonia", "Narodowy Bank Polski's workbook of POLONIA (daily)", ce_data.NBP_BAKED_SOURCE, lambda: {ce_data.POLONIA: ce_data.polonia_download()}),),
    "cz": (("cnb_czeonia", "The Czech National Bank's CZEONIA of this year (daily)", ce_data.CNB_BAKED_SOURCE, lambda: {ce_data.CZEONIA: ce_data.czeonia_download((TODAY - pd.Timedelta(days=14)).year)}),),
    "hu": (("akk_benchmark", "The ÁKK's workbook of Hungary's benchmark yields (daily)", ce_data.AKK_BAKED_SOURCE, ce_data.benchmark_download),
           ("mnb_hufonia", "The Magyar Nemzeti Bank's workbook of HUFONIA (daily)", ce_data.MNB_BAKED_SOURCE, lambda: {ce_data.HUFONIA: ce_data.hufonia_download()})),
    "ro": (("bnr_fixing", "The National Bank of Romania's fixing, the last weeks (daily)", ce_data.BNR_BAKED_SOURCE,
            lambda: dict(ce_data.bnr_download(ce_data.FIXING_TABLE, TODAY - pd.Timedelta(days=28)).items())),),
}


def _ce_office(source: str, download: Callable[[], dict[str, pd.Series]], _config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    """An office's file as the daily job asks for it, one request, beside what is baked: each series' last day and figure, and how many of its days have changed."""
    notes, last = [], []
    for code, days in download().items():
        days, held = days.dropna(), baked.read_series(source, code)
        both = days.index.intersection(held.index)
        last.append(days.index[-1])
        notes.append(f"{code} {days.iloc[-1]:g} on {days.index[-1]:%Y-%m-%d} (baked to {held.index[-1]:%Y-%m-%d}, {int((days[both] - held[both]).abs().gt(1e-9).sum())} of {len(both)} days changed)")
    return min(last), "; ".join(notes)


def _ce_exchange_rate(currency: str, _config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    """A currency read at the ECB as the program reads it, its last day; and the IMF's months, which it is drawn from before 1999, against the ECB's since."""
    days = fx.units_per_usd_history(currency)
    key = fx.IMF_RATES_READ[currency]
    months = imf_data.imf_download(imf_data.IMF_EXCHANGE_RATES_FLOW, [key])[key]
    means = days.loc[days.index > fx.IMF_RATES_TO].resample("ME").agg(["mean", "count"])
    apart = (months / means.loc[means["count"] > 15, "mean"] - 1).dropna().abs()
    if apart.mean() > 0.005:
        raise AssertionError(f"the IMF's months of {currency} stand {apart.mean():.2%} from the ECB's on average")
    return _last(days), f"{days.iloc[-1]:.4f} per U.S. dollar, from {days.index[0]:%Y-%m}; the IMF's months {apart.mean():.3%} from the ECB's on average over {len(apart)}, {apart.max():.2%} at most ({apart.idxmax():%Y-%m})"


def _ce_joins(nation: euro_data.EuroNation, _config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    """Where one of the four nations' series are joined, and its levels against the whole (batch 14.3): a note, but for GDP's two series over 5 % apart in the first year both have, which fails."""
    notes = []
    if nation.older_gdp is not None:
        key, last = nation.older_gdp
        yearly = imf_data.imf_download(imf_data.IMF_OUTLOOK_FLOW, [key])[key]
        sums = de_data.ttm_sum(de_data.eurostat_series("namq_10_gdp", geo=nation.geo))
        ratio = (yearly / sums).dropna().loc[: pd.Timestamp(TODAY.year - 2, 12, 31)]
        notes.append(f"GDP: the IMF's year over Eurostat's four quarters {ratio.iloc[0]:.3f} in {ratio.index[0]:%Y}, {ratio.min():.3f} to {ratio.max():.3f} since; the IMF's drawn to {last:%Y}")
        if abs(ratio.iloc[0] - 1) > 0.05:
            raise AssertionError(f"GDP's two series are {abs(ratio.iloc[0] - 1):.2%} apart in {ratio.index[0]:%Y}")
    debt = de_data.eurostat_series("gov_10q_ggdebt", geo=nation.geo, sector=de_data.GENERAL_GOVERNMENT)
    if nation.older_debt is not None:
        code, last = nation.older_debt
        older = us_data.fred_quarter_ends(code, 1e9)
        ratio = (older / debt).dropna()
        notes.append(f"debt: the BIS's quarters (FRED {code}) over Eurostat's {ratio.iloc[0]:.3f} at {ratio.index[0]:%Y-%m}, {ratio.min():.3f} to {ratio.max():.3f} since; the BIS's drawn to {last:%Y-%m}, "
                     f"{debt.iloc[0] / older.loc[last] - 1:+.1%} from it to Eurostat's first")
    if nation.ecb_annual_debt is not None:
        annual = de_data.ecb_series(*nation.ecb_annual_debt, revised=True)
        common = annual.index.intersection(debt.index)
        notes.append(f"debt: the ECB's year-ends against Eurostat's fourth quarters, largest gap {(annual[common] / debt[common] - 1).abs().max():.1e} over {len(common)} years")
    levels = sum(de_data.eurostat_series("gov_10q_ggdebt", geo=nation.geo, sector=sector) for sector in ("S1311", "S1313"))
    share = (levels / debt).dropna()
    notes.append(f"debt: the two levels' over the whole {share.min():.3f} to {share.max():.3f}, {share.iloc[-1]:.3f} at {share.index[-1]:%Y-%m}")
    return None, "; ".join(notes)


def _bis_cpi_history(nation: euro_data.EuroNation, _config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    """The BIS's index before Eurostat's (Czechia's, Romania's; batch 14.3) as baked, its rises against Eurostat's: its age does not matter, none of it drawn after 1995."""
    held = bis_data.bis_prices_baked(nation.bis_cpi_history)
    harmonised = de_data.eurostat_series("prc_hicp_minr", geo=nation.geo)
    harmonised.index = pd.DatetimeIndex(harmonised.index).to_period("M").to_timestamp()
    gap = (prices.twelve_month_rise(harmonised) - prices.twelve_month_rise(held)).dropna()
    return None, (f"{len(held)} months, {held.index[0]:%Y-%m} to {held.index[-1]:%Y-%m}; the harmonised index's 12-month rise less its,"
                  f" {len(gap)} months from {gap.index[0]:%Y-%m}: mean {gap.mean():+.2f}, largest {gap.abs().max():.2f} ({gap.abs().idxmax():%Y-%m})")


def _ce_checks(nation: euro_data.EuroNation) -> tuple[Check, ...]:
    """Poland's, Czechia's, Hungary's or Romania's checks (batch 14.3): the euro nations' (``euro_data``) in its own money, the daily yields as the daily job last baked them; its own offices, a file each (``ce_data``); its two rates; its money at the ECB; its joins."""
    key, adjective, currency = nation.key, nation.adjective, nation_by_key(nation.key).currency
    policy, market = ({"pl": (rates.pl_policy_target, rates.pl_policy_market), "cz": (rates.cz_policy_target, rates.cz_policy_market),
                       "hu": (rates.hu_policy_target, rates.hu_policy_market), "ro": (rates.ro_policy_target, rates.ro_policy_market)})[key]
    return (
        *(replace(check, run=_in_its_currency(nation, check.run)) for check in _euro_checks(nation)),
        *(Check(name, what, DAILY, partial(_ce_office, source, download)) for name, what, source, download in _CE_OFFICES[key]),
        Check(f"bis_{key}_policy", f"BIS WS_CBPOL D.{nation.geo}, the {adjective} policy rate (daily)", BIS_KOREA, _rate(policy)),
        Check(f"{key}_overnight", f"The {adjective} overnight rate (daily), as baked, Eurostat's months before it", DAILY, _rate(market)),
        *((Check(f"bis_{key}_cpi", f"BIS WS_LONG_CPI {nation.bis_cpi_history} {adjective} consumer prices before 1996 (baked)", None, partial(_bis_cpi_history, nation)),) if nation.bis_cpi_history is not None else ()),
        Check(f"ecb_{key}_fx", f"ECB EXR {currency} and USD per euro (daily), the {currency} per U.S. dollar", DAILY, partial(_ce_exchange_rate, currency)),
        Check(f"{key}_own_joins", f"{adjective} series where two are joined, and its levels against the whole (a measurement)", None, partial(_ce_joins, nation)),
    )


def _euro_checks(nation: euro_data.EuroNation) -> tuple[Check, ...]:
    """A euro-area nation's checks (batch 14.3, ``euro_data``), named by its key ("fred_fr10"): its yield, mortgages, debt, GDP, interest, levels, population, prices, balance of payments, and its series against other sources. The policy rates are Germany's (the euro area's)."""
    key, adjective = nation.key, nation.adjective
    components = partial(euro_data.fetch_components, nation)
    return (
        *((Check(f"{nation.daily_source}_{key}", f"{euro_data.daily_source_name(nation)} {adjective} daily yields, "
                 f"{', '.join(nation.daily_yields)}", BPSTAT_WEEKLY if nation.daily_source == euro_data.BPSTAT_BAKED_SOURCE
                 else DAILY, partial(_daily_yields, nation)),) if nation.daily_yields else
          (Check(f"est_{key}10", f"Eurostat {euro_data.CONVERGENCE_YIELD_DATASET} {adjective} 10-year (convergence criterion, monthly average)",
                 MONTHLY, partial(_euro_yields, nation)),) if nation.convergence_yield else
          (Check(f"fred_{key}10", f"FRED {nation.yield_series['10-Year']} {adjective} 10-year (OECD, monthly average)", MONTHLY,
                 partial(_euro_yields, nation)),)),
        *(Check(f"ecb_{key}_mortgage{_EURO_BAND_NAMES[term][0]}", f"ECB MIR {adjective} housing loans, {_EURO_BAND_NAMES[term][1]}", MONTHLY,
                _rate(partial(rates.mortgage_rate, term, key))) for term in rates.EURO_MORTGAGE_SERIES.get(key, {})),
        *((Check(f"ecb_{key}_debt_annual", f"ECB GFS {adjective} debt, year-ends (before 2000)", None, partial(_euro_annual_debt, nation)),)
          if nation.ecb_annual_debt is not None else ()),
        Check(f"est_{key}_debt", f"Eurostat gov_10q_ggdebt {adjective} debt (quarterly)", QUARTERLY, _de_column(partial(euro_data.fetch_debt, nation), nation.debt_column)),
        Check(f"est_{key}_gdp", f"Eurostat namq_10_gdp {adjective} GDP (four-quarter sums)", QUARTERLY, _de_column(partial(euro_data.fetch_gdp, nation), GDP_COLUMN)),
        Check(f"est_{key}_interest", f"Eurostat gov_10q_ggnfa {adjective} interest (four-quarter sums)", QUARTERLY,
              _de_column(partial(euro_data.fetch_interest, nation), nation.interest_column)),
        Check(f"est_{key}_central", f"Eurostat S1311 {adjective} central government debt", QUARTERLY, _de_column(components, component_column("debt", "f"), components="fm")),
        Check(f"est_{key}_local", f"Eurostat S1313 {adjective} local debt", QUARTERLY, _de_column(components, component_column("debt", "m"), components="fm")),
        Check(f"est_{key}_int_central", f"Eurostat gov_10q_ggnfa S1311 {adjective} central government interest (four-quarter sums)" if nation.levels_by_quarter else
              f"Eurostat gov_10a_main S1311 {adjective} central government interest (yearly)", QUARTERLY if nation.levels_by_quarter else ANNUAL,
              _de_column(components, component_column("interest", "f"), components="fm")),
        Check(f"est_{key}_population", f"Eurostat namq_10_pe {adjective} population", QUARTERLY, partial(_euro_population, nation)),
        Check(f"est_{key}_cpi", f"Eurostat prc_hicp_minr {adjective} harmonised consumer prices, 12-month rise (--inflation)", PRICES,
              _rate(partial(rates.inflation_rate, key))),
        *((Check(f"fred_{key}_cpi", f"FRED {nation.cpi_history_series} {adjective} national consumer prices before 1996 (stopped, baked)", None,
                 partial(_euro_cpi_history, nation)),) if nation.cpi_history_series is not None else ()),
        Check(f"est_{key}_bop", f"Eurostat {nation.payments_dataset} {adjective} current account credits and debits (four-quarter sums, --payments)", QUARTERLY,
              partial(_euro_payments, nation)),
        Check(f"est_{key}_bop_months", f"Eurostat bop_c6_m {adjective} balance of payments each month (the quarters after bop_c6_q's last)",
              None if set(payments.EURO_PAYMENTS_ITEMS.values()) <= set(de_data.EURO_MONTHS_MISSING.get(nation.geo, ())) else MONTHLY,
              partial(_euro_payments_months, nation)),
        Check(f"{key}_joins", f"{adjective} series against another source of the same figures (a measurement)", None, partial(_euro_joins, nation)),
    )


# Japan (batch 14.3, decision 190, ``jp_data``): its own sources.
_JP_TERMS = tuple(term for term, column in YIELD_TERMS.items() if column in jp_data.JP_YIELD_COLUMNS)


def _jp_yields(config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    frame = jp_data.fetch_yields(replace(config, yield_terms=_JP_TERMS))
    columns = tuple(jp_data.JP_YIELD_COLUMNS)
    return _last(_all_yields(frame, columns)), ", ".join(f"{column} {frame[column].dropna().iloc[-1]:.3f}" for column in columns)


def _jp_column(fetch: Callable[[PlotConfig], pd.DataFrame | None], column: str, *, components: str = "",
               aggregates: tuple[str, ...] = DEFAULT_DEBT_AGGREGATES) -> Callable[[PlotConfig], tuple[pd.Timestamp | None, str]]:
    """One of Japan's macro curves, through its own fetcher; the note gives its newest value."""

    def run(config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
        frame = fetch(replace(config, components=components, debt_aggregates=aggregates))
        series = None if frame is None or column not in frame.columns else frame[column].dropna()
        if series is None or series.empty:
            return None, "no values"
        return _last(series), f"¥{series.iloc[-1] / 1e12:,.1f} trillion, from {series.index[0]:%Y-%m-%d}"

    return run


def _jp_population(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    people = jp_data.fetch_population()
    return _last(people), f"{people.iloc[-1] / 1e6:.2f} million, from {people.index[0]:%Y-%m-%d}; a year dated by its middle"


def _jp_payments(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    frame = payments.fetch_payments("jp", "current").set_index("DATE")
    credits, debits = frame.iloc[:, 0], frame.iloc[:, 1]
    return _last(frame), (f"credits ¥{credits.iloc[-1] / 1e12:,.1f} trillion, debits ¥{debits.iloc[-1] / 1e12:,.1f} trillion "
                          f"over the twelve months to {frame.index[-1]:%Y-%m-%d}, from {frame.index[0]:%Y-%m-%d}")


def _face_value_ratios(face_code: str, market_code: str, own: pd.Series, name: str) -> str:
    """The BIS's debt at face value and at market value (FRED, billions) over the chart's own line at market value (``own``), at the first and the last quarter all have (batch 54.37)."""
    face, market = us_data.fred_quarter_ends(face_code, 1e9), fetch_fred_csv(market_code).set_index("DATE")[market_code].dropna() * 1e9
    market.index = pd.DatetimeIndex(market.index) + pd.offsets.QuarterEnd(0)
    common = face.index.intersection(market.index).intersection(own.index)
    ends = "; ".join(f"{day:%Y-%m-%d} {face[day] / own[day]:.3f} and {market[day] / own[day]:.3f}" for day in (common[0], common[-1]))
    return f"debt at face and at market value ({face_code}, {market_code}) over {name}: {ends}"


def _jp_joins(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    """Japan's series against another source of the same figures (batch 14.3): a note, not a pass or fail.

    The Ministry's 10-year, each month's average, against the OECD's monthly
    10-year on FRED; the flow of funds' March figures against its first
    quarters; central, local and the social security funds against general
    government; the balance of payments' credits less debits against the
    Bank's current account balance.
    """
    notes = []
    code = "IRLTLT01JPM156N"
    oecd = fetch_fred_csv(code).set_index("DATE")[code].dropna()
    oecd.index = pd.DatetimeIndex(oecd.index).strftime("%Y-%m")
    daily = jp_data.mof_yields()["10Y"].dropna()
    months = daily.groupby(daily.index.strftime("%Y-%m")).mean().iloc[:-1]  # the month under way is not yet whole
    both = oecd.index.intersection(months.index)
    gap = (oecd[both] - months[both]).abs()
    notes.append(f"10-year: the Ministry's daily, each month's average, less FRED {code} (the OECD's), mean {gap.mean():.3f}, "
                 f"largest {gap.max():.3f} ({gap.idxmax()}), {len(both)} months, {both[0]} to {both[-1]}")
    for sector, name in (("0", "general government"),):
        quarterly = sum(jp_data.boj_series("FF", f"FOF_FFAS42{sector}L{item}", revised=True) for item in jp_data.FF_ITEMS)
        annual = sum(baked.read_series(jp_data.BOJ_BAKED_SOURCE, f"FOF_FFYS42{sector}L{item}") for item in jp_data.FF_ITEMS)
        common = quarterly.index.intersection(annual.index)
        notes.append(f"debt of {name}: the March figures against the first quarters, largest gap "
                     f"{(annual[common] / quarterly[common] - 1).abs().max():.1e} over {len(common)} years")
    parts = jp_data.boj_download("FF", [f"FOF_FFAS42{sector}L{item}" for sector in "0123" for item in jp_data.FF_ITEMS])
    total = parts["FOF_FFAS420L200"] + parts["FOF_FFAS420L300"]
    levels = sum(parts[f"FOF_FFAS42{sector}L{item}"].reindex(total.index).fillna(0.0) for sector in "123" for item in jp_data.FF_ITEMS)
    notes.append(f"debt: central, local and the social security funds over general government, largest gap "
                 f"{(levels / total - 1).abs().max():.1e} over {len(total)} quarters")
    notes.append(_face_value_ratios(jp_data.JP_FACE_VALUE_DEBT_SERIES, "QJPGAMXDCA", total * 1e8, "the flow of funds"))
    flows = jp_data.boj_download(jp_data.BOJ_PAYMENTS_DB, sorted({*jp_data.BOJ_PAYMENTS["current"][0], *jp_data.BOJ_PAYMENTS["current"][1], "BPBP6JYNCB"}))
    credit_codes, debit_codes = jp_data.BOJ_PAYMENTS["current"]
    balance = sum(flows[code] for code in credit_codes) - sum(flows[code] for code in debit_codes)
    gap = (balance - flows["BPBP6JYNCB"]).dropna().abs()
    notes.append(f"payments: credits less debits against the current account balance, largest gap {gap.max():.2f} "
                 f"(100 million yen) over {len(gap)} months")
    return None, "; ".join(notes)


# Australia (batch 14.3, decision 195, ``au_data``): its own sources.
_AU_TERMS = tuple(term for term, column in YIELD_TERMS.items() if column in au_data.AU_YIELD_COLUMNS)


def _au_yields(config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    frame = au_data.fetch_yields(replace(config, yield_terms=_AU_TERMS))
    columns = tuple(au_data.AU_YIELD_COLUMNS)
    return _last(_all_yields(frame, columns)), ", ".join(f"{column} {frame[column].dropna().iloc[-1]:.3f}" for column in columns)


def _au_column(fetch: Callable[[PlotConfig], pd.DataFrame | None], column: str, *, components: str = "",
               aggregates: tuple[str, ...] = DEFAULT_DEBT_AGGREGATES) -> Callable[[PlotConfig], tuple[pd.Timestamp | None, str]]:
    """One of Australia's macro curves, through its own fetcher; the note gives its newest value."""

    def run(config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
        frame = fetch(replace(config, components=components, debt_aggregates=aggregates))
        series = None if frame is None or column not in frame.columns else frame[column].dropna()
        if series is None or series.empty:
            return None, "no values"
        return _last(series), f"A${series.iloc[-1] / 1e9:,.1f} billion, from {series.index[0]:%Y-%m-%d}"

    return run


def _au_population(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    people = au_data.fetch_population()
    return _last(people), f"{people.iloc[-1] / 1e6:.2f} million, from {people.index[0]:%Y-%m-%d}; each quarter's end, June 30 before 1981-Q3"


def _au_payments(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    frame = payments.fetch_payments("au", "current").set_index("DATE")
    credits, debits = frame.iloc[:, 0], frame.iloc[:, 1]
    return _last(frame), (f"credits A${credits.iloc[-1] / 1e9:,.1f} billion, debits A${debits.iloc[-1] / 1e9:,.1f} billion "
                          f"over the four quarters to {frame.index[-1]:%Y-%m-%d}, from {frame.index[0]:%Y-%m-%d}")


def _au_joins(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    """Australia's series against another source of the same figures (batch 14.3): a note, not a pass or fail.

    The Reserve Bank's 10-year, each month's average of its daily yields,
    against the OECD's monthly 10-year on FRED; the two levels against
    general government's debt; the balance of payments' credits less debits
    against the ABS's current account balance; the quarterly consumer price
    index against the monthly one where both are; FRED's population against
    the ABS's June figures.
    """
    notes = []
    code = "IRLTLT01AUM156N"
    oecd = fetch_fred_csv(code).set_index("DATE")[code].dropna()
    oecd.index = pd.DatetimeIndex(oecd.index).strftime("%Y-%m")
    current = au_data.rba_frame("f2")
    daily = au_data.rba_daily("FCMYGBAG10D", current).dropna()
    months = daily.groupby(daily.index.strftime("%Y-%m")).mean().iloc[:-1]  # the month under way is not yet whole
    both = oecd.index.intersection(months.index)
    gap = (oecd[both] - months[both]).abs()
    notes.append(f"10-year: the Reserve Bank's daily, each month's average, less FRED {code} (the OECD's), mean {gap.mean():.3f}, "
                 f"largest {gap.max():.3f} ({gap.idxmax()}), {len(both)} months, {both[0]} to {both[-1]}")
    total = au_data.sheet_sum("debt")
    levels = (au_data.sheet_sum("debt_f") + au_data.sheet_sum("debt_n")).reindex(total.index)
    ratio = (levels / total - 1).dropna()
    notes.append(f"debt: the national and state and local levels over general government, {ratio.min():+.2%} to {ratio.max():+.2%} "
                 f"over {len(ratio)} quarters (each level consolidated within itself)")
    notes.append(_face_value_ratios(au_data.AU_FACE_VALUE_DEBT_SERIES, "QAUGAMXDCA", total, "the ABS's"))
    credits, debits = au_data.payments_quarters("current")
    balance_key = au_data.abs_payments_key("100")
    balance = au_data.abs_download(au_data.ABS_PAYMENTS_FLOW, balance_key)[au_data.abs_code(au_data.ABS_PAYMENTS_FLOW, balance_key)]
    gap = (credits - debits - balance).dropna().abs()
    notes.append(f"payments: credits less debits against the current account balance, largest gap A${gap.max() / 1e6:,.0f} million "
                 f"over {len(gap)} quarters")
    quarterly = baked.read_series(au_data.ABS_BAKED_SOURCE, au_data.abs_code(*au_data.ABS_CPI_QUARTERLY))
    monthly = au_data.abs_series(*au_data.ABS_CPI_MONTHLY, revised=False)
    means = monthly.groupby(monthly.index.to_period("Q")).agg(["mean", "count"])
    means = means.loc[means["count"] == 3, "mean"]
    means.index = means.index.to_timestamp(how="end").normalize()
    common = quarterly.index.intersection(means.index)
    ratio = quarterly[common] / means[common]
    notes.append(f"consumer prices: the quarterly index over the monthly one's quarters, {ratio.min():.4f} to {ratio.max():.4f} "
                 f"over {len(common)} quarters")
    code = au_data.AU_POPULATION_SERIES
    world = fetch_fred_csv(code).set_index("DATE")[code].dropna()
    world.index = pd.DatetimeIndex(world.index) + pd.DateOffset(months=5, days=29)
    june = au_data.abs_series(*au_data.ABS_POPULATION, revised=True)
    common = world.index.intersection(june.index)
    gap = (world[common] / june[common] - 1).abs()
    notes.append(f"population: FRED {code} over the ABS's June figure, largest gap {gap.max():.1e} over {len(common)} years")
    return None, "; ".join(notes)


def _au_checks() -> tuple[Check, ...]:
    """Australia's checks (batch 14.3, ``au_data``): its yields, cash rates, debt and levels, interest, GDP, balance of payments, prices, population, and its series against other sources."""
    return (
        Check("rba_au", "Reserve Bank of Australia table F2, Australian Government bond yields, 2 3 5 10 years", RBA_WEEKLY, _au_yields),
        Check("rba_au_target", "Reserve Bank of Australia cash rate target (daily; the policy rate)", DAILY, _rate(rates.au_policy_target)),
        Check("rba_au_interbank", "Reserve Bank of Australia interbank overnight cash rate (daily; the market's)", DAILY, _rate(rates.au_policy_market)),
        Check("fred_au_debt", "FRED QAUGANXDCA Australian general government debt at face value (the BIS's, quarterly)", BIS_CREDIT,
              _au_column(au_data.fetch_debt, AU.debt_column)),
        Check("abs_au_debt", "ABS financial accounts, general government loans and debt securities at market value (quarterly, its bake)", QUARTERLY,
              _au_column(au_data.fetch_debt, AU.market_debt_column, aggregates=("market",))),
        Check("abs_au_national", "ABS financial accounts, national government (its bake)", QUARTERLY,
              _au_column(au_data.fetch_components, component_column("debt", "f"), components="fn")),
        Check("abs_au_state_local", "ABS financial accounts, state and local government (its bake)", QUARTERLY,
              _au_column(au_data.fetch_components, component_column("debt", "n"), components="fn")),
        Check("abs_au_interest", "ABS national accounts, general government interest payable on debt (four quarters, its bake)", QUARTERLY,
              _au_column(au_data.fetch_interest, AU.interest_column)),
        Check("abs_au_gdp", "ABS GDP at current prices (four quarters' sums)", QUARTERLY, _au_column(au_data.fetch_gdp, GDP_COLUMN)),
        Check("abs_au_bop", "ABS balance of payments, current account credits and debits (four quarters' sums, --payments)", QUARTERLY, _au_payments),
        Check("abs_au_cpi", "ABS Australian consumer prices, 12-month rise (--inflation)", PRICES, _rate(partial(rates.inflation_rate, "au"))),
        Check("abs_au_population", "ABS estimated resident population (quarterly; FRED's World Bank figures before 1981)", ABS_POPULATION, _au_population),
        Check("au_joins", "Australian series against another source of the same figures (a measurement)", None, _au_joins),
    )


def _jp_checks() -> tuple[Check, ...]:
    """Japan's checks (batch 14.3, ``jp_data``): its yields, call rate, debt and levels, GDP, balance of payments, prices, population, and its series against other sources."""
    return (
        Check("mof_jp", "Ministry of Finance Japanese daily yields, 1 2 3 5 7 10 20 30 years", DAILY, _jp_yields),
        Check("boj_jp_call", "Bank of Japan uncollateralized overnight call rate (daily; the policy rate)", DAILY, _rate(rates.jp_policy_target)),
        Check("fred_jp_debt", "FRED QJPGANXDCA Japanese general government debt at face value (the BIS's, quarterly; March figures before)", BIS_CREDIT,
              _jp_column(jp_data.fetch_debt, JP.debt_column)),
        Check("boj_jp_debt", "Bank of Japan flow of funds, general government loans and debt securities at market value (quarterly)", QUARTERLY,
              _jp_column(jp_data.fetch_debt, JP.market_debt_column, aggregates=("market",))),
        Check("boj_jp_central", "Bank of Japan flow of funds, central government", QUARTERLY,
              _jp_column(jp_data.fetch_components, component_column("debt", "f"), components="fm")),
        Check("boj_jp_local", "Bank of Japan flow of funds, local governments", QUARTERLY,
              _jp_column(jp_data.fetch_components, component_column("debt", "m"), components="fm")),
        Check("fred_jp_gdp", "FRED JPNNGDP Japanese GDP (the mean of four quarters' annual rates)", QUARTERLY, _jp_column(jp_data.fetch_gdp, GDP_COLUMN)),
        Check("boj_jp_bop", "Bank of Japan BP01 current account credits and debits (twelve-month sums, --payments)", MONTHLY, _jp_payments),
        Check("imf_jp_cpi", "IMF Japanese consumer prices, 12-month rise (--inflation)", PRICES, _rate(partial(rates.inflation_rate, "jp"))),
        Check("fred_jp_population", "FRED POPTOTJPA647NWDB Japanese population (yearly, midyear)", ANNUAL, _jp_population),
        Check("jp_joins", "Japanese series against another source of the same figures (a measurement)", None, _jp_joins),
    )


# India (batch 14.3, decision 264, ``in_data``): its own sources.
def _in_yields(config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    frame = in_data.fetch_yields(replace(config, yield_terms=("10y",), start=TODAY - pd.DateOffset(years=1)))
    values = frame["10-Year"].dropna()
    return _last(values), f"10-Year {values.iloc[-1]:.3f}"


def _in_column(fetch: Callable[[PlotConfig], pd.DataFrame | None], column: str) -> Callable[[PlotConfig], tuple[pd.Timestamp | None, str]]:
    """One of India's macro curves, through its own fetcher; the note gives its newest value."""

    def run(config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
        frame = fetch(config)
        series = None if frame is None or column not in frame.columns else frame[column].dropna()
        if series is None or series.empty:
            return None, "no values"
        return _last(series), f"INR {series.iloc[-1] / 1e12:,.1f} trillion, from {series.index[0]:%Y-%m-%d}"

    return run


def _in_rates_note(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    """The two parts of India's policy rate, each with its days: the BIS's, then the Reserve Bank's weeks."""
    bank, repo = in_data.policy_rates()
    return _last(repo), (f"Bank Rate {bank.index[0]:%Y-%m-%d} to {bank.index[-1]:%Y-%m-%d} ({bank.iloc[-1]:g} %), "
                         f"repo rate {repo.index[0]:%Y-%m-%d} ({repo.iloc[0]:g} %) to {repo.index[-1]:%Y-%m-%d} ({repo.iloc[-1]:g} %)")


def _in_population(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    people = in_data.fetch_population()
    return _last(people), f"{people.iloc[-1] / 1e6:,.1f} million, from {people.index[0]:%Y-%m-%d}; a year dated by its middle"


def _in_payments(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    frame = payments.fetch_payments("in", "current").set_index("DATE")
    credits, debits = frame.iloc[:, 0], frame.iloc[:, 1]
    return _last(frame), (f"credits INR {credits.iloc[-1] / 1e12:,.1f} trillion, debits {debits.iloc[-1] / 1e12:,.1f} trillion "
                          f"over the four quarters to {frame.index[-1]:%Y-%m-%d}, from {frame.index[0]:%Y-%m-%d}")


def _in_baked(code: str, unit: float = 1.0, words: str = "%") -> Callable[[PlotConfig], tuple[pd.Timestamp | None, str]]:
    """One of the Reserve Bank of India's series as the program holds it: this check asks the Bank nothing, as no drawing does."""

    def run(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
        values = in_data.rbi_series(code)
        return _last(values), f"{values.iloc[-1] / unit:,.2f} {words}, from {values.index[0]:%Y-%m-%d}, {len(values)} figures (baked)"

    return run


def _in_rbi_left_alone(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    """India's whole chart prepared, live: what it asked, none of it the Reserve Bank of India's; one that is, is a failure."""
    whole = cli.parse_args(["--no-gui", "--na:in", "-s:2021", "--y:1,2,3,5,7,10,20,30", "--policy:target,market", "--mortgages", "--inflation", "--debt", "--gdp",
                            "--interest", "--pay", "-p"])
    asked: list[str] = []
    kept = http.log_download
    http.log_download = lambda url, began=None: (asked.append(url), kept(url, began))[1]
    try:
        plotting.prepare_in(plotting.chart_config(plotting.resolve_start(whole), "in"))
    finally:
        http.log_download = kept
    if any("rbi.org.in" in url for url in asked):
        raise AssertionError(f"a drawing asked the Reserve Bank of India: {asked}")
    return None, f"{len(asked)} downloads for India's whole chart, none of the Reserve Bank's"


def _in_joins(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    """India's series where two are joined, and against another source of the same figures (batch 14.3, decision 264): a note, not a pass or fail.

    The older 10-year against the newer over the months both have, and each
    against the Reserve Bank's month-end one; the older
    GDP over the newer, their trailing years to each March to 2020; the debt's
    four changes in each fiscal year, which a straight line makes equal; the
    balance of payments' credits less debits against the IMF's current account
    balance.
    """
    notes = []
    newer, older = us_data.fred_rates(in_data.IN_YIELD_SERIES["10-Year"]), us_data.fred_rates(in_data.IN_OLDER_YIELD_SERIES)
    gap = (newer - older).dropna()
    notes.append(f"the OECD's 10-year less the older rate, {gap.iloc[:12].mean():+.3f} over the first 12 months, {gap.abs().mean():.3f} apart on average, "
                 f"{gap.abs().max():.2f} at most ({gap.abs().idxmax():%Y-%m}), {len(gap)} months")
    month_end = in_data.rbi_series(in_data.RBI_YIELD_SERIES["10-Year"])
    joined, since = (older - month_end).dropna().loc["2005-01":"2005-03"], (newer - month_end).dropna()
    notes.append(f"the older rate less the Reserve Bank's month-end 10-year, {joined.mean():+.3f} over 2005-01 to 03; the OECD's, "
                 f"{since.abs().mean():.3f} apart on average, {since.abs().max():.2f} at most ({since.abs().idxmax():%Y-%m}), {len(since)} months")
    sums = [us_data.fred_quarter_ends(code, unit).rolling(4).sum().dropna() for code, unit in ((in_data.IN_OLDER_GDP_SERIES, 1.0), (in_data.IN_GDP_SERIES, 1e6))]
    ratio = (sums[0] / sums[1]).dropna()
    marches = ratio.loc[(ratio.index.month == 3) & (ratio.index <= "2020-03-31")]
    notes.append(f"GDP: the older series over the newer, trailing years to {len(marches)} Marches, {marches.min():.5f} to {marches.max():.5f} "
                 f"({in_data.OLDER_GDP_OVER} taken); at the join {ratio.iloc[0]:.5f}")
    changes = us_data.fred_quarter_ends(in_data.IN_DEBT_SERIES, 1e9).diff().dropna()
    years = changes.groupby(changes.index.to_period("Q-MAR").qyear)
    spread = ((years.max() - years.min()) / years.mean())[years.count() == 4]
    notes.append(f"debt: the four changes of a fiscal year equal to {spread.max():.1e} of themselves in {len(spread)} years")
    flows = imf_data.imf_frame(imf_data.IMF_BOP_FLOW, list(imf_data.imf_payments_keys("IND")))
    balance = imf_data.imf_download(imf_data.IMF_BOP_FLOW, ["IND.NETCD_T.CAB.USD.Q"])["IND.NETCD_T.CAB.USD.Q"]
    gap = (sum(flows[f"IND.CD_T.{item}.USD.Q"] - flows[f"IND.DB_T.{item}.USD.Q"] for item in imf_data.IMF_PAYMENTS_ITEMS["current"]) - balance).dropna().abs()
    notes.append(f"payments: credits less debits against the current account balance, largest gap ${gap.max() / 1e6:,.1f} million over {len(gap)} quarters")
    return None, "; ".join(notes)


def _in_checks() -> tuple[Check, ...]:
    """India's checks (batch 14.3, decision 264, ``in_data``): its yields, policy rate and call rate, debt, GDP, interest, levels, housing loans, balance of payments, prices, population, and where its series are joined; the Reserve Bank of India's as baked, and that a drawing asks it nothing."""
    return (
        Check("fred_in10", "FRED INDIRLTLT01STM Indian 10-year (OECD, monthly average)", MONTHLY, _in_yields),
        Check("bis_in_policy", "BIS WS_CBPOL D.IN, India's Bank Rate and repo rate (daily), then the Reserve Bank's weeks (baked)", RBI_WEEKLY, _in_rates_note),
        *(Check(f"rbi_in_{code.lower().replace('.', '_')}", f"Reserve Bank of India {code}, as baked", RBI_HANDBOOK_MONTHS, _in_baked(code))
          for code in (*in_data.RBI_YIELD_SERIES.values(), in_data.RBI_CALL_RATE)),
        *(Check(f"rbi_in_{code.lower().replace('.', '_')}", f"Reserve Bank of India {code}, fiscal years at 31 March, as baked", RBI_HANDBOOK_YEARS,
                _in_baked(code, 1e12, "trillion rupees")) for code in (*in_data.RBI_INTEREST_SERIES.values(), *in_data.RBI_DEBT_SERIES.values())),
        Check("rbi_in_housing", "Reserve Bank of India, rate on fresh housing loans, as baked", RBI_MONTHLY, _in_baked(in_data.RBI_HOUSING_LOANS)),
        Check("rbi_in_alone", "the Reserve Bank of India asked nothing by India's chart", None, _in_rbi_left_alone),
        Check("fred_in_debt", "FRED QINGANXDCA Indian general government debt at face value (the BIS's, quarterly)", BIS_CREDIT,
              _in_column(in_data.fetch_debt, IN.debt_column)),
        Check("fred_in_gdp", "FRED NGDPNSAXDCINQ Indian GDP (four quarters' sums; the OECD's to 2004)", QUARTERLY, _in_column(in_data.fetch_gdp, GDP_COLUMN)),
        Check("imf_in_bop", "IMF BOP Indian current account credits and debits (four quarters' sums in rupees, --payments)", QUARTERLY, _in_payments),
        Check("imf_in_cpi", "IMF Indian consumer prices, 12-month rise (--inflation)", PRICES, _rate(partial(rates.inflation_rate, "in"))),
        Check("fred_in_population", "FRED POPTOTINA647NWDB Indian population (yearly, midyear)", ANNUAL, _in_population),
        Check("in_joins", "Indian series where two are joined, and another source of the same figures (a measurement)", None, _in_joins),
    )


# China (batch 14.3, decisions 271 and 272, ``cn_data``): its own sources.
def _cn_baked(read: Callable[[], pd.Series], unit: float = 1.0, words: str = "%") -> Callable[[PlotConfig], tuple[pd.Timestamp | None, str]]:
    """One of the Ministry of Finance's or the World Bank's series as the program holds it: this check asks neither anything, as no drawing does."""

    def run(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
        values = read()
        return _last(values), f"{values.iloc[-1] / unit:,.2f} {words}, from {values.index[0]:%Y-%m-%d}, {len(values)} figures (baked)"

    return run


def _cn_column(fetch: Callable[[PlotConfig], pd.DataFrame | None], column: str, **chosen) -> Callable[[PlotConfig], tuple[pd.Timestamp | None, str]]:
    """One of China's macro curves, through its own fetcher; the note gives its newest value."""

    def run(config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
        frame = fetch(replace(config, **chosen))
        series = None if frame is None or column not in frame.columns else frame[column].dropna()
        if series is None or series.empty:
            return None, "no values"
        return _last(series), f"CNY {series.iloc[-1] / 1e12:,.1f} trillion, from {series.index[0]:%Y-%m-%d}"

    return run


def _cn_rates_note(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    """The two parts of what the BIS gives as China's policy rate, two one-year lending rates, each with its days."""
    benchmark, prime = cn_data.lending_rates()
    return _last(prime), (f"benchmark lending rate {benchmark.index[0]:%Y-%m-%d} to {benchmark.index[-1]:%Y-%m-%d} ({benchmark.iloc[-1]:g} %), "
                          f"loan prime rate {prime.index[0]:%Y-%m-%d} ({prime.iloc[0]:g} %) to {prime.index[-1]:%Y-%m-%d} ({prime.iloc[-1]:g} %)")


def _cn_population(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    people = cn_data.fetch_population()
    return _last(people), f"{people.iloc[-1] / 1e6:,.1f} million, from {people.index[0]:%Y-%m-%d}; a year dated by its middle"


def _cn_payments(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    frame = payments.fetch_payments("cn", "current").set_index("DATE")
    credits, debits = frame.iloc[:, 0], frame.iloc[:, 1]
    return _last(frame), (f"credits CNY {credits.iloc[-1] / 1e12:,.1f} trillion, debits {debits.iloc[-1] / 1e12:,.1f} trillion "
                          f"over the four quarters to {frame.index[-1]:%Y-%m-%d}, from {frame.index[0]:%Y-%m-%d}")


def _cn_left_alone(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    """China's whole chart prepared, live: what it asked, none of it the Ministry of Finance's or the World Bank's; one that is, is a failure."""
    whole = ["--no-gui", "--na:cn", "-s:2006", "--y:3m,6m,1,2,3,5,7,10,30", "--policy", "--inflation", "--debt", "--agg:gross,imf", "--gdp", "--interest", "--pay", "-p"]
    asked: list[str] = []
    kept = http.log_download
    http.log_download = lambda url, began=None: (asked.append(url), kept(url, began))[1]
    try:
        for line in (whole, [*whole, "--debt:fm"]):
            plotting.prepare_cn(plotting.chart_config(plotting.resolve_start(cli.parse_args(line)), "cn"))
    finally:
        http.log_download = kept
    if any(host in url for url in asked for host in ("mof.gov.cn", "chinabond.com.cn", "worldbank.org")):
        raise AssertionError(f"a drawing asked a source the bake alone may ask: {asked}")
    return None, f"{len(asked)} downloads for China's whole chart, none of the Ministry of Finance's or the World Bank's"


def _cn_joins(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    """China's series where two are joined, and against another source of the same figures (batch 14.3, decisions 271 and 272): a note, but for the figures typed by hand, which fail the check where the IMF's or the World Bank's differ.

    The general budgets' interest of the year both the IMF and the statistical
    yearbook have; central government's debt typed against the World Bank's,
    where that has come since; the month the IMF's index of consumer prices has
    wrong; the lending rate across the BIS's missing month and at its join; the
    IMF's estimate of the debt over the official one at each year's end; the
    balance of payments' credits less debits against the IMF's current account
    balance.
    """
    notes, wrong = [], []
    for letter, key in cn_data.CN_INTEREST_KEYS.items():
        imf = imf_data.imf_download(imf_data.IMF_OPERATIONS_FLOW, [key])[key].dropna()
        for year, levels in cn_data.BUDGET_INTEREST_TYPED.items():
            day = pd.Timestamp(year, 12, 31)
            if day in imf.index:
                gap = sum(levels[letter]) * 1e8 / imf[day] - 1
                notes.append(f"interest of {year}, level {letter}: the yearbook's over the IMF's {gap:+.1e}")
                wrong += [notes[-1]] if abs(gap) > 1e-4 else []
    central = baked.read_series(cn_data.QPSD_BAKED_SOURCE, cn_data.CENTRAL_DEBT_CODE).dropna()
    for day, value in cn_data.CENTRAL_DEBT_TYPED.items():
        here = pd.Timestamp(day)
        notes.append(f"central government's debt of {day}, typed: " + (f"the World Bank's now over it {central[here] / value - 1:+.1e}" if here in central.index else "still none of the World Bank's"))
        wrong += [notes[-1]] if here in central.index and abs(central[here] / value - 1) > 1e-3 else []
    index = imf_data.imf_monthly_download(cn_data.CN_CPI_KEY).dropna()
    month = cn_data.CPI_WRONG_MONTH
    rose = index[month] / index[month - pd.DateOffset(months=1)] - 1
    mended = cn_data.with_wrong_month_mended(index)[month] != index[month]
    notes.append(f"consumer prices of {month:%Y-%m}: {rose:+.2%} on the month in the IMF's index, +0.6% published, " + ("mended" if mended else "the IMF's own: the mending may go"))
    benchmark, prime = cn_data.lending_rates()
    gaps = prime.index.to_series().diff()
    after = gaps.idxmax()
    notes.append(f"lending rate: {benchmark.iloc[-1]:g} % to {prime.iloc[0]:g} % at {prime.index[0]:%Y-%m-%d}; the longest stretch without a day {gaps.max().days} days, to {after:%Y-%m-%d}, "
                 f"{prime.loc[: after - pd.Timedelta(days=1)].iloc[-1]:g} % before and {prime[after]:g} % after")
    debts = cn_data.fetch_debt(replace(_config, include_debt=True, debt_aggregates=("gross", "imf")))
    ratio = (debts[CN.second_debt_column] / debts[CN.debt_column]).dropna()
    ratio = ratio.loc[ratio.index.month == 12]
    notes.append(f"debt: the IMF's estimate over the official one at {len(ratio)} year ends, {ratio.min():.2f} to {ratio.max():.2f}, {ratio.iloc[-1]:.2f} at the last")
    flows = imf_data.imf_frame(imf_data.IMF_BOP_FLOW, list(imf_data.imf_payments_keys("CHN")))
    balance = imf_data.imf_download(imf_data.IMF_BOP_FLOW, ["CHN.NETCD_T.CAB.USD.Q"])["CHN.NETCD_T.CAB.USD.Q"]
    gap = (sum(flows[f"CHN.CD_T.{item}.USD.Q"] - flows[f"CHN.DB_T.{item}.USD.Q"] for item in imf_data.IMF_PAYMENTS_ITEMS["current"]) - balance).dropna().abs()
    notes.append(f"payments: credits less debits against the current account balance, largest gap ${gap.max() / 1e6:,.1f} million over {len(gap)} quarters")
    if wrong:
        raise AssertionError("a figure typed by hand differs from its source's: " + "; ".join(wrong))
    return None, "; ".join(notes)


def _cn_checks() -> tuple[Check, ...]:
    """China's checks (batch 14.3, decisions 271 and 272, ``cn_data``): its yields, lending rate, debts, GDP, interest, levels, balance of payments, prices, population, and where its series are joined; the Ministry of Finance's and the World Bank's as baked, and that a drawing asks them nothing."""
    return (
        *(Check(f"mofcn_{code.lower().replace('.', '_')}", f"Ministry of Finance of China {code}, daily, as baked", MOFCN_YIELDS, _cn_baked(partial(cn_data.mofcn_series, code)))
          for code in cn_data.MOFCN_YIELD_SERIES.values()),
        Check("mofcn_debt_local", "Ministry of Finance of China, local governments' debt (quarters' ends), as baked", MOFCN_LOCAL_DEBT,
              _cn_baked(partial(cn_data.mofcn_series, cn_data.MOFCN_LOCAL_DEBT), 1e12, "trillion yuan")),
        Check("mofcn_interest_special", "Ministry of Finance of China, interest on local governments' special debt (yearly), as baked", MOFCN_SPECIAL_INTEREST,
              _cn_baked(partial(cn_data.mofcn_series, cn_data.MOFCN_SPECIAL_INTEREST), 1e12, "trillion yuan")),
        Check("qpsd_cn_central", "World Bank QPSD, China's central government debt (quarterly), as baked, and the quarters typed", CN_OFFICIAL_DEBT,
              _cn_baked(cn_data.central_debt, 1e12, "trillion yuan")),
        Check("cn_alone", "China's Ministry of Finance and the World Bank asked nothing by China's chart", None, _cn_left_alone),
        Check("bis_cn_lending", "BIS WS_CBPOL D.CN, China's one-year lending rates (daily)", BIS_KOREA, _cn_rates_note),
        Check("cn_official_debt", "Chinese official debt, central and local government (quarters' ends)", CN_OFFICIAL_DEBT,
              _cn_column(cn_data.fetch_debt, CN.debt_column, include_debt=True, debt_aggregates=("gross",))),
        Check("fred_cn_debt", "FRED QCNGANXDCA Chinese general government debt, the IMF's estimate (the BIS's, quarterly)", BIS_CREDIT,
              _cn_column(cn_data.fetch_debt, CN.second_debt_column, include_debt=True, debt_aggregates=("imf",))),
        Check("imf_cn_gdp", "IMF QNEA Chinese GDP (four quarters' sums)", QUARTERLY, _cn_column(cn_data.fetch_gdp, GDP_COLUMN)),
        Check("cn_interest", "Chinese interest paid: the IMF's, the yearbook's typed by hand (its new table each autumn) and the ministry's (yearly)", ANNUAL,
              _cn_column(cn_data.fetch_interest, CN.interest_column, include_interest=True)),
        Check("imf_cn_bop", "IMF BOP Chinese current account credits and debits (four quarters' sums in yuan, --payments)", QUARTERLY, _cn_payments),
        Check("imf_cn_cpi", "IMF Chinese consumer prices, 12-month rise (--inflation)", PRICES, _rate(partial(rates.inflation_rate, "cn"))),
        Check("fred_cn_population", "FRED POPTOTCNA647NWDB Chinese population (yearly, midyear)", ANNUAL, _cn_population),
        Check("cn_joins", "Chinese series where two are joined, and the figures typed by hand against their sources (a measurement)", None, _cn_joins),
    )


# Mexico (batch 14.3, ``mx_data``): its own sources.
def _mx_daily(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    """Banco de México's daily series, every one a chart draws, in two requests: each one's newest value; the date the oldest of them."""
    columns = (*mx_data.BILL_YIELDS, *mx_data.BONDS, *mx_data.REAL_BONDS)
    files = [mx_data.BILL_YIELDS.get(column) or mx_data.yield_code(column) for column in columns] + [mx_data.TARGET_RATE, mx_data.FUNDING_RATE]
    with banxico_data.asked_together({code: mx_data.MX_SIE_READ[code] for code in files}):
        read = {column: mx_data._daily_yield(column) for column in columns} | {"target": mx_data.policy_rates(), "TIIE": mx_data.overnight_rates()[1]}
    return min(_last(values) for values in read.values()), "; ".join(f"{name} {values.iloc[-1]:g}" for name, values in read.items())


def _mx_column(fetch: Callable[[PlotConfig], pd.DataFrame | None], column: str, **chosen) -> Callable[[PlotConfig], tuple[pd.Timestamp | None, str]]:
    """One of Mexico's macro curves, through its own fetcher; the note gives its newest value."""

    def run(config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
        frame = fetch(replace(config, **chosen))
        series = None if frame is None or column not in frame.columns else frame[column].dropna()
        if series is None or series.empty:
            return None, "no values"
        return _last(series), f"MXN {series.iloc[-1] / 1e12:,.3f} trillion, from {series.index[0]:%Y-%m-%d}"

    return run


def _mx_population(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    people = mx_data.fetch_population()
    return _last(people), f"{people.iloc[-1] / 1e6:,.1f} million, from {people.index[0]:%Y-%m-%d}; a year dated by its middle"


def _mx_payments(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    frame = payments.fetch_payments("mx", "current").set_index("DATE")
    credits, debits = frame.iloc[:, 0], frame.iloc[:, 1]
    return _last(frame), (f"credits MXN {credits.iloc[-1] / 1e12:,.2f} trillion, debits {debits.iloc[-1] / 1e12:,.2f} trillion "
                          f"over the four quarters to {frame.index[-1]:%Y-%m-%d}, from {frame.index[0]:%Y-%m-%d}")


def _mx_alone(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    """Mexico's whole chart prepared, live: Banco de México asked in two requests at most (none without a token), the World Bank nothing."""
    # From 2023, where every one of its series has begun: an earlier start warns of those that have not, which is no fault of a source.
    whole = ["--no-gui", "--na:mx", "-s:2023", "--y:1m,3m,6m,1,2,3,5,10,20,30,r10,r20,r30", "--policy:target,market", "--mo", "--inflation", "--debt", "--agg:gross,public", "--gdp", "--interest", "--pay", "-p"]
    of_banxico: list[str] = []
    asked: list[str] = []
    kept = http.BANXICO_SESSION.get, http.log_download
    http.BANXICO_SESSION.get = lambda url, **words: (of_banxico.append(url), kept[0](url, **words))[1]
    http.log_download = lambda url, began=None: (asked.append(url), kept[1](url, began))[1]
    try:
        plotting.prepare_mx(plotting.chart_config(cli.parse_args([*whole, f"--e:{pd.Timestamp.today():%Y-%m-%d}"]), "mx"))
    finally:
        http.BANXICO_SESSION.get, http.log_download = kept
    if any("worldbank.org" in url for url in asked):
        raise AssertionError(f"a drawing asked the World Bank, which the bake alone may ask: {asked}")
    if len(of_banxico) > 2:
        raise AssertionError(f"Banco de México asked {len(of_banxico)} times for one chart")
    return None, f"Mexico's whole chart: {len(of_banxico)} requests of Banco de México, none of the World Bank"


def _mx_joins(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    """Mexico's series where two are joined, and against another source of the same figures (batch 14.3): a note, but for what its debts rest on, which fails the check where it is no longer so.

    The World Bank's "budgetary central government" is general government's
    debt less central government's, so the states' and municipalities', to the
    peso, in every quarter; and FRED's "general government" is the World Bank's
    central government. Then the 10-year worked out against the auctions'
    monthly means; the two indexes of prices against each other; GDP by the
    year against four quarters; the overnight rate at its join; the peso's rate
    against FRED's; the balance of payments' credits less debits against the
    IMF's current account.
    """
    general, states = (baked.read_series(mx_data.MX_QPSD_SOURCE, code).dropna() for code in (mx_data.MX_GENERAL_DEBT, mx_data.MX_STATES_DEBT))
    central = qpsd_data.qpsd_download(mx_data.MX_CENTRAL_DEBT)
    apart = (general - central - states).dropna().abs()
    if len(apart) < 74 or apart.max() > 1:
        raise AssertionError(f"the World Bank's BC of Mexico is no longer general government's debt less central government's: {apart.max():,.0f} pesos apart, {len(apart)} quarters")
    federal = us_data.fred_quarter_ends(mx_data.MX_FEDERAL_DEBT_SERIES, 1e9)
    gap = (federal / central - 1).dropna().abs()
    if gap.max() > 1e-3:
        raise AssertionError(f"FRED's debt of Mexico is no longer the federal government's alone: {gap.max():.2%} from the World Bank's central government's at {gap.idxmax():%Y-%m-%d}")
    public = (mx_data._world_bank(mx_data.MX_PUBLIC_DEBT) / general).dropna()
    if public.min() < 1:
        raise AssertionError(f"the public sector's debt of Mexico is less than general government's, which is in it: {public.min():.3f} of it at {public.idxmin():%Y-%m-%d}")
    notes = [f"debt: the public sector's {public.min():.2f} to {public.max():.2f} times general government's, {public.iloc[-1]:.2f} at the last",
             f"debt: general less central is the states' and municipalities' within {apart.max():,.0f} peso in {len(apart)} quarters; FRED's is central's within {gap.max():.1e} in {len(gap)}"]
    ten = baked.read_series(banxico_data.SIE_BAKED_SOURCE, mx_data.yield_code("10-Year"))
    auctions = baked.read_series(banxico_data.SIE_BAKED_SOURCE, mx_data.MONTHLY_YIELDS["10-Year"]).dropna()
    off = (ten.resample("MS").mean() - auctions).dropna().abs()
    notes.append(f"10-year: the months' means of the yields worked out from the auctions', {off.mean():.3f} on average over {len(off)} months, {off.max():.2f} at most ({off.idxmax():%Y-%m})")
    own, imf = baked.read_series(banxico_data.SIE_BAKED_SOURCE, mx_data.CONSUMER_PRICES).dropna(), imf_data.imf_monthly_download(mx_data.MX_CPI_KEY).dropna()
    ratio = (own / imf).dropna()
    notes.append(f"consumer prices: Banco de México's over the IMF's within {(ratio / ratio.iloc[-1] - 1).abs().max():.1e} of one ratio in {len(ratio)} months")
    quarters = imf_data.imf_frame(imf_data.IMF_QUARTERLY_ACCOUNTS_FLOW, [mx_data.MX_GDP_KEY])[mx_data.MX_GDP_KEY].dropna().rolling(4).sum()
    years = baked.read_series(imf_data.IMF_BAKED_SOURCE, mx_data.MX_YEARLY_GDP_KEY).dropna()
    gaps = (quarters / years - 1).dropna()
    notes.append(f"GDP: four quarters over the year's at the join (1993) {gaps.iloc[0]:+.1e}, {gaps.abs().max():.1e} at most to {gaps.index[-1]:%Y}")
    funding, older = (baked.read_series(banxico_data.SIE_BAKED_SOURCE, code).dropna() for code in (mx_data.FUNDING_RATE, mx_data.OLDER_FUNDING_RATE))
    notes.append(f"overnight rate: {older.loc[older.index < funding.index[0]].iloc[-1]:g} % to {funding.iloc[0]:g} % at {funding.index[0]:%Y-%m-%d}, {(funding - older).dropna().abs().mean():.3f} apart on average since")
    pesos = baked.read_series(banxico_data.SIE_BAKED_SOURCE, mx_data.OLDER_PESOS_PER_DOLLAR).dropna()
    fred_pesos = us_data.fred_rates(fx.FX_MXN_PER_USD)
    share = (fred_pesos / pesos - 1).dropna().abs()
    notes.append(f"the peso: FRED's from Banco de México's {share.mean():.2%} on average, {share.max():.1%} at most ({share.idxmax():%Y-%m-%d})")
    flows = imf_data.imf_frame(imf_data.IMF_BOP_FLOW, list(imf_data.imf_payments_keys("MEX")))
    balance = imf_data.imf_download(imf_data.IMF_BOP_FLOW, ["MEX.NETCD_T.CAB.USD.Q"])["MEX.NETCD_T.CAB.USD.Q"]
    gap = (sum(flows[f"MEX.CD_T.{item}.USD.Q"] - flows[f"MEX.DB_T.{item}.USD.Q"] for item in imf_data.IMF_PAYMENTS_ITEMS["current"]) - balance).dropna().abs()
    notes.append(f"payments: credits less debits against the current account balance, largest gap ${gap.max() / 1e6:,.1f} million over {len(gap)} quarters")
    return None, "; ".join(notes)


def _mx_checks() -> tuple[Check, ...]:
    """Mexico's checks (batch 14.3, ``mx_data``): Banco de México's series, read as a drawing reads them (with the token, else as baked), the debts, GDP, the levels' interest, balance of payments, population, and where its series are joined."""
    return (
        Check("sie_mx_daily", "Banco de México, Mexico's yields, target and overnight rate (daily)", DAILY, _mx_daily),
        Check("sie_mx_cpi", "Banco de México SP1 Mexican consumer prices, 12-month rise (--inflation)", PRICES, _rate(partial(rates.inflation_rate, "mx"))),
        Check("sie_mx_mortgage", "Banco de México SF43426 Mexican 15-year mortgage rate offered (monthly)", MX_MORTGAGES, _rate(partial(rates.mortgage_rate, "15", "mx"))),
        Check("sie_mx_interest", "Banco de México SG72 Mexican federal interest (twelve months' sums)", MX_INTEREST,
              _mx_column(mx_data.fetch_interest, MX.interest_column, include_interest=True)),
        Check("qpsd_mx_debt", "World Bank QPSD, Mexico's general government debt (quarterly), as baked", MX_DEBTS, _cn_baked(partial(mx_data._world_bank, mx_data.MX_GENERAL_DEBT), 1e12, "trillion pesos")),
        Check("qpsd_mx_public", "World Bank QPSD, Mexico's public sector's debt (quarterly), as baked", MX_DEBTS,
              _cn_baked(partial(mx_data._world_bank, mx_data.MX_PUBLIC_DEBT), 1e12, "trillion pesos")),
        Check("qpsd_mx_states", "World Bank QPSD, Mexico's states' and municipalities' debt (quarterly), as baked", MX_DEBTS,
              _cn_baked(partial(mx_data._world_bank, mx_data.MX_STATES_DEBT), 1e12, "trillion pesos")),
        Check("fred_mx_debt", "FRED QMXGANXDCA Mexican federal debt (the BIS's, quarterly)", BIS_CREDIT,
              _mx_column(mx_data.fetch_components, component_column("debt", "f"), include_debt=True, include_interest=False, components="f")),
        Check("imf_mx_gdp", "IMF QNEA Mexican GDP (four quarters' sums), its yearly figures before 1993", QUARTERLY, _mx_column(mx_data.fetch_gdp, GDP_COLUMN)),
        Check("imf_mx_states_interest", "IMF GFS_SOO Mexico's states' and municipalities' interest (yearly)", MX_STATES_INTEREST,
              _mx_column(mx_data.fetch_components, component_column("interest", "p"), include_debt=False, include_interest=True, components="p")),
        Check("imf_mx_bop", "IMF BOP Mexican current account credits and debits (four quarters' sums in pesos, --payments)", QUARTERLY, _mx_payments),
        Check("fred_mx_population", "FRED POPTOTMXA647NWDB Mexican population (yearly, midyear)", ANNUAL, _mx_population),
        Check("mx_alone", "Mexico's whole chart: Banco de México asked at most twice, the World Bank nothing", None, _mx_alone),
        Check("mx_joins", "Mexican series where two are joined, and what its debts rest on (a measurement)", None, _mx_joins),
    )


# South Korea (batch 14.3, decision 260, ``kr_data``): its own sources.
def _kr_yields(config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    frame = kr_data.fetch_yields(replace(config, yield_terms=("10y",), start=TODAY - pd.DateOffset(years=1)))
    values = frame["10-Year"].dropna()
    return _last(values), f"10-Year {values.iloc[-1]:.3f}"


def _kr_column(fetch: Callable[[PlotConfig], pd.DataFrame | None], column: str, *, components: str = "") -> Callable[[PlotConfig], tuple[pd.Timestamp | None, str]]:
    """One of South Korea's macro curves, through its own fetcher; the note gives its newest value."""

    def run(config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
        frame = fetch(replace(config, components=components))
        series = None if frame is None or column not in frame.columns else frame[column].dropna()
        if series is None or series.empty:
            return None, "no values"
        return _last(series), f"KRW {series.iloc[-1] / 1e12:,.1f} trillion, from {series.index[0]:%Y-%m-%d}"

    return run


def _kr_population(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    people = kr_data.fetch_population()
    return _last(people), f"{people.iloc[-1] / 1e6:.2f} million, from {people.index[0]:%Y-%m-%d}; a year dated by its middle"


def _kr_payments(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    frame = payments.fetch_payments("kr", "current").set_index("DATE")
    credits, debits = frame.iloc[:, 0], frame.iloc[:, 1]
    return _last(frame), (f"credits KRW {credits.iloc[-1] / 1e12:,.1f} trillion, debits {debits.iloc[-1] / 1e12:,.1f} trillion "
                          f"over the four quarters to {frame.index[-1]:%Y-%m-%d}, from {frame.index[0]:%Y-%m-%d}")


def _kr_joins(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    """South Korea's series against another source of the same figures (batch 14.3, decision 260): a note, not a pass or fail.

    The policy rate's monthly mean against the call rate's; the BIS's debt at
    market value against the IMF's debt securities and loans by level, at each
    year's end; central government's interest against general government's;
    the balance of payments' credits less debits against the IMF's current
    account balance; the won's daily rate against the monthly averages before
    it, each quarter's mean.
    """
    notes = []
    policy, call = kr_data.policy_rates(), kr_data.call_rate()
    means = policy.groupby(policy.index.to_period("M")).mean().iloc[1:]
    gap = (call.set_axis(call.index.to_period("M")) - means).dropna()
    notes.append(f"the call rate less the policy rate's mean over the month, mean {gap.mean():+.3f}, largest {gap.abs().max():.2f} ({gap.abs().idxmax()}), {len(gap)} months")
    debt = us_data.fred_quarter_ends(kr_data.KR_DEBT_SERIES, 1e9)
    levels = sum(kr_data._level_debt(sector) for sector in kr_data.KR_LEVEL_SECTORS.values())
    ratio = (debt.reindex(levels.index) / levels).dropna()
    notes.append(f"debt at market value over the two levels' at nominal value, {ratio.min():.3f} to {ratio.max():.3f} over {len(ratio)} years")
    keys = [f"KOR.{sector}.G2M.G24_T.XDC.A" for sector in ("S13", "S1321")]
    frame = imf_data.imf_frame(imf_data.IMF_OPERATIONS_FLOW, keys).dropna()
    ratio = frame[keys[0]] / frame[keys[1]]
    notes.append(f"interest: general government's over central government's, {ratio.iloc[0]:.3f} in {ratio.index[0]:%Y}, {ratio.min():.3f} to {ratio.max():.3f} since")
    items = imf_data.IMF_PAYMENTS_ITEMS["current"]
    flows = imf_data.imf_frame(imf_data.IMF_BOP_FLOW, [f"KOR.{side}.{item}.USD.Q" for side in imf_data.IMF_PAYMENTS_SIDES for item in items])
    balance = imf_data.imf_download(imf_data.IMF_BOP_FLOW, ["KOR.NETCD_T.CAB.USD.Q"])["KOR.NETCD_T.CAB.USD.Q"]
    gap = (sum(flows[f"KOR.CD_T.{item}.USD.Q"] - flows[f"KOR.DB_T.{item}.USD.Q"] for item in items) - balance).dropna().abs()
    notes.append(f"payments: credits less debits against the current account balance, largest gap ${gap.max() / 1e6:,.1f} million over {len(gap)} quarters")
    daily, months = (us_data.fred_series(code, revised=False).set_index("DATE")[code].dropna().resample("QE").mean() for code in ("DEXKOUS", kr_data.KR_OLDER_WON_SERIES))
    gap = (daily.iloc[1:] / months - 1).dropna().abs()
    notes.append(f"the won: each quarter's mean, daily over monthly, {gap.mean():.2%} apart on average, {gap.max():.2%} at most, over {len(gap)} quarters")
    return None, "; ".join(notes)


def _kr_checks() -> tuple[Check, ...]:
    """South Korea's checks (batch 14.3, decision 260, ``kr_data``): its yield, policy rate and call rate, debt and levels, interest, GDP, balance of payments, prices, population, and its series against other sources."""
    return (
        Check("fred_kr10", "FRED IRLTLT01KRM156N South Korean 10-year (OECD, monthly average)", MONTHLY, _kr_yields),
        Check("bis_kr_policy", "BIS WS_CBPOL D.KR, the Bank of Korea's base rate (daily)", BIS_KOREA, _rate(rates.kr_policy_target)),
        Check("fred_kr_call", "FRED IRSTCI01KRM156N South Korean overnight call rate (OECD, monthly average; the market's)", MONTHLY, _rate(rates.kr_policy_market)),
        Check("fred_kr_debt", "FRED QKRGAMXDCA South Korean general government debt at market value (the BIS's, quarterly)", BIS_CREDIT,
              _kr_column(kr_data.fetch_debt, KR.debt_column)),
        Check("fred_kr_gdp", "FRED NGDPNSAXDCKRQ South Korean GDP (four quarters' sums)", QUARTERLY, _kr_column(kr_data.fetch_gdp, GDP_COLUMN)),
        Check("imf_kr_interest", "IMF GFS_SOO South Korean general government interest payable (yearly)", IMF_YEARLY, _kr_column(kr_data.fetch_interest, KR.interest_column)),
        Check("imf_kr_central", "IMF GFS_BS South Korean central government debt (yearly)", IMF_YEARLY,
              _kr_column(kr_data.fetch_components, component_column("debt", "f"), components="fm")),
        Check("imf_kr_local", "IMF GFS_BS South Korean local government debt (yearly)", IMF_YEARLY,
              _kr_column(kr_data.fetch_components, component_column("debt", "m"), components="fm")),
        Check("imf_kr_bop", "IMF BOP South Korean current account credits and debits (four quarters' sums in won, --payments)", QUARTERLY, _kr_payments),
        Check("imf_kr_cpi", "IMF South Korean consumer prices, 12-month rise (--inflation)", PRICES, _rate(partial(rates.inflation_rate, "kr"))),
        Check("fred_kr_population", "FRED POPTOTKRA647NWDB South Korean population (yearly, midyear)", ANNUAL, _kr_population),
        Check("kr_joins", "South Korean series against another source of the same figures (a measurement)", None, _kr_joins),
    )


# South Africa (batch 14.3, ``za_data``): its own sources.
def _za_yield(term: str) -> Callable[[PlotConfig], tuple[pd.Timestamp | None, str]]:
    """One of South Africa's two monthly yields, through its own fetcher."""

    def run(config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
        column = YIELD_TERMS[term]
        values = za_data.fetch_yields(replace(config, yield_terms=(term,), start=TODAY - pd.DateOffset(years=1)))[column].dropna()
        return _last(values), f"{column} {values.iloc[-1]:.3f}"

    return run


def _za_column(fetch: Callable[[PlotConfig], pd.DataFrame | None], column: str, **chosen) -> Callable[[PlotConfig], tuple[pd.Timestamp | None, str]]:
    """One of South Africa's macro curves, through its own fetcher; the note gives its newest value."""

    def run(config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
        frame = fetch(replace(config, **chosen))
        series = None if frame is None or column not in frame.columns else frame[column].dropna()
        if series is None or series.empty:
            return None, "no values"
        return _last(series), f"ZAR {series.iloc[-1] / 1e12:,.3f} trillion, from {series.index[0]:%Y-%m-%d}"

    return run


def _za_population(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    people = za_data.fetch_population()
    return _last(people), f"{people.iloc[-1] / 1e6:.2f} million, from {people.index[0]:%Y-%m-%d}; a year dated by its middle"


def _za_payments(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    frame = payments.fetch_payments("za", "current").set_index("DATE")
    credits, debits = frame.iloc[:, 0], frame.iloc[:, 1]
    return _last(frame), (f"credits ZAR {credits.iloc[-1] / 1e12:,.3f} trillion, debits {debits.iloc[-1] / 1e12:,.3f} trillion "
                          f"over the four quarters to {frame.index[-1]:%Y-%m-%d}, from {frame.index[0]:%Y-%m-%d}")


def _za_joins(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    """South Africa's series where two are joined, and against another source of the same figures (batch 14.3): a note, but for what its chart rests on, which fails the check where it is no longer so.

    The prime rate at each of the IMF's month ends since 2001-09 against the
    policy rate plus 3.50; GDP's two series over 1993, by which the older is
    brought to the newer's level, and over the years both have; the rand by
    sterling against the OECD's months before 1961-02, within 1 %; the daily
    rand's months against the OECD's; the interest of each fiscal year against
    its twelve months, and the National Treasury's months against the IMF's in
    those both have, within 0.012 billion rand; the World Bank's general government against the
    national debt, less than which it can't be; the consumer prices against
    the IMF's index, which was not the headline from 2002 to 2009; the balance
    of payments' credits less debits against the IMF's current account.
    """
    notes, wrong = [], []
    policy, months = pd.concat(za_data.policy_rates()), za_data._imf_rate(za_data.ZA_PRIME_KEY).loc[za_data.PRIME_WORKED_OUT_FROM:]
    over = (months - policy.reindex(months.index, method="ffill")).loc[: policy.index[-1]]
    apart = over.loc[(over - za_data.PRIME_ABOVE_POLICY).abs() > 1e-6]
    notes.append(f"prime: the policy rate plus {za_data.PRIME_ABOVE_POLICY:.2f} at {len(over) - len(apart)} of {len(over)} month ends")
    wrong += [f"the prime rate stood {apart.iloc[0]:.2f} above the policy rate at {apart.index[0]:%Y-%m-%d}"] if len(apart) else []
    quarters = imf_data.imf_frame(imf_data.IMF_QUARTERLY_ACCOUNTS_FLOW, [za_data.ZA_GDP_KEY])[za_data.ZA_GDP_KEY].dropna()
    older = us_data.fred_quarter_ends(za_data.ZA_OLDER_GDP_SERIES, 1.0, stopped=za_data.STOPPED[za_data.ZA_OLDER_GDP_SERIES])
    years = (quarters.groupby(quarters.index.year).sum() / older.groupby(older.index.year).sum()).loc[1993:2022]
    notes.append(f"GDP: the IMF's over FRED's {years[1993]:.5f} over 1993, the join, {years.min():.4f} to {years.max():.4f} to {years.index[-1]}")
    oecd, sterling = (part.values for part in fx._older("ZAR"))
    gap = (sterling / oecd - 1).loc["1957-01":"1961-01"].dropna().abs()
    notes.append(f"the rand: 2 to sterling's pound, from the OECD's {gap.mean():.2%} on average and {gap.max():.2%} at most ({gap.idxmax():%Y-%m}) over {len(gap)} months before the rand was")
    wrong += [f"sterling's rate is {gap.max():.2%} from the OECD's in {gap.idxmax():%Y-%m}"] if gap.max() >= 0.01 else []
    daily = us_data.fred_rates(fx.FX_ZAR_PER_USD).resample("MS").mean()
    gap = (daily / oecd - 1).dropna().abs()
    notes.append(f"the rand: its daily rate's months from the OECD's {gap.mean():.2%} on average, {gap.max():.1%} at most ({gap.idxmax():%Y-%m})")
    fiscal, twelve = za_data._interest_by_fiscal_year(), za_data._interest_over_twelve_months()
    ratio = (fiscal / twelve).dropna()
    notes.append(f"interest: a fiscal year's over its twelve months' {ratio.min():.5f} to {ratio.max():.5f} in {len(ratio)} years")
    paid = imf_data.imf_frame(imf_data.IMF_FINANCE_IN_YEAR_FLOW, [za_data.ZA_INTEREST_MONTHS_KEY])[za_data.ZA_INTEREST_MONTHS_KEY]
    gap = (baked.read_series(za_data.ZA_TREASURY_SOURCE, za_data.ZA_TREASURY_INTEREST) - paid).dropna().abs() / 1e9
    notes.append(f"interest: the National Treasury's months from the IMF's R{gap.max():.4f} billion at most in the {len(gap)} both have, {gap.index[0]:%Y-%m} to {gap.index[-1]:%Y-%m}")
    wrong += [f"the National Treasury's month is R{gap.max():.3f} billion from the IMF's in {gap.idxmax():%Y-%m}"] if len(gap) < 3 or gap.max() > 0.012 else []
    ratio = (za_data.general_debt() / us_data.fred_quarter_ends(za_data.ZA_DEBT_SERIES, 1e9)).dropna()
    notes.append(f"debt: general government's over the national {ratio.min():.3f} to {ratio.max():.3f} since {ratio.index[0]:%Y-%m}, {ratio.iloc[-1]:.3f} at the last")
    wrong += [f"general government's debt is less than the national at {ratio.idxmin():%Y-%m-%d}, which is in it"] if ratio.min() < 1 else []
    headline, imf = za_data.fetch_consumer_prices().dropna(), imf_data.imf_monthly_download("ZAF.CPI._T.IX.M").dropna()
    rises = [values.loc["2004-04":"2005-03"].mean() / values.loc["2003-04":"2004-03"].mean() - 1 for values in (headline, imf)]
    notes.append(f"consumer prices over the fiscal year 2004/05, the Treasury's own index up 1.99 %: the BIS's {rises[0]:+.2%}, the IMF's {rises[1]:+.2%}")
    flows = imf_data.imf_frame(imf_data.IMF_BOP_FLOW, list(imf_data.imf_payments_keys("ZAF")))
    balance = imf_data.imf_download(imf_data.IMF_BOP_FLOW, ["ZAF.NETCD_T.CAB.USD.Q"])["ZAF.NETCD_T.CAB.USD.Q"]
    gap = (sum(flows[f"ZAF.CD_T.{item}.USD.Q"] - flows[f"ZAF.DB_T.{item}.USD.Q"] for item in imf_data.IMF_PAYMENTS_ITEMS["current"]) - balance).dropna().abs()
    notes.append(f"payments: credits less debits against the current account balance, largest gap ${gap.max() / 1e6:,.1f} million over {len(gap)} quarters")
    if wrong:
        raise AssertionError("; ".join(wrong))
    return None, "; ".join(notes)


def _za_checks() -> tuple[Check, ...]:
    """South Africa's checks (batch 14.3, ``za_data``): its two yields, policy, money market and prime rates, both debts, GDP, interest, balance of payments, prices, population, and where its series are joined."""
    return (
        Check("fred_za10", "FRED IRLTLT01ZAM156N South African 10-year (OECD, monthly average)", MONTHLY, _za_yield("10y")),
        Check("imf_za_bill", "IMF MFS_IR South African 91-day Treasury bill (monthly)", IMF_RATES, _za_yield("3m")),
        Check("bis_za_policy", "BIS WS_CBPOL D.ZA, the Reserve Bank's Bank Rate and repo rates (daily)", BIS_KOREA, _rate(rates.za_policy_target)),
        Check("imf_za_market", "IMF MFS_IR South African money market rate (monthly; the market's)", IMF_RATES, _rate(rates.za_policy_market)),
        Check("za_prime", "South Africa's prime lending rate: the IMF's months, then worked out from the policy rate by the day", BIS_KOREA, _rate(partial(rates.mortgage_rate, "prime", "za"))),
        Check("fred_za_debt", "FRED QZAGANXDCA South African national government debt (the BIS's, quarterly)", BIS_CREDIT,
              _za_column(za_data.fetch_debt, ZA.debt_column, include_debt=True, debt_aggregates=("gross",))),
        Check("qpsd_za_general", "World Bank QPSD, South Africa's general government debt (quarterly), as baked", MX_DEBTS,
              _za_column(za_data.fetch_debt, ZA.second_debt_column, include_debt=True, debt_aggregates=("general",))),
        Check("imf_za_gdp", "IMF QNEA South African GDP (four quarters' sums), FRED's before the end of 1993", QUARTERLY, _za_column(za_data.fetch_gdp, GDP_COLUMN)),
        Check("za_interest", "South African national interest (twelve months' sums): the IMF's, then the National Treasury's, added by hand from its statements", ZA_STATEMENTS,
              _za_column(za_data.fetch_interest, ZA.interest_column, include_interest=True)),
        Check("imf_za_bop", "IMF BOP South African current account credits and debits (four quarters' sums in rand, --payments)", QUARTERLY, _za_payments),
        Check("bis_za_cpi", "BIS WS_LONG_CPI South African consumer prices, 12-month rise (--inflation)", PRICES, _rate(partial(rates.inflation_rate, "za"))),
        Check("fred_za_population", "FRED POPTOTZAA647NWDB South African population (yearly, midyear)", ANNUAL, _za_population),
        Check("za_joins", "South African series where two are joined, and what its prime rate, rand and debts rest on (a measurement)", None, _za_joins),
    )


# Iceland (batch 14.3, ``is_data``): its own readers.


def _is_column(fetch: Callable[[PlotConfig], pd.DataFrame | None], *columns: str, **chosen) -> Callable[[PlotConfig], tuple[pd.Timestamp | None, str]]:
    """Iceland's macro curves, through their own fetcher; the note gives each one's newest value."""

    def run(config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
        frame = fetch(replace(config, **chosen))
        found = {column: frame[column].dropna() for column in columns if frame is not None and column in frame.columns}
        if len(found) < len(columns):
            return None, f"only {', '.join(found) or 'no values'}"
        return min(values.index[-1] for values in found.values()), "; ".join(
            f"IKr{values.iloc[-1] / 1e9:,.1f} billion at {values.index[-1]:%Y-%m-%d}, from {values.index[0]:%Y-%m-%d}" for values in found.values())

    return run


def _is_real_yield(config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    column = YIELD_TERMS["r10"]
    values = is_data.fetch_yields(replace(config, yield_terms=("r10",), start=TODAY - pd.DateOffset(years=1)))[column].dropna()
    return _last(values), f"{column} {values.iloc[-1]:.3f}"


def _is_tables(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    """Statistics Iceland as the daily job asks it, one table of the three: general government's debt, beside what is baked."""
    held, now = baked.read_series(is_data.STATICE_BAKED_SOURCE, is_data.GENERAL_DEBT), is_data.statice_download(is_data.GENERAL_DEBT)
    changed = (now.reindex(held.index) != held).sum()
    return now.index[-1], f"IKr{now.iloc[-1] / 1e9:,.1f} billion at the end of {now.index[-1]:%Y} (baked to {held.index[-1]:%Y}, {changed} of its {len(held)} years changed)"


def _is_population(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    people = is_data.fetch_population()
    return _last(people), f"{people.iloc[-1]:,.0f}, from {people.index[0]:%Y-%m-%d}; a year dated by its middle"


def _is_krona(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    months = fx.units_per_usd_history("ISK")
    return _last(months), f"{months.iloc[-1]:.2f} per U.S. dollar, from {months.index[0]:%Y-%m-%d}; a month dated by its first day"


def _is_payments(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    frame = payments.fetch_payments("is", "current").set_index("DATE")
    credits, debits = frame.iloc[:, 0], frame.iloc[:, 1]
    return _last(frame), (f"credits IKr{credits.iloc[-1] / 1e9:,.1f} billion, debits {debits.iloc[-1] / 1e9:,.1f} billion "
                          f"over the four quarters to {frame.index[-1]:%Y-%m-%d}, from {frame.index[0]:%Y-%m-%d}")


def _is_joins(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    """Iceland's series where two are joined, and against another source of the same figures (batch 14.3): a note, but for what its chart rests on, which fails the check where it is no longer so.

    The IMF's real yield against the OECD's stopped copy, the seven months it
    misprints still so and no others, and its 2025-10 still a fraction (once
    the IMF mends one, ``is_data``'s mending of it is to go); the IMF's yearly debt against Statistics Iceland's
    from 1998; its yearly GDP against Eurostat's four quarters from 1995, to
    the year before last; Eurostat's quarters of interest against its years
    from 2002; the levels against the whole.
    """
    notes, wrong = [], []
    given = imf_data.imf_download(imf_data.IMF_INTEREST_RATES_FLOW, [is_data.IS_REAL_YIELD_KEY])[is_data.IS_REAL_YIELD_KEY].dropna()
    given = given.set_axis(given.index.to_period("M").start_time)
    gap = (given - baked.read_series(us_data.FRED_BAKED_SOURCE, is_data.IS_REAL_YIELD_OECD_SERIES)).dropna()
    high, others = gap.reindex(is_data.REAL_YIELD_FROM_OECD), gap.drop(is_data.REAL_YIELD_FROM_OECD, errors="ignore").abs()
    notes.append(f"real yield: the IMF's over the OECD's {high.min():.2f} to {high.max():.2f} in its seven misprinted months, {others.max():.2f} at most in {len(others)} others; its 2025-10 {given.get(is_data.REAL_YIELD_BLANKS[0], float('nan')):.3f}")
    wrong += [f"the IMF's real yield is {others.max():.2f} from the OECD's in {others.idxmax():%Y-%m}"] if others.max() > 1.0 else []  # 0.9 in three months, the OECD's the odd one in each (2026-12-26)
    wrong += ["the IMF has mended a misprint of its real yield: is_data's own mending of it is to go"] if (high - 3.0).abs().max() > 0.35 or given.get(is_data.REAL_YIELD_BLANKS[0], 0.0) > 0.05 else []
    yearly = imf_data.imf_download(imf_data.IMF_OUTLOOK_FLOW, [is_data.IS_OLDER_DEBT_KEY, is_data.IS_OLDER_GDP_KEY])
    ratio = (yearly[is_data.IS_OLDER_DEBT_KEY] / baked.read_series(is_data.STATICE_BAKED_SOURCE, is_data.GENERAL_DEBT)).dropna()
    notes.append(f"debt: the IMF's over Statistics Iceland's {ratio.min():.5f} to {ratio.max():.5f} in {len(ratio)} years; the IMF's drawn to {is_data.OLDER_DEBT_TO:%Y}")
    wrong += [f"debt's two series are {abs(ratio.iloc[0] - 1):.2%} apart in {ratio.index[0]:%Y}"] if abs(ratio.iloc[0] - 1) > 0.005 else []
    ratio = (yearly[is_data.IS_OLDER_GDP_KEY] / de_data.ttm_sum(de_data.eurostat_series("namq_10_gdp", geo=de_data.ICELAND_GEO))).dropna().loc[: pd.Timestamp(TODAY.year - 2, 12, 31)]
    notes.append(f"GDP: the IMF's year over Eurostat's four quarters {ratio.iloc[0]:.5f} at {ratio.index[0]:%Y}, {ratio.min():.4f} to {ratio.max():.4f} since; the IMF's drawn to {is_data.OLDER_GDP_TO:%Y}")
    wrong += [f"GDP's two series are {abs(ratio.iloc[0] - 1):.2%} apart in {ratio.index[0]:%Y}"] if abs(ratio.iloc[0] - 1) > 0.005 else []
    quarters, years = (de_data.eurostat_series(dataset, geo=de_data.ICELAND_GEO, sector="S13") for dataset in ("gov_10q_ggnfa", "gov_10a_main"))
    ratio = (de_data.ttm_sum(quarters) / years).dropna()
    notes.append(f"interest: four quarters over the year {ratio.min():.5f} to {ratio.max():.5f} from {ratio.index[0]:%Y}; the years drawn to {is_data.YEARLY_INTEREST_TO:%Y}")
    wrong += [f"interest's quarters are {abs(ratio.iloc[0] - 1):.2%} from its year in {ratio.index[0]:%Y}"] if abs(ratio.iloc[0] - 1) > 0.005 else []
    owed = {code: baked.read_series(is_data.STATICE_BAKED_SOURCE, code) for code in is_data.STATICE_SERIES}
    ratio = ((owed["THJ05281.DEBT"] + owed["THJ05381.DEBT"]) / owed[is_data.GENERAL_DEBT]).dropna()
    notes.append(f"debt: the two levels' over the whole {ratio.min():.3f} to {ratio.max():.3f}, {ratio.iloc[-1]:.3f} at {ratio.index[-1]:%Y}")
    if wrong:
        raise AssertionError("; ".join(wrong) + f" ({'; '.join(notes)})")
    return None, "; ".join(notes)


def _is_checks() -> tuple[Check, ...]:
    """Iceland's checks (batch 14.3, ``is_data``): its real yield, policy and overnight rates, debt (Statistics Iceland asked for one table, and as the daily job last baked it), GDP, interest, the levels, balance of payments, prices, population, the króna, and where its series are joined."""
    levels = lambda kind: tuple(component_column(kind, letter) for letter in "fm")  # noqa: E731
    return (
        Check("imf_is_real10", "IMF MFS_IR Iceland index-linked 10-year (monthly)", IMF_RATES, _is_real_yield),
        Check("bis_is_policy", "BIS WS_CBPOL D.IS, the Central Bank of Iceland's policy rate (daily)", BIS_KOREA, _rate(rates.is_policy_target)),
        Check("fred_is_overnight", "FRED IRSTCI01ISM156N Iceland overnight rate between banks (monthly; the market's)", MONTHLY, _rate(rates.is_policy_market)),
        Check("statice_tables", "Statistics Iceland THJ05181, general government's securities and loans (yearly), asked", ANNUAL, _is_tables),
        Check("statice_is_debt", "Icelandic general government debt (yearly), as baked, the IMF's to 1997", ANNUAL, _is_column(is_data.fetch_debt, IS.debt_column, include_debt=True)),
        Check("statice_is_levels", "Icelandic debt by level: central, local (yearly), as baked", ANNUAL,
              _is_column(is_data.fetch_components, *levels("debt"), include_debt=True, include_interest=False, components="fm")),
        Check("est_is_gdp", "Eurostat namq_10_gdp Icelandic GDP (four quarters' sums), the IMF's years to 1994", QUARTERLY, _is_column(is_data.fetch_gdp, GDP_COLUMN)),
        Check("est_is_interest", "Eurostat gov_10q_ggnfa Icelandic interest (four quarters' sums), its years to 2001", QUARTERLY, _is_column(is_data.fetch_interest, IS.interest_column, include_interest=True)),
        Check("est_is_levels", "Eurostat gov_10q_ggnfa Icelandic interest by level (four quarters' sums)", QUARTERLY,
              _is_column(is_data.fetch_components, *levels("interest"), include_debt=False, include_interest=True, components="fm")),
        Check("est_is_bop", "Eurostat bop_c6_q Icelandic current account credits and debits (four quarters' sums, --payments)", QUARTERLY, _is_payments),
        Check("bis_is_cpi", "BIS WS_LONG_CPI M.IS.628 Icelandic consumer prices, 12-month rise (--inflation)", PRICES, _rate(partial(rates.inflation_rate, "is"))),
        Check("fred_is_population", "FRED POPTOTISA647NWDB Icelandic population (yearly, midyear)", ANNUAL, _is_population),
        Check("fred_isk", "FRED CCUSMA02ISM618N krónur per U.S. dollar (monthly average)", MONTHLY, _is_krona),
        Check("is_joins", "Icelandic series where two are joined, and against others (a measurement)", None, _is_joins),
    )


# New Zealand (batch 14.3, ``nz_data``): its own readers.
# Its consumer prices by the quarter, held for its months: 2026-Q3's, its last month dated 2026-09-01, the newest on 2026-12-26; the
# next quarter's come in late January.
NZ_PRICES = 190


def _nz_yield(term: str) -> Callable[[PlotConfig], tuple[pd.Timestamp | None, str]]:
    """One of New Zealand's two monthly yields, through its own fetcher."""

    def run(config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
        column = YIELD_TERMS[term]
        values = nz_data.fetch_yields(replace(config, yield_terms=(term,), start=TODAY - pd.DateOffset(years=1)))[column].dropna()
        return _last(values), f"{column} {values.iloc[-1]:.3f}"

    return run


def _nz_column(fetch: Callable[[PlotConfig], pd.DataFrame | None], *columns: str, **chosen) -> Callable[[PlotConfig], tuple[pd.Timestamp | None, str]]:
    """New Zealand's macro curves, through their own fetcher; the note gives each one's newest value."""

    def run(config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
        frame = fetch(replace(config, **chosen))
        found = {column: frame[column].dropna() for column in columns if frame is not None and column in frame.columns}
        if len(found) < len(columns):
            return None, f"only {', '.join(found) or 'no values'}"
        return min(values.index[-1] for values in found.values()), "; ".join(
            f"NZ${values.iloc[-1] / 1e9:,.2f} billion at {values.index[-1]:%Y-%m-%d}, from {values.index[0]:%Y-%m-%d}" for values in found.values())

    return run


def _nz_population(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    people = nz_data.fetch_population()
    return _last(people), f"{people.iloc[-1] / 1e6:.2f} million, from {people.index[0]:%Y-%m-%d}; a year dated by its middle"


def _nz_payments(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    frame = payments.fetch_payments("nz", "current").set_index("DATE")
    credits, debits = frame.iloc[:, 0], frame.iloc[:, 1]
    return _last(frame), (f"credits NZ${credits.iloc[-1] / 1e9:,.1f} billion, debits {debits.iloc[-1] / 1e9:,.1f} billion "
                          f"over the four quarters to {frame.index[-1]:%Y-%m-%d}, from {frame.index[0]:%Y-%m-%d}")


def _nz_joins(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    """New Zealand's series where two are joined, and against another source of the same figures (batch 14.3): a note, but for what its chart rests on, which fails the check where it is no longer so.

    The IMF's yearly GDP against its four quarters, from 1988 to 2020, the later
    years being forecasts or estimates; general government's interest against
    its two levels', whose sum is drawn before it; central government's against
    its budgetary part's, drawn from 1990 to 2000; the levels' debts against the
    BIS's; the money market rate against the BIS's overnight cash rate before
    1999-03, the same rate averaged; the payments' credits less debits
    against the IMF's current account.
    """
    notes, wrong = [], []
    yearly = imf_data.imf_download(imf_data.IMF_OUTLOOK_FLOW, [nz_data.NZ_OLDER_GDP_KEY])[nz_data.NZ_OLDER_GDP_KEY]
    quarters = imf_data.imf_frame(imf_data.IMF_QUARTERLY_ACCOUNTS_FLOW, [nz_data.NZ_GDP_KEY])[nz_data.NZ_GDP_KEY].dropna()
    ratio = (yearly / quarters.rolling(4).sum()).dropna().loc[:"2020-12-31"]
    notes.append(f"GDP: the IMF's year over its four quarters {ratio.iloc[0]:.5f} at {ratio.index[0]:%Y}, {ratio.min():.4f} to {ratio.max():.4f} to 2020; the years drawn to {nz_data.OLDER_GDP_TO:%Y}")
    wrong += [f"GDP's two series are {abs(ratio.iloc[0] - 1):.2%} apart in {ratio.index[0]:%Y}"] if abs(ratio.iloc[0] - 1) > 0.005 else []
    paid = nz_data._interest_by_sector()
    ratio = ((paid["S1321"] + paid["S1313MIXED"]) / paid["S13"]).dropna()
    notes.append(f"interest: the two levels' over general government's {ratio.min():.5f} to {ratio.max():.5f} in {len(ratio)} years")
    wrong += [f"the two levels' interest is {ratio.loc[(ratio - 1).abs().idxmax()]:.4f} of general government's at {(ratio - 1).abs().idxmax():%Y-%m}"] if (ratio - 1).abs().max() > 0.001 else []
    gap = (paid["S1311B"] - paid["S1321"]).dropna() / 1e9
    notes.append(f"central government's budgetary part less the whole NZ${gap.min():.2f} to {gap.max():.2f} billion in {len(gap)} years")
    owed = pd.concat([nz_data._level_debt("f"), nz_data._level_debt("m")], axis=1).dropna().sum(axis=1)
    ratio = (owed / us_data.fred_quarter_ends(nz_data.NZ_DEBT_SERIES, 1e9)).dropna()
    notes.append(f"debt: the levels' over the BIS's {ratio.min():.3f} to {ratio.max():.3f}, {ratio.iloc[-1]:.3f} at {ratio.index[-1]:%Y-%m}")
    months = nz_data._imf_rate(nz_data.NZ_MONEY_MARKET_KEY).loc[: nz_data.MONEY_MARKET_FROM - pd.Timedelta(days=1)]
    gap = (months - nz_data.policy_rates()[0].resample("MS").mean()).dropna().abs()
    notes.append(f"the money market rate before 1999-03 from the overnight cash rate's months {gap.mean():.3f} on average, {gap.max():.2f} at most ({gap.idxmax():%Y-%m}) over {len(gap)}")
    flows = imf_data.imf_frame(imf_data.IMF_BOP_FLOW, list(imf_data.imf_payments_keys("NZL")))
    balance = imf_data.imf_download(imf_data.IMF_BOP_FLOW, ["NZL.NETCD_T.CAB.USD.Q"])["NZL.NETCD_T.CAB.USD.Q"]
    gap = (sum(flows[f"NZL.CD_T.{item}.USD.Q"] - flows[f"NZL.DB_T.{item}.USD.Q"] for item in imf_data.IMF_PAYMENTS_ITEMS["current"]) - balance).dropna().abs()
    notes.append(f"payments: credits less debits against the current account balance, largest gap ${gap.max() / 1e6:,.1f} million over {len(gap)} quarters")
    if wrong:
        raise AssertionError("; ".join(wrong))
    return None, "; ".join(notes)


def _nz_checks() -> tuple[Check, ...]:
    """New Zealand's checks (batch 14.3, ``nz_data``): its two yields, policy and money market rates, debt, GDP, interest, the levels, balance of payments, prices, population, and where its series are joined."""
    return (
        Check("fred_nz10", "FRED IRLTLT01NZM156N New Zealand 10-year (OECD, monthly average)", MONTHLY, _nz_yield("10y")),
        Check("imf_nz_bill", "IMF MFS_IR New Zealand Treasury bill (monthly)", IMF_RATES, _nz_yield("3m")),
        Check("bis_nz_policy", "BIS WS_CBPOL D.NZ, the overnight cash rate and the Official Cash Rate (daily)", BIS_KOREA, _rate(rates.nz_policy_target)),
        Check("imf_nz_market", "IMF MFS_IR New Zealand money market rate (monthly; the market's)", IMF_RATES, _rate(rates.nz_policy_market)),
        Check("fred_nz_debt", "FRED QNZGANXDCA New Zealand general government debt (the BIS's, quarterly)", BIS_CREDIT, _nz_column(nz_data.fetch_debt, NZ.debt_column, include_debt=True)),
        Check("imf_nz_gdp", "IMF QNEA New Zealand GDP (four quarters' sums), the IMF's years to 1987", QUARTERLY, _nz_column(nz_data.fetch_gdp, GDP_COLUMN)),
        Check("imf_nz_interest", "IMF GFS_SOO New Zealand general government interest (yearly)", IMF_YEARLY, _nz_column(nz_data.fetch_interest, NZ.interest_column, include_interest=True)),
        Check("imf_nz_levels", "IMF GFS_BS and GFS_SOO New Zealand debt and interest by level: central, local (yearly)", IMF_YEARLY,
              _nz_column(nz_data.fetch_components, *(component_column(kind, letter) for kind in ("debt", "interest") for letter in "fm"), include_debt=True, include_interest=True, components="fm")),
        Check("imf_nz_bop", "IMF BOP New Zealand current account credits and debits (four quarters' sums in its dollars, --payments)", QUARTERLY, _nz_payments),
        Check("imf_nz_cpi", "IMF CPI New Zealand consumer prices (quarterly), 12-month rise (--inflation)", NZ_PRICES, _rate(partial(rates.inflation_rate, "nz"))),
        Check("fred_nz_population", "FRED POPTOTNZA647NWDB New Zealand population (yearly, midyear)", ANNUAL, _nz_population),
        Check("nz_joins", "New Zealand series where two are joined, and against others (a measurement)", None, _nz_joins),
    )


# Brazil (batch 14.3, ``br_data``): its own sources.
def _br_last(yields: dict[str, pd.Series]) -> tuple[pd.Timestamp | None, str]:
    """The soonest any of Brazil's eight yields ends, and each one's last."""
    last = {column: values for column, values in yields.items() if len(values)}
    if len(last) < len(br_data.TERMS):
        return None, f"only {', '.join(last)}"
    return min(values.index[-1] for values in last.values()), "; ".join(f"{column} {values.iloc[-1]:.2f}" for column, values in last.items())


def _br_treasury(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    """Brazil's eight yields from its Treasury's file, its first bytes asked for as the daily job asks for them; no drawing does."""
    rates_read = tesouro_data.rates_download(TODAY - pd.DateOffset(days=10))
    return _br_last({column: tesouro_data.term_yield(column, rates_read) for column in tesouro_data.TERMS})


def _br_yields(config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    """The same as a drawing has them, through their own fetcher: the daily job's bake."""
    terms = tuple(term for term, column in YIELD_TERMS.items() if column in br_data.TERMS)
    frame = br_data.fetch_yields(replace(config, yield_terms=terms, start=TODAY - pd.DateOffset(months=2)))
    return _br_last({column: frame[column].dropna() for column in frame.columns})


def _br_column(fetch: Callable[[PlotConfig], pd.DataFrame | None], *columns: str, **chosen) -> Callable[[PlotConfig], tuple[pd.Timestamp | None, str]]:
    """Brazil's macro curves, through their own fetcher; the note gives each one's newest value."""

    def run(config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
        frame = fetch(replace(config, **chosen))
        found = {column: frame[column].dropna() for column in columns if frame is not None and column in frame.columns}
        if len(found) < len(columns):
            return None, f"only {', '.join(found) or 'no values'}"
        return min(values.index[-1] for values in found.values()), "; ".join(
            f"R${values.iloc[-1] / 1e12:,.3f} trillion at {values.index[-1]:%Y-%m-%d}, from {values.index[0]:%Y-%m-%d}" for values in found.values())

    return run


def _br_population(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    people = br_data.fetch_population()
    return _last(people), f"{people.iloc[-1] / 1e6:.1f} million, from {people.index[0]:%Y-%m-%d}; a year dated by its middle"


def _br_payments(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    frame = payments.fetch_payments("br", "current").set_index("DATE")
    credits, debits = frame.iloc[:, 0], frame.iloc[:, 1]
    return _last(frame), (f"credits R${credits.iloc[-1] / 1e12:,.3f} trillion, debits {debits.iloc[-1] / 1e12:,.3f} trillion "
                          f"over the four quarters to {frame.index[-1]:%Y-%m-%d}, from {frame.index[0]:%Y-%m-%d}")


def _br_joins(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    """Brazil's series where two are joined or taken from each other (batch 14.3): a note, but for what its chart rests on, which fails the check where it is no longer so.

    GDP over twelve of its central bank's months against four of the IMF's
    quarters, at the join, 1996-Q4, and since; the BIS's debt against the
    central bank's measure, which leaves bonds out and so can't be more; the
    states' and municipalities' debt and interest, each what is left of
    general government's, which can't be less than nothing; the federal
    interest's months against its quarters; the Selic against its target; the
    balance of payments' credits less debits against the IMF's current account.
    """
    notes, wrong = [], []
    quarters = br_data._over_four_quarters(imf_data.imf_frame(imf_data.IMF_QUARTERLY_ACCOUNTS_FLOW, [br_data.BR_GDP_KEY])[br_data.BR_GDP_KEY].dropna())
    months = (baked.read_series(bcb_data.BCB_BAKED_SOURCE, br_data.GDP_MONTHS).dropna() * 1e6).asfreq("MS").rolling(12).sum().dropna()
    months.index += pd.offsets.MonthEnd(0)
    ratio = (months / quarters).dropna()
    notes.append(f"GDP: the central bank's twelve months over the IMF's four quarters {ratio.iloc[0]:.5f} at {ratio.index[0]:%Y-%m}, the join, {ratio.min():.4f} to {ratio.max():.4f} since")
    wrong += [f"GDP's two series are {abs(ratio.iloc[0] - 1):.2%} apart at the join, {ratio.index[0]:%Y-%m}"] if abs(ratio.iloc[0] - 1) > 0.002 else []
    gap = (us_data.fred_quarter_ends(br_data.BR_DEBT_SERIES, 1e9) - br_data.banks_debt()).dropna() / 1e12
    notes.append(f"debt: the BIS's over the central bank's by R${gap.min():.2f} to {gap.max():.2f} trillion since {gap.index[0]:%Y-%m}, {gap.iloc[-1]:.2f} at {gap.index[-1]:%Y-%m}")
    wrong += [f"the BIS's debt is less than the central bank's measure at {gap.idxmin():%Y-%m-%d}"] if gap.min() < 0 else []
    for what, values in (("debt", br_data._states_debt()), ("interest", br_data._states_interest())):
        notes.append(f"the states' and municipalities' {what} R${values.iloc[-1] / 1e9:,.0f} billion at {values.index[-1]:%Y-%m}")
        wrong += [f"the states' and municipalities' {what} is less than nothing at {values.idxmin():%Y-%m-%d}"] if values.min() < 0 else []
    of_quarters = br_data._over_four_quarters(imf_data.imf_frame(imf_data.IMF_FINANCE_IN_YEAR_FLOW, [br_data.BR_INTEREST_KEY, br_data.BR_FEDERAL_INTEREST_QUARTERS_KEY])[br_data.BR_FEDERAL_INTEREST_QUARTERS_KEY].dropna())
    ratio = (br_data._federal_interest() / of_quarters).dropna()
    notes.append(f"the federal interest: its months' over its quarters' {ratio.min():.5f} to {ratio.max():.5f} over {len(ratio)} quarters")
    apart = (br_data.overnight_rates() - br_data.policy_rates()).dropna().loc["2018":].abs()
    notes.append(f"the Selic from its target since 2018: {apart.mean():.3f} on average, {apart.max():.2f} at most ({apart.idxmax():%Y-%m-%d})")
    flows = imf_data.imf_frame(imf_data.IMF_BOP_FLOW, list(imf_data.imf_payments_keys("BRA")))
    balance = imf_data.imf_download(imf_data.IMF_BOP_FLOW, ["BRA.NETCD_T.CAB.USD.Q"])["BRA.NETCD_T.CAB.USD.Q"]
    gap = (sum(flows[f"BRA.CD_T.{item}.USD.Q"] - flows[f"BRA.DB_T.{item}.USD.Q"] for item in imf_data.IMF_PAYMENTS_ITEMS["current"]) - balance).dropna().abs()
    notes.append(f"payments: credits less debits against the current account balance, largest gap ${gap.max() / 1e6:,.1f} million over {len(gap)} quarters")
    if wrong:
        raise AssertionError("; ".join(wrong))
    return None, "; ".join(notes)


def _br_checks() -> tuple[Check, ...]:
    """Brazil's checks (batch 14.3, ``br_data``): its eight yields, its Selic target, the Selic and home loans, both debts, GDP, interest, the levels, balance of payments, prices, population, and where its series are joined."""
    levels = {"include_debt": True, "include_interest": True, "components": "fp"}
    return (
        Check("tesouro_br", "Brazil's Treasury's rates of its bonds, eight terms (daily; the file's first bytes)", DAILY, _br_treasury),
        Check("tesouro_br_baked", "Brazil's Treasury's rates of its bonds, eight terms, as the daily job last baked them", DAILY + 1, _br_yields),
        Check("bcb_br_policy", "Central Bank of Brazil 432, its target for the Selic rate (daily)", DAILY, _rate(rates.br_policy_target)),
        Check("bcb_br_market", "Central Bank of Brazil 1178, the Selic (daily; the market's)", DAILY, _rate(rates.br_policy_market)),
        Check("bcb_br_home_loans", "Central Bank of Brazil 20774, new home loans' mean rate (monthly)", MONTHLY, _rate(partial(rates.mortgage_rate, "new", "br"))),
        Check("fred_br_debt", "FRED QBRGANXDCA Brazilian general government debt (the BIS's, quarterly)", BIS_CREDIT,
              _br_column(br_data.fetch_debt, BR.debt_column, include_debt=True, debt_aggregates=("gross",))),
        Check("bcb_br_debt", "Central Bank of Brazil 13761, general government debt by its own measure (monthly)", MONTHLY,
              _br_column(br_data.fetch_debt, BR.second_debt_column, include_debt=True, debt_aggregates=("bcb",))),
        Check("imf_br_gdp", "IMF QNEA Brazilian GDP (four quarters' sums), the central bank's months before 1996-12", QUARTERLY, _br_column(br_data.fetch_gdp, GDP_COLUMN)),
        Check("imf_br_interest", "IMF QGFS Brazilian general government interest (four quarters' sums)", IMF_BRAZIL, _br_column(br_data.fetch_interest, BR.interest_column, include_interest=True)),
        Check("imf_br_levels", "IMF QGFS Brazilian debt and interest by level: federal, states and municipalities", IMF_BRAZIL,
              _br_column(br_data.fetch_components, *(component_column(kind, letter) for kind in ("debt", "interest") for letter in "fp"), **levels)),
        Check("imf_br_bop", "IMF BOP Brazilian current account credits and debits (four quarters' sums in reais, --payments)", QUARTERLY, _br_payments),
        Check("imf_br_cpi", "IMF CPI Brazilian consumer prices, 12-month rise (--inflation)", PRICES, _rate(partial(rates.inflation_rate, "br"))),
        Check("fred_br_population", "FRED POPTOTBRA647NWDB Brazilian population (yearly, midyear)", ANNUAL, _br_population),
        Check("br_joins", "Brazilian series where two are joined or taken from each other (a measurement)", None, _br_joins),
    )


# Switzerland (batch 14.3, ``ch_data``).
def _ch_portal(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    """The Swiss National Bank's portal and feed as the daily job asks them: which edition of each cube is out, by the address the bank gives for it, beside the one baked; and the feed's 10-year. No cube's figures are asked for: the job does, where an edition is new."""
    notes = []
    for cube in snb_data.CUBES:
        out, held = snb_data.edition_out(cube), snb_data.edition_held(cube)
        notes.append(f"{cube.name} {out}" + ("" if out == held else f" (baked: {held})"))
    days = snb_data.feed_download()
    return days.index[-1], f"{'; '.join(notes)}; the feed's 10-year {days.iloc[-1]:.3f}, {len(days)} days"


def _ch_yields(*terms: str) -> Callable[[PlotConfig], tuple[pd.Timestamp | None, str]]:
    """Switzerland's yields of ``terms`` as a drawing has them, through their own fetcher: the soonest any ends, and each one's last."""

    def run(config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
        frame = ch_data.fetch_yields(replace(config, yield_terms=terms, start=TODAY - pd.DateOffset(months=4)))
        last = {column: frame[column].dropna() for column in frame.columns}
        if len(last) < len(terms):
            return None, f"only {', '.join(last)}"
        return min(values.index[-1] for values in last.values()), "; ".join(f"{column} {values.iloc[-1]:.3f}" for column, values in last.items())

    return run


def _ch_column(fetch: Callable[[PlotConfig], pd.DataFrame | None], *columns: str, **chosen) -> Callable[[PlotConfig], tuple[pd.Timestamp | None, str]]:
    """Switzerland's macro curves, through their own fetcher; the note gives each one's newest value."""

    def run(config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
        frame = fetch(replace(config, **chosen))
        found = {column: frame[column].dropna() for column in columns if frame is not None and column in frame.columns}
        if len(found) < len(columns):
            return None, f"only {', '.join(found) or 'no values'}"
        return min(values.index[-1] for values in found.values()), "; ".join(
            f"CHF{values.iloc[-1] / 1e9:,.2f} billion at {values.index[-1]:%Y-%m-%d}, from {values.index[0]:%Y-%m-%d}" for values in found.values())

    return run


def _ch_population(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    people = ch_data.fetch_population()
    return _last(people), f"{people.iloc[-1] / 1e6:.2f} million, from {people.index[0]:%Y-%m-%d}; a year dated by its middle"


def _ch_payments(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    frame = payments.fetch_payments("ch", "current").set_index("DATE")
    credits, debits = frame.iloc[:, 0], frame.iloc[:, 1]
    return _last(frame), (f"credits CHF{credits.iloc[-1] / 1e9:,.1f} billion, debits {debits.iloc[-1] / 1e9:,.1f} billion "
                          f"over the four quarters to {frame.index[-1]:%Y-%m-%d}, from {frame.index[0]:%Y-%m-%d}")


def _ch_joins(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    """Switzerland's series where two are joined (batch 14.3): a note, but for what its chart rests on, which fails the check where it is no longer so.

    The bank's 10-year at each month's end against the OECD's months, drawn
    before 1988; the feed's days against the cube's, once it has them; the BIS's
    policy rate against the bank's own; the IMF's yearly GDP against Eurostat's
    four quarters, from 1995 to the year before last, the rest being forecasts;
    the levels' interest against general government's; and the levels' debts
    against the BIS's, a note.
    """
    notes, wrong = [], []
    months = us_data.fred_rates(ch_data.OLDER_YIELD)
    days = snb_data.snb_series(ch_data.CH_YIELD_SERIES[ch_data.TEN_YEAR])
    gap = (days.groupby(days.index.to_period("M")).last() - months.groupby(months.index.to_period("M")).last()).dropna().abs()
    notes.append(f"10-year: the bank's at the month's end and the OECD's month {gap.max():.4f} apart at most over {len(gap)} months")
    wrong += [f"the 10-year's two series are {gap.max():.3f} apart in {gap.idxmax()}"] if gap.max() > 0.02 else []
    gap = (snb_data.snb_series(snb_data.FEED_CODE) - days).dropna().abs()
    notes.append(f"the feed's days in the cube too: {len(gap)}" + (f", {gap.max():.4f} apart at most" if len(gap) else ""))
    wrong += [f"the feed's 10-year is {gap.max():.3f} from the cube's on {gap.idxmax():%Y-%m-%d}"] if len(gap) and gap.max() > 0.02 else []
    apart = (baked.read_series(bis_data.BIS_BAKED_SOURCE, bis_data.bis_code(ch_data.CH_POLICY_KEY)) - snb_data.snb_series(snb_data.POLICY_RATE.codes[0])).dropna()
    notes.append(f"policy rate: the BIS's and the bank's differ on {(apart != 0).sum()} of {len(apart)} days")
    wrong += [f"the policy rate's two series differ on {(apart != 0).sum()} days"] if (apart != 0).any() else []
    yearly = imf_data.imf_download(imf_data.IMF_OUTLOOK_FLOW, [ch_data.OLDER_GDP_KEY])[ch_data.OLDER_GDP_KEY]
    sums = de_data.ttm_sum(de_data.eurostat_series("namq_10_gdp", geo=de_data.SWISS_GEO))
    ratio = (yearly / sums).dropna().loc[: pd.Timestamp(TODAY.year - 2, 12, 31)]
    notes.append(f"GDP: the IMF's year over Eurostat's four quarters {ratio.iloc[0]:.5f} at {ratio.index[0]:%Y}, {ratio.min():.4f} to {ratio.max():.4f} since")
    wrong += [f"GDP's two series are {abs(ratio.iloc[0] - 1):.2%} apart at the join, {ratio.index[0]:%Y}"] if abs(ratio.iloc[0] - 1) > 0.005 else []
    whole, parts = ch_data._interest_of((de_data.GENERAL_GOVERNMENT,)), sum(ch_data._interest_of(ch_data.CH_INTEREST_SECTORS[letter]) for letter in "fpm")
    notes.append(f"interest: the levels' over general government's {(parts / whole).min():.4f} to {(parts / whole).max():.4f}")
    debts = sum(ch_data._debt_of(ch_data.CH_DEBT_SECTORS[letter]) for letter in "fpm")
    ratio = (debts / us_data.fred_quarter_ends(ch_data.CH_DEBT_SERIES, 1e9)).dropna()
    notes.append(f"debt: the levels' over the BIS's {ratio.min():.3f} to {ratio.max():.3f}, {ratio.iloc[-1]:.3f} at {ratio.index[-1]:%Y-%m}")
    if wrong:
        raise AssertionError("; ".join(wrong))
    return None, "; ".join(notes)


def _ch_checks() -> tuple[Check, ...]:
    """Switzerland's checks (batch 14.3, ``ch_data``): its bank's portal and feed; its yields, policy rate and mortgage rates as the daily job last baked them; debt, GDP, interest, the levels, balance of payments, prices, population, and where its series are joined."""
    return (
        Check("snb_ch_portal", "Swiss National Bank, which edition of its four cubes is out, and its feed's 10-year (daily)", DAILY, _ch_portal),
        Check("snb_ch_10y", "Swiss National Bank's 10-year yield, the feed's days after the cube's, as the daily job last baked it", DAILY + 1, _ch_yields("10y")),
        Check("snb_ch_yields", "Swiss National Bank's other seven yields (daily, a month at a time), as baked", SNB_YIELDS, _ch_yields("1y", "2y", "3y", "5y", "7y", "20y", "30y")),
        Check("snb_ch_policy", "Swiss National Bank's policy rate (daily), the BIS's to 2019-06-12, as baked", DAILY + 2, _rate(rates.ch_policy_target)),
        *(Check(f"snb_ch_mortgage_{term}", f"Swiss National Bank's mean of the banks' published mortgage rates, {term} (monthly), as baked", SNB_MORTGAGES, _rate(partial(rates.mortgage_rate, term, "ch")))
          for term in ch_data.CH_MORTGAGE_SERIES),
        Check("fred_ch_debt", "FRED QCHGANXDCA Swiss general government debt (the BIS's, quarterly)", BIS_CREDIT, _ch_column(ch_data.fetch_debt, CH.debt_column, include_debt=True)),
        Check("est_ch_gdp", "Eurostat namq_10_gdp Swiss GDP (four quarters' sums), the IMF's years to 1994", QUARTERLY, _ch_column(ch_data.fetch_gdp, GDP_COLUMN)),
        Check("est_ch_interest", "Eurostat gov_10q_ggnfa Swiss interest (four quarters' sums)", QUARTERLY, _ch_column(ch_data.fetch_interest, CH.interest_column, include_interest=True)),
        Check("imf_ch_levels", "IMF GFS_BS Swiss debt by level: federal, cantonal, municipal (yearly)", IMF_YEARLY,
              _ch_column(ch_data.fetch_components, *(component_column("debt", letter) for letter in "fpm"), include_debt=True, include_interest=False, components="fpm")),
        Check("est_ch_levels", "Eurostat gov_10q_ggnfa Swiss interest by level (four quarters' sums)", QUARTERLY,
              _ch_column(ch_data.fetch_components, *(component_column("interest", letter) for letter in "fpm"), include_debt=False, include_interest=True, components="fpm")),
        Check("snb_ch_bop", "Swiss National Bank's current account credits and debits (four quarters' sums, --payments), as baked", QUARTERLY, _ch_payments),
        Check("imf_ch_cpi", "IMF CPI Swiss consumer prices, 12-month rise (--inflation)", PRICES, _rate(partial(rates.inflation_rate, "ch"))),
        Check("fred_ch_population", "FRED POPTOTCHA647NWDB Swiss population (yearly, midyear)", ANNUAL, _ch_population),
        Check("ch_joins", "Swiss series where two are joined (a measurement)", None, _ch_joins),
    )


# The FRED German series not fetched from the laptop on 2026-10-06 (timed out
# with a browser's User-Agent; the program fetches FRED without one).
_DE_FRED_SERIES = ("IRLTLT01DEM156N", "INTDSRDEM193N", "IR3TIB01DEM156N", "IRSTCI01DEM156N", "CPMNACSCAB1GQDE", "GGGDTADEA188N", "DEUPOPNDQ")


def _de_fred(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    found = []
    for series_id in _DE_FRED_SERIES:
        try:
            values = fetch_fred_csv(series_id).set_index("DATE")[series_id].dropna()
            found.append(f"{series_id} {values.index[0]:%Y-%m} to {values.index[-1]:%Y-%m}")
        except Exception as exc:
            found.append(f"{series_id} failed ({type(exc).__name__})")
    return None, "; ".join(found)


def _census(_config: PlotConfig) -> tuple[pd.Timestamp | None, str]:
    baked = max(pd.Timestamp(date).year for date, _value in EMBEDDED_US_DEBT_BY_LEVEL["p"])
    listed = bake.census_years_listed(baked)
    if listed:
        return None, (
            f"ACTION: fiscal {listed[-1]} is published, baked only to {baked}: the daily job bakes it into "
            "its pull request (or python tools/bake_archives.py --only us, check the charts, commit)"
        )
    return None, f"baked to fiscal {baked}, the newest the Census lists"


CHECKS: tuple[Check, ...] = (
    Check("boc", "Bank of Canada benchmark yields and daily 3-month bill (Valet)", DAILY, _cdn_yields),
    Check("boc_more", "Bank of Canada 1m 6m 1y bills, 3y 7y benchmarks (Valet; --yields:LIST)", DAILY, _cdn_extra_yields),
    Check("boc_debt", "Bank of Canada: GoC market debt outstanding (Valet)", DAILY, _market_debt),
    Check("boc_fx", "Bank of Canada daily exchange rates after FRED's H.10 (Valet; master currency, comparison, --fx)", DAILY, _fx_after_fred),
    Check("statcan_debt", "StatCan 36-10-0467 general government gross debt", QUARTERLY, _cdn_column(cdn_data.fetch_cdn_debt, CDN_DEBT_COLUMN)),
    Check("statcan_gdp", "StatCan 36-10-0104 GDP", QUARTERLY, _cdn_column(cdn_data.fetch_cdn_gdp, GDP_COLUMN)),
    Check("statcan_interest", "StatCan 10-10-0015 interest", QUARTERLY, _cdn_column(cdn_data.fetch_cdn_interest, CDN_INTEREST_COLUMN)),
    Check("statcan_levels", "StatCan 10-10-0015 debt and interest by level", QUARTERLY, _cdn_levels),
    Check("statcan_population", "StatCan 17-10-0009 population", QUARTERLY, _cdn_population),
    # Batch 49: what stands in for Statistics Canada's vectors on a day it does not answer, against them.
    Check("statcan_stand_ins", "Stand-ins for StatCan: Valet's CPI copies, FRED's NGDPSAXDCCAQ, the IMF's interest (a measurement)", None, _statcan_stand_ins),
    Check("fred_yields", "FRED Treasury yields (DGS3MO, DGS2, DGS5, DGS10, DGS30)", DAILY, _us_yields),
    Check("fred_yields_more", "FRED Treasury yields (DGS1MO, DGS6MO, DGS1, DGS3, DGS7, DGS20)", DAILY, _us_extra_yields),
    Check("fred_gfdebtn", "FRED GFDEBTN federal debt", QUARTERLY, _fred("GFDEBTN", quarterly=True)),
    Check("fred_slgsdodns", "FRED SLGSDODNS state and local debt", QUARTERLY, _fred("SLGSDODNS", quarterly=True)),
    # Batch 54.55: debt at market value: the Dallas Fed's federal debt by the month, Statistics Canada's, and the BIS's, with its
    # face values the comparison of the two reads (Japan's, Australia's and Switzerland's have checks of their own); and how the
    # BIS's face value stands to each chart's own line, and where its market value only repeats it.
    Check("fred_mvgfd", "FRED MVGFD027MNFRBDAL federal debt at market value (the Dallas Fed's, monthly)", MONTHLY, _fred_month(us_data.US_FEDERAL_MARKET_VALUE_SERIES_ID)),
    Check("statcan_market_debt", "StatCan 36-10-0467 general government debt, its securities at market value", QUARTERLY,
          lambda config: _cdn_column(cdn_data.fetch_cdn_debt, CDN_MARKET_DEBT_COLUMN)(replace(config, debt_aggregates=("market",)))),
    *(Check(f"fred_{code.lower()}", f"FRED {code} general government debt at {'market' if code[4] == 'M' else 'face'} value (the BIS's, quarterly)", BIS_CREDIT, _fred(code, quarterly=True))
      for code in market_value.MARKET_VALUE_FRED_SERIES if code not in ("QJPGANXDCA", "QAUGANXDCA", "QCHGANXDCA")),
    Check("market_values", "The BIS's face value against each chart's debt, and the market value where it repeats it (a measurement)", None, _market_value_joins),
    Check("fred_gdp", "FRED GDP", QUARTERLY, _fred("GDP", quarterly=True)),
    Check("fred_interest", "FRED A180RC1Q027SBEA government interest", QUARTERLY, _fred("A180RC1Q027SBEA", quarterly=True)),
    Check("fred_interest_f", "FRED A091RC1Q027SBEA federal interest", QUARTERLY, _fred("A091RC1Q027SBEA", quarterly=True)),
    Check("fred_interest_n", "FRED B111RC1Q027SBEA state and local interest", QUARTERLY, _fred("B111RC1Q027SBEA", quarterly=True)),
    Check("fred_interest_p", "FRED W756RC1A027NBEA state interest (annual)", ANNUAL, _fred("W756RC1A027NBEA", quarterly=False)),
    Check("fred_interest_m", "FRED W856RC1A027NBEA local interest (annual)", ANNUAL, _fred("W856RC1A027NBEA", quarterly=False)),
    Check("fred_population", "FRED B230RC0Q173SBEA population", QUARTERLY, _fred("B230RC0Q173SBEA", quarterly=True)),
    # Batch 43.3: the U.S. trade each month, its quarters after the international transactions' last.
    Check("fred_trade_monthly", "FRED BOPTEXP, BOPTIMP monthly trade (--payments:trade, steering the current account)", MONTHLY, _fred_monthly_trade),
    Check("statcan_trade_monthly", "StatCan 12-10-0011 goods, 12-10-0144 services, monthly trade (--payments:trade, steering the current account)", MONTHLY,
          _statcan_monthly_trade),
    # Batch 9.1: each nation's official rate (--policy, --policy:target) and its market's (--policy:market).
    Check("fred_target", "FRED FEDFUNDS, DFEDTAR, DFEDTARL, DFEDTARU fed funds target (--policy)", DAILY, _rate(rates.us_policy_target)),
    Check("fred_dff", "FRED DFF effective federal funds rate (--policy:market)", DAILY, _rate(rates.us_policy_market)),
    Check("boc_target", "Bank of Canada Bank Rate V122530, V80691310, target CBC20210 (--policy)", DAILY, _rate(rates.cdn_policy_target)),
    Check("boc_corra", "Bank of Canada CORRA AVG.INTWO (--policy:market)", DAILY, _rate(rates.cdn_policy_market)),
    # Batch 32: the policy rate as announced, before the series has it.
    Check("boc_announced", "Bank of Canada press releases: the target as announced (--policy)", ANNOUNCED,
          _announced(lambda: announced.boc_releases(rates.CDN_BANK_RATE_ABOVE_TARGET), rates.cdn_policy_target,
                     f"Valet's {rates.CDN_TARGET_SERIES}")),
    # Batch 32.7: the U.S. range as announced, read from the Federal Reserve's feed, statement and note.
    Check("fed_announced", "Federal Reserve press releases: the target range as announced (--policy)", ANNOUNCED, _fed_announced),
    Check("policy_joins", "Policy rates: what their joins rest on (a measurement)", None, _policy_joins),
    Check("fred_mortgage30", "FRED MORTGAGE30US (--mortgages:30)", DAILY, _rate(partial(rates.mortgage_rate, "30"))),
    Check("fred_mortgage15", "FRED MORTGAGE15US (--mortgages:15)", DAILY, _rate(partial(rates.mortgage_rate, "15"))),
    Check("boc_mortgage5", "Bank of Canada V80691335 posted 5-year, StatCan 34-10-0145 before", DAILY, _rate(partial(rates.mortgage_rate, "5"))),
    Check("boc_mortgage3", "Bank of Canada V80691334 posted 3-year", DAILY, _rate(partial(rates.mortgage_rate, "3"))),
    Check("boc_mortgage1", "Bank of Canada V80691333 posted 1-year", DAILY, _rate(partial(rates.mortgage_rate, "1"))),
    Check("boc_mortgage5v", "Bank of Canada BROKER_AVERAGE_5YR_VRM 5-year variable", DAILY, _rate(partial(rates.mortgage_rate, "5v"))),
    Check("boc_prime", "Bank of Canada V80691311 prime rate", WEEKLY_NEXT_DAY, _rate(partial(rates.mortgage_rate, "prime", "cdn"))),
    # Batch 9.4: the U.S. banks' prime loan rate, the prime term on the U.S. chart.
    Check("fred_dprime", "FRED DPRIME bank prime loan rate (--mortgages:prime, U.S.)", DAILY, _rate(partial(rates.mortgage_rate, "prime", "us"))),
    Check("statcan_mortgage", "StatCan 34-10-0145 CMHC 5-year rate (monthly; before 1975)", None, _cmhc_history),
    # Batch 13.1: each nation's 12-month rise in consumer prices, through the program's own reader.
    Check("fred_cpi", "FRED CPIAUCNS consumer prices, 12-month rise (--inflation)", PRICES, _rate(partial(rates.inflation_rate, "us"))),
    Check("statcan_cpi", "StatCan 18-10-0004 consumer prices, 12-month rise (--inflation)", PRICES, _rate(partial(rates.inflation_rate, "cdn"))),
    Check("ons_cpi", "ONS D7G7 CPI 12-month rate, the millennium index before 1989 (--inflation)", PRICES, _rate(partial(rates.inflation_rate, "uk"))),
    Check("bbk_cpi", "Bundesbank BBDP1 consumer prices, 12-month rise (--inflation)", PRICES, _rate(partial(rates.inflation_rate, "de"))),
    # Batch 13.2: the UK's index itself, D7BT (the others' indexes are the rises' above), through the program's reader.
    Check("ons_cpi_index", "ONS D7BT CPI index, the millennium index before 1988 (--constant)", PRICES,
          lambda _config: (_last(prices.uk_consumer_prices()), "D7BT from 1988-01, the millennium index before")),
    # Batch 13.4: the seasonally adjusted indexes (the ONS publishes none), through the program's reader.
    Check("fred_cpi_sa", "FRED CPIAUCSL CPI index, seasonally adjusted (13.4)", PRICES,
          lambda _config: (_last(prices.consumer_prices("us", adjusted=True)), "from 1947-01")),
    Check("statcan_cpi_sa", "StatCan 18-10-0006 CPI index, seasonally adjusted (13.4)", PRICES,
          lambda _config: (_last(prices.consumer_prices("cdn", adjusted=True)), "from 1992-01")),
    Check("bbk_cpi_sa", "Bundesbank BBDP1 CPI index, calendar and seasonally adjusted (13.4)", PRICES,
          lambda _config: (_last(prices.consumer_prices("de", adjusted=True)), "from 1991-01")),
    Check("fred_t10y2y", "FRED T10Y2Y against the program's 10y-2y spread (--spreads)", DAILY, _spread_crosscheck("T10Y2Y", ("10y", "2y"))),
    Check("fred_t10y3m", "FRED T10Y3M against the program's 10y-3m spread (--spreads)", DAILY, _spread_crosscheck("T10Y3M", ("10y", "3m"))),
    Check("treasury_yields", "U.S. Treasury daily par yield curve (all eleven terms)", DAILY, _treasury_yields),
    # The real yields (batch 13.3).
    Check("fred_real", "FRED real yields (DFII5, DFII7, DFII10, DFII20, DFII30)", DAILY, _real_yields(us_data.fetch_us_yields, REAL_YIELD_TERMS)),
    Check("treasury_real", "U.S. Treasury daily real yield curve (its five terms)", DAILY, _treasury_real_yields),
    Check("boc_real", "Bank of Canada Real Return Bonds' long-term yield", DAILY, _real_yields(cdn_data.fetch_cdn_yields, ("r30",))),
    Check("boe_real", "Bank of England real spot curve, 5 7 10 20 30 years (the current month's file)", DAILY, _real_yields(uk_data.fetch_uk_yields, REAL_YIELD_TERMS)),
    Check("bbk_real", "Bundesbank inflation-linked Federal bonds, r5 r7 r10 worked out between them", DAILY, _real_yields(de_data.fetch_de_yields, ("r5", "r7", "r10"))),
    Check("debt_to_penny", "U.S. Treasury Debt to the Penny", DAILY, _debt_to_penny),
    Check("cnbc_cdn", "CNBC quote feed, Canadian yields (unofficial)", QUOTES, _quotes("cdn")),
    Check("cnbc_cdn_more", "CNBC quote feed, Canadian 1m 6m 1y 3y (unofficial)", QUOTES, _quotes("cdn", EXTRA_CDN_QUOTED)),
    Check("cnbc_us", "CNBC quote feed, U.S. yields (unofficial)", QUOTES, _quotes("us")),
    Check("cnbc_us_more", "CNBC quote feed, U.S. 1m 6m 1y 3y 7y 20y (unofficial)", QUOTES, _quotes("us", EXTRA_US_COLUMNS)),
    Check("census", "U.S. Census state and local finances: a year newer than baked?", None, _census),
    # The UK (batch 3).
    Check("boe_yields", "Bank of England par yields IUDSNPY, IUDMNPY, IUDLNPY (5, 10, 20 years), the check of those worked out", DAILY, _uk_yields),
    Check("boe_curves", "Bank of England nominal curve (1 to 30 years, worked out) and swaps (1 3 months), the current month's file", DAILY, _uk_curves),
    Check("boe_bank_rate", "Bank of England Bank Rate IUDBEDR (--policy)", DAILY, _rate(rates.uk_policy_target)),
    Check("boe_sonia", "Bank of England SONIA IUDSOIA (--policy:market)", DAILY, _rate(rates.uk_policy_market)),
    Check("boe_announced", "Bank of England news: Bank Rate as announced (--policy)", ANNOUNCED,
          _announced(announced.boe_releases, rates.uk_policy_target, f"the Bank of England's {rates.UK_POLICY_SERIES}")),
    Check("boe_mortgage2f", "Bank of England IUMBV34 quoted 2-year fixed", MONTHLY, _rate(partial(rates.mortgage_rate, "2f"))),
    Check("boe_mortgage3f", "Bank of England IUMBV37 quoted 3-year fixed", MONTHLY, _rate(partial(rates.mortgage_rate, "3f"))),
    Check("boe_mortgage5f", "Bank of England IUMBV42 quoted 5-year fixed", MONTHLY, _rate(partial(rates.mortgage_rate, "5f"))),
    Check("boe_mortgage_svr", "Bank of England IUMTLMV standard variable rate", MONTHLY, _rate(partial(rates.mortgage_rate, "svr"))),
    # Batch 9.5: the tracker, Bank Rate (IUDBEDR) from 1997 plus its default margin.
    Check("boe_tracker", "Bank of England IUDBEDR Bank Rate as the UK tracker", DAILY,
          _rate(partial(rates.mortgage_rate, "tracker", "uk", DEFAULT_TRACKER_MARGIN))),
    # The ONS's, through the program's own fetchers (batch 19.2): the whole series asked for, as the ONS
    # cannot be asked for less, its last 24 months joined to the bake; a WARN if the ONS fails. uk_joins
    # reads them so too (the debt by month: 1975-03-31 is the first month and the first quarter's end).
    Check("ons_debt", "ONS BKPX general government gross debt (monthly)", QUARTERLY, _uk_ons(uk_data.fetch_uk_debt, UK_DEBT_COLUMN)),
    Check("ons_net_debt", "ONS HF6W public sector net debt ex banks (monthly)", QUARTERLY, _uk_ons(uk_data.fetch_uk_debt, UK_NET_DEBT_COLUMN)),
    Check("ons_gdp", "ONS YBHA GDP (four-quarter sums)", QUARTERLY, _uk_ons(uk_data.fetch_uk_gdp, GDP_COLUMN)),
    # Batch 43.3: the same series published sooner, their quarters after the main dataset's last.
    Check("ons_gdp_sooner", "ONS YBHA in the GDP first quarterly estimate (PN2)", QUARTERLY, _ons_sooner(("YBHA",))),
    Check("ons_trade_sooner", "ONS IKBH, IKBI in the monthly trade release (MRET)", QUARTERLY, _ons_sooner(("IKBH", "IKBI"))),
    Check("ons_interest", "ONS NMYX general government interest (four-quarter sums)", QUARTERLY, _uk_ons(uk_data.fetch_uk_interest, UK_INTEREST_COLUMN)),
    Check("ons_central", "ONS BKPW central government debt (monthly)", QUARTERLY,
          _uk_ons(uk_data.fetch_uk_components, component_column("debt", "f"), components="fm")),
    Check("ons_local", "ONS MDYT local government debt", QUARTERLY,
          _uk_ons(uk_data.fetch_uk_components, component_column("debt", "m"), components="fm")),
    Check("ons_int_central", "ONS NMFX central government interest", QUARTERLY,
          _uk_ons(uk_data.fetch_uk_components, component_column("interest", "f"), components="fm")),
    Check("ons_int_local", "ONS NUGW local government interest", QUARTERLY,
          _uk_ons(uk_data.fetch_uk_components, component_column("interest", "m"), components="fm")),
    Check("ons_population", "ONS EBAQ UK population", QUARTERLY, _uk_population),
    Check("cnbc_uk", "CNBC quote feed, UK gilt yields, 1 to 30 years (unofficial)", QUOTES, _quotes("uk", tuple(QUOTE_SYMBOLS["uk"]))),
    Check("uk_joins", "UK history against the live series where they meet (a measurement)", None, _uk_joins),
    # Germany (batch 4). The yields as the program reads them (batch 19.2): their bake and recent part, a
    # WARN if the Bundesbank fails or sends its bot check; de_joins reads the 10-year so too.
    Check("bbk_yields", "Bundesbank Svensson yields 1 2 5 7 10 20 30 years (daily)", DAILY, _de_yields),
    Check("ecb_policy", "ECB main refinancing rate, fixed and minimum bid (--policy)", None, _rate(rates.de_policy_target)),
    # Batch 9.6: the Bundesbank's discount rate before 1999, baked.
    Check("bbk_discount", "Bundesbank discount rate 1948-1998 (baked) against BBIN1's month-end values", None, _de_discount),
    Check("ecb_overnight", "ECB EONIA, then €STR (--policy:market)", DAILY, _rate(rates.de_policy_market)),
    Check("ecb_mortgage1_5", "ECB MIR German housing loans, fixed over 1 to 5 years", MONTHLY, _rate(partial(rates.mortgage_rate, "1-5", "de"))),
    Check("ecb_mortgage5_10", "ECB MIR German housing loans, fixed over 5 to 10 years", MONTHLY, _rate(partial(rates.mortgage_rate, "5-10", "de"))),
    Check("ecb_mortgage10", "ECB MIR German housing loans, fixed over 10 years", MONTHLY, _rate(partial(rates.mortgage_rate, "over10", "de"))),
    Check("ecb_mortgage_var", "ECB MIR German housing loans, variable or fixed up to 1 year (9.8)", MONTHLY,
          _rate(partial(rates.mortgage_rate, "var", "de"))),
    Check("ecb_debt_annual", "ECB GFS German debt, year-ends (before 2000)", None, _de_annual_debt),
    # Eurostat's, through the program's own fetchers (batch 19.2): their bake and one recent part per
    # dataset, a WARN if Eurostat fails; de_joins reads them so too.
    Check("est_debt", "Eurostat gov_10q_ggdebt German debt (quarterly)", QUARTERLY, _de_column(de_data.fetch_de_debt, DE_DEBT_COLUMN)),
    Check("est_gdp", "Eurostat namq_10_gdp German GDP (four-quarter sums)", QUARTERLY, _de_column(de_data.fetch_de_gdp, GDP_COLUMN)),
    Check("est_interest", "Eurostat gov_10q_ggnfa German interest (four-quarter sums)", QUARTERLY, _de_column(de_data.fetch_de_interest, DE_INTEREST_COLUMN)),
    Check("est_federal", "Eurostat S1311 German federal debt", QUARTERLY, _de_column(de_data.fetch_de_components, component_column("debt", "f"), components="fpm")),
    Check("est_laender", "Eurostat S1312 Laender debt", QUARTERLY, _de_column(de_data.fetch_de_components, component_column("debt", "p"), components="fpm")),
    Check("est_local", "Eurostat S1313 German local debt", QUARTERLY, _de_column(de_data.fetch_de_components, component_column("debt", "m"), components="fpm")),
    Check("est_int_federal", "Eurostat S1311 German federal interest", QUARTERLY,
          _de_column(de_data.fetch_de_components, component_column("interest", "f"), components="fpm")),
    Check("est_population", "Eurostat namq_10_pe and demo_pjan German population", QUARTERLY, _de_population),
    Check("cnbc_de", "CNBC quote feed, German yields, 1 2 5 7 10 20 30 years (unofficial)", QUOTES, _quotes("de", tuple(de_data.DE_YIELD_SERIES))),
    Check("de_joins", "German history against the live series where they meet (a measurement)", None, _de_joins),
    Check("de_fred", "FRED German series still to be measured (a note)", None, _de_fred),
    # The euro area's nations after Germany (batch 14.3, ``euro_data``): each one's checks.
    *(check for nation in euro_data.EURO_NATIONS.values() for check in _euro_checks(nation)),
    # Denmark (batch 14.3, decision 212), beside the euro area.
    *_dk_checks(),
    # Norway (batch 14.3, decision 215), beside the euro area.
    *_no_checks(),
    # The metals (54.13 and 56.2 (c), ``metals``): each day's and its second source, each month's, the prices of the moment.
    *(Check(f"frankfurter_{metal.lower()}", f"Frankfurter {metal}, dollars per troy ounce (daily)", DAILY,
            partial(_metal_days, metal)) for metal in METAL_CODES),
    Check("nbp_gold", "Poland's central bank, gold in dollars per troy ounce (daily; gold's second source)", DAILY, _second_gold),
    Check("worldbank_metals", "World Bank Pink Sheet, gold, silver, platinum and eight other commodities (monthly)", MONTHLY, _world_bank_metals),
    # Alberta's oil and gas (56.10), three requests each, eleven seconds apart: the files the daily job alone asks for, and its dashboard.
    Check("alberta_oil", "Government of Alberta, Western Canadian Select, U.S. dollars per barrel (monthly): its yearly file and its dashboard", MONTHLY, _alberta_oil),
    Check("alberta_gas", "Government of Alberta, gas at AB-NIT (AECO), Canadian dollars per gigajoule (monthly): its newest calculation, and its dashboard's reference price", ALBERTA_GAS, _alberta_gas),
    *(Check(f"russia_{metal.lower()}", f"Russia's central bank, {metal} in dollars per troy ounce (daily; its second source)", DAILY, partial(_second_metal, metal)) for metal in metals.BANK_OF_RUSSIA_CODES),
    *(Check(f"imf_{metal.lower()}", f"IMF primary commodity prices, {metal} (monthly)", MONTHLY, partial(_imf_metal, metal)) for metal in metals.IMF_MONTHS),
    Check("cnbc_metals", "CNBC quote feed, the four metals (unofficial), and gold-api.com's", QUOTES, _metal_quotes),
    # Governments' revenue (batch 58.1): the one source nothing else asks, and what is baked of all.
    Check("oecd_revenue", "OECD Table 12, government revenue of Japan, South Korea, Australia and Mexico (yearly), which the daily job alone asks", IMF_YEARLY, _oecd_revenue),
    Check("oecd_shares", "OECD financial market table, share prices of thirty nations (monthly), which the daily job alone asks", MONTHLY, _oecd_shares),
    Check("companies", "SEC, five companies' market values at the last quarter baked, and four's earnings and revenue a share, worked out afresh, which the daily job alone asks", QUARTERLY, _companies),
    Check("companies_abroad", "SEC, the prices of the companies not listed in New York at the last quarter baked, from two families' index funds, which the daily job alone asks", QUARTERLY, _companies_abroad),
    Check("revenue_files", "each nation's government revenue as baked (by the quarter or the year)", IMF_YEARLY, _revenue_files),
    # The listed companies' value (25.1), which the daily job alone asks; a quarter's figures about four months after it, a year's some months more.
    Check("listed_oecd", "OECD Table 720, listed shares of eighteen nations (quarterly), which the daily job alone asks", IMF_YEARLY, _listed_oecd),
    Check("listed_world_bank", "World Bank, market value of the companies on eight nations' exchanges (yearly), which the daily job alone asks", IMF_YEARLY, _listed_world_bank),
    Check("listed_others", "listed companies' value: the Federal Reserve's less funds' shares, the Bank of Japan's (quarterly), Eurostat's 27 (yearly)", IMF_YEARLY, _listed_others),
    # The EIA's energy prices (56.2, ``commodities``), as drawn.
    *(Check(f"fred_{code.lower()}", f"FRED {series}, {COMMODITY_NAMES[code]}, dollars per {COMMODITY_UNITS[code].box} (daily; the EIA's)", WEEKLY_NEXT_DAY,
            partial(_energy_days, code)) for code, series in commodities.SPOT_SERIES.items()),
    # Japan (batch 14.3, ``jp_data``).
    *_jp_checks(),
    # Australia (batch 14.3, ``au_data``).
    *_au_checks(),
    # South Korea (batch 14.3, ``kr_data``).
    *_kr_checks(),
    # India (batch 14.3, ``in_data``).
    *_in_checks(),
    # China (batch 14.3, ``cn_data``).
    *_cn_checks(),
    *_mx_checks(),
    *_za_checks(),
    *_br_checks(),
    *_ch_checks(),
    *_se_checks(),
    *(check for nation in (euro_data.POLAND, euro_data.CZECHIA, euro_data.HUNGARY, euro_data.ROMANIA) for check in _ce_checks(nation)),
    *_euro_checks(euro_data.EUROPEAN_UNION),
    *_nz_checks(),
    *_is_checks(),
)


def run_check(check: Check, config: PlotConfig) -> tuple[str, list[str]]:
    """Run one check; return its report line and any lines to print under it."""
    output = io.StringIO()
    try:
        with contextlib.redirect_stdout(output):
            newest, note = check.run(config)
    except Exception as exc:
        detail = traceback.format_exception_only(type(exc), exc)[-1].strip()
        return f"{check.name:18} {'':10} {'':>5}  FAIL   {check.what}", [detail]
    warnings = [line.strip() for line in output.getvalue().splitlines() if "Warning:" in line]
    if check.max_age_days is None:
        status, date_text, age_text = ("NOTE" if note.startswith("ACTION") else "OK"), "", ""
    elif newest is None:
        status, date_text, age_text = "FAIL", "", ""
        note = note or "no values"
    else:
        age = (TODAY - newest.normalize()).days
        status = "STALE" if age > check.max_age_days else "OK"
        date_text, age_text = f"{newest:%Y-%m-%d}", str(age)
    if warnings and status != "FAIL":
        status = "WARN"
    lines = ([note] if note else []) + warnings
    return f"{check.name:18} {date_text:10} {age_text:>5}  {status:5}  {check.what}", lines


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--only", help="comma-separated check names")
    parser.add_argument("--list", action="store_true", help="list the checks and exit")
    args = parser.parse_args(argv)
    if args.list:
        for check in CHECKS:
            print(f"{check.name:18} {check.what}")
        return 0
    checks = CHECKS if not args.only else tuple(check for check in CHECKS if check.name in args.only.split(","))
    unknown = [name for name in (args.only or "").split(",") if name and name not in {check.name for check in CHECKS}]
    if unknown:
        # Checking nothing must not read as a pass (a check name from another branch).
        parser.error(f"no such check: {', '.join(unknown)} (--list shows them)")

    # The program's own settings for a chart ending today, with --cur and every curve.
    config = parse_args(["--no-gui", "-c", "-u", "--d:fnpm", "--i", "--gdp", "--y", f"--s:{RECENT:%Y-%m-%d}"])
    print(f"Checking {len(checks)} source(s) on {TODAY:%Y-%m-%d} …")
    print(f"{'check':18} {'newest':10} {'age':>5}  status  source")
    failed = False
    for check in checks:
        line, notes = run_check(check, config)
        print(line, flush=True)
        for note in notes:
            print(f"{'':20}{note}")
        failed |= " WARN " in line or " FAIL " in line
    print("All sources answered as expected." if not failed else "Some sources need attention (WARN / FAIL above).")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
