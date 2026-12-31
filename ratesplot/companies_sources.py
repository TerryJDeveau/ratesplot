"""The market value of the largest companies at each quarter's end, asked by the bake alone (batch 57, 14.0; ``companies`` reads what it writes).

No source publishes these figures freely, so they are worked out from two that companies and money managers must
file with the U.S. Securities and Exchange Commission: **the price of a share at the quarter's end times the shares
outstanding**, every class counted. Measured 2026-12-29 (``G:\\Research\\Claude\\ratesplot_b572\\DESIGN.md``,
``G:\\Research\\Claude\\ratesplot_b140``).

* **The price**: a manager of over 100 million dollars reports each quarter how many shares it holds of each company
  and what they are worth (form 13F, out by 45 days after the quarter's end): the one over the other is the price.
  ⚠ One manager's whole filing can be wrong (Fisher's of 2019-03 held older prices, the Swiss National Bank's of
  2016-03 is 4 % off), so a price is taken only where two agree within ``AGREED``: of the four of ``MANAGERS``, then
  of ``RESERVES`` too. ⚠ Values are in dollars, thousands of them, or once hundreds (CalPERS', 2016-06), changed by each
  manager on its own date: told by the middle price of the whole filing (``MIDDLE_PRICE``).
* **The shares**: the count nearest to the quarter's end on the cover of the company's reports, some three weeks from
  it; against the balance sheet's own at that end it is 0.06 to 0.28 % off (RMS). ⚠ A company of several classes is not
  in the SEC's tables of facts; its classes are read from the report's cover page (``R1.htm``), Alphabet's total
  from its balance sheet. A foreign company gives its count once a year.
* ⚠ **A split** between the quarter's end and the cover's date leaves the price before it and the count after it
  (Alphabet's 2022-06 was 20 times too large); one between the last count and the quarter's end, the other way round,
  and then two counts in a row show nothing. Every split is typed in ``companies.SPLITS``; a count that jumps with none there to
  say why stops that company's bake (``doubted_count``), and so do the managers' own numbers of shares when they jump
  alike as the price goes the other way (``doubted_holdings``): over the 849 quarters a company has from 2013-09 to
  2026-09 that names each of the ten splits, were it not typed, and no quarter without one. Alphabet's of 2014-04 it
  doesn't see: it was paid in shares of another class, which its count shows.

* **A share's price, earnings and revenue** (14.1), each kept in the shares of its own date. The price is the one above.
  **Earnings and revenue are of twelve months** to the end of each of the company's quarters, from the figures its reports
  state, as first filed: a quarter's, the year's to date, a year's. Each is taken as an edge from the day before it begins
  to the day it ends, and twelve months as the shortest way back a year (``over_twelve_months``): a year's own figure, or
  the year before, plus this year to date, less the same of the year before; so no quarter is missing where a report
  leaves one out, as every yearly report leaves out the fourth. ⚠ A figure is in the shares of the day it was filed.
  Revenue is over the average diluted shares of the same twelve months, which can't be put together so
  (``average_shares_over_twelve_months``). Measured
  2026-12-30 (``G:\\Research\\Claude\\ratesplot_b141``): of eleven companies, nine's earnings are a data service's to a cent; Meta's
  (29.31) and Tesla's (0.91) are not, but are their net incomes over their shares.

The check: the value of the shares that outsiders hold, which each company states once a year on its report's cover
(``EntityPublicFloat``): 98.7 to 101.3 % of these figures for Apple, Microsoft and AMD, lower by what insiders hold for others.
"""

from __future__ import annotations

import json
import re
from collections import defaultdict, deque
from collections.abc import Callable, Iterable, Mapping
from functools import cache
from html import unescape
from math import log10
from statistics import median
from typing import NamedTuple

import pandas as pd

from .companies import EARNINGS, listed_on, shares_there_were, split_between
from .companies_releases import filings_listed, last_year
from .http import sec_get

# The managers whose holdings are read, by their numbers at the SEC; Swiss National Bank's hold no bank's shares, and few hold those
# of a foreign company. Then those asked only where fewer than two of the first agree.
MANAGERS = {"Swiss National Bank": 1582202, "CalPERS": 919079, "Northern Trust": 73124, "New York State Common Retirement Fund": 810265}
RESERVES = {"Geode": 1214717, "Charles Schwab": 884546, "Fisher": 850529}
# Two managers' prices of a share agree when they are within this of each other, a share of the price.
AGREED = 0.001
# The middle price of the shares in a filing is about this many dollars: 16 to 90 in the 216 filings read, 2013 to 2026. So its unit,
# a power of ten of dollars, is the one that brings it nearest.
MIDDLE_PRICE = 40.0
# A value that moves by more than this many times in a quarter is not taken until it is looked at (``MOVES_SEEN``); nor is one whose
# count of shares does by more than the second, splits apart: a split of 3 for 2 or more not in ``SPLITS``. Two true ones since 2013.
LARGEST_MOVE = 3.0
LARGEST_COUNT_MOVE = 1.3
# Two managers' numbers of a share held have moved alike when their moves over a quarter are within this many times each other.
MOVED_ALIKE = 1.1
# The furthest a count may stand from its quarter's end, in days, before it and after it: the covers of a company's reports are three months apart.
COUNT_BEFORE_DAYS = 60
COUNT_AFTER_DAYS = 100
# Managers have 45 days to report: the bake begins to ask this many days after a quarter's end, and calls a figure still missing after the second a fault.
REPORTED_AFTER_DAYS = 42
OVERDUE_AFTER_DAYS = 80
# A company's own quarter is out from this many days after its end (Meta's and Tesla's 22, 2026-10), by the second at the latest: a yearly
# report's last day is the 60th to the 90th.
RESULTS_AFTER_DAYS = 18
RESULTS_OVERDUE_DAYS = 100
QUARTER_DAYS = 91
# The figures of a report by the days they cover: a quarter, the year to date, a year of 52 or 53 weeks.
SPANS_DAYS = ((80, 100), (170, 195), (260, 285), (345, 380))
# Two dates this near are one: a year of 52 weeks, its end given as the month's in some reports; a quarter that ends on the Sunday nearest the month's end.
SAME_DATE_DAYS = 7
# How long after its listing a company's average shares may still grow by what became common shares at it: to its second yearly report.
SETTLED_AFTER_DAYS = 730
# A company just listed has its first twelve months with its first yearly report, by this many days after its listing at the latest.
FIRST_RESULTS_OVERDUE_DAYS = 460
# How far from a quarter of a company's own the shares counted for its market value may stand, in days: the calendar's quarter before it, whose value is out sooner.
SHARES_COUNTED_WITHIN_DAYS = 100
FIRST_QUARTER = pd.Timestamp("2013-06-30")  # the managers' tables of holdings begin
SUBMISSIONS_URL = "https://data.sec.gov/submissions/{name}"
CONCEPT_URL = "https://data.sec.gov/api/xbrl/companyconcept/CIK{cik:010d}/{taxonomy}/{tag}.json"
ARCHIVE_URL = "https://www.sec.gov/Archives/edgar/data/{cik}/{accession}/{name}"
FOLDER_URL = "https://www.sec.gov/Archives/edgar/data/{cik}/{{number}}"

