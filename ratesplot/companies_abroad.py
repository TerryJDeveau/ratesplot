"""The largest companies not listed in New York (batch 57): Saudi Aramco, Samsung, SK hynix and Tencent, worked out for the bake alone (``companies`` reads what it writes).

They file no yearly report with the U.S. Securities and Exchange Commission (SK hynix, listed in New York since 2026-07-10, will from
2027), so neither of the two figures behind a market value comes the way ``companies_sources`` takes it. Measured 2026-12-30
(``G:\\Research\\Claude\\ratesplot_b572\\DESIGN.md``, last part; ``G:\\Research\\Claude\\ratesplot_b142``):

* **The price** is the exchange's own closing price at the quarter's end, from American funds' reports of what they hold (form N-PORT,
  public for quarters from 2019-09 on, some 57 days after each): a holding's value in U.S. dollars over its number of shares, times the
  exchange rate the report itself gives. Two families of index funds whose quarters are the calendar's, SPDR's and Franklin's, gave
  the same price and the same rate to the last digit wherever both held a share, in all of 2019-09 to 2026-09. ⚠ **Not any fund's**: many
  move foreign prices to what New York's close implies (Capital Group's, CREF's), up to 3.9 % off. ⚠ Samsung's common share was in
  SPDR's funds as a receipt traded in London until 2025-09, so its price stands on Franklin's alone for those 25 quarters; the same
  reports' prices of SK hynix and of Samsung's preferred share are SPDR's to the won. ⚠ The SEC's listing by fund is closed to
  programs (``/cgi-bin`` in its robots.txt): a fund's report is found among its family's by the first bytes of each.
* **Before 2019-09** (57.5; ``G:\\Research\\Claude\\ratesplot_b145old``) the price is from the same reports' forerunners (forms N-Q, N-CSR and
  N-CSRS: plain text or web pages, no exchange rate), read once: a holding's value in U.S. dollars over its number of shares. Of some
  2,400 reports of 49 fund companies, those of index funds (SPDR's, iShares', WisdomTree's, Franklin's) agree to the last digit in 93 of the
  96 cases where two or more hold a share, SPDR's of 2018-03 standing alone in the other three. Where none held it, the price that most of the
  other families give alike: 0.8 % off the index funds' (RMS), 3 % at worst, no lean, where both are had; for SK hynix from 2007-12 to
  2011-03 the one of theirs that is on a step of the Korean exchange at the rate the index funds used. Tencent's 13 to 2007-06, in Hong Kong
  dollars at the day's official rate, are within 0.05 % of a price its exchange allows, whose steps were 0.2 to 0.9 % apart.
* **The shares** are typed by hand, into ``ratesplot/data/companies/counts.csv``, from each company's own report of the quarter, less those
  it holds itself; no program asks the companies' sites (Tencent's refused one, the Hong Kong exchange's terms forbid them, Samsung's
  and Saudi Aramco's allow a person's use). A quarter whose own number isn't typed yet takes the nearest one's (the quarter before's
  misses by 0.3 to 0.4 %, RMS, 1.6 at worst), and its value is **worked out again** once it is: a value here is never kept, only the prices.
  Before 2009 Tencent's, and before 2008 SK hynix's, are typed for each half-year, as their reports gave them; Samsung's to 2000-06 too, and two
  put together: its 1999-03, the year's end's and those it sold since, and its 2000-09, June's, since what it bought back that autumn was bought in October.
* **Samsung has two classes** listed: the common share, and a preferred one without votes, an eighth of all (a fifth in 1997), at 30 to 94 % of
  the common one's price. Each counts at its own price. To 2009-09 the preferred share's is the common one's times the ratio of the two in the
  same fund's report, the Korea Fund's mostly, which held both at every half-year's end to 2006. **Estimated** are eleven March and September prices of it
  to 2003-09, which no report gives: the mean of the ratios at the half-years on both sides, some 0.5 % off the company's value (RMS, on 21 known
  quarters), and 1.0 % at twice the distance, on 14 of 1998 to 2004.
* **Earnings and revenue** are typed too (``results.csv``), as each report first gave them, and put together over twelve months as the
  other companies' are (``companies_sources.a_share_over_twelve_months``). Saudi Aramco rounds its earnings a share to 0.01 riyal, up to
  1.4 % of a quarter's, so its are its net income over its shares. SK hynix's begin with the year 2004: in 2003 its number of shares grew by a
  third while it lost money, so a share's figures of parts of that year can't be added up. They are by the half-year before 2008. Its parts of
  a year before 2010 are the parent company's, its years the group's, whose sales are 2 to 5 % larger (14 % in 2004). Its 2007 is as the
  reports of 2008 give it anew, its 2010 as those of 2011 do, by the accounting rules it changed to (as first given, the twelve months to
  2011-06 come out 9 % too high). Samsung's 2009 is as its reports of 2010 give it.
  Before 2009 (57.5; ``G:\\Research\\Claude\\ratesplot_b146sam``) its parts of a year are the parent company's, whose profit is the group's within 4 % from 1999 on, its years the group's; its
  statements are the copies the Internet Archive kept of its own site in 2009. The parent's sales are 60 to 81 % of the group's, so a part of a year before
  2008 has no revenue, and revenue a share stands on the years' ends alone until 2008-12; 2008's is as its papers of 2009 and 2010 give it, by the rules
  of 2009's figures, 2.4 % under the 121.294 trillion won first given.

Check against published prices: SK hynix's prospectus of 2026-07-10 gives the lowest close of 2022 as 75,000 won and the highest of
2023's last quarter as 141,500, the prices here of 2022-12-31 and 2023-12-31.
"""

