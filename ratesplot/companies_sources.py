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
  and then two counts in a row show nothing. Every split is typed in ``SPLITS``; a count that jumps with none there to
  say why stops that company's bake (``doubted_count``), and so do the managers' own numbers of shares when they jump
  alike as the price goes the other way (``doubted_holdings``): over the 849 quarters a company has from 2013-09 to
  2026-09 that names each of the ten splits, were it not typed, and no quarter without one. Alphabet's of 2014-04 it
  doesn't see: it was paid in shares of another class, which its count shows.

The check: the value of the shares that outsiders hold, which each company states once a year on its report's cover
(``EntityPublicFloat``): 98.7 to 101.3 % of these figures for Apple, Microsoft and AMD, lower by what insiders hold for others.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable
from functools import cache
from html import unescape
from math import log10
from statistics import median
from typing import NamedTuple

import pandas as pd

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
FIRST_QUARTER = pd.Timestamp("2013-06-30")  # the managers' tables of holdings begin
SUBMISSIONS_URL = "https://data.sec.gov/submissions/{name}"
CONCEPT_URL = "https://data.sec.gov/api/xbrl/companyconcept/CIK{cik:010d}/{taxonomy}/{tag}.json"
ARCHIVE_URL = "https://www.sec.gov/Archives/edgar/data/{cik}/{accession}/{name}"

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


FILERS = {
    "NVDA": Filer((1045810,), ("67066G104",)),
    "AAPL": Filer((320193,), ("037833100",)),
    "GOOG": Filer((1288776, 1652044), ("38259P508", "02079K305"), "sheet"),
    "MSFT": Filer((789019,), ("594918104",)),
    "AMZN": Filer((1018724,), ("023135106",)),
    "TSM": Filer((1046179,), ("874039100",), "yearly", own_shares=5.0),
    "META": Filer((1326801,), ("30303M102",), "classes"),
    "AVGO": Filer((1441634, 1649338, 1730168), ("Y0486S104", "Y09827109", "11135F101")),
    "TSLA": Filer((1318605,), ("88160R101",)),
    "MU": Filer((723125,), ("595112103",)),
    "LLY": Filer((59478,), ("532457108",)),
    "BRK": Filer((1067983,), ("084670702",), "classes", (("A", 1500.0),)),
    "AMD": Filer((2488,), ("007903107",)),
    "JPM": Filer((19617,), ("46625H100",)),
    "WMT": Filer((104169,), ("931142103",)),
    "ASML": Filer((937966,), ("N07059210",), "yearly"),
    "SPCX": Filer((1181412,), ("84615Q103",), "classes"),
    # Listed 2026-11-19: no manager's table has held it yet, so its CUSIP is not known.
    "ANT": Filer((2130357,), (), "classes", issuer="ANTHROPIC"),
}
# Every split since ``FIRST_QUARTER``: the first day traded after it, and how many shares each became.
SPLITS: dict[str, tuple[tuple[str, float], ...]] = {
    "AAPL": (("2014-06-09", 7.0), ("2020-08-31", 4.0)),
    "GOOG": (("2014-04-03", 2.0), ("2022-07-18", 20.0)),
    "AMZN": (("2022-06-06", 20.0),),
    "NVDA": (("2021-07-20", 4.0), ("2024-06-10", 10.0)),
    "TSLA": (("2020-08-31", 5.0), ("2022-08-25", 3.0)),
    "AVGO": (("2024-07-15", 10.0),),
    "WMT": (("2024-02-26", 3.0),),
}
# A move larger than ``LARGEST_MOVE`` or ``LARGEST_COUNT_MOVE`` that was looked at and is true: Micron's price; the shares given for Xilinx and for the old Broadcom.
MOVES_SEEN: dict[str, tuple[str, ...]] = {"MU": ("2026-06-30",), "AMD": ("2022-03-31",), "AVGO": ("2016-03-31",)}


class NotYet(ValueError):
    """A quarter's figure isn't out: too few managers' prices, or no report since its end."""


def forget_answers() -> None:
    """Ask everything afresh: what one bake read isn't kept for the next in the same process."""
    for kept in (_filings, _holdings, _concept, _on_covers):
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


def split_between(code: str, after: pd.Timestamp, by: pd.Timestamp) -> float:
    """How many shares one of ``code``'s became by splits after ``after`` and on or before ``by``."""
    factor = 1.0
    for day, ratio in SPLITS.get(code, ()):
        if after < pd.Timestamp(day) <= by:
            factor *= ratio
    return factor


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
    moved = sorted(now.shares / was.shares / split for now, was in held)
    middle, price = median(moved), median(now.price / was.price * split for now, was in held)
    alike = any(high / low <= MOVED_ALIKE and (low > LARGEST_COUNT_MOVE or high < 1 / LARGEST_COUNT_MOVE) for low, high in zip(moved, moved[1:]))
    if 1 / LARGEST_COUNT_MOVE <= middle <= LARGEST_COUNT_MOVE or (middle > 1) == (price > 1) or not alike:
        return ""
    return (f"the managers read held {middle:.2f} times as many of {code}'s shares at {quarter:%Y-%m-%d} as the quarter before, at {price:.2f} times the price: "
            "a split not in the program, or a true move to be named as one (companies_sources)")
