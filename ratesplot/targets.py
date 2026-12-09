"""The central banks' inflation targets, and the made-up real rate drawn from them: "N-year less target" (batch 51.4 (b)).

Terry, 2026-12-09 (decision 206, "Yes, the target"), after a test of three made-up real rates against the market's
real yields where both exist (the U.S., the UK, Canada and Germany, monthly, 2003 to 2026-09): the nominal yield of
a term less (1) the 12-month rise in consumer prices was 1.20 points from the market's real yield on average, less
(2) the average yearly rise over as many past years as the term 0.68, and less (3) the central bank's inflation
target 0.61 (0.41 without the UK, whose index-linked gilts pay on the retail prices index, about a point above the
CPI). So where a nation has a nominal term of 5 to 30 years but no market real yield of it (``config.Nation``'s
``yield_terms``, the codes ``config.LESS_TARGET_TERMS``), its chart may draw "10-Year Yield Less Target": the nominal
yield less the target its central bank had in force that day. It is the nominal line moved down by the target, with
no movement of its own, and never the market's r10.

Each bank's own target from the day it took effect, read from the bank's own statement on 2026-12-09 (its address
beside it); a range at its midpoint; nothing before a nation's first target. The Fed's and the Bank of England's are
not here: the U.S. and the UK have a market real yield at every nominal term they have.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np
import pandas as pd

from .config import (
    DATE_COLUMN,
    EURO_NATION_KEYS,
    LESS_TARGET_NOMINAL,
    LESS_TARGET_TERMS,
    YIELD_TERMS,
    PlotConfig,
    nation_by_key,
)
from .de_data import YIELD_HISTORY_ATTR


@dataclass(frozen=True)
class InflationTarget:
    """A central bank's inflation target through time, as its own statements set it."""

    bank: str  # in messages and the help: "the Bank of Canada"
    # (date, target in percent): joined by straight lines between them, held after the last, none before the first.
    knots: tuple[tuple[str, float], ...]
    sources: tuple[str, ...]  # the bank's own statements, read 2026-12-09

    @property
    def start(self) -> pd.Timestamp:
        """The day its first target took effect."""
        return pd.Timestamp(self.knots[0][0])


