"""The largest companies' market values (batch 57, 14.0), and what each was worth before its shares were listed.

Terry, 2026-12-26: "we would soon add some of the most highly-capitalized global corporations"; "market value would be
the default measure, and maybe the only one used as a ‘currency’". No source publishes these freely, so each figure is
**worked out**: the price of a share at a quarter's end times all the shares outstanding, every class counted, both from
filings with the U.S. Securities and Exchange Commission (``companies_sources`` says how, and how near it comes to what
the companies state themselves). Read from the daily job's bake alone (``ratesplot/data/companies/``, a file a company,
U.S. dollars): no drawing asks. A line ends at its last quarter's end, whose figure is out some 45 days after it:
nothing carries it on to today, since carried by the U.S. share index it misses the next quarter's figure by 17 %
(RMS), held level by 19 %.

**Before its listing** (Terry, 2026-12-29: "If there was a way to estimate their enterprise value prior to IPO as a
dashed line, perhaps, that would be valuable (for the others as well)"): all of its shares, preferred ones counted as
converted, at the price some were sold at, or valued at by a fund that held them; the same measure as a listed
company's, so that the dashed line meets the solid one at the listing. Each is an **estimate**, and is called one
wherever it is written: a round's price is the newest shares', whose rights are worth more than the older ones'. Every one
rests on a published figure, named beside it in ``ratesplot/data/companies/before_listing.csv``.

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
    """What ``code`` was worth before its listing by the estimates, U.S. dollars, to its first listed figure, where the dashed line ends; empty where it has none."""
    table = _before_listing()
    own = table.loc[table["company"] == code].sort_values("date")
    if own.empty:
        return pd.Series(dtype=float)
    first = market_value(code).iloc[:1]
    values = pd.concat([pd.Series(own["usd"].to_numpy(float), index=pd.DatetimeIndex(own["date"])).loc[lambda each: each.index < first.index[0]], first])
    return values if until is None else values.loc[values.index <= until]


# What each kind of estimate rests on, as the message log counts them.
_RESTS_ON = {
    "round": ("a round of funding", "rounds of funding"), "tender": ("an offer to buy its shares", "offers to buy its shares"),
    "company stated": ("the company's own valuation", "the company's own valuations"),
    "fund marks": ("a valuation by funds that held them", "valuations by funds that held them"),
}


def estimates_said(code: str, start: pd.Timestamp, end: pd.Timestamp) -> str:
    """What the estimates of ``code`` from ``start`` to ``end`` rest on, for the message log: "from 2015-01-20 to 2026-05-31, by 11 rounds of funding, 47 valuations by funds that held them"; "" for none."""
    table = _before_listing()
    own = table.loc[(table["company"] == code) & table["date"].between(start, end)]
    if own.empty:
        return ""
    counts = own["kind"].value_counts()
    said = [f"{counts[kind]} {words[int(counts[kind] > 1)]}" for kind, words in _RESTS_ON.items() if kind in counts]
    return f"from {own['date'].min():%Y-%m-%d} to {own['date'].max():%Y-%m-%d}, by {', '.join(said)}"