COVER = ("dei", "EntityCommonStockSharesOutstanding")
SHEET = ("us-gaap", "CommonStockSharesOutstanding")


class Filer(NamedTuple):
    """How a company's value is read: its numbers at the SEC, oldest first; its share's CUSIPs; what counts its shares."""

    ciks: tuple[int, ...]
    cusips: tuple[str, ...]
    count: str = "cover"  # "cover", "sheet", "classes" (each class on the cover page) or "yearly" (a foreign company's, once a year)
    weights: tuple[tuple[str, float], ...] = ()  # what a class's share is in shares of the one priced, by its letter; one for one unnamed
    issuer: str = ""  # how the managers' tables name it, where its CUSIP isn't known yet
    own_shares: float = 1.0  # how many of the company's own shares one share in New York stands for
    revenue: tuple[str, ...] = ("RevenueFromContractWithCustomerExcludingAssessedTax",)  # what its reports call its whole revenue, today's name first, then those of its last year


FILERS = {
    "NVDA": Filer((1045810,), ("67066G104",), revenue=("Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax")),
    "AAPL": Filer((320193,), ("037833100",)),
    "GOOG": Filer((1288776, 1652044), ("38259P508", "02079K305"), "sheet", revenue=("Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax")),
    "MSFT": Filer((789019,), ("594918104",)),
    "AMZN": Filer((1018724,), ("023135106",)),
    "TSM": Filer((1046179,), ("874039100",), "yearly", own_shares=5.0),
    "META": Filer((1326801,), ("30303M102",), "classes"),
    "AVGO": Filer((1441634, 1649338, 1730168), ("Y0486S104", "Y09827109", "11135F101")),
    "TSLA": Filer((1318605,), ("88160R101",), revenue=("Revenues",)),
    "MU": Filer((723125,), ("595112103",)),
    "LLY": Filer((59478,), ("532457108",), revenue=("Revenues",)),
    "BRK": Filer((1067983,), ("084670702",), "classes", (("A", 1500.0),)),
    "AMD": Filer((2488,), ("007903107",)),
    "JPM": Filer((19617,), ("46625H100",), revenue=("RevenuesNetOfInterestExpense",)),
    "WMT": Filer((104169,), ("931142103",), revenue=("Revenues",)),
    "ASML": Filer((937966,), ("N07059210",), "yearly"),
    "SPCX": Filer((1181412,), ("84615Q103",), "classes"),
    # Listed 2026-11-19: no manager's table has held it yet, so its CUSIP is not known.
    "ANT": Filer((2130357,), (), "classes", issuer="ANTHROPIC"),
}
# A move larger than ``LARGEST_MOVE`` or ``LARGEST_COUNT_MOVE`` that was looked at and is true: Micron's and SK hynix's price (2026), and SK hynix's in the
# last quarter of 2008; the shares given for Xilinx and for the old Broadcom, and those SK hynix sold in 2009 and, to SK Telecom, in 2012; its average
# shares with its convertible bonds in 2010; its first losses after a profit (2007-12, 2011-09, 2019-12, 2022-12), and Samsung's (2008-12). Samsung's four sales of shares in 1998 and
# 1999; its losses of 1997 and 1998, a common share's alone, over both classes' shares; what it paid for preferred shares in 2007, taken off its earnings a share.
MOVES_SEEN: dict[str, tuple[str, ...]] = {"MU": ("2026-06-30",), "AMD": ("2022-03-31",), "AVGO": ("2016-03-31",), "SKHY": (
    "2007-12-31", "2008-12-31", "2009-03-31", "2009-06-30", "2009-09-30", "2010-03-31", "2010-06-30", "2010-09-30", "2010-12-31", "2011-09-30", "2012-03-31", "2019-12-31", "2022-12-31",
    "2026-06-30"), "SAMSUNG": ("1997-12-31", "1998-06-30", "1998-12-31", "1999-03-31", "1999-06-30", "2007-03-31", "2007-06-30", "2008-12-31")}


class NotYet(ValueError):
    """A quarter's figure isn't out: too few managers' prices, or no report since its end."""


def forget_answers() -> None:
    """Ask everything afresh: what one bake read isn't kept for the next in the same process."""
    for kept in (_filings, _holdings, _concept, _on_covers, _spans, _stated):
        kept.cache_clear()


def _text(url: str) -> str:
    return sec_get(url).text


@cache
def _filings(cik: int) -> tuple[tuple[str, str, str, str], ...]:
    """Every filing of ``cik``: (the date it reports on, its form, its number, the day filed), oldest first."""
    newest = json.loads(_text(SUBMISSIONS_URL.format(name=f"CIK{cik:010d}.json")))["filings"]
    parts = [newest["recent"], *(json.loads(_text(SUBMISSIONS_URL.format(name=each["name"]))) for each in newest["files"])]
    rows = {row for part in parts for row in zip(part["reportDate"], part["form"], part["accessionNumber"], part["filingDate"])}
    return tuple(sorted(rows))