# Bank of Canada Review, March 1991, "Targets for reducing inflation": on 26 February 1991 the Governor and the
# Minister of Finance set out targets for the 12-month rise in the CPI of 3% by the end of 1992, 2 1/2% by the middle
# of 1994 and 2% by the end of 1995, each "the midpoint of a target band of plus or minus one percentage point", with
# "no explicit target" for 1991 itself. The path is the one the Bank's own chart drew (its Chart I; Terry, 2026-12-09):
# the band's midpoint, straight between the targets' dates, and before the first the band it drew for the interim from
# December 1990, about 4.8 on the day of the announcement and 3.8, its "interim guidepost", in December 1991. These two
# are read off the scanned chart, good to about 0.1 (the three targets read off it the same way: 3.02, 2.50, 1.98), and
# leave out the effect of the GST of January 1991, as the Bank's interim band does. In December 1993 the range of 1 to
# 3% was set from the end of 1995 (extended in 1998); its 2% midpoint renewed in 2001 and each five years since, most
# recently to 2031.
BANK_OF_CANADA = InflationTarget(
    "the Bank of Canada",
    (("1991-02-26", 4.8), ("1991-12-31", 3.8), ("1992-12-31", 3.0), ("1994-06-30", 2.5), ("1995-12-31", 2.0)),
    (
        "https://www.bankofcanada.ca/wp-content/uploads/2011/12/bocreview-mar1991.pdf",
        "https://www.bankofcanada.ca/1998/02/inflation-control-targets-extended/",
        "https://www.bankofcanada.ca/core-functions/monetary-policy/agreement-inflation-control-target/",
    ),
)
# The ECB's definition of price stability of 13 October 1998, "a year-on-year increase in the HICP for the euro area
# of below 2%", drawn as 2 from 1 January 1999, when its single monetary policy began; "close to 2%" from 8 May 2003;
# a symmetric 2% target from 8 July 2021. Nothing before 1999: the Bundesbank's price norm was no inflation target,
# and the Banco de España's own target of 1995 to 1998 is left out (decision 206's calls).
EUROPEAN_CENTRAL_BANK = InflationTarget(
    "the European Central Bank",
    (("1999-01-01", 2.0),),
    (
        "https://www.ecb.europa.eu/press/pr/date/1998/html/pr981013_1.en.html",
        "https://www.ecb.europa.eu/ecb/history-arts-culture/history/emu/html/index.en.html",
        "https://www.ecb.europa.eu/press/pr/date/2003/html/pr030508_2.en.html",
        "https://www.ecb.europa.eu/press/pr/date/2021/html/ecb.pr210708~dc78cc4b0d.en.html",
    ),
)
# The Bank of Japan's "price stability target" of 2% in the CPI's year-on-year rise, set in January 2013 (the
# framework released 22 January 2013); its page names nothing before it.
BANK_OF_JAPAN = InflationTarget(
    "the Bank of Japan",
    (("2013-01-22", 2.0),),
    ("https://www.boj.or.jp/en/mopo/outline/target.htm",),
)
# The Reserve Bank of Australia's 2 to 3%, at its midpoint (the Board aims for the midpoint: Statement on the Conduct of
# Monetary Policy, 10 July 2025), from Governor Fraser's speech of 31 March 1993, the first of the Bank's statements of
# 2 to 3% (the Bank dates its target to "the early 1990s" and counts it from 1993; the first Statement with the
# Treasurer, 14 August 1996).
RESERVE_BANK_OF_AUSTRALIA = InflationTarget(
    "the Reserve Bank of Australia",
    (("1993-03-31", 2.5),),
    (
        "https://www.rba.gov.au/speeches/1993/sp-gov-310393.html",
        "https://www.rba.gov.au/education/resources/explainers/australias-inflation-target.html",
        "https://www.rba.gov.au/monetary-policy/framework/stmt-conduct-mp-9-2025-07-10.html",
    ),
)
# Each nation's central bank, by nation key: Germany and the euro area's other nations the ECB's.
TARGETS: dict[str, InflationTarget] = {
    "cdn": BANK_OF_CANADA,
    "de": EUROPEAN_CENTRAL_BANK,
    **{key: EUROPEAN_CENTRAL_BANK for key in EURO_NATION_KEYS},
    "jp": BANK_OF_JAPAN,
    "au": RESERVE_BANK_OF_AUSTRALIA,
}


def target_on(key: str, dates: pd.DatetimeIndex | pd.Series) -> np.ndarray:
    """Return the target of nation ``key``'s central bank in force on each of ``dates``: NaN before its first, or with none."""
    days = pd.DatetimeIndex(dates)
    values = np.full(len(days), np.nan)
    target = TARGETS.get(key)
    if target is None or not len(days):
        return values
    knot_days = pd.DatetimeIndex([day for day, _value in target.knots]).as_unit("ns").asi8
    at = days.as_unit("ns").asi8
    inside = at >= knot_days[0]
    values[inside] = np.interp(at[inside], knot_days, [value for _day, value in target.knots])
    return values


def _offered(key: str, config: PlotConfig) -> tuple[str, ...]:
    """The made-up real rates nation ``key``'s chart draws: those chosen that it offers."""
    if not config.include_yield:
        return ()
    nation = nation_by_key(key)
    return tuple(term for term in config.yield_terms if term in LESS_TARGET_TERMS and term in nation.yield_terms)


