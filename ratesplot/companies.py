"""The largest companies' market values (batch 57, 14.0), and what each was worth before its shares were listed.

Terry, 2026-12-26: "we would soon add some of the most highly-capitalized global corporations"; "market value would be
the default measure, and maybe the only one used as a ‘currency’". No source publishes these freely, so each figure is
**worked out**: the price of a share at a quarter's end times all the shares outstanding, every class counted, both from
filings with the U.S. Securities and Exchange Commission (``companies_sources`` says how, and how near it comes to what
the companies state themselves). From 1993-12, the first quarter whose holdings were filed as a computer can read them, or
from a later listing in New York. The figures to 2013-03 were read once, by hand, from managers' plain-text filings and the
covers of the companies' reports: from 1999-03 ten managers' (``G:\\Research\\Claude\\ratesplot_b140\\history``), before it,
in the older form 13F-E, those of thirty (57.3; ``G:\\Research\\Claude\\ratesplot_before_1999``, whose NOTES.md has each doubt);
since 2013-06 the daily job's reader gives them. All are read from ``ratesplot/data/companies/`` alone (a file a company, U.S. dollars): no drawing asks. A line ends at its last quarter's end, whose figure is out some 45 days after it:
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
given to employees, the mean of three published years, its likely error 1 % in 2021 and 6 % in 2015 (Terry, 2026-12-30).

As a currency a company is one unit, whole, at its last listed figure (``fx``, ``commodities.prices``); an estimate
prices nothing.

**A share's price, earnings and revenue** (14.1; Terry, 2026-12-26: "for drawing just curves, ‘Share price’, ‘Earnings
per share’, and ‘Revenue per share’ may be selectable as well"), each in the shares of today: the files hold every
figure in the shares of its own date, and ``per_share`` divides it by the splits since (``SPLITS``), so that a new split
is one entry there. The price is the one the market value rests on, at each quarter's end. Earnings, diluted, and
revenue are of the twelve months to the end of each of the company's own quarters, put together from the figures its
reports give (``companies_sources.over_twelve_months``), as first filed. Revenue is over the average diluted shares of
the same twelve months (``companies_sources.average_shares_over_twelve_months``: a year's as reported, else the mean of its
four quarters'; 57.4), so that the one over the other is the profit margin, or close to it. TSMC's are of
its share in New York, five of its own, in the U.S. dollars it states itself; ASML's are in euro, as it reports
(``REPORTED_IN``). They begin with the first twelve months that end after the listing. ⚠ Until those begin after it
too, both are over all the shares there are (``shares_there_were``): the average is of common shares alone, and before
a listing most are preferred ones. SpaceX's went from 2.9 to 12.5 billion, by which its revenue a share would have
fallen from 5.90 to 5.18 U.S. dollars in the quarter to 2026-09 as its revenue rose by 39 %. Before the rule for diluted
earnings of 1997-12 the reports gave "primary" ones and "fully diluted": the second where every quarter has it, else the
first, up to the first twelve months that today's rule covers whole (57.3).
"""

from __future__ import annotations

from collections.abc import Iterable
from functools import cache

import pandas as pd

from .baked import data_file, read_series
from .config import COMPANY_CODES, COMPANY_NAMES