def parse_holdings(xml: str) -> dict[str, tuple[float, float]]:
    """A form 13F's table: each share's value, as the filing gives it, and number of shares, by CUSIP and by its issuer's name ("NVIDIA CORPORATION"); options and bonds left out."""
    held: dict[str, tuple[float, float]] = {}
    for entry in re.findall(r"<(?:\w+:)?infoTable>(.*?)</(?:\w+:)?infoTable>", xml, re.S):
        def field(tag: str) -> str:
            found = re.search(rf"<(?:\w+:)?{tag}>([^<]*)<", entry)
            return found.group(1).strip() if found else ""

        if field("putCall") or field("sshPrnamtType").upper() != "SH":
            continue
        for name in (field("cusip").upper().zfill(9), field("nameOfIssuer").upper()):
            value, shares = held.get(name, (0.0, 0.0))
            held[name] = value + float(field("value")), shares + float(field("sshPrnamt"))
    return held


class Held(NamedTuple):
    """What a manager's filing says of a share: its price at the quarter's end, U.S. dollars, and how many the manager held."""

    price: float
    shares: float


@cache
def _holdings(manager: str, quarter: str) -> dict[str, Held] | None:
    """Each share ``manager`` held at ``quarter``'s end, by CUSIP and by its issuer's name; empty where it has filed nothing. None where its filing can't be read, said in the log once: two others that agree are enough."""
    try:
        return _read_holdings(manager, quarter)
    except Exception as failure:
        print(f"  {manager}'s holdings at {quarter} can't be read and are passed over: {failure}.")
        return None


def _read_holdings(manager: str, quarter: str) -> dict[str, Held]:
    """``_holdings``, asked: the first filing of the quarter, its values turned into dollars (``MIDDLE_PRICE``)."""
    cik = (MANAGERS | RESERVES)[manager]
    accession = next((number for when, form, number, _filed in _filings(cik) if when == quarter and form == "13F-HR"), None)
    if accession is None:
        return {}
    folder = {"cik": cik, "accession": accession.replace("-", "")}
    listing = json.loads(_text(ARCHIVE_URL.format(**folder, name="index.json")))["directory"]["item"]
    held: dict[str, tuple[float, float]] = {}
    for each in listing:
        name = each["name"]
        if name.lower().endswith(".xml") and "primary" not in name.lower():
            held |= parse_holdings(_text(ARCHIVE_URL.format(**folder, name=name)))
    found = {name: Held(value / shares, shares) for name, (value, shares) in held.items() if shares > 0 and value > 0}
    if not found:
        return {}
    unit = 10.0 ** round(log10(MIDDLE_PRICE / median(each.price for each in found.values())))
    return {name: Held(each.price * unit, each.shares) for name, each in found.items()}


def _held(manager: str, code: str, quarter: pd.Timestamp) -> Held | None:
    """What ``manager`` held of ``code`` at ``quarter``'s end; None where it held none, has filed nothing, or its filing can't be read."""
    filer, held = FILERS[code], _holdings(manager, f"{quarter:%Y-%m-%d}") or {}
    own = next((held[cusip] for cusip in filer.cusips if cusip in held), None)
    if own is None and filer.issuer:
        own = next((each for name, each in held.items() if name.startswith(filer.issuer)), None)
    return own


def agreed_price(prices: Iterable[float]) -> float | None:
    """The price that two or more of ``prices`` agree on (``AGREED``), the mean of the two nearest each other; None where none do."""
    ordered = sorted(prices)
    pairs = [(high / low - 1.0, (low + high) / 2.0) for low, high in zip(ordered, ordered[1:])]
    closest = min(pairs, default=None)
    return closest[1] if closest is not None and closest[0] <= AGREED else None


def price_at(code: str, quarter: pd.Timestamp) -> float:
    """The price of ``code``'s share at ``quarter``'s end, U.S. dollars, as traded then; raises ``NotYet`` with fewer than two managers' prices, ``ValueError`` where no two agree or where too few are left by filings that can't be read."""
    found: dict[str, float] = {}
    unread: list[str] = []
    for asked in (MANAGERS, RESERVES):
        for manager in asked:
            if (held := _held(manager, code, quarter)) is not None:
                found[manager] = held.price
            elif _holdings(manager, f"{quarter:%Y-%m-%d}") is None:
                unread.append(manager)
        if (price := agreed_price(found.values())) is not None:
            return price
    if len(found) < 2 and unread:
        raise ValueError(f"{len(found)} of the managers read hold {code} at {quarter:%Y-%m-%d}; two are needed, and what {', '.join(unread)} filed can't be read")
    if len(found) < 2:
        raise NotYet(f"{len(found)} of the managers read hold {code} at {quarter:%Y-%m-%d}; two are needed")
    raise ValueError(f"no two managers agree on {code}'s price at {quarter:%Y-%m-%d}: " + ", ".join(f"{name} {value:.2f}" for name, value in found.items()))


@cache
def _concept(cik: int, taxonomy: str, tag: str) -> tuple[tuple[pd.Timestamp, pd.Timestamp, float], ...]:
    """A fact of ``cik``'s reports: (its date, the day filed, the figure) as first filed, so before any later split is worked back into it, oldest first."""
    units = json.loads(_text(CONCEPT_URL.format(cik=cik, taxonomy=taxonomy, tag=tag)))["units"]
    first: dict[str, tuple[str, float]] = {}
    for each in sorted(max(units.values(), key=len), key=lambda each: each["filed"]):
        if each["val"]:
            first.setdefault(each["end"], (each["filed"], float(each["val"])))
    return tuple((pd.Timestamp(end), pd.Timestamp(filed), value) for end, (filed, value) in sorted(first.items()))