def market_config(key: str, config: PlotConfig, *, quiet: bool = False) -> PlotConfig:
    """Return the config nation ``key``'s yields are fetched with: each made-up real rate it offers as its nominal term.

    One it does not offer is left off with a note, saying why (its market real yield of the term, or no nominal yield
    of it), where the chart draws other yields (with none, ``plotting._warn_no_yields`` warns); ``quiet``, without.
    Without a made-up rate chosen, ``config`` itself.
    """
    chosen = [term for term in config.yield_terms if term in LESS_TARGET_TERMS]
    if not chosen:
        return config
    nation = nation_by_key(key)
    offered = _offered(key, config)
    if not quiet and config.include_yield and nation.view("yield_terms", config.yield_terms):
        for term in chosen:
            if term in offered:
                continue
            years = term[1:]
            why = (
                f"it has the market's {years}-year real yield (r{years})" if f"r{years}" in nation.yield_terms
                else f"it has no {years}-year yield"
            )
            print(f"  Note: no {nation.adjective} {YIELD_TERMS[term]}: {why}; the {nation.adjective} chart is drawn without it.")
    market = {term for term in config.yield_terms if term not in LESS_TARGET_TERMS} | {LESS_TARGET_NOMINAL[term] for term in offered}
    return replace(config, yield_terms=tuple(term for term in YIELD_TERMS if term in market))


def with_less_target(yields: pd.DataFrame, key: str, config: PlotConfig) -> pd.DataFrame:
    """Return nation ``key``'s yields, fetched with ``market_config``, with a column for each made-up real rate drawn.

    Each is its nominal term's values less the target in force on each row's date (``target_on``), blank before the
    bank's first; its monthly part as long as the nominal's (``YIELD_HISTORY_ATTR``), so it is drawn as the nominal is,
    as steps and then a line. A nominal column fetched for it alone is dropped, so the frame holds what it would
    without the made-up rates, and those.
    """
    terms = _offered(key, config)
    if not terms or yields.empty:
        return yields
    plain =replace(config, yield_terms=tuple(term for term in config.yield_terms if term not in LESS_TARGET_TERMS))
    for_these_alone = {YIELD_TERMS[LESS_TARGET_NOMINAL[term]] for term in terms} - set(plain.fetched_yield_columns)
    frame = yields.copy()
    frame.attrs = dict(yields.attrs)
    history = dict(frame.attrs.get(YIELD_HISTORY_ATTR, {}))
    dates = frame[DATE_COLUMN] if DATE_COLUMN in frame.columns else frame.index
    target = target_on(key, dates)
    for term in terms:
        nominal = YIELD_TERMS[LESS_TARGET_NOMINAL[term]]
        if nominal not in frame.columns:
            continue
        column = YIELD_TERMS[term]
        frame[column] = frame[nominal].to_numpy(dtype=float) - target
        if nominal in history:
            history[column] = history[nominal]
    if YIELD_HISTORY_ATTR in frame.attrs:
        frame.attrs[YIELD_HISTORY_ATTR] = history
    return frame.drop(columns=[column for column in for_these_alone if column in frame.columns])


def first_days(key: str, config: PlotConfig, inputs: dict[str, pd.Timestamp]) -> dict[str, pd.Timestamp]:
    """Return each made-up real rate nation ``key``'s chart draws, by its name for the coverage warning, with its first day.

    Its first day is its bank's first target's, or its nominal yield's first among ``inputs`` (the nation's inputs by
    name, "5-Year Yield (Banque de France, daily)"), whichever is later: France's 5-year begins in 2004, after the ECB.
    """
    target = TARGETS.get(key)
    if target is None:
        return {}
    firsts = {}
    for term in _offered(key, config):
        nominal = f"{YIELD_TERMS[LESS_TARGET_NOMINAL[term]]} Yield"
        begins = [first for name, first in inputs.items() if name == nominal or name.startswith(f"{nominal} ")]
        firsts[f"{YIELD_TERMS[term]} ({target.bank}'s target from {target.start.date()})"] = max(target.start, min(begins, default=target.start))
    return firsts