COMPANIES_BAKED_SOURCE = "companies"
BEFORE_LISTING = "before_listing"  # the file of the estimates: company, date, usd, price, shares, kind, source
# A share's figures (14.1), as their files are named after the company's ("NVDA_price"), and the currency of those not in U.S. dollars.
PRICE, EARNINGS, REVENUE = "price", "earnings", "revenue"
REPORTED_IN = {
    ("ASML", EARNINGS): "EUR", ("ASML", REVENUE): "EUR", ("TENCENT", EARNINGS): "CNY", ("TENCENT", REVENUE): "CNY",
    ("SAMSUNG", EARNINGS): "KRW", ("SAMSUNG", REVENUE): "KRW", ("SKHY", EARNINGS): "KRW", ("SKHY", REVENUE): "KRW",
}
# Every split and dividend paid in shares since 1993-12: the first day a share was a new one, and how many each became (``ratesplot_b140/history/splits.csv``
# names the filing of each before 2013, ``ratesplot_before_1999/results/splits_before_1999.csv`` of those before 1999; ASML's of 1997-05 is in no filing found, but in
# two published tables of splits, and fits its counts; TSMC's are what a holder was given, without the staff's shares). Where a filing gives the month alone, the day is one in it that has every price and figure on its right
# side. ⚠ Not ASML's two of 2007-10 and 2012-11, 9 shares put together into 8 and 100 into 77 with cash paid back: buybacks in effect. With the
# cash taken off, the price carries on within 1 to 3 % by itself, and ASML restated no earnings a share for them.
SPLITS: dict[str, tuple[tuple[str, float], ...]] = {
    "NVDA": (("2000-06-27", 2.0), ("2001-09-18", 2.0), ("2006-04-07", 2.0), ("2007-09-11", 1.5), ("2021-07-20", 4.0), ("2024-06-10", 10.0)),
    "AAPL": (("2000-06-21", 2.0), ("2005-02-26", 2.0), ("2014-06-09", 7.0), ("2020-08-31", 4.0)),
    "GOOG": (("2014-04-03", 2.0), ("2022-07-18", 20.0)),
    "MSFT": (("1994-05-07", 2.0), ("1996-12-10", 2.0), ("1998-02-21", 2.0), ("1999-03-27", 2.0), ("2003-02-15", 2.0)),
    "LLY": (("1995-12-21", 2.0), ("1997-10-16", 2.0)),
    "AMZN": (("1998-06-02", 2.0), ("1999-01-05", 3.0), ("1999-09-02", 2.0), ("2022-06-06", 20.0)),
    "TSM": (("1998-07-15", 1.45), ("1999-07-02", 1.23), ("2000-06-16", 1.28), ("2001-06-16", 1.4), ("2002-06-16", 1.1), ("2003-07-16", 1.08), ("2004-06-16", 1.1408668), ("2005-06-16", 1.0499971), ("2006-06-16", 1.0299903), ("2007-06-16", 1.0049991), ("2008-07-16", 1.0050417), ("2009-07-16", 1.0049998)),
    "AVGO": (("2024-07-15", 10.0),),
    "TSLA": (("2020-08-31", 5.0), ("2022-08-25", 3.0)),
    "MU": (("1994-04-15", 2.5), ("1995-05-19", 2.0), ("2000-05-02", 2.0)),
    "BRK": (("2010-01-21", 50.0),),
    "AMD": (("2000-08-22", 2.0),),
    "JPM": (("1998-06-13", 2.0), ("2000-06-10", 1.5)),
    "WMT": (("1999-04-20", 2.0), ("2024-02-26", 3.0)),
    "ASML": (("1997-05-12", 2.0), ("1998-05-08", 2.0), ("2000-04-16", 3.0)),
    # One share more for ten held, each from the day its first report counts it: the shareholders gave their yes on 2022-05-12 and on 2023-05-08.
    "ARAMCO": (("2022-05-15", 1.1), ("2023-05-09", 1.1)),
    "SAMSUNG": (("2018-05-04", 50.0),),
    "TENCENT": (("2014-05-15", 5.0),),
}
# Those not listed in New York when they were added: a share's price is from index funds' reports, not managers', and the shares there are from
# the company's own reports alone (``companies_abroad.ABROAD``, which the bake alone reads).
FUND_PRICED = frozenset({"ARAMCO", "SAMSUNG", "SKHY", "TENCENT"})
# Whose earnings and revenue a share reach back before today's rule for diluted earnings: "fully diluted", or "primary", until it.
OLDER_EARNINGS = frozenset({"AAPL", "MSFT", "MU", "LLY", "BRK", "AMD", "JPM", "WMT"})


