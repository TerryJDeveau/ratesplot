"""Sweden (batch 14.3): the Riksbank's daily yields, policy rates and overnight rate, asked for by the bake alone, and how a drawing reads what was baked; the rest of its chart is Eurostat's, the ECB's, the IMF's and FRED's (``euro_data.SWEDEN``).

Surveyed 2026-12-26 (``G:\\Research\\Claude\\ratesplot_s143_sweden``: ``survey.md``,
every answer in its ``data``). Two services of the Riksbank's, on one host, JSON:

* Its interest rates (``config.RIKSBANK_RATES_URL``), a series by its number from one
  day to another, ``[{"date": "2026-12-23", "value": 2.0}]``; a day without a figure
  isn't in it.
* SWESTR (``config.RIKSBANK_SWESTR_URL``), the overnight rate the Riksbank works out
  from the banks' own loans, 2021-09-01 on: a day's rate is out at 09:00 the next
  banking day, and may be published again the same day, corrected.

What is read of them:

* Yields of the state's bonds (``YIELD_SERIES``), 2 and 7 and 10 years from 1987, 5
  from 1985, and its bills of 1, 3 and 6 months from 1983 and 1984, every banking
  day. No day stands twice and none is a weekend's. ⚠ None from 1990-01-23 to 02-19:
  the market's figures are missing in every term, so each line breaks there. In the
  defence of the krona in 1992-09 the 1-month bill stood at 99 %. ⚠ A bill's 0.0 is
  a blank (``BILLS``): 35 days of the 1-month's from 2015-03 and four of the 6-month's in
  2015-02, each just before a bill matures in the middle of a month and the next one
  takes its place, 0.18 below or 3.7 above their neighbours' figures; left out. The
  10-year's monthly means are Eurostat's (``irt_lt_mcby_m``) within 0.15, 0.01 apart
  on average.
* The policy rate (``policy_rates``), three rates in turn, each the Riksbank's main
  one in its day: the discount rate from 1907-11-11, the marginal rate from
  1987-01-30, where its figures begin (it was the key rate from December 1985), 500 %
  from 1992-09-17 to 09-20, and since 1994-06-01 the policy rate
  (the repo rate until 2022). The BIS's Swedish series is the same from 1946, on every day.
* The overnight rate (``overnight_rates``): SWESTR, some 0.1 under the policy
  rate, but for the last banking day of each year: -2.97 % in 2021, -9.04 in 2022,
  -5.41, -4.35, and -6.03 in 2025, each worked out from loans of 15 to 28 billion
  kronor, and drawn. ⚠ None before it: what stood in its place was STIBOR's
  tomorrow-next, a rate offered, another administrator's, which the Riksbank stopped
  publishing in 2020.

⚑ **No drawing asks the Riksbank.** Without a key it answers five calls a minute and
1,000 a day to an address, and the web page's address is shared by everyone who looks at it.
So the daily job alone asks, nine requests at most, thirteen seconds apart
(``http.riksbank_get``): each series' last days, put over the days its file has. A
drawing reads the files, or the newest the job has made, on GitHub
(``riksbank_series``). The two rates that ended are never asked for again.

Terms: "the data may be freely adapted and used without any particular permission or
agreement being required", "you must always state that Sveriges Riksbank is the source"
(the page of its API's questions, read 2026-12-26); SWESTR's name the Riksbank as its
administrator and source, ask that its conditions be stated, and that a figure worked
out from it be told apart from it. So the bank is named in the message log, the help, a
data file and a picture's properties (``export``), and beside the baked files
(``LICENCE.txt``).
"""
from __future__ import annotations

import json

import pandas as pd

from .baked import newest_bake, read_series
from .config import DATE_COLUMN, RIKSBANK_NAMED, RIKSBANK_RATES_URL, RIKSBANK_SWESTR_URL
from .http import PUBLISHED_BAKE_OF, riksbank_get, warn_once

# The baked files, ``ratesplot/data/riksbank/CODE.csv``, each named by its series.
RIKSBANK_BAKED_SOURCE = "riksbank"
# The state's bills and bonds, a series a term by its column.
YIELD_SERIES = {
    "1-Month": "SETB1MBENCHC", "3-Month": "SETB3MBENCH", "6-Month": "SETB6MBENCH",
    "2-Year": "SEGVB2YC", "5-Year": "SEGVB5YC", "7-Year": "SEGVB7YC", "10-Year": "SEGVB10YC",
}
# Those of them that are bills, whose 0.0 is a blank (above).
BILLS = frozenset(YIELD_SERIES[column] for column in ("1-Month", "3-Month", "6-Month"))
YIELD_EARLIEST = {
    "1-Month": pd.Timestamp("1983-01-03"), "3-Month": pd.Timestamp("1983-01-03"), "6-Month": pd.Timestamp("1984-01-02"),
    "2-Year": pd.Timestamp("1987-01-07"), "5-Year": pd.Timestamp("1985-01-02"), "7-Year": pd.Timestamp("1987-01-02"),
    "10-Year": pd.Timestamp("1987-01-02"),
}
# The Riksbank's main rate in each of three times, and the first day of the second and the third.
DISCOUNT_RATE = "SECBDISCEFF"
MARGINAL_RATE = "SECBMARGEFF"
POLICY_RATE = "SECBREPOEFF"
MARGINAL_RATE_FROM = pd.Timestamp("1987-01-30")
POLICY_RATE_FROM = pd.Timestamp("1994-06-01")
OVERNIGHT_RATE = "SWESTR"
# The series that have ended, each with its last day: baked once, whole, and never asked for again.
ENDED = {DISCOUNT_RATE: pd.Timestamp("2002-06-28"), MARGINAL_RATE: pd.Timestamp("1994-05-31")}
RIKSBANK_CODES = (*YIELD_SERIES.values(), DISCOUNT_RATE, MARGINAL_RATE, POLICY_RATE, OVERNIGHT_RATE)
# The day a series is asked for whole from.
_WHOLE_FROM = pd.Timestamp("1900-01-01")
# How much of a series already baked is asked for again, for a day corrected since.
ASKED_AGAIN = pd.DateOffset(days=14)
# How soon after a series' last day the next can be baked: a day's figure is out by the next banking day's morning, and the job
# runs once a day, so no drawing looks for its newer copy before then.
NEXT_AFTER = pd.DateOffset(days=2)