def parse_cover(page: str) -> dict[str, float]:
    """The shares outstanding by class ("A", "B"; "" where unnamed) on a report's cover page as the SEC lays it out (``R1.htm``), in single shares."""
    head = re.sub(r"<[^>]+>", " ", page)[:4000]
    scale = {"thousands": 1e3, "millions": 1e6}.get((re.search(r"shares in (thousands|millions)", head, re.I) or ["", ""])[1].lower(), 1.0)
    page = re.sub(r"<script.*?</script>|<style.*?</style>", "", page, flags=re.S)
    counts: dict[str, float] = {}
    letter = ""
    for row in re.findall(r"<tr.*?</tr>", page, re.S):
        cells = [re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", cell))).strip() for cell in re.findall(r"<t[dh].*?</t[dh]>", row, re.S)]
        if not cells:
            continue
        named = re.search(r"\bClass ([A-Z])\b", cells[0], re.I)
        if named and len(cells[0]) < 60:
            letter = named.group(1).upper()
        if cells[0].startswith("Entity Common Stock, Shares Outstanding"):
            # A page of 2014 has each figure's definition after it in the same cell.
            figures = [float(found.group().replace(",", "")) for cell in cells[1:] if (found := re.match(r"\d[\d,]{2,}(\.\d+)?(?=\s|$)", cell))]
            for place, figure in enumerate(figures):
                counts[letter if len(figures) == 1 else chr(ord("A") + place)] = figure * scale
    return counts


class Count(NamedTuple):
    """A company's shares outstanding: the date they were counted, the date to which splits are worked into the count, and the count, in shares of the one priced."""

    when: pd.Timestamp
    basis: pd.Timestamp
    shares: float


@cache
def _on_covers(code: str, quarter: pd.Timestamp) -> list[Count]:
    """``code``'s shares on the cover page of each report filed near ``quarter``'s end, each class in shares of the one priced (``Filer.weights``), dated by the day filed."""
    filer = FILERS[code]
    weights = dict(filer.weights)
    first, last = quarter - pd.Timedelta(days=COUNT_BEFORE_DAYS), quarter + pd.Timedelta(days=COUNT_AFTER_DAYS)
    found = []
    for cik in filer.ciks:
        for _when, form, number, filed in _filings(cik):
            if form in ("10-Q", "10-K") and first <= (day := pd.Timestamp(filed)) <= last:
                counts = parse_cover(_text(ARCHIVE_URL.format(cik=cik, accession=number.replace("-", ""), name="R1.htm")))
                if not counts:
                    raise ValueError(f"{code}'s report filed {filed} has no count of its shares on its cover page")
                found.append(Count(day, day, sum(count * weights.get(letter, 1.0) for letter, count in counts.items())))
    return found


def shares_at(code: str, quarter: pd.Timestamp, today: pd.Timestamp | None = None) -> Count:
    """The shares of ``code`` outstanding at ``quarter``'s end: the count nearest to it; ``NotYet`` while a nearer one may still come (``today``, now unless given).

    A foreign company's, given once a year, is the newest filed by then, so that a figure once baked is the one a
    later bake works out too.
    """
    filer = FILERS[code]
    facts = [] if filer.count == "classes" else sorted(fact for cik in filer.ciks for fact in _facts_of(cik, filer.count))
    if filer.count == "yearly":
        known = [(when, value) for when, filed, value in facts if filed <= quarter]
        if not known:
            raise ValueError(f"no count of {code}'s shares was filed by {quarter:%Y-%m-%d}")
        when, value = known[-1]
        return Count(when, when, value / filer.own_shares)
    middle = median(value for _when, _filed, value in facts) if facts else 1.0
    # A balance sheet has every split to the day it was filed worked in, a cover those to its own date. A count far from the others is in another unit.
    counts = [Count(when, filed if filer.count == "sheet" else when, value) for when, filed, value in facts if middle / 300 < value < middle * 300]
    near = [each for each in counts if -COUNT_BEFORE_DAYS <= (each.when - quarter).days <= COUNT_AFTER_DAYS] or _on_covers(code, quarter)
    if not near:
        raise NotYet(f"{code} has given no count of its shares near {quarter:%Y-%m-%d}")
    nearest = min(near, key=lambda each: abs((each.when - quarter).days))
    waited = ((pd.Timestamp.now() if today is None else today) - quarter).days
    if nearest.when < quarter and waited <= (quarter - nearest.when).days:
        raise NotYet(f"{code}'s next count of its shares may be nearer to {quarter:%Y-%m-%d}")
    return nearest


def _facts_of(cik: int, count: str) -> tuple[tuple[pd.Timestamp, pd.Timestamp, float], ...]:
    """The counts of its shares in ``cik``'s reports: the cover's, or the balance sheet's; none where the SEC's tables hold none."""
    try:
        return _concept(cik, *(SHEET if count == "sheet" else COVER))
    except Exception as failure:
        if getattr(getattr(failure, "response", None), "status_code", None) == 404:
            return ()
        raise


def shares_on(code: str, count: Count, day: pd.Timestamp) -> float:
    """``count`` as it would have been counted on ``day``: the splits between the two undone, or worked in."""
    return count.shares / split_between(code, day, count.basis) * split_between(code, count.basis, day)


def value_at(code: str, quarter: pd.Timestamp, today: pd.Timestamp | None = None) -> tuple[float, float, float]:
    """``code``'s market value at ``quarter``'s end, U.S. dollars, with its price and its shares, both as they were then."""
    shares = shares_on(code, shares_at(code, quarter, today), quarter)
    price = price_at(code, quarter)
    return price * shares, price, shares


def quarters_due(last: pd.Timestamp | None, today: pd.Timestamp) -> list[pd.Timestamp]:
    """The quarters' ends after ``last`` (all since ``FIRST_QUARTER`` with None) that managers have reported on by ``today`` (``REPORTED_AFTER_DAYS``)."""
    first = FIRST_QUARTER if last is None else last + pd.Timedelta(days=1)
    return list(pd.date_range(first, today - pd.Timedelta(days=REPORTED_AFTER_DAYS), freq="QE"))


def carried_on(code: str, baked: pd.Series, today: pd.Timestamp) -> pd.Series:
    """``code``'s values as baked, with each quarter's since that is out by ``today``: nothing is asked where none is due, and no value baked is worked out again.

    Raises for a quarter overdue, and for a value, a count or the managers' holdings that move as no company's do unseen
    (``doubted_move``, ``doubted_count``, ``doubted_holdings``).
    """
    values = baked.dropna()
    for quarter in quarters_due(values.index[-1], today):
        try:
            value, _price, shares = value_at(code, quarter, today)
        except NotYet as missing:
            if (today - quarter).days > OVERDUE_AFTER_DAYS:
                raise ValueError(f"{missing}, {(today - quarter).days} days after the quarter's end") from None
            print(f"  {code}: {missing}.")
            break
        if doubt := doubted_move(code, quarter, value, float(values.iloc[-1])) or doubted_count(code, quarter, shares, today) or doubted_holdings(code, quarter, today):
            raise ValueError(doubt)
        values = pd.concat([values, pd.Series([round(value, -6)], index=pd.DatetimeIndex([quarter]))])
    return values


def prices_carried_on(code: str, baked: pd.Series, values: pd.Series) -> pd.Series:
    """The price of ``code``'s share as baked, with that of each quarter's end since that its market ``values`` hold: a price is taken with the value it is in, whose guards see a split."""
    prices = baked.dropna()
    for quarter in values.index[values.index > prices.index[-1]]:
        prices = pd.concat([prices, pd.Series([float(f"{price_at(code, quarter):.6g}")], index=pd.DatetimeIndex([quarter]))])
    return prices


@cache
def _spans(cik: int, tag: str) -> dict[tuple[pd.Timestamp, pd.Timestamp], tuple[float, pd.Timestamp]]:
    """What ``cik``'s reports state of ``tag`` over a quarter, a year to date or a year: (the day before it begins, the day it ends) to (the figure, the day filed), as first filed."""
    try:
        units = json.loads(_text(CONCEPT_URL.format(cik=cik, taxonomy="us-gaap", tag=tag)))["units"]
    except Exception as failure:
        if getattr(getattr(failure, "response", None), "status_code", None) == 404:
            return {}  # no report with it yet
        raise
    found: dict[tuple[pd.Timestamp, pd.Timestamp], tuple[float, pd.Timestamp]] = {}
    for each in sorted(max(units.values(), key=len), key=lambda each: each["filed"]):
        if "start" in each:
            start, end = pd.Timestamp(each["start"]), pd.Timestamp(each["end"])
            if any(least <= (end - start).days <= most for least, most in SPANS_DAYS):
                found.setdefault((start - pd.Timedelta(days=1), end), (float(each["val"]), pd.Timestamp(each["filed"])))
    return found


def over_twelve_months(figures: Mapping[tuple[pd.Timestamp, pd.Timestamp], float]) -> pd.Series:
    """The twelve months to the end of each quarter of ``figures``, stated of spans from the day before each begins to the day it ends: the fewest of them that lead from a year before to it, each added, or taken off where it leads back; none where they don't."""
    days = sorted({day for span in figures for day in span})
    one: dict[pd.Timestamp, pd.Timestamp] = {}  # each date by the first of those that are the same
    for before, day in zip([None, *days], days):
        one[day] = one[before] if before is not None and (day - before).days <= SAME_DATE_DAYS else day
    ways: dict[pd.Timestamp, list[tuple[pd.Timestamp, float]]] = defaultdict(list)
    for (start, end), figure in figures.items():
        ways[one[start]].append((one[end], figure))
        ways[one[end]].append((one[start], -figure))
    least, most = SPANS_DAYS[-1]
    sums: dict[pd.Timestamp, float] = {}
    for end in sorted({one[end]: end for end in sorted(end for _start, end in figures)}.values()):
        a_year_before = [day for day in ways if least <= (one[end] - day).days <= most]
        if not a_year_before:
            continue
        first = min(a_year_before, key=lambda day: abs((one[end] - day).days - 365))
        reached, waiting = {first: 0.0}, deque([first])
        while waiting and one[end] not in reached:
            here = waiting.popleft()
            for day, figure in ways[here]:
                if day not in reached:
                    reached[day] = reached[here] + figure
                    waiting.append(day)
        if one[end] in reached:
            sums[end] = reached[one[end]]
    return pd.Series(sums, index=pd.DatetimeIndex(list(sums)), dtype=float)


class Stated(NamedTuple):
    """What a company's reports state, each by its span: earnings a share (diluted), revenue, and the average diluted shares, with the day each was first filed; and its net income, by which the earnings' sign is told (``doubted_sign``)."""

    earnings: dict[tuple[pd.Timestamp, pd.Timestamp], tuple[float, pd.Timestamp]]
    revenue: dict[tuple[pd.Timestamp, pd.Timestamp], tuple[float, pd.Timestamp]]
    shares: dict[tuple[pd.Timestamp, pd.Timestamp], tuple[float, pd.Timestamp]]
    income: dict[tuple[pd.Timestamp, pd.Timestamp], tuple[float, pd.Timestamp]] = {}


def average_shares_over_twelve_months(shares: Mapping[tuple[pd.Timestamp, pd.Timestamp], float]) -> pd.Series:
    """The average diluted ``shares`` of the twelve months to the end of each quarter, from those stated of spans (``over_twelve_months``), all counted alike: a year's as its report gives it, else the mean of its four quarters' own, by their days.

    An average of diluted shares can't be put together as a sum of money can, the year's, plus this year to date, less last
    year's: convertible shares and options count in some periods and not in others, and none in a loss, so what comes out can
    lie outside every average printed (AMD's twelve months to 2005-06: 359 million, its quarters 375 to 418). A year's
    last quarter is seldom stated by itself: the middle one of the quarter before, the quarter after and the year less its
    other three stands for it, 1.6 % off (RMS) on the 305 whose releases print it, which is 0.4 % of the twelve months'.
    That way of a sum is left for a quarter that nothing else gives.
    """
    near = pd.Timedelta(days=SAME_DATE_DAYS)

    def long_as(lengths: tuple[int, int]) -> dict[tuple[pd.Timestamp, pd.Timestamp], float]:
        """Those of ``shares`` of so many days, one stated twice, its dates a few days apart, once: as first given."""
        kept: dict[tuple[pd.Timestamp, pd.Timestamp], float] = {}
        for span, figure in shares.items():
            if lengths[0] <= (span[1] - span[0]).days <= lengths[1] and not any(abs(span[0] - start) <= near and abs(span[1] - end) <= near for start, end in kept):
                kept[span] = figure
        return kept

    quarters, years = long_as(SPANS_DAYS[0]), long_as(SPANS_DAYS[-1])
    for (start, end), figure in years.items():
        within = sorted(span for span in quarters if span[0] >= start - near and span[1] <= end + near)
        after = next((span for span in quarters if abs(span[0] - end) <= near), None)
        if len(within) == 3 and end - within[-1][1] > near and after is not None:
            last = within[-1][1], end
            less = (figure * (end - start).days - sum(quarters[span] * (span[1] - span[0]).days for span in within)) / (last[1] - last[0]).days
            quarters[last] = median((less, quarters[within[-1]], quarters[after]))

    def by_days(stated: Mapping[tuple[pd.Timestamp, pd.Timestamp], float]) -> pd.Series:
        lengths = {(start, end): float((end - start).days) for start, end in stated}
        return over_twelve_months({span: figure * lengths[span] for span, figure in stated.items()}) / over_twelve_months(lengths)

    found = by_days(shares)
    for day, figure in by_days(quarters).items():
        if day in found.index and not any(abs(day - end) <= near for _start, end in years):
            found[day] = figure
    return found


def a_share_over_twelve_months(code: str, stated: Stated, measure: str) -> pd.Series:
    """What a share of ``code`` earned, or took in, over the twelve months to the end of each quarter ``stated``, in the shares of that day; over all the shares there are where the twelve months began before its listing (``companies.shares_there_were``), and in the year after that the whole income over the average shares."""
    now = pd.Timestamp.max
    in_todays = {span: figure / split_between(code, filed, now) for span, (figure, filed) in stated.earnings.items()}
    average = average_shares_over_twelve_months({span: figure * split_between(code, filed, now) for span, (figure, filed) in stated.shares.items()})
    if measure == EARNINGS:
        found = over_twelve_months(in_todays)
    else:
        revenue = over_twelve_months({span: figure for span, (figure, _filed) in stated.revenue.items()})
        found = (revenue / average).dropna()
    if (listed := listed_on(code)) is not None and not (young := found.loc[found.index < listed + pd.DateOffset(years=2)]).empty:
        # In the first year the average is of common shares alone, and before the listing most were preferred: over all the shares there are.
        # In the second, a figure a share from before the listing would be taken off (Tesla's twelve months to 2011-06 came to +2.04, a loss of
        # 2.03): the income over the average shares of the twelve months.
        whole = over_twelve_months({span: figure * stated.shares[span][0] for span, (figure, _filed) in stated.earnings.items() if span in stated.shares} if measure == EARNINGS
                                   else {span: figure for span, (figure, _filed) in stated.revenue.items()})
        counted = shares_there_were(code)
        for day in young.index.intersection(whole.index):
            nearest = min(counted.index, key=lambda when: abs((when - day).days), default=None)
            if day >= listed + pd.DateOffset(years=1):
                if day in average.index:
                    found[day] = whole[day] / average[day]
            elif nearest is not None and abs((nearest - day).days) <= SHARES_COUNTED_WITHIN_DAYS:
                found[day] = whole[day] / (counted[nearest] * split_between(code, nearest, now))
    return pd.Series([float(f"{figure * split_between(code, day, now):.6g}") for day, figure in found.items()], index=found.index, dtype=float)


def _first_filed(cik: int, tags: Iterable[str]) -> dict[tuple[pd.Timestamp, pd.Timestamp], tuple[float, pd.Timestamp]]:
    """``_spans`` of several names of one thing, each span's figure the first filed under any: a company that changes the name leaves its last year under the old one (Alphabet's revenue, 2025-07)."""
    found: dict[tuple[pd.Timestamp, pd.Timestamp], tuple[float, pd.Timestamp]] = {}
    for tag in tags:
        for span, (figure, filed) in _spans(cik, tag).items():
            if span not in found or filed < found[span][1]:
                found[span] = figure, filed
    return found


def stated_in_tables(code: str, _today: pd.Timestamp, _after: pd.Timestamp) -> Stated:
    """What the SEC's tables of facts hold of ``code``'s results under today's number and the names its reports use."""
    filer = FILERS[code]
    cik = filer.ciks[-1]
    return Stated(_spans(cik, "EarningsPerShareDiluted"), _first_filed(cik, filer.revenue), _spans(cik, "WeightedAverageNumberOfDilutedSharesOutstanding"), _spans(cik, "NetIncomeLoss"))


def _table_rows(page: str) -> list[list[str]]:
    """The rows of a report's page as the SEC lays it out (``R4.htm``), each cell's words."""
    page = re.sub(r"<script.*?</script>|<style.*?</style>", "", page, flags=re.S)
    return [[re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", cell))).strip() for cell in re.findall(r"<t[dh].*?</t[dh]>", row, re.S)] for row in re.findall(r"<tr.*?</tr>", page, re.S)]


def parse_earnings_by_class(page: str, a_class: float) -> dict[tuple[pd.Timestamp, pd.Timestamp], tuple[float, float, float]]:
    """Berkshire Hathaway's statement of earnings: by span, earnings of a class B share, total revenue and the average shares, all as class B ones, from what it states of class A, ``a_class`` of B to one, which has more figures. Raises where the page is laid out otherwise."""
    rows = _table_rows(page)
    if len(rows) < 3 or not re.search(r"statements? of earnings", rows[0][0], re.I):
        raise ValueError("the page is no statement of earnings")
    lengths = [int(found.group(1)) for cell in rows[0][1:] if (found := re.match(r"(\d+) Months Ended", cell))]
    ends = [pd.Timestamp(cell) for cell in rows[1]]
    scale = {"thousands": 1e3, "millions": 1e6}.get((re.search(r"\$ in (thousands|millions)", rows[0][0], re.I) or ["", ""])[1].lower(), 1.0)
    if not lengths or len(ends) % len(lengths):
        raise ValueError("its columns are not told by their months")
    months = [length for length in lengths for _each in range(len(ends) // len(lengths))]
    member, found = "", {}
    for cells in rows[2:]:
        figures = [float(re.sub(r"[$,()\s]", "", cell)) * (-1.0 if "(" in cell else 1.0) for cell in cells[1:] if re.fullmatch(r"\$?\s*\(?\$?\s*[\d,]+(\.\d+)?\)?", cell)]
        if cells[0].endswith("[Member]"):
            member = cells[0]
        elif len(figures) == len(ends):
            for what, row, under in (("earned", "Net earnings per average equivalent", "Class A"), ("shares", "Average equivalent shares outstanding", "Class A"), ("revenue", "Total revenues", "")):
                if cells[0].startswith(row) and (under in member if under else not member):
                    found.setdefault(what, figures)
    if len(found) != 3:
        raise ValueError(f"it has no {' and no '.join(sorted({'earned', 'shares', 'revenue'} - set(found)))}")
    return {
        (end - pd.offsets.MonthEnd(length), end): (earned / a_class, revenue * scale, shares * a_class)
        for end, length, earned, revenue, shares in zip(ends, months, found["earned"], found["revenue"], found["shares"])
    }


# Its last yearly report and what came after it are among the reports of this many days.
_REPORTS_READ_DAYS = 500


def _stated_by_berkshire(code: str, _today: pd.Timestamp, after: pd.Timestamp) -> Stated:
    """Berkshire Hathaway's results, which it states by class of share, so that the SEC's tables hold none of them a share: from the statement of earnings of each of its last reports; nothing where none is of a quarter ``after``."""
    filer = FILERS[code]
    cik = filer.ciks[-1]
    listed = [each for each in _filings(cik) if each[1] in ("10-Q", "10-K")]
    stated = Stated({}, {}, {})
    if not any(pd.Timestamp(when) > after for when, *_rest in listed):
        return stated
    reports = [(pd.Timestamp(filed), number) for _when, _form, number, filed in listed]
    newest = max(filed for filed, _number in reports)
    for filed, number in sorted(reports):
        if (newest - filed).days <= _REPORTS_READ_DAYS:
            page = _text(ARCHIVE_URL.format(cik=cik, accession=number.replace("-", ""), name="R4.htm"))
            for span, figures in parse_earnings_by_class(page, dict(filer.weights)["A"]).items():
                for kept, figure in zip(stated, figures):
                    kept.setdefault(span, (figure, filed))
    return stated


def _stated_in_releases(code: str, today: pd.Timestamp, _after: pd.Timestamp) -> Stated:
    """What a foreign company's releases of its last four quarters state (``companies_releases``); nothing where the newest that may be out by ``today`` is not."""
    cik = FILERS[code].ciks[-1]
    recent = filings_listed(_text(SUBMISSIONS_URL.format(name=f"CIK{cik:010d}.json")))
    stated = Stated({}, {}, {})
    for results, filed in reversed(last_year(code, today, recent, FOLDER_URL.format(cik=cik), _text)):  # the oldest first, so that each figure is as first filed
        for span, result in results.items():
            for kept, figure in zip(stated, result):
                kept.setdefault(span, (figure, filed))
    return stated


# A company whose results the SEC's tables hold in part or not at all, by what reads them.
READERS: dict[str, Callable[[str, pd.Timestamp, pd.Timestamp], Stated]] = {"BRK": _stated_by_berkshire, "TSM": _stated_in_releases, "ASML": _stated_in_releases}


@cache
def _stated(code: str, today: pd.Timestamp, after: pd.Timestamp) -> Stated:
    """``code``'s results as its reports state them by ``today``, by the reader it needs, those of a quarter ``after`` wanted; asked once for its earnings and its revenue."""
    return READERS.get(code, stated_in_tables)(code, today, after)


def results_due(last: pd.Timestamp, today: pd.Timestamp) -> bool:
    """Whether the results of the quarter after the one that ended on ``last`` may be out by ``today``."""
    return (today - last).days >= QUARTER_DAYS + RESULTS_AFTER_DAYS


def results_carried_on(code: str, measure: str, baked: pd.Series | None, today: pd.Timestamp, listed: pd.Timestamp) -> pd.Series:
    """``code``'s earnings or revenue a share as baked (None: none yet), with those of each quarter since, or since the day it was ``listed``, that is filed by ``today``; nothing is asked before one may be (``results_due``). Raises for one overdue, and where its average shares jump with no split typed to say why (``doubted_average``)."""
    values = pd.Series(dtype=float, index=pd.DatetimeIndex([])) if baked is None else baked.dropna()
    last = listed if values.empty else values.index[-1]
    if not results_due(last, today):
        return values
    stated = _stated(code, today, last)
    found = a_share_over_twelve_months(code, stated, measure)
    newer = found.loc[found.index > (last if values.empty else last + pd.Timedelta(days=SPANS_DAYS[0][0]))]
    if newer.empty:
        waited = (today - last).days - QUARTER_DAYS
        if waited > (FIRST_RESULTS_OVERDUE_DAYS - QUARTER_DAYS if values.empty else RESULTS_OVERDUE_DAYS):
            raise ValueError(f"no results of {code}'s since {last:%Y-%m-%d}, {waited} days after the next quarter's end")
        print(f"  {code}: its next quarter's results are not filed yet.")
        return values
    if doubt := doubted_average(code, stated, listed) or doubted_sign(code, stated):
        raise ValueError(doubt)
    ends = [*values.index[-1:], *newer.index]
    if missed := [f"{before:%Y-%m-%d} and {after:%Y-%m-%d}" for before, after in zip(ends, ends[1:]) if (after - before).days > QUARTER_DAYS + SPANS_DAYS[0][0] // 2]:
        raise ValueError(f"{code}'s reports give no twelve months between {', '.join(missed)}: to be read from the report itself and put into its file")
    return newer if values.empty else pd.concat([values, newer])


def first_results(code: str, measure: str, today: pd.Timestamp, listed: pd.Timestamp) -> bool:
    """Whether ``code``, which had filed no results since it was ``listed``, has now; True where that can't be told, so that its bake says why."""
    try:
        return not results_carried_on(code, measure, None, today, listed).empty
    except Exception:
        return True


def doubted_sign(code: str, stated: Stated) -> str:
    """Why ``stated`` isn't taken: its newest report states earnings a share of the other sign than its net income over the same months, as Meta's of 2012-10-24 does in the SEC's tables, by which its twelve months would be 0.79, not 0.13; "" where not."""
    newest = max(filed for _figure, filed in stated.earnings.values())
    wrong = [f"{end:%Y-%m-%d}" for (start, end), (figure, filed) in stated.earnings.items()
             if filed == newest and (income := stated.income.get((start, end))) is not None and income[1] == filed and figure * income[0] < 0]
    return f"{code}'s report of {newest:%Y-%m-%d} has earnings a share of the other sign than its net income to {', '.join(wrong)}: to be read from the report itself" if wrong else ""


def doubted_average(code: str, stated: Stated, listed: pd.Timestamp) -> str:
    """Why ``stated`` isn't taken: the average shares of the newest report are so many times those of the same months a year before, splits apart, that one is missing in ``companies.SPLITS``, which would leave some of the twelve months in other shares; "" where not, or where the year before was in part before it was ``listed``, when its preferred shares were no common ones."""
    end = max(end for _start, end in stated.shares)
    # A move named counts for the year after it: so long the average of the same months a year before has none of it.
    seen = any(0 <= (end.to_period("Q").end_time - pd.Timestamp(quarter)).days <= 370 for quarter in MOVES_SEEN.get(code, ()))
    if seen or (end - listed).days < SETTLED_AFTER_DAYS:
        return ""
    now = pd.Timestamp.max
    for (start, last), (shares, filed) in stated.shares.items():
        if last != end:
            continue
        for (before, then), (fewer, filed_then) in stated.shares.items():
            if abs((end - then).days - 365) <= 10 and abs((end - start).days - (then - before).days) <= 10:
                moved = shares * split_between(code, filed, now) / (fewer * split_between(code, filed_then, now))
                if not 1 / LARGEST_COUNT_MOVE <= moved <= LARGEST_COUNT_MOVE:
                    return f"{code}'s average shares to {end:%Y-%m-%d} are {moved:.2f} times those of a year before: a split not in the program, or a true move to be named as one (companies_sources)"
    return ""


def doubted_move(code: str, quarter: pd.Timestamp, value: float, before: float | None) -> str:
    """Why ``value`` isn't taken after ``before``, the quarter's before it; "" where it is."""
    if before is None or f"{quarter:%Y-%m-%d}" in MOVES_SEEN.get(code, ()) or 1 / LARGEST_MOVE <= value / before <= LARGEST_MOVE:
        return ""
    return f"{code}'s value at {quarter:%Y-%m-%d} is {value / before:.2f} times the quarter's before it: a split not in the program, or a true move to be named as one (companies_sources)"


def doubted_count(code: str, quarter: pd.Timestamp, shares: float, today: pd.Timestamp | None = None) -> str:
    """Why a value with ``shares`` isn't taken: the quarter before had so many fewer or more, splits apart, that one may be missing here, which twice the value would not show; "" where not, or where no count of that quarter was filed (just listed)."""
    before = quarter - pd.offsets.QuarterEnd()
    if f"{quarter:%Y-%m-%d}" in MOVES_SEEN.get(code, ()):
        return ""
    try:
        moved = shares / shares_on(code, shares_at(code, before, today), quarter)
    except ValueError:  # NotYet too
        return ""
    if 1 / LARGEST_COUNT_MOVE <= moved <= LARGEST_COUNT_MOVE:
        return ""
    return f"{code}'s shares at {quarter:%Y-%m-%d} are {moved:.2f} times the quarter's before it: a split not in the program, or a true move to be named as one (companies_sources)"


def doubted_holdings(code: str, quarter: pd.Timestamp, today: pd.Timestamp | None = None) -> str:
    """Why a value isn't taken whose count was made before ``quarter``'s end: the managers' numbers of its shares moved alike since the quarter before, splits apart, as the price went the other way, the mark of a split since that count, which the count can't show; or a filing that can't be read leaves fewer than two to tell by. "" where not, or with fewer than two that held it at both ends (just listed)."""
    before = quarter - pd.offsets.QuarterEnd()
    if f"{quarter:%Y-%m-%d}" in MOVES_SEEN.get(code, ()) or shares_at(code, quarter, today).when >= quarter:
        return ""
    split = split_between(code, before, quarter)
    held: list[tuple[Held, Held]] = []
    unread: list[str] = []
    for asked in (MANAGERS, RESERVES):
        if len(held) < 2:
            held += [(now, was) for manager in asked if (now := _held(manager, code, quarter)) and (was := _held(manager, code, before))]
            unread += [manager for manager in asked if None in (_holdings(manager, f"{quarter:%Y-%m-%d}"), _holdings(manager, f"{before:%Y-%m-%d}"))]
    if len(held) < 2:
        return (f"whether {code}'s shares were split by {quarter:%Y-%m-%d}, after their last count, can't be told: "
                f"what {', '.join(unread)} filed can't be read") if unread else ""
    return split_shown(code, quarter, held, split)


def split_shown(code: str, quarter: pd.Timestamp, held: list[tuple[Held, Held]], split: float) -> str:
    """Why ``held``, what each of two or more holders had of ``code`` at ``quarter``'s end and at the quarter's before, shows a split other than ``split``, those known between the two: their numbers of shares moved alike as the price went the other way; "" where it shows none."""
    moved = sorted(now.shares / was.shares / split for now, was in held)
    middle, price = median(moved), median(now.price / was.price * split for now, was in held)
    alike = any(high / low <= MOVED_ALIKE and (low > LARGEST_COUNT_MOVE or high < 1 / LARGEST_COUNT_MOVE) for low, high in zip(moved, moved[1:]))
    if 1 / LARGEST_COUNT_MOVE <= middle <= LARGEST_COUNT_MOVE or (middle > 1) == (price > 1) or not alike:
        return ""
    return (f"the managers read held {middle:.2f} times as many of {code}'s shares at {quarter:%Y-%m-%d} as the quarter before, at {price:.2f} times the price: "
            "a split not in the program, or a true move to be named as one (companies_sources)")