def market_value(code: str, until: pd.Timestamp | None = None) -> pd.Series:
    """What the company ``code`` was worth, U.S. dollars, on the day it was listed where that is in the program, then at each quarter's end; ``until``, the chart's End: nothing after it. Raises where it has no file."""
    values = read_series(COMPANIES_BAKED_SOURCE, code)
    if values is None:
        raise ValueError(f"{COMPANY_NAMES[code]}'s market value is not in the program's history, and no drawing asks for it")
    values = values.dropna().rename(None).rename_axis(None)
    return values if until is None else values.loc[values.index <= until]


def holders_named(codes: Iterable[str]) -> str:
    """Whose reports the share prices of ``codes`` come from, for a sentence: "money managers'", "index funds'" (``FUND_PRICED``), or both."""
    codes = set(codes)
    return " and ".join(words for words, some in (("money managers'", codes - FUND_PRICED), ("index funds'", codes & FUND_PRICED)) if some)


def share_code(code: str, measure: str) -> str:
    """The name of the baked file of a share's figure: "NVDA_price"."""
    return f"{code}_{measure}"


def listed_on(code: str) -> pd.Timestamp | None:
    """The day ``code`` was listed, where that is in the program: the first date of its market values where no quarter ends on it."""
    values = read_series(COMPANIES_BAKED_SOURCE, code)
    first = None if values is None else values.index[0]
    return None if first is None or first.is_quarter_end else first


def shares_there_were(code: str) -> pd.Series:
    """All the shares of ``code`` on each date of its market values, as counted then: the value over the price."""
    values, prices = (read_series(COMPANIES_BAKED_SOURCE, name) for name in (code, share_code(code, PRICE)))
    return pd.Series(dtype=float, index=pd.DatetimeIndex([])) if values is None or prices is None else (values / prices).dropna()


def split_between(code: str, after: pd.Timestamp, by: pd.Timestamp) -> float:
    """How many shares one of ``code``'s became by splits after ``after`` and on or before ``by``."""
    factor = 1.0
    for day, ratio in SPLITS.get(code, ()):
        if after < pd.Timestamp(day) <= by:
            factor *= ratio
    return factor


def per_share(code: str, measure: str, until: pd.Timestamp | None = None) -> pd.Series:
    """A share of ``code``'s ``PRICE``, ``EARNINGS`` or ``REVENUE`` by date, in the shares of today and the currency ``REPORTED_IN`` names, else U.S. dollars; ``until``, the chart's End: nothing after it. Empty for a company that has filed no results since its listing, so has no file of them (Anthropic). Raises where its price has no file."""
    values = read_series(COMPANIES_BAKED_SOURCE, share_code(code, measure))
    if values is None:
        if measure == PRICE:
            raise ValueError(f"{COMPANY_NAMES[code]}'s share price is not in the program's history, and no drawing asks for it")
        return pd.Series(dtype=float, index=pd.DatetimeIndex([]))
    values = values.dropna().rename(None).rename_axis(None)
    now = pd.Timestamp.max
    values = values / [split_between(code, day, now) for day in values.index]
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


def estimated_price(code: str, until: pd.Timestamp | None = None) -> pd.Series:
    """What a share of ``code`` was sold or valued at before its listing, U.S. dollars, in the shares of today: the price each estimate of its value rests on (``estimated_value``), given in the shares of the listing."""
    table = _before_listing()
    own = table.loc[table["company"] == code].sort_values("date")
    values = pd.Series(own["price"].to_numpy(float), index=pd.DatetimeIndex(own["date"]))
    if values.empty:
        return values
    values = values / split_between(code, values.index[-1], pd.Timestamp.max)
    return values if until is None else values.loc[values.index <= until]


# What each kind of estimate rests on, as the message log counts them.
_RESTS_ON = {
    "round": ("a round of funding", "rounds of funding"), "tender": ("an offer to buy its shares", "offers to buy its shares"),
    "company stated": ("a valuation of the company's own", "valuations of the company's own"),
    "fund marks": ("a valuation by funds that held them", "valuations by funds that held them"),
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