from __future__ import annotations

import csv
import json
import re
from collections.abc import Callable
from functools import cache, wraps
from html import unescape
from typing import NamedTuple

import pandas as pd

from .baked import data_file
from .companies import COMPANIES_BAKED_SOURCE, EARNINGS, PRICE, REVENUE, share_code, split_between
from .companies_sources import AGREED, ARCHIVE_URL, LARGEST_COUNT_MOVE, MOVES_SEEN, SUBMISSIONS_URL, Held, NotYet, Stated, a_share_over_twelve_months, doubted_average, doubted_move, split_shown
from .http import SourceRefused, sec_get, sec_get_start

COMMON, PREFERRED = "common", "preferred"
COUNTS, RESULTS = "counts", "results"  # the tables kept by hand
# The fund families read, by their numbers at the SEC.
FAMILIES = {"SPDR": 1168164, "Franklin": 1655589}
# A family's report is among those of its funds by its series: the emerging markets', the developed world's without the U.S.; Asia's without Japan, Saudi Arabia's.
_SPDR_EMERGING, _SPDR_DEVELOPED, _FRANKLIN_ASIA, _FRANKLIN_SAUDI = "S000014048", "S000014038", "S000059500", "S000063031"


class Abroad(NamedTuple):
    """How a company's price is read: each class of its shares by its ISIN, and the fund of each family that holds them."""

    shares: dict[str, str]
    funds: dict[str, str]


