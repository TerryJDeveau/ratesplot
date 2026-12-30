"""The largest companies' market values (batch 57, 14.0), and what each was worth before its shares were listed.

Terry, 2026-12-26: "we would soon add some of the most highly-capitalized global corporations"; "market value would be
the default measure, and maybe the only one used as a ‘currency’". No source publishes these freely, so each figure is
**worked out**: the price of a share at a quarter's end times all the shares outstanding, every class counted, both from
filings with the U.S. Securities and Exchange Commission (``companies_sources`` says how, and how near it comes to what
the companies state themselves). From 1999-03, the first quarter whose holdings were filed as a computer can read them, or
from a later listing. The figures to 2013-03 were read once, by hand, from ten managers' plain-text filings and the
covers of the companies' reports (``G:\\Research\\Claude\\ratesplot_b140\\history``); since 2013-06 the daily job's reader
gives them. All are read from ``ratesplot/data/companies/`` alone (a file a company, U.S. dollars): no drawing asks. A line ends at its last quarter's end, whose figure is out some 45 days after it:
nothing carries it on to today, since carried by the U.S. share index it misses the next quarter's figure by 17 %
(RMS), held level by 19 %.

**Before its listing** (Terry, 2026-12-29: "If there was a way to estimate their enterprise value prior to IPO as a
dashed line, perhaps, that would be valuable (for the others as well)"): all of its shares, preferred ones counted as
converted, at the price some were sold at, or valued at by a fund that held them; the same measure as a listed
company's, so that the dashed line meets the solid one at the listing. Each is an **estimate**, and is called one
wherever it is written: a round's price is the newest shares', whose rights are worth more than the older ones'. Every one
rests on a published price and a published count, named beside it in ``ratesplot/data/companies/before_listing.csv``;
a count not published for the day is the nearest that is, with the sales since whose number is published, and no line is
drawn between two. SpaceX's before 2022-12-31 is estimated: walked back by the shares sold since and by 45 million a year
given to employees, the mean of three published years, its likely error 1 % in 2021 and 6 % in 2015 (Terry, 2026-12-30). Amazon's dashed line ends at its offering, in 1997-05, and its solid one begins in 1999-03: between
them no quarter's price was filed, so nothing is drawn.

As a currency a company is one unit, whole, at its last listed figure (``fx``, ``commodities.prices``); an estimate
prices nothing.
"""

from __future__ import annotations

from functools import cache

import pandas as pd

from .baked import data_file, read_series
from .config import COMPANY_CODES, COMPANY_NAMES

COMPANIES_BAKED_SOURCE = "companies"
BEFORE_LISTING = "before_listing"  # the file of the estimates: company, date, usd, price, shares, kind, source
OFFERING = "offering"  # the kind of a last figure that no listed one follows at once: the shares at the price of their offering


def market_value(code: str, until: pd.Timestamp | None = None) -> pd.Series:
    """What the company ``code`` was worth, U.S. dollars, on the day it was listed where that is in the program, then at each quarter's end; ``until``, the chart's End: nothing after it. Raises where it has no file."""
    values = read_series(COMPANIES_BAKED_SOURCE, code)
    if values is None:
        raise ValueError(f"{COMPANY_NAMES[code]}'s market value is not in the program's history, and no drawing asks for it")
    values = values.dropna().rename(None).rename_axis(None)
    return values if until is None else values.loc[values.index <= until]


@cache
def _before_listing() -> pd.DataFrame:
    """Every estimate: the company's code, the date, U.S. dollars, and where it comes from."""
    path = data_file(COMPANIES_BAKED_SOURCE, BEFORE_LISTING)
    if not path.exists():
        return pd.DataFrame({"company": [], "date": pd.DatetimeIndex([]), "usd": [], "kind": [], "source": []})
    table = pd.read_csv(path, comment="#", parse_dates=["date"])
    unknown = set(table["company"]) - set(COMPANY_CODES)
    unknown |= set(table["kind"]) - set(_RESTS_ON)
    if unknown or table.duplicated(["company", "date"]).any() or not (table["usd"] > 0).all() or table["source"].isna().any():
        raise ValueError(f"{path.name}: a company or a kind unknown ({', '.join(sorted(unknown)) or 'none'}), a date twice, a value not above zero or a source missing")
    return table


def estimated_value(code: str, until: pd.Timestamp | None = None) -> pd.Series:
    """What ``code`` was worth before its listing by the estimates, U.S. dollars, each on its own date; empty where it has none. The figure at the listing is none of them (``market_value``)."""
    table = _before_listing()
    own = table.loc[table["company"] == code].sort_values("date")
    values = pd.Series(own["usd"].to_numpy(float), index=pd.DatetimeIndex(own["date"]))
    return values if until is None else values.loc[values.index <= until]


def runs_to_listing(code: str) -> bool:
    """Whether the dashed line of ``code``'s estimates runs on to its first listed figure: not where the last of them is its offering, years before the first quarter that can be read (Amazon's)."""
    table = _before_listing()
    own = table.loc[table["company"] == code].sort_values("date")
    return not own.empty and own["kind"].iloc[-1] != OFFERING


# What each kind of estimate rests on, as the message log counts them.
_RESTS_ON = {
    "round": ("a round of funding", "rounds of funding"), "tender": ("an offer to buy its shares", "offers to buy its shares"),
    "company stated": ("a valuation of the company's own", "valuations of the company's own"),
    "fund marks": ("a valuation by funds that held them", "valuations by funds that held them"),
    OFFERING: ("the price of its offering", "prices of its offerings"),
}


def estimates_said(code: str, start: pd.Timestamp, end: pd.Timestamp) -> str:
    """What the estimates of ``code`` from ``start`` to ``end`` rest on, for the message log: "from 2015-01-20 to 2026-05-31, by 11 rounds of funding, 47 valuations by funds that held them"; "" for none."""
    table = _before_listing()
    own = table.loc[(table["company"] == code) & table["date"].between(start, end)]
    if own.empty:
        return ""
    counts = own["kind"].value_counts()
    said = [words[0] if counts[kind] == 1 else f"{counts[kind]} {words[1]}" for kind, words in _RESTS_ON.items() if kind in counts]
    return f"from {own['date'].min():%Y-%m-%d} to {own['date'].max():%Y-%m-%d}, by {', '.join(said)}"