# ---------------------------------------------------------------------------
# Asked by the bake alone
# ---------------------------------------------------------------------------


def parse_riksbank(content: bytes, code: str) -> pd.Series:
    """Return the figures of an answer of either service's, by their day, oldest first: of the interest rates' each one's ``value``, of SWESTR's its ``rate``, a bill's 0.0 (``BILLS``) left out; none, or a day given twice, raises."""
    named = "rate" if code == OVERNIGHT_RATE else "value"
    rows = json.loads(content) if content.strip() else []
    if not isinstance(rows, list) or not rows or not all(isinstance(row, dict) and "date" in row and named in row for row in rows):
        raise ValueError(f"expected the Riksbank's days of {code}, found {content[:80]!r}")
    days = pd.DatetimeIndex(pd.to_datetime([row["date"] for row in rows], format="%Y-%m-%d"), name=DATE_COLUMN)
    values = pd.Series([row[named] for row in rows], index=days, dtype=float, name=code).dropna().sort_index()
    if code in BILLS:
        values = values.loc[values != 0]
    if values.empty or values.index.has_duplicates:
        raise ValueError(f"the Riksbank gives no figure of {code}, or a day of it twice")
    return values


def riksbank_download(code: str, start: pd.Timestamp | None = None) -> pd.Series:
    """Ask the Riksbank for one series (``parse_riksbank``), from ``start`` or whole, to today."""
    first, today = f"{_WHOLE_FROM if start is None else start:%Y-%m-%d}", f"{pd.Timestamp.today():%Y-%m-%d}"
    url = (RIKSBANK_SWESTR_URL if code == OVERNIGHT_RATE else RIKSBANK_RATES_URL).format(code=code, first=first, last=today)
    return parse_riksbank(riksbank_get(url).content, code)


def newest_whole(code: str) -> pd.Series:
    """One series for the bake: its file's days with the last two weeks' asked for again (``ASKED_AGAIN``) put over them; whole where it is not baked; an ended one (``ENDED``) as its file has it, with no request."""
    held = read_series(RIKSBANK_BAKED_SOURCE, code)
    if held is None or held.dropna().empty:
        return riksbank_download(code)
    held = held.dropna()
    if code in ENDED:
        return held
    start = held.index[-1] - ASKED_AGAIN
    return pd.concat([held.loc[held.index < start], riksbank_download(code, start)]).rename(code)


# ---------------------------------------------------------------------------
# Read by a drawing
# ---------------------------------------------------------------------------


def riksbank_series(code: str) -> pd.Series:
    """Return one of the Riksbank's series as baked: never asked of the Riksbank, whatever is missing (raises where nothing is baked).

    What has come out since the bake of this copy of the program is the daily
    job's, read from GitHub (``baked.newest_bake``), once another figure can be out;
    an ended series is its file alone.
    """
    if code in ENDED:
        values = read_series(RIKSBANK_BAKED_SOURCE, code)
    else:
        values = newest_bake(RIKSBANK_BAKED_SOURCE, code, f"Riksbank {code}", PUBLISHED_BAKE_OF.format(what="the Riksbank's figures"), newer_after=NEXT_AFTER)
    if values is None or values.dropna().empty:
        raise ValueError("not in the program's history, and the Riksbank is not asked")
    warn_once(f"  Note: Sweden's bond yields, policy rates and overnight rate are from {RIKSBANK_NAMED}.")
    return values.dropna()


def policy_rates() -> tuple[pd.Series, pd.Series, pd.Series]:
    """Return the Riksbank's discount rate, from 1907-11-11 to 1987-01-29, its marginal rate, to 1994-05-31, and its policy rate since, each by the day."""
    discount, marginal, policy = (riksbank_series(code) for code in (DISCOUNT_RATE, MARGINAL_RATE, POLICY_RATE))
    marginal = marginal.loc[(marginal.index >= MARGINAL_RATE_FROM) & (marginal.index < POLICY_RATE_FROM)]
    return discount.loc[discount.index < MARGINAL_RATE_FROM], marginal, policy.loc[policy.index >= POLICY_RATE_FROM]


def overnight_rates() -> pd.Series:
    """Return SWESTR, by the day from 2021-09-01."""
    return riksbank_series(OVERNIGHT_RATE)