ABROAD = {
    "ARAMCO": Abroad({COMMON: "SA14TG012N13"}, {"SPDR": _SPDR_EMERGING, "Franklin": _FRANKLIN_SAUDI}),
    "SAMSUNG": Abroad({COMMON: "KR7005930003", PREFERRED: "KR7005931001"}, {"SPDR": _SPDR_DEVELOPED, "Franklin": _FRANKLIN_ASIA}),
    "SKHY": Abroad({COMMON: "KR7000660001"}, {"SPDR": _SPDR_DEVELOPED, "Franklin": _FRANKLIN_ASIA}),
    "TENCENT": Abroad({COMMON: "KYG875721634"}, {"SPDR": _SPDR_EMERGING, "Franklin": _FRANKLIN_ASIA}),
}
# A quarter's reports are asked for this many days after its end, and one still missing after the second is a fault (2026: SPDR's came after 56 to 59 days, Franklin's after 51 to 59).
FUNDS_AFTER_DAYS = 54
FUNDS_OVERDUE_DAYS = 90
# A quarter's number of shares and results are to be typed by this many days after its end: the last yearly report is out by the 90th.
TYPED_OVERDUE_DAYS = 120
# ... but for the number of a company that gives its own shares once a year.
YEARLY_COUNTS = frozenset({"ARAMCO"})
# From these quarters on each has its row in both tables. Before them some have none, and never will: SK hynix reported by the half-year, Tencent
# its number of shares; Samsung its number of shares to 2000-06, and its results of 1999 but for June's and the year's; its shares of 2010-03 aren't in its report. A twelve
# months that can't be put together for that is left out.
EVERY_QUARTER_SINCE = {"SAMSUNG": "2010-06-30", "SKHY": "2008-03-31", "TENCENT": "2009-03-31"}
# What a company's older reports don't give, by the quarter's end: a row may leave it blank there, and nowhere else. Samsung's parts of a year before 2008 give the
# parent company's sales, not the group's; its report of 2000-03 no average shares.
NOT_GIVEN = {
    ("SAMSUNG", "revenue"): tuple(f"{end:%Y-%m-%d}" for end in pd.date_range("1999-06-30", "2007-09-30", freq="QE") if end.month != 12),
    ("SAMSUNG", "shares"): ("2000-03-31",),
}
# The first bytes of a report hold its fund's name and series.
_HEAD_BYTES = 6000
# A figure typed by hand is doubted: a number of shares this many times the one typed before it, splits apart (the largest true move is 1.05,
# Tencent's in the half-year after its listing, but for SK hynix's three sales of shares and Samsung's four, named in ``MOVES_SEEN``; Saudi Aramco's gifts of one share
# for ten are 1.1); average diluted shares this many times those there were at their months' end, or fewer (1.035, SK hynix's convertible bonds in
# 2021; those of 2010, and its sales of shares, are named too); earnings this many times the revenue (1.02, SK hynix's half-year to 2026-06, a gain
# on its investments in it); a quarter's own revenue this many times that of the one before it, or fewer (0.56 to 1.64, Saudi Aramco's in 2020);
# earnings a share times the average shares this far from the income typed beside them, a share of it (0.025, SK hynix's half-year to 2011-06,
# whose diluted earnings are of a profit adjusted for the bonds).
LARGEST_TYPED_MOVE = 1.06
LARGEST_DILUTION = 1.06
LARGEST_MARGIN = 1.2
LARGEST_REVENUE_MOVE = 2.0
INCOME_WITHIN = 0.05


def _once(function):
    """``functools.cache``, but a failure is kept too and raised again: what the SEC refused is not asked for twice in one bake."""
    kept: dict[tuple, tuple[object, Exception | None]] = {}

    @wraps(function)
    def call(*key):
        if key not in kept:
            try:
                kept[key] = function(*key), None
            except Exception as failure:
                kept[key] = None, failure
        answer, failure = kept[key]
        if failure is not None:
            raise failure
        return answer

    call.cache_clear = kept.clear
    return call


class Holding(NamedTuple):
    """What a fund's report says of a share: its price in U.S. dollars, how many of its own currency's units make one of those, and how many shares it held."""

    usd: float
    rate: float
    shares: float


def forget_answers() -> None:
    """Ask everything afresh, and read the tables kept by hand again: what one bake read isn't kept for the next in the same process."""
    for kept in (_reports, _series_of, _holdings, _table):
        kept.cache_clear()


@_once
def _reports(family: str) -> tuple[tuple[str, str], ...]:
    """The newest reports of holdings that ``family``'s funds have filed, amended ones among them: (the quarter's end, the report's number), the last filed first."""
    recent = json.loads(sec_get(SUBMISSIONS_URL.format(name=f"CIK{FAMILIES[family]:010d}.json")).text)["filings"]["recent"]
    filed = sorted(zip(recent["filingDate"], recent["reportDate"], recent["form"], recent["accessionNumber"]), key=lambda each: each[0], reverse=True)
    return tuple((when, number) for _filed, when, form, number in filed if form in ("NPORT-P", "NPORT-P/A"))


def _report_url(family: str, number: str) -> str:
    return ARCHIVE_URL.format(cik=FAMILIES[family], accession=number.replace("-", ""), name="primary_doc.xml")


def parse_series(head: str) -> str:
    """The fund a report is of, by its series ("S000014048"), from the report's first bytes; "" where they don't say."""
    found = re.search(r"<(?:\w+:)?seriesId>\s*(S\d+)\s*<", head)
    return found.group(1) if found else ""


@_once
def _series_of(family: str, number: str) -> str:
    """The series of the report ``number``, of which only the first bytes are asked for."""
    return parse_series(sec_get_start(_report_url(family, number), _HEAD_BYTES))


def parse_fund_holdings(xml: str) -> dict[str, Holding]:
    """A form N-PORT's shares held, by ISIN: each position's value over its number of shares, and the exchange rate the report turned it at; two positions in one share are taken together. What isn't counted in shares, or is owed, is left out."""
    held: dict[str, Holding] = {}
    for entry in re.findall(r"<(?:\w+:)?invstOrSec>(.*?)</(?:\w+:)?invstOrSec>", xml, re.S):
        def field(tag: str) -> str:
            found = re.search(rf"<(?:\w+:)?{tag}>([^<]*)<", entry)
            return unescape(found.group(1)).strip() if found else ""

        isin = re.search(r'<(?:\w+:)?isin value="([^"]+)"', entry)
        rate = re.search(r'exchangeRt="([^"]+)"', entry)
        if isin is None or field("units") != "NS":
            continue
        shares, usd = float(field("balance")), float(field("valUSD"))
        if shares <= 0 or usd <= 0:
            continue
        before = held.get(isin.group(1))
        if before is not None:
            shares, usd = shares + before.shares, usd + before.usd * before.shares
        held[isin.group(1)] = Holding(usd / shares, float(rate.group(1)) if rate else 1.0, shares)
    return held


@_once
def _holdings(family: str, series: str, quarter: str) -> dict[str, Holding] | None:
    """What the fund ``series`` of ``family`` held at ``quarter``'s end, as amended where it was; None where its report isn't out. Raises where it isn't among those that can be told and one can't be, and at once where the SEC refuses."""
    untold = ""
    for when, number in _reports(family):
        if when != quarter:
            continue
        try:
            told = _series_of(family, number)
            if told == series:
                return parse_fund_holdings(sec_get(_report_url(family, number)).text)
            if not told:
                untold = f"{family}'s report {number} of {quarter} names no fund"
        except SourceRefused:
            raise
        except Exception as failure:
            untold = f"{family}'s report {number} of {quarter} can't be read ({failure})"
    if untold:
        raise ValueError(untold)
    return None


def held_abroad(code: str, share: str, quarter: pd.Timestamp) -> dict[str, Holding]:
    """What each family's fund held of ``code``'s class ``share`` at ``quarter``'s end; raises ``NotYet`` while a report isn't out."""
    found = {}
    for family, series in ABROAD[code].funds.items():
        holdings = _holdings(family, series, f"{quarter:%Y-%m-%d}")
        if holdings is None:
            raise NotYet(f"{family}'s fund has not reported on {quarter:%Y-%m-%d}")
        if (own := holdings.get(ABROAD[code].shares[share])) is not None:
            found[family] = own
    return found


def price_abroad(code: str, share: str, quarter: pd.Timestamp) -> float:
    """The closing price of ``code``'s class ``share`` at ``quarter``'s end, U.S. dollars, as two families' funds give it alike in its own currency (``AGREED``); raises ``NotYet`` while a report isn't out, ``ValueError`` where fewer than two hold it or they differ."""
    held = held_abroad(code, share, quarter)
    if len(held) < 2:
        raise ValueError(f"{' and '.join(held) or 'no family'} alone holds {code}'s {share} share at {quarter:%Y-%m-%d}; two are needed")
    own = {family: each.usd * each.rate for family, each in held.items()}
    dollars = [each.usd for each in held.values()]
    if max(own.values()) / min(own.values()) - 1.0 > AGREED or max(dollars) / min(dollars) - 1.0 > AGREED:
        raise ValueError(f"the funds differ on {code}'s {share} share at {quarter:%Y-%m-%d}: " + ", ".join(f"{family} {price:.6g}, {held[family].usd:.6g} U.S. dollars" for family, price in own.items()))
    return sum(dollars) / len(dollars)


def prices_abroad(code: str, share: str, baked: pd.Series, today: pd.Timestamp) -> pd.Series:
    """The price of ``code``'s class ``share`` as baked, with that of each quarter's end since that the funds have reported on by ``today``; nothing is asked before they may have (``FUNDS_AFTER_DAYS``). Raises for a quarter overdue, and for a price that moved as by a split not told of (``doubted_split``)."""
    prices = baked.dropna()
    for quarter in pd.date_range(prices.index[-1] + pd.Timedelta(days=1), today - pd.Timedelta(days=FUNDS_AFTER_DAYS), freq="QE"):
        try:
            price = price_abroad(code, share, quarter)
        except NotYet as missing:
            if (today - quarter).days > FUNDS_OVERDUE_DAYS:
                raise ValueError(f"{missing}, {(today - quarter).days} days after the quarter's end") from None
            print(f"  {code}: {missing}.")
            break
        if doubt := doubted_split(code, share, quarter, prices.index[-1], price / float(prices.iloc[-1])):
            raise ValueError(doubt)
        prices = pd.concat([prices, pd.Series([float(f"{price:.8g}")], index=pd.DatetimeIndex([quarter]))])
    return prices


def doubted_split(code: str, share: str, quarter: pd.Timestamp, before: pd.Timestamp, moved: float) -> str:
    """Why the price at ``quarter``'s end isn't taken, ``moved`` times that of ``before``: the funds' numbers of the share moved alike the other way (``companies_sources.split_shown``); "" where they didn't, or the price moved less than a split of 3 for 2 makes it. The funds' reports of the quarter before are asked only then."""
    split = split_between(code, before, quarter)
    if f"{quarter:%Y-%m-%d}" in MOVES_SEEN.get(code, ()) or 1 / LARGEST_COUNT_MOVE <= moved * split <= LARGEST_COUNT_MOVE:
        return ""
    now, was = held_abroad(code, share, quarter), held_abroad(code, share, before)
    held = [(Held(now[family].usd, now[family].shares), Held(was[family].usd, was[family].shares)) for family in now if family in was]
    return split_shown(code, quarter, held, split) if len(held) > 1 else ""


@cache
def _table(name: str) -> pd.DataFrame:
    """A table kept by hand, ``COUNTS`` or ``RESULTS``, its rows by company and date, with what of a row can't be read in the column ``unread``, "" where all can: that stops its own company alone (``typed_rows``). Raises for a company unknown, whose rows would be nobody's."""
    path = data_file(COMPANIES_BAKED_SOURCE, name)
    with path.open(encoding="utf-8", newline="") as file:
        header, *rows = csv.reader(line for line in file if line.strip() and not line.startswith("#"))
    dates, numbers = (["date"], ["shares"]) if name == COUNTS else (["first", "last", "counted"], ["earnings", "income", "revenue", "shares"])
    table = pd.DataFrame([[cell.strip() for cell in (row + [""] * len(header))[:len(header)]] for row in rows], columns=header)
    unread = [[] if len(row) == len(header) else [f"{len(row)} cells, not {len(header)}"] for row in rows]
    for column in (*dates, *numbers):
        typed = table[column]
        table[column] = pd.to_datetime(typed, format="%Y-%m-%d", errors="coerce") if column in dates else pd.to_numeric(typed, errors="coerce")
        for place in table.index[table[column].isna() & ((typed != "") | (column in dates and column != "counted"))]:
            unread[place].append(f"{column} {typed[place]!r}")
    table["unread"] = [f"{','.join(row[1:3])}: can't be read: {', '.join(what)}" if what else "" for row, what in zip(rows, unread)]
    if unknown := sorted(set(table["company"]) - set(ABROAD)):
        raise ValueError(f"{path.name}: a company unknown: {', '.join(map(str, unknown))}")
    return table.sort_values(["company", dates[-1 if name == COUNTS else 1]], kind="stable")


def _now() -> pd.Timestamp:
    return pd.Timestamp.now()


def typed_rows(name: str, code: str) -> pd.DataFrame:
    """``code``'s rows of the table ``name``, by date; raises ``ValueError``, naming each, for a row that can't be: unreadable, twice, without a source, not of a quarter's end, or of a day to come; a class of share it hasn't, a number of shares that isn't above zero or jumps with no split to say why; results not of the year to date, with a figure left out or another row's income, whose earnings aren't the income's, whose revenue jumps in a quarter, or whose income turns to a loss. A true jump is named in ``MOVES_SEEN``. Another company's rows stop nothing here."""
    table = _table(name)
    own = table.loc[table["company"] == code]
    if unread := [each for each in own["unread"] if each]:
        raise ValueError(f"{name}.csv, {code}: {'; '.join(unread)}")
    ends = own["date" if name == COUNTS else "last"]
    wrong = [f"{end:%Y-%m-%d}: {why}" for why, some in (
        ("no source", own["source"] == ""), ("not a quarter's end", ~ends.dt.is_quarter_end), ("a day to come", ends > _now()),
        ("typed twice", own.duplicated(["date", "class"] if name == COUNTS else ["first", "last"])),
    ) for end in ends[some]]
    if name == COUNTS:
        wrong += [f"{row.date:%Y-%m-%d}: {code} has no {row[3]} share" for row in own.itertuples() if row[3] not in ABROAD[code].shares]
        wrong += [f"{end:%Y-%m-%d}: a number of shares not above zero" for end in ends[~(own["shares"] > 0)]]
        for _share, each in own.loc[own["shares"] > 0].groupby("class"):
            dated = list(zip(each["date"], each["shares"]))
            for (then, fewer), (day, shares) in zip(dated, dated[1:]):
                moved = shares / fewer / split_between(code, then, day)
                if not 1 / LARGEST_TYPED_MOVE <= moved <= LARGEST_TYPED_MOVE and f"{day:%Y-%m-%d}" not in MOVES_SEEN.get(code, ()):
                    wrong.append(f"{day:%Y-%m-%d}: {moved:.3g} times the shares of {then:%Y-%m-%d}, a figure mistyped, a split not in companies.SPLITS, or a true move to be named in MOVES_SEEN (companies_sources)")
    else:
        blank = {figure: own[figure].isna() & ends.isin(pd.to_datetime(NOT_GIVEN.get((code, figure), ()))) for figure in ("revenue", "shares")}
        moved, seen = _revenue_moves(own), ends.dt.strftime("%Y-%m-%d").isin(MOVES_SEEN.get(code, ()))
        apart = (own["earnings"] * own["shares"] / own["income"] - 1.0).abs()
        earned = _quarters_own(own, "income")
        lost = (earned < 0) & (earned.shift(1) > 0)
        wrong += [f"{end:%Y-%m-%d}: {why}" for why, some in (
            ("no revenue", ~(own["revenue"] > 0) & ~blank["revenue"]), ("no income", own["income"].isna()), ("no average shares", ~(own["shares"] > 0) & ~blank["shares"]),
            ("neither earnings nor average shares", own["earnings"].isna() & own["shares"].isna()),
            ("not of the year to date, from its 1 January", own["first"] != ends.dt.to_period("Y").dt.start_time),
            ("the income of another row", own.duplicated("income", keep=False) & own["income"].notna()),
            ("the quarter's own income is a loss after a profit: a quarter's figure typed for the year to date's, or a true loss to be named in MOVES_SEEN (companies_sources)", lost & ~seen),
            (f"earnings a share times the shares are over {INCOME_WITHIN:.0%} off the income: one of the three mistyped", (apart > INCOME_WITHIN) & ~seen),
        ) for end in ends[some]]
        wrong += [f"{end:%Y-%m-%d}: the quarter's own revenue {moved[place]:.3g} times that of the one before it, a figure mistyped, or a true move to be named in MOVES_SEEN (companies_sources)"
                  for place, end in ends[moved.notna() & ~moved.between(1 / LARGEST_REVENUE_MOVE, LARGEST_REVENUE_MOVE) & ~seen].items()]
    if wrong:
        raise ValueError(f"{name}.csv, {code}: {'; '.join(wrong)}")
    return own


def _follows(own: pd.DataFrame) -> pd.Series:
    """Whether each row's quarter comes right after that of the row before it."""
    return own["last"].dt.to_period("Q") == own["last"].shift(1).dt.to_period("Q") + 1


def _quarters_own(own: pd.DataFrame, figure: str) -> pd.Series:
    """What each row's last quarter alone had of ``figure``, taken out of the years to date typed; none where it can't be."""
    return own[figure].where(own["last"].dt.month == 3, (own[figure] - own[figure].shift(1)).where(_follows(own)))


def _revenue_moves(own: pd.DataFrame) -> pd.Series:
    """How many times the revenue of the quarter before each row's quarter had; none where one of them isn't known by itself."""
    alone = _quarters_own(own, "revenue")
    return (alone / alone.shift(1)).where(_follows(own))


def shares_abroad(code: str, share: str, day: pd.Timestamp) -> float:
    """``code``'s shares of the class ``share`` on ``day``, those it holds itself left out: the number typed for the date nearest to it, the later of two as near, the splits between them worked in or undone."""
    own = typed_rows(COUNTS, code)
    own = own.loc[own["class"] == share].sort_values("date", ascending=False)
    if own.empty:
        raise ValueError(f"no number of {code}'s {share} shares is typed")
    nearest = own.iloc[int((own["date"] - day).abs().to_numpy().argmin())]
    return float(nearest["shares"]) / split_between(code, day, nearest["date"]) * split_between(code, nearest["date"], day)


def values_abroad(code: str, prices: dict[str, pd.Series]) -> pd.Series:
    """``code``'s market value on each date its ``prices`` hold, by class: each class's price times its shares then, added up. Raises for a move no company makes unseen (``companies_sources.doubted_move``)."""
    days = prices[COMMON].index
    if any(not each.index.equals(days) for each in prices.values()):
        raise ValueError(f"{code}'s classes of share have prices on different dates")
    values = pd.Series([round(sum(float(each[day]) * shares_abroad(code, share, day) for share, each in prices.items()), -6) for day in days], index=days)
    for before, day in zip(days, days[1:]):
        if doubt := doubted_move(code, day, float(values[day]), float(values[before])):
            raise ValueError(doubt)
    return values


def stated_by_hand(code: str) -> Stated:
    """``code``'s results as typed: each by its span, the day before it begins and the day it ends, with the day its shares are counted as on (its last, unless another is typed). Income and revenue in single units, the shares single ones."""
    stated = Stated({}, {}, {}, {})
    for row in typed_rows(RESULTS, code).itertuples():
        span = row.first - pd.Timedelta(days=1), row.last
        counted = row.last if pd.isna(row.counted) else row.counted
        stated.earnings[span] = (row.income / row.shares if pd.isna(row.earnings) else row.earnings), counted
        if row.revenue == row.revenue:  # not blank
            stated.revenue[span] = row.revenue * 1e6, counted
        if row.shares == row.shares:
            stated.shares[span] = row.shares * 1e6, counted
    return stated


def doubted_results(code: str, stated: Stated, since: pd.Timestamp) -> str:
    """Why ``stated``, typed by hand, isn't taken, "" where it is: earnings many times the revenue; average diluted shares far from those there were at the span's end, a figure mistyped or a split counted otherwise than typed (``counted``); or, from ``since`` on, an average that jumps in a year (``companies_sources.doubted_average``)."""
    now = pd.Timestamp.max
    for row in typed_rows(RESULTS, code).itertuples():
        if row.shares != row.shares:  # no average in its report: the earnings against the income over the shares there were
            off = row.earnings * sum(shares_abroad(code, share, row.last) for share in ABROAD[code].shares) / (row.income * 1e6) - 1.0
            if abs(off) > INCOME_WITHIN:
                return f"results.csv, {code} to {row.last:%Y-%m-%d}: earnings a share times the shares there were are {off:+.0%} off the income: one of the two mistyped"
    for span, (average, counted) in stated.shares.items():
        end = span[1]
        margin = abs(stated.earnings[span][0]) * average / stated.revenue[span][0] if span in stated.revenue else 0.0
        if margin > LARGEST_MARGIN:
            return f"results.csv, {code} to {end:%Y-%m-%d}: earnings {margin:.3g} times the revenue: a figure mistyped, or a true one to be looked at (companies_abroad)"
        if end < since or (span[0] < since and not since.is_quarter_end):  # before its listing, when its preferred shares were no common ones
            continue
        there = sum(shares_abroad(code, share, end) for share in ABROAD[code].shares) * split_between(code, end, now)
        diluted = average * split_between(code, counted, now) / there
        if not 1 / LARGEST_DILUTION <= diluted <= LARGEST_DILUTION and f"{end:%Y-%m-%d}" not in MOVES_SEEN.get(code, ()):
            return f"results.csv, {code} to {end:%Y-%m-%d}: average shares {diluted:.3g} times those there were: a figure mistyped, or shares counted as after a split, whose day goes into the column counted"
    return doubted_average(code, stated, since)


def results_abroad(code: str, measure: str, since: pd.Timestamp) -> pd.Series:
    """What a share of ``code`` earned, or took in, over the twelve months to the end of each quarter typed, from the first that ended after ``since``, where its prices begin; raises where a figure typed is doubted (``doubted_results``), and where a quarter typed has no twelve months, one before it left out (but before ``EVERY_QUARTER_SINCE``)."""
    stated = stated_by_hand(code)
    if doubt := doubted_results(code, stated, since):
        raise ValueError(doubt)
    found = a_share_over_twelve_months(code, stated, measure)
    every = max(since, pd.Timestamp(EVERY_QUARTER_SINCE.get(code, since)))
    if lost := sorted({end for _start, end in stated.revenue if end >= every} - set(found.index)):
        raise ValueError(f"results.csv, {code}: no twelve months to {', '.join(f'{end:%Y-%m-%d}' for end in lost)}: the year before, or the same part of it, isn't typed")
    return found.loc[found.index >= since]


def to_be_typed(code: str, since: pd.Timestamp, today: pd.Timestamp, after_days: int = TYPED_OVERDUE_DAYS) -> str:
    """What of ``code`` should have been typed by ``today``, ``after_days`` after its quarter's end, and is not: the number of each class of its shares and its results of every quarter from ``since``, where its prices begin, or from ``EVERY_QUARTER_SINCE``; "" for nothing."""
    quarters = pd.date_range(max(since, pd.Timestamp(EVERY_QUARTER_SINCE.get(code, since))), today - pd.Timedelta(days=after_days), freq="QE")
    counts, results = typed_rows(COUNTS, code), typed_rows(RESULTS, code)
    counted = quarters[quarters.is_year_end] if code in YEARLY_COUNTS else quarters
    missing = [f"its {share} shares at {day:%Y-%m-%d} (counts.csv)" for share in ABROAD[code].shares for day in counted.difference(pd.DatetimeIndex(counts.loc[counts["class"] == share, "date"]))]
    missing += [f"its results to {day:%Y-%m-%d} (results.csv)" for day in quarters.difference(pd.DatetimeIndex(results["last"]))]
    return f"{code}: to be typed from its own report: {', '.join(missing)}" if missing else ""


def carried_on_abroad(code: str, measure: str, history: Callable[[str], pd.Series | None], today: pd.Timestamp) -> pd.Series:
    """The baked file ``measure`` of ``code`` as it stands ``today`` ("" its market value; ``PRICE``, or the name of another class of its shares; ``EARNINGS``, ``REVENUE``), ``history`` giving each file as baked: the prices with those since, the rest worked out afresh from them and from the tables kept by hand. Raises where a file of prices is gone, and for results or a number of shares overdue (``to_be_typed``), told by the results alone, so that a value isn't held up by them."""
    def known(share: str) -> pd.Series:
        baked = history(share_code(code, PRICE if share == COMMON else share))
        if baked is None:
            raise ValueError(f"the prices of its {share} share have no history to add to")
        return baked

    def prices(share: str) -> pd.Series:
        return prices_abroad(code, share, known(share), today)

    if measure in (EARNINGS, REVENUE):
        since = known(COMMON).index[0]
        if missing := to_be_typed(code, since, today):
            raise ValueError(missing)
        return results_abroad(code, measure, since)
    if measure:
        return prices(COMMON if measure == PRICE else measure)
    return values_abroad(code, {share: prices(share) for share in ABROAD[code].shares})
